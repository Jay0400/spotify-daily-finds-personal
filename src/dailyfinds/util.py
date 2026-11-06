"""Small text/date helpers shared by the jobs."""

from __future__ import annotations

import re
from datetime import date, datetime


def norm(s: str) -> str:
    return re.sub(r"[^\w]+", " ", (s or "").casefold()).strip()


def song_key(artist: str, title: str) -> str:
    title = re.sub(r"\s*[\(\[].*?[\)\]]", "", title or "")  # drop (feat. x) / [prod. y]
    title = re.sub(r"\s+-\s+.*$", "", title)  # drop " - From X" / " - Remastered"
    return f"{norm(artist)}|{norm(title)}"


def song_keys(artists: list[str], title: str) -> set[str]:
    """One key per credited artist, so 'A, B - Song' matches 'B, A - Song'."""
    return {song_key(a, title) for a in artists if a}


def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    for fmt, n in (("%Y-%m-%d", 10), ("%Y-%m", 7), ("%Y", 4)):
        try:
            return datetime.strptime(s[:n], fmt).date()
        except ValueError:
            continue
    return None


def chunks(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i : i + n]
