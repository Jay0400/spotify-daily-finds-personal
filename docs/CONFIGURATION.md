# Configuration reference

| Source | Read by | Format | In git |
|---|---|---|---|
| `configs/base.yaml` | all jobs | YAML, sectioned | Yes. Shared defaults. No personal values, no secrets. |
| `configs/settings.yaml` | all jobs | YAML, same structure as `base.yaml`, only the keys you change | Optional. Commit it in your private copy so CI uses it. Never in a pull request upstream. |
| `$DAILYFINDS_SETTINGS` | all jobs | Path to another overlay file, used instead of `configs/settings.yaml` | n/a |
| `configs/genres.yaml` | `spotify-makeover`, `nightly-sort` | YAML (or JSON via `--config x.json`) | Yes in your private copy, if you use the nightly sort in CI |
| `.env` | all jobs | `KEY=VALUE` lines | No (git-ignored) |
| Process environment / GitHub secrets | all jobs | Environment variables | Secrets are stored by GitHub |
| GitHub repository variables | workflows | `DAILY_FINDS_ENABLED`, `NIGHTLY_SORT_ENABLED` | Stored by GitHub |
| CLI flags | each command | See [CLI flags](#cli-flags) | n/a |

## How settings are loaded

1. `configs/base.yaml` is read.
2. The overlay is read: the file named by `DAILYFINDS_SETTINGS` if set, else `configs/settings.yaml`. A relative path is taken from the repo root. If the file does not exist, it is skipped without a message.
3. The two are deep-merged. Dicts merge key by key. Any other value (string, number, bool, list) in the overlay replaces the base value. Lists are replaced, not appended: an overlay `subreddits: [indieheads]` leaves only that one subreddit.
4. Keys the code does not read are ignored. A misspelled key has no effect and no warning.

Environment variables already set in the process win over `.env`.

Everything under `paths` and `finds.cover_image` is relative to the repo root. The repo root is the folder that holds `configs/` (found from the installed package; editable install required), or `DAILYFINDS_HOME` if set.

Example overlay:

```yaml
# configs/settings.yaml
finds:
  size: 40
  public: false
  subreddits: [indieheads, hiphopheads]
  free_ranker_pool: 70
sort:
  min_confidence: 0.7
```

Other environments (for example a test account): put a second overlay next to it and select it per run.

bash:

```bash
DAILYFINDS_SETTINGS=configs/settings.test.yaml daily-finds --dry-run
```

PowerShell:

```powershell
$env:DAILYFINDS_SETTINGS = "configs/settings.test.yaml"; daily-finds --dry-run
```

## `finds`: daily finds

`nightly-sort` reads `ranker` and `ranker_model` from this section too.

| Key | Type | Default | Description | What breaks if wrong |
|---|---|---|---|---|
| `playlist_name` | string | `⋆˚ daily finds ✧` | Exact name of the playlist to write. It is found among playlists you own. It is excluded from taste clusters. | Changing it creates a new playlist. The old one stays and becomes a taste cluster, so its songs count as known. Rename in Spotify first. |
| `playlist_description` | string | `fresh drops + under-the-radar picks, chosen daily` | Playlist description. ` ⋆ updated <dd mon>` is appended on every run. | Too long (Spotify allows about 300 characters): the update fails and the playlist is not written. |
| `public` | bool | `true` | Visibility when the playlist is created. | No effect on an existing playlist. Change visibility in Spotify. |
| `size` | int | `25` | Songs per day. | Above 100: Spotify rejects the replace call and the run fails. |
| `fresh_days` | int | `21` | A release counts as fresh within this many days. Applies to fresh releases and scene drops. | Too small: few fresh candidates. Too large: "fresh" songs are old. |
| `max_artist_listeners` | int | `400000` | Last.fm listener cap. Artists new to you above it count as mainstream and are dropped. | Too low: few candidates. Too high: mainstream songs pass. |
| `max_listeners_south_asian` | int | `40000` | Lower cap for artists whose Last.fm tags match `discovery.south_asian_tags` (Last.fm undercounts these audiences). | Same as above, for those artists only. |
| `max_mainstream_picks` | int | `3` | Max songs per day by big artists you already play. | Soft cap: ignored in the fill pass if the list is short. |
| `skip_film_songs` | bool | `true` | Drop titles matching `discovery.film_pattern` by artists you don't play. | `false`: more film soundtrack songs. |
| `per_genre_cap` | int | `5` | Max picks per taste cluster. Candidates with no cluster share one bucket. | Soft cap. Too low with a large `size` makes the fill pass do most of the work. |
| `history_days` | int | `45` | Don't repeat a song recommended within this many days. | Values above `recommended_days_kept` act like `recommended_days_kept`. |
| `seed_artists` | int | `30` | How many top weighted artists to expand. The top 2 of every cluster are added on top. | Higher: more Last.fm calls, longer runs. |
| `similar_per_seed` | int | `20` | `limit` for Last.fm `artist.getsimilar`. | Higher: more similar artists per seed, no extra calls. |
| `discovery_tags` | int | `14` | How many of your top Last.fm tags to explore (2 pages × 50 artists each). | `0` turns tag discovery off, and with empty similar-artist data you get few candidates. High values add calls and noise. |
| `fresh_check_artists` | int | `70` | Artists checked for new releases per run. About half go to your seeds, the rest to niche new artists. | High values mean many Spotify searches and longer runs (CI timeout: 45 minutes). |
| `deep_cut_artists` | int | `30` | Niche new artists to take top tracks from (2 each), per round. | `0` turns deep cuts off. |
| `niche_pool_size` | int | `240` | New-to-you artists under the mainstream line that the day's fresh-release checks and deep cuts rotate through. A new weighted order every day (closer matches more likely first; same order all day). | Too small: the same artists recur and the playlist shrinks as songs enter the 45-day history. Large: more Last.fm calls on a cold cache (cached 7 days). |
| `tag_page_rotation` | int | `3` | Last.fm tag pages read rotate by day: pages 1-2, then 3-4, then 5-6, ... over this many days. Deeper pages hold smaller artists. | `1` = always pages 1-2 (less variety). |
| `top_up_rounds` | int | `3` | Extra deep-cut rounds (each `deep_cut_artists` more artists from today's pool) while fewer than `size` usable songs are left after filtering (max 2 per artist). | `0` = no top-ups: the playlist can come out short. High values add Spotify searches. |
| `timezone` | string | `UTC` | Your IANA time zone (e.g. `Europe/Berlin`). Defines "today" for the no-repeat history, the playlist's "updated" date, the daily rotation and `--once-per-day`. | Wrong zone: a run just after your midnight counts as yesterday and `--once-per-day` skips the new day. |
| `subreddits` | list of strings | `[indieheads, hiphopheads, electronicmusic]` | Subreddit names, without `r/`, for scene drops. Subreddits listed in `discovery.fresh_only_subreddits` only count posts tagged `[FRESH]`. | A wrong name logs an error for that feed and is skipped. Pick subreddits that match your taste. |
| `ranker` | string | `auto` | `auto`, `groq`, `gemini`, `ollama`, `claude` or `none`. See [Ranker selection](#ranker-selection). | Unknown value: the call fails and the heuristic is used. |
| `ranker_model` | string | `""` | Model id for the free provider. Empty means the provider default (`llm.providers.<name>.model`). Not used for Claude. | Wrong id: HTTP error, heuristic fallback. |
| `free_ranker_pool` | int | `90` | Candidates sent to Groq, Gemini or Ollama. | Too high: Groq HTTP 413. Below `size`: the LLM cannot fill the list and the heuristic fills the rest. |
| `model` | string | `claude-opus-5-5` | Claude model id, used when the ranker is `claude`. | Wrong id: error, heuristic fallback. |
| `cover_image` | string (path) | `""` | Image uploaded when the playlist is first created. Relative to the repo root. Re-cropped to `covers.size` square and compressed. Empty: no cover. | Missing file: no cover, no error. Image under 300 px: `cover upload` error (playlist still written). `state/` is git-ignored, so for CI keep the image in a committed folder. |
| `recommended_days_kept` | int | `120` | How long picked songs stay in `recommended` in `state/finds_history.json`. | Lower than `history_days`: songs repeat sooner than `history_days` says. |
| `runs_kept` | int | `30` | Past runs kept in `runs` in the history file. Feedback from saved songs reads the last run. | `0` keeps every run, not none. Use at least `1`. |

## `sort`: nightly sort

| Key | Type | Default | Description | What breaks if wrong |
|---|---|---|---|---|
| `inbox_name` | string | `⋆ inbox ✉` | Name of the inbox playlist. Found among playlists you own; created private if missing (not in a dry run). | Changing it creates a new inbox. Songs in the old one are no longer sorted. Rename in Spotify first. |
| `inbox_description` | string | `drop songs here ⋆ they get sorted into the right playlist every night` | Description set when the inbox is created. | Only used at creation. |
| `min_confidence` | float | `0.6` | Minimum AI confidence (0 to 1) to place a song. | Too low: wrong playlists. Too high: most AI songs stay unsure. |
| `runs_kept` | int | `60` | Runs kept in `state/sort_state.json`. `learned_artists` is kept forever regardless. | `0` keeps every run, not none. |

## `llm`: language models

| Key | Default | Description |
|---|---|---|
| `providers.groq` | `base_url: https://api.groq.com/openai/v1`, `model: openai/gpt-oss-120b`, `key_env: GROQ_API_KEY` | Groq, OpenAI-compatible. |
| `providers.gemini` | `base_url: https://generativelanguage.googleapis.com/v1beta/openai`, `model: gemini-2.5-flash`, `key_env: GEMINI_API_KEY` | Gemini, OpenAI-compatible. |
| `providers.ollama` | `base_url: http://localhost:11434/v1`, `model: qwen3:8b`, `key_env: ""` | Local Ollama, no key. |
| `auto_order` | `[groq, gemini]` | Providers `ranker: auto` tries, in order, if their `key_env` is set. Then Claude. Providers with an empty `key_env` (Ollama) are never picked by `auto`. |
| `rank` | `temperature: 0.4`, `max_tokens: 3500`, `timeout_s: 600` | Daily finds call to a free provider. |
| `sort` | `temperature: 0.1`, `max_tokens: 3000`, `timeout_s: 300` | Nightly sort call. |
| `claude` | `max_tokens: 16000`, `effort: medium` | Claude ranker call. |

You can add another OpenAI-compatible provider under `providers` with `base_url`, `model` and `key_env`, then set `finds.ranker` to its name. Add it to `auto_order` if `auto` should find it.

### How a free provider is called

`POST <base_url>/chat/completions` with `temperature`, `max_tokens`, a system and a user message, and JSON mode (`response_format: json_object`). If the provider answers HTTP 400 mentioning JSON, the call is repeated once without JSON mode. Models with `gpt-oss` in the id also get `reasoning_effort: low`. An answer cut off by `max_tokens` counts as an error.

Claude ranker: `anthropic.Anthropic().beta.messages.create` with `finds.model`, `llm.claude.max_tokens`, `llm.claude.effort`, and JSON-schema output. It sees up to 160 candidates (fixed in code) with more detail per candidate than the free rankers.

### Ranker selection

`--no-llm` forces `none`. Otherwise `pick_ranker()` in `llm.py`:

| `finds.ranker` | Result |
|---|---|
| `groq` / `gemini` (or any provider with a `key_env`) | That provider if its key is set, else `none` (logged: `ranker is groq but GROQ_API_KEY is not set`). |
| `claude` | Claude if `ANTHROPIC_API_KEY` or `ANTHROPIC_AUTH_TOKEN` is set, else `none` (logged). |
| `ollama` | Ollama, no key check. If Ollama is not running, the call fails and the heuristic is used. |
| `none` | Heuristic score. |
| `auto` | First provider in `llm.auto_order` whose key is set, then `claude` (if an Anthropic key), else `none`. |

The nightly sort uses the same selection, but only providers in `llm.providers` place songs. If the result is `claude` or `none`, no AI placement happens.

## `discovery`: discovery filters

| Key | Default | Description |
|---|---|---|
| `generic_tags` | `seen live`, `favorites`, `pop`, `rock`, `indie`, ... (see the file) | Last.fm tags ignored when choosing discovery tags. Compared lower-case. Tags shorter than 3 characters are also ignored. |
| `south_asian_tags` | `hindi`, `bollywood`, `desi`, `punjabi`, `tamil`, ... | If any of an artist's tags contains one of these, `finds.max_listeners_south_asian` is the cap. |
| `film_pattern` | `\bfrom\s+["“]\|\btitle track\b\|\bOST\b` | Regex (case-insensitive) for film songs. |
| `junk_pattern` | `\b(sped ?up\|slowed\|reverb\|8d audio\|nightcore\|instrumental\|karaoke)\b` | Regex (case-insensitive) for edits that are always dropped. |
| `fresh_only_subreddits` | `[indieheads, hiphopheads, electronicmusic]` | Subreddits where only `[FRESH]` posts count. |
| `subreddit_posts_checked` | `30` | `Artist - Title` posts per subreddit searched on Spotify. |

Regexes are YAML single-quoted strings. Inside single quotes, write a single quote as `''`.

## `endpoints`: external services

| Key | Default | Used for |
|---|---|---|
| `lastfm` | `https://ws.audioscrobbler.com/2.0/` | Last.fm API |
| `reddit_feed` | `https://www.reddit.com/r/{sub}/new/.rss?limit=100` | Subreddit feed; `{sub}` is replaced |
| `ntfy` | `https://ntfy.sh/` | Phone notifications from the jobs. The workflows' failure alert uses `https://ntfy.sh/` directly. |
| `spotify_playlist` | `https://open.spotify.com/playlist/{id}` | Link in the "is ready" notification |
| `spotify_recover` | `https://www.spotify.com/account/recover-playlists/` | Shown after the makeover unfollows owned playlists |

## `http`

| Key | Default | Description |
|---|---|---|
| `user_agent` | `daily-finds/0.2 (personal music discovery script)` | Sent to Last.fm and Reddit. |
| `browser_user_agent` | a desktop Chrome string | Sent when the makeover downloads cover images. |
| `timeout_s` | `20` | Timeout for Last.fm, Reddit, ntfy and image downloads. |
| `spotify_timeout_s` | `30` | spotipy request timeout. |
| `spotify_retries` | `5` | spotipy retries. Status retries (3, on 500/502/503/504) are fixed in code. |

## `rate_limits`

| Key | Default | Description |
|---|---|---|
| `spotify_max_wait_s` | `60` | A Spotify 429 with a longer `Retry-After` stops all further searches for the run; the job uses what it found. |
| `lastfm_gap_s` | `0.22` | Pause after each uncached Last.fm call. |
| `reddit_retry_waits_s` | `[0, 8, 20]` | Waits before each try of a subreddit feed (retried on 429). |
| `reddit_gap_s` | `5` | Pause between subreddits. |
| `image_search_gap_s` | `1.5` | Pause between image searches (makeover). |

## `cache_days`

Lifetimes of entries in `state/cache.json`, in days.

| Key | Default | Entries |
|---|---|---|
| `lastfm_artist` | `7` | Last.fm similar artists, artist info, top tracks |
| `lastfm_tag` | `3` | Last.fm tag top artists |
| `spotify_track_search` | `14` | Spotify track search |
| `spotify_album_search` | `0.5` | Spotify album search (new releases) |
| `spotify_album_tracks` | `30` | Spotify album track lists |
| `max_age` | `30` | Entries older than this are dropped when the cache is saved |

## `covers`

| Key | Default | Description |
|---|---|---|
| `size` | `600` | Cover edge in pixels. If the JPEG is too big for Spotify (256 KB base64), quality drops, then the size shrinks in 60 px steps down to 300. |
| `candidates_per_master` | `3` | Cover candidates saved per master by the makeover. |

## `paths`

Relative to the repo root.

| Key | Default | Contents |
|---|---|---|
| `genres` | `configs/genres.yaml` | Default genre config for the makeover and the nightly sort |
| `history` | `state/finds_history.json` | Daily finds history |
| `sort_state` | `state/sort_state.json` | Nightly sort state |
| `cache` | `state/cache.json` | API cache |
| `logs` | `state/logs` | One JSON file per daily finds run |
| `backups` | `state/backups` | Makeover audit, track dump, sort preview, cleanup log |
| `covers` | `state/covers` | Makeover covers, candidates and manifest |

If you move `history`, `sort_state`, `cache` or `logs`, also change the paths in the workflows (`git add` lines and `actions/cache` paths) and in `.gitignore`.

## `configs/genres.yaml`

Copy `configs/genres.example.yaml` and edit it. Validated by `load_genres()` in `config.py`. Errors stop the command with a clear message. JSON with the same keys also works (`--config my-genres.json`; the file must end in `.json`).

```yaml
masters:
- name: indie
  description: indie, alt and singer-songwriter
  pinterest_search_query: site:pinterest.com dreamy bedroom window light film photo
  source_playlist_ids: ["<playlist id>", "<playlist id>"]
- name: throwbacks
  description: the songs you grew up with
sort_playlist_ids: ["<mixed playlist id>"]
unfollow_playlist_ids: ["<followed playlist id>"]
artist_routes:
  Artist Name: indie
track_routes:
  spotify:track:<id>: throwbacks
genre_rules:
- '- "indie" is independent music, not major-label pop.'
- '- "throwbacks" is anything released before 2016.'
```

| Key | Type | Default | Description | What breaks if wrong |
|---|---|---|---|---|
| `masters` | list of objects | required | Your genre playlists. Must not be empty. | Exit: `expected a non-empty 'masters' list`. |
| `masters[].name` | string | required | Playlist name. Unique. The makeover reuses a playlist you own with this exact name, or creates one. The nightly sort finds it by exact name. | Exit on duplicate or missing. Renaming in Spotify only: the makeover creates a new playlist; the nightly sort logs `genre playlists not found (renamed?)` and ignores it. |
| `masters[].description` | string | required | Playlist description, set on every makeover run. The nightly sort's AI also reads it. | Exit if missing. A vague description gives weaker AI sorting. |
| `masters[].pinterest_search_query` | string | none (optional) | Image search query for the cover. `site:` and quotes are removed in fallback queries. | Missing: that master gets no cover (logged). A poor query gives poor or no images. |
| `masters[].source_playlist_ids` | list of strings | `[]` | Playlists whose songs go to this master by default. Each id may appear in only one master. | Exit: `playlist <id> is a source of both ...`. |
| `sort_playlist_ids` | list of strings | `[]` | Mixed playlists. Their songs are placed only by `track_routes` and `artist_routes`. | Songs without a route stay unsorted, and that playlist is not cleaned up. |
| `unfollow_playlist_ids` | list of strings | `[]` | Followed playlists to unfollow without merging (for example ones the API cannot read). | Ids of playlists you own are skipped with a message. |
| `artist_routes` | map: artist name → master name | `{}` | Send all songs by an artist to a master. Case-insensitive. Any credited artist matches. Keys starting with `_` are ignored. Also used by the nightly sort. | Exit if the master name is unknown. |
| `track_routes` | map: track URI → master name | `{}` | Send one song to a master. Beats artist routes. Keys starting with `_` are ignored. Also used by the nightly sort. | Exit if the master name is unknown. |
| `genre_rules` | list of strings (or one string) | `[]` | Plain-language rules for the nightly sort's AI, one per line. Joined with newlines into the prompt. | Empty: the AI uses only descriptions and example artists. Rules naming a master that does not exist confuse the AI. Keep them in sync when you rename masters. |

Other top-level keys are ignored.

Routing order in the makeover: `track_routes`, then `artist_routes`, then the master whose `source_playlist_ids` contains the song's playlist. Each song lands in one master. Duplicates are removed by URI and by first artist + title. Local files are skipped (the API cannot add them).

Masters are set to public when created or reused.

## Environment variables

Loaded from `.env` in the repo root by `load_env()` in `config.py`. Format: `KEY=VALUE`, `#` comment lines, optional quotes, optional `export ` prefix. `KEY=` followed by only a `# comment` means empty. Text after ` #` is treated as a comment.

| Variable | Required | Used by | Description | What breaks if wrong |
|---|---|---|---|---|
| `SPOTIPY_CLIENT_ID` | Yes | all | Spotify app client ID (read by spotipy). | Exit with `Missing SPOTIPY_CLIENT_ID ...`. |
| `SPOTIPY_CLIENT_SECRET` | Yes | all | Spotify app client secret. | Missing: exit. Wrong: login or token refresh fails (`invalid_client`). |
| `SPOTIPY_REDIRECT_URI` | Yes | all | Must match the dashboard exactly: `http://127.0.0.1:8888/callback`. Also required in CI, though no browser is used. | Login fails with a redirect mismatch. |
| `LASTFM_API_KEY` | Strongly recommended | daily finds, nightly sort | Similar artists, tag discovery, deep cuts, listener counts. In the nightly sort, only adds tags to the AI prompt. | Missing: no listener counts, so the mainstream filter is off and candidates are few. |
| `GROQ_API_KEY` | Optional | daily finds, nightly sort | Groq ranker. | Invalid: HTTP 401, heuristic fallback. |
| `GEMINI_API_KEY` | Optional | daily finds, nightly sort | Gemini ranker. | Same. |
| `ANTHROPIC_API_KEY` | Optional | daily finds | Claude ranker (paid). `ANTHROPIC_AUTH_TOKEN` also works. | Same. |
| `NTFY_TOPIC` | Optional | daily finds, nightly sort, workflows | ntfy topic for phone messages. | Wrong topic: messages go to someone else's topic. |
| `DAILYFINDS_SETTINGS` | Optional | all | Overlay file instead of `configs/settings.yaml`. Relative paths start at the repo root. | Missing file: silently uses `configs/base.yaml` only. |
| `DAILYFINDS_HOME` | Optional | all | Repo root (where `configs/`, `state/` and `.env` are). Default: found from the installed package. | Wrong folder: `configs/base.yaml` not found. |
| `CI` | Set by GitHub Actions | all | When set, a missing or invalid Spotify token raises an error instead of opening a browser. | Setting it locally blocks the browser login. |
| `PYTHONIOENCODING` | Optional | all | `utf-8` makes Windows consoles print `⋆˚✧`. Without it, symbols that cannot print are shown as `?` (no crash). The workflows set it. | None. |
| `PYTHONUNBUFFERED` | Set by the workflows | all | Live log output in Actions. | None. |

## GitHub Actions

### Secrets

Both job workflows read the same secrets.

| Secret | Required | Becomes |
|---|---|---|
| `SPOTIPY_CLIENT_ID` | Yes | env var |
| `SPOTIPY_CLIENT_SECRET` | Yes | env var |
| `SPOTIPY_REDIRECT_URI` | Yes | env var |
| `SPOTIFY_TOKEN_CACHE` | Yes | written to `.spotify_token_cache`, deleted at the end of the job |
| `LASTFM_API_KEY` | Recommended | env var |
| `GROQ_API_KEY` | Optional | env var |
| `NTFY_TOPIC` | Optional | env var, and used by the failure alert step |

The workflows do not pass `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`. To use them in the cloud, add the secret and a line under `env:` in the run step (`Build today's playlist` or `Sort new songs into genre playlists`).

`ci.yml` uses only the built-in `GITHUB_TOKEN` (for gitleaks).

### Repository variables

| Variable | Effect |
|---|---|
| `DAILY_FINDS_ENABLED` | Must be `true` for `daily-finds.yml` to run, scheduled or manual (`if: vars.DAILY_FINDS_ENABLED == 'true'` on the job). |
| `NIGHTLY_SORT_ENABLED` | Must be `true` for `nightly-sort.yml` to run, scheduled or manual. |

### Workflow inputs (manual runs)

| Workflow | Input | Type | Default | Effect |
|---|---|---|---|---|
| daily finds | `dry_run` | boolean | `false` | Adds `--dry-run`. `state/logs/<date>.json` is still committed; Spotify and `state/finds_history.json` are unchanged. |
| nightly sort | `dry_run` | boolean | `false` | Adds `--dry-run`. |
| nightly sort | `backfill_days` | number | `0` | Passed as `--backfill-days`. |

### Other workflow settings

| Setting | daily finds | nightly sort | ci |
|---|---|---|---|
| Trigger | 5 overnight `cron` slots (UTC) with `--once-per-day`, manual | `cron: "0 18 * * *"` (UTC), manual | push (ignoring `state/**`), pull request |
| `timeout-minutes` | 45 | 20 | 10 (`check`) |
| Python | 3.12 | 3.12 | 3.11 and 3.12 |
| Install | `pip install -r requirements.txt && pip install --no-deps -e .` | same | `requirements-dev.txt` + `--no-deps -e .` |
| Cache | `state/cache.json`, key `finds-cache-<run_id>` | key `sort-cache-<run_id>`, restores `sort-cache-` or `finds-cache-` | pip cache |
| Commits | `state/finds_history.json`, `state/logs/*.json` | `state/sort_state.json` | none |
| Push target | `${{ github.ref_name }}` | `${{ github.ref_name }}` | n/a |
| Concurrency group | `spotify-state` | `spotify-state` | none |
| Permissions | `contents: write` | `contents: write` | `contents: read` |

## CLI flags

### daily-finds

| Flag | Default | Effect |
|---|---|---|
| `--dry-run` | off | Runs steps 1 to 4 and writes `state/logs/<date>.json` and the cache. Skips feedback, the playlist write, ntfy and `state/finds_history.json`. |
| `--no-llm` | off | Uses the heuristic ranker. |
| `-h`, `--help` | | Prints help. |

### nightly-sort

| Flag | Default | Effect |
|---|---|---|
| `--dry-run` | off | Shows where songs would go. Does not create the inbox, add or remove songs, save `state/sort_state.json` or notify. |
| `--backfill-days N` | `0` | Also sort songs liked in the last N days. |
| `-h`, `--help` | | Prints help. |

### spotify-makeover

Exactly one mode is required: `--audit`, `--execute` or `--upload-covers`.

| Flag | Kind | Allowed with | Effect |
|---|---|---|---|
| `--audit` | mode | | Read-only. Writes `state/backups/my_library_audit.json` and `state/backups/my_library_tracks.json`. |
| `--execute` | mode | options below | Merge, cleanup, then covers. Safe to re-run: masters are matched by name and only get missing songs. |
| `--upload-covers` | mode | | Uploads the newest `state/covers/<slug>.*` image for each master in `state/covers/_manifest.json`. |
| `--archive-old` | switch | `--execute` | Unfollow owned source playlists instead of making them private. |
| `--skip-covers` | switch | `--execute`, not with `--covers-only` | Merge and cleanup only. |
| `--covers-only` | switch | `--execute`, not with `--skip-covers` | Build covers for masters that already exist. No merge, no cleanup. |
| `--dry-run` | switch | `--execute` | Sort songs and write `state/backups/sort_preview.json`. Changes nothing. Has no effect with `--covers-only`. |
| `--config PATH` | path | any (used by `--execute`) | Genre config file. Default: `paths.genres` (`configs/genres.yaml`). A `.json` file is read as JSON. |

The `--help` texts give the same locations.

Cleanup behaviour:

| Old playlist | Default | `--archive-old` |
|---|---|---|
| Owned by you | Made private | Unfollowed (recoverable for 90 days) |
| Followed (someone else's) | Unfollowed | Unfollowed |
| Blend or collaborative | Untouched | Untouched |

A playlist counts as a Blend if its name or description contains "blend" (any case).

## Fixed values in code

Everything else is in `configs/base.yaml`.

| Value | Where | Meaning |
|---|---|---|
| 2 songs per artist | `diversify(per_artist=2)` in `daily_finds.py`; also stated in `SYSTEM` | Hard cap in both passes |
| Heuristic and taste weights | `heuristic_score()`, `read_taste()` | See [ARCHITECTURE.md](ARCHITECTURE.md#heuristic-score) |
| 4 tags per seed, 2 pages × 50 artists per tag, 300 similar artists checked | `gather_candidates()` | Discovery breadth |
| 3 tracks per new album, 2 top tracks per deep-cut artist | `fresh_releases()`, `gather_candidates()` | Candidates per artist |
| 160 candidates | `build_prompt(limit=160)` | Claude pool size |
| 120 characters | `picks_from()` | Stored reason length |
| `SYSTEM`, `SORT_SCHEMA_HINT` | `daily_finds.py`, `nightly_sort.py` | Prompts |
| 8 example artists per master, 8 songs in the notification | `nightly_sort.py` | Prompt and message size |
| 256 KB base64, 300 px minimum | `spotify.to_cover_jpeg` | Cover limits Spotify accepts |
| 3 tries with 4, 8, 12 s backoff, 40 results | `makeover._ddg_images` | Image search retries |
| `SCOPES` | `spotify.py` | Spotify permissions (one set for all jobs) |

## Files written at runtime

| File | Written by | Contents | In git |
|---|---|---|---|
| `.spotify_token_cache` | all | Spotify access and refresh token | No (secret) |
| `state/cache.json` | daily finds, nightly sort | Cached Last.fm and Spotify responses with timestamps | No (Actions cache in CI) |
| `state/finds_history.json` | daily finds | `recommended` (URI → date), `runs`, `kept_artists`, `playlist_name` | Yes, committed by the bot |
| `state/logs/<date>.json` | daily finds | `now`, `picks` (with kind, source, listeners, tags, reason), `candidates` (count) | Git-ignored, but force-added by the bot |
| `state/sort_state.json` | nightly sort | `last_liked_at`, `learned_artists`, `runs` | Yes, committed by the bot |
| `state/backups/my_library_audit.json`, `my_library_tracks.json` | makeover `--audit` | Playlist summaries, full track lists | No |
| `state/backups/sort_preview.json` | makeover `--execute --dry-run` | Songs per master, unsorted songs | No |
| `state/backups/cleanup_log.json` | makeover `--execute` | One entry per playlist changed (appended) | No |
| `state/covers/` | makeover | `candidates/`, chosen covers `<slug>.jpg`, `_manifest.json` | No |
