# Operations

How to tell if the daily job is healthy, what to do when it is not, and routine upkeep.

## A normal day

| Time (IST) | Event |
|---|---|
| 08:00 or a bit later | GitHub cron starts the `daily finds` workflow |
| +10 to 30 min | Playlist replaced; phone gets "⋆˚ daily finds ✧ is ready" with the top 3 picks |
| Same run | Bot commits `daily finds YYYY-MM-DD` with `finds_history.json` and `finds_log/<date>.json` |
| 23:30 or a bit later | `nightly sort` workflow files new likes and inbox songs; phone gets "sorted N new songs" if anything was found; bot commits `nightly sort YYYY-MM-DD` with `sort_state.json` |

Run time is driven mostly by Spotify search calls (`fresh_check_artists`, `deep_cut_artists`) and Last.fm calls on a cold cache. The job timeout is 45 minutes.

## Where to look

| Question | Look at |
|---|---|
| Did today's run succeed? | `gh run list --workflow daily-finds.yml --repo Jay0400/spotify-daily-finds-personal --limit 5` |
| Why did it fail? | `gh run view <run-id> --repo Jay0400/spotify-daily-finds-personal --log`, then search for `!! ERROR` and `Traceback` |
| What was picked and why? | `finds_log/<date>.json` (`picks[].kind`, `source`, `listeners`, `reason`) |
| How many past picks did I keep? | `finds_history.json` → `runs[].kept` (set on the next real run) |
| Which artists get a boost from my saves? | `finds_history.json` → `kept_artists` |
| Local scheduled run output | `finds_log/scheduled.log` |
| Which playlists did the makeover change? | `cleanup_log.json` |

### Reading the console log

| Pattern | Meaning |
|---|---|
| `=== N/5 ... ===` | Step header |
| `ranker: <name>` | First line. `heuristic (no AI key set)` means no LLM. |
| `!! ERROR <context>: <detail>` | A non-fatal or fatal error. Also listed again at the end. |
| `!! ERROR fatal: ...` plus a traceback | The run stopped |
| `=== daily finds finished ===` then `no errors.` | Clean run |
| `N error(s):` | Errors happened. If the playlist was written, the exit code is still 0. |

### Exit codes

| Script | 0 | 1 | 130 |
|---|---|---|---|
| `daily_finds.py` | Playlist written (even with non-fatal errors), or a dry run / no-candidate run with no errors | Not written and at least one error | Ctrl+C |
| `spotify_makeover.py` | No errors | Any error recorded | Ctrl+C |
| `nightly_sort.py` | No errors | Any error recorded, including an AI error after rule-based songs were already written | Ctrl+C |

The workflow's failure alert fires only on a non-zero exit (or a failed setup step).

## Health checks

| Check | Healthy | Investigate when |
|---|---|---|
| `candidates left` in step 3 | Well above `size` | Near or below `size`: list gets padded with weaker picks |
| `Last.fm tags ...: N candidate artists` | Hundreds or more | 0: check `LASTFM_API_KEY` |
| `new releases (last 21 days): N tracks` | Tens or more | 0 for several days: check Spotify search errors |
| `r/<sub>: N song posts` | Some posts per sub | `!! ERROR r/<sub> feed` every day: Reddit is blocking |
| `<ranker> (<model>) picked N` | N = `size` | Fewer: shortfall filled by heuristic |
| `kept` in history | Any number | Always 0: picks may be off-taste, or you listen without saving |

## Routine tasks

