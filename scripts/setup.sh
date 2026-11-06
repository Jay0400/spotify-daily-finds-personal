#!/bin/sh
# Create .venv, install the pinned dependencies + dev tools, install the package and git hooks.
# Usage: scripts/setup.sh            (run from anywhere; Mac, Linux, Windows Git Bash/WSL)
set -eu
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
command -v "$PY" >/dev/null 2>&1 || PY=python
[ -d .venv ] || "$PY" -m venv .venv
if [ -x .venv/bin/python ]; then VPY=.venv/bin/python; else VPY=.venv/Scripts/python.exe; fi

"$VPY" -m pip install -q --upgrade pip
"$VPY" -m pip install -q -r requirements-dev.txt
"$VPY" -m pip install -q --no-deps -e .
"$VPY" -m pre_commit install >/dev/null 2>&1 || echo "note: pre-commit hooks not installed (not a git repo?)"

[ -f .env ] || { cp .env.example .env; echo "created .env from .env.example: fill in your keys"; }
[ -f configs/genres.yaml ] || echo "next: copy configs/genres.example.yaml to configs/genres.yaml and edit it"
echo "done. Activate with: . .venv/bin/activate   (Windows: .venv\Scripts\activate)"
