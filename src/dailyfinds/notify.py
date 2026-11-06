"""Phone notifications through ntfy.sh."""

from __future__ import annotations

import os

import requests

from .config import settings
from .log import log, record_error

S = settings()


def notify(title: str, message: str, click: str | None = None, tags: str = "headphones") -> None:
    """Phone push via ntfy.sh (free, no account). Set NTFY_TOPIC to a hard-to-guess name and
    subscribe to the same topic in the ntfy app. Anyone who knows the topic can read it."""
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return
    body = {"topic": topic, "title": title, "message": message, "tags": [tags]}
    if click:
        body["click"] = click
    try:
        requests.post(S["endpoints"]["ntfy"], json=body, timeout=S["http"]["timeout_s"]).raise_for_status()
        log("sent phone notification", 1)
    except Exception as exc:
        record_error("ntfy notification", exc)
