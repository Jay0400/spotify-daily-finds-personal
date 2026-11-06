# spotify makeover

Merges many old Spotify playlists into 6–8 curated "master" playlists with matching
names, descriptions and Pinterest cover art, then hides the old ones from your
profile. Nothing is ever deleted.

## Setup

1. Install dependencies (a virtualenv is recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Create an app at <https://developer.spotify.com/dashboard> and add this redirect
   URI **exactly**: `http://127.0.0.1:8888/callback`

3. Copy `.env.example` to `.env` and fill in:

   ```
   SPOTIPY_CLIENT_ID=...
   SPOTIPY_CLIENT_SECRET=...
   SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
   ```

The script asks for these OAuth scopes: `playlist-read-private playlist-read-collaborative
playlist-modify-public playlist-modify-private ugc-image-upload`. The first run opens a
browser to log in. The token is then cached in `.spotify_token_cache`.

## Run

```powershell
# Phase 1: read-only audit, writes my_library_audit.json
python spotify_makeover.py --audit

# (design makeover_config.json, see below)

# Phase 2: merge, then make old playlists private, then add covers
python spotify_makeover.py --execute
python spotify_makeover.py --execute --archive-old   # unfollow old owned playlists instead of making them private
python spotify_makeover.py --execute --skip-covers   # merge + cleanup only
python spotify_makeover.py --execute --covers-only   # redo covers for existing masters
python spotify_makeover.py --upload-covers           # upload whatever is in covers_preview/ now
python spotify_makeover.py --execute --config other.json
```

`--execute` is safe to re-run. Masters are matched by name and only get tracks they
don't already have.

## makeover_config.json

```json
{ "masters": [ { "name": "01 // late night",
                 "description": "slow. dim. after midnight.",
                 "source_playlist_ids": ["…", "…"],
                 "pinterest_search_query": "site:pinterest.com \"dark moody film photography\"" } ] }
```

### Song-level sorting (optional keys)

```json
{ "sort_playlist_ids": ["…mixed playlist…"],
  "artist_routes": { "Seedhe Maut": "☾⋆ desi hip hop" },
  "track_routes":  { "spotify:track:…": "✧˖° new pop" } }
```

The script picks a master for each song using the first rule that matches:
1. `track_routes`
2. `artist_routes` (any credited artist)
3. the master whose `source_playlist_ids` includes the song's playlist

Playlists in `sort_playlist_ids` have no default master, so their songs are placed only
by the two route lists. Each song goes into exactly one master. Duplicates are removed by
URI, and also by matching title and lead artist, which catches the same song released as
both a single and an album track. Songs that match no rule are reported, and their old
playlist is left visible.

Preview without changing anything:

```powershell
python spotify_makeover.py --execute --dry-run   # writes sort_preview.json
```

**Blends and collaborative playlists are never touched.** The script doesn't merge,
hide or unfollow them, even if one is listed as a source by mistake. The audit marks
them with `"is_blend": true` or `"collaborative": true`. Any playlist with "blend" in its
name or description counts as a Blend, to stay on the safe side.

## Covers

Three candidates per master are saved to `covers_preview/candidates/<slug>_N.jpg`, and
the chosen one goes to `covers_preview/<slug>.jpg`. Before you press Enter, you can
replace any `covers_preview/<slug>.*` with your own image in any format. It is
re-cropped to 600×600 and compressed below Spotify's 256 KB limit before upload. If the
script was run without an interactive terminal, run `--upload-covers` when you're ready.

## What "cleanup" does

| old playlist           | default         | `--archive-old` |
|------------------------|-----------------|-----------------|
| owned by you           | set to private  | unfollowed      |
| followed (someone else's) | unfollowed   | unfollowed      |

Unfollowing a playlist you own removes it from your library, but Spotify keeps it.
You can restore it for 90 days at <https://www.spotify.com/account/recover-playlists/>.
Every playlist that was changed is logged in `cleanup_log.json` with its id and name.
Local files (`spotify:local:`) can't be added through the API, so they are skipped and counted.
