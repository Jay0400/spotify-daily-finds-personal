# Repository structure (handover)

What lives where, where new code goes, how config works, and how changes get merged. Read this before your first pull request.

## What lives where

```text
.
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                   # on push/PR: job "check" (3.11, 3.12): ruff, pytest, --help; job "secrets": gitleaks
│   │   ├── daily-finds.yml          # 5 overnight crons + manual; daily-finds --once-per-day; commits state/
│   │   └── nightly-sort.yml         # cron 18:00 UTC + manual; runs nightly-sort; commits state/
│   ├── CODEOWNERS                   # who must review each path
│   └── pull_request_template.md     # summary, how tested, config changes, rollback plan
├── configs/
│   ├── base.yaml                    # ALL defaults, every job. Shared, reviewed. No personal values.
│   ├── genres.example.yaml          # example genre config (also validated by a test)
│   ├── settings.yaml                # yours, optional: overrides of base.yaml (not in upstream)
│   └── genres.yaml                  # yours: masters + routes (not in upstream)
├── docs/
│   ├── adr/                         # design decisions; copy 0000-template.md
│   └── *.md                         # setup, architecture, configuration, operations, ...
├── scripts/                         # POSIX sh; on Windows run from Git Bash or WSL
│   ├── setup.sh                     # .venv + pinned deps + dev tools + editable package + hooks + .env
│   ├── check.sh                     # ruff check, ruff format --check, pytest, --help of all commands
│   └── push-spotify-token.sh        # .spotify_token_cache -> SPOTIFY_TOKEN_CACHE secret (needs gh)
├── src/dailyfinds/                  # the only Python package
│   ├── __init__.py                  # __version__; makes console output safe on Windows
│   ├── config.py                    # ROOT, .env loading, settings() overlay, path(), load_genres()
│   ├── log.py                       # log, header, record_error, finish
│   ├── util.py                      # norm, song_key(s), parse_date, chunks
│   ├── spotify.py                   # SCOPES, get_spotify, sp_cached, playlist/item helpers, covers
│   ├── cache.py                     # Cache (state/cache.json)
│   ├── lastfm.py                    # LastFM client
│   ├── llm.py                       # pick_ranker, chat, extract_json (shared by both jobs)
│   ├── notify.py                    # ntfy
│   ├── daily_finds.py               # JOB: daily-finds
│   ├── nightly_sort.py              # JOB: nightly-sort
│   └── makeover.py                  # JOB: spotify-makeover
├── state/                           # runtime data; git-ignored except the two history files
│   ├── finds_history.json           # committed by the bot
│   ├── sort_state.json              # committed by the bot
│   ├── logs/                        # one JSON per daily run (force-added by the bot)
│   ├── cache.json                   # API cache (Actions cache in CI)
│   ├── backups/                     # makeover audit, track dump, preview, cleanup log
│   └── covers/                      # makeover covers
├── tests/
│   ├── conftest.py                  # forces base.yaml only; clears ranker keys
│   └── unit/test_*.py               # offline tests with fakes for Spotify and HTTP
├── .editorconfig                    # UTF-8, LF, 4 spaces (2 for yml/yaml/json/md)
├── .env.example                     # copy to .env (secrets; never committed)
├── .gitattributes                   # LF line endings, binary images
├── .gitignore
├── .pre-commit-config.yaml          # large files, YAML/TOML, whitespace, LF, private keys, ruff, gitleaks
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE                          # MIT
├── README.md
├── pyproject.toml                   # package metadata, [project.scripts], ruff, pytest
├── requirements.txt                 # exact runtime pins (CI and jobs install these)
└── requirements-dev.txt             # + pre-commit, pytest, ruff (pinned)
```

## Where to put new code

