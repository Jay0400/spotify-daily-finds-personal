# spotify-daily-finds

> **This is the private copy.** Personal schedule, settings and to-dos: [docs/MY_SETUP.md](docs/MY_SETUP.md). Public template: [Jay0400/spotify-daily-finds](https://github.com/Jay0400/spotify-daily-finds).

A daily Spotify playlist of fresh, under-the-radar songs you don't have yet, plus a nightly job that files new songs into your genre playlists.

![license: MIT](https://img.shields.io/badge/license-MIT-blue) ![python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue) ![version 0.2.0](https://img.shields.io/badge/version-0.2.0-lightgrey)

## What it does

| Part | Command | Runs | What you get |
|---|---|---|---|
| Daily finds | `daily-finds` | Every day (GitHub Actions or your PC) | A playlist (default `⋆˚ daily finds ✧`) refilled with N songs: new releases from the last few weeks and songs by small artists close to your taste. Songs already in your playlists or Liked Songs are skipped. Each pick has a one-line reason. |
| Nightly sort | `nightly-sort` | Every night (GitHub Actions) | Songs you liked since the last run, and songs you dropped into an inbox playlist (default `⋆ inbox ✉`), are added to the right genre playlist. Liked Songs is only read, never changed. |
| Library makeover | `spotify-makeover` | Once, by hand (optional) | Many old playlists merged into a few genre playlists ("masters"), with duplicates removed. Old playlists are made private or unfollowed. Optional cover images. |
| Phone notifications | ntfy.sh | After each run (optional) | "Your playlist is ready" with the top 3 picks, "sorted N new songs", and an alert if a cloud run fails. |

How songs are found:

- Spotify apps in development mode cannot use Spotify's recommendations or artist popularity data. So candidates come from outside Spotify: Deezer related artists (free, no key), Spotify search for new releases, Deezer top tracks of niche artists, and new posts on music subreddits.
- "Mainstream" is decided by Deezer fan counts, not Spotify popularity.
- Last.fm's similar-artist and artist-info calls now need a paid Pro account, so daily finds uses Deezer instead. Reddit often blocks GitHub's servers; those misses are logged as warnings and do not fail the run.
- Ranking uses an LLM if you set one up (Groq or Gemini free tiers, local Ollama, or Claude). Without one, a built-in score is used. The run never fails because of the ranker.

## Architecture

```mermaid
flowchart LR
  subgraph triggers [Triggers]
    GHA["GitHub Actions cron (UTC)<br/>daily-finds.yml, nightly-sort.yml"]
    YOU["You, in a terminal"]
  end
  subgraph repo [Your copy of this repo]
    DF["daily-finds<br/>src/dailyfinds/daily_finds.py"]
    NS["nightly-sort<br/>src/dailyfinds/nightly_sort.py"]
    SM["spotify-makeover<br/>src/dailyfinds/makeover.py"]
    CFG["configs/base.yaml + settings.yaml<br/>configs/genres.yaml"]
    ST["state/finds_history.json<br/>state/logs/<br/>state/sort_state.json"]
  end
  SP["Spotify Web API"]
  LFM["Last.fm API"]
  RD["Reddit RSS"]
  LLM["Ranker (optional)<br/>Groq / Gemini / Ollama / Claude"]
  DDG["DuckDuckGo image search"]
  NT["ntfy.sh to your phone"]

  GHA --> DF
  GHA --> NS
  YOU --> DF
  YOU --> SM
  CFG --> DF
  CFG --> NS
  CFG --> SM
  DF <--> ST
  NS <--> ST
  DF <--> SP
  NS <--> SP
  SM <--> SP
  DF --> LFM
  DF --> RD
  DF --> LLM
  NS --> LFM
  NS --> LLM
  SM --> DDG
  DF --> NT
  NS --> NT
```

The three commands share one Python package, `src/dailyfinds/`. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quick start

This is the short version. Full walkthrough: [docs/SETUP.md](docs/SETUP.md).

### Prerequisites

| Item | Notes |
|---|---|
| Python | 3.11 or later. CI tests 3.11 and 3.12; the scheduled jobs run on 3.12. |
| git | Any recent version. On Windows, Git for Windows also gives you Git Bash for the `scripts/*.sh` files. |
| Spotify developer app | Your own, from <https://developer.spotify.com/dashboard>. Redirect URI: `http://127.0.0.1:8888/callback`. |
| Last.fm API key | Optional. Only the nightly sort uses it, for genre tags. Daily finds uses Deezer (no key). |
| Ranker key | Optional. Groq (free): <https://console.groq.com/keys>. |
| ntfy app | Optional, for phone notifications. |
| GitHub CLI `gh` | Optional, for the cloud setup. |

### Install

bash (macOS, Linux, Git Bash on Windows):

```bash
git clone https://github.com/Jay0400/spotify-daily-finds.git
cd spotify-daily-finds
scripts/setup.sh              # .venv, pinned deps, dev tools, package, git hooks, .env
source .venv/bin/activate     # Git Bash on Windows: source .venv/Scripts/activate
```

PowerShell (Windows), without Git Bash:

```powershell
git clone https://github.com/Jay0400/spotify-daily-finds.git
cd spotify-daily-finds
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install --no-deps -e .
Copy-Item .env.example .env
```

Then edit `.env`. Minimum:

```dotenv
SPOTIPY_CLIENT_ID=your_client_id
SPOTIPY_CLIENT_SECRET=your_client_secret
SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
LASTFM_API_KEY=your_lastfm_key
GROQ_API_KEY=your_groq_key   # optional
```

### Run

```bash
daily-finds --dry-run   # first run opens a browser for Spotify login
daily-finds             # write the playlist
```

`python -m dailyfinds.daily_finds` works too. Playlist names contain characters like `⋆˚✧`. On a Windows console that cannot print them they show as `?`. Set `$env:PYTHONIOENCODING = "utf-8"` to see them.

### Verify

- The console ends with `=== daily finds finished ===` and `no errors.` (or a list of non-fatal errors).
- `.spotify_token_cache` exists. This is your saved Spotify login.
- `state/logs/<today>.json` holds the picks.
- After the run without `--dry-run`, the playlist appears in Spotify and `state/finds_history.json` exists.

### Other commands

```bash
nightly-sort --dry-run --backfill-days 7   # needs configs/genres.yaml
spotify-makeover --audit                   # read-only library report (create state/backups first, see SETUP)
```

## Run it in the cloud

GitHub Actions runs both jobs on a schedule, so your computer can be off. Summary (full steps in [docs/SETUP.md](docs/SETUP.md#6-run-it-on-github-actions)):

1. Make your own copy of this repo. A **private** copy is recommended: the bot commits your listening history (`state/finds_history.json`, `state/logs/`, `state/sort_state.json`) to it.
2. Run `daily-finds --dry-run` locally once, so `.spotify_token_cache` exists.
3. Add repository secrets: `SPOTIPY_CLIENT_ID`, `SPOTIPY_CLIENT_SECRET`, `SPOTIPY_REDIRECT_URI`, `SPOTIFY_TOKEN_CACHE` (the contents of `.spotify_token_cache`; `scripts/push-spotify-token.sh` does this), `LASTFM_API_KEY`, and optionally `GROQ_API_KEY` and `NTFY_TOPIC`.
4. Commit `configs/settings.yaml` (if you made one) and `configs/genres.yaml`. The nightly sort needs `configs/genres.yaml`.
5. Set the repository variables `DAILY_FINDS_ENABLED=true` and/or `NIGHTLY_SORT_ENABLED=true`. Both workflows are skipped until you do.
6. Test with a dry run: `gh workflow run daily-finds.yml --repo <you>/<your-repo> -f dry_run=true`.

| Workflow | File | Default schedule | Manual inputs |
|---|---|---|---|
| daily finds | `.github/workflows/daily-finds.yml` | 5 overnight slots; the first to start builds the playlist (`--once-per-day`) | `dry_run` |
| nightly sort | `.github/workflows/nightly-sort.yml` | `0 18 * * *` (18:00 UTC) | `dry_run`, `backfill_days` |
| ci | `.github/workflows/ci.yml` | On push and pull request | none |

Cron times are UTC. To change them, see [docs/GUIDELINES.md](docs/GUIDELINES.md#scheduling).

## Configuration

Settings live in a few places. Full reference: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

| Source | What goes there | In git |
|---|---|---|
| `configs/base.yaml` | Every default, for all jobs. Shared. Do not edit for personal values. | Yes |
| `configs/settings.yaml` | Your overrides. Same structure as `base.yaml`, only the keys you change. Optional. | Yes, in your private copy |
| `configs/genres.yaml` | Your genre playlists and routing rules (copy `configs/genres.example.yaml`). | Yes, in your private copy |
| `.env` / GitHub secrets | Keys and tokens. | Never |

Most-used settings:

| Setting | Where | Default | What it does |
|---|---|---|---|
| `SPOTIPY_CLIENT_ID`, `SPOTIPY_CLIENT_SECRET`, `SPOTIPY_REDIRECT_URI` | `.env` / secrets | none | Your Spotify app. Required. |
| `LASTFM_API_KEY` | `.env` / secret | none | Enables discovery and listener counts. Without it you only get new releases from your own artists and subreddit posts. |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY` | `.env` / secret | none | Ranker keys. Set at most one. The workflows pass only `GROQ_API_KEY`. |
| `NTFY_TOPIC` | `.env` / secret | none | ntfy topic for phone notifications. Treat it like a password. |
| `finds.size` | `configs/settings.yaml` | `25` | Songs per day (max 100). |
| `finds.fresh_days` | `configs/settings.yaml` | `21` | A release is "fresh" within this many days. |
| `finds.max_artist_listeners` | `configs/settings.yaml` | `25000` | Deezer fan cap for artists new to you. Above it counts as mainstream. |
| `finds.ranker` | `configs/settings.yaml` | `auto` | `auto`, `groq`, `gemini`, `ollama`, `claude`, `none`. |
| `finds.subreddits` | `configs/settings.yaml` | 3 subs | Where to look for new song posts. |
| `finds.public` | `configs/settings.yaml` | `true` | Visibility of the daily playlist when it is created. |
| `sort.min_confidence` | `configs/settings.yaml` | `0.6` | Minimum AI confidence for the nightly sort. |
| `masters` | `configs/genres.yaml` | none | Your genre playlists. Used by the makeover and the nightly sort. |
| `genre_rules` | `configs/genres.yaml` | `[]` | Plain-language hints for the nightly sort's AI. |

Example `configs/settings.yaml`:

```yaml
finds:
  size: 40
  public: false
sort:
  min_confidence: 0.7
```

## Project structure

```text
.
├── .github/
│   ├── workflows/ci.yml             # lint + tests (3.11, 3.12) + secret scan
│   ├── workflows/daily-finds.yml    # cloud schedule for daily-finds
│   ├── workflows/nightly-sort.yml   # cloud schedule for nightly-sort
│   └── CODEOWNERS, pull_request_template.md
├── configs/
│   ├── base.yaml                    # all defaults (committed, shared)
│   └── genres.example.yaml          # copy to configs/genres.yaml
├── docs/                            # setup, architecture, configuration, operations, ...
├── scripts/                         # setup.sh, check.sh, push-spotify-token.sh (POSIX sh)
├── src/dailyfinds/                  # the package: three jobs + shared modules
├── tests/unit/                      # pytest, offline
├── .env.example                     # copy to .env
├── pyproject.toml                   # package, console scripts, ruff, pytest
├── requirements.txt                 # pinned runtime deps
├── requirements-dev.txt             # + pytest, ruff, pre-commit
└── LICENSE

Created when you run it (all under state/ are git-ignored except the two history files):
  configs/settings.yaml, configs/genres.yaml   your config (commit in your private copy)
  state/finds_history.json                     daily finds history (committed by the bot)
  state/sort_state.json                        nightly sort state (committed by the bot)
  state/logs/<date>.json                       picks of each run (force-added by the bot)
  state/cache.json, state/backups/, state/covers/
  .env, .spotify_token_cache                   secrets (git-ignored)
```

What lives where and how to add code: [docs/REPO_STRUCTURE.md](docs/REPO_STRUCTURE.md).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| CI log: `Spotify login is missing or expired. Run daily-finds --dry-run once on your laptop...` | The `SPOTIFY_TOKEN_CACHE` secret is empty, revoked, or stale. | Locally: delete `.spotify_token_cache`, run `daily-finds --dry-run`, log in, then `scripts/push-spotify-token.sh <you>/<your-repo>` ([SETUP.md](docs/SETUP.md#63-add-secrets)). |
| `Missing SPOTIPY_CLIENT_ID, ...: put them in .../.env` | `.env` is missing or incomplete. | Fill in the three `SPOTIPY_*` lines. |
| Workflow run shows as skipped | The repository variable is not set to `true`. | Set `DAILY_FINDS_ENABLED` or `NIGHTLY_SORT_ENABLED` to `true` under Settings > Secrets and variables > Actions > Variables. |
| `!! ERROR groq ranking (falling back to heuristic): RuntimeError: groq HTTP 413` | The prompt is larger than Groq's free tier allows. | Set `finds.free_ranker_pool` lower in `configs/settings.yaml` (for example `60`). |
| `Deezer related: 0 artists near your top N` | Deezer could not be reached, or your top artists' names did not match on Deezer. | Look for `warning Deezer related for ...` lines above it. The run still uses new releases from your own artists. |
| `Genre config not found: .../configs/genres.yaml` | No genre config. | Copy `configs/genres.example.yaml` to `configs/genres.yaml` and edit it. |

More: [docs/OPERATIONS.md](docs/OPERATIONS.md#runbooks).

## Documentation

| Page | Contents |
|---|---|
| [PRODUCT_OVERVIEW.md](docs/PRODUCT_OVERVIEW.md) | What it is, for whom, what it does not do (non-engineers) |
| [SETUP.md](docs/SETUP.md) | Step-by-step from zero to scheduled cloud runs |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Modules, data flow, sequences, design trade-offs |
| [CONFIGURATION.md](docs/CONFIGURATION.md) | Every setting, env var, secret and CLI flag |
| [OPERATIONS.md](docs/OPERATIONS.md) | Health checks, logs, runbooks |
| [SECURITY.md](docs/SECURITY.md) | Secrets, scopes, data sent to third parties |
| [GUIDELINES.md](docs/GUIDELINES.md) | "If you want to X, do Y" |
| [REPO_STRUCTURE.md](docs/REPO_STRUCTURE.md) | Handover: where things live, branches, reviews |
| [GAPS.md](docs/GAPS.md) | Known limitations |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to send changes |
| [adr/](docs/adr/) | Design decisions |

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Run `scripts/check.sh` before you push; job changes also need a `--dry-run` against your own account.

## License

[MIT](LICENSE). Maintainer: [Jay0400](https://github.com/Jay0400).

This project is not affiliated with Spotify, Last.fm, Reddit or any LLM provider. You need your own Spotify developer app and must follow the [Spotify Developer Terms](https://developer.spotify.com/terms).
