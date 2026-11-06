# Architecture

## Components

All code is one Python package, `src/dailyfinds/`. Three modules are jobs (each has a `main()` and a console script). The rest are shared helpers. No job imports another job.

### Jobs

| Command | Module | Run | Responsibility |
|---|---|---|---|
| `daily-finds` | `daily_finds.py` | Daily (cloud or local) | Taste, candidates, filter, rank, write, notify. |
| `nightly-sort` | `nightly_sort.py` | Nightly (cloud) | Files newly liked songs and inbox songs into master playlists. |
| `spotify-makeover` | `makeover.py` | By hand, once | Audit, merge into master playlists, cleanup, covers. |

Console scripts are declared in `pyproject.toml` under `[project.scripts]`. `python -m dailyfinds.daily_finds` (and the same for `nightly_sort`, `makeover`) also works.

### Shared modules

| Module | Contents |
|---|---|
| `config.py` | `ROOT` (repo root, or `DAILYFINDS_HOME`), `TOKEN_CACHE`, `ENV_PATH`, `load_env()`, `settings()` (`configs/base.yaml` deep-merged with the overlay), `path(name)` (a path from the `paths` section), `load_json()`, `save_json()`, `load_genres()` (reads and validates `configs/genres.yaml` or JSON). |
| `log.py` | `log(msg, indent)`, `header(title)`, `record_error(context, exc)`, `finish(step)` and the `ERRORS` list printed at the end of every job. |
| `util.py` | `norm`, `song_key`, `song_keys` (one key per credited artist), `parse_date`, `chunks`. |
| `spotify.py` | `SCOPES` (one set for all jobs), `get_spotify()` (checks `SPOTIPY_*`, logs in, no browser in CI), `sp_cached()` and `RateLimited` (cached reads that stop on long 429 waits), `fetch_all_playlists`, `fetch_playlist_items`, `item_*` helpers, `looks_like_blend`, `is_protected`, `to_cover_jpeg`. |
| `cache.py` | `Cache`: `state/cache.json`, per-entry TTL, entries older than `cache_days.max_age` dropped on save. |
| `lastfm.py` | `LastFM`: `artist.getsimilar`, `artist.getinfo`, `tag.gettopartists`, `artist.gettoptracks`. Cached, with a `rate_limits.lastfm_gap_s` pause after each uncached call. |
| `llm.py` | `PROVIDERS` (from `llm.providers`), `pick_ranker(cfg)`, `chat()` (one OpenAI-compatible call, JSON mode with fallback), `extract_json()`. Used by both daily finds and the nightly sort. |
| `notify.py` | `notify(title, message, click, tags)` to ntfy.sh. Does nothing without `NTFY_TOPIC`. |

### Module dependencies

```mermaid
flowchart TD
  DF[daily_finds] --> SPT[spotify]
  DF --> LLM[llm]
  DF --> LFM[lastfm]
  DF --> NT[notify]
  NS[nightly_sort] --> SPT
  NS --> LLM
  NS --> LFM
  NS --> NT
  MK[makeover] --> SPT
  LFM --> CA[cache]
  DF --> CA
  NS --> CA
  SPT --> CFG[config]
  SPT --> LOG[log]
  LLM --> CFG
  LLM --> LOG
  NT --> CFG
  NT --> LOG
  CA --> CFG
  DF --> UT[util]
  NS --> UT
  MK --> UT
  MK --> CFG
  MK --> LOG
```

Settings are read once, at import, through `config.settings()` (cached). Each module keeps them in a module-level `S`.

### Schedulers and checks

| Component | File | Responsibility |
|---|---|---|
| Daily finds workflow | `.github/workflows/daily-finds.yml` | Cron, secrets, API cache, commit state, failure alert. |
| Nightly sort workflow | `.github/workflows/nightly-sort.yml` | Same shape, for the nightly sort. |
| CI workflow | `.github/workflows/ci.yml` | `ruff check`, `ruff format --check`, `pytest`, `--help` smoke test on Python 3.11 and 3.12; gitleaks secret scan. |
| Local checks | `scripts/check.sh`, `.pre-commit-config.yaml` | The same checks before you push; hooks on every commit. |

