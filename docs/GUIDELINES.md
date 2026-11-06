# Guidelines: if you want to X, do Y

Settings are keys in `configs/settings.yaml` (your overlay on `configs/base.yaml`), written as `section.key`. For example `finds.size: 40` means:

```yaml
finds:
  size: 40
```

After a change, run `daily-finds --dry-run` (or `nightly-sort --dry-run`), then commit and push so the cloud run uses it. Full reference: [CONFIGURATION.md](CONFIGURATION.md). Replace `<you>/<your-repo>` with your repository.

## Daily playlist

| If you want to... | Do this |
|---|---|
| Get more or fewer songs | Set `finds.size` (1 to 100). |
| Get more niche artists | Lower `finds.max_artist_listeners` (for example `150000`). |
| Allow bigger artists | Raise `finds.max_artist_listeners` and `finds.max_mainstream_picks`. |
| See fewer film soundtrack songs | Keep `finds.skip_film_songs: true`; lower `finds.max_listeners_south_asian`. |
| Spread picks across more genres | Lower `finds.per_genre_cap`. |
| Get only very new songs | Lower `finds.fresh_days`; set `finds.deep_cut_artists: 0`. |
| Let a song come back sooner | Lower `finds.history_days`. Values above `finds.recommended_days_kept` have no extra effect. |
| Use subreddits for your scene | Set `finds.subreddits` (names without `r/`). The list replaces the default. Posts must look like `Artist - Title`. For big subreddits that tag new songs `[FRESH]`, also list them in `discovery.fresh_only_subreddits`. |
| Get more variety | Raise `finds.discovery_tags` and `finds.deep_cut_artists`. Runs take longer. |
| Make runs faster | Lower `finds.fresh_check_artists`, `finds.deep_cut_artists`, `finds.seed_artists`. |
| Ignore a noisy Last.fm tag | Add it to `discovery.generic_tags` (copy the whole list from `base.yaml`; lists are replaced). |
| Drop more kinds of edits | Extend `discovery.junk_pattern`. |
| Rename the playlist | Rename it in Spotify first, then set `finds.playlist_name` to the same name. Changing only the config creates a new playlist. |
| Make the playlist private | Set `finds.public: false` before the first run. Afterwards, change it in Spotify. |
| Set a cover | Upload one in Spotify. `finds.cover_image` is used only when the playlist is created. |
| Change the description | Set `finds.playlist_description`. ` ⋆ updated <date>` is added automatically. |

## Ranking

| If you want to... | Do this |
|---|---|
| Use Groq (free) | Put `GROQ_API_KEY` in `.env` and in the repo secrets. Keep `finds.ranker: auto`, or set `groq`. |
| Use Gemini (free tier) | Put `GEMINI_API_KEY` in `.env`; set `finds.ranker: gemini`. For the cloud, add the secret and a `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}` line to the run step's `env:` in both workflows. Read the [data-use note](SECURITY.md#policy-notes). |
| Use Claude (paid) | Put `ANTHROPIC_API_KEY` in `.env`; set `finds.ranker: claude`; choose the model with `finds.model`. For the cloud, add the secret and an `ANTHROPIC_API_KEY` env line to `daily-finds.yml`. The nightly sort does not use Claude. |
| Use a local model | Install Ollama, run `ollama pull qwen3:8b`, set `finds.ranker: ollama`. `auto` never picks Ollama. Local runs only. |
| Use another model on a free provider | Set `finds.ranker_model` to that provider's model id, or change `llm.providers.<name>.model`. |
| Add another OpenAI-compatible provider | Add it under `llm.providers` with `base_url`, `model`, `key_env`; set `finds.ranker` to its name. |
| Skip AI | Run with `--no-llm`, or set `finds.ranker: none`. |
| Fix Groq HTTP 413 | Lower `finds.free_ranker_pool`. |
| Fix "answer was cut off" | Raise `llm.rank.max_tokens` (or `llm.sort.max_tokens`), or lower `finds.free_ranker_pool`. |

## Scheduling

