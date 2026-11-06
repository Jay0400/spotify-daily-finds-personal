# Security

Scope: a personal tool that acts on one Spotify account. No server, no users other than the owner, no inbound network access.

## Assets

| Asset | Where it lives | Impact if exposed |
|---|---|---|
| Spotify token (access + refresh) | `.spotify_token_cache`; secret `SPOTIFY_TOKEN_CACHE` | Read your playlists and listening history, edit or unfollow playlists, change covers, until revoked |
| Spotify client secret | `.env`; secret `SPOTIPY_CLIENT_SECRET` | Others can act as your Spotify app |
| LLM keys (Groq, Gemini, Anthropic) | `.env`; secret `GROQ_API_KEY` | Spend on your account (Anthropic is paid) |
| Last.fm key | `.env`; secret `LASTFM_API_KEY` | Quota abuse under your name |
| ntfy topic | `.env`; secret `NTFY_TOPIC` | Anyone can read and send messages on the topic |
| Listening data | `finds_log/*.json`, `finds_history.json`, `sort_state.json` (in git); `my_library_*.json`, `cleanup_log.json` (local) | Reveals personal taste and habits |

## Spotify OAuth scopes

| Scope | Script | Why |
|---|---|---|
| `playlist-read-private` | both | Read your private playlists |
| `playlist-read-collaborative` | both | Read collaborative playlists (to detect and skip them) |
| `playlist-modify-public` | both | Create and edit public playlists, unfollow |
| `playlist-modify-private` | both | Make playlists private, edit private playlists |
| `ugc-image-upload` | both | Upload cover images |
| `user-top-read` | daily finds | Top artists |
| `user-read-recently-played` | daily finds | Recent plays |
| `user-read-currently-playing` | daily finds | Now playing and its playlist |
| `user-library-read` | daily finds, nightly sort | Read Liked Songs: skip songs you already saved, check if you saved yesterday's picks, find new likes to sort. Read-only; Liked Songs are never changed. |

`nightly_sort.py` uses the daily finds scopes (it calls `daily_finds.get_spotify()`). It writes only to master playlists and to its own private `⋆ inbox ✉` playlist.

Both scripts share `.spotify_token_cache`. A token from `daily_finds.py` covers the makeover; a token from the makeover alone does not cover daily finds (spotipy will ask for a new login).

## Threat model

| # | Threat | Likelihood | Impact | Current control | Gap / recommendation |
|---|---|---|---|---|---|
| T1 | `.env` or token cache committed to git | Medium | High | Both in `.gitignore` | Check `git status` before each commit. Consider a pre-commit secret scanner. |
| T2 | Token cache synced off the laptop | Medium | High | None | The repo folder is inside OneDrive, so `.env` and `.spotify_token_cache` sync to the cloud. Move the repo out of OneDrive, or accept the risk. |
| T3 | Secret leak from GitHub Actions logs | Low | High | Secrets are masked; token file deleted in an `always()` step | Do not add `set -x` or print env vars in the workflow. |
| T4 | Malicious or broken dependency | Low | High | None; `requirements.txt` is unpinned (except `spotipy>=2.26.0`); actions pinned to major tags | Pin versions (a lock file) and pin actions to commit SHAs. |
| T5 | ntfy topic guessed or leaked | Medium | Low | Topic is a secret; code docstring says to pick a hard-to-guess name | Treat the topic as a password. Never put it in docs, logs, or screenshots. Anyone with the topic can read your messages and send fake ones (including fake "click" links). |
| T6 | Prompt injection via Reddit post titles or song names | Medium | Low | System prompt says to treat candidates as data; the LLM returns only ids, range-checked against the candidate list; reasons capped at 120 chars | Worst case: odd picks or odd reasons for one day. |
| T7 | Makeover removes the wrong playlist | Low | Medium | Blends (name or description contains "blend") and collaborative playlists are never changed; cleanup only after a clean merge; `--dry-run`; `cleanup_log.json`; owned playlists recoverable for 90 days | A Blend without "blend" in its name or description is not detected. Review `sort_preview.json` first. |
| T8 | Repo made public | Low | Medium | Repo is private | `finds_log/*.json` and `finds_history.json` expose listening data; `makeover_config.json` exposes playlist ids; `covers_preview/daily-finds.jpg` may be a copyrighted image. Review before making public. |
| T9 | Daily playlist reveals taste | High | Low | `public: true` by default | Set `public: false` before the first run, or make it private in Spotify. |
| T10 | Bot pushes to `main` | Certain | Low | Workflow permission is `contents: write` only | A compromised workflow could push code. Keep branch protection off only if you accept that; or restrict the bot to data files. |
| T11 | Nightly sort adds songs to the wrong playlist, or to a same-named playlist you do not own | Medium | Low | Routes and learned artists first; AI needs `sort_min_confidence`; only exact master names accepted | Masters are matched by name without an owner check. Adds to a followed playlist you cannot edit would likely fail with 403. |

