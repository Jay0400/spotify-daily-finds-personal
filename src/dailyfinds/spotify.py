"""Spotify login, rate-limit-aware reads, and helpers for playlist/track objects."""

from __future__ import annotations

import base64
import io
import os
import sys
import time

import spotipy
from PIL import Image, ImageOps
from requests.adapters import HTTPAdapter
from spotipy.cache_handler import CacheFileHandler
from spotipy.oauth2 import SpotifyOAuth
from urllib3.util.retry import Retry

from .config import ENV_PATH, TOKEN_CACHE, load_env, settings
from .log import log

S = settings()
SCOPES = (
    "playlist-read-private playlist-read-collaborative "
    "playlist-modify-public playlist-modify-private ugc-image-upload "
    "user-top-read user-read-recently-played user-read-currently-playing user-library-read"
)
COVER_SIZE = S["covers"]["size"]
COVER_B64_LIMIT = 256 * 1024  # Spotify rejects base64 payloads >= 256 KB


def get_spotify() -> spotipy.Spotify:
    load_env()
    missing = [
        k
        for k in ("SPOTIPY_CLIENT_ID", "SPOTIPY_CLIENT_SECRET", "SPOTIPY_REDIRECT_URI")
        if not os.environ.get(k)
    ]
    if missing:
        sys.exit(f"Missing {', '.join(missing)}: put them in {ENV_PATH} (see .env.example).")
    auth = SpotifyOAuth(
        scope=SCOPES, open_browser=True, cache_handler=CacheFileHandler(cache_path=str(TOKEN_CACHE))
    )
    if not auth.validate_token(auth.cache_handler.get_cached_token()):
        if os.environ.get("CI"):  # GitHub Actions: no browser to log in with
            raise RuntimeError(
                "Spotify login is missing or expired. Run `daily-finds --dry-run` once on "
                "your laptop, then update the SPOTIFY_TOKEN_CACHE repo secret "
                "with the contents of .spotify_token_cache"
            )
        log("Spotify needs you to log in (new permissions for listening history)...")
    client = spotipy.Spotify(
        auth_manager=auth,
        requests_timeout=S["http"]["spotify_timeout_s"],
        retries=S["http"]["spotify_retries"],
        status_retries=3,
        status_forcelist=(500, 502, 503, 504),
    )
    return never_sleep_on_429(client)


def never_sleep_on_429(client: spotipy.Spotify) -> spotipy.Spotify:
    """Make a 429 reach our code instead of sleeping inside urllib3.

    urllib3's Retry honors a Retry-After header on 429 even when 429 is not in
    status_forcelist, and spotipy offers no switch for it. Spotify has answered with
    Retry-After of 12-24 hours, which froze whole runs. Here the 429 surfaces as a
    SpotifyException; sp_cached() then waits briefly or stops searching.
    """
    retry = Retry(
        total=client.retries,
        connect=None,
        read=False,
        allowed_methods=frozenset(["GET", "POST", "PUT", "DELETE"]),
        status=client.status_retries,
        backoff_factor=client.backoff_factor,
        status_forcelist=client.status_forcelist,
        respect_retry_after_header=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    client._session.mount("http://", adapter)
    client._session.mount("https://", adapter)
    return client


class RateLimited(Exception):
    """Spotify asked us to wait too long; stop searching and use what we have."""


SPOTIFY = {"cache": None, "limited": False, "calls": 0}


def sp_cached(key: str, ttl_days: float, fn):
    """Run a Spotify read through the JSON cache, and stop cleanly on long rate limits."""
    cache = SPOTIFY["cache"]
    if cache is not None:
        hit = cache.get(key, ttl_days)
        if hit is not None:
            return hit
    if SPOTIFY["limited"]:
        raise RateLimited()
    for attempt in (1, 2):
        try:
            SPOTIFY["calls"] += 1
            value = fn()
            break
        except spotipy.SpotifyException as exc:
            if exc.http_status != 429:
                raise
            headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
            wait = int(headers.get("retry-after") or 5)
            if wait > S["rate_limits"]["spotify_max_wait_s"] or attempt == 2:
                SPOTIFY["limited"] = True
                log(f"Spotify asked to pause for {wait // 60} min; using the candidates found so far", 1)
                raise RateLimited() from exc
            time.sleep(wait + 1)
    if cache is not None:
        cache.put(key, value)
    return value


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
        page = sp.playlist_items(playlist_id, limit=100, offset=offset, additional_types=("track", "episode"))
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


def looks_like_blend(pl: dict) -> bool:
    """Heuristic: Spotify Blends say 'blend' in the name/description (e.g. 'A blend of ...')."""
    text = f"{pl.get('name') or ''} {pl.get('description') or ''}".lower()
    return "blend" in text


def is_protected(pl: dict | None) -> bool:
    """Blends and collaborative playlists are never merged, hidden or unfollowed."""
    return bool(pl) and (bool(pl.get("collaborative")) or looks_like_blend(pl))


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
