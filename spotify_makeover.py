#!/usr/bin/env python3
"""
spotify_makeover.py: declutter a Spotify library into a few curated master playlists.

Phases:
  --audit                     read-only; writes my_library_audit.json
  --execute [--archive-old]   merge -> profile cleanup -> pinterest covers
     --skip-covers            merge + cleanup only
     --covers-only            redo covers for existing masters
  --upload-covers             upload whatever is in ./covers_preview right now
  --config PATH               config file (default: makeover_config.json)

Nothing is ever deleted. Owned playlists are made private, or unfollowed with
--archive-old (recoverable at spotify.com/account/recover-playlists).
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import time
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests
import spotipy
from PIL import Image, ImageOps
from spotipy.cache_handler import CacheFileHandler
from spotipy.oauth2 import SpotifyOAuth

try:
    from ddgs import DDGS
except ImportError:  # older package name
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

HERE = Path(__file__).resolve().parent
ENV_PATH = HERE / ".env"
TOKEN_CACHE = HERE / ".spotify_token_cache"
AUDIT_PATH = HERE / "my_library_audit.json"
TRACKS_PATH = HERE / "my_library_tracks.json"
SORT_PREVIEW_PATH = HERE / "sort_preview.json"
DEFAULT_CONFIG = HERE / "makeover_config.json"
CLEANUP_LOG = HERE / "cleanup_log.json"
COVERS_DIR = HERE / "covers_preview"
CANDIDATES_DIR = COVERS_DIR / "candidates"
MANIFEST_PATH = COVERS_DIR / "_manifest.json"

SCOPES = (
    "playlist-read-private playlist-read-collaborative "
    "playlist-modify-public playlist-modify-private ugc-image-upload"
)
COVER_SIZE = 600
COVER_B64_LIMIT = 256 * 1024  # Spotify rejects base64 payloads >= 256 KB
CANDIDATES_PER_MASTER = 3
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


# --------------------------------------------------------------------------- #
# logging / errors
# --------------------------------------------------------------------------- #

ERRORS: list[str] = []


def log(msg: str = "", indent: int = 0) -> None:
    print("  " * indent + msg, flush=True)


def header(msg: str) -> None:
    print(f"\n=== {msg} ===", flush=True)


def record_error(context: str, exc: BaseException, indent: int = 1) -> None:
    """Log an error loudly and remember it for the final summary."""
    if isinstance(exc, spotipy.SpotifyException):
        detail = f"HTTP {exc.http_status} {exc.code}: {exc.msg}"
        if getattr(exc, "reason", None):
            detail += f" (reason: {exc.reason})"
    else:
        detail = f"{type(exc).__name__}: {exc}"
    log(f"!! ERROR {context}: {detail}", indent)
    ERRORS.append(f"{context}: {detail}")


def finish(step: str) -> int:
    header(f"{step} finished")
    if ERRORS:
        log(f"{len(ERRORS)} error(s):")
        for e in ERRORS:
            log(f"- {e}", 1)
        return 1
    log("no errors.")
    return 0


# --------------------------------------------------------------------------- #
# env + auth
# --------------------------------------------------------------------------- #

def load_env(path: Path = ENV_PATH) -> None:
    """Minimal .env parser: KEY=VALUE lines, # comments, optional quotes, optional 'export'."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif value.startswith("#"):
            value = ""                       # "KEY=   # comment" means no value
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


