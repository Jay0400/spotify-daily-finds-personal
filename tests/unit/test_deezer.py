from dailyfinds import deezer as dz


class FakeCache:
    def __init__(self):
        self.d = {}

    def get(self, k, ttl):
        return self.d.get(k)

    def put(self, k, v):
        self.d[k] = v


def test_picks_the_real_artist_and_ranks_related(monkeypatch):
    replies = {
        "search/artist": {
            "data": [
                {"id": 1, "name": "Drake", "nb_fan": 9},
                {"id": 2, "name": "Drake", "nb_fan": 24_000_000},
                {"id": 3, "name": "Drake Bell", "nb_fan": 50_000_000},
            ]
        },
        "artist/2/related": {"data": [{"name": "Future"}, {"name": "21 Savage"}]},
        "artist/2/top": {"data": [{"title": "One Dance"}, {"title": "Hotline Bling"}]},
    }
    client = dz.Deezer(FakeCache())
    monkeypatch.setattr(client, "_get", lambda path, **p: replies[path])
    assert client.info("drake") == {"listeners": 24_000_000, "tags": []}
    assert client.similar("Drake", 20) == [("Future", 1.0), ("21 Savage", 0.5)]
    assert client.top_tracks("Drake", 1) == ["One Dance"]


def test_unknown_artist_is_empty(monkeypatch):
    client = dz.Deezer(FakeCache())
    monkeypatch.setattr(client, "_get", lambda path, **p: {"data": []})
    assert client.similar("nobody", 5) == [] and client.top_tracks("nobody") == []
    assert client.info("nobody") == {"listeners": None, "tags": []}
