# Product overview: spotify-daily-finds

Personal Spotify library makeover plus a daily, non-mainstream discovery playlist that refreshes itself every morning.

## What it is and the problem it solves

Over the years a Spotify library fills up with dozens of half-used playlists, and the music you hear most comes from the same big artists. This project does two things. First, a one-time cleanup tool sorts every song into 10 tidy genre playlists with matching cover art, and removes the clutter. Second, a daily job builds one playlist of 50 new or little-known songs that fit your taste, so you hear music you would not find on your own.

## Who it is for

| Persona | Goal | How they use it |
|---|---|---|
| The owner (a listener) | A tidy library and new, non-mainstream music every morning | Opens the `⋆˚ daily finds ✧` playlist each day. Gets a phone notification when it is ready. |
| A developer forking it | The same setup for their own Spotify account | Creates their own Spotify app and API keys, edits two JSON config files, turns on the GitHub Actions schedule. |
| A maintainer | Keep the daily job healthy | Reads run logs and failure alerts, refreshes the Spotify login secret when needed. |

## What it can do

| Capability | One line |
|---|---|
| Library audit | Lists every playlist with track counts, top artists and sample songs, without changing anything. |
| Merge into master playlists | Moves songs from old playlists into 10 genre playlists, with no duplicates. |
| Song-level routing | Sends a song to a genre by its artist or by the exact track, overriding the playlist it came from. |
| Safe cleanup | Makes old playlists private, or removes them from your library. Blends and collaborative playlists are never touched. |
| Cover art | Finds Pinterest-style images, crops them to Spotify's size limits, and uploads them after you approve. |
| Taste reading | Learns your taste from top artists, recent plays, what is playing now, and your own playlists. |
| Discovery | Finds candidates from Last.fm (similar artists and genre tags), new releases on Spotify, and music subreddits. |
| Mainstream filter | Drops big artists you do not already play, with a lower bar for South Asian artists. |
| AI ranking | A free AI model (Groq, Gemini or a local Ollama model) or Claude picks the day's 50 songs and writes a short reason for each. |
| Fallback ranking | If no AI is set up or it fails, a simple score picks the songs instead. |
| No repeats | Skips songs recommended in the last 45 days. |
| Learns from you | Songs you saved from yesterday's list make their artists count more next time. |
| Skips what you have | Never suggests songs already in your playlists (owned or followed) or in Liked Songs. |
| Nightly sorting (new) | Every night at 23:30 IST, files newly liked songs and songs you drop in the `⋆ inbox ✉` playlist into the right genre playlist, by your rules, by artist, or by AI. |
| Runs itself | Daily finds runs every day at 08:00 IST on GitHub Actions. A Windows scheduled task is an optional backup. |
| Phone alerts | Sends "ready" or "failed" notifications through ntfy. |

## What it does NOT do

- It never deletes songs, and never changes Liked Songs (it only reads them).
- It never changes Blends or collaborative playlists.
- It does not use Spotify's own recommendations (those features are closed to new developer apps).
- It does not analyse audio. It works only from names, tags, listener counts and release dates.
- It does not save songs or follow artists for you.
- It has no web or mobile interface. It is a set of command-line scripts.
- It serves one Spotify account per setup.
- It does not keep old versions of the daily playlist. Each run replaces the songs.
- It does not train any AI model.

## How it fits together

```mermaid
flowchart TB
  GHA["GitHub Actions<br/>every day 08:00 IST"] --> DF["Daily finds job"]
  DF -->|"reads taste, writes playlist"| SP["Spotify"]
  DF -->|"similar artists, genre tags,<br/>listener counts"| LFM["Last.fm"]
  DF -->|"new song posts"| RD["Reddit RSS"]
  DF -->|"candidate list"| LLM["AI ranker<br/>Groq / Gemini / Ollama / Claude"]
  LLM -->|"50 picks + reasons"| DF
  DF -->|"ready / failed"| NT["ntfy app on phone"]
  MK["Makeover tool<br/>run once by hand"] -->|"merge, clean up, covers"| SP
  GHA2["GitHub Actions<br/>every night 23:30 IST"] --> NS["Nightly sort job"]
  NS -->|"reads likes + inbox,<br/>adds to genre playlists"| SP
  NS -->|"unclear songs"| LLM
  NS -->|"sorted N songs"| NT
```

## Status

| Item | Value |
|---|---|
| Version | 0.1.0 (2026-11-06) |
| Stage | Personal project, in daily use |
| Repo | Private: `Jay0400/spotify-daily-finds-personal` |
| Run location | GitHub Actions (primary); Windows Task Scheduler (optional fallback for daily finds) |
| Nightly sort | New; not yet committed on 2026-11-06 |

## Roadmap

Placeholders. Nothing below is committed.

| Item | Status |
|---|---|
| _TBD_ | Not started |
| _TBD_ | Not started |
| _TBD_ | Not started |

## Gaps & questions

Product-level items. Full list: [GAPS.md](GAPS.md).

1. No license is chosen, so others cannot legally reuse the project yet.
2. The cloud run cannot use Gemini or Claude without a workflow change; it uses Groq or the simple score.
3. The daily playlist cannot be rolled back to an earlier day automatically.
4. Song titles and your playlist names are sent to the AI provider. Check that provider's data-use terms (Gemini's free tier may use inputs for training).
5. The daily playlist is public by default, so anyone can see your daily picks.
6. Roadmap is not defined.
7. Nightly sort: a liked song the AI is unsure about is not tried again on later nights; you must file it by hand.