| If you want to... | Do this |
|---|---|
| Change the run time | Edit the `cron:` line in `.github/workflows/daily-finds.yml` or `nightly-sort.yml`. Cron is in UTC: subtract your UTC offset from your local time. Example: 07:00 at UTC+2 is `0 5 * * *`; 07:00 at UTC-5 is `0 12 * * *`. |
| Turn a workflow on | Set the repository variable `DAILY_FINDS_ENABLED` or `NIGHTLY_SORT_ENABLED` to `true`. |
| Turn a workflow off | Set the variable to `false`, or `gh workflow disable daily-finds.yml --repo <you>/<your-repo>`. |
| Run now in the cloud | `gh workflow run daily-finds.yml --repo <you>/<your-repo>` |
| Do a cloud dry run | `gh workflow run daily-finds.yml --repo <you>/<your-repo> -f dry_run=true` |
| Run on your own computer instead | See [SETUP.md](SETUP.md#optional-run-daily-finds-on-your-own-computer-instead). Turn the cloud workflow off first. |
| Get phone notifications | Pick a long random topic, set `NTFY_TOPIC` in `.env` and as a secret, subscribe in the ntfy app. |
| Stop phone notifications | Remove `NTFY_TOPIC` from `.env` and run `gh secret delete NTFY_TOPIC --repo <you>/<your-repo>`. |

## Makeover

| If you want to... | Do this |
|---|---|
| See your library before changing anything | `spotify-makeover --audit`, then read `state/backups/my_library_audit.json`. |
| Add a master playlist | Add an entry to `masters` in `configs/genres.yaml`. Run `spotify-makeover --execute --dry-run`, then `--execute`. |
| Send an artist to a master | Add `Artist Name: <master name>` under `artist_routes`. |
| Send one song to a master | Add `spotify:track:<id>: <master name>` under `track_routes`. |
| Split a mixed playlist song by song | Add its id to `sort_playlist_ids` and add routes for its artists. |
| Drop a followed playlist without merging | Add its id to `unfollow_playlist_ids`. |
| Remove old playlists instead of making them private | Add `--archive-old`. |
| Merge without covers | `spotify-makeover --execute --skip-covers` |
| Skip the cover for one master | Leave out its `pinterest_search_query`. |
| Redo covers only | `spotify-makeover --execute --covers-only`. `--dry-run` has no effect in this mode. |
| Use your own cover image | After covers are built, replace `state/covers/<slug>.jpg` with any image, then press Enter or run `spotify-makeover --upload-covers`. |
| Use a JSON genre config | `spotify-makeover --execute --config my-genres.json` |
| Get a removed playlist back | See [OPERATIONS.md, R11](OPERATIONS.md#r11-undo-makeover-changes). |

## Nightly sort

| If you want to... | Do this |
|---|---|
| Use it without the makeover | Write `configs/genres.yaml` with `masters` naming playlists you already have. Leave `source_playlist_ids` empty. |
| File a song from anywhere in Spotify | Add it to the inbox playlist (`sort.inbox_name`, default `⋆ inbox ✉`). It is filed that night. |
| Rename the inbox | Rename it in Spotify, then set `sort.inbox_name` to the same name. |
| Sort likes from before the first run | Run once with `--backfill-days N` (cloud: `-f backfill_days=N`). |
| Fix where an artist goes | Add the artist to `artist_routes` in `configs/genres.yaml`. Routes beat learned artists. |
| Forget a learned artist | Delete it from `learned_artists` in `state/sort_state.json`, commit, push. |
| Make the AI stricter | Raise `sort.min_confidence`. |
| Help the AI with a genre | Add a line to `genre_rules` in `configs/genres.yaml`, for example `- "throwbacks" is anything released before 2016.` |
| Rename a master | Rename it in Spotify, then update `masters` and `genre_rules` in `configs/genres.yaml`. |

## Data and state

| If you want to... | Do this |
|---|---|
| See why a song was picked | `state/logs/<date>.json` → `picks[].reason`, `source`, `kind`. |
| Forget past recommendations | Delete the `recommended` object in `state/finds_history.json`. |
| Reset learning from your saves | Delete `kept_artists` in `state/finds_history.json`. |
| Force fresh Last.fm data | Delete `state/cache.json`, and the Actions cache (`gh cache delete <key> --repo <you>/<your-repo>`). |
| Try settings without touching your normal ones | Put them in another file and run with `DAILYFINDS_SETTINGS=configs/settings.test.yaml daily-finds --dry-run` (PowerShell: `$env:DAILYFINDS_SETTINGS = "configs/settings.test.yaml"; daily-finds --dry-run`). |

## Code changes

Where code goes and how it is reviewed: [REPO_STRUCTURE.md](REPO_STRUCTURE.md). How to send a change: [CONTRIBUTING.md](../CONTRIBUTING.md).

| If you want to... | Do this |
|---|---|
| Add a setting | Add it with a comment to the right section of `configs/base.yaml`. Read it through `settings()` (module-level `S`). Add a row to [CONFIGURATION.md](CONFIGURATION.md). Never hard-code the value. |
| Add a Spotify scope | Add it to `SCOPES` in `src/dailyfinds/spotify.py`. Log in again locally, then update `SPOTIFY_TOKEN_CACHE`. Add a row to [SECURITY.md](SECURITY.md#spotify-oauth-scopes). |
| Add a candidate source | Add a block in `gather_candidates()` in `daily_finds.py` that calls `add(track, kind, source, cluster, sim)`. A new `kind` also needs a base score in `heuristic_score()`. |
| Add a free ranker | Add an entry under `llm.providers` in `configs/base.yaml` (OpenAI chat-completions format). Add it to `llm.auto_order` if `auto` should find it. |
| Add a shared helper | Put it in the shared module it belongs to (`spotify.py`, `util.py`, ...), not in a job module. Jobs must not import each other. |
| Add a new job | See [REPO_STRUCTURE.md](REPO_STRUCTURE.md#where-to-put-new-code). |
| Log something | Use `log(msg, indent)` and `header(title)` from `log.py`. For errors, use `record_error(context, exc)` so they appear in the final summary. |
| Test a change | Add a test in `tests/unit/` with fakes (no network). Run `scripts/check.sh` (or the commands in [CONTRIBUTING.md](../CONTRIBUTING.md#checks-before-a-pull-request)). |
