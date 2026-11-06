#!/bin/sh
# Copy your local Spotify login (.spotify_token_cache) into the SPOTIFY_TOKEN_CACHE repo secret.
# Run after logging in locally (e.g. `daily-finds --dry-run`) or when a cloud run says the
# login expired. Needs the GitHub CLI (gh) logged in.  Usage: scripts/push-spotify-token.sh [owner/repo]
set -eu
cd "$(dirname "$0")/.."
[ -s .spotify_token_cache ] || { echo "no .spotify_token_cache: run daily-finds --dry-run first" >&2; exit 1; }
if [ $# -gt 0 ]; then gh secret set SPOTIFY_TOKEN_CACHE --repo "$1" < .spotify_token_cache
else gh secret set SPOTIFY_TOKEN_CACHE < .spotify_token_cache; fi
echo "SPOTIFY_TOKEN_CACHE updated"