### External services

| Service | Used by | Endpoint / library | Auth |
|---|---|---|---|
| Spotify Web API | all jobs | `spotipy` | OAuth Authorization Code flow; token in `.spotify_token_cache` |
| Last.fm API | daily finds, nightly sort | `endpoints.lastfm` (`https://ws.audioscrobbler.com/2.0/`) | `LASTFM_API_KEY` |
| Reddit | daily finds | `endpoints.reddit_feed` (`https://www.reddit.com/r/{sub}/new/.rss?limit=100`, Atom) | None |
| Groq | daily finds, nightly sort | `llm.providers.groq.base_url` + `/chat/completions` | `GROQ_API_KEY` |
| Gemini | daily finds, nightly sort | `llm.providers.gemini.base_url` + `/chat/completions` | `GEMINI_API_KEY` |
| Ollama | daily finds, nightly sort | `llm.providers.ollama.base_url` (`http://localhost:11434/v1`) | None |
| Anthropic (Claude) | daily finds only | `anthropic` SDK, `client.beta.messages.create` | `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` |
| ntfy.sh | daily finds, nightly sort, workflows | `endpoints.ntfy` (`https://ntfy.sh/`); the workflow alert step uses `https://ntfy.sh/` directly | Topic name (`NTFY_TOPIC`) |
| DuckDuckGo images | makeover | `ddgs` (falls back to `duckduckgo_search`) | None |
| Image hosts | makeover | Direct downloads of search results (Pinterest CDN preferred) | None |

## Configuration flow

```mermaid
flowchart LR
  B["configs/base.yaml<br/>(all defaults)"] --> M{{deep merge}}
  O["configs/settings.yaml<br/>or $DAILYFINDS_SETTINGS"] --> M
  M --> S["settings()"]
  G["configs/genres.yaml<br/>(or --config file)"] --> LG["load_genres()"]
  E[".env"] --> ENV["os.environ<br/>(shell wins)"]
  SEC["GitHub secrets"] --> ENV
```

Dicts merge key by key. Any other value in the overlay (string, number, list) replaces the base value. Details: [CONFIGURATION.md](CONFIGURATION.md).

## Data flow: daily finds

```mermaid
flowchart LR
  A["1 taste<br/>top + recent artists,<br/>now playing, your playlists,<br/>Liked Songs"] --> B["2 candidates<br/>fresh releases, deep cuts,<br/>scene drops"]
  B --> C["3 filter<br/>known, recent, edits,<br/>duplicates, mainstream, film"]
  C --> D["4 rank<br/>LLM or heuristic,<br/>then diversify"]
  D --> E["5 write<br/>replace playlist,<br/>history, ntfy"]
  H[("state/finds_history.json")] --> A
  H --> C
  E --> H
  D --> L[("state/logs/date.json")]
```

### Step details

Settings below are in the `finds` section unless another section is named.