| Task | When | How |
|---|---|---|
| Check the run | Daily (or when no notification arrives) | Phone notification, or `gh run list` |
| Pull bot commits | Before any local change | `git pull --rebase` |
| Refresh Spotify login secret | When CI says login expired, or after scope changes | [DEPLOYMENT.md → Refresh the Spotify login secret](DEPLOYMENT.md#refresh-the-spotify-login-secret) |
| Rotate API keys | If a key leaks, or yearly | Create a new key at the provider, update `.env` and `gh secret set`, revoke the old key |
| Tune settings | When picks feel off | Edit `finds_config.json`, run `--dry-run`, commit, push |
| Clear Last.fm cache | If tag or listener data looks stale | Locally: delete `.finds_cache.json`. CI: `gh cache list --repo Jay0400/spotify-daily-finds-personal` then `gh cache delete <key> --repo Jay0400/spotify-daily-finds-personal` |
| Reset recommendation memory | To allow repeats now | Remove entries from `recommended` in `finds_history.json`, commit, push |
| Trim `finds_log/` | When the folder grows large | Delete old `finds_log/*.json` and commit; nothing reads them back |

## Data retention

| Data | Kept |
|---|---|
| `finds_history.json` `recommended` | 120 days |
| `finds_history.json` `runs` | Last 30 runs |
| `.finds_cache.json` entries | 30 days (TTL per entry 3 to 7 days) |
| Actions cache | GitHub evicts unused caches after 7 days, and old ones when the repo cache limit is reached |
| `finds_log/*.json` | Forever (no pruning) |
| `sort_state.json` `runs` | Last 60 runs; `learned_artists` forever |
| `cleanup_log.json` | Forever, local only |

## Rate limits and call budgets

| Service | Limit handling in code |
|---|---|
| Spotify | spotipy with `retries=5`, `requests_timeout=30` |
| Last.fm | 0.22 s sleep after each uncached call (about 4.5 calls/s); responses cached |
| Reddit | 0, 8, 20 s retries on 429; 5 s pause between subreddits |
| Spotify search | 429 with Retry-After ≤ 60 s: wait and retry once. Longer: stop searching, build from what was found. Results cached (`sp:` keys in `.finds_cache.json`) |
| Groq free tier | Compact prompt, `free_ranker_pool` candidates (default 90) to stay near 8k tokens/minute |
| DuckDuckGo images | 3 tries with 4, 8, 12 s backoff; 1.5 s between queries and between masters |

## Runbooks

### R1. No notification this morning

1. `gh run list --workflow daily-finds.yml --repo Jay0400/spotify-daily-finds-personal --limit 3`.
2. No run today: GitHub cron is late or the workflow is disabled. `gh workflow view daily-finds.yml --repo Jay0400/spotify-daily-finds-personal`. Run it by hand: `gh workflow run daily-finds.yml --repo Jay0400/spotify-daily-finds-personal`.
3. Run succeeded but no message: check the `NTFY_TOPIC` secret and your ntfy app subscription. Look for `!! ERROR ntfy notification` in the log.
4. Run failed: go to R2.

### R2. Run failed

| Log text | Cause | Fix |
|---|---|---|
| `Spotify login is missing or expired` | Token secret empty, revoked, or missing scopes | Refresh the secret ([DEPLOYMENT.md](DEPLOYMENT.md#refresh-the-spotify-login-secret)) |
| `SpotifyOauthError: error: invalid_grant` | Refresh token no longer valid | Same as above |
| `invalid_client` | Wrong `SPOTIPY_CLIENT_ID` / `SPOTIPY_CLIENT_SECRET` secret | `gh secret set` both again |
| `HTTP 403` on playlist calls | Account not allowed for the Spotify app (development mode) or scope missing | Add your account under User Management in the Spotify dashboard; refresh the token |
| `git pull --rebase` or push fails in "Save history" | Conflicting change on `main` that `-X theirs` could not resolve, or a network error | Rerun the job, or commit the state file by hand |
| Job cancelled after 45 min | Too many calls (cold cache, large budgets). Before v0.1.0 this also happened when spotipy slept through a long Spotify Retry-After; `sp_cached()` now stops instead | Lower `fresh_check_artists` / `deep_cut_artists`; rerun |

### R3. Ranker errors

| Log text | Cause | Fix |
|---|---|---|
| `groq HTTP 413` | Prompt over Groq free-tier size | Lower `free_ranker_pool` (for example 60) |
| `groq HTTP 429` | Groq rate limit | Retry later; heuristic was used today |
| `groq HTTP 401` | Bad key, or `.env` line read its comment as the key (see R6) | Fix the key |
| `<ranker>'s answer was cut off` | Model used all 3,500 output tokens | Lower `size` or `free_ranker_pool`, or set `ranker_model` to a faster model |
| `no JSON in the model's answer` | Model ignored the format | Try another `ranker_model` |
| `Claude declined` | Refusal | Heuristic used; inspect candidate titles in `finds_log` |
| `ollama ... ConnectionError` | Ollama not running | `ollama serve`; `ollama pull qwen3:8b` |

The run still completes with heuristic ranking in all these cases.

### R4. Few or poor candidates

| Symptom | Fix |
|---|---|
| `Last.fm similar: 0 artists` | Normal now. Tag discovery covers it. |
| Tag discovery also 0 | Check `LASTFM_API_KEY`. Raise `discovery_tags`. |
| `dropped N: too mainstream` is most of the list | Raise `max_artist_listeners` or `max_listeners_south_asian` |
| Same artists every day | Lower `seed_artists`, raise `discovery_tags`, or lower `per_genre_cap` |
| Too many Bollywood soundtrack songs | Keep `skip_film_songs: true`; lower `max_listeners_south_asian` |

### R5. Reddit errors

`!! ERROR r/<sub> feed: HTTPError: 429` or `403`. Reddit limits anonymous RSS, and may block cloud IP ranges. The run continues without that subreddit. If one sub fails every day, remove it from `subreddits`.

### R6. Groq or Gemini is chosen but no key was set

Cause: `.env` copied from `.env.example` with lines like `GROQ_API_KEY=            # free tier: ...`. The parser takes `# free tier: ...` as the value, so `auto` picks Groq and the call fails with 401.

Fix: delete the empty key lines from `.env`, or remove the trailing comments.

### R7. `UnicodeEncodeError` on Windows

Set `$env:PYTHONIOENCODING = "utf-8"` before running. `run_daily_finds.ps1` and the workflow already do this.

### R8. Local and cloud histories diverged

Symptom: `git pull` conflicts on `finds_history.json` or `finds_log/*.json`.

1. Disable the Windows task: `Disable-ScheduledTask -TaskName "Spotify daily finds"`.
2. Keep the bot's version: `git fetch`, then `git checkout origin/main -- finds_history.json finds_log`, then finish the merge or rebase and commit.

### R9. Nightly sort problems

| Symptom | Cause | Fix |
|---|---|---|
| `genre playlists not found (renamed?): ...` | A master was renamed in Spotify | Rename it back, or update `masters` and `genre_rules` in `makeover_config.json` |
| `first run: only songs you like from now on will be sorted` | No `last_liked_at` yet | Expected. Use `--backfill-days N` for older likes. |
| Many `unsure` songs | No free ranker key, `ranker` is `claude`/`none`, or confidence below `sort_min_confidence` | Set `GROQ_API_KEY`; lower `sort_min_confidence`; add `artist_routes` |
| `AI sorting uses the free rankers (groq/gemini/ollama); skipping` | `ranker: "claude"` | Claude is not used for sorting; set a free ranker |
| "nightly sort failed" alert but songs were sorted | `!! ERROR AI sorting` makes the run exit 1 | Check the AI error; rule-based placements were already saved |
| A liked song never got sorted | It was `unsure`; `last_liked_at` has moved past it | File it by hand or add it to the inbox |
| A song went to the wrong playlist | Wrong route, learned artist, or AI guess | See [DEPLOYMENT.md, section 4, Rollback](DEPLOYMENT.md#4-nightly-sort-github-actions) |

### R10. Makeover: a playlist was not cleaned up

The console names the reason:

| Message | Meaning |
|---|---|
| `blend/collaborative playlist, left untouched` | Protected by design |
| `has songs that matched no rule, leaving it untouched` | Add `artist_routes` / `track_routes`, or move the playlist to a master's `source_playlist_ids` |
| `merge into <master> had errors, leaving it untouched` | Fix the merge error and rerun `--execute` |
| `couldn't be read, leaving it untouched` | API refused to read it; list it in `unfollow_playlist_ids` if it is a followed playlist you want gone |
| `in unfollow_playlist_ids but you own it; skipping` | List it as a source instead |
