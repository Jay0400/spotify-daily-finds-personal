# Architecture

This page describes the working tree on 2026-11-06: `spotify_makeover.py`, `daily_finds.py`, `nightly_sort.py`, `.github/workflows/daily-finds.yml`, `.github/workflows/nightly-sort.yml` and `run_daily_finds.ps1`. `nightly_sort.py`, its workflow and the latest `daily_finds.py` changes were uncommitted and still being edited. Terms are defined in the [glossary](../README.md#glossary).

## Components

| Component | File | Type | Responsibility |
|---|---|---|---|
| Makeover | `spotify_makeover.py` | CLI, run by hand | Audit, merge into master playlists, cleanup, covers. Also holds shared helpers. |
| Shared helpers | `spotify_makeover.py` | Module | `load_env`, `log`, `header`, `record_error`, `finish`, `fetch_all_playlists`, `fetch_playlist_items`, `item_artists`, `item_label`, `chunks`, `to_cover_jpeg`, `SCOPES`, `TOKEN_CACHE`. |
| Daily finds | `daily_finds.py` | CLI, run daily | Taste, candidates, filter, rank, write, notify. Imports `spotify_makeover` as `sm`. Also a module for the nightly sort (`load_config`, `get_spotify`, `LastFM`, `Cache`, `pick_ranker`, `FREE_RANKERS`, `song_keys`, `notify`). |
| Nightly sort | `nightly_sort.py` | CLI, run nightly | Files newly liked songs and inbox songs into master playlists. Imports `daily_finds` as `df` and `spotify_makeover` as `sm`. |
| Last.fm client | `daily_finds.LastFM` | Class | `artist.getsimilar`, `artist.getinfo`, `tag.gettopartists`, `artist.gettoptracks`, with caching and a 0.22 s delay per call. |
| Cache | `daily_finds.Cache` | Class | JSON file `.finds_cache.json`. Per-entry TTL. Entries older than 30 days are dropped on save. |
| Rankers | `free_rank`, `claude_rank`, `heuristic_score` | Functions | Order candidates and pick the day's songs. |
| Cloud scheduler | `.github/workflows/daily-finds.yml`, `.github/workflows/nightly-sort.yml` | GitHub Actions | Run on cron, restore secrets and cache, commit state, alert on failure. Both use concurrency group `spotify-state`, so they never run at the same time. |
| Local scheduler | `run_daily_finds.ps1` + Windows task `Spotify daily finds` | PowerShell | Optional fallback. Runs the script and appends to `finds_log/scheduled.log`. |

### External services

| Service | Used by | Endpoint / library | Auth |
|---|---|---|---|
| Spotify Web API | both | `spotipy` | OAuth Authorization Code, token in `.spotify_token_cache` |
| Last.fm API | daily finds | `https://ws.audioscrobbler.com/2.0/` | `LASTFM_API_KEY` |
| Reddit | daily finds | `https://www.reddit.com/r/<sub>/new/.rss?limit=100` (Atom) | None |
| Groq | daily finds | `https://api.groq.com/openai/v1/chat/completions` | `GROQ_API_KEY` |
| Gemini | daily finds | `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` | `GEMINI_API_KEY` |
| Ollama | daily finds | `http://localhost:11434/v1/chat/completions` | None |
| Anthropic (Claude) | daily finds | `anthropic` SDK, `client.beta.messages.create` | `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` |
| ntfy.sh | daily finds, workflow | `https://ntfy.sh/` | Topic name (`NTFY_TOPIC`) |
| DuckDuckGo images | makeover | `ddgs` (falls back to `duckduckgo_search`) | None |
| Pinterest CDN | makeover | `i.pinimg.com` image downloads | None |

## Data flow: daily finds

```mermaid
flowchart LR
  A["1 taste<br/>top + recent artists,<br/>now playing, own playlists"] --> B["2 candidates<br/>fresh releases, deep cuts,<br/>scene drops"]
  B --> C["3 filter<br/>known, recent, junk,<br/>duplicate, mainstream, film"]
  C --> D["4 rank<br/>LLM or heuristic,<br/>then diversify"]
  D --> E["5 write<br/>replace playlist,<br/>history, ntfy"]
  H[("finds_history.json")] --> A
  H --> C
  E --> H
  E --> L[("finds_log/date.json")]
```

### Step details

| Step | What happens | Key settings |
|---|---|---|
| 1 taste | Weights artists: short-term top artists ×3, medium-term ×2 (decaying by rank), each recent play +0.5, now-playing artist +4, top 15 artists of the now-playing playlist +2, kept artists from past runs +1.5 per kept song. Reads every playlist in your library except the daily finds playlist. All readable songs become known songs (by URI and by a key per credited artist + title, ignoring brackets and ` - ...` suffixes); first-credited artists become known artists. Read errors on followed playlists are ignored. Only owned, non-protected playlists become taste clusters. Then reads all of Liked Songs into the known sets. If no listening data, uses playlist contents for weights. | none |
| 2 candidates | Seeds = top `seed_artists` plus the top 2 artists of every cluster. Last.fm similar artists per seed. Last.fm tag discovery: the seeds' top 4 tags (minus generic tags), top `discovery_tags` tags, 2 pages × 50 artists each. New-to-you artists under the listener cap become "niche". Fresh releases: Spotify album search `artist:"X" year:<last year>-<this year>`, released within `fresh_days`, first 3 tracks. Deep cuts: Last.fm top tracks of niche artists, matched on Spotify. Scene drops: first 30 "Artist - Title" posts per subreddit, matched on Spotify, released within `fresh_days`. Every candidate gets Last.fm listeners and tags. | `seed_artists`, `similar_per_seed`, `discovery_tags`, `fresh_check_artists`, `deep_cut_artists`, `fresh_days`, `subreddits` |
| 3 filter | Drops, in order: already in your library (URI, or any credited artist + title matches a known song), recommended within `history_days`, sped-up/slowed/reverb/8D/nightcore/instrumental/karaoke, duplicates, mainstream new-to-you artists, film songs from new-to-you artists. | `history_days`, `max_artist_listeners`, `max_listeners_south_asian`, `skip_film_songs` |
| 4 rank | Picks the ranker. Sends the top candidates (by heuristic score) to the LLM. Validates returned ids. Fills any shortfall by heuristic score. Applies caps (see diversify). | `ranker`, `free_ranker_pool`, `ranker_model`, `model`, `size`, `per_genre_cap`, `max_mainstream_picks` |
| 5 write | Finds the playlist by exact name among playlists you own, or creates it (and uploads `cover_image`). Updates the description with today's date. Replaces all items. Sends ntfy. Saves history. | `playlist_name`, `playlist_description`, `public`, `cover_image` |

### Heuristic score

Used to pre-sort candidates for the LLM, to fill shortfalls, and as the full ranker when no LLM is available.

| Term | Value |
|---|---|
| Base by kind | scene drop 1.2, fresh 1.0, deep cut 0.6 |
| Similarity | `+ min(sim, 3) / 3` |
| Smallness | `+ max(0, 1 - log10(listeners) / log10(cap × 10))` when listeners are known |
| Mainstream | `- 0.8` |
| Film song | `- 0.4` |
| Matches now-playing playlist | `+ 0.5` |

### Diversify (caps)

`diversify()` keeps ranking order and applies caps in two passes.

| Cap | Pass 1 (strict) | Pass 2 (loose, only if the list is still short) |
|---|---|---|
| Per artist: 2 (hard-coded) | yes | yes |
| Per taste cluster: `per_genre_cap` | yes | no |
| Mainstream: `max_mainstream_picks` | yes | no |

So the cluster and mainstream caps are soft. They can be exceeded when there are not enough candidates.

## Sequence: daily finds run

```mermaid
sequenceDiagram
  autonumber
  participant CLI as daily_finds.py
  participant SP as Spotify API
  participant LF as Last.fm
  participant RD as Reddit RSS
  participant LLM as Ranker
  participant FS as Local files
  participant NT as ntfy.sh

  CLI->>FS: load finds_config.json, .env, finds_history.json, .finds_cache.json
  CLI->>SP: OAuth with cached token (browser login if needed, error in CI)
  CLI->>SP: me, top artists, recently played, playlists and items, Liked Songs, currently playing
  opt not --dry-run
    CLI->>SP: saved-tracks check for yesterday's picks (feedback)
  end
  CLI->>LF: artist.getsimilar per seed
  CLI->>LF: artist.getinfo per seed, tag.gettopartists per tag
  CLI->>SP: search albums per artist, album tracks (fresh releases)
  CLI->>LF: artist.gettoptracks (deep cuts)
  CLI->>SP: search track (deep cuts)
  CLI->>RD: GET /r/sub/new/.rss (retry on 429)
  CLI->>SP: search track (scene drops)
  CLI->>LF: artist.getinfo for every candidate
  CLI->>FS: save cache
  CLI->>CLI: filter
  alt ranker set
    CLI->>LLM: system prompt + taste + candidate list
    LLM-->>CLI: JSON picks with ids and reasons
  else none or error
    CLI->>CLI: heuristic score
  end
  CLI->>CLI: diversify to size
  CLI->>FS: write finds_log/date.json
  opt not --dry-run
    CLI->>SP: create or update playlist, replace items, upload cover if new
    CLI->>NT: "is ready" with top 3 picks
    CLI->>FS: write finds_history.json
  end
  CLI->>FS: save cache
```

## Sequence: makeover run

```mermaid
sequenceDiagram
  autonumber
  actor U as You
  participant CLI as spotify_makeover.py
  participant SP as Spotify API
  participant DDG as DuckDuckGo images
  participant FS as Local files

  U->>CLI: --audit
  CLI->>SP: me, all playlists, all items
  CLI->>FS: my_library_audit.json, my_library_tracks.json
  U->>FS: edit makeover_config.json
  U->>CLI: --execute --dry-run
  CLI->>FS: validate config
  CLI->>SP: playlists, items of source and sort playlists
  CLI->>FS: sort_preview.json
  U->>CLI: --execute [--archive-old]
  CLI->>SP: route songs (track route, then artist route, then playlist default)
  CLI->>SP: create or reuse masters, add missing songs in chunks of 100
  CLI->>SP: cleanup: make private or unfollow eligible old playlists
  CLI->>FS: append cleanup_log.json
  CLI->>DDG: image search per master (3 query variants)
  CLI->>FS: covers_preview/candidates, covers_preview/slug.jpg, _manifest.json
  CLI->>U: "Press Enter to upload"
  U->>FS: optionally swap a cover image
  U->>CLI: Enter
  CLI->>SP: upload cover per master
```

Cleanup only touches a source playlist when all of these hold:

- it is not a master and not protected (Blend or collaborative);
- it could be read;
- none of its songs were left unsorted;
- every master it fed merged without errors.

Owned playlists are made private by default, or unfollowed with `--archive-old`. Followed playlists are always unfollowed. Owned playlists listed in `unfollow_playlist_ids` are skipped.

## Sequence: nightly sort run

Placement order for each new song (first match wins):

| Order | Rule | Logged reason |
|---|---|---|
| 1 | `track_routes` in `makeover_config.json` | `your song rule` |
| 2 | `artist_routes` (any credited artist, case-insensitive) | `your rule for <artist>` |
| 3 | Learned artists in `sort_state.json` | `<artist> sorted there before` |
| 4 | Master holding the most songs by the same artists (first artist counts ×2). Skipped if the runner-up has more than half the top score. | `same artist is already there` |
| 5 | AI (free rankers only, same `ranker` setting). Accepted if the playlist name is exact and `confidence ≥ sort_min_confidence`. The first artist is then learned. | `AI: <why>` |
| - | Otherwise | `unsure` |

```mermaid
sequenceDiagram
  autonumber
  participant CLI as nightly_sort.py
  participant SP as Spotify API
  participant LF as Last.fm
  participant LLM as Free ranker
  participant FS as Local files
  participant NT as ntfy.sh

  CLI->>FS: load finds_config.json, .env, sort_state.json, cache
  CLI->>SP: me, all playlists
  CLI->>FS: makeover_config.json (master names, routes)
  CLI->>SP: items of every master playlist
  CLI->>SP: find inbox by name (create it, private, if missing and not dry run)
  CLI->>SP: inbox items, Liked Songs newer than last_liked_at
  CLI->>CLI: skip local files, duplicates, songs already in a master
  CLI->>CLI: rules, learned artists, artist match
  opt songs left and a free ranker is set
    CLI->>LF: artist.getinfo per song (tags)
    CLI->>LLM: masters, genre rules, songs
    LLM-->>CLI: JSON playlist + confidence per song
  end
  opt not --dry-run
    CLI->>SP: add songs to masters (chunks of 100)
    CLI->>SP: remove sorted and already-filed songs from the inbox
    CLI->>FS: sort_state.json (last_liked_at, learned_artists, runs)
    CLI->>NT: "sorted N new songs" (only if something was sorted or unsure)
  end
  CLI->>FS: save cache
```

Notes:

- First run without `--backfill-days`: liked songs are not sorted; only the newest `added_at` is stored.
- `last_liked_at` moves forward every real run. Liked songs left `unsure` are not seen again unless you use `--backfill-days`.
- Unsure inbox songs stay in the inbox for you to file.
- Liked Songs is only read.
- Masters are matched by name among all playlists in your library, without an owner check.

## Sequence: cloud scheduled run

```mermaid
sequenceDiagram
  autonumber
  participant CR as GitHub cron / Run button
  participant R as Actions runner (ubuntu, Python 3.12)
  participant C as actions/cache
  participant S as Repo secrets
  participant DF as daily_finds.py
  participant G as GitHub repo
  participant NT as ntfy.sh

  CR->>R: start at 02:30 UTC (may be late) or on dispatch
  R->>G: checkout
  R->>R: pip install -r requirements.txt
  R->>C: restore .finds_cache.json (latest finds-cache-*)
  R->>S: read SPOTIFY_TOKEN_CACHE
  R->>R: write .spotify_token_cache
  R->>DF: python -u daily_finds.py [--dry-run], env from secrets, CI=true
  DF-->>R: exit 0 (playlist written) or 1
  R->>R: always: delete .spotify_token_cache
  R->>G: always: commit finds_history.json + finds_log/*.json, pull --rebase -X theirs, push
  alt job failed
    R->>NT: "daily finds failed" with run link
  end
  R->>C: save .finds_cache.json under key finds-cache-run_id
```

The nightly sort workflow (`nightly-sort.yml`) has the same shape, with these differences: cron `0 18 * * *` (23:30 IST); inputs `dry_run` and `backfill_days`; 20-minute timeout; cache key `sort-cache-<run_id>` restoring from `sort-cache-` or `finds-cache-`; commits `sort_state.json` as `nightly sort YYYY-MM-DD`; failure alert "nightly sort failed".

## Design decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| Discover outside Spotify's recommender | Owner's report: in Spotify development mode, new apps cannot use recommendations, related artists, audio features, or popularity fields. The code uses none of them. | Candidate quality depends on Last.fm and Reddit data quality and on name matching in Spotify search. |
| Last.fm listener counts as the "mainstream" signal | No popularity field is available. Last.fm gives listeners per artist. | Last.fm undercounts South Asian audiences, hence the separate, lower `max_listeners_south_asian` cap and the tag-based detection (`SOUTH_ASIAN_TAGS`). |
| Last.fm genre tags as a second discovery path | Code comment: similar-artist data "has been coming back empty". Tags still work. | Tags are noisy. Generic tags are filtered with a fixed list (`GENERIC_TAGS`). |
| Subreddit RSS for scene drops | No login needed. Catches songs days old. | Reddit rate-limits (429). Matching relies on "Artist - Title" post titles. |
| Free LLM first, Claude optional, heuristic fallback | Zero running cost by default. The job never fails because of the ranker. | Free tiers have small request limits (Groq: about 8k tokens/minute), so the prompt is compact and limited to `free_ranker_pool` candidates. |
| LLM returns ids, not songs | The model can only choose from the candidate list. Ids are range-checked. | Reasons are short (120 chars max stored). |
| JSON files for state, no database | Simple, inspectable, committed to git by the bot. | Concurrent writers (local task and cloud job) produce conflicting histories. |
| GitHub Actions as the scheduler | Runs when the laptop is off. Free for this usage. | Spotify login must be stored as a secret and refreshed by hand if it breaks. Cron may start late. Ollama is not reachable. |
| Shared module | `daily_finds.py` reuses auth, logging and Spotify helpers from `spotify_makeover.py`; `nightly_sort.py` reuses both. | All scripts need `Pillow` and `ddgs` installed even though only the makeover uses them. |
| One concurrency group and rebase-before-push | Both workflows use group `spotify-state` and run `git pull --rebase -X theirs origin main` before pushing. | Runs queue instead of overlapping. On a conflict, the bot's own commit wins. |
| Nightly sort tries cheap rules before AI | Most songs are placed by routes or by artist; AI only sees the rest. | `genre_rules` in `makeover_config.json` names masters in plain text and must be kept in sync with them by hand. |
| Unfollow instead of delete | Spotify has no delete. Owned playlists can be recovered for 90 days. | Followed playlists are not in the recovery page; you must follow them again yourself. |

## Failure modes

| Failure | Effect | Handling in code |
|---|---|---|
| Spotify token missing or lacks scopes, locally | Browser opens for login | `SpotifyOAuth(open_browser=True)` |
| Spotify token missing or refresh fails, in CI | Run fails | `RuntimeError` when `CI` is set, or `SpotifyOauthError` on refresh. Exit 1, ntfy "failed" alert. |
| One Spotify read fails (top artists, a playlist) | That input is skipped | `record_error`, continue |
| Last.fm call fails | That artist or tag is skipped | `record_error`, continue. "Artist not found" (error 6) is cached as empty. |
| No `LASTFM_API_KEY` | No similar, tag or deep-cut discovery; no listener counts, so the mainstream filter is off | Logs a notice, continues with fresh releases of your artists and subreddits |
| Reddit 429 / feed error | That subreddit is skipped | 3 tries (0, 8, 20 s), then `record_error` |
| LLM error, cut-off answer, refusal, or no JSON | Heuristic ranking | `record_error("<ranker> ranking (falling back to heuristic)")` |
| LLM returns fewer picks than needed | Rest filled by heuristic score | Logged |
| No candidates left after filtering | Nothing written, exit 0 if no errors | Logged |
| ntfy fails | No phone message | `record_error`, run still counts as written |
| Errors after the playlist was written | Exit 0 | `main()` returns 0 when `written` is true |
| Fatal error before writing | Exit 1 | Traceback printed, cache still saved |
| Makeover: merge into a master fails | Source playlists that fed it are not cleaned up | `cleanup_old` checks merge results |
| Makeover: no interactive terminal at the cover prompt | Covers built but not uploaded | Prints `--upload-covers` instruction |
| Nightly sort: a master is renamed in Spotify | That master is ignored | Logs `genre playlists not found (renamed?)` |
| Nightly sort: AI call fails | Rule-based placements are still written; AI songs stay unsure | `record_error("AI sorting")`, so the run exits 1 and the workflow sends a failure alert |
| Nightly sort: `ranker` is `claude` or `none` | No AI placement | Logged; songs not matched by rules stay unsure |
