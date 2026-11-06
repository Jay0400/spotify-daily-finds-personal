# 0001. External discovery, free LLM ranker with heuristic fallback, scheduled on GitHub Actions

| Field | Value |
|---|---|
| Status | Accepted |
| Date | 2026-11-06 |
| Deciders | Jay0400 |

File names in this record use the 0.2.0 layout ([ADR 0002](0002-src-layout-yaml-config.md)). The decision itself did not change.

## Context

- Goal: a daily playlist of fresh, non-mainstream songs that fit one listener's taste and are not already in their library.
- Each user runs their own Spotify app in development mode. Such apps cannot use Spotify's recommendations, related artists, audio features or popularity data. So Spotify alone cannot suggest songs or say how big an artist is.
- Running cost should be zero by default.
- The user's computer is not always on when the playlist should refresh.
- Last.fm listener counts are uneven across regions. Some audiences (notably South Asian) are undercounted.

## Decision

1. **Candidates come from outside Spotify's recommender.**
   - Last.fm `artist.getsimilar` for seed artists.
   - Last.fm genre tags of seed artists, then `tag.gettopartists`, because similar-artist data often comes back empty.
   - Spotify search for new releases (within `finds.fresh_days`) by your artists and niche neighbours.
   - Last.fm top tracks of niche artists new to you (deep cuts).
   - Subreddit RSS feeds for new song posts (scene drops).
2. **"Mainstream" is decided by Last.fm listener counts**, with a lower cap when an artist's tags match `discovery.south_asian_tags`.
3. **Ranking:** a free LLM through an OpenAI-compatible endpoint (Groq, Gemini or local Ollama, configured under `llm.providers`), or Claude through the Anthropic SDK. The LLM returns candidate ids and short reasons. If no ranker is set or it fails, a heuristic score is used. Caps per artist, per cluster and for mainstream picks are applied after ranking.
4. **Scheduling:** GitHub Actions cron. The Spotify token is stored as a repository secret. State (`state/finds_history.json`, `state/logs/`) is committed back by the workflow. The API cache (`state/cache.json`) uses `actions/cache`. Workflows are off until the user sets a repository variable. Running the command from a local scheduler stays possible as an alternative.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| Spotify recommendations / related artists | Best data, one API | Not available to development-mode apps |
| Last.fm similar + tags + Reddit (chosen) | Free, works today, finds very new and small artists | Noisy tags; name matching; Reddit rate limits; regional bias in listener counts |
| Heuristic only | No external AI, deterministic | No sense of fit; no per-song reasons |
| Claude only | Strong picks | Paid |
| Free LLM first, heuristic fallback (chosen; Claude optional) | Free; never blocks the run | Free-tier request limits force a compact prompt and a smaller candidate pool |
| Local scheduler only | Simple, no secrets in the cloud | Needs the computer on and logged in |
| GitHub Actions (chosen) | Runs when the computer is off; free; logs and alerts | Token secret must be refreshed by hand; cron may start late; no access to local Ollama |

## Consequences

- Positive: zero cost by default; runs without the user's computer; each pick has a reason; a ranker failure never stops the playlist update.
- Negative: quality depends on Last.fm and Reddit data; the Spotify login in CI can break and needs a manual secret update; two schedulers must not run at once; the Gemini free tier's data use may conflict with Spotify's no-training rule.
- The nightly sort reuses the same free-ranker setup (`llm.py`), Last.fm client (`lastfm.py`) and GitHub Actions pattern (shared concurrency group `spotify-state`). It does not change this decision.
- Follow-up: dependency pinning and unit tests for `filter_candidates`, `diversify` and `picks_from` were done in 0.2.0. Still open: persisting refreshed Spotify tokens from CI. See [GAPS.md](../GAPS.md).

## References

- `src/dailyfinds/daily_finds.py`: `gather_candidates`, `filter_candidates`, `free_rank`, `claude_rank`, `heuristic_score`, `diversify`
- `src/dailyfinds/llm.py`: `pick_ranker`, `chat`
- `configs/base.yaml`: `finds`, `llm`, `discovery`
- `.github/workflows/daily-finds.yml`
- [ARCHITECTURE.md](../ARCHITECTURE.md)