| Step | What happens | Settings |
|---|---|---|
| 1 taste | Weights artists: short-term top artists ×3, medium-term ×2 (decaying by rank), +0.5 per recent play, +4 for the artist playing now, +2 for the top 15 artists of the playlist playing now, +1.5 per song you kept from past picks. Reads every playlist in your library except the daily finds playlist, and all of Liked Songs. Every readable song becomes a "known song"; every first-credited artist becomes a "known artist". Only your own playlists that are not Blends or collaborative become **taste clusters**. If there is no listening data, playlist contents give the weights. | `playlist_name` |
| 2 candidates | **Seeds** = top `seed_artists` plus the top 2 artists of every cluster. **Similar artists** from Last.fm per seed. **Tag discovery**: the seeds' top 4 Last.fm tags (minus `discovery.generic_tags`), top `discovery_tags` tags, 2 pages × 50 artists each. New-to-you artists under the listener cap are "niche". **Fresh releases**: Spotify album search per artist, released within `fresh_days`, first 3 tracks. **Deep cuts**: 2 Last.fm top tracks of each niche artist, found on Spotify. **Scene drops**: first `discovery.subreddit_posts_checked` `Artist - Title` posts per subreddit, found on Spotify, released within `fresh_days`. Each candidate gets Last.fm listeners and tags. | `seed_artists`, `similar_per_seed`, `discovery_tags`, `fresh_check_artists`, `deep_cut_artists`, `fresh_days`, `subreddits`, `discovery.*` |
| 3 filter | Drops, first match wins: already in your library (by URI, or any credited artist + title), recommended within `history_days`, edits matching `discovery.junk_pattern`, duplicates, mainstream artists new to you, film songs (`discovery.film_pattern`) by artists new to you. | `history_days`, `max_artist_listeners`, `max_listeners_south_asian`, `skip_film_songs` |
| 4 rank | Chooses a ranker. Sends the best candidates by heuristic score to the LLM. The LLM returns candidate ids plus a reason. Ids are range-checked. A shortfall is filled by heuristic score. Then caps are applied. | `ranker`, `free_ranker_pool`, `ranker_model`, `model`, `size`, `per_genre_cap`, `max_mainstream_picks`, `llm.*` |
| 5 write | Finds the playlist by exact name among playlists you own, or creates it (and uploads `cover_image` if set and the file exists). Sets the description with today's date. Replaces all songs. Sends ntfy. Saves history, pruned to `recommended_days_kept` and `runs_kept`. | `playlist_name`, `playlist_description`, `public`, `cover_image`, `recommended_days_kept`, `runs_kept` |

Before step 2, on a real run (not `--dry-run`), the job checks which songs from the previous run you saved or added to a playlist. Their artists get a boost in later runs (`kept_artists` in `state/finds_history.json`).

### Heuristic score

Used to pre-sort candidates for the LLM, to fill a shortfall, and as the whole ranker when no LLM is set. Weights are fixed in `heuristic_score()`.

| Term | Value |
|---|---|
| Base by kind | scene drop 1.2, fresh 1.0, deep cut 0.6 |
| Similarity | `+ min(sim, 3) / 3` |
| Smallness | `+ max(0, 1 - log10(listeners) / log10(cap × 10))` when listeners are known |
| Mainstream | `- 0.8` |
| Film song | `- 0.4` |
| Same cluster as the playlist playing now | `+ 0.5` |

### Diversify (caps)

`diversify()` keeps the ranking order and applies caps in two passes.

| Cap | Pass 1 (strict) | Pass 2 (only if the list is still short) |
|---|---|---|
| 2 songs per artist (fixed in code) | yes | yes |
| `finds.per_genre_cap` per taste cluster | yes | no |
| `finds.max_mainstream_picks` | yes | no |

So the cluster and mainstream caps are soft. They give way when there are not enough candidates.

### Why "South Asian" appears in the config

Last.fm has few users in South Asia, so artists who are big there show low listener counts. The code switches to a lower cap (`finds.max_listeners_south_asian`) when an artist's tags match `discovery.south_asian_tags` (`hindi`, `bollywood`, `desi`, `punjabi`, `tamil`, ...). If your taste does not include these scenes, the setting has no effect. The ranker's system prompt also mentions this; that text is fixed in code (`SYSTEM` in `daily_finds.py`).

## Sequence: daily finds run

