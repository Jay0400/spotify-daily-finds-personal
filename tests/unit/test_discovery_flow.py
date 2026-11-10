"""End-to-end discovery with fake Spotify, Last.fm and Reddit: no network."""

from collections import Counter
from datetime import timedelta

from dailyfinds import daily_finds as df


class FakeLastFM:
    def similar(self, artist, limit):
        return [(f"{artist}-sim{i}", 0.5) for i in range(5)]

    def info(self, artist):
        return {"listeners": 5000, "tags": ["dream pop", "indie"]}

    def tag_artists(self, tag, page=1, limit=50):
        return [f"{tag}-p{page}-{i}" for i in range(20)]

    def top_tracks(self, artist, limit=4):
        return [f"{artist} song {i}" for i in range(limit)]


class FakeSpotify:
    def __init__(self, day):
        self.release = (day - timedelta(days=2)).isoformat()

    def search(self, q, type, limit):
        if type == "album":
            artist = q.split('"')[1]
            return {
                "albums": {
                    "items": [
                        {
                            "id": f"al-{artist}",
                            "name": "EP",
                            "release_date": self.release,
                            "release_date_precision": "day",
                            "album_type": "single",
                            "artists": [{"name": artist}],
                        }
                    ]
                }
            }
        title, artist = q.split('"')[1], q.split('"')[3]
        return {
            "tracks": {
                "items": [
                    {
                        "uri": f"spotify:track:{artist}:{title}",
                        "name": title,
                        "artists": [{"name": artist}],
                        "album": {"release_date": "2020-01-01"},
                    }
                ]
            }
        }

    def album_tracks(self, album_id, limit):
        return {
            "items": [
                {"uri": f"spotify:track:{album_id}:1", "name": "Single", "artists": [{"name": album_id[3:]}]}
            ]
        }


def test_full_discovery_fills_the_playlist_and_rotates(monkeypatch, tmp_path):
    monkeypatch.setattr(df, "subreddit_posts", lambda sub: [])
    monkeypatch.setattr(df.time, "sleep", lambda s: None)
    monkeypatch.setitem(df.SPOTIFY, "cache", None)
    monkeypatch.setitem(df.SPOTIFY, "limited", False)
    cfg = df.load_config()
    cfg.update(
        size=50,
        seed_artists=5,
        deep_cut_artists=10,
        fresh_check_artists=20,
        niche_pool_size=100,
        subreddits=["x"],
    )
    taste = {
        "weights": Counter({f"Seed{i}": 10 - i for i in range(5)}),
        "clusters": {"indie": Counter({"Seed0": 3})},
        "artist_cluster": {"Seed0": "indie"},
        "known_artists": {"seed0", "seed1", "seed2", "seed3", "seed4"},
        "known_uris": set(),
        "known_keys": set(),
        "now": None,
    }

    d = df.gather_candidates(FakeSpotify(df.today()), FakeLastFM(), taste, cfg)
    left = df.filter_candidates(d.candidates(), taste, {}, cfg)
    first_round = len(left)
    left = df.top_up(d, taste, {}, cfg, left)
    assert first_round < 50 <= df.usable(left)  # top-ups filled the gap
    picks = df.rank(left, taste, cfg, "none")
    assert len(picks) == 50

    # tomorrow, with today's picks in the history, there are still 50 new songs
    history = {"recommended": {c["uri"]: df.today().isoformat() for c in picks}}
    monkeypatch.setattr(df, "today", lambda: d.day + timedelta(days=1))
    d2 = df.gather_candidates(FakeSpotify(d.day + timedelta(days=1)), FakeLastFM(), taste, cfg)
    left2 = df.top_up(d2, taste, history, cfg, df.filter_candidates(d2.candidates(), taste, history, cfg))
    assert df.usable(left2) >= 50
    assert not {c["uri"] for c in left2} & set(history["recommended"])
