# My setup (private)

What is specific to this copy: `Jay0400/spotify-daily-finds-personal`. Everything else is in the
shared docs (start at [SETUP.md](SETUP.md) and [OPERATIONS.md](OPERATIONS.md)).
The public template without personal data is `Jay0400/spotify-daily-finds`.

## Schedule

| Job | Cron (UTC) | Local time (IST) | Result |
|---|---|---|---|
| daily finds | 5 slots `17 19` … `7 1` | 00:47–06:37 (first to start wins) | `⋆˚ daily finds ✧` refreshed with 50 songs + phone notification |
| nightly sort | `0 18 * * *` | 23:30 | new likes + `⋆ inbox ✉` sorted into the 10 genre playlists + notification |

GitHub has started scheduled runs 3–7 hours late (Nov 2026), hence the overnight slots. The Windows Task Scheduler task
"Spotify daily finds" is disabled; the cloud runs are the only ones.

## Where my settings live

| What | File | Committed |
|---|---|---|
| My daily finds settings (size 50, caps, subreddits, description) | `configs/settings.yaml` | yes |
| My 10 genre playlists, routes and genre rules | `configs/genres.yaml` | yes |
| Keys and ntfy topic | `.env` (local), GitHub secrets (cloud) | **never** |
| Spotify login | `.spotify_token_cache` (local), `SPOTIFY_TOKEN_CACHE` secret | **never** |
| Library backup from before the makeover | `state/backups/` | no (local only) |
| Old covers, old Windows runner | `_archive/` (see `ARCHIVE_INDEX.md`) | no |

GitHub secrets set on this repo: `SPOTIPY_CLIENT_ID`, `SPOTIPY_CLIENT_SECRET`,
`SPOTIPY_REDIRECT_URI`, `SPOTIFY_TOKEN_CACHE`, `LASTFM_API_KEY`, `GROQ_API_KEY`, `NTFY_TOPIC`.
Phone: ntfy app subscribed to the topic in `.env`.

## Rules for my library (the code already follows them)

- Never touch Blends or collaborative playlists. Never change Liked Songs (read only).
- Never remove a playlist that has followers. Check follower counts before any removal.
- Old playlists are removed, not made private.
- A removed playlist you own can be restored by following it again (or at
  spotify.com/account/recover-playlists within 90 days).

## Things to do

- [ ] Rotate the Groq key and Spotify client secret (both were pasted in a chat), then update
      `.env` and run `gh secret set ... --repo Jay0400/spotify-daily-finds-personal`.
- [ ] Optional: move this folder out of OneDrive so `.env` and the token don't sync to the
      cloud (close VS Code first):
      `robocopy "%USERPROFILE%\OneDrive - AlgoLeap Technologies Pvt Ltd\Desktop\spotify" "%USERPROFILE%\code\spotify-daily-finds" /E /MOVE`
      then recreate `.venv` with `scripts/setup.sh`.
- [ ] Decide whether `⋆˚ daily finds ✧` stays public (`finds.public` in `configs/settings.yaml`
      only applies when the playlist is created; change it in Spotify otherwise).
