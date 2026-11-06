"""Tiny JSON cache with per-entry lifetimes (state/cache.json)."""

from __future__ import annotations

import time
from pathlib import Path

from .config import load_json, save_json, settings


class Cache:
    """Tiny JSON cache with per-entry TTL, so Last.fm isn't hammered every day."""

    def __init__(self, path: Path):
        self.path = path
        self.data = load_json(path, {})

    def get(self, key: str, ttl_days: float):
        hit = self.data.get(key)
        if hit and time.time() - hit["t"] < ttl_days * 86400:
            return hit["v"]
        return None

    def put(self, key: str, value) -> None:
        self.data[key] = {"t": time.time(), "v": value}

    def save(self) -> None:
        cutoff = time.time() - settings()["cache_days"]["max_age"] * 86400
        self.data = {k: v for k, v in self.data.items() if v["t"] > cutoff}
        save_json(self.path, self.data)
