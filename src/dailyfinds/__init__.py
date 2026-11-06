"""Spotify daily finds: discovery playlist, nightly genre sort, library makeover."""

__version__ = "0.2.0"

import sys as _sys

# Playlist names use symbols like ⋆ that some Windows consoles can't encode: print them anyway.
for _stream in (_sys.stdout, _sys.stderr):
    if hasattr(_stream, "reconfigure") and (_stream.encoding or "").lower() not in ("utf-8", "utf8"):
        _stream.reconfigure(errors="replace")
