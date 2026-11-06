# Configuration reference

Sources, in order of precedence:

| Script | Lowest | Middle | Highest |
|---|---|---|---|
| `daily_finds.py` settings | `DEFAULTS` dict in code | `finds_config.json` (keys present override defaults) | none (no env or CLI overrides for settings) |
| Environment variables (both scripts) | `.env` file | | process environment (already-set variables win; `.env` uses `setdefault`) |

If `finds_config.json` is missing, `daily_finds.py` creates it from `DEFAULTS` and logs `created finds_config.json with default settings`. Unknown keys in `finds_config.json` are ignored.

## daily_finds.py settings (`finds_config.json`)

"Code default" is the `DEFAULTS` dict in `daily_finds.py` (source of truth). "Current" is `finds_config.json` in the working tree on 2026-11-06. `nightly_sort.py` loads the same file and uses `ranker`, `ranker_model` and `sort_min_confidence`.

| Key | Type | Code default | Current | Allowed values | Scope | What it does | What breaks if wrong |
|---|---|---|---|---|---|---|---|
| `playlist_name` | string | `⋆˚ daily finds ✧` | same | Any playlist name | Step 1, 5 | Exact name of the playlist to write. Excluded from taste clusters. | A new name creates a new playlist. The old one stays and becomes a taste cluster (its songs count as known). |
| `playlist_description` | string | `fresh drops + under-the-radar picks, chosen daily` | `made by my own bot ⋆ 50 new + under-the-radar songs, picked fresh every morning` | Short text (Spotify limits description length, about 300 characters) | Step 5 | Description. ` ⋆ updated <dd mon>` is appended. | Too long: Spotify rejects the update and the run fails before writing. |
| `public` | bool | `true` | `true` | `true`, `false` | Step 5, creation only | Visibility when the playlist is created. | Has no effect on an existing playlist. Change visibility in Spotify. |
| `size` | int | `25` | `50` | 1 to 100 | Step 4, 5 | Songs per day. | Above 100: Spotify's replace call rejects it and the run fails. |
| `fresh_days` | int | `21` | `21` | ≥ 1 | Step 2 | Release age limit for fresh releases and scene drops. | Too small: few fresh candidates. Too large: "fresh" songs are old. |
| `max_artist_listeners` | int | `400000` | `400000` | ≥ 1 | Step 2, 3, 4 | Listener cap: new-to-you artists above this count as mainstream and are dropped. | Too low: few candidates. Too high: mainstream songs pass. |
| `max_listeners_south_asian` | int | `40000` | `40000` | ≥ 1 | Step 2, 3, 4 | Listener cap for artists with a South Asian tag (`hindi`, `bollywood`, `desi`, `punjabi`, `tamil`, ...). | Same as above. The AI prompt tells the model to trust the MAINSTREAM flag, which uses this value. |
| `max_mainstream_picks` | int | `3` | `5` | ≥ 0 | Step 4 | Mainstream cap: mainstream songs (big artists you already play) allowed per day. | Soft cap: ignored in the second fill pass if the list is short. |
| `skip_film_songs` | bool | `true` | `true` | `true`, `false` | Step 3 | Drops titles matching `from "...`, `title track` or `OST` by artists you don't play. | `false`: more Bollywood soundtrack songs. |
| `per_genre_cap` | int | `5` | `9` | ≥ 1 | Step 4 | Max picks per taste cluster (candidates with no cluster share one `?` bucket). | Soft cap, like `max_mainstream_picks`. Too low with a large `size` makes the loose pass do most of the work. |
| `history_days` | int | `45` | `45` | 1 to 120 | Step 3 | Do not repeat a song recommended within this many days. | Values above 120 act like 120: history keeps only 120 days. |
| `seed_artists` | int | `30` | `30` | ≥ 1 | Step 2 | Top weighted artists to expand. The top 2 of every cluster are added too. | Higher means more Last.fm calls and a longer run. |
| `similar_per_seed` | int | `20` | `20` | 1 to Last.fm max | Step 2 | `limit` for `artist.getsimilar`. | Higher gives more similar artists per seed (no extra calls). Too low: few candidates when similar data exists. |
| `discovery_tags` | int | `14` | `18` | ≥ 0 | Step 2 | How many of your top Last.fm tags to explore (2 pages × 50 artists each). | 0 disables tag discovery. High values add calls and noise. |
| `fresh_check_artists` | int | `70` | `80` | ≥ 1 | Step 2 | Artists checked for new releases. Half the budget goes to your seeds, the rest to niche new artists. | High values mean many Spotify search calls and a longer run (CI timeout is 45 minutes). |
| `deep_cut_artists` | int | `30` | `30` | ≥ 0 | Step 2 | Niche new artists to pull top tracks from (2 tracks each). | 0 disables deep cuts. |
| `subreddits` | list of strings | `IndianHipHopHeads`, `indieheads`, `hiphopheads`, `electronicmusic` | same | Subreddit names without `r/` | Step 2 | Sources for scene drops. For `indieheads`, `hiphopheads`, `electronicmusic` only `[FRESH]` posts count (hard-coded). | A wrong name logs an error for that feed and is skipped. |
| `ranker` | string | `auto` | `auto` | `auto`, `groq`, `gemini`, `ollama`, `claude`, `none` | Step 4 | Which ranker to use. See [ranker selection](#ranker-selection). | Unknown value: error logged, heuristic used. |
| `free_ranker_pool` | int | `90` | not set (90) | ≥ `size` recommended | Step 4 | Candidates sent to Groq/Gemini/Ollama. | Too high: Groq HTTP 413. Below `size`: the LLM cannot fill the list and the heuristic fills the rest. |
| `ranker_model` | string | `""` | `""` | A model id of the chosen free provider | Step 4 | Overrides the free ranker's default model. Not used for Claude. | Wrong id: HTTP error, heuristic fallback. |
| `model` | string | `claude-opus-5-5` | same | An Anthropic model id | Step 4, `ranker=claude` only | Claude model. | Wrong id: error, heuristic fallback. |
| `sort_min_confidence` | float | `0.6` | not set | 0 to 1 | Nightly sort only | Minimum AI confidence to place a song. | Too low: wrong playlists. Too high: most AI songs stay unsure. |
| `cover_image` | string (path) | `covers_preview/daily-finds.jpg` | same | Path relative to the repo root | Step 5, creation only | Cover uploaded when the playlist is first created. Re-cropped to 600×600 and compressed below 256 KB base64. | Missing file: no cover, no error. Image under 300 px: `cover upload` error. |

### Free rankers (`FREE_RANKERS` in code)

All use an OpenAI-compatible `POST <base>/chat/completions` with `temperature 0.4`, `max_tokens 3500`, `response_format: json_object` (dropped and retried once on an HTTP 400 that mentions JSON), and a 600 s timeout. For `gpt-oss` models, `reasoning_effort` is set to `low`.

| Name | Base URL | Default model | Key env var |
|---|---|---|---|
| `groq` | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b` | `GROQ_API_KEY` |
| `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.5-flash` | `GEMINI_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | `qwen3:8b` | none |

Claude ranker: `anthropic.Anthropic().beta.messages.create` with `model` from config, `max_tokens 16000`, effort `medium`, JSON-schema output, up to 160 candidates in the full (non-compact) prompt.

### Ranker selection

`--no-llm` forces `none`. Otherwise `pick_ranker()`:

| `ranker` value | Result |
|---|---|
| `groq` / `gemini` | That provider if its key env var is set, else `none` (logged). |
| `claude` | Claude if `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, else `none` (logged). |
| `ollama` | Ollama, no key check. If Ollama is not running, the call fails and the heuristic is used. |
| `none` | Heuristic. |
| `auto` | First of: `groq` (if `GROQ_API_KEY`), `gemini` (if `GEMINI_API_KEY`), `claude` (if Anthropic key), else `none`. **`auto` never selects Ollama.** |

### Fixed values in code (not configurable)

| Value | Where | Meaning |
|---|---|---|
| 2 songs per artist | `diversify(per_artist=2)` | Hard cap, applied in both passes |
| 120 days | `main()` | `recommended` entries older than this are pruned |
| 30 runs | `main()` | Only the last 30 runs are kept in history |
| 30 days | `Cache.save()` | Cache entries older than this are dropped |
| 7 / 7 / 3 / 7 days | `LastFM` | Cache TTL for similar / info / tag top artists / top tracks |
| 0.22 s | `LastFM._call` | Delay after each uncached Last.fm call |
| 30 posts | `gather_candidates` | Posts per subreddit searched on Spotify |
| 5 s | `gather_candidates` | Pause between subreddits |
| `GENERIC_TAGS`, `SOUTH_ASIAN_TAGS` | top of file | Tags ignored for discovery; tags that switch to the South Asian cap |
| `JUNK`, `FILM` regexes | top of file | Edit and film-song detection |
| `INBOX_NAME = "⋆ inbox ✉"` | `nightly_sort.py` | Inbox playlist name (created private if missing) |
| AI sort call | `nightly_sort.ai_sort` | `temperature 0.1`, `max_tokens 3000`, 300 s timeout; free rankers only |
| 60 runs | `nightly_sort.main` | Runs kept in `sort_state.json` |

## Environment variables

Loaded from `.env` by `spotify_makeover.load_env()` (both scripts). Format: `KEY=VALUE`, `#` comment lines, optional quotes, optional `export `, inline comments only when preceded by a space and the value is not empty.

> **Known issue:** a line like `GROQ_API_KEY=        # free tier: ...` sets the value to `# free tier: ...`. Delete unused lines from `.env` or remove their comments.

| Variable | Required | Used by | Default | Description | What breaks if wrong |
|---|---|---|---|---|---|
| `SPOTIPY_CLIENT_ID` | yes | both | none | Spotify app client ID (read by spotipy). | Makeover exits with `Missing ...`. Daily finds fails in spotipy. |
| `SPOTIPY_CLIENT_SECRET` | yes | both | none | Spotify app client secret. | Login or token refresh fails. |
| `SPOTIPY_REDIRECT_URI` | yes | both | none | Must match the dashboard exactly. Use `http://127.0.0.1:8888/callback`. Also required in CI, though no browser is used. | Login fails with a redirect mismatch. |
| `LASTFM_API_KEY` | strongly recommended | daily finds | none | Enables similar artists, tag discovery, deep cuts, listener counts. | Without it the mainstream filter is off and candidates are few. |
| `GROQ_API_KEY` | optional | daily finds | none | Groq ranker. | Invalid: HTTP 401, heuristic fallback. |
| `GEMINI_API_KEY` | optional | daily finds | none | Gemini ranker. | Same. |
| `ANTHROPIC_API_KEY` | optional | daily finds | none | Claude ranker (paid). `ANTHROPIC_AUTH_TOKEN` also counts. | Same. |
| `NTFY_TOPIC` | optional | daily finds, workflow | none | ntfy topic for phone messages. A shared secret. | Wrong topic: messages go to someone else's topic. |
| `CI` | set by GitHub Actions | daily finds | unset | When set, a missing/invalid Spotify token raises an error instead of opening a browser. | Setting it locally prevents the browser login. |
| `PYTHONIOENCODING` | recommended on Windows | both | unset | Set to `utf-8` so playlist names print. Set by `run_daily_finds.ps1` and the workflow. | `UnicodeEncodeError` on Windows consoles. |

`nightly_sort.py` uses the same variables as daily finds, except that Claude is never used for sorting (`ranker: "claude"` means no AI placement). `LASTFM_API_KEY` there only adds tags to the AI prompt.

### GitHub Actions secrets

| Secret | Required | Becomes |
|---|---|---|
| `SPOTIPY_CLIENT_ID` | yes | env var |
| `SPOTIPY_CLIENT_SECRET` | yes | env var |
| `SPOTIPY_REDIRECT_URI` | yes | env var |
| `SPOTIFY_TOKEN_CACHE` | yes | contents of `.spotify_token_cache` written to disk |
| `LASTFM_API_KEY` | recommended | env var |
| `GROQ_API_KEY` | optional | env var |
| `NTFY_TOPIC` | optional | env var, and used by the failure alert step |

Both workflows use the same secrets. Neither passes `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`. To use them in the cloud, add a secret and a line under `env:` in the run step ("Build today's playlist" / "Sort new songs into genre playlists").

## Workflow inputs

| Workflow | Input | Type | Default | Effect |
|---|---|---|---|---|
| `daily finds` | `dry_run` | boolean | `false` | Adds `--dry-run`. Picks are logged and `finds_log/<date>.json` is still committed; Spotify and `finds_history.json` are unchanged. |
| `nightly sort` | `dry_run` | boolean | `false` | Adds `--dry-run`. |
| `nightly sort` | `backfill_days` | number | `0` | Passed as `--backfill-days`. |

## daily_finds.py CLI flags

| Flag | Type | Default | Effect |
|---|---|---|---|
| `--dry-run` | switch | off | Runs steps 1 to 4, writes `finds_log/<date>.json` and the cache. Skips feedback, the playlist write, ntfy and `finds_history.json`. |
| `--no-llm` | switch | off | Uses the heuristic ranker. |
| `-h`, `--help` | switch | | Prints help. Does not create `finds_config.json`. |

## nightly_sort.py CLI flags

| Flag | Type | Default | Effect |
|---|---|---|---|
| `--dry-run` | switch | off | Shows where songs would go. Does not create the inbox, add or remove songs, save `sort_state.json` or notify. |
| `--backfill-days N` | int | `0` | Also sort songs liked in the last N days (overrides `last_liked_at` for this run). |
| `-h`, `--help` | switch | | Prints help. |

## spotify_makeover.py CLI flags

Exactly one mode is required.

| Flag | Type | Default | Allowed with | Effect |
|---|---|---|---|---|
| `--audit` | mode | | `--config` (ignored) | Read-only. Writes `my_library_audit.json` and `my_library_tracks.json`. |
| `--execute` | mode | | all options below | Merge, then cleanup, then covers. Safe to re-run: masters are matched by name and only get missing songs. |
| `--upload-covers` | mode | | | Uploads the newest `covers_preview/<slug>.*` for each slug in `_manifest.json`. |
| `--archive-old` | switch | off | `--execute` | Unfollow owned source playlists instead of making them private. |
| `--skip-covers` | switch | off | `--execute`; not with `--covers-only` | Merge and cleanup only. |
| `--covers-only` | switch | off | `--execute`; not with `--skip-covers` | Build covers for masters that already exist. No merge, no cleanup. |
| `--dry-run` | switch | off | `--execute` | Sort songs and write `sort_preview.json`. **Ignored with `--covers-only`**: covers are still searched and the upload prompt still appears. |
| `--config PATH` | path | `makeover_config.json` next to the script | any | Config file. A relative path is resolved from the current directory. |

Using `--archive-old`, `--skip-covers`, `--covers-only` or `--dry-run` without `--execute` is an argument error.

### Cleanup behaviour

| Old playlist | Default | `--archive-old` |
|---|---|---|
| Owned by you | Made private | Unfollowed (recoverable for 90 days) |
| Followed (someone else's) | Unfollowed | Unfollowed |
| Blend or collaborative | Untouched | Untouched |
| Already private, owned | Skipped (`already private`) | Unfollowed |

A playlist counts as a Blend if its name or description contains "blend" (any case).

## makeover_config.json schema

```json
{
  "masters": [
    {
      "name": "✦ hip hop",
      "description": "heavy bass for late drives.",
      "source_playlist_ids": ["<playlist id>", "<playlist id>"],
      "pinterest_search_query": "site:pinterest.com night street car moody aesthetic film photo"
    }
  ],
  "sort_playlist_ids": ["<mixed playlist id>"],
  "unfollow_playlist_ids": ["<followed playlist id>"],
  "artist_routes": { "Seedhe Maut": "☾⋆ desi hip hop" },
  "track_routes": { "spotify:track:<id>": "✧˖° new pop" }
}
```

| Key | Type | Required | Default | Rules | What breaks if wrong |
|---|---|---|---|---|---|
| `masters` | list of objects | yes | | Non-empty. | Exit: `expected a non-empty 'masters' list`. |
| `masters[].name` | string | yes | | Unique. Matched by exact name against playlists you own. | Exit on duplicate. A renamed master creates a new playlist. |
| `masters[].description` | string | yes | | Set on every run. | Exit if missing. |
| `masters[].pinterest_search_query` | string | no | | Image search query. `site:` and quotes are stripped in fallback queries. | Missing: that master gets no cover. A poor query gives poor or no covers. |
| `genre_rules` | list of strings | no | `[]` | One plain-language rule per line for the nightly sort's AI, for example `- "indie" is non-film independent music`. Joined with newlines. | Empty: the AI uses only playlist descriptions and example artists. Names that don't match a master confuse the AI. |
| `masters[].source_playlist_ids` | list of strings | no | `[]` | Each id may appear in only one master. | Exit: `playlist <id> is a source of both ...`. |
| `sort_playlist_ids` | list of strings | no | `[]` | Mixed playlists. Songs are placed only by routes. | Unrouted songs stay unsorted and the playlist is not cleaned up. |
| `unfollow_playlist_ids` | list of strings | no | `[]` | Followed playlists to unfollow without merging. Owned ids are skipped. | |
| `artist_routes` | object: artist → master name | no | `{}` | Case-insensitive. Any credited artist matches. Keys starting with `_` are ignored (use for comments). | Exit if the master name is unknown. |
| `track_routes` | object: track URI → master name | no | `{}` | Beats artist routes. Keys starting with `_` are ignored. | Exit if the master name is unknown. |

Routing order per song: `track_routes` → `artist_routes` → the master whose `source_playlist_ids` contains the song's playlist. Each song lands in one master. Duplicates are removed by URI and by lead artist + title. Local files are skipped.

Masters are always set to public when created or reused.

## Files written at runtime

| File | Written by | Contents | In git |
|---|---|---|---|
| `.spotify_token_cache` | both | Spotify access and refresh token | no (secret) |
| `.finds_cache.json` | daily finds | `{"lfm:<method>:<params>": {"t": <unix time>, "v": <response>}}` | no (Actions cache in CI) |
| `finds_history.json` | daily finds | `recommended` (uri → date), `runs` (date, picks uri → artist, `feedback_done`, `kept`), `kept_artists`, `playlist_name` | yes, committed by the bot |
| `finds_log/<date>.json` | daily finds | `now`, `picks` (uri, name, artists, release_date, kind, source, cluster, sim, listeners, tags, reason), `candidates` | ignored locally; force-added by the bot |
| `sort_state.json` | nightly sort | `last_liked_at`, `learned_artists` (artist → master), `runs` (at, sorted, unsure) | not in `.gitignore`; force-added by the nightly bot |
| `finds_log/scheduled.log` | `run_daily_finds.ps1` | Console output of each scheduled run | no |
| `my_library_audit.json`, `my_library_tracks.json` | makeover `--audit` | Playlist summaries; full track lists | no |
| `sort_preview.json` | makeover `--execute --dry-run` | Songs per master, unsorted songs | no |
| `cleanup_log.json` | makeover `--execute` | One entry per playlist changed (appended) | no |
| `covers_preview/` | makeover | Candidates, chosen covers, `_manifest.json` | only `daily-finds.jpg` |
