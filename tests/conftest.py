"""Tests run on configs/base.yaml only, never on your personal configs/settings.yaml."""

import os

os.environ["DAILYFINDS_SETTINGS"] = "configs/__tests_use_base_only__.yaml"
for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "NTFY_TOPIC"):
    os.environ.pop(key, None)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_error_list():
    """Jobs collect errors in a module-level list; start every test with it empty."""
    from dailyfinds import log

    log.ERRORS.clear()
    yield
    log.ERRORS.clear()