def get_spotify() -> spotipy.Spotify:
    load_env()
    missing = [k for k in ("SPOTIPY_CLIENT_ID", "SPOTIPY_CLIENT_SECRET", "SPOTIPY_REDIRECT_URI")
               if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing {', '.join(missing)}: put them in {ENV_PATH} (see .env.example).")
    auth = SpotifyOAuth(
        scope=SCOPES,
        cache_handler=CacheFileHandler(cache_path=str(TOKEN_CACHE)),
        open_browser=True,
    )
    if not auth.validate_token(auth.cache_handler.get_cached_token()):
        log("No cached token: opening your browser for Spotify login...")
        log(f"(waiting for the redirect on {os.environ['SPOTIPY_REDIRECT_URI']})")
    return spotipy.Spotify(auth_manager=auth, requests_timeout=30, retries=5)


# --------------------------------------------------------------------------- #
# spotify helpers
# --------------------------------------------------------------------------- #

def item_count(pl: dict) -> int | None:
    """Track total from a playlist object ('tracks' in the old API, 'items' in the newer one)."""
    for key in ("tracks", "items"):
        block = pl.get(key)
        if isinstance(block, dict) and "total" in block:
            return block["total"]
    return None


def fetch_all_playlists(sp: spotipy.Spotify) -> list[dict]:
    playlists, offset = [], 0
    while True:
        page = sp.current_user_playlists(limit=50, offset=offset)
        batch = [p for p in page.get("items", []) if p]  # API sometimes returns null entries
        playlists.extend(batch)
        log(f"fetched {len(playlists)} / {page.get('total', '?')} playlists", 1)
        if not page.get("next"):
            break
        offset += 50
    return playlists


def fetch_playlist_items(sp: spotipy.Spotify, playlist_id: str) -> list[dict]:
    """All playlist entries' track/episode objects (None entries dropped)."""
    out, offset = [], 0
    while True:
        page = sp.playlist_items(playlist_id, limit=100, offset=offset,
                                 additional_types=("track", "episode"))
        for entry in page.get("items", []):
            if not entry:
                continue
            obj = entry.get("item") or entry.get("track")  # 'item' in the newer API
            if obj:
                out.append(obj)
        if not page.get("next"):
            break
        offset += 100
    return out


def item_uri(obj: dict) -> str | None:
    return obj.get("uri")


def is_local(obj: dict) -> bool:
    return bool(obj.get("is_local")) or (obj.get("uri") or "").startswith("spotify:local:")


def item_artists(obj: dict) -> list[str]:
    if obj.get("artists"):
        return [a.get("name") for a in obj["artists"] if a and a.get("name")]
    show = obj.get("show") or {}
    return [show["name"]] if show.get("name") else []


def item_year(obj: dict) -> int | None:
    date = (obj.get("album") or {}).get("release_date") or obj.get("release_date") or ""
    return int(date[:4]) if date[:4].isdigit() else None


def item_label(obj: dict) -> str:
    artists = ", ".join(item_artists(obj)) or "?"
    return f"{artists} - {obj.get('name') or '?'}"


def chunks(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


# --------------------------------------------------------------------------- #
# phase 1: audit
# --------------------------------------------------------------------------- #

def run_audit(sp: spotipy.Spotify) -> int:
    header("authenticating")
    me = sp.me()
    my_id = me["id"]
    log(f"logged in as {me.get('display_name') or my_id} ({my_id})", 1)

    header("fetching playlists")
    playlists = fetch_all_playlists(sp)

    header(f"reading tracks of {len(playlists)} playlists")
    audited, track_dump = [], {}
    for i, pl in enumerate(playlists, 1):
        owner = pl.get("owner") or {}
        owned = owner.get("id") == my_id
        entry = {
            "id": pl["id"],
            "name": pl.get("name"),
            "owner": owner.get("display_name") or owner.get("id"),
            "owner_id": owner.get("id"),
            "owned_by_me": owned,
            "public": pl.get("public"),
            "collaborative": pl.get("collaborative"),
            "is_blend": looks_like_blend(pl),
            "description": pl.get("description") or "",
            "track_count": item_count(pl),
            "unique_tracks": None,
            "local_files": None,
            "top_artists": [],
            "sample_tracks": [],
        }
        try:
            items = fetch_playlist_items(sp, pl["id"])
            uris = [item_uri(o) for o in items if item_uri(o)]
            artist_counts = Counter(a for o in items for a in item_artists(o))
            years = sorted(y for o in items if (y := item_year(o)))
            entry.update(
                track_count=len(items),
                unique_tracks=len(set(uris)),
                local_files=sum(1 for o in items if is_local(o)),
                median_year=years[len(years) // 2] if years else None,
                top_artists=[{"artist": a, "tracks": n} for a, n in artist_counts.most_common(5)],
                sample_tracks=[item_label(o) for o in _spread(items, 5)],
            )
            track_dump[pl["id"]] = {
                "name": entry["name"],
                "tracks": [{"uri": o.get("uri"), "name": o.get("name"),
                            "artists": item_artists(o), "year": item_year(o),
                            "local": is_local(o)} for o in items],
            }
            log(f"[{i}/{len(playlists)}] {entry['name']!r}: {entry['track_count']} tracks "
                f"({entry['unique_tracks']} unique, {entry['local_files']} local)"
                f"{'' if owned else '  [followed]'}", 1)
        except Exception as exc:  # keep auditing the rest, but loudly
            entry["error"] = str(exc)
            record_error(f"reading tracks of {pl.get('name')!r} ({pl['id']})", exc)
        audited.append(entry)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "user_id": my_id,
        "display_name": me.get("display_name"),
        "playlist_count": len(audited),
        "owned_count": sum(1 for p in audited if p["owned_by_me"]),
        "followed_count": sum(1 for p in audited if not p["owned_by_me"]),
        "playlists": audited,
    }
    AUDIT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    TRACKS_PATH.write_text(json.dumps(track_dump, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"\nwrote {AUDIT_PATH.name}: {out['playlist_count']} playlists "
        f"({out['owned_count']} owned, {out['followed_count']} followed)")
    log(f"wrote {TRACKS_PATH.name}: full track lists for song-level sorting")
    return finish("audit")


def looks_like_blend(pl: dict) -> bool:
    """Heuristic: Spotify Blends say 'blend' in the name/description (e.g. 'A blend of ...')."""
    text = f"{pl.get('name') or ''} {pl.get('description') or ''}".lower()
    return "blend" in text


def _spread(items: list, n: int) -> list:
    """n items spread evenly across the list (a better sample than the first n)."""
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


# --------------------------------------------------------------------------- #
# phase 2: config
# --------------------------------------------------------------------------- #

def load_config(path: Path) -> dict:
    """
    {
      "masters": [{"name", "description", "pinterest_search_query",
                   "source_playlist_ids": [...]}],   # songs default into this master
      "sort_playlist_ids": [...],   # mixed playlists: songs routed only by the rules below
      "artist_routes": {"Artist Name": "master name"},          # beats playlist default
      "track_routes":  {"spotify:track:...": "master name"},    # beats everything
      "genre_rules": ["- \"master\" is ...", ...]   # optional: extra hints for nightly_sort's AI
    }
    "pinterest_search_query" is optional: masters without one get no cover.
    """
    if not path.exists():
        sys.exit(f"Config not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    masters = data.get("masters")
    if not isinstance(masters, list) or not masters:
        sys.exit(f"{path}: expected a non-empty 'masters' list")
    names, default_of = set(), {}
    for i, m in enumerate(masters):
        for key in ("name", "description"):
            if key not in m:
                sys.exit(f"{path}: master #{i + 1} is missing '{key}'")
        if m["name"] in names:
            sys.exit(f"{path}: duplicate master name {m['name']!r}")
        names.add(m["name"])
        m.setdefault("source_playlist_ids", [])
        for src in m["source_playlist_ids"]:
            if src in default_of:
                sys.exit(f"{path}: playlist {src} is a source of both "
                         f"{default_of[src]!r} and {m['name']!r}")
            default_of[src] = m["name"]
    cfg = {
        "masters": masters,
        "sort_playlist_ids": list(data.get("sort_playlist_ids", [])),
        # followed playlists to drop without merging (e.g. ones the API won't let us read)
        "unfollow_playlist_ids": list(data.get("unfollow_playlist_ids", [])),
        "artist_routes": {k: v for k, v in data.get("artist_routes", {}).items()
                          if not k.startswith("_")},
        "track_routes": {k: v for k, v in data.get("track_routes", {}).items()
                         if not k.startswith("_")},
    }
    rules = data.get("genre_rules", [])
    cfg["genre_rules"] = "\n".join(rules) if isinstance(rules, list) else str(rules)
    for kind in ("artist_routes", "track_routes"):
        for key, target in cfg[kind].items():
            if target not in names:
                sys.exit(f"{path}: {kind}[{key!r}] points to unknown master {target!r}")
    return cfg


def is_protected(pl: dict | None) -> bool:
    """Blends and collaborative playlists are never merged, hidden or unfollowed."""
    return bool(pl) and (bool(pl.get("collaborative")) or looks_like_blend(pl))


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "master"


# --------------------------------------------------------------------------- #
# phase 2 step 1: merge & dedupe
# --------------------------------------------------------------------------- #

def route_tracks(sp, cfg: dict, lib_by_id: dict, master_ids: set[str]) -> dict:
    """Read every source playlist and decide which master each song goes to.

    Priority: track_routes > artist_routes (any credited artist) > playlist default.
    Each song lands in exactly one master (first match wins). Read-only.
    """
    header("step 1/3: sorting songs")
    masters = cfg["masters"]
    default_of = {src: m["name"] for m in masters for src in m["source_playlist_ids"]}
    sources = list(dict.fromkeys(list(default_of) + cfg["sort_playlist_ids"]))
    artist_routes = {k.casefold(): v for k, v in cfg["artist_routes"].items()}
    track_routes = cfg["track_routes"]

    assigned: dict[str, str] = {}               # uri -> master
    song_keys: dict[str, str] = {}              # "artist|title" -> uri kept
    dest = {m["name"]: [] for m in masters}     # master -> [uri] (ordered, unique)
    labels: dict[str, str] = {}
    unsorted: dict[str, dict] = {}
    contrib: dict[str, set[str]] = {}           # source id -> masters it fed
    read_failed, skipped = set(), set()
    local_skipped = 0

    for src in sources:
        pl = lib_by_id.get(src)
        label = repr(pl.get("name")) if pl else src
        if src in master_ids:
            log(f"{label}: is a master playlist itself, skipping", 1)
            skipped.add(src)
            continue
        if is_protected(pl):
            log(f"{label}: blend/collaborative playlist, left untouched", 1)
            skipped.add(src)
            continue
        try:
            items = fetch_playlist_items(sp, src)
        except Exception as exc:
            record_error(f"reading {label} ({src})", exc)
            read_failed.add(src)
            continue
        counts = Counter()
        for o in items:
            if is_local(o):
                local_skipped += 1
                counts["(local, skipped)"] += 1
                continue
            uri = item_uri(o)
            if not uri:
                continue
            labels[uri] = item_label(o)
            target = track_routes.get(uri) or next(
                (artist_routes[a.casefold()] for a in item_artists(o)
                 if a.casefold() in artist_routes), None) or default_of.get(src)
            if not target:
                info = unsorted.setdefault(uri, {"uri": uri, "track": labels[uri],
                                                 "year": item_year(o), "from": []})
                info["from"].append(src)
                counts["(unsorted)"] += 1
                continue
            counts[target] += 1
            contrib.setdefault(src, set()).add(target)
            # same song released twice (single + album) has different URIs: dedupe by title too
            artists = item_artists(o)
            key = f"{(artists[0] if artists else '').casefold()}|{(o.get('name') or '').casefold()}"
            if uri not in assigned and key not in song_keys:
                assigned[uri] = target
                song_keys[key] = uri
                dest[target].append(uri)
            elif uri not in assigned:
                assigned[uri] = target  # duplicate release: treat as already placed
        summary = ", ".join(f"{k} {v}" for k, v in counts.most_common())
        log(f"{label}: {len(items)} entries -> {summary or 'empty'}", 1)

    for uri in [u for u in unsorted if u in assigned]:
        del unsorted[uri]   # routed from another playlist after all
    unsorted_srcs = {s for info in unsorted.values() for s in info["from"]}

    log("")
    for name, uris in dest.items():
        log(f"{name}: {len(uris)} unique songs", 1)
    log(f"local files skipped (API can't add them): {local_skipped}", 1)
    if unsorted:
        log(f"!! {len(unsorted)} song(s) matched no rule; their playlists will stay as-is", 1)
    return {"dest": dest, "labels": labels, "contrib": contrib, "sources": sources,
            "read_failed": read_failed, "skipped": skipped, "unsorted": unsorted,
            "unsorted_srcs": unsorted_srcs, "local_skipped": local_skipped}


def write_sort_preview(routing: dict) -> None:
    labels = routing["labels"]
    preview = {
        "masters": {name: {"count": len(uris), "tracks": [labels.get(u, u) for u in uris]}
                    for name, uris in routing["dest"].items()},
        "unsorted": list(routing["unsorted"].values()),
        "local_files_skipped": routing["local_skipped"],
    }
    SORT_PREVIEW_PATH.write_text(json.dumps(preview, indent=1, ensure_ascii=False),
                                 encoding="utf-8")
    log(f"\nwrote {SORT_PREVIEW_PATH.name} (dry run: nothing was changed on Spotify)")


def merge_masters(sp, masters: list[dict], routing: dict,
                  existing_by_name: dict[str, dict]) -> dict[str, dict]:
    """Create/reuse masters and add their routed songs. Returns {name: {"id", "ok"}}."""
    header("step 1b/3: filling master playlists")
    results = {}
    for m in masters:
        name = m["name"]
        log(f"\n> {name}")
        result = {"id": None, "ok": False}
        results[name] = result
        try:
            existing = existing_by_name.get(name)
            if existing:
                pid = existing["id"]
                log(f"reusing existing playlist {pid}", 1)
                sp.playlist_change_details(pid, public=True, description=m["description"])
                present = {item_uri(o) for o in fetch_playlist_items(sp, pid) if item_uri(o)}
                log(f"already contains {len(present)} tracks", 1)
            else:
                created = sp.current_user_playlist_create(name, public=True,
                                                          description=m["description"])
                pid = created["id"]
                present = set()
                log(f"created playlist {pid}", 1)
            result["id"] = pid

            to_add = [u for u in routing["dest"][name] if u not in present]
            for n, chunk in enumerate(chunks(to_add, 100), 1):
                sp.playlist_add_items(pid, chunk)
                log(f"added chunk {n} ({len(chunk)} tracks)", 1)
            log(f"done: +{len(to_add)} tracks, total now {len(present) + len(to_add)}", 1)
            result["ok"] = True
        except Exception as exc:
            record_error(f"[{name}] merge", exc, indent=1)
    return results


# --------------------------------------------------------------------------- #
# phase 2 step 2: profile cleanup
# --------------------------------------------------------------------------- #

def cleanup_old(sp, my_id: str, routing: dict, merge_results: dict[str, dict],
                lib_by_id: dict, archive_old: bool, unfollow_ids: list[str]) -> None:
    """Hide a source playlist only if every song it fed landed safely in a master."""
    header("step 2/3: profile cleanup" + (" (--archive-old)" if archive_old else ""))
    master_ids = {r["id"] for r in merge_results.values() if r["id"]}

    targets: dict[str, str] = {}
    for src in routing["sources"]:
        if src in routing["skipped"] or src in master_ids:
            continue
        label = repr((lib_by_id.get(src) or {}).get("name", src))
        if src in routing["read_failed"]:
            log(f"{label}: couldn't be read, leaving it untouched", 1)
            continue
        if src in routing["unsorted_srcs"]:
            log(f"{label}: has songs that matched no rule, leaving it untouched", 1)
            continue
        fed = routing["contrib"].get(src, set())
        failed = [t for t in fed if not merge_results.get(t, {}).get("ok")]
        if failed:
            log(f"{label}: merge into {', '.join(failed)} had errors, leaving it untouched", 1)
            continue
        targets[src] = ", ".join(sorted(fed)) or "(no songs)"
    for pid in unfollow_ids:
        pl = lib_by_id.get(pid)
        if pl and (pl.get("owner") or {}).get("id") == my_id:
            log(f"{pl.get('name')!r}: in unfollow_playlist_ids but you own it; skipping "
                f"(list it as a source instead)", 1)
            continue
        if pid not in master_ids:
            targets.setdefault(pid, "(unfollowed, not merged)")

    actions = []
    for src, master in targets.items():
        pl = lib_by_id.get(src)
        if not pl:
            log(f"{src}: not in your library anymore, nothing to do", 1)
            continue
        name = pl.get("name")
        owned = (pl.get("owner") or {}).get("id") == my_id
        if is_protected(pl):
            log(f"{name!r}: blend/collaborative playlist, left untouched", 1)
            continue
        try:
            if owned and not archive_old:
                if pl.get("public") is False:
                    log(f"{name!r}: already private", 1)
                    continue
                sp.playlist_change_details(src, public=False)
                action = "made private"
            else:
                sp.current_user_unfollow_playlist(src)
                action = "unfollowed (owned, recoverable)" if owned else "unfollowed"
            log(f"{name!r}: {action}", 1)
            actions.append({"id": src, "name": name, "owned_by_me": owned,
                            "collaborative": pl.get("collaborative"),
                            "action": action, "merged_into": master,
                            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        except Exception as exc:
            record_error(f"cleanup of {name!r} ({src})", exc)

    if actions:
        prior = []
        if CLEANUP_LOG.exists():
            prior = json.loads(CLEANUP_LOG.read_text(encoding="utf-8"))
        CLEANUP_LOG.write_text(json.dumps(prior + actions, indent=2, ensure_ascii=False),
                               encoding="utf-8")
        log(f"logged {len(actions)} change(s) to {CLEANUP_LOG.name}", 1)
    if any(a["owned_by_me"] and a["action"].startswith("unfollowed") for a in actions):
        log("owned playlists you unfollowed can be restored for 90 days at "
            "https://www.spotify.com/account/recover-playlists/", 1)


# --------------------------------------------------------------------------- #
# phase 2 step 3: pinterest covers
# --------------------------------------------------------------------------- #

PINIMG_SIZE_RE = re.compile(r"(i\.pinimg\.com/)(?:\d+x\d*|originals)(/)")


def pinimg_variants(url: str) -> list[str]:
    """For pinimg URLs: originals first, then 736x, then what we got."""
    if "pinimg.com" not in url or not PINIMG_SIZE_RE.search(url):
        return [url]
    variants = [PINIMG_SIZE_RE.sub(r"\1originals\2", url),
                PINIMG_SIZE_RE.sub(r"\g<1>736x\2", url), url]
    return list(dict.fromkeys(variants))


def is_pinterest(r: dict) -> bool:
    return "pinimg.com" in r.get("image", "") or "pinterest." in r.get("url", "")


def query_variants(query: str) -> list[str]:
    """DDG image search mostly ignores `site:` and long quoted phrases; the plain word
    'pinterest' in the query works much better, so fall back to that."""
    base = re.sub(r"\s+", " ", re.sub(r"site:\S+", "", query).replace('"', "")).strip()
    return list(dict.fromkeys([query, f"pinterest {base}", f"{base} pinterest"]))


def _ddg_images(query: str) -> list[dict]:
    last_exc: Exception = RuntimeError("image search failed")
    for attempt in range(3):  # DDG rate-limits bursts; back off a little
        try:
            with DDGS() as ddgs:
                return list(ddgs.images(query, size="Large", max_results=40) or [])
        except Exception as exc:
            last_exc = exc
            log(f"image search attempt {attempt + 1} failed: {exc}", 2)
            time.sleep(4 * (attempt + 1))
    raise last_exc


def search_images(query: str, want: int = 2 * CANDIDATES_PER_MASTER) -> list[dict]:
    """Pinterest results first; non-Pinterest results only if Pinterest gives too few."""
    if DDGS is None:
        raise RuntimeError("neither 'ddgs' nor 'duckduckgo_search' is installed")
    pins, others, seen = [], [], set()
    for q in query_variants(query):
        results = _ddg_images(q)
        for r in results:
            img = r.get("image", "")
            if img and img not in seen:
                seen.add(img)
                (pins if is_pinterest(r) else others).append(r)
        log(f"'{q}': {len(results)} results, {len(pins)} pinterest so far", 2)
        if len(pins) >= want:
            break
        time.sleep(1.5)
    return pins if len(pins) >= CANDIDATES_PER_MASTER else pins + others


def download(url: str) -> bytes:
    resp = requests.get(url, headers={"User-Agent": BROWSER_UA,
                                      "Referer": "https://www.pinterest.com/"},
                        timeout=20)
    resp.raise_for_status()
    ctype = resp.headers.get("Content-Type", "")
    if ctype and not ctype.startswith("image/"):
        raise ValueError(f"not an image (Content-Type {ctype})")
    return resp.content


def to_cover_jpeg(raw: bytes) -> bytes:
    """EXIF-transpose, center-crop square, 600x600 RGB baseline JPEG, base64 < 256 KB."""
    img = Image.open(io.BytesIO(raw))
    img.seek(0)
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (0, 0, 0))
        bg.paste(img, mask=img.getchannel("A"))
        img = bg
    else:
        img = img.convert("RGB")
    if min(img.size) < 300:
        raise ValueError(f"image too small ({img.size[0]}x{img.size[1]})")

    size = COVER_SIZE
    while size >= 300:
        square = ImageOps.fit(img, (size, size), Image.LANCZOS, centering=(0.5, 0.5))
        for quality in range(95, 29, -5):
            buf = io.BytesIO()
            square.save(buf, "JPEG", quality=quality, optimize=True, progressive=False)
            data = buf.getvalue()
            if len(base64.b64encode(data)) < COVER_B64_LIMIT:
                return data
        size -= 60
    raise ValueError("could not compress below 256 KB base64")


def build_covers(masters: list[dict], ids: dict[str, str]) -> dict:
    header("step 3/3: pinterest covers")
    CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for m in masters:
        name = m["name"]
        pid = ids.get(name)
        if not pid:
            log(f"\n> {name}: no playlist id (merge failed?), skipping cover", 0)
            continue
        slug = slugify(name)
        log(f"\n> {name}  [{slug}]")
        if not m.get("pinterest_search_query"):
            log("no pinterest_search_query, skipping cover", 1)
            continue
        log(f"query: {m['pinterest_search_query']}", 1)
        try:
            results = search_images(m["pinterest_search_query"])
        except Exception as exc:
            record_error(f"[{name}] image search", exc)
            continue
        pin = sum(1 for r in results if is_pinterest(r))
        log(f"using {len(results)} results ({pin} from pinterest)", 1)

        for old in CANDIDATES_DIR.glob(f"{slug}_*"):
            old.unlink()
        saved, sources = [], []
        for r in results:
            if len(saved) >= CANDIDATES_PER_MASTER:
                break
            for url in pinimg_variants(r.get("image", "")):
                try:
                    jpeg = to_cover_jpeg(download(url))
                except Exception as exc:
                    log(f"skip {url[:90]}: {exc}", 2)
                    continue
                path = CANDIDATES_DIR / f"{slug}_{len(saved) + 1}.jpg"
                path.write_bytes(jpeg)
                saved.append(path)
                sources.append(url)
                log(f"candidate {len(saved)}: {url[:90]} ({len(jpeg) // 1024} KB)", 2)
                break

        if not saved:
            record_error(f"[{name}] covers", RuntimeError("no usable image found; try another query"))
            continue
        if len(saved) < CANDIDATES_PER_MASTER:
            log(f"only {len(saved)} candidate(s) found", 1)
        for old in COVERS_DIR.glob(f"{slug}.*"):
            old.unlink()
        (COVERS_DIR / f"{slug}.jpg").write_bytes(saved[0].read_bytes())
        manifest[slug] = {"playlist_id": pid, "name": name, "sources": sources}
        time.sleep(1.5)  # be gentle with DDG

    existing = {}
    if MANIFEST_PATH.exists():
        existing = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    existing.update(manifest)
    MANIFEST_PATH.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"\nwrote {len(manifest)} cover(s) + {MANIFEST_PATH.relative_to(HERE)}")
    return manifest


def upload_covers(sp, slugs: list[str] | None = None) -> None:
    header("uploading covers")
    if not MANIFEST_PATH.exists():
        record_error("upload", FileNotFoundError(f"{MANIFEST_PATH} missing; build covers first"))
        return
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for slug, info in manifest.items():
        if slugs is not None and slug not in slugs:
            continue
        files = sorted((p for p in COVERS_DIR.glob(f"{slug}.*") if p.suffix.lower() in IMAGE_EXTS),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            record_error(f"[{info['name']}] upload", FileNotFoundError(f"no covers_preview/{slug}.*"))
            continue
        if len(files) > 1:
            log(f"{slug}: several files, using newest ({files[0].name})", 1)
        try:
            jpeg = to_cover_jpeg(files[0].read_bytes())  # re-crop/compress swapped files too
            payload = base64.b64encode(jpeg).decode("ascii")
            sp.playlist_upload_cover_image(info["playlist_id"], payload)
            log(f"{info['name']}: uploaded {files[0].name} "
                f"({len(payload) // 1024} KB base64)", 1)
        except Exception as exc:
            record_error(f"[{info['name']}] cover upload", exc)
    log("Spotify can take a minute to show new covers.", 1)


def pause_then_upload(sp, slugs: list[str]) -> None:
    if not slugs:
        log("no covers were built, nothing to upload")
        return
    try:
        input("\nCheck ./covers_preview/ — Press Enter to upload to Spotify, "
              "or swap any image file first...")
    except EOFError:
        log("\n(no interactive terminal) covers are ready but NOT uploaded.")
        log("Review ./covers_preview/, then run:  python spotify_makeover.py --upload-covers")
        return
    upload_covers(sp, slugs)


# --------------------------------------------------------------------------- #
# phase 2 driver
# --------------------------------------------------------------------------- #

def run_execute(sp, config_path: Path, archive_old: bool, skip_covers: bool,
                covers_only: bool, dry_run: bool) -> int:
    cfg = load_config(config_path)
    masters = cfg["masters"]
    header("authenticating")
    me = sp.me()
    my_id = me["id"]
    log(f"logged in as {me.get('display_name') or my_id}; {len(masters)} masters "
        f"from {config_path.name}", 1)
    log("fetching library...", 1)
    library = fetch_all_playlists(sp)
    lib_by_id = {pl["id"]: pl for pl in library}
    existing_by_name: dict[str, dict] = {}
    for pl in library:
        if (pl.get("owner") or {}).get("id") == my_id:
            existing_by_name.setdefault(pl.get("name"), pl)
    master_ids = {existing_by_name[m["name"]]["id"] for m in masters
                  if m["name"] in existing_by_name}

    if covers_only:
        ids = {}
        for m in masters:
            if m["name"] in existing_by_name:
                ids[m["name"]] = existing_by_name[m["name"]]["id"]
            else:
                log(f"master {m['name']!r} doesn't exist yet; run --execute first", 1)
    else:
        routing = route_tracks(sp, cfg, lib_by_id, master_ids)
        if dry_run:
            write_sort_preview(routing)
            return finish("dry run")
        results = merge_masters(sp, masters, routing, existing_by_name)
        cleanup_old(sp, my_id, routing, results, lib_by_id, archive_old,
                    cfg["unfollow_playlist_ids"])
        ids = {n: r["id"] for n, r in results.items() if r["id"]}

    if skip_covers:
        log("\n--skip-covers: not touching cover art")
    else:
        manifest = build_covers(masters, ids)
        pause_then_upload(sp, list(manifest))
    return finish("execute")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--audit", action="store_true", help="phase 1: write my_library_audit.json")
    mode.add_argument("--execute", action="store_true", help="phase 2: merge, cleanup, covers")
    mode.add_argument("--upload-covers", action="store_true",
                      help="upload the current covers_preview/<slug>.* files")
    ap.add_argument("--archive-old", action="store_true",
                    help="unfollow old owned playlists instead of making them private")
    ap.add_argument("--skip-covers", action="store_true", help="merge + cleanup only")
    ap.add_argument("--covers-only", action="store_true", help="redo covers for existing masters")
    ap.add_argument("--dry-run", action="store_true",
                    help="with --execute: sort songs and write sort_preview.json, change nothing")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="config path")
    args = ap.parse_args()

    if args.skip_covers and args.covers_only:
        ap.error("--skip-covers and --covers-only are mutually exclusive")
    if (args.archive_old or args.skip_covers or args.covers_only or args.dry_run) \
            and not args.execute:
        ap.error("--archive-old/--skip-covers/--covers-only/--dry-run only apply to --execute")

    try:
        sp = get_spotify()
        if args.audit:
            return run_audit(sp)
        if args.execute:
            return run_execute(sp, args.config, args.archive_old, args.skip_covers,
                               args.covers_only, args.dry_run)
        upload_covers(sp)
        return finish("upload")
    except KeyboardInterrupt:
        log("\ninterrupted.")
        return 130
    except Exception as exc:
        record_error("fatal", exc, indent=0)
        traceback.print_exc()
        return finish("run")


if __name__ == "__main__":
    sys.exit(main())