```mermaid
sequenceDiagram
  autonumber
  participant CLI as daily-finds
  participant SP as Spotify API
  participant LF as Last.fm
  participant RD as Reddit RSS
  participant LLM as Ranker
  participant FS as Local files
  participant NT as ntfy.sh

  CLI->>FS: settings (configs/base.yaml + overlay), .env, state/finds_history.json, state/cache.json
  CLI->>SP: OAuth with cached token (browser login locally, error in CI)
  CLI->>SP: me, top artists, recently played, playlists + items, Liked Songs, now playing
  opt not --dry-run
    CLI->>SP: saved-tracks check for last run's picks (feedback)
  end
  CLI->>LF: artist.getsimilar per seed
  CLI->>LF: artist.getinfo per seed, tag.gettopartists per tag
  CLI->>SP: album search per artist, album tracks (fresh releases)
  CLI->>LF: artist.gettoptracks (deep cuts)
  CLI->>SP: track search (deep cuts)
  CLI->>RD: GET /r/sub/new/.rss (retry on 429)
  CLI->>SP: track search (scene drops)
  CLI->>LF: artist.getinfo for every candidate
  CLI->>FS: save cache
  CLI->>CLI: filter
  alt ranker set
    CLI->>LLM: system prompt + taste + candidate list
    LLM-->>CLI: JSON picks (ids + reasons)
  else none, or ranker error
    CLI->>CLI: heuristic score
  end
  CLI->>CLI: diversify to size
  CLI->>FS: write state/logs/date.json
  opt not --dry-run
    CLI->>SP: create or update playlist, replace items, upload cover if new
    CLI->>NT: "is ready" with top 3 picks
    CLI->>FS: write state/finds_history.json
  end
  CLI->>FS: save cache
```

## Sequence: nightly sort run

Placement order for each new song, first match wins:

| Order | Rule | Logged reason |
|---|---|---|
| 1 | `track_routes` in `configs/genres.yaml` | `your song rule` |
| 2 | `artist_routes` (any credited artist, case-insensitive) | `your rule for <artist>` |
| 3 | Learned artists in `state/sort_state.json` | `<artist> sorted there before` |
| 4 | The master that holds the most songs by the same artists (first artist counts ×2). Skipped if the runner-up has more than half the top score. | `same artist is already there` |
| 5 | AI (Groq, Gemini or Ollama, from the same `finds.ranker` setting). Accepted only if the playlist name matches a master exactly and `confidence ≥ sort.min_confidence`. The song's first artist is then learned. | `AI: <why>` |
| - | Otherwise | `unsure` |

```mermaid
sequenceDiagram
  autonumber
  participant CLI as nightly-sort
  participant SP as Spotify API
  participant LF as Last.fm
  participant LLM as Free ranker
  participant FS as Local files
  participant NT as ntfy.sh

  CLI->>FS: settings, .env, state/sort_state.json, state/cache.json
  CLI->>SP: me, all playlists
  CLI->>FS: configs/genres.yaml (master names, routes, genre_rules)
  CLI->>SP: items of every master playlist
  CLI->>SP: find inbox by name among your playlists (create it, private, if missing and not dry run)
  CLI->>SP: inbox items, Liked Songs newer than last_liked_at
  CLI->>CLI: skip local files, duplicates, songs already in a master
  CLI->>CLI: routes, learned artists, artist match
  opt songs left and a free ranker is set
    CLI->>LF: artist.getinfo per song (tags)
    CLI->>LLM: masters, genre_rules, songs
    LLM-->>CLI: JSON playlist + confidence per song
  end
  opt not --dry-run
    CLI->>SP: add songs to masters (chunks of 100)
    CLI->>SP: remove sorted and already-filed songs from the inbox
    CLI->>FS: state/sort_state.json (last_liked_at, learned_artists, runs)
    CLI->>NT: "sorted N new songs" (only if something was sorted or unsure)
  end
  CLI->>FS: save cache
```

Notes:

- First run without `--backfill-days`: liked songs are not sorted. Only the newest like time is stored.
- `last_liked_at` moves forward on every real run. Liked songs left `unsure` are not looked at again unless you use `--backfill-days`.
- Unsure inbox songs stay in the inbox for you to file by hand.
- Liked Songs is only read.
- Masters are matched by name among all playlists in your library. The inbox is matched among playlists you own.

## Sequence: makeover run

