# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Daily finds explores a different set of artists every day: a weighted daily rotation over a pool of `niche_pool_size` new-to-you artists, and Last.fm tag pages that rotate (`tag_page_rotation`). Before, the same ~80 artists were checked daily, so the 45-day no-repeat history shrank the playlist (50, 19, 7 songs).
- Top-up rounds (`top_up_rounds`) dig into more of the day's artists until `size` usable songs (max 2 per artist) are left.
- `finds.timezone` defines "today" (history, playlist date, rotation).
- Daily finds runs overnight from 5 cron slots with `--once-per-day`: GitHub started the 08:00 run 6-7 hours late. Each workflow has its own concurrency group, so a waiting daily run can't cancel a waiting nightly sort.

### Added

- `daily-finds --once-per-day`.
- `tzdata` dependency (time zones on Windows).
- End-to-end discovery test with fake Spotify/Last.fm.

## [0.2.0] - 2026-11-06

Repository restructure. Behaviour of the jobs is unchanged unless listed. Migration notes are in [ADR 0002](docs/adr/0002-src-layout-yaml-config.md).

### Changed

- Code moved into one package, `src/dailyfinds/`: shared modules `config`, `log`, `util`, `spotify`, `cache`, `lastfm`, `llm` (ranker choice, chat call and JSON parsing shared by both jobs), `notify`, and job modules `daily_finds`, `nightly_sort`, `makeover`. Jobs no longer import each other.
- Commands are console scripts:

  | Before | Now |
  |---|---|
  | `python daily_finds.py [--dry-run] [--no-llm]` | `daily-finds [--dry-run] [--no-llm]` (or `python -m dailyfinds.daily_finds`) |
  | `python nightly_sort.py ...` | `nightly-sort [--dry-run] [--backfill-days N]` |
  | `python spotify_makeover.py ...` | `spotify-makeover --audit` / `--execute [...]` (same flags) |

- Install: `scripts/setup.sh`, or `pip install -r requirements.txt && pip install --no-deps -e .`.
- Settings: `finds_config.json` (auto-created) is replaced by `configs/base.yaml` (all defaults, committed) plus an optional `configs/settings.yaml` overlay with the same structure. Settings are sectioned: `finds`, `sort`, `llm`, `discovery`, `endpoints`, `http`, `rate_limits`, `cache_days`, `covers`, `paths`. `DAILYFINDS_SETTINGS` selects another overlay; `DAILYFINDS_HOME` another repo root.
- `sort_min_confidence` is now `sort.min_confidence`.
- Values that were fixed in code are now settings in `configs/base.yaml`: inbox name and description, provider URLs, default models and call parameters, `auto` order, timeouts and retries, Last.fm/Reddit/ntfy/Spotify URLs, user agents, generic and South Asian tag lists, film and junk regexes, `[FRESH]`-only subreddits, posts checked per subreddit, sleeps and retry waits, cache lifetimes, cover size, history retention (`finds.recommended_days_kept`, `finds.runs_kept`, `sort.runs_kept`).
- Genre config: `makeover_config.json` is now `configs/genres.yaml` (YAML; JSON still accepted with `--config x.json`). Example: `configs/genres.example.yaml`. `pinterest_search_query` is optional; masters without one get no cover.
- Runtime files moved under `state/`: `finds_history.json`, `sort_state.json`, `.finds_cache.json` → `state/cache.json`, `finds_log/` → `state/logs/`; `my_library_*.json`, `sort_preview.json`, `cleanup_log.json` → `state/backups/`; `covers_preview/` → `state/covers/`.
- Default `finds.subreddits` is `[indieheads, hiphopheads, electronicmusic]`.
- Default `finds.cover_image` is empty (no cover).
- Workflows install the pinned requirements plus the package, run the console scripts, cache `state/cache.json`, commit `state/` files, and push to `${{ github.ref_name }}` instead of `main`.
- Dependencies are pinned exactly in `requirements.txt` (`anthropic`, `ddgs`, `pillow`, `PyYAML`, `requests`, `spotipy`).

### Added

