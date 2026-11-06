# Security

Scope: a personal tool that acts on one Spotify account. It has no server and accepts no inbound connections. Each user runs their own copy with their own Spotify app and keys.

## Assets

| Asset | Where it lives | Impact if exposed |
|---|---|---|
| Spotify token (access + refresh) | `.spotify_token_cache`; secret `SPOTIFY_TOKEN_CACHE` | Read your playlists and listening history, edit or unfollow playlists, change covers, until revoked |
| Spotify client secret | `.env`; secret `SPOTIPY_CLIENT_SECRET` | Others can act as your Spotify app |
| LLM keys (Groq, Gemini, Anthropic) | `.env`; secrets | Spending on your account (Anthropic is paid) |
| Last.fm key | `.env`; secret `LASTFM_API_KEY` | Quota abuse under your name |
| ntfy topic | `.env`; secret `NTFY_TOPIC` | Anyone can read your messages and send you fake ones |
| Listening data | `state/finds_history.json`, `state/logs/*.json`, `state/sort_state.json` (committed by the bot); `state/backups/` (local) | Reveals your taste and habits |
| Playlist ids and personal tuning | `configs/genres.yaml`, `configs/settings.yaml` (committed in your private copy) | Links the repo to your Spotify playlists |

## Where secrets go

| Kind of value | Put it in | Never in |
|---|---|---|
| Keys, tokens, client secret, ntfy topic | `.env` locally; GitHub repository secrets for CI | `configs/*.yaml`, code, issues, logs, screenshots |
| Shared defaults | `configs/base.yaml` | n/a (no personal values here either) |
| Your tuning, playlist ids | `configs/settings.yaml`, `configs/genres.yaml` in your private copy | Pull requests to the upstream repo |

## Keep your copy private

