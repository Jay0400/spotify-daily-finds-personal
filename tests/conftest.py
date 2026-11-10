"""Tests run on configs/base.yaml only, never on your personal configs/settings.yaml."""

import os

os.environ["DAILYFINDS_SETTINGS"] = "configs/__tests_use_base_only__.yaml"
for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "NTFY_TOPIC"):
    os.environ.pop(key, None)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_slate(monkeypatch):
    """Every test starts with no API keys in the env and an empty error list."""
    from dailyfinds import log

    for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "NTFY_TOPIC"):
        monkeypatch.delenv(key, raising=False)
    log.ERRORS.clear()
    yield
    log.ERRORS.clear()