## Data sent to third parties

| Recipient | Data sent | Notes |
|---|---|---|
| Spotify | API calls on your behalf | Under Spotify's Developer Terms |
| Last.fm | Artist names, tag names, your API key | |
| Reddit | Anonymous RSS GETs with a `daily-finds/0.1` user agent | |
| Groq / Gemini / Ollama / Anthropic | Your playlist names, top artists, now-playing track, and up to 90 (free) or 160 (Claude) candidate songs with artist, title, release date, listeners, tags | No secrets. Ollama stays on your machine. |
| Groq / Gemini / Ollama (nightly sort) | Master names and descriptions, top 8 artists per master, genre rules, new liked/inbox songs with artist, title, year, Last.fm tags | Claude is not used here |
| ntfy.sh | Playlist name, song count, top 3 picks, playlist link; nightly: up to 8 sorted song names and targets; on failure, the run URL | Public service; topic is the only protection |
| DuckDuckGo / Pinterest CDN | Search queries, image downloads | Makeover only |

## Policy notes

- **Spotify Developer Policy:** Spotify does not allow using Spotify content or data to train machine-learning or AI models. This project sends Spotify metadata to an LLM for a one-off ranking (inference), not training. Choose a provider whose terms say API inputs are not used for training.
- **Gemini free tier:** Google's terms for the free tier allow inputs to be used to improve its products. That could count as training on Spotify data. Prefer Groq, Ollama, a paid Gemini tier, or Claude if this matters to you.
- **Cover images:** The makeover downloads images found via image search (mostly Pinterest). Rights belong to their creators. Fine for a private library; do not redistribute.

## Never commit

`.env`, `.spotify_token_cache`, `.finds_cache.json`, `my_library_audit.json`, `my_library_tracks.json`, `sort_preview.json`, `cleanup_log.json`, `covers_preview/*` except `daily-finds.jpg`. All are in `.gitignore`.

Note: `finds_history.json` and `finds_log/` are also listed in `.gitignore`, but the bot force-adds them (`git add -f`). They contain listening data, not secrets.

## If a secret leaks

| Secret | Revoke / rotate |
|---|---|
| Spotify token | <https://www.spotify.com/account/apps/> → remove access for your app. Then log in again and update `SPOTIFY_TOKEN_CACHE`. |
| Spotify client secret | Spotify dashboard → your app → Settings → reset the client secret. Update `.env` and the secret. Log in again. |
| Groq / Gemini / Anthropic / Last.fm key | Delete the key in the provider console, create a new one, update `.env` and `gh secret set`. |
| ntfy topic | Pick a new topic, update `.env`, `gh secret set NTFY_TOPIC`, resubscribe in the app. |

If a secret was committed, rotating it is required. Removing it from git history alone is not enough.

## Reporting

Private project. Report issues to the maintainer on GitHub ([Jay0400](https://github.com/Jay0400)), not in a public place.
