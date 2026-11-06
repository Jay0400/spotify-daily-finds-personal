# Gaps & questions

Found while writing the docs on 2026-11-06 by reading the code. Items are facts unless marked **Question**.

## Gaps

| # | Area | Gap | Suggested action |
|---|---|---|---|
| G1 | Legal | No `LICENSE` file. Nobody else may legally reuse the code. | Choose a license (or state "all rights reserved") before sharing. |
| G2 | Quality | No tests, linter, formatter or type checker. CI only runs the job. | Add unit tests for `song_key`, `listener_cap`, `filter_candidates`, `diversify`, `picks_from`, `load_env`, `load_config`. Add `ruff`. |
| G3 | Dependencies | `requirements.txt` is unpinned except `spotipy>=2.26.0`. Actions are pinned to major tags. A new `ddgs` or `anthropic` release can break CI. | Pin versions (known good: spotipy 2.26.0, ddgs 9.16.1, Pillow 13.0.0, requests 2.34.2, anthropic 2.5.0). |
| G5 | CI auth | spotipy saves a refreshed token to `.spotify_token_cache`, but the workflow deletes the file and never updates the secret. If Spotify rotates and invalidates the refresh token, the next run fails. | **Question:** has the secret needed refreshing so far? If yes, persist the token (for example via `gh secret set` in the workflow with a PAT). |
| G6 | CI rankers | The workflow passes only `GROQ_API_KEY`. Gemini and Claude cannot be used in the cloud without editing the workflow. Ollama cannot run there at all. | Add the env lines if needed. |
| G7 | Git | `finds_history.json` and `finds_log/` are in `.gitignore`, but `finds_history.json` is tracked and the bot force-adds `finds_log/*.json`. (`sort_state.json` is not in `.gitignore` and is force-added too.) | **Question:** should `finds_log/*.json` be committed? If yes, remove both from `.gitignore` to match. |
| G10 | Logic | Diversity caps are soft. The second `diversify()` pass ignores `per_genre_cap` and `max_mainstream_picks` when the list is short. | Document (done) or make the loose pass optional. |
| G12 | Logic | `history_days` above 120 has no effect: `recommended` is pruned at 120 days. | Prune at `max(120, history_days)`. |
| G13 | Logic | `spotify_makeover.py --execute --covers-only --dry-run` is not a dry run: covers are searched and the upload prompt appears. | Reject the combination or honour `--dry-run`. |
| G15 | Logic | `daily_finds.get_spotify()` does not check for missing `SPOTIPY_*` variables (the makeover does), so the error is less clear. | Reuse the makeover's check. |
| G16 | Retention | `finds_log/*.json` is never pruned and is committed daily. | Prune or stop committing. |
| G17 | Recovery | No way to restore an earlier day's playlist automatically. | Small `--restore <date>` option reading `finds_log/<date>.json`. |
| G18 | Privacy | Repo folder is inside OneDrive, so `.env` and `.spotify_token_cache` sync to the cloud. | Move the repo, or accept the risk. |
| G19 | Privacy | Daily playlist is public by default (`public: true`). | **Question:** intended? |
| G20 | Policy | Gemini's free tier may use inputs for training. Spotify's Developer Policy forbids training models on Spotify data. | **Question:** rule out Gemini free tier? |
| G21 | Copyright | `covers_preview/daily-finds.jpg` is committed and may be a Pinterest image. | Fine while private; replace before making the repo public. |
| G22 | Unknown | Whether Reddit blocks GitHub runner IPs has not been checked in run logs. | Check `r/<sub>:` lines in the next cloud run log. |
| G23 | Product | Roadmap is empty. | **Question:** what is next? |
| G24 | Ops | No schedule for rotating API keys or the Spotify secret. | **Question:** who rotates and when? |
| G25 | Makeover default | Code default makes owned old playlists private; removal needs `--archive-old`. The owner prefers removal (all 18 entries in `cleanup_log.json` are unfollows). | **Question:** make `--archive-old` the default? |
| G26 | Nightly sort | Liked songs left `unsure` are never retried: `last_liked_at` moves past them. | Keep unsure liked songs in `sort_state.json` and retry, or add them to the inbox. |
| G28 | Nightly sort | `GENRE_RULES` hard-codes master names and genre meanings in Python; it can drift from `makeover_config.json`. | Move the rules into `makeover_config.json` (for example a `rules` field per master). |
| G29 | Nightly sort | Masters are matched by name among all library playlists, without an owner check. | Filter by owner, as `get_inbox()` does. |
| G31 | Performance | Daily finds now reads all of Liked Songs and every followed playlist each run. Large libraries add many API calls. | Watch run time against the 45-minute timeout. |

## Fixed after the first draft (2026-11-06)

| # | Fix |
|---|---|
| G4 | `load_env()` now treats `KEY=   # comment` as empty. |
| G11 | The prompt no longer hard-codes 50k; it tells the model to trust the MAINSTREAM flag (built from `max_listeners_south_asian`). |
| G14 | Notification now says "released in the last `fresh_days` days". |
| G27 | Nightly sort exits 0 once its changes are written; an AI error is a warning. |
| G30 | `sort_min_confidence` (0.6) is now in `DEFAULTS`. |
| G8 | Windows task disabled after the first good cloud run; the cloud job is the only scheduler. |
| G9 | All changes committed and pushed; tagged `v0.1.0`. |

## Code vs. old README / docstrings / brief

| # | Source says | Code does |
|---|---|---|
| D1 | Old README: merges into "6–8" master playlists. | `makeover_config.json` defines 10 masters. |
| D2 | Old README: documents only the makeover and its 5 scopes. | `daily_finds.py` adds 4 scopes (`user-top-read`, `user-read-recently-played`, `user-read-currently-playing`, `user-library-read`). |
| D3 | Old README config example has no `unfollow_playlist_ids`. | `load_config()` supports it. |
| D4 | `daily_finds.py` docstring, step 4: "Claude reads the candidates...". | `auto` prefers Groq, then Gemini, then Claude, then the heuristic. |
| D5 | `daily_finds.py` docstring, step 3: drops mainstream "artists you don't follow". | It drops mainstream artists who are not in your own playlists. Spotify follows are not read. |
| D6 | `daily_finds.py` docstring, step 2: lists similar artists, new releases, subreddits. | Also Last.fm tag discovery and deep cuts. |
| D7 | `.env.example`: "or install Ollama = local & free". | Ollama is used only with `ranker: "ollama"`; `auto` never selects it. |
| D8 | `DEFAULTS` in code: `size` 25, other description. | `finds_config.json` sets `size` 50 and its own description. The 50-song playlist comes from the config file. |
| D9 | Workflow comment: permission is "to save finds_history.json back". | It also commits `finds_log/*.json`. |
| D12 | Brief: daily finds filters songs "already known" from your playlists. | Current code also filters songs in Liked Songs and in followed playlists. |
| D10 | Brief: the makeover "removes (unfollows) old playlists". | Default is "make owned playlists private"; unfollow needs `--archive-old`. Followed playlists are always unfollowed. |
