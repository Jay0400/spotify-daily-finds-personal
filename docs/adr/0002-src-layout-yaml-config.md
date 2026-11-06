# 0002. Package in a src layout, YAML config with a personal overlay, tests and CI

| Field | Value |
|---|---|
| Status | Accepted |
| Date | 2026-11-06 |
| Deciders | Jay0400 |

## Context

An audit of v0.1.0 found:

- **Config hard-coded in source.** Defaults lived in a `DEFAULTS` dict in `daily_finds.py`. The inbox name, provider URLs and models, timeouts, Last.fm/Reddit/ntfy URLs, tag lists, regexes, sleeps and cache lifetimes were constants spread across three scripts. Changing one meant editing code. Personal values and shared defaults were mixed.
- **No tests.** CI only ran the jobs against Spotify. Every change needed a manual dry run on a real account. Nothing caught a broken import or a changed filter rule.
- **Shared code split across scripts that imported each other.** `daily_finds.py` and `nightly_sort.py` imported `spotify_makeover.py` for auth and logging, and `nightly_sort.py` imported `daily_finds.py` for the Last.fm client and the ranker. A change in one script could break the others. Every job needed the makeover's dependencies.
- **Loose files at the repo root.** Settings, state, logs, caches and backups sat next to the code, each with its own name and ignore rule.
- **Unpinned dependencies**, and workflows that pushed to a hard-coded `main`.

Constraints: one person maintains it; each user runs a single deployment (their own copy on GitHub Actions, or their own computer); no containers, servers or infrastructure; the docs audience is developers with 1 to 3 years of experience.

## Decision

1. **One installable package in a `src/` layout:** `src/dailyfinds/`, with shared modules (`config`, `log`, `util`, `spotify`, `cache`, `lastfm`, `llm`, `notify`) and three job modules (`daily_finds`, `nightly_sort`, `makeover`). Jobs never import each other. Each job has a `main()` and a console script in `pyproject.toml` (`daily-finds`, `nightly-sort`, `spotify-makeover`).
2. **YAML config with one overlay:**
   - `configs/base.yaml` holds every default and every tunable value, in sections (`finds`, `sort`, `llm`, `discovery`, `endpoints`, `http`, `rate_limits`, `cache_days`, `covers`, `paths`). Committed and reviewed.
   - `configs/settings.yaml` (optional) holds one user's overrides, same structure, deep-merged.
   - `DAILYFINDS_SETTINGS` selects another overlay file for another environment. `DAILYFINDS_HOME` selects another repo root.
   - Genre playlists and routes move to `configs/genres.yaml` (JSON still accepted).
   - Secrets stay in `.env` and GitHub secrets only.
3. **All runtime files under `state/`**, git-ignored except the two history files the bots commit.
4. **Tests and checks:** offline unit tests in `tests/unit/` (pytest, fakes for Spotify and HTTP); `ci.yml` with ruff, pytest on Python 3.11 and 3.12, a `--help` smoke test and gitleaks; pre-commit hooks; `scripts/setup.sh` and `scripts/check.sh`; exact pins in `requirements*.txt`.
5. **Workflows push to `${{ github.ref_name }}`** instead of `main`.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| Keep flat scripts, add tests around them | Smallest change; same commands | Scripts still import each other; tests must import whole scripts with their side effects; config still in code |
| Package + one base YAML + one personal overlay (chosen) | Clear module boundaries; every value in one reviewed file; personal values separate; testable; one install command | Package must be installed (editable) before use; commands and paths change for existing users |
| Package + full `dev` / `staging` / `prod` config files and an `infra/` folder | Familiar pattern for services | Rejected: there is a single deployment per user and no containers or servers. Extra files would be empty or duplicated. An overlay picked with `DAILYFINDS_SETTINGS` covers the rare second environment. |
| Config in environment variables only | No YAML parser | Long lists (tags, subreddits) and regexes are awkward in env vars; no comments; hard to review |

## Consequences

- Positive: every tunable value is documented in one file; personal config never needs a code change; shared helpers have one home; 65 offline tests and lint run on every push and PR; secrets are scanned before commit and in CI; the workflows work with any default branch name.
- Negative: existing users must move `finds_config.json` keys into `configs/settings.yaml` (sectioned, `sort_min_confidence` became `sort.min_confidence`), rename `makeover_config.json` to `configs/genres.yaml`, move state files under `state/`, and use the new commands. The Windows PowerShell runner script was removed; scripts are POSIX sh. A misspelled overlay key is ignored silently.
- Follow-up: settings schema validation; create `state/` sub-folders in the makeover; update leftover old paths in makeover messages. See [GAPS.md](../GAPS.md).

## References

- `pyproject.toml` (`[project.scripts]`, ruff, pytest)
- `src/dailyfinds/config.py` (`settings`, `deep_merge`, `path`, `load_genres`)
- `configs/base.yaml`, `configs/genres.example.yaml`
- `.github/workflows/ci.yml`, `.pre-commit-config.yaml`, `scripts/`
- [REPO_STRUCTURE.md](../REPO_STRUCTURE.md), [CONFIGURATION.md](../CONFIGURATION.md)
- [CHANGELOG.md](../../CHANGELOG.md), version 0.2.0