```mermaid
sequenceDiagram
  autonumber
  actor U as You
  participant CLI as spotify-makeover
  participant SP as Spotify API
  participant DDG as DuckDuckGo images
  participant FS as Local files

  U->>CLI: --audit
  CLI->>SP: me, all playlists, all items
  CLI->>FS: state/backups/my_library_audit.json, my_library_tracks.json
  U->>FS: write configs/genres.yaml
  U->>CLI: --execute --dry-run
  CLI->>FS: validate config
  CLI->>SP: items of source and sort playlists
  CLI->>FS: state/backups/sort_preview.json
  U->>CLI: --execute [--archive-old]
  CLI->>SP: route songs (track route, artist route, playlist default)
  CLI->>SP: create or reuse masters, add missing songs in chunks of 100
  CLI->>SP: make private or unfollow eligible old playlists
  CLI->>FS: append state/backups/cleanup_log.json
  CLI->>DDG: image search per master with a query (up to 3 query variants)
  CLI->>FS: state/covers/candidates/, state/covers/slug.jpg, _manifest.json
  CLI->>U: "Press Enter to upload"
  U->>FS: optionally swap a cover image
  U->>CLI: Enter
  CLI->>SP: upload cover per master
```

Cleanup touches a source playlist only when all of these hold:

- It is not a master, a Blend or a collaborative playlist.
- It could be read.
- None of its songs were left unsorted.
- Every master it fed merged without errors.

## Sequence: cloud run

```mermaid
sequenceDiagram
  autonumber
  participant CR as GitHub cron / Run workflow
  participant R as Actions runner (ubuntu, Python 3.12)
  participant C as actions/cache
  participant S as Repo secrets
  participant DF as daily-finds
  participant G as Your repo
  participant NT as ntfy.sh

  CR->>R: start (only if DAILY_FINDS_ENABLED == 'true')
  R->>G: checkout
  R->>R: pip install -r requirements.txt && pip install --no-deps -e .
  R->>C: restore state/cache.json (newest finds-cache-*)
  R->>S: read SPOTIFY_TOKEN_CACHE
  R->>R: write .spotify_token_cache
  R->>DF: daily-finds [--dry-run], env from secrets, CI=true
  DF-->>R: exit 0 (playlist written) or 1
  R->>R: always: delete .spotify_token_cache
  R->>G: always: commit state/finds_history.json + state/logs/*.json, pull --rebase -X theirs, push to the run's branch
  alt job failed
    R->>NT: "daily finds failed" with run link
  end
  R->>C: save state/cache.json as finds-cache-<run_id>
```

`nightly-sort.yml` has the same shape. Differences: gated by `NIGHTLY_SORT_ENABLED`; inputs `dry_run` and `backfill_days`; 20-minute timeout (daily finds: 45); cache key `sort-cache-<run_id>`, restoring from `sort-cache-` or `finds-cache-`; commits `state/sort_state.json`; alert "nightly sort failed".

Both workflows use the concurrency group `spotify-state`, so they never run at the same time. Both push to `${{ github.ref_name }}`: the default branch for scheduled runs, the chosen branch for manual runs.

## CI

```mermaid
flowchart LR
  P["push (not state/** only)<br/>or pull request"] --> CH["check (3.11), check (3.12)<br/>install, ruff check, ruff format --check,<br/>pytest, --help of all 3 commands"]
  P --> SE["secrets<br/>gitleaks on full history"]
```

Tests live in `tests/unit/`. They are offline: Spotify and HTTP calls are replaced by small fakes, `time.sleep` is patched, and `tests/conftest.py` points `DAILYFINDS_SETTINGS` at a file that does not exist, so tests use `configs/base.yaml` only and ignore your personal settings.

