# Operations

How to tell whether the jobs are healthy, what to do when they are not, and routine upkeep. Replace `<you>/<your-repo>` with your repository. Settings named below live in `configs/settings.yaml` (your overrides of `configs/base.yaml`).

## A normal day

Times are the default cron times in UTC. GitHub often starts scheduled runs late.

| Time (UTC) | Event |
|---|---|
| Overnight (5 slots) | `daily finds` starts; the first run of the day builds the playlist, later slots stop at once ("today's playlist was already written") |
| +10 to 30 min | Playlist replaced. Phone gets "`<playlist name>` is ready" with the top 3 picks. Bot commits `daily finds YYYY-MM-DD` with `state/finds_history.json` and `state/logs/<date>.json`. |
| 18:00 or later | `nightly sort` workflow files new likes and inbox songs. Phone gets "sorted N new songs" if anything was found. Bot commits `nightly sort YYYY-MM-DD` with `state/sort_state.json`. |

Run time depends mostly on Spotify searches (`finds.fresh_check_artists`, `finds.deep_cut_artists`) and Last.fm calls on a cold cache. The first run is the slowest.

Bot commits touch only `state/`. They do not trigger the `ci` workflow (`paths-ignore: state/**`).

## Where to look

| Question | Look at |
|---|---|
| Did today's run succeed? | `gh run list --workflow daily-finds.yml --repo <you>/<your-repo> --limit 5` |
| Why did it fail? | `gh run view <run-id> --repo <you>/<your-repo> --log`, then search for `!! ERROR` and `Traceback` |
| What was picked and why? | `state/logs/<date>.json`: `picks[].kind`, `source`, `listeners`, `reason` |
| How many past picks did I keep? | `state/finds_history.json` → `runs[].kept` (filled in by the next real run) |
| Which artists get a boost from my saves? | `state/finds_history.json` → `kept_artists` |
| Where did the nightly sort put songs? | `state/sort_state.json` → `runs[].sorted`, `runs[].unsure` |
| Which playlists did the makeover change? | `state/backups/cleanup_log.json` (local only) |
| Output of a local scheduled run | `state/logs/scheduled.log` (if you set one up as in [SETUP.md](SETUP.md#optional-run-daily-finds-on-your-own-computer-instead)) |
| Is the code healthy? | `gh run list --workflow ci.yml --repo <you>/<your-repo> --limit 5`, or `scripts/check.sh` locally |

### Reading the console log

| Pattern | Meaning |
|---|---|
| `ranker: <name>` | First line of daily finds. `heuristic (no AI key set)` means no LLM. |
| `=== N/5 ... ===` | Step header (daily finds has 5 steps, nightly sort 3) |
| `!! ERROR <context>: <detail>` | An error. Most are non-fatal. All are listed again at the end. |
| `!! ERROR fatal: ...` plus a traceback | The run stopped. |
| `=== daily finds finished ===`, then `no errors.` | Clean run. |
| `N error(s):` | Errors happened. If the playlist was written, the exit code is still 0. |

### Exit codes

| Command | 0 | 1 | 130 |
|---|---|---|---|
| `daily-finds` | Playlist written (even with non-fatal errors), or a dry run / no-candidate run with no errors | Not written and at least one error | Ctrl+C |
| `nightly-sort` | Changes written (even with non-fatal errors), or a dry run with no errors | Not written and at least one error | Ctrl+C |
| `spotify-makeover` | No errors | Any error recorded | Ctrl+C |

A missing `SPOTIPY_*` variable or a missing/invalid `configs/genres.yaml` stops the command with a message and exit code 1.

The workflow's failure alert fires only on a non-zero exit or a failed setup step.

## Health checks

| Log line | Healthy | Investigate when |
|---|---|---|
| `N candidates left` (step 3) | Well above `finds.size` | Near or below `finds.size`: the list is padded with weaker picks |
| `Last.fm tags ...: N candidate artists` | Hundreds | 0: check `LASTFM_API_KEY` |
| `new releases (last 21 days): N tracks from M artists` | Tens or more | 0 for several days: look for Spotify search errors or rate limits |
| `r/<sub>: N song posts, M fresh and on Spotify` | Some posts per subreddit | An error for the same subreddit every day |
| `<ranker> (<model>) picked N` | N = `finds.size` | Fewer: the heuristic filled the rest |
| `Spotify searches this run: N (the rest came from the cache)` | Falls after the first run | Stays high: the cache is not restored (check the Actions cache step) |
| `runs[].kept` in history | Any number above 0 now and then | Always 0: picks may be off, or you listen without saving |

## Routine tasks

| Task | When | How |
|---|---|---|
| Check the run | Daily, or when no notification arrives | Phone, or `gh run list` |
| Pull bot commits | Before any local change | `git pull --rebase` |
| Refresh the Spotify token secret | CI says login expired, after scope changes, or after revoking access | [R2](#r2-spotify-login-fails-in-ci) |
| Rotate API keys | If a key leaks, or yearly | New key at the provider, update `.env` and `gh secret set`, revoke the old key |
| Tune settings | When picks feel off | Edit `configs/settings.yaml`, run `daily-finds --dry-run` locally, commit, push |
| Clear the cache | If Last.fm data looks stale | Locally: delete `state/cache.json`. CI: `gh cache list --repo <you>/<your-repo>`, then `gh cache delete <key> --repo <you>/<your-repo>` |
| Allow repeats now | When you want old picks back | Remove entries from `recommended` in `state/finds_history.json`, commit, push |
| Trim `state/logs/` | When the folder grows large | Delete old `state/logs/*.json` and commit. Nothing reads them back. |
| Keep the schedule alive | If GitHub disables a scheduled workflow | `gh workflow enable daily-finds.yml --repo <you>/<your-repo>` |
| Update dependencies | When you want newer packages | Change the pins in `requirements.txt` / `requirements-dev.txt`, run `scripts/check.sh` and a `--dry-run`, open a pull request |

## Data retention

| Data | Kept |
|---|---|
| `state/finds_history.json` → `recommended` | `finds.recommended_days_kept` (120 days) |
| `state/finds_history.json` → `runs` | Last `finds.runs_kept` (30) runs |
| `state/cache.json` entries | Up to `cache_days.max_age` (30 days); TTL per entry 0.5 to 30 days |
| Actions cache | GitHub evicts caches unused for 7 days, and old ones when the repo cache limit is reached |
| `state/logs/*.json` | Forever (no pruning) |
| `state/sort_state.json` → `runs` | Last `sort.runs_kept` (60) runs. `learned_artists` forever. |
| `state/backups/cleanup_log.json` | Forever, local only |

## Rate limits

| Service | Handling in code |
|---|---|
| Spotify (general) | spotipy with `http.spotify_retries` (5), `http.spotify_timeout_s` (30), status retries on 500/502/503/504 |
| Spotify search | 429 with `Retry-After` ≤ `rate_limits.spotify_max_wait_s` (60 s): wait and retry once. Longer: stop searching and build from what was found. Results cached. |
| Last.fm | `rate_limits.lastfm_gap_s` (0.22 s) pause after each uncached call; responses cached |
| Reddit | Tries after `rate_limits.reddit_retry_waits_s` (0, 8, 20 s) on 429; `rate_limits.reddit_gap_s` (5 s) between subreddits |
| Groq free tier | Compact prompt, at most `finds.free_ranker_pool` candidates (default 90) |
| DuckDuckGo images | 3 tries with 4, 8, 12 s backoff; `rate_limits.image_search_gap_s` (1.5 s) between queries |

## Runbooks

### R1. No notification arrived

1. `gh run list --workflow daily-finds.yml --repo <you>/<your-repo> --limit 3`.
2. No run today: GitHub cron is late, the workflow is disabled, or `DAILY_FINDS_ENABLED` is not `true`. Check with `gh workflow view daily-finds.yml --repo <you>/<your-repo>` and `gh variable list --repo <you>/<your-repo>`. Start one by hand: `gh workflow run daily-finds.yml --repo <you>/<your-repo>`.
3. Run shows as skipped: set the repository variable to `true`.
4. Run succeeded but no message: check the `NTFY_TOPIC` secret and your subscription in the ntfy app. Search the log for `!! ERROR ntfy notification`.
5. Run failed: see R2 to R4.

### R2. Spotify login fails in CI

Log text: `Spotify login is missing or expired. Run daily-finds --dry-run once on your laptop...`, or `SpotifyOauthError ... invalid_grant`.

Cause: the `SPOTIFY_TOKEN_CACHE` secret is empty, or the refresh token was revoked or rotated.

Fix, bash:

```bash
rm .spotify_token_cache
daily-finds --dry-run                              # log in again in the browser
scripts/push-spotify-token.sh <you>/<your-repo>
gh workflow run daily-finds.yml --repo <you>/<your-repo> -f dry_run=true
```

Fix, PowerShell:

```powershell
Remove-Item .spotify_token_cache
daily-finds --dry-run
Get-Content .spotify_token_cache -Raw | gh secret set SPOTIFY_TOKEN_CACHE --repo <you>/<your-repo>
gh workflow run daily-finds.yml --repo <you>/<your-repo> -f dry_run=true
```

### R3. Other run failures

| Log text | Cause | Fix |
|---|---|---|
| `Missing SPOTIPY_CLIENT_ID, ...` | A `SPOTIPY_*` secret is not set (CI) or missing from `.env` (local) | Set it |
| `invalid_client` | Wrong `SPOTIPY_CLIENT_ID` or `SPOTIPY_CLIENT_SECRET` | Set both secrets again |
| `INVALID_CLIENT: Invalid redirect URI` (local) | `.env` and dashboard redirect URIs differ | Use `http://127.0.0.1:8888/callback` in both |
| `HTTP 403` on Spotify calls | The account is not allowed to use your app (development mode), or a scope is missing | Add the account under User Management in the Spotify dashboard; then R2 |
| `Genre config not found: .../configs/genres.yaml` (nightly sort) | The file is not committed | Commit `configs/genres.yaml` and push |
| `configs/genres.yaml: ...` (any validation message) | Duplicate master, missing key, route to an unknown master | Fix the file; run `nightly-sort --dry-run` locally |
| Push fails in "Save history" / "Save sort state" with 403 | The workflow token cannot write | Settings > Actions > General > Workflow permissions: **Read and write**. Remove or relax branch protection that blocks the bot. |
| `git pull --rebase` fails in the save step | A conflicting change on the branch | Rerun the job. |
| Job cancelled after 45 minutes | Too many calls (cold cache, large budgets) | Lower `finds.fresh_check_artists` and `finds.deep_cut_artists`; rerun |
| `FileNotFoundError: .../configs/base.yaml` | Package installed without `-e`, or wrong `DAILYFINDS_HOME` | `pip install --no-deps -e .` from the repo root, or set `DAILYFINDS_HOME` |

### R4. Ranker errors

The run still finishes with heuristic ranking in every case below.

| Log text | Cause | Fix |
|---|---|---|
| `groq HTTP 413` | Prompt over Groq's free-tier size | Lower `finds.free_ranker_pool` (for example `60`) |
| `groq HTTP 429` | Groq rate limit | Retry later |
| `groq HTTP 401` | Bad key | Fix the key in `.env` or the secret |
| `ranker is groq but GROQ_API_KEY is not set` | `finds.ranker` names a provider without a key | Add the key, or set `finds.ranker: auto` |
| `<ranker>'s answer was cut off` | The model used its whole output budget | Lower `finds.size` or `finds.free_ranker_pool`, raise `llm.rank.max_tokens`, or set `finds.ranker_model` |
| `no JSON in the model's answer` | The model ignored the format | Try another `finds.ranker_model` |
| `Claude declined` | Refusal | Inspect candidate titles in `state/logs/<date>.json` |
| `ollama ... ConnectionError` | Ollama is not running | `ollama serve`, then `ollama pull qwen3:8b` |

### R5. Few or poor candidates

| Symptom | Fix |
|---|---|
| `Last.fm similar: 0 artists near your top N` | Normal. Tag discovery runs next. |
| Tag discovery also 0 | Check `LASTFM_API_KEY`. Raise `finds.discovery_tags`. |
| `dropped N: too mainstream` is most of the list | Raise `finds.max_artist_listeners` (and `finds.max_listeners_south_asian` if relevant) |
| `dropped N: already in your library ...` is most of the list | Expected for large libraries. Raise `finds.fresh_check_artists`, `finds.deep_cut_artists` or `finds.discovery_tags`. |
| Same artists every day | Lower `finds.seed_artists`, raise `finds.discovery_tags`, lower `finds.per_genre_cap` |
| `Spotify asked to pause for N min; using the candidates found so far` | Non-fatal. Searches are cached, so later runs need fewer. Lower `finds.fresh_check_artists` / `finds.deep_cut_artists` if it repeats. |

### R6. Reddit errors

`!! ERROR r/<sub> feed: HTTPError: 429` or `403`. Reddit limits anonymous RSS and may block cloud IP ranges. The run continues without that subreddit. If one subreddit fails every day, remove it from `finds.subreddits`.

### R7. Symbols show as `?` on Windows

Playlist names print as `? daily finds ?`. Only the console output is affected; Spotify gets the right name. Run `$env:PYTHONIOENCODING = "utf-8"` before the command to see the symbols. The workflows already set it.

### R8. Local and cloud histories diverged

Symptom: `git pull` conflicts on `state/finds_history.json`, `state/logs/` or `state/sort_state.json`.

1. Run only one scheduler. Disable the local task if you have one.
2. Keep the bot's version (replace `main` with your default branch):

   ```bash
   git fetch
   git checkout origin/main -- state/finds_history.json state/logs state/sort_state.json
   ```

3. Finish the merge or rebase and commit.

### R9. Nightly sort problems

| Symptom | Cause | Fix |
|---|---|---|
| `genre playlists not found (renamed?): ...` | A master was renamed in Spotify | Rename it back, or update `masters` and `genre_rules` in `configs/genres.yaml` |
| `first run: only songs you like from now on will be sorted` | No `last_liked_at` yet | Expected. Use `--backfill-days N` (or `-f backfill_days=N`) for older likes. |
| Many `unsure` songs | No free ranker key, `finds.ranker` is `claude` or `none`, or confidence below `sort.min_confidence` | Set `GROQ_API_KEY`; lower `sort.min_confidence`; add `artist_routes` |
| `AI sorting uses the free rankers (groq/gemini/ollama); skipping` | Ranker resolved to Claude | Claude is not used for sorting. Add a free ranker key. |
| A liked song never got sorted | It was `unsure`, and `last_liked_at` moved past it | Add it to the inbox playlist, or rerun with `--backfill-days` |
| A song went to the wrong playlist | Wrong route, learned artist, or AI guess | Remove it from that playlist in Spotify. Add an `artist_routes` or `track_routes` entry, or delete the artist from `learned_artists` in `state/sort_state.json`. |

### R10. Makeover did not clean up a playlist

The console names the reason.

| Message | Meaning |
|---|---|
| `blend/collaborative playlist, left untouched` | Protected by design |
| `has songs that matched no rule, leaving it untouched` | Add `artist_routes` / `track_routes`, or list the playlist in a master's `source_playlist_ids` |
| `merge into <master> had errors, leaving it untouched` | Fix the merge error and rerun `spotify-makeover --execute` |
| `couldn't be read, leaving it untouched` | The API refused to read it. If it is a followed playlist you want gone, list it in `unfollow_playlist_ids`. |
| `in unfollow_playlist_ids but you own it; skipping` | List it as a source instead |

### R11. Undo makeover changes

| Playlist | How to get it back |
|---|---|
| Owned, made private | Make it public again in Spotify. |
| Owned, unfollowed (`unfollowed (owned, recoverable)` in `state/backups/cleanup_log.json`) | <https://www.spotify.com/account/recover-playlists/> within 90 days. |
| Followed, unfollowed | Find its `id` in `state/backups/cleanup_log.json`, open `https://open.spotify.com/playlist/<id>`, and follow it again. |

Songs added to masters are not removed by any of these. Remove them by hand if needed.

### R12. (retired)

Before 0.2.0 the makeover failed with `FileNotFoundError` when `state/backups/` did not exist. It now creates `state/backups/` and `state/covers/` at start.

### R13. CI fails on a pull request

| Failing step | Fix |
|---|---|
| `Lint` | `ruff check --fix .` and `ruff format .`, commit |
| `Unit tests` | `python -m pytest -x`, fix, commit |
| `Commands start` | An import error in a job module; run `<command> --help` locally |
| `secrets` (gitleaks) | A secret is in the branch history. Rotate it ([SECURITY.md](SECURITY.md#if-a-secret-leaks)), then remove it from the branch (rewrite the branch before merge). |
