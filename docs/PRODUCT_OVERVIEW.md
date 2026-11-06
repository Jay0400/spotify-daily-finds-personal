# Product overview

A one-page summary for people who do not read code.

## The problem

Spotify's own suggestions lean toward songs and artists that are already popular. Listeners who want brand-new releases and small artists have to dig through blogs, forums and charts by hand. Libraries also get messy: dozens of half-used playlists, and new songs that never get filed anywhere.

Spotify does not let small, personal apps use its recommendation or popularity data. So a personal tool has to find music some other way.

## What it is

A set of three small programs that each person runs against their own Spotify account, usually on a free GitHub schedule so their computer can be off.

| Capability | In one line |
|---|---|
| Daily finds | Every morning, refills one playlist with fresh or little-known songs you don't own yet, each with a short reason. |
| Nightly sort | Every night, puts songs you liked (or dropped into an "inbox" playlist) into the right genre playlist. |
| Library makeover | Once, merges many old playlists into a few genre playlists and tidies the rest away (nothing is deleted). |
| Phone notifications | Optional message when the playlist is ready, when songs were sorted, or when a run failed. |
| Free by default | Uses free data sources and free AI tiers; works without any AI at all. |

## Who it is for

| Persona | Need | How they use it |
|---|---|---|
| The digger | Wants new music before it is popular | Daily finds only; tunes how "niche" picks should be |
| The organiser | Has a messy library and many playlists | Makeover once, then nightly sort |
| The tinkerer (developer) | Wants to adapt the rules or add sources | Own copy of the code; changes settings or code |

Everyone needs a free Spotify developer account and about 30 to 45 minutes for setup. Some comfort with a terminal is required.

## How it works

```mermaid
flowchart LR
  U(["You"]) -->|listen, like, add to inbox| SP["Spotify"]
  GH["GitHub schedule<br/>(free)"] --> APP["spotify-daily-finds<br/>(your own copy)"]
  U -->|one-time setup, makeover| APP
  APP <-->|read library, write playlists| SP
  APP -->|similar artists, listener counts| LF["Last.fm"]
  APP -->|new song posts| RD["Reddit"]
  APP -->|rank picks, sort songs| AI["AI service (optional)"]
  APP -->|"ready" / "failed"| PH["Your phone (ntfy, optional)"]
```

Songs are found through Last.fm (similar artists, genre tags, listener counts), Spotify search (new releases) and music subreddits (new posts). An AI model, if set up, picks the day's mix from that list. If not, a simple score does.

## What it does not do (non-goals)

- It is not a service. There is no website, no shared server and no account to sign up for. Each person runs their own copy.
- It does not train AI models on Spotify data.
- It never deletes playlists and never changes Liked Songs, Blends or collaborative playlists.
- It does not play music or manage devices.
- It does not support other streaming services.
- It does not guarantee taste quality: picks depend on Last.fm and Reddit data.

## Status

| Item | Value |
|---|---|
| Version | 0.2.0 (see [CHANGELOG.md](../CHANGELOG.md)) |
| Maturity | Small personal tool with one maintainer. Automated tests and checks run on every change. |
| Maintainer | [Jay0400](https://github.com/Jay0400) |
| License | MIT |
| Known limitations | [GAPS.md](GAPS.md) |

## Roadmap

Not committed. Placeholders for discussion in issues.

| Theme | Idea | Status |
|---|---|---|
| Reliability | Keep the Spotify login fresh in the cloud without manual steps | Proposed |
| Reliability | Makeover creates its own folders | Proposed |
| Sorting | Retry songs the nightly sort was unsure about | Proposed |
| Daily finds | Restore an earlier day's playlist | Proposed |
| Setup | Fewer manual setup steps | Idea |
| _(open)_ | _(your idea)_ | _(open an issue)_ |