## Design decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| Discover outside Spotify's recommender | Development-mode apps cannot use recommendations, related artists, audio features or popularity. | Quality depends on Last.fm and Reddit data and on name matching in Spotify search. |
| Last.fm listener counts as the "mainstream" signal | No popularity field is available. | Last.fm undercounts some regions, hence the second, lower cap. |
| Last.fm tags as a second discovery path | Similar-artist data often comes back empty. | Tags are noisy. Generic tags are filtered with `discovery.generic_tags`. |
| Subreddit RSS for scene drops | No login needed. Finds songs days old. | Reddit rate-limits (429). Needs `Artist - Title` post titles. |
| Free LLM first, Claude optional, heuristic fallback | Zero running cost by default. The ranker never fails the run. | Free tiers have small request limits, so the prompt is compact and capped at `free_ranker_pool` candidates. |
| The LLM returns ids, not songs | The model can only choose from the candidate list. | Reasons are short (120 characters stored). |
| JSON files for state, committed by the bot | Simple to read and back up. No database. | Two schedulers writing at once produce conflicting histories. |
| GitHub Actions as the scheduler | Runs when your computer is off. Free for this usage. | The Spotify token lives in a secret and is refreshed by hand. Cron can start late. Ollama is not reachable. |
| One package, `src/` layout, shared modules | Each concern lives in one module; jobs do not import each other ([ADR 0002](adr/0002-src-layout-yaml-config.md)). | The package must be installed (editable) before the commands work. |
| YAML settings: shared base + personal overlay | Every tunable value is in one reviewed file; personal values stay out of it. | No schema check: a misspelled key in the overlay is silently ignored. |
| Shared concurrency group, rebase before push | Runs queue instead of overlapping. | On a conflict, `-X theirs` keeps the bot's version. |
| Nightly sort tries cheap rules before AI | Most songs are placed by routes or by artist. | `genre_rules` names masters in plain text and must be kept in sync by hand. |
| Unfollow, never delete | Spotify has no playlist delete. Owned playlists can be recovered for 90 days. | Followed playlists are not on the recovery page. You must follow them again yourself. |

## Failure modes

| Failure | Effect | Handling |
|---|---|---|
| `SPOTIPY_*` variable missing | Job stops before login | `get_spotify()` exits with `Missing ...: put them in <repo>/.env (see .env.example).` |
| Spotify token missing or lacks scopes, locally | Browser opens for login | `SpotifyOAuth(open_browser=True)` |
| Spotify token missing or refresh fails, in CI | Run fails | `RuntimeError` when `CI` is set, or `SpotifyOauthError` on refresh. Exit 1, ntfy alert. |
| One Spotify read fails (top artists, one playlist) | That input is skipped | `record_error`, continue. Errors on followed playlists are not logged. |
| Spotify search rate limit | Wait up to `rate_limits.spotify_max_wait_s` and retry once; longer: stop searching and use what was found | `sp_cached()` raises `RateLimited` |
| Last.fm call fails | That artist or tag is skipped | `record_error`, continue. "Artist not found" is cached as empty. |
| No `LASTFM_API_KEY` | No similar, tag or deep-cut discovery; no listener counts, so the mainstream filter is off | Logs a notice, continues |
| Reddit 429 or feed error | That subreddit is skipped | Tries after `rate_limits.reddit_retry_waits_s` (0, 8, 20 s), then `record_error` |
| LLM error, cut-off answer, refusal, no JSON | Heuristic ranking | `record_error("<ranker> ranking (falling back to heuristic)")` |
| LLM returns too few picks | Rest filled by heuristic score | Logged |
| No candidates after filtering | Nothing written | Logged; exit 0 if no errors |
| Errors after the playlist was written | Run counts as success | `main()` returns 0 when the playlist was written |
| Fatal error before writing | Exit 1 | Traceback printed; cache still saved |
| Makeover: merge into a master fails | Source playlists that fed it are not cleaned up | `cleanup_old` checks merge results |
| Makeover: no interactive terminal at the cover prompt | Covers built, not uploaded | Prints an upload command (the printed text is outdated; use `spotify-makeover --upload-covers`) |
| Nightly sort: a master was renamed in Spotify | That master is ignored | Logs `genre playlists not found (renamed?)` |
| Nightly sort: AI call fails | Rule-based placements are still written; the rest stay unsure | `record_error("AI sorting")`; exit 0 once changes are written |
| Nightly sort: `ranker` is `claude` or `none` | No AI placement | Logged; unmatched songs stay unsure |
| Nightly sort or makeover: `configs/genres.yaml` missing | Run stops | `Genre config not found: <path> (copy configs/genres.example.yaml)` |