- Unit tests in `tests/unit/` (pytest, offline, fakes for Spotify and HTTP).
- CI workflow `ci.yml`: ruff lint and format check, pytest on Python 3.10 and 3.12, `--help` smoke test, gitleaks secret scan.
- `.pre-commit-config.yaml`: ruff, gitleaks, large-file blocker, private-key check, YAML/TOML checks, whitespace and LF line endings.
- `scripts/setup.sh`, `scripts/check.sh`, `scripts/push-spotify-token.sh`.
- `.gitattributes` (LF), `.editorconfig`, `.github/CODEOWNERS`, `.github/pull_request_template.md`, `requirements-dev.txt`.
- Nightly sort genre hints as `genre_rules` in `configs/genres.yaml`, with example rules in `configs/genres.example.yaml`.
- MIT license file.
- Docs: `docs/PRODUCT_OVERVIEW.md`, `docs/REPO_STRUCTURE.md`, ADR 0002; `CONTRIBUTING.md` and `CHANGELOG.md` moved to the repo root.

### Fixed

- Spotify 429 responses no longer freeze a run: urllib3 honored `Retry-After` (Spotify sent 12-24 hour waits) even though 429 was not in `status_forcelist`. The client now surfaces the 429 at once and `sp_cached()` stops searching and builds from what it found.
- `spotify-makeover` creates `state/backups/` and `state/covers/` before writing to them.
- `runs_kept: 0` keeps the latest run instead of every run.
- All commands request the same Spotify scopes, so a login from any command works for all of them.
- `daily-finds` and `nightly-sort` now stop with a clear message when a `SPOTIPY_*` variable is missing.
- Windows consoles that cannot print playlist symbols no longer crash; the symbols show as `?`.

### Removed

- `run_daily_finds.ps1`. Schedule `daily-finds` directly instead (see `docs/SETUP.md`). Helper scripts are POSIX sh in `scripts/`.
- Auto-creation of a settings file on the first run.

## [0.1.0] - 2026-11-06

Initial public release.

### Added

- `daily_finds.py`: a daily playlist of fresh and under-the-radar songs.
  - Taste from top artists, recent plays, the track playing now, your own playlists (as taste clusters) and songs you kept from past picks.
  - Candidates from Last.fm similar artists, Last.fm tag discovery, Spotify search for new releases, Last.fm top tracks of niche artists, and subreddit RSS feeds.
  - Filters for songs already in your playlists or Liked Songs, recent recommendations, sped-up/slowed edits, duplicates, mainstream artists (Last.fm listener caps) and film songs.
  - Rankers: Groq, Gemini and Ollama (OpenAI-compatible), Claude (Anthropic SDK), and a heuristic fallback. Caps per artist, per taste cluster and for mainstream picks.
  - History in `finds_history.json`, run logs in `finds_log/`, and a JSON cache for Last.fm and Spotify searches.
  - `--dry-run` and `--no-llm`.
- `nightly_sort.py`: files newly liked songs and songs in the `⋆ inbox ✉` playlist into genre playlists, using track and artist routes, learned artists, artist match, then a free LLM with `genre_rules`. State in `sort_state.json`. `--dry-run` and `--backfill-days`.
- `spotify_makeover.py`: one-time library makeover.
  - `--audit` (read-only report), `--execute` (merge into masters, clean up old playlists, covers), `--dry-run`, `--archive-old`, `--skip-covers`, `--covers-only`, `--upload-covers`, `--config`.
  - Blends, collaborative playlists and Liked Songs are never changed. Cleanup only after a clean merge, logged to `cleanup_log.json`.
- `makeover_config.example.json` with masters, routes and `genre_rules`.
- GitHub Actions workflows `daily-finds.yml` and `nightly-sort.yml`: cron schedules, manual dry runs, API cache, state commits, a shared concurrency group, and ntfy alerts on failure. Off until `DAILY_FINDS_ENABLED` / `NIGHTLY_SORT_ENABLED` is set to `true`.
- Phone notifications through ntfy.sh (`NTFY_TOPIC`).
- `run_daily_finds.ps1` for Windows Task Scheduler.
- Documentation in `README.md` and `docs/`.

[Unreleased]: https://github.com/Jay0400/spotify-daily-finds/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Jay0400/spotify-daily-finds/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Jay0400/spotify-daily-finds/releases/tag/v0.1.0
