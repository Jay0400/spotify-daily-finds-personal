# Setup

This page takes you from zero to scheduled runs on GitHub Actions. Plan for about 30 to 45 minutes.

| Step | What | Required |
|---|---|---|
| [1](#1-create-a-spotify-developer-app) | Spotify developer app | Yes |
| [2](#2-get-the-other-keys) | Last.fm key, ranker key, ntfy topic | Last.fm strongly recommended; others optional |
| [3](#3-install) | Python environment and `.env` | Yes |
| [4](#4-first-local-run) | First local run and Spotify login | Yes |
| [5](#5-optional-library-makeover-and-genre-playlists) | Makeover and `configs/genres.yaml` | Only for the makeover and the nightly sort |
| [6](#6-run-it-on-github-actions) | Your own repo, secrets, variables | Only for cloud runs |
| [7](#7-test-the-cloud-run) | Cloud dry run | Only for cloud runs |

Commands are shown for bash (macOS, Linux, Git Bash on Windows) and PowerShell where they differ. Replace `<you>/<your-repo>` with your GitHub repository.

## 1. Create a Spotify developer app

Each person needs their own Spotify app. A Spotify app in **development mode** works only for the account that owns it plus up to 25 users that the owner adds by hand. So you cannot use someone else's app, and nobody can use yours unless you add them.

1. Go to <https://developer.spotify.com/dashboard> and log in with the Spotify account you want to use.
2. Click **Create app**.
3. Fill in:

   | Field | Value |
   |---|---|
   | App name | Anything, for example `daily finds` |
   | App description | Anything |
   | Redirect URIs | `http://127.0.0.1:8888/callback` (exactly this, then click **Add**) |
   | Which API/SDKs are you planning to use? | **Web API** |

4. Accept the terms and click **Save**.
5. Open the app's **Settings**. Copy the **Client ID**. Click **View client secret** and copy it too.
6. If you will log in with a Spotify account other than the one that owns the app, open **User Management** and add that account's name and email.

Notes:

- Use `127.0.0.1`, not `localhost`. Spotify does not accept `localhost` redirect URIs.
- Development-mode apps cannot use Spotify's recommendations, related artists, audio features or artist popularity data. This project does not use them. It finds songs through Last.fm and Reddit instead.
- Some followed playlists (for example Spotify-made ones) cannot be read by development-mode apps. The jobs skip them.

## 2. Get the other keys

| Key | Where | Cost | Needed for |
|---|---|---|---|
| Last.fm API key | <https://www.last.fm/api/account/create> (create a free Last.fm account first). Only the "API key" is used, not the shared secret. | Free | Similar artists, tag discovery, deep cuts, listener counts. Strongly recommended. |
| Groq API key | <https://console.groq.com/keys> | Free tier | AI ranking (daily finds) and AI sorting (nightly sort). |
| Gemini API key | <https://aistudio.google.com/apikey> | Free tier | Alternative to Groq. Read the data-use note in [SECURITY.md](SECURITY.md#policy-notes). |
| Anthropic API key | <https://platform.claude.com> | Paid | Claude as the daily finds ranker (`finds.ranker: claude`). Not used by the nightly sort. |
| Ollama | <https://ollama.com>, then `ollama pull qwen3:8b` | Free, local | Local ranking. Only on your own computer, not in GitHub Actions. |
| ntfy topic | Install the ntfy app (Android, iOS, or <https://ntfy.sh>), then subscribe to a topic name you invent | Free | Phone notifications. |

Without any ranker key, ranking uses a built-in score. Everything else still works.

ntfy topics are public names on ntfy.sh. Anyone who knows your topic can read your messages and send you fake ones. Use a long random name, for example the output of:

```bash
python -c "import secrets; print('finds-' + secrets.token_hex(8))"
```

## 3. Install

You need Python 3.11 or later (GitHub Actions runs the jobs on 3.12) and git.

Get the code. If you plan to use GitHub Actions, create your own repo first ([step 6.1](#61-create-your-own-repo)) and clone that instead.

```bash
git clone https://github.com/Jay0400/spotify-daily-finds.git
cd spotify-daily-finds
```

### 3.1 Install with the setup script (bash, Git Bash, WSL)

```bash
scripts/setup.sh
source .venv/bin/activate        # Git Bash on Windows: source .venv/Scripts/activate
```

`scripts/setup.sh` does this, and is safe to run again:

| Step | Command it runs |
|---|---|
| Create `.venv` if missing | `python3 -m venv .venv` (or `python`; set `PYTHON=...` to choose) |
| Pinned runtime deps and dev tools | `pip install -r requirements-dev.txt` (includes `requirements.txt`) |
| The package itself, editable | `pip install --no-deps -e .` |
| Git hooks | `pre-commit install` (skipped with a note if this is not a git repo) |
| `.env` | Copied from `.env.example` if missing |

It also reminds you to copy `configs/genres.example.yaml` if `configs/genres.yaml` is missing.

### 3.2 Install by hand (PowerShell, or if you prefer)

bash:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -e .
cp .env.example .env
```

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install --no-deps -e .
Copy-Item .env.example .env
```

For development (tests, lint, hooks), install `requirements-dev.txt` instead of `requirements.txt`, then run `pre-commit install`.

Always install the package with `-e` (editable). The code finds `configs/`, `state/` and `.env` relative to the repo folder. A non-editable install looks in the wrong place unless you set `DAILYFINDS_HOME` to the repo folder.

Check the install:

```bash
daily-finds --help
nightly-sort --help
spotify-makeover --help
```

### 3.3 Fill in `.env`

Open `.env` in an editor:

```dotenv
SPOTIPY_CLIENT_ID=<client id from step 1>
SPOTIPY_CLIENT_SECRET=<client secret from step 1>
SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
LASTFM_API_KEY=<from step 2>
GROQ_API_KEY=<from step 2, or leave empty>
GEMINI_API_KEY=
ANTHROPIC_API_KEY=
NTFY_TOPIC=<your topic, or leave empty>
```

Rules for `.env`:

- One `KEY=VALUE` per line. Quotes are optional. An `export ` prefix is allowed.
- `KEY=` with nothing after it (or only a `# comment`) means "not set".
- Set at most one ranker key. With `finds.ranker: auto` the first one found wins, in this order: Groq, Gemini, Claude.
- Variables already set in your shell win over `.env`.

`.env` is in `.gitignore`. Never commit it.

## 4. First local run

Run a dry run. It reads your library and picks songs, but changes nothing in Spotify.

```bash
daily-finds --dry-run
```

What happens:

1. Settings are read from `configs/base.yaml`, plus `configs/settings.yaml` if you made one. Nothing is created in `configs/`.
2. Your browser opens the Spotify login page. Log in and click **Agree**.
3. Spotify redirects to `http://127.0.0.1:8888/callback`. spotipy catches it and saves your login to `.spotify_token_cache`.
4. The job runs five steps (taste, candidates, filter, rank, write) and prints the picks. The first run is slow (often 10 to 30 minutes) because nothing is cached yet.

If the browser does not open, spotipy prints the login URL. Open it by hand on the same computer. If login fails with `INVALID_CLIENT: Invalid redirect URI`, the redirect URI in `.env` does not exactly match the one in the Spotify dashboard.

On Windows, playlist symbols such as `⋆˚✧` may print as `?`. That is only the console. To see them, run `$env:PYTHONIOENCODING = "utf-8"` first.

Verify:

| Check | Expected |
|---|---|
| Last lines of output | `=== daily finds finished ===`, then `no errors.` or a list of errors |
| First line of output | `ranker: groq` (or your ranker), or `ranker: heuristic (no AI key set)` |
| Files | `.spotify_token_cache`, `state/cache.json`, `state/logs/<today>.json` exist |

Now write the playlist for real:

```bash
daily-finds
```

The playlist appears in Spotify with `finds.size` songs. `state/finds_history.json` is created. If `NTFY_TOPIC` is set, your phone gets a message.

Review the `finds` section of `configs/base.yaml` now. Put any change in `configs/settings.yaml`, using the same structure and only the keys you change. Common first changes:

```yaml
# configs/settings.yaml
finds:
  size: 30
  public: false          # the playlist is public by default
  subreddits: [indieheads, hiphopheads]
```

See [CONFIGURATION.md](CONFIGURATION.md).

## 5. Optional: library makeover and genre playlists

Skip this step if you only want daily finds.

The **nightly sort** needs `configs/genres.yaml`: its `masters` list names your genre playlists. You can write that file without running the makeover. Just list playlists you already have.

The **makeover** merges many old playlists into the masters. Run it on your own computer, never in CI. It needs an interactive terminal for the cover review.

### 5.1 Audit (read-only)

```bash
spotify-makeover --audit
```

This writes `state/backups/my_library_audit.json` (one entry per playlist: id, name, owner, track count, top artists, sample tracks) and `state/backups/my_library_tracks.json` (full track lists). Both are git-ignored. Use the playlist ids from the audit in the next step.

### 5.2 Write the genre config

bash:

```bash
cp configs/genres.example.yaml configs/genres.yaml
```

PowerShell:

```powershell
Copy-Item configs\genres.example.yaml configs\genres.yaml
```

Edit `configs/genres.yaml`:

| Key | What to put there |
|---|---|
| `masters` | One entry per genre playlist: `name`, `description`, optional `pinterest_search_query` (cover image search; leave it out for no cover), and `source_playlist_ids` (old playlists whose songs go there). |
| `sort_playlist_ids` | Mixed playlists whose songs should be split by artist or track rules. |
| `unfollow_playlist_ids` | Followed playlists to drop without merging. |
| `artist_routes` | `Artist Name: master name`. |
| `track_routes` | `spotify:track:<id>: master name`. |
| `genre_rules` | Plain-language rules for the nightly sort's AI, one string per line. |

Keys starting with `_` inside `artist_routes` and `track_routes` are ignored, so you can keep examples. JSON still works: pass `--config my-genres.json`. Full schema: [CONFIGURATION.md](CONFIGURATION.md#configsgenresyaml).

### 5.3 Preview, then run

```bash
spotify-makeover --execute --dry-run   # writes state/backups/sort_preview.json, changes nothing
spotify-makeover --execute             # merge, clean up, build covers
```

What `--execute` does:

1. Creates each master (or reuses a playlist you own with the same name) and adds the routed songs. Masters are set to public.
2. Cleans up old source playlists: owned ones are made private (or unfollowed with `--archive-old`), followed ones are unfollowed. A playlist is touched only if all its songs landed safely in a master. Blends and collaborative playlists are never touched. Liked Songs is never touched. Each change is logged to `state/backups/cleanup_log.json`.
3. Searches for a cover image per master that has a `pinterest_search_query`, saves candidates to `state/covers/candidates/` and the chosen one to `state/covers/<slug>.jpg`, and waits for you to press Enter before uploading. Swap any file in `state/covers/` first if you prefer another image. (The prompt text still says `./covers_preview/`; the real folder is `state/covers/`.)

Useful flags: `--skip-covers` (no covers), `--covers-only` (covers for existing masters), `--upload-covers` (upload what is in `state/covers/` now). See [CONFIGURATION.md](CONFIGURATION.md#spotify-makeover).

Cover images: the image search may return copyrighted images. Use them for your own library only, or supply your own images.

Unfollowed playlists you own can be restored for 90 days at <https://www.spotify.com/account/recover-playlists/>.

### 5.4 Try the nightly sort

```bash
nightly-sort --dry-run --backfill-days 7
```

It shows where songs you liked in the last 7 days would go. Without `--backfill-days`, the first real run only records the current point in Liked Songs and sorts nothing from it. The first real run also creates the private inbox playlist (`sort.inbox_name`, default `⋆ inbox ✉`).

## 6. Run it on GitHub Actions

### 6.1 Create your own repo

The bot commits your listening history (`state/finds_history.json`, `state/logs/*.json`, `state/sort_state.json`) and you will commit `configs/genres.yaml` (your playlist ids). A **private** repo is recommended.

| Option | How | Notes |
|---|---|---|
| Template (if the button is shown) | On the GitHub page, click **Use this template** > **Create a new repository**, choose **Private**. | Clean history. Actions are enabled. |
| Private copy with the CLI | See the commands below. | Works without the template button. |
| Fork | Click **Fork**. | A fork of a public repo is public. Scheduled workflows in forks stay off until you open the **Actions** tab and enable them. |

Private copy with `gh`:

```bash
git clone https://github.com/Jay0400/spotify-daily-finds.git
cd spotify-daily-finds
git remote rename origin upstream
gh repo create <your-repo> --private --source . --remote origin --push
```

Branch notes:

- The workflows push state to the branch they ran on (`${{ github.ref_name }}`). Scheduled runs use your default branch, whatever it is called.
- A manual run started on another branch commits state to that branch.
- Branch protection that requires pull requests on your default branch blocks the bot's push. In your personal copy, leave the default branch open to the workflow token, or allow it to bypass the rule.

### 6.2 Get a fresh token

All three commands ask for the same Spotify scopes, so any local login works. If your token is old or you are unsure:

bash:

```bash
rm .spotify_token_cache
daily-finds --dry-run
```

PowerShell:

```powershell
Remove-Item .spotify_token_cache
daily-finds --dry-run
```

### 6.3 Add secrets

Names must match exactly. They are read by both workflows.

| Secret | Value | Required |
|---|---|---|
| `SPOTIPY_CLIENT_ID` | Client ID from step 1 | Yes |
| `SPOTIPY_CLIENT_SECRET` | Client secret from step 1 | Yes |
| `SPOTIPY_REDIRECT_URI` | `http://127.0.0.1:8888/callback` | Yes |
| `SPOTIFY_TOKEN_CACHE` | The full contents of `.spotify_token_cache` | Yes |
| `LASTFM_API_KEY` | Last.fm API key | Strongly recommended |
| `GROQ_API_KEY` | Groq key | Optional |
| `NTFY_TOPIC` | Your ntfy topic | Optional |

With the web UI: **Settings** > **Secrets and variables** > **Actions** > **Secrets** > **New repository secret**.

With `gh` (it prompts for each value, so the value does not land in shell history):

```bash
gh secret set SPOTIPY_CLIENT_ID     --repo <you>/<your-repo>
gh secret set SPOTIPY_CLIENT_SECRET --repo <you>/<your-repo>
gh secret set SPOTIPY_REDIRECT_URI  --repo <you>/<your-repo>
gh secret set LASTFM_API_KEY        --repo <you>/<your-repo>
gh secret set GROQ_API_KEY          --repo <you>/<your-repo>   # optional
gh secret set NTFY_TOPIC            --repo <you>/<your-repo>   # optional
```

The token file, bash (the script checks the file exists first):

```bash
scripts/push-spotify-token.sh <you>/<your-repo>
```

The token file, PowerShell:

```powershell
Get-Content .spotify_token_cache -Raw | gh secret set SPOTIFY_TOKEN_CACHE --repo <you>/<your-repo>
```

Without an argument, `scripts/push-spotify-token.sh` sets the secret on the repo `gh` picks from the current folder.

Check: `gh secret list --repo <you>/<your-repo>`.

The workflows pass only `GROQ_API_KEY` as a ranker key. To use Gemini or Claude in the cloud, add the secret and add a line to the `env:` block of the run step, for example `GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}`. Ollama cannot run in GitHub Actions.

### 6.4 Commit your config files

The workflows read config from the repo, not from your computer.

| File | Commit it when |
|---|---|
| `configs/settings.yaml` | You changed any setting. If it is missing, CI uses `configs/base.yaml` only. |
| `configs/genres.yaml` | You use the nightly sort. Without it, the nightly sort stops with `Genre config not found`. |

```bash
git add configs/settings.yaml configs/genres.yaml
git commit -m "Add my config"
git push
```

Before you push, run `git status` and make sure `.env` and `.spotify_token_cache` are not listed. The pre-commit hooks (gitleaks, private-key check) also catch most secrets.

### 6.5 Turn the workflows on

Both scheduled workflows are skipped until a repository variable says otherwise. Each job has `if: vars.DAILY_FINDS_ENABLED == 'true'` (or `NIGHTLY_SORT_ENABLED`).

| Variable | Value | Turns on |
|---|---|---|
| `DAILY_FINDS_ENABLED` | `true` | `daily-finds.yml` |
| `NIGHTLY_SORT_ENABLED` | `true` | `nightly-sort.yml` |

Web UI: **Settings** > **Secrets and variables** > **Actions** > **Variables** > **New repository variable**.

With `gh`:

```bash
gh variable set DAILY_FINDS_ENABLED  --body true --repo <you>/<your-repo>
gh variable set NIGHTLY_SORT_ENABLED --body true --repo <you>/<your-repo>
```

The variable also gates manual runs. Once set, the cron schedule is live too, so do the dry run in step 7 right away.

The `ci` workflow is not gated. It runs lint, tests and a secret scan on every push (except pushes that only change `state/`) and pull request.

### 6.6 Pick your run times

The default schedules are in UTC:

| Workflow | `cron` | Time |
|---|---|---|
| `daily-finds.yml` | 5 slots, `17 19 * * *` ... `7 1 * * *` | overnight; set them after your midnight and set `finds.timezone` |
| `nightly-sort.yml` | `0 18 * * *` | 18:00 UTC |

To change one, convert your local time to UTC and edit the `cron:` line. Example: 07:00 in UTC+2 is 05:00 UTC, so `cron: "0 5 * * *"`. 07:00 in UTC-5 is 12:00 UTC, so `cron: "0 12 * * *"`. GitHub often starts scheduled runs late, sometimes by more than 30 minutes.

## 7. Test the cloud run

Start a dry run. It builds the picks but does not change Spotify.

```bash
gh workflow run daily-finds.yml --repo <you>/<your-repo> -f dry_run=true
gh run list --workflow daily-finds.yml --repo <you>/<your-repo> --limit 3
gh run watch <run-id> --repo <you>/<your-repo>
gh run view <run-id> --repo <you>/<your-repo> --log
```

Or use the web UI: **Actions** > **daily finds** > **Run workflow** > tick **Dry run**.

Verify:

| Check | Expected |
|---|---|
| Run status | `completed success` |
| Log | `=== 4/5 ranking ===`, a numbered list of picks, `(dry run: Spotify not changed)`, `no errors.` |
| Repo | A commit `daily finds YYYY-MM-DD` by `daily-finds-bot` with `state/logs/<date>.json` (a dry run still saves the log) |

Then a real run:

```bash
gh workflow run daily-finds.yml --repo <you>/<your-repo>
```

The log now ends with `=== 5/5 writing playlist ===`, and the playlist in Spotify shows today's date in its description.

Nightly sort:

```bash
gh workflow run nightly-sort.yml --repo <you>/<your-repo> -f dry_run=true -f backfill_days=7
gh workflow run nightly-sort.yml --repo <you>/<your-repo> -f backfill_days=7   # real run
```

After a real run, the repo has a commit `nightly sort YYYY-MM-DD` with `state/sort_state.json`.

Pull the bot's commits before you change anything locally:

```bash
git pull --rebase
```

If a run fails, see [OPERATIONS.md](OPERATIONS.md#runbooks).

## Optional: run daily finds on your own computer instead

Use only one scheduler. A local schedule and the cloud workflow each keep their own `state/finds_history.json`, so running both repeats songs and causes git conflicts. Turn the cloud workflow off first (`DAILY_FINDS_ENABLED=false`).

### Windows Task Scheduler

```powershell
$repo = "C:\path\to\your\repo"
New-Item -ItemType Directory -Force "$repo\state\logs" | Out-Null
$cmd = "`$env:PYTHONIOENCODING='utf-8'; & '$repo\.venv\Scripts\daily-finds.exe' *>> '$repo\state\logs\scheduled.log'"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"$cmd`"" `
  -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00AM
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
  -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "Spotify daily finds" -Action $action -Trigger $trigger -Settings $settings
```

### macOS or Linux cron

```bash
crontab -e
# add (08:00 local time every day):
0 8 * * * cd /path/to/your/repo && mkdir -p state/logs && .venv/bin/daily-finds >> state/logs/scheduled.log 2>&1
```

`state/logs/scheduled.log` is git-ignored (`*.log`).
