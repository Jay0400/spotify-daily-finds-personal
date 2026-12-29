"""Deezer client: fan counts, related artists, top tracks (free, no key, cached).

Stands in for Last.fm, whose artist.getsimilar and artist.getinfo now need a paid Pro account.
Same methods as the old Last.fm client, so discovery code did not change: `listeners` is
Deezer's fan count (much smaller numbers than Last.fm listeners) and `tags` is always empty.
"""

from __future__ import annotations

import json
import time

import requests

from .cache import Cache
from .config import settings
from .util import norm

S = settings()


class Deezer:
    name = "Deezer"

    def __init__(self, cache: Cache):
        self.cache = cache
        self.url = S["endpoints"]["deezer"].rstrip("/")
        self.days = S["cache_days"]["deezer_artist"]

    def _get(self, path: str, **params) -> dict:
        ck = f"dz:{path}:{json.dumps(params, sort_keys=True)}"
        hit = self.cache.get(ck, self.days)
        if hit is not None:
            return hit
        resp = requests.get(
            f"{self.url}/{path}",
            params=params,
            headers={"User-Agent": S["http"]["user_agent"]},
            timeout=S["http"]["timeout_s"],
        )
        time.sleep(S["rate_limits"]["deezer_gap_s"])  # Deezer allows 50 requests / 5 s
        resp.raise_for_status()
        data = resp.json() if resp.content else {}
        if "error" in data:
            raise RuntimeError(f"Deezer {path}: {data['error'].get('message') or data['error']}")
        self.cache.put(ck, data)
        return data

    def _artist(self, artist: str) -> dict | None:
        """The real artist for a name: same name, most fans (search also returns tiny copies)."""
        found = self._get("search/artist", q=artist, limit=10).get("data") or []
        same = [a for a in found if norm(a.get("name", "")) == norm(artist)]
        return max(same, key=lambda a: a.get("nb_fan") or 0) if same else None

    def similar(self, artist: str, limit: int) -> list[tuple[str, float]]:
        a = self._artist(artist)
        if not a:
            return []
        rel = (self._get(f"artist/{a['id']}/related", limit=limit).get("data") or [])[:limit]
        n = max(len(rel), 1)
        return [(r["name"], 1 - i / n) for i, r in enumerate(rel)]  # list order = closeness

    def info(self, artist: str) -> dict:
        a = self._artist(artist)
        return {"listeners": (a or {}).get("nb_fan") or None, "tags": []}

    def tag_artists(self, tag: str, page: int = 1, limit: int = 50) -> list[str]:
        return []  # Deezer has no genre tags per artist

    def top_tracks(self, artist: str, limit: int = 4) -> list[str]:
        a = self._artist(artist)
        if not a:
            return []
        top = self._get(f"artist/{a['id']}/top", limit=limit).get("data") or []
        return [t["title"] for t in top[:limit]]
