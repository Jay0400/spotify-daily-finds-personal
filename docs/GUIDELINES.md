# Guidelines: if you want to X, do Y

Settings are in `finds_config.json` unless noted. After any change, run `python daily_finds.py --dry-run`, then commit and push so the cloud run picks it up. Full reference: [CONFIGURATION.md](CONFIGURATION.md).

## Daily playlist

| If you want to... | Do this |
|---|---|
| Change how many songs you get | Set `size` (1 to 100). |
| Get more niche artists | Lower `max_artist_listeners` (for example 150000) and `max_listeners_south_asian`. |
| Allow bigger artists | Raise the same two caps, and raise `max_mainstream_picks`. |
| See fewer Bollywood soundtrack songs | Keep `skip_film_songs: true`; lower `max_listeners_south_asian`. |
| Spread picks across more genres | Lower `per_genre_cap`. |
| Get only very new songs | Lower `fresh_days`, lower `deep_cut_artists` (0 turns deep cuts off). |
| Allow a song to come back sooner | Lower `history_days`. Values above 120 have no extra effect. |
| Add a subreddit | Append its name (no `r/`) to `subreddits`. Posts must look like `Artist - Title`. Only `indieheads`, `hiphopheads` and `electronicmusic` require `[FRESH]` tags; that list is in `subreddit_posts()`. |
| Get more variety from discovery | Raise `discovery_tags` and `deep_cut_artists`. Watch run time. |
| Make runs faster | Lower `fresh_check_artists`, `deep_cut_artists`, `seed_artists`. |
| Rename the playlist | Rename it in Spotify first, then set `playlist_name` to the same name. If you only change the config, a new playlist is created and the old one becomes a taste cluster. |
| Make the playlist private | Change it in Spotify. `public` only applies when the playlist is created. |
| Change its cover | Upload a new cover in Spotify. `cover_image` is only used when the playlist is created. |
| Change the description | Set `playlist_description`. ` ⋆ updated <date>` is added automatically. |

## Ranking

| If you want to... | Do this |
|---|---|
| Use Groq (free) | Put `GROQ_API_KEY` in `.env` and the repo secret. Keep `ranker: "auto"` or set `"groq"`. |
| Use Gemini (free) | Put `GEMINI_API_KEY` in `.env`; set `ranker: "gemini"`. For the cloud, add the secret and a `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}` line to the workflow's build step. Read the data-use note in [SECURITY.md](SECURITY.md#policy-notes). |
| Use a local model | Install Ollama, `ollama pull qwen3:8b`, set `ranker: "ollama"`. `auto` never picks Ollama. Works only locally, not in GitHub Actions. |
| Use Claude (paid) | Put `ANTHROPIC_API_KEY` in `.env`; set `ranker: "claude"`. Choose the model with `model`. For the cloud, add the secret and env line as for Gemini. |
| Use a different model on a free provider | Set `ranker_model` (for example a Groq model id). |
| Skip AI entirely | Run with `--no-llm`, or set `ranker: "none"`. |
| Fix Groq HTTP 413 | Lower `free_ranker_pool`. |

## Scheduling

