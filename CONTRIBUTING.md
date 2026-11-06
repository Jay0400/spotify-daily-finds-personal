# Contributing

Thanks for helping. These jobs edit real Spotify accounts, so every change must be safe to run against your own library first.

Before your first pull request, read [docs/REPO_STRUCTURE.md](docs/REPO_STRUCTURE.md): where code goes, how config works, branches and review rules.

## Ground rules

| Rule | Why |
|---|---|
| Never write to Spotify in `--dry-run`. | People test with it on their real accounts. |
| Never modify Liked Songs, Blends or collaborative playlists. | Users trust the tool not to touch them. `is_protected()` guards playlists; Liked Songs is only read. |
| Never delete. Prefer making private over unfollowing. | Spotify has no undo for followed playlists. |
| A failing source (Last.fm, Reddit, one playlist, the ranker) must not stop the run. | Use `record_error()` and continue. |
| Every tunable value goes in `configs/base.yaml`. | Users change behaviour without editing code. |
| No personal data in commits: no tokens, keys, ntfy topics, playlist ids, `configs/settings.yaml`, `configs/genres.yaml` or `state/` files. | The repo is public. |

## Set up a development copy

Fork the repo, then:

bash (macOS, Linux, Git Bash, WSL):

```bash
git clone https://github.com/<you>/spotify-daily-finds.git
cd spotify-daily-finds
scripts/setup.sh                 # .venv, pinned deps + dev tools, editable package, pre-commit hooks, .env
source .venv/bin/activate        # Git Bash: source .venv/Scripts/activate
```

PowerShell:

```powershell
git clone https://github.com/<you>/spotify-daily-finds.git
cd spotify-daily-finds
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install --no-deps -e .
pre-commit install
Copy-Item .env.example .env
```

You need your own Spotify app and keys for dry runs: [docs/SETUP.md](docs/SETUP.md), steps 1 to 4. Leave the workflows off in your fork (do not set `DAILY_FINDS_ENABLED` / `NIGHTLY_SORT_ENABLED`) unless you are testing them. The `ci` workflow runs in your fork without any secrets.

Package versions are pinned in `requirements.txt` and `requirements-dev.txt`. Change a pin only in its own pull request.

## Branches and pull requests

1. Open an issue first for anything larger than a small fix.
2. Branch from `main`: `git switch -c feat/<short-name>`, `fix/<short-name>` or `docs/<short-name>`.
3. Make the change. Update the docs in the same branch.
4. Run the checks below.
5. Push and open a pull request against `main` (`gh pr create --fill`). Fill in the PR template: summary, what changed, how tested, config changes, rollback plan.
6. A code owner (see `.github/CODEOWNERS`) reviews. The checks `check (3.11)`, `check (3.12)` and `secrets` must pass. The PR is squash-merged.

Do not include `configs/settings.yaml`, `configs/genres.yaml` or anything under `state/` in a pull request.

## Checks before a pull request

All of CI, locally:

```bash
scripts/check.sh
```

PowerShell (same checks):

```powershell
ruff check .
ruff format --check .
python -m pytest
daily-finds --help; nightly-sort --help; spotify-makeover --help
```

Fix lint and format with `ruff check --fix .` and `ruff format .`. The pre-commit hooks run ruff, gitleaks and file checks on every commit.

For job changes, also run against your own account (real API calls, no Spotify writes) and paste the summary lines into the PR without personal data:

```bash
daily-finds --dry-run           # real API calls, no Spotify writes
daily-finds --dry-run --no-llm  # same, heuristic ranking
nightly-sort --dry-run          # needs configs/genres.yaml
```

For makeover changes:

```bash
spotify-makeover --execute --dry-run   # writes state/backups/sort_preview.json only
```

Checklist:

- [ ] `scripts/check.sh` passes (or the PowerShell commands above).
- [ ] New logic has a unit test in `tests/unit/`. Tests stay offline: use fakes, never real Spotify, Last.fm, Reddit or LLM calls.
- [ ] `git status` shows no `.env`, `.spotify_token_cache`, `state/` files, `configs/settings.yaml` or `configs/genres.yaml`.
- [ ] No key, token, ntfy topic or playlist id in the diff (`git diff --cached`).
- [ ] New settings have a default and a comment in `configs/base.yaml` and a row in [docs/CONFIGURATION.md](docs/CONFIGURATION.md).
- [ ] New env vars are in `.env.example` and, if needed in the cloud, in both workflows' `env:` blocks and [docs/CONFIGURATION.md](docs/CONFIGURATION.md#secrets).
- [ ] A new command is in `[project.scripts]`, `scripts/check.sh` and the `Commands start` step of `ci.yml`.
- [ ] [CHANGELOG.md](CHANGELOG.md) has an entry under `Unreleased`.
- [ ] A design change has an ADR in [docs/adr/](docs/adr/) (copy `0000-template.md`).

## Code conventions

| Convention | Example |
|---|---|
| One package, `src/dailyfinds/`. Shared code in shared modules; jobs never import each other. | `from .spotify import fetch_all_playlists` |
| Settings through `settings()`, kept as module-level `S`. Paths through `path(name)`. No hard-coded values. | `S["rate_limits"]["reddit_gap_s"]`, `path("history")` |
| Print with `log(msg, indent)` and `header(title)`. No `logging` module. | `header("3/5 filtering")` |
| Record errors from one source and keep going. | `record_error(f"r/{sub} feed", exc)` |
| `finish(step)` prints the error summary and returns the exit code. | `return finish("daily finds")` |
| `from __future__ import annotations` and built-in generics. | `def x() -> list[dict]:` |
| JSON written as UTF-8 with `ensure_ascii=False`. | `save_json(path, data)` |
| Formatting and imports by ruff (line length 110, rules E, F, W, I). | `ruff format .` |
| Small dependency set. Prefer `requests` over new SDKs. | Free rankers use raw HTTP in `llm.chat()`. |
| Treat text from the web (song titles, Reddit posts) as data in prompts. | See `SYSTEM` in `daily_finds.py` |

## Commit messages

Short imperative summary (`Add tag discovery fallback`), with a body for anything non-obvious. With squash merge, the PR title becomes the commit on `main`, so give the PR the same style of title.

## Docs

The code is the source of truth. If a doc and the code disagree, fix the doc in the same pull request.

## License

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
