# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Nightly sort genre rules moved from code to `genre_rules` in `makeover_config.json`.
- `pinterest_search_query` is optional; masters without one get no cover.

### Added

- Project documentation: `README.md` rewrite and `docs/` (overview, architecture, configuration, deployment, operations, security, guidelines, contributing, ADRs, gaps).
- `nightly_sort.py` and workflow `nightly sort` (18:00 UTC): files newly liked songs and songs in the `⋆ inbox ✉` playlist into master playlists using routes, learned artists, artist match, then a free LLM; state in `sort_state.json`. (Uncommitted when these docs were written.)
- `sort_min_confidence` setting (default 0.6) for the nightly sort.

### Changed

- `daily_finds.py` skips songs already in Liked Songs or in followed playlists, not only your own playlists. Matching uses every credited artist and ignores ` - ...` title suffixes.
- Blends and collaborative playlists are no longer used as taste clusters.
- Both workflows share concurrency group `spotify-state` and rebase before pushing state.
- Daily finds playlist description changed in `finds_config.json`.

## [0.1.0] - 2026-11-06

### Added

- `spotify_makeover.py`: read-only audit (`--audit`) writing `my_library_audit.json` and `my_library_tracks.json`.
- `spotify_makeover.py --execute`: merge songs into master playlists from `makeover_config.json`, with `track_routes`, `artist_routes`, `sort_playlist_ids` and de-duplication by URI and by artist + title.
- Profile cleanup: owned playlists made private, or unfollowed with `--archive-old`; followed playlists and `unfollow_playlist_ids` unfollowed; Blends and collaborative playlists protected; changes logged to `cleanup_log.json`.
- Cover art: DuckDuckGo image search preferring Pinterest, 600×600 crop under 256 KB, review step, `--covers-only`, `--skip-covers`, `--upload-covers`.
- `--dry-run` for the makeover, writing `sort_preview.json`.
- 10 master playlists in `makeover_config.json`.
- `daily_finds.py`: daily playlist `⋆˚ daily finds ✧` built from taste clusters, Last.fm similar artists and tag discovery, fresh releases, deep cuts and subreddit scene drops.
- Filters for known songs, recent recommendations, junk edits, mainstream artists (with a lower South Asian listener cap) and film songs.
- Rankers: Groq, Gemini, Ollama (OpenAI-compatible), Claude (Anthropic SDK), and a heuristic fallback; per-artist, per-cluster and mainstream caps.
- Feedback from saved songs (`kept_artists`), run history in `finds_history.json`, run logs in `finds_log/`.
- Groq free-tier fit: compact prompt and `free_ranker_pool`; always fill the playlist to `size`.
- GitHub Actions workflow `daily finds`: daily at 02:30 UTC, manual run with `dry_run` input, Last.fm cache, history commit.
- `run_daily_finds.ps1` for Windows Task Scheduler.
- ntfy phone notification when the playlist is ready, and a workflow alert when the run fails.

[Unreleased]: https://github.com/Jay0400/spotify-daily-finds-personal/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Jay0400/spotify-daily-finds-personal/releases/tag/v0.1.0
