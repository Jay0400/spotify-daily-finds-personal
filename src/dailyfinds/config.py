"""Paths, .env loading and settings.

Settings = configs/base.yaml (shared defaults) overlaid with configs/settings.yaml (yours).
Set DAILYFINDS_SETTINGS to use a different overlay file, and DAILYFINDS_HOME to point at a
different repo root (tests use both).
"""

from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import yaml


def _find_root() -> Path:
    if os.environ.get("DAILYFINDS_HOME"):
        return Path(os.environ["DAILYFINDS_HOME"])
    checkout = Path(__file__).resolve().parents[2]
    if (checkout / "configs" / "base.yaml").exists():  # editable install / source checkout
        return checkout
    return Path.cwd()  # installed as a regular package: run it from the repo folder


ROOT = _find_root()
CONFIG_DIR = ROOT / "configs"
BASE_SETTINGS = CONFIG_DIR / "base.yaml"
USER_SETTINGS = CONFIG_DIR / "settings.yaml"
ENV_PATH = ROOT / ".env"
TOKEN_CACHE = ROOT / ".spotify_token_cache"


def load_env(path: Path = ENV_PATH) -> None:
    """Minimal .env parser: KEY=VALUE lines, # comments, optional quotes, optional 'export'."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif value.startswith("#"):
            value = ""  # "KEY=   # comment" means no value
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def deep_merge(base: dict, over: dict) -> dict:
    """Dicts merge key by key; any other value in `over` replaces the one in `base`."""
    out = dict(base)
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


@lru_cache(maxsize=1)
def settings() -> dict:
    data = load_yaml(BASE_SETTINGS)
    overlay = Path(os.environ.get("DAILYFINDS_SETTINGS") or USER_SETTINGS)
    if not overlay.is_absolute():
        overlay = ROOT / overlay
    if overlay.exists():
        data = deep_merge(data, load_yaml(overlay))
    return data


def path(name: str) -> Path:
    """A file or folder from the `paths` section, relative to the repo root."""
    return ROOT / settings()["paths"][name]


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def load_genres(file: Path | None = None) -> dict:
    """Genre playlists ("masters") and routing rules, from YAML (or JSON).

    masters:            [{name, description, pinterest_search_query?, source_playlist_ids?}]
    sort_playlist_ids:  mixed playlists: songs routed only by the rules below
    unfollow_playlist_ids: followed playlists to drop without merging
    artist_routes:      {"Artist Name": "master name"}      beats the playlist default
    track_routes:       {"spotify:track:...": "master name"} beats everything
    genre_rules:        ["- \"master\" is ...", ...]          hints for the nightly sort's AI
    Keys starting with "_" in the route maps are ignored (use them for examples/comments).
    """
    file = file or path("genres")
    if not file.exists():
        sys.exit(f"Genre config not found: {file} (copy configs/genres.example.yaml)")
    text = file.read_text(encoding="utf-8")
    data = json.loads(text) if file.suffix == ".json" else (yaml.safe_load(text) or {})
    masters = data.get("masters")
    if not isinstance(masters, list) or not masters:
        sys.exit(f"{file}: expected a non-empty 'masters' list")
    names, default_of = set(), {}
    for i, m in enumerate(masters):
        for key in ("name", "description"):
            if key not in m:
                sys.exit(f"{file}: master #{i + 1} is missing '{key}'")
        if m["name"] in names:
            sys.exit(f"{file}: duplicate master name {m['name']!r}")
        names.add(m["name"])
        m["source_playlist_ids"] = list(m.get("source_playlist_ids") or [])
        for src in m["source_playlist_ids"]:
            if src in default_of:
                sys.exit(f"{file}: playlist {src} is a source of both {default_of[src]!r} and {m['name']!r}")
            default_of[src] = m["name"]
    cfg = {
        "masters": masters,
        "sort_playlist_ids": list(data.get("sort_playlist_ids") or []),
        "unfollow_playlist_ids": list(data.get("unfollow_playlist_ids") or []),
        "artist_routes": {
            k: v for k, v in (data.get("artist_routes") or {}).items() if not k.startswith("_")
        },
        "track_routes": {k: v for k, v in (data.get("track_routes") or {}).items() if not k.startswith("_")},
    }
    rules = data.get("genre_rules") or []
    cfg["genre_rules"] = "\n".join(rules) if isinstance(rules, list) else str(rules)
    for kind in ("artist_routes", "track_routes"):
        for key, target in cfg[kind].items():
            if target not in names:
                sys.exit(f"{file}: {kind}[{key!r}] points to unknown master {target!r}")
    return cfg
