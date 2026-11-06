# Contributing

This is a private, single-owner project. These rules keep changes safe for a job that edits a real Spotify account every morning.

## Setup

```powershell
git clone https://github.com/Jay0400/spotify-daily-finds.git
cd spotify-daily-finds
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # fill it in; delete lines you leave empty
```

## Branches and PRs

| Rule | Why |
|---|---|
| `main` is the only long-lived branch. | The workflow runs from `main`. |
| The bot commits to `main` daily (`daily finds YYYY-MM-DD`). Always `git pull --rebase` before pushing. | Avoids rejected pushes and history conflicts. |
| Work on a branch: `git switch -c feature/<short-name>` or `fix/<short-name>`. | Keeps `main` runnable. |
| Open a PR: `gh pr create --fill`. | One place to review the diff. |
| Do not edit `finds_history.json`, `finds_log/` or `sort_state.json` in feature branches. | The bot owns them. |
| When you change master names in `makeover_config.json`, update `GENRE_RULES` in `nightly_sort.py` in the same PR. | The AI sort prompt names masters in plain text. |

## Before you open a PR

There are no automated tests or linters. Run these by hand:

```powershell
python -m py_compile spotify_makeover.py daily_finds.py nightly_sort.py
python spotify_makeover.py --help
python daily_finds.py --help
python nightly_sort.py --help
python daily_finds.py --dry-run          # real API calls, no Spotify writes
python daily_finds.py --dry-run --no-llm # same, heuristic ranking
python nightly_sort.py --dry-run         # real API calls, no Spotify writes, state not saved
```

For makeover changes:

```powershell
python spotify_makeover.py --execute --dry-run   # writes sort_preview.json only
```

Then check:

- [ ] `git status` shows no `.env`, `.spotify_token_cache`, `my_library_*.json`, `cleanup_log.json` or `sort_preview.json`.
- [ ] No API key, token or ntfy topic appears in the diff (`git diff --cached`).
- [ ] New settings have a default in `DEFAULTS` and a row in [CONFIGURATION.md](CONFIGURATION.md).
- [ ] New env vars are in `.env.example` (empty, comment on its own line) and, if needed in the cloud, in the workflow `env:` block and [DEPLOYMENT.md](DEPLOYMENT.md).
- [ ] [CHANGELOG.md](CHANGELOG.md) has an entry under `Unreleased`.
- [ ] A design change has an ADR in [adr/](adr/).

## Code conventions (as used in the code today)

| Convention | Example |
|---|---|
| Standalone scripts; shared helpers live in `spotify_makeover.py` (imported as `sm`) and `daily_finds.py` (imported as `df` by `nightly_sort.py`). | `sm.fetch_all_playlists(sp)`, `df.pick_ranker(cfg)` |
| Logging with `log(msg, indent)` and `header(title)`; no `logging` module. | `header("3/5 filtering")` |
| Errors are recorded, not raised, when one source fails. | `record_error(f"r/{sub} feed", exc)` |
| `finish(step)` prints the error summary and returns the exit code. | `return sm.finish("daily finds")` |
| `from __future__ import annotations` and built-in generics. | `def x() -> list[dict]:` |
| JSON files written with `ensure_ascii=False`, UTF-8. | `save_json(path, data)` |
| Small dependency set. Prefer `requests` over new SDKs. | Free rankers use raw HTTP. |
| Never write to Spotify in `--dry-run`. | Guarded in `main()` |
| Never modify Blends, collaborative playlists or Liked Songs. | `is_protected()` |

## Commit messages

Short imperative summary, as in the existing history (`Fit Groq free tier, always fill to playlist size, ...`). Add a body for anything non-obvious.

## Docs

Update docs in the same PR as the code. The code is the source of truth; if a doc and the code disagree, fix the doc.
