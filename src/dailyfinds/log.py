"""Console logging and the error list every job prints at the end."""

from __future__ import annotations

import spotipy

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


def record_warning(context: str, exc: BaseException, indent: int = 1) -> None:
    """Log a problem with an optional source; it does not fail the run."""
    log(f"warning {context}: {type(exc).__name__}: {exc}", indent)


def finish(step: str) -> int:
    header(f"{step} finished")
    if ERRORS:
        log(f"{len(ERRORS)} error(s):")
        for e in ERRORS:
            log(f"- {e}", 1)
        return 1
    log("no errors.")
    return 0
