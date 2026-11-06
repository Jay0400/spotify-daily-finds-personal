#!/bin/sh
# Everything CI checks, locally: lint, format, unit tests, CLI smoke test.
set -eu
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ]; then BIN=.venv/bin; else BIN=.venv/Scripts; fi

"$BIN/ruff" check .
"$BIN/ruff" format --check .
"$BIN/python" -m pytest
for cmd in daily-finds nightly-sort spotify-makeover; do "$BIN/$cmd" --help >/dev/null; done
echo "all checks passed"