| If you want to... | Do this |
|---|---|
| Change the run time | Edit `cron` in `.github/workflows/daily-finds.yml`. It is in UTC (IST − 5:30). |
| Run now in the cloud | `gh workflow run daily-finds.yml --repo Jay0400/spotify-daily-finds-personal` |
| Do a cloud dry run | `gh workflow run daily-finds.yml --repo Jay0400/spotify-daily-finds-personal -f dry_run=true` |
| Pause the daily run | `gh workflow disable daily-finds.yml --repo Jay0400/spotify-daily-finds-personal` |
| Run on your laptop instead | See [DEPLOYMENT.md, section 2](DEPLOYMENT.md#2-windows-task-scheduler-optional-fallback). Disable the cloud run first. |
| Get phone notifications | Pick a hard-to-guess topic, set `NTFY_TOPIC` in `.env` and as a secret, subscribe to it in the ntfy app. |
| Stop phone notifications | Remove `NTFY_TOPIC` from `.env` and `gh secret delete NTFY_TOPIC --repo Jay0400/spotify-daily-finds-personal`. |

## Makeover

| If you want to... | Do this |
|---|---|
| See your library before changing anything | `python spotify_makeover.py --audit`, then read `my_library_audit.json`. |
| Add a master playlist | Add an object to `masters` in `makeover_config.json` (`name`, `description`, `pinterest_search_query`, optional `source_playlist_ids`). Run `--execute --dry-run`, then `--execute`. |
| Send an artist to a master | Add `"Artist": "<master name>"` to `artist_routes`. |
| Send one song to a master | Add `"spotify:track:<id>": "<master name>"` to `track_routes`. |
| Sort a mixed playlist song by song | Add its id to `sort_playlist_ids` and add routes for its artists. |
| Drop a followed playlist without merging it | Add its id to `unfollow_playlist_ids`. |
| Remove old playlists instead of making them private | Add `--archive-old`. |
| Merge without new covers | `--execute --skip-covers` |
| Redo covers only | `--execute --covers-only`. Note: `--dry-run` has no effect in this mode. |
| Use your own cover image | After covers are built, replace `covers_preview/<slug>.jpg` with any image (any common format), then press Enter or run `--upload-covers`. |
| Get a removed playlist back | See [DEPLOYMENT.md → Rollback](DEPLOYMENT.md#rollback-get-a-removed-playlist-back). |

## Nightly sort

| If you want to... | Do this |
|---|---|
| File a song from anywhere in Spotify | Add it to the `⋆ inbox ✉` playlist. It is filed that night. |
| Have liked songs filed automatically | Nothing to do: songs liked since the last run are sorted. |
| Sort likes from before the first run | Run once with `--backfill-days N` (locally or `-f backfill_days=N` in the cloud). |
| Fix where an artist goes | Add the artist to `artist_routes` in `makeover_config.json`. Routes beat learned artists. |
| Forget a learned artist | Delete it from `learned_artists` in `sort_state.json`, commit, push. |
| Make the AI stricter | Raise `sort_min_confidence` in `finds_config.json` (default 0.6). |
| Rename or add a master | Update `masters` and `genre_rules` in `makeover_config.json`, and rename the playlist in Spotify. |
| Pause it | `gh workflow disable nightly-sort.yml --repo Jay0400/spotify-daily-finds-personal` |

## Data and state

| If you want to... | Do this |
|---|---|
| See why a song was picked | `finds_log/<date>.json` → `picks[].reason`, `source`, `kind`. |
| Forget past recommendations | Delete the `recommended` object in `finds_history.json`. |
| Reset learning from your saves | Delete `kept_artists` in `finds_history.json`. |
| Force fresh Last.fm data | Delete `.finds_cache.json` (and the Actions cache: `gh cache delete <key>`). |

## Forking for your own account

1. Fork or copy the repo (keep it private; see [SECURITY.md](SECURITY.md#threat-model)).
2. Delete the owner's state: `finds_history.json`, `finds_log/`, `covers_preview/daily-finds.jpg` (replace with your own image).
3. Replace `makeover_config.json` with your own masters (run `--audit` first to get playlist ids), or skip the makeover.
4. Create your own Spotify app and add your account under User Management in the dashboard.
5. Fill `.env`, run `python daily_finds.py --dry-run` to log in.
6. Set the secrets and run the workflow ([DEPLOYMENT.md](DEPLOYMENT.md#3-github-actions-primary)).
7. Optional: edit `subreddits` and `SOUTH_ASIAN_TAGS` / `max_listeners_south_asian` for your scene.

## Code changes

| If you want to... | Do this |
|---|---|
| Add a Spotify scope | Add it to `SCOPES` in `daily_finds.py` (or `spotify_makeover.py`). Log in again locally, then update `SPOTIFY_TOKEN_CACHE`. |
| Add a candidate source | Add a block in `gather_candidates()` that calls `add(track, kind, source, cluster, sim)`. A new `kind` also needs a base score in `heuristic_score()`. |
| Add a free ranker | Add an entry to `FREE_RANKERS` (base URL, default model, key env var). It must speak the OpenAI chat-completions format. Add it to `pick_ranker()` if `auto` should find it. |
| Log something | Use `log(msg, indent)` and `header(title)`. For errors, use `record_error(context, exc)` so they appear in the final summary. |
