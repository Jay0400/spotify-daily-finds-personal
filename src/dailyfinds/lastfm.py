"""Last.fm client: listener counts, tags, similar artists, top tracks (cached)."""

from __future__ import annotations

import json
import time

import requests

from .cache import Cache
from .config import settings

S = settings()


class LastFM:
    def __init__(self, key: str, cache: Cache):
        self.key, self.cache = key, cache
        self.url = S["endpoints"]["lastfm"]
        self.days = S["cache_days"]

    def _call(self, method: str, ttl: float, **params) -> dict | None:
        ck = f"lfm:{method}:{json.dumps(params, sort_keys=True)}"
        hit = self.cache.get(ck, ttl)
        if hit is not None:
            return hit
        resp = requests.get(
            self.url,
            params={"method": method, "api_key": self.key, "format": "json", **params},
            headers={"User-Agent": S["http"]["user_agent"]},
            timeout=S["http"]["timeout_s"],
        )
        time.sleep(S["rate_limits"]["lastfm_gap_s"])  # Last.fm allows ~5 req/s
        data = resp.json() if resp.content else {}
        if data.get("error") == 6:  # artist not found: normal, cache the miss
            self.cache.put(ck, {})
            return {}
        if not resp.ok or "error" in data:
            raise RuntimeError(f"Last.fm {method}: {data.get('message') or resp.status_code}")
        self.cache.put(ck, data)
        return data

    def similar(self, artist: str, limit: int) -> list[tuple[str, float]]:
        d = (
            self._call(
                "artist.getsimilar", self.days["lastfm_artist"], artist=artist, limit=limit, autocorrect=1
            )
            or {}
        )
        return [(a["name"], float(a.get("match", 0))) for a in d.get("similarartists", {}).get("artist", [])]

    def info(self, artist: str) -> dict:
        d = self._call("artist.getinfo", self.days["lastfm_artist"], artist=artist, autocorrect=1) or {}
        a = d.get("artist") or {}
        tags = [t["name"] for t in (a.get("tags") or {}).get("tag", [])][:5]
        listeners = int((a.get("stats") or {}).get("listeners") or 0) or None
        return {"listeners": listeners, "tags": tags}

    def tag_artists(self, tag: str, page: int = 1, limit: int = 50) -> list[str]:
        d = self._call("tag.gettopartists", self.days["lastfm_tag"], tag=tag, page=page, limit=limit) or {}
        return [a["name"] for a in d.get("topartists", {}).get("artist", [])]

    def top_tracks(self, artist: str, limit: int = 4) -> list[str]:
        d = (
            self._call(
                "artist.gettoptracks", self.days["lastfm_artist"], artist=artist, limit=limit, autocorrect=1
            )
            or {}
        )
        return [t["name"] for t in d.get("toptracks", {}).get("track", [])]
