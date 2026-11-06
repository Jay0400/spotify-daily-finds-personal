import pytest
import spotipy

from dailyfinds import spotify
from dailyfinds.cache import Cache


@pytest.fixture(autouse=True)
def reset_state(monkeypatch, tmp_path):
    monkeypatch.setitem(spotify.SPOTIFY, "cache", Cache(tmp_path / "cache.json"))
    monkeypatch.setitem(spotify.SPOTIFY, "limited", False)
    monkeypatch.setitem(spotify.SPOTIFY, "calls", 0)
    monkeypatch.setattr(spotify.time, "sleep", lambda s: None)


def rate_limited(wait):
    return spotipy.SpotifyException(429, -1, "rate limited", headers={"Retry-After": str(wait)})


def test_sp_cached_returns_cached_value_without_calling():
    spotify.sp_cached("k", 1, lambda: {"v": 1})
    calls = []
    assert spotify.sp_cached("k", 1, lambda: calls.append(1) or {"v": 2}) == {"v": 1}
    assert calls == []


def test_short_retry_after_waits_and_retries():
    attempts = []

    def fn():
        attempts.append(1)
        if len(attempts) == 1:
            raise rate_limited(5)
        return {"ok": True}

    assert spotify.sp_cached("k2", 1, fn) == {"ok": True}
    assert len(attempts) == 2 and not spotify.SPOTIFY["limited"]


def test_long_retry_after_stops_all_further_calls():
    def fn():
        raise rate_limited(84762)  # ~23.5 hours, seen in production

    with pytest.raises(spotify.RateLimited):
        spotify.sp_cached("k3", 1, fn)
    assert spotify.SPOTIFY["limited"]
    with pytest.raises(spotify.RateLimited):  # no request is even attempted now
        spotify.sp_cached("k4", 1, lambda: pytest.fail("should not be called"))


def test_other_spotify_errors_are_raised():
    def fn():
        raise spotipy.SpotifyException(404, -1, "not found")

    with pytest.raises(spotipy.SpotifyException):
        spotify.sp_cached("k5", 1, fn)


def test_item_helpers():
    track = {
        "uri": "spotify:track:1",
        "name": "Song",
        "artists": [{"name": "A"}, {"name": "B"}],
        "album": {"release_date": "2019-04-01"},
    }
    assert spotify.item_artists(track) == ["A", "B"]
    assert spotify.item_year(track) == 2019
    assert spotify.item_label(track) == "A, B - Song"
    assert spotify.is_local({"uri": "spotify:local:x"})


@pytest.mark.parametrize(
    "pl, protected",
    [
        ({"name": "Jam", "collaborative": True}, True),
        ({"name": "X + Y", "description": "A blend of your music"}, True),
        ({"name": "indie"}, False),
        (None, False),
    ],
)
def test_blends_and_collaborative_playlists_are_protected(pl, protected):
    assert spotify.is_protected(pl) is protected


def test_client_never_sleeps_on_long_retry_after():
    """Regression: urllib3 honored Retry-After on 429 and froze runs for ~12-24 hours."""
    plain = spotipy.Spotify(auth="x", status_forcelist=(500, 502, 503, 504))
    retry = plain._session.get_adapter("https://api.spotify.com").max_retries
    assert retry.is_retry("GET", 429, has_retry_after=True)  # spotipy's own setup would sleep

    fixed = spotify.never_sleep_on_429(spotipy.Spotify(auth="x", status_forcelist=(500, 502, 503, 504)))
    retry = fixed._session.get_adapter("https://api.spotify.com").max_retries
    assert not retry.is_retry("GET", 429, has_retry_after=True)
    assert retry.is_retry("GET", 503, has_retry_after=False)  # server errors still retried
