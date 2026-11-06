from collections import Counter

from dailyfinds import nightly_sort as ns


def song(uri, *artists, name="Song"):
    return {
        "uri": uri,
        "name": name,
        "artists": [{"name": a} for a in artists],
        "album": {"release_date": "2024"},
    }


def mcfg(track_routes=None, artist_routes=None, rules=""):
    return {
        "cfg": {
            "track_routes": track_routes or {},
            "artist_routes": artist_routes or {},
            "genre_rules": rules,
        },
        "playlists": {"indie": {"id": "p1"}, "hip hop": {"id": "p2"}},
        "descriptions": {"indie": "indie stuff", "hip hop": "rap"},
    }


def test_rule_order_track_then_artist_then_learned():
    m = mcfg(track_routes={"t1": "hip hop"}, artist_routes={"Artist": "indie"})
    learned = {"artist": "hip hop", "other": "indie"}
    assert ns.rule_match(song("t1", "Artist"), m, learned)[0] == "hip hop"  # track rule wins
    assert ns.rule_match(song("t2", "artist"), m, learned)[0] == "indie"  # artist rule, any case
    assert ns.rule_match(song("t3", "Other"), m, learned)[0] == "indie"  # learned
    assert ns.rule_match(song("t4", "Nobody"), m, learned)[0] is None


def test_artist_match_needs_a_clear_majority():
    counts = {"indie": Counter({"a": 5}), "hip hop": Counter({"a": 1, "b": 3})}
    assert ns.artist_match(song("t", "A"), counts)[0] == "indie"
    split = {"indie": Counter({"b": 3}), "hip hop": Counter({"b": 2})}
    assert ns.artist_match(song("t", "B"), split)[0] is None  # split: let the AI decide
    assert ns.artist_match(song("t", "Unknown"), counts)[0] is None


def test_ai_sort_uses_rules_and_confidence_threshold(monkeypatch):
    seen = {}

    def fake_chat(provider, model, system, prompt, **kw):
        seen["prompt"] = prompt
        return (
            '{"songs": [{"id": 0, "playlist": "indie", "confidence": 0.9, "why": "fits"},'
            '{"id": 1, "playlist": "indie", "confidence": 0.3},'
            '{"id": 2, "playlist": "not a playlist", "confidence": 1}]}'
        )

    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setattr(ns, "chat", fake_chat)
    songs = [song("a", "A"), song("b", "B"), song("c", "C")]
    out = ns.ai_sort(songs, mcfg(rules='- "indie" is non-film music'), {}, {"ranker": "auto"}, None)
    assert out == {0: ("indie", "AI: fits")}
    assert 'Rules:\n- "indie" is non-film music' in seen["prompt"]


def test_ai_sort_skips_without_free_provider():
    assert ns.ai_sort([song("a", "A")], mcfg(), {}, {"ranker": "auto"}, None) == {}
