# Known gaps

Limitations of the code and workflows as of v0.2.0. Pull requests for any of these are welcome; see [CONTRIBUTING.md](../CONTRIBUTING.md).

Fixed in 0.2.0 and removed from this list: no tests or linter, unpinned dependencies, no license, configuration hard-coded in the scripts (inbox name, tag lists, regexes, URLs, timeouts, cache lifetimes), the `main`-only branch name in the workflows, two different Spotify scope sets, and the missing `SPOTIPY_*` check in daily finds. Also fixed after the first 0.2.0 draft: the makeover creates `state/backups/` and `state/covers/` itself (was G1), its messages name the new paths (G2), a regular `pip install .` works when run from the repo folder (G10), `runs_kept: 0` keeps one run instead of all (G15), and a 429 from Spotify never makes the HTTP layer sleep for its Retry-After (urllib3 honored it even outside `status_forcelist`; Spotify has sent 12-24 hour waits).

## Makeover

| # | Gap | Suggested action |
|---|---|---|
| G3 | `--execute --covers-only --dry-run` is not a dry run: covers are searched and the upload prompt appears. | Reject the combination or honour `--dry-run`. |
| G4 | Blends are detected by the word "blend" in the name or description. A renamed Blend is not protected. | Detect Blends by owner or another signal if the API allows it. |
| G5 | Masters are always set to public. | Add a per-master `public` option. |
| G6 | Cover image search may return copyrighted images. | Keep the review step; document supplying your own images. |
| G7 | No tests for the makeover (routing, cleanup rules, covers). | Add unit tests for `route_tracks` and `cleanup_old` with a fake Spotify client. |

## Configuration and packaging

| # | Gap | Suggested action |
|---|---|---|
| G8 | No schema check for settings. A misspelled key in `configs/settings.yaml` is ignored without a warning, and a wrong type fails late. | Validate the merged settings against the keys in `base.yaml` and warn on unknown keys. |
| G9 | `DAILYFINDS_SETTINGS` pointing at a missing file silently falls back to `base.yaml` only. | Fail (or warn) when the variable is set but the file does not exist. Tests rely on the current behaviour, so give them an explicit switch. |
| G11 | `pyproject.toml` dependencies have lower bounds only (for example `ddgs>=9`, `anthropic>=2.5`). `pip install -e .` without `--no-deps` can pull newer, untested versions. Exact pins exist only in `requirements*.txt`. | Keep installing with `--no-deps`, or add upper bounds. |
| G12 | `Pillow` is needed by every job (`spotify.py` imports it for covers), and `ddgs` is a hard dependency though only the makeover uses it. | Import Pillow lazily in `to_cover_jpeg`; make `ddgs` an optional extra. |
| G13 | `llm.auto_order` cannot include a provider without a key (Ollama): `auto` skips it. | Treat an empty `key_env` as "always available" in `auto`, or document it (done in CONFIGURATION). |
| G14 | `finds.history_days` above `finds.recommended_days_kept` has no effect. | Prune at `max(recommended_days_kept, history_days)`. |

## Auth and CI

| # | Gap | Suggested action |
|---|---|---|
| G16 | spotipy writes a refreshed token to `.spotify_token_cache`, but the workflow deletes the file and never updates the `SPOTIFY_TOKEN_CACHE` secret. If Spotify rotates and invalidates the refresh token, the next run fails until you run `scripts/push-spotify-token.sh` by hand. | Persist the token from the workflow (for example with `gh secret set` and a fine-grained token), or document a refresh routine. |
| G17 | The workflows pass only `GROQ_API_KEY` as a ranker key. Gemini and Claude need a workflow edit. Ollama cannot run in CI. | Pass `GEMINI_API_KEY` and `ANTHROPIC_API_KEY` too. |
| G18 | A dry run in CI still commits `state/logs/<date>.json`. | Skip the commit on dry runs. |
| G19 | `state/logs/` is git-ignored, but the workflow force-adds `state/logs/*.json`. The folder is never pruned. | Decide whether logs belong in git; prune old files. |
| G20 | A manual workflow run started on a feature branch commits state to that branch (`github.ref_name`). | Only commit state when `github.ref_name` is the default branch. |
| G21 | Branch protection that requires pull requests on the default branch blocks the bots' state pushes (`GITHUB_TOKEN`). The upstream repo can protect `main` because its jobs are off; a personal copy that runs the jobs cannot use the same rule. | Store state on a separate unprotected branch, or use a ruleset with a bypass for a dedicated bot token. |
| G22 | Actions are pinned to major tags (`actions/checkout@v4`, `actions/setup-python@v5`, `actions/cache@v4`, `gitleaks/gitleaks-action@v2`), not commit SHAs. | Pin to SHAs; let Dependabot update them. |
| G23 | `gitleaks/gitleaks-action@v2` may need a `GITLEAKS_LICENSE` secret when the repo is owned by an organization. Not tested here. | Check the action's README; for org-owned copies add the license or run the gitleaks binary directly. |
| G24 | The failure-alert step posts to `https://ntfy.sh/` directly, so a changed `endpoints.ntfy` (self-hosted ntfy) is not used for alerts. | Read the URL from a repository variable. |
| G25 | Whether Reddit blocks GitHub-hosted runner IP ranges has not been measured. | Check `r/<sub>:` lines in cloud logs; consider making Reddit optional per environment. |

## Daily finds logic

| # | Gap | Suggested action |
|---|---|---|
| G26 | Diversity caps are soft. The second `diversify()` pass ignores `per_genre_cap` and `max_mainstream_picks` when the list is short. | Make the loose pass optional. |
| G27 | Reads all of Liked Songs and every playlist on every run. Large libraries mean many API calls and longer runs (CI timeout 45 minutes). | Cache library contents between runs. |
| G28 | Some behaviour is still fixed in code: the 2-songs-per-artist cap, heuristic and taste weights, the Claude pool size (160), discovery breadth (tags per seed, pages per tag), and the prompts (which mention South Asian audiences and Bollywood). | Move the numbers to `configs/base.yaml`; make the prompt's regional note depend on `discovery.south_asian_tags`. |
| G29 | No way to restore an earlier day's playlist. | Add a `--restore <date>` option that reads `state/logs/<date>.json`. |
| G30 | The Claude ranker uses a beta Messages API call (`client.beta.messages.create` with a beta flag). Beta features can change. | Keep `anthropic` pinned and watch for API changes. |
| G31 | Unit tests cover pure functions (filter, diversify, ranking fallback, prompts). `read_taste`, `gather_candidates`, `write_playlist` and `main()` have no tests. | Add tests with a fake Spotify client and fake Last.fm/Reddit responses. |

## Nightly sort

| # | Gap | Suggested action |
|---|---|---|
| G32 | Liked songs marked `unsure` are never retried: `last_liked_at` moves past them. | Keep unsure liked songs in `state/sort_state.json` and retry, or add them to the inbox. |
| G33 | Masters are matched by name among all playlists in the library, with no owner check. A followed playlist with the same name could be picked. | Filter by owner, as `get_inbox()` does. |
| G34 | `finds.ranker: claude` means no AI sorting. | Add a Claude path to `ai_sort()`. |
