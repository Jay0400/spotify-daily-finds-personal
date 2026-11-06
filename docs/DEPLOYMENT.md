# Deployment runbook

| Environment | Trigger | Python | Secrets from | State kept in | Role |
|---|---|---|---|---|---|
| Local manual | You | `.venv` (3.14 on the owner's laptop) | `.env`, `.spotify_token_cache` | Local files | Testing and one-off runs; makeover |
| Windows Task Scheduler | Task `Spotify daily finds`, daily 08:00 | `.venv\Scripts\python.exe` | `.env`, `.spotify_token_cache` | Local files | Optional fallback. Keep disabled while the cloud run is on. |
| GitHub Actions: `daily finds` | Cron `30 2 * * *` (02:30 UTC = 08:00 IST), or "Run workflow" | 3.12 | Repo secrets | Git (`finds_history.json`, `finds_log/*.json`), Actions cache (`.finds_cache.json`) | Primary |
| GitHub Actions: `nightly sort` | Cron `0 18 * * *` (18:00 UTC = 23:30 IST), or "Run workflow" | 3.12 | Same secrets | Git (`sort_state.json`), Actions cache | Only run path for the nightly sort. New; uncommitted on 2026-11-06. |

Run only one scheduler at a time. Each keeps its own `finds_history.json`, so running both can repeat songs and causes git conflicts.

All commands below are run from the repo root in PowerShell unless noted.

---

## 1. Local manual

### Prerequisites

- Steps in [README Quick start](../README.md#quick-start) done: `.venv` created, `requirements.txt` installed, `.env` filled.

### Run

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONIOENCODING = "utf-8"
python daily_finds.py --dry-run     # preview
python daily_finds.py               # write the playlist
```

### Verify

| Check | Expected |
|---|---|
| Last console lines | `=== daily finds finished ===` then `no errors.` or a list of errors |
| `finds_log\<today>.json` | Exists, `picks` has `size` entries |
| Spotify | `⋆˚ daily finds ✧` has new songs and description ends with `⋆ updated <dd mon>` |
| `finds_history.json` | Has a `runs` entry for today (not after `--dry-run`) |

### Rollback

- Code: `git checkout <previous-sha> -- daily_finds.py` or `git revert <sha>`.
- Playlist contents: there is no undo. Yesterday's picks are in `finds_log\<yesterday>.json` (`picks[].uri`); add them back by hand if needed.

---

## 2. Windows Task Scheduler (optional fallback)

The task runs `run_daily_finds.ps1`, which:

1. `cd`s to the script folder.
2. Sets `PYTHONIOENCODING=utf-8`.
3. Appends a `===== yyyy-MM-dd HH:mm =====` line and all output to `finds_log\scheduled.log`.
4. Runs `.venv\Scripts\python.exe -u daily_finds.py` (no flags).

Current task settings (read from the machine on 2026-11-06):

| Setting | Value |
|---|---|
| Name | `Spotify daily finds` |
| Action | `powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "<repo>\run_daily_finds.ps1"` |
| Trigger | Daily, 08:00 local time |
| Start when available (missed run) | Yes |
| Run only if network is available | Yes |
| Time limit | 1 hour |
| Logon type | Interactive (runs only while you are logged in) |
| State | Enabled (Ready) |

### Disable (do this once the cloud run works)

```powershell
Disable-ScheduledTask -TaskName "Spotify daily finds"
Get-ScheduledTask -TaskName "Spotify daily finds" | Select-Object TaskName, State   # State: Disabled
```

### Enable and run now (fallback)

Disable the cloud workflow first (see section 3, Rollback), then:

```powershell
git pull                                          # get the bot's latest finds_history.json
Enable-ScheduledTask -TaskName "Spotify daily finds"
Start-ScheduledTask -TaskName "Spotify daily finds"
Get-Content finds_log\scheduled.log -Tail 30
```

### Re-create the task

These lines recreate the settings above. Replace the path.

```powershell
$repo = "C:\path\to\spotify"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$repo\run_daily_finds.ps1`"" `
  -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
  -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Spotify daily finds" -Action $action -Trigger $trigger -Settings $settings
```

### Verify

```powershell
Get-ScheduledTaskInfo -TaskName "Spotify daily finds" | Select-Object LastRunTime, LastTaskResult, NextRunTime
Get-Content finds_log\scheduled.log -Tail 40
```

`LastTaskResult` reflects PowerShell, not Python. Always read `scheduled.log` for the real result.

---

## 3. GitHub Actions (primary)

Workflow: `.github/workflows/daily-finds.yml`, name `daily finds`.

| Step | What it does |
|---|---|
| checkout, setup-python 3.12 (pip cache), `pip install -r requirements.txt` | Prepare |
| Restore Last.fm cache | `actions/cache@v4`, key `finds-cache-<run_id>`, restores the newest `finds-cache-*` |
| Spotify login | Writes secret `SPOTIFY_TOKEN_CACHE` to `.spotify_token_cache` |
| Build today's playlist | `python -u daily_finds.py [--dry-run]` with secrets as env vars |
| Save history (always) | Deletes the token file; commits `finds_history.json` and `finds_log/*.json` as `daily-finds-bot` with message `daily finds YYYY-MM-DD`; runs `git pull --rebase -X theirs origin main`, then pushes |
| Tell your phone if the run failed (on failure) | `curl` to ntfy with a link to the run, if `NTFY_TOPIC` is set |

Other settings: `permissions: contents: write`, `concurrency: spotify-state` (shared with the nightly sort), `timeout-minutes: 45`, `runs-on: ubuntu-latest`.

### Prerequisites

- The workflow files, `daily_finds.py`, `nightly_sort.py` and `.env.example` are committed and pushed to `main`. (On 2026-11-06 the ntfy and Liked Songs changes, `nightly_sort.py` and `nightly-sort.yml` were still uncommitted locally.)
- `gh` is installed and logged in: `gh auth status`.
- A working local login with all daily-finds scopes. Run `python daily_finds.py --dry-run` once locally. This creates `.spotify_token_cache`.

### Set secrets

The commands in this section use `$repo`. Set it once per PowerShell session: `$repo = "Jay0400/spotify-daily-finds-personal"`.

`gh secret set NAME` with no `--body` prompts for the value, so it does not land in shell history.

```powershell
$repo = "Jay0400/spotify-daily-finds-personal"
gh secret set SPOTIPY_CLIENT_ID     --repo $repo
gh secret set SPOTIPY_CLIENT_SECRET --repo $repo
gh secret set SPOTIPY_REDIRECT_URI  --repo $repo     # http://127.0.0.1:8888/callback
gh secret set LASTFM_API_KEY        --repo $repo
gh secret set GROQ_API_KEY          --repo $repo     # optional
gh secret set NTFY_TOPIC            --repo $repo     # optional
Get-Content .spotify_token_cache -Raw | gh secret set SPOTIFY_TOKEN_CACHE --repo $repo
gh secret list --repo $repo
```

Git Bash alternative for the token:

```bash
gh secret set SPOTIFY_TOKEN_CACHE --repo Jay0400/spotify-daily-finds-personal < .spotify_token_cache
```

### First run (dry run)

```powershell
gh workflow run daily-finds.yml --repo $repo -f dry_run=true
gh run list --workflow daily-finds.yml --repo $repo --limit 3
gh run watch <run-id> --repo $repo
gh run view <run-id> --repo $repo --log
```

### Go live

```powershell
gh workflow run daily-finds.yml --repo $repo  # real run now
# after it succeeds:
Disable-ScheduledTask -TaskName "Spotify daily finds"
git pull                                      # get the bot's commit
```

From then on the cron runs daily. GitHub may start scheduled runs late (minutes, sometimes more at busy times).

### Verify

| Check | Expected |
|---|---|
| `gh run list --workflow daily-finds.yml --repo $repo --limit 1` | `completed success` |
| Run log | `=== 5/5 writing playlist ===`, `now has 50 new songs`, `sent phone notification` |
| Repo | New commit `daily finds YYYY-MM-DD` by `daily-finds-bot` (not on dry run unless `finds_log` changed) |
| Phone | "⋆˚ daily finds ✧ is ready" |
| Spotify | Playlist description shows today's date |

### Refresh the Spotify login secret

Needed when the run fails with `Spotify login is missing or expired`, after you add a scope, or after you revoke app access.

```powershell
Remove-Item .spotify_token_cache          # forces a fresh browser login
python daily_finds.py --dry-run
Get-Content .spotify_token_cache -Raw | gh secret set SPOTIFY_TOKEN_CACHE --repo $repo
gh workflow run daily-finds.yml --repo $repo -f dry_run=true
```

### Rollback

| Goal | Command |
|---|---|
| Stop the daily run | `gh workflow disable daily-finds.yml --repo $repo` |
| Resume | `gh workflow enable daily-finds.yml --repo $repo` |
| Undo a code change | `git revert <sha>` then `git push` |
| Undo a bad history commit | `git revert <bot-commit-sha>` then `git push` |
| Switch to the local fallback | Disable the workflow, `git pull`, then enable the Windows task (section 2) |

---

## 4. Nightly sort (GitHub Actions)

Workflow: `.github/workflows/nightly-sort.yml`, name `nightly sort`. It uses the same secrets as daily finds; no extra setup.

### First runs

```powershell
python nightly_sort.py --dry-run --backfill-days 7                                  # local preview
gh workflow run nightly-sort.yml --repo $repo -f dry_run=true -f backfill_days=7    # cloud preview
gh workflow run nightly-sort.yml --repo $repo -f backfill_days=7                    # real run, sorts last week's likes
```

The first real run without `backfill_days` sorts nothing from Liked Songs; it only records where to start. It creates the private playlist `⋆ inbox ✉` if it does not exist.

### Verify

| Check | Expected |
|---|---|
| Run log | `=== 3/3 sorting ===` with one `->` line per song, then `no errors.` |
| Repo | Commit `nightly sort YYYY-MM-DD` with `sort_state.json` |
| Phone | "sorted N new songs" (only when something was sorted or unsure) |
| Spotify | Songs added to masters; sorted songs removed from the inbox |

### Rollback

| Goal | Command |
|---|---|
| Stop the nightly run | `gh workflow disable nightly-sort.yml --repo $repo` |
| Resume | `gh workflow enable nightly-sort.yml --repo $repo` |
| Undo a wrong placement | Remove the song from that master in Spotify. Fix the cause: add an `artist_routes` / `track_routes` entry, or delete the artist from `learned_artists` in `sort_state.json`. |
| Re-sort recent likes | Run with `-f backfill_days=N`. Songs already in a master are skipped. |

---

## 5. Makeover (one-time, local only)

The makeover is never scheduled. Run it by hand.

```powershell
python spotify_makeover.py --audit
# edit makeover_config.json
python spotify_makeover.py --execute --dry-run       # review sort_preview.json
python spotify_makeover.py --execute                  # owned old playlists made private
# or
python spotify_makeover.py --execute --archive-old    # owned old playlists unfollowed
```

### Verify

- `cleanup_log.json` lists each changed playlist with `action` and `merged_into`.
- Console ends with `=== execute finished ===` and `no errors.`
- Each master in Spotify has the expected songs and cover. Covers can take a minute to show.

### Rollback: get a removed playlist back

| Playlist type | How |
|---|---|
| Owned, made private | In Spotify, open the playlist and make it public again. |
| Owned, unfollowed (`unfollowed (owned, recoverable)`) | <https://www.spotify.com/account/recover-playlists/> within 90 days. |
| Followed, someone else's (`unfollowed`) | Find the `id` in `cleanup_log.json`. Open `https://open.spotify.com/playlist/<id>` and click Follow (save to library). |

Songs added to masters are not removed by any rollback. Remove them by hand in Spotify if needed.