| You are adding | Put it in | Also |
|---|---|---|
| A helper used by more than one job | The shared module it belongs to (`spotify.py`, `util.py`, `llm.py`, ...), or a new module in `src/dailyfinds/` | A unit test in `tests/unit/` |
| A helper used by one job only | That job's module | Move it to a shared module when a second job needs it. Jobs never import each other. |
| A new external service client | New module in `src/dailyfinds/` (like `lastfm.py`) | URL, timeouts and rate limits in `configs/base.yaml` (`endpoints`, `http`, `rate_limits`); key name in `.env.example` |
| A tunable value (number, list, name, URL, regex) | `configs/base.yaml`, in the right section, with a comment | Row in [CONFIGURATION.md](CONFIGURATION.md) |
| A secret | `.env.example` (name only, empty value) and GitHub secrets | Workflow `env:` line if CI needs it; row in [CONFIGURATION.md](CONFIGURATION.md#environment-variables) |
| A new runtime file | Under `state/`, with a key in `paths` | `.gitignore` already ignores `state/*`; add an exception only if the bot must commit it |
| A design change | `docs/adr/NNNN-title.md` (copy `0000-template.md`) | Link it from the PR |

### Adding a new job

1. Create `src/dailyfinds/<job>.py` with a `main() -> int` that parses flags with `argparse` (`prog="<command>"`), supports `--dry-run`, wraps the work in `try/except`, calls `record_error` for non-fatal problems and returns `finish("<job>")`.
2. Register the command in `pyproject.toml`:

   ```toml
   [project.scripts]
   my-job = "dailyfinds.my_job:main"
   ```

   Then reinstall: `pip install --no-deps -e .`.
3. Put its settings in a new section of `configs/base.yaml` and any state file under `paths`.
4. Add tests in `tests/unit/test_<job>.py`, and the command to the `Commands start` step of `ci.yml` and the loop in `scripts/check.sh`.
5. If it runs on a schedule, add `.github/workflows/<job>.yml`: copy `nightly-sort.yml`, keep `concurrency: spotify-state`, gate the job with `if: vars.<JOB>_ENABLED == 'true'`, install with `pip install -r requirements.txt && pip install --no-deps -e .`, and commit only its `state/` file.
6. Document it: README table, [CONFIGURATION.md](CONFIGURATION.md), [OPERATIONS.md](OPERATIONS.md), CHANGELOG.

## How configuration works

```mermaid
flowchart LR
  B["configs/base.yaml<br/>(shared defaults)"] --> M{{deep merge}}
  O["overlay:<br/>$DAILYFINDS_SETTINGS<br/>else configs/settings.yaml"] --> M
  M --> S["settings()"]
  E[".env / GitHub secrets"] --> ENV["environment"]
```

| Layer | Purpose | Who edits it |
|---|---|---|
| `configs/base.yaml` | Every default and every tunable value. The single source of truth for keys. | Anyone, through a reviewed PR |
| `configs/settings.yaml` | One user's overrides, same structure, only changed keys. | The owner of a private copy |
| `DAILYFINDS_SETTINGS=<file>` | Another overlay for another environment (a test account, a staging copy). Replaces `settings.yaml` for that run. | Whoever runs it |
| `DAILYFINDS_HOME=<folder>` | Another repo root (tests and unusual installs). | Rarely needed |
| `.env` / GitHub secrets | Secrets only. Never in YAML. | The owner |

Rules: dicts merge key by key; lists and other values replace. There is no schema check, so add new keys to `base.yaml` first ([GAPS.md](GAPS.md), G8).

## Branch strategy

| Branch | Rule |
|---|---|
| `main` | Protected in the upstream repo. Changes only through pull requests. Always releasable. |
| `feat/<short-name>` | New features |
| `fix/<short-name>` | Bug fixes |
| `docs/<short-name>` | Documentation only |

- Branch from the latest `main`. Keep branches short-lived.
- Merge with **squash merge**. The squash commit message is the PR title (imperative, for example `Add tag discovery fallback`).
- Bots commit only `state/` files, directly to the branch the workflow ran on (the default branch for scheduled runs). Humans never edit `state/` in a PR.
- In a personal copy that runs the jobs, the bots must be able to push to the default branch. A "require pull request" rule there blocks them ([GAPS.md](GAPS.md), G21).
- Releases: bump `version` in `pyproject.toml` and `__version__` in `src/dailyfinds/__init__.py`, move CHANGELOG entries from `Unreleased` to the new version, tag `vX.Y.Z`.

## Pull request review rules

| Rule | Detail |
|---|---|
| Code owner review | `.github/CODEOWNERS` assigns every path to `@Jay0400`. One approving review from a code owner is required. |
| Required checks | `check (3.11)`, `check (3.12)` and `secrets` from `ci.yml` must pass. |
| Dry-run evidence | Any change to a job module, a shared module it uses, `configs/base.yaml` or a job workflow needs the summary lines of a `daily-finds --dry-run` and/or `nightly-sort --dry-run` against your own account, pasted in the PR (no personal data). Makeover changes need `spotify-makeover --execute --dry-run`. |
| PR template | Fill in every section: summary, what changed, how tested, config changes, rollback plan. |
| Docs | A change that adds or renames a key, flag, path, secret or command updates the docs in the same PR. |
| Scope | One topic per PR. No `state/`, `configs/settings.yaml` or `configs/genres.yaml` in PRs. |

## Do's and don'ts

| Do | Don't |
|---|---|
| Put every tunable value in `configs/base.yaml` | Hard-code URLs, names, limits or regexes in `src/` |
| Keep secrets in `.env` and GitHub secrets | Put a key, token, ntfy topic or playlist id in YAML, code, tests or a PR |
| Run `scripts/check.sh` before you push | Push with `--no-verify` to skip hooks |
| Test with fakes; keep tests offline | Call Spotify, Last.fm, Reddit or an LLM from a test |
| Use `--dry-run` against your own account for job changes | Write to Spotify in `--dry-run` |
| Use `record_error()` and keep going when one source fails | Let one failing feed or playlist stop the run |
| Make old playlists private by default | Delete anything, or touch Liked Songs, Blends or collaborative playlists |
| Add an ADR for a design change | Rewrite history on `main` |
