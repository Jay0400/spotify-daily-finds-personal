# spotify-daily-finds

Personal Spotify library makeover plus a daily, non-mainstream discovery playlist that refreshes itself every morning.

<!-- Badge placeholders. The repo is private, so public badge URLs will not render for other people.
![daily finds](https://github.com/Jay0400/spotify-daily-finds-personal/actions/workflows/daily-finds.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.12%20%7C%203.14-blue)
![license](https://img.shields.io/badge/license-TBD-lightgrey)
-->
`[build badge]` `[python 3.12+]` `[license: TBD]`

## Overview

`spotify_makeover.py` is a one-time tool. It merges many old playlists into 10 curated genre playlists, makes the old ones private or removes them (`--archive-old`), and adds Pinterest-style covers. `daily_finds.py` builds the playlist `⋆˚ daily finds ✧` every morning: 50 fresh or under-the-radar songs picked from Last.fm, Spotify search and music subreddits, then ranked by a free LLM (or a simple score). A newer job, `nightly_sort.py` (not yet committed on 2026-11-06), files newly liked songs and songs dropped in an `⋆ inbox ✉` playlist into the right genre playlist each night. For a non-technical summary, see [docs/PRODUCT_OVERVIEW.md](docs/PRODUCT_OVERVIEW.md).

## Architecture

```mermaid
flowchart LR
  subgraph triggers [Triggers]
    GHA["GitHub Actions<br/>daily finds 02:30 UTC<br/>nightly sort 18:00 UTC"]
    WTS["Windows Task Scheduler<br/>optional fallback"]
    YOU["You, in a terminal"]
  end
  subgraph repo [This repo]
    DF["daily_finds.py"]
    NS["nightly_sort.py"]
    SM["spotify_makeover.py"]
    CFG["finds_config.json<br/>makeover_config.json"]
    ST["finds_history.json<br/>finds_log/<br/>sort_state.json"]
  end
  SP["Spotify Web API"]
  LFM["Last.fm API"]
  RD["Reddit RSS feeds"]
  LLM["Ranker<br/>Groq / Gemini / Ollama / Claude"]
  DDG["DuckDuckGo image search"]
  NT["ntfy.sh to phone"]

  GHA --> DF
  WTS --> DF
  YOU --> DF
  YOU --> SM
  CFG --> DF
  CFG --> SM
  DF <--> ST
  DF <--> SP
  DF --> LFM
  DF --> RD
  DF --> LLM
  DF --> NT
  SM <--> SP
  SM --> DDG
  GHA --> NS
  CFG --> NS
  NS <--> ST
  NS <--> SP
  NS --> LFM
  NS --> LLM
  NS --> NT
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quick start

### Prerequisites

| Item | Version / notes |
|---|---|
| Python | 3.12 (used in CI) or 3.14 (used locally). Older versions are untested. |
| Packages | From `requirements.txt`: `spotipy>=2.26.0`, `ddgs`, `Pillow`, `requests`, `anthropic` (others unpinned). Known-good local set: spotipy 2.26.0, ddgs 9.16.1, Pillow 13.0.0, requests 2.34.2, anthropic 2.5.0. |
| Spotify developer app | Create one at <https://developer.spotify.com/dashboard>. Add the redirect URI `http://127.0.0.1:8888/callback` exactly. |
| Last.fm API key | Free: <https://www.last.fm/api/account/create>. Strongly recommended for `daily_finds.py`. |
| Ranker key (optional) | One of: Groq (free), Gemini (free), Anthropic (paid). Or a local Ollama install. Without one, ranking uses a heuristic. |
| GitHub CLI (optional) | `gh` 2.x, only to set up the cloud run. |

### Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configure

```powershell
Copy-Item .env.example .env
notepad .env
```

Fill in at least:

```dotenv
SPOTIPY_CLIENT_ID=your_client_id
SPOTIPY_CLIENT_SECRET=your_client_secret
SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
LASTFM_API_KEY=your_lastfm_key
GROQ_API_KEY=your_groq_key
```

> **Important:** delete every line you leave empty, or remove its `# ...` comment. The `.env` parser reads `GROQ_API_KEY=   # free tier: ...` as the value `# free tier: ...`. The script then thinks a Groq key is set, the Groq call fails, and ranking falls back to the heuristic. See [Gaps](docs/GAPS.md).

### Run

```powershell
$env:PYTHONIOENCODING = "utf-8"           # playlist names use characters like ⋆˚✧
python daily_finds.py --dry-run           # first run opens a browser for Spotify login
```

### Verify

- The console ends with `=== daily finds finished ===` and `no errors.` (or a list of non-fatal errors).
- `finds_log\<today>.json` exists and holds the picks.
- `.spotify_token_cache` exists (your saved Spotify login).
- Run again without `--dry-run`. The playlist `⋆˚ daily finds ✧` appears in Spotify.

## Configuration

Settings come from three places. Full reference: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

| Setting | Where | Default (code) | Current value | What it does |
|---|---|---|---|---|
| `size` | `finds_config.json` | 25 | 50 | Songs in the daily playlist (max 100). |
| `fresh_days` | `finds_config.json` | 21 | 21 | A release counts as "fresh" within this many days. |
| `max_artist_listeners` | `finds_config.json` | 400000 | 400000 | Last.fm listener cap for new-to-you artists. |
| `max_listeners_south_asian` | `finds_config.json` | 40000 | 40000 | Lower listener cap for South Asian artists. |
| `per_genre_cap` | `finds_config.json` | 5 | 9 | Max picks per taste cluster. |
| `ranker` | `finds_config.json` | `auto` | `auto` | `auto`, `groq`, `gemini`, `ollama`, `claude`, `none`. |
| `free_ranker_pool` | `finds_config.json` | 90 | 90 (not set) | Candidates sent to free rankers. Lower it if Groq returns 413. |
| `subreddits` | `finds_config.json` | 4 subs | 4 subs | Sources for scene drops. |
| `sort_min_confidence` | `finds_config.json` | 0.6 | not set | Minimum AI confidence for the nightly sort to place a song. |
| `masters` | `makeover_config.json` | none | 10 masters | Master playlists for the makeover. |
| `LASTFM_API_KEY` | `.env` / secret | none | - | Enables similar-artist, tag, deep-cut discovery and listener counts. |
| `GROQ_API_KEY` | `.env` / secret | none | - | Enables the Groq ranker. |
| `NTFY_TOPIC` | `.env` / secret | none | - | Phone notification topic. Treat as a secret. |

## Usage

### 1. Daily finds: preview, then write

```powershell
python daily_finds.py --dry-run
```

Output shape (numbers vary):

```text
ranker: groq

=== 1/5 reading your taste ===
  fetched 41 / 41 playlists
  412 weighted artists, 12 taste clusters, 3105 songs you already have (840 liked)
  now playing: Artist - Song (from ⋆｡˚ indie)

=== 2/5 finding candidates ===
  Last.fm similar: 0 artists near your top 48
  Last.fm tags hindie, desi hip hop, bedroom pop…: 1350 candidate artists
  new releases (last 21 days): 140 tracks from 130 artists
  deep cuts: 96 tracks from 50 new-to-you artists
  r/IndianHipHopHeads: 61 song posts, 9 fresh and on Spotify
  ...
  290 candidates total

=== 3/5 filtering ===
  dropped 40: already in your library (playlists or Liked Songs)
  dropped 25: too mainstream
  ...
  200 candidates left

=== 4/5 ranking ===
  groq (openai/gpt-oss-120b) picked 50

 1. Artist - Song  [fresh, 12,345 listeners]
    6 days old; same scene as an artist you play
 ...

(dry run: Spotify not changed)

=== daily finds finished ===
no errors.
```

Then write the playlist for real. `--no-llm` skips the AI and uses the heuristic; the first line becomes `ranker: heuristic (no AI key set)`.

```powershell
python daily_finds.py --no-llm
```

Steps 1 to 4 print as above, then:

```text
=== 5/5 writing playlist ===
  '⋆˚ daily finds ✧' now has 50 new songs
  sent phone notification
```

`sent phone notification` appears only when `NTFY_TOPIC` is set.

### 2. Preview the library makeover

```powershell
python spotify_makeover.py --audit                # read-only, writes my_library_audit.json
python spotify_makeover.py --execute --dry-run    # sorts songs, writes sort_preview.json
```

Output shape of the dry run:

```text
=== authenticating ===
  logged in as <your name>; 10 masters from makeover_config.json
  fetching library...
  fetched 50 / 63 playlists
  fetched 63 / 63 playlists

=== step 1/3: sorting songs ===
  'old playlist': 120 entries -> ✦ hip hop 80, ☾⋆ desi hip hop 37, (unsorted) 3
  ...
  ✦ hip hop: 310 unique songs
  local files skipped (API can't add them): 0

wrote sort_preview.json (dry run: nothing was changed on Spotify)

=== dry run finished ===
no errors.
```

All makeover flags and the cleanup rules are in [docs/CONFIGURATION.md](docs/CONFIGURATION.md#spotify_makeoverpy-cli-flags).

### 3. Preview the nightly sort

```powershell
python nightly_sort.py --dry-run --backfill-days 7
```

Output shape:

```text
=== 1/3 reading your genre playlists ===
  fetched 30 / 30 playlists
  10 genre playlists, 2900 songs

=== 2/3 collecting new songs ===
  inbox: 0 songs, newly liked: 6
  2 already in a genre playlist, skipped

=== 3/3 sorting ===
  groq (openai/gpt-oss-120b) placed 1 of 2
  Artist - Song  ->  ☾⋆ desi hip hop  (your rule for Artist)
  Artist - Song  ->  ⋆｡˚ indie  (same artist is already there)
  Artist - Song  ->  unsure, not sorted

(dry run: Spotify not changed)

=== nightly sort finished ===
no errors.
```

In a dry run without an existing inbox, the inbox is not created, so `inbox: 0 songs`.

## Project structure

```text
spotify/
├── .github/workflows/
│   ├── daily-finds.yml                # cloud schedule for daily finds (primary run path)
│   └── nightly-sort.yml               # cloud schedule for the nightly sort (uncommitted on 2026-11-06)
├── docs/                              # this documentation
├── covers_preview/                    # cover images; git-ignored except daily-finds.jpg
│   ├── daily-finds.jpg                # cover used when the daily playlist is first created (committed)
│   ├── <slug>.jpg                     # chosen cover per master playlist
│   ├── _manifest.json                 # slug -> playlist id, name, image source URLs
│   └── candidates/                    # up to 3 candidate images per master
├── finds_log/                         # <date>.json per run; scheduled.log from the Windows task
├── .env.example                       # template for .env
├── .gitignore
├── daily_finds.py                     # daily discovery playlist
├── finds_config.json                  # daily finds settings (overrides code defaults)
├── finds_history.json                 # what was recommended and when (committed by the bot)
├── makeover_config.json               # masters, routes, playlists to unfollow (also read by nightly sort)
├── nightly_sort.py                    # nightly filing of liked + inbox songs (uncommitted on 2026-11-06)
├── requirements.txt
├── run_daily_finds.ps1                # wrapper for Windows Task Scheduler
├── sort_state.json                    # created by nightly sort: last liked time, learned artists, runs
└── spotify_makeover.py                # one-time library makeover; shared helpers

Created at runtime, git-ignored:
  .env, .spotify_token_cache, .finds_cache.json,
  my_library_audit.json, my_library_tracks.json, sort_preview.json, cleanup_log.json
```

## Development

| Task | Status |
|---|---|
| Unit tests | None exist. |
| Linter / formatter | None configured. |
| Type checker | None configured. |
| Smoke check | `python -m py_compile spotify_makeover.py daily_finds.py nightly_sort.py` and `python daily_finds.py --help` |
| Safe end-to-end check | `python daily_finds.py --dry-run` (calls Spotify, Last.fm, Reddit and the ranker, but writes nothing to Spotify) |

Branch and PR workflow:

1. The bot commits to `main` every day (`daily finds YYYY-MM-DD`). Run `git pull --rebase` before you push.
2. Create a branch: `git switch -c feature/short-name`.
3. Run the smoke check and a `--dry-run`.
4. Push and open a PR into `main`: `gh pr create --fill`.

More: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## Deployment

| Environment | How it runs | Role |
|---|---|---|
| GitHub Actions | `.github/workflows/daily-finds.yml`, cron `30 2 * * *` (08:00 IST) plus a manual button | Primary |
| GitHub Actions | `.github/workflows/nightly-sort.yml`, cron `0 18 * * *` (23:30 IST) plus a manual button | Primary for the nightly sort (no local task exists) |
| Windows Task Scheduler | Task `Spotify daily finds`, daily 08:00, runs `run_daily_finds.ps1` | Optional fallback. Keep it disabled while the cloud run is on. |
| Local manual | `python daily_finds.py` | Testing, one-off runs |

Cloud setup in short:

```powershell
gh secret set SPOTIPY_CLIENT_ID --repo Jay0400/spotify-daily-finds-personal        # prompts for the value
Get-Content .spotify_token_cache -Raw | gh secret set SPOTIFY_TOKEN_CACHE --repo Jay0400/spotify-daily-finds-personal
gh workflow run daily-finds.yml --repo Jay0400/spotify-daily-finds-personal -f dry_run=true
```

Full runbook, all secrets, verification and rollback: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Observability

| Signal | Where | Contents |
|---|---|---|
| Console log | stdout | `=== step ===` headers, counts per step, `!! ERROR <context>: <detail>` lines, final error summary |
| Run log | `finds_log/<YYYY-MM-DD>.json` | Now playing, the picks with kind, source, listeners, tags, reason, and candidate count |
| Scheduled log | `finds_log/scheduled.log` | Console output of each Windows task run, with a timestamp header |
| Run history | `finds_history.json` | Recommended URIs with dates, last 30 runs, kept counts, kept artists |
| Sort state | `sort_state.json` | Last liked time processed, learned artist → playlist, last 60 runs (sorted and unsure songs) |
| Makeover log | `cleanup_log.json` | Every playlist made private or unfollowed, with id, name and time |
| Cloud logs | GitHub Actions run page, or `gh run view <run-id> --log` | Full console output of the cloud run |
| Phone | ntfy app | "is ready" message with top 3 picks; "sorted N new songs"; "daily finds failed" / "nightly sort failed" alerts from the workflows |

Details: [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Security

- Spotify uses OAuth (Authorization Code flow via spotipy). The first run opens a browser. The token, including a long-lived refresh token, is saved to `.spotify_token_cache`.
- In the cloud, the token cache is stored as the secret `SPOTIFY_TOKEN_CACHE`. The workflow writes it to disk and deletes it at the end of the job.
- Treat `NTFY_TOPIC` as a password. Anyone who knows it can read your notifications.

Never commit:

| File | Why |
|---|---|
| `.env` | API keys and Spotify client secret |
| `.spotify_token_cache` | Grants access to your Spotify account |
| `my_library_audit.json`, `my_library_tracks.json`, `sort_preview.json`, `cleanup_log.json` | Personal library backups |
| `.finds_cache.json` | Large; regenerated |
| `covers_preview/*` (except `daily-finds.jpg`) | Downloaded images; may be copyrighted |

All of these are already in `.gitignore`. Full threat model: [docs/SECURITY.md](docs/SECURITY.md).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Local run prints `Spotify needs you to log in (new permissions for listening history)...` and opens a browser. In CI: `RuntimeError: Spotify login is missing or expired...` | The saved token is missing, revoked, or lacks a scope the script now asks for (`daily_finds.py` needs more scopes than the makeover). | Run `python daily_finds.py --dry-run` locally and log in. Then update the secret: `Get-Content .spotify_token_cache -Raw \| gh secret set SPOTIFY_TOKEN_CACHE --repo Jay0400/spotify-daily-finds-personal`. |
| `!! ERROR groq ranking (falling back to heuristic): RuntimeError: groq HTTP 413: ...` | The prompt is larger than Groq's free tier allows (about 8,000 tokens per minute). | Lower `free_ranker_pool` in `finds_config.json` (for example to 60). |
| `Spotify asked to pause for N min; using the candidates found so far` | Too many Spotify searches (on 2026-11-06 Spotify asked for a ~23 h pause after several test runs). | Non-fatal: the playlist is built from what was found. Searches are cached (track lookups 14 days, album tracks 30 days); lower `fresh_check_artists` / `deep_cut_artists` if it repeats. |
| `!! ERROR r/<sub> feed: HTTPError: 429 Client Error: Too Many Requests` | Reddit rate-limited the RSS request after 3 tries (waits 0, 8, 20 s). | Non-fatal; other sources still work. Remove a subreddit from `subreddits` if it keeps failing. |
| `Last.fm similar: 0 artists near your top N` | Last.fm's similar-artist data comes back empty. | Expected. Tag discovery runs next (`Last.fm tags ...: N candidate artists`). If that is also 0, check `LASTFM_API_KEY` and raise `discovery_tags`. |
| `UnicodeEncodeError: 'charmap' codec can't encode character` on Windows | The console uses a legacy code page; playlist names contain `⋆˚✧`. | `$env:PYTHONIOENCODING = "utf-8"` before running. `run_daily_finds.ps1` and the workflow already set it. |

More cases (including the `.env` comment issue): [docs/OPERATIONS.md](docs/OPERATIONS.md#runbooks).

## Contributing

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) and [docs/GUIDELINES.md](docs/GUIDELINES.md) ("If you want to X, do Y"). Changes are logged in [docs/CHANGELOG.md](docs/CHANGELOG.md). Design decisions are in [docs/adr/](docs/adr/).

## License

No `LICENSE` file exists. Until one is added, all rights are reserved by default and nobody else may legally reuse the code. Add a license before sharing or accepting forks.

## Maintainers

- GitHub: [Jay0400](https://github.com/Jay0400)

## Glossary

| Term | Meaning |
|---|---|
| Master playlist | One of the 10 curated genre playlists defined in `makeover_config.json`. |
| Source playlist | An old playlist whose songs go into a master by default. |
| Protected playlist | A Blend or collaborative playlist. Never merged, hidden or unfollowed. |
| Taste cluster | One of your own playlists (not a Blend or collaborative, not the daily finds playlist), used as a group of artists you like. |
| Known song / known artist | A song (or its first-credited artist) found in any readable playlist in your library, owned or followed, or in Liked Songs. |
| Inbox | The private playlist `⋆ inbox ✉`. Songs you drop there are filed into a master by the nightly sort. |
| Learned artist | An artist the nightly sort placed with AI once; later songs by them go to the same master without AI. |
| Fresh release | A track from an album or single released within `fresh_days`, found by Spotify search. |
| Deep cut | A top Last.fm track of a niche artist you have never played. |
| Scene drop | A song posted on a configured subreddit that is on Spotify and released within `fresh_days`. |
| Listener cap | Last.fm listener count above which an artist counts as mainstream. |
| Mainstream cap | `max_mainstream_picks`: how many mainstream songs one day's playlist may have. |
| Ranker | What orders the candidates: Groq, Gemini, Ollama, Claude, or the heuristic. |

## Gaps & questions

Short list. Full list with details: [docs/GAPS.md](docs/GAPS.md).

1. No `LICENSE` file.
2. No tests, linter or formatter; dependencies are mostly unpinned.
3. `.env.example` comments on empty lines are read as values (see Configure).
4. If Spotify rotates the refresh token during a cloud run, the new token is not saved back to the secret.
5. The cloud workflow passes only `GROQ_API_KEY`; Gemini and Claude cannot be used there without a workflow change.
6. The bot commits `finds_log/*.json` and `finds_history.json` although both are in `.gitignore`.
7. The Windows task `Spotify daily finds` is still enabled. Running both it and the cloud job writes two histories.
8. `nightly_sort.py`, `nightly-sort.yml` and recent `daily_finds.py` changes were uncommitted and still changing while these docs were written.
9. Nightly sort: liked songs marked "unsure" are not retried, and an AI error makes the whole run report failure even when rule-based placements were written.
