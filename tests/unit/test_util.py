from datetime import date

import pytest

from dailyfinds.util import chunks, norm, parse_date, song_key, song_keys


def test_norm_casefolds_and_strips_punctuation():
    assert norm("  The-Band!! ") == "the band"


@pytest.mark.parametrize(
    "title",
    ["Song", "Song (feat. Someone)", "Song [prod. X]", 'Song - From "Film"', "Song - Remastered 2011"],
)
def test_song_key_ignores_features_and_suffixes(title):
    assert song_key("Artist", title) == "artist|song"


def test_song_keys_match_regardless_of_artist_order():
    assert song_keys(["A", "B"], "Song") & song_keys(["B", "C"], "Song")
    assert not song_keys(["A"], "Song") & song_keys(["B"], "Song")


@pytest.mark.parametrize(
    "s, expected",
    [
        ("2026-11-06", date(2026, 11, 6)),
        ("2026-11", date(2026, 11, 1)),
        ("2026", date(2026, 1, 1)),
        ("", None),
        (None, None),
        ("garbage", None),
    ],
)
def test_parse_date(s, expected):
    assert parse_date(s) == expected


def test_chunks():
    assert list(chunks(list(range(5)), 2)) == [[0, 1], [2, 3], [4]]