The workflows commit listening data to your repo every day. If your repo is public, so is that data. Use a private repo (see [SETUP.md](SETUP.md#61-create-your-own-repo)). A fork of a public repo cannot be private.

## Spotify OAuth scopes

All three commands log in through `get_spotify()` in `src/dailyfinds/spotify.py` and ask for the same scopes. They share `.spotify_token_cache`, so a login from any command works for all.

| Scope | Why |
|---|---|
| `playlist-read-private` | Read your private playlists |
| `playlist-read-collaborative` | Read collaborative playlists (to detect and skip them) |
| `playlist-modify-public` | Create and edit public playlists, unfollow |
| `playlist-modify-private` | Make playlists private, edit private playlists |
| `ugc-image-upload` | Upload cover images |
| `user-top-read` | Top artists |
| `user-read-recently-played` | Recent plays |
| `user-read-currently-playing` | What is playing now, and from which playlist |
| `user-library-read` | Read Liked Songs. Liked Songs is never changed. |

## Threat model

| # | Threat | Control in place | Recommendation |
|---|---|---|---|
| T1 | `.env` or token cache committed | Both in `.gitignore`. Pre-commit hooks `gitleaks` and `detect-private-key`. CI job `secrets` runs gitleaks on the full history. | Run `scripts/setup.sh` (installs the hooks). Run `git status` before each commit. Turn on GitHub push protection. |
| T2 | Secret leaks from Actions logs | GitHub masks secrets; the token file is deleted in an `always()` step | Do not add `set -x` or print env vars in the workflows. |
| T3 | Malicious or broken dependency | Exact pins in `requirements.txt` and `requirements-dev.txt`; CI and the job workflows install those pins. Pre-commit hook revs are pinned. | Actions are pinned to major tags (`@v4`, `@v5`, `@v2`), not commit SHAs. Pin them to SHAs in your copy. Review pin bumps like code. |
| T4 | ntfy topic guessed or leaked | Topic stored as a secret | Use a long random topic. Never put it in issues, logs or screenshots. |
| T5 | Prompt injection through Reddit titles or song names | System prompts say to treat them as data. The LLM returns only ids, range-checked against the candidate list. Reasons capped at 120 characters. | Worst case: odd picks or odd reasons for one day. |
| T6 | Makeover removes the wrong playlist | Blends and collaborative playlists are never changed. Cleanup only after a clean merge. `--dry-run`, `state/backups/cleanup_log.json`, 90-day recovery for owned playlists. | A Blend without "blend" in its name or description is not detected. Review `state/backups/sort_preview.json` first. |
| T7 | Daily playlist reveals your taste | `finds.public` setting | The default is `true`. Set `finds.public: false` in `configs/settings.yaml` before the first run, or make it private in Spotify. Masters created by the makeover are always public. |
| T8 | Workflow pushes code | Job workflows have `permissions: contents: write`; `ci.yml` has `contents: read`. CODEOWNERS review on `/.github/`. | A compromised workflow or action could push code. Review changes to `.github/workflows/` before merging. |
| T9 | Nightly sort writes to the wrong playlist | Routes and learned artists first; AI needs `sort.min_confidence`; only exact master names accepted | Masters are matched by name with no owner check. Avoid following other people's playlists with the same name as a master. |
| T10 | Personal config sent upstream | `configs/settings.yaml` and `configs/genres.yaml` are not git-ignored (your private copy needs them committed) | Never include them in a pull request to `Jay0400/spotify-daily-finds`. Reviewers reject PRs that do. |

## Data sent to third parties

| Recipient | Data sent |
|---|---|
| Spotify | API calls on your behalf |
| Last.fm | Artist names, tag names, your API key |
| Reddit | Anonymous RSS requests with the `http.user_agent` (`daily-finds/0.2 ...`) |
| Groq / Gemini / Ollama / Anthropic (daily finds) | Your playlist names, top artists, the track playing now, and up to `finds.free_ranker_pool` (free rankers, default 90) or 160 (Claude) candidate songs with artist, title, release date, listeners and tags. No secrets. Ollama stays on your computer. |
| Groq / Gemini / Ollama (nightly sort) | Master names and descriptions, up to 8 artists per master, `genre_rules`, new songs with artist, title, year and Last.fm tags |
| ntfy.sh | Playlist name, song count, top 3 picks, playlist link; up to 8 sorted song names; on failure, the run URL |
| DuckDuckGo and image hosts | Search queries and image downloads (makeover only) |

## Policy notes

- **Spotify Developer Terms:** Spotify does not allow using Spotify content or data to train machine-learning or AI models. This project sends Spotify metadata to an LLM to rank songs (inference), not to train a model. Choose a provider whose terms say API inputs are not used for training.
- **Gemini free tier:** Google's terms for the free tier allow inputs to be used to improve its products. If that matters to you, prefer Groq, Ollama, a paid Gemini tier, or Claude.
- **Cover images:** The makeover's image search may find copyrighted images. Use them for your own library only, or supply your own images. Do not commit downloaded images to a public repo. (`state/covers/` is git-ignored.)

## Never commit

`.env` (and any `.env.*` except `.env.example`), `.spotify_token_cache`, and everything under `state/` except `state/finds_history.json` and `state/sort_state.json`. All are in `.gitignore`.

`state/logs/` is also ignored, but the daily finds workflow force-adds `state/logs/*.json`. It holds listening data, not secrets.

To the upstream repo, also never send `configs/settings.yaml`, `configs/genres.yaml` or any `state/` file.

## If a secret leaks

| Secret | Revoke or rotate |
|---|---|
| Spotify token | <https://www.spotify.com/account/apps/> → remove access for your app. Log in again and update `SPOTIFY_TOKEN_CACHE` (`scripts/push-spotify-token.sh`). |
| Spotify client secret | Spotify dashboard → your app → Settings → rotate the client secret. Update `.env` and the secret. Log in again. |
| Groq / Gemini / Anthropic / Last.fm key | Delete the key in the provider console, create a new one, update `.env` and `gh secret set`. |
| ntfy topic | Pick a new topic, update `.env` and `gh secret set NTFY_TOPIC`, resubscribe in the app. |

If a secret was committed, rotate it. Removing it from git history is not enough.

## Reporting a vulnerability

Do not open a public issue. Use GitHub's private vulnerability reporting on [Jay0400/spotify-daily-finds](https://github.com/Jay0400/spotify-daily-finds) (Security tab > Report a vulnerability), or contact [Jay0400](https://github.com/Jay0400) on GitHub.
