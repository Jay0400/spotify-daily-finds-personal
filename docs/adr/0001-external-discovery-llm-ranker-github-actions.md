# 0001. External discovery, free LLM ranker with heuristic fallback, scheduled on GitHub Actions

| Field | Value |
|---|---|
| Status | Accepted |
| Date | 2026-11-06 |
| Deciders | Jay0400 |

## Context

- The goal is a daily playlist of fresh and non-mainstream songs that fit the owner's taste.
- The app runs in Spotify development mode. Per the owner, new apps there cannot use recommendations, related artists, audio features, or popularity fields. So Spotify alone cannot suggest songs or say how big an artist is.
- Running cost should be zero.
- The owner's laptop is not always on at 08:00 IST.
- Taste is mixed: Western indie and hip hop plus South Asian (desi hip hop, Hindi, indie). Last.fm undercounts South Asian listeners.

## Decision

1. **Candidates come from outside Spotify's recommender.**
   - Last.fm `artist.getsimilar` for seed artists.
   - Last.fm genre tags of seed artists → `tag.gettopartists`, because similar-artist data has been coming back empty.
   - Spotify search for fresh releases (last `fresh_days`) by your artists and niche neighbours.
   - Last.fm top tracks of niche new-to-you artists (deep cuts).
   - Subreddit RSS feeds for scene drops.
2. **"Mainstream" is decided by Last.fm listener counts**, with a lower cap when an artist's tags look South Asian.
3. **Ranking:** a free LLM through an OpenAI-compatible endpoint (Groq, Gemini, or local Ollama), or Claude through the Anthropic SDK. The LLM returns candidate ids and short reasons. If no ranker is set or it fails, a heuristic score is used. Caps per artist, per cluster and for mainstream picks are applied after ranking.
4. **Scheduling:** GitHub Actions cron at 02:30 UTC. The Spotify token is stored as a repo secret. State (`finds_history.json`, `finds_log/`) is committed back by the bot. The Last.fm cache uses `actions/cache`. A Windows scheduled task stays as an optional, disabled fallback.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| Spotify recommendations / related artists | Best data, one API | Not available to this app |
| Last.fm similar + tags + Reddit (chosen) | Free, works today, finds very new and small artists | Noisy tags; name matching; Reddit rate limits; Last.fm bias against South Asian counts |
| Heuristic only | No external AI, deterministic | No sense of "fit"; no reasons per song |
| Claude only | Best picks | Paid |
| Free LLM first, heuristic fallback (chosen) | Free; never blocks the run | Small request limits (Groq ~8k tokens/minute) force a compact prompt and a smaller candidate pool |
| Windows Task Scheduler only | Simple, no secrets in the cloud | Needs the laptop on and logged in |
| GitHub Actions (chosen) | Runs when the laptop is off; free; logs and alerts | Token secret must be refreshed by hand; cron may run late; no access to local Ollama |

## Consequences

- Positive: zero cost; runs daily without the laptop; each pick has a reason; a ranker failure never stops the playlist update.
- Negative: quality depends on Last.fm and Reddit data; Spotify login in CI can break and needs a manual secret update; two schedulers must not run at once; Gemini's free tier data use may conflict with Spotify's no-training policy.
- Later work reused the same pieces: `nightly_sort.py` uses the free-ranker setup, the Last.fm client and the same GitHub Actions pattern (shared concurrency group `spotify-state`). It does not change this decision.
- Follow-up: pin dependencies; decide whether to persist rotated Spotify refresh tokens from CI; add tests for `filter_candidates`, `diversify` and `picks_from`.

## References

- `daily_finds.py`: `gather_candidates`, `filter_candidates`, `pick_ranker`, `free_rank`, `claude_rank`, `heuristic_score`, `diversify`
- `.github/workflows/daily-finds.yml`
- [ARCHITECTURE.md](../ARCHITECTURE.md)
