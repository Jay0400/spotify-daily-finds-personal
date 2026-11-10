from collections import Counter
from datetime import date, timedelta

import pytest

from dailyfinds import daily_finds as df
from dailyfinds.util import song_keys


def cand(uri, artist, name="Song", listeners=1000, tags=(), kind="fresh", cluster="indie", **extra):
    return {
        "uri": uri,
        "name": name,
        "artists": [artist],
        "listeners": listeners,
        "tags": list(tags),
        "kind": kind,
        "cluster": cluster,
        "sim": 1.0,
        "source": "test",
        "release_date": None,
        **extra,
    }


@pytest.fixture
def cfg():
    return df.load_config()


def taste(**over):
    t = {
        "known_uris": set(),
        "known_keys": set(),
        "known_artists": set(),
        "now": None,
        "clusters": {},
        "weights": Counter(),
    }
    t.update(over)
    return t


def test_listener_cap_is_lower_for_south_asian_tags(cfg):
    assert df.listener_cap(cfg, ["hindi", "indie"]) == cfg["max_listeners_south_asian"]
    assert df.listener_cap(cfg, ["shoegaze"]) == cfg["max_artist_listeners"]


def test_filter_drops_songs_already_in_library_by_any_artist(cfg):
    owned = song_keys(["Other", "Artist"], "Song (feat. Z)")  # same song, other credit order
    out = df.filter_candidates([cand("u1", "Artist")], taste(known_keys=owned), {}, cfg)
    assert out == []


def test_filter_drops_recent_recommendations_junk_mainstream_and_film(cfg):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    history = {"recommended": {"u1": yesterday}}
    cands = [
        cand("u1", "A"),  # recommended yesterday
        cand("u2", "B", name="Song (Sped Up)"),  # junk edit
        cand("u3", "C", listeners=5_000_000),  # mainstream, unknown artist
        cand("u4", "D", name='Tum (From "Some Film")'),  # film song, unknown artist
        cand("u5", "E"),  # keeper
        cand("u6", "E", name="Song (feat. F)"),  # duplicate of u5
    ]
    out = df.filter_candidates(cands, taste(), history, cfg)
    assert [c["uri"] for c in out] == ["u5"]


def test_filter_keeps_mainstream_from_artists_you_play(cfg):
    c = cand("u1", "Big", listeners=5_000_000)
    assert df.filter_candidates([c], taste(known_artists={"big"}), {}, cfg) == [c]


def test_diversify_caps_per_artist_genre_and_mainstream(cfg):
    cfg.update(per_genre_cap=2, max_mainstream_picks=1)
    ranked = [cand(f"a{i}", "Same") for i in range(3)]  # 3 by one artist
    ranked += [cand(f"g{i}", f"G{i}", cluster="rock") for i in range(3)]  # 3 in one genre
    ranked += [cand(f"m{i}", f"M{i}", listeners=9_000_000, cluster=f"c{i}") for i in range(2)]
    out = [c["uri"] for c in df.diversify(ranked, 5, cfg)]
    # a2: 3rd song by one artist; g2: 3rd in "rock"; m1: 2nd mainstream song
    assert out == ["a0", "a1", "g0", "g1", "m0"]


def test_diversify_loose_pass_fills_short_list(cfg):
    cfg.update(per_genre_cap=1)
    ranked = [cand(f"u{i}", f"A{i}") for i in range(4)]  # all in one genre
    assert len(df.diversify(ranked, 4, cfg)) == 4


def test_picks_from_ignores_bad_ids_and_trims_reason():
    pool = [cand("u0", "A"), cand("u1", "B")]
    text = '{"picks": [{"id": 1, "reason": "' + "x" * 200 + '"}, {"id": 9, "reason": "?"}, {"id": "z"}]}'
    picks = df.picks_from(pool, text)
    assert [p["uri"] for p in picks] == ["u1"] and len(picks[0]["reason"]) == 120


def test_rank_without_llm_fills_to_size(cfg):
    cfg["size"] = 3
    cands = [cand(f"u{i}", f"A{i}", cluster=f"c{i}") for i in range(5)]
    picks = df.rank(cands, taste(), cfg, "none")
    assert len(picks) == 3 and all(p.get("reason") for p in picks)


def test_rank_falls_back_to_heuristic_when_llm_fails(cfg, monkeypatch):
    cfg["size"] = 2
    monkeypatch.setattr(df, "free_rank", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    picks = df.rank([cand("u0", "A"), cand("u1", "B", cluster="x")], taste(), cfg, "groq")
    assert len(picks) == 2


def test_compact_prompt_states_the_configured_limits(cfg):
    cfg.update(size=10, max_mainstream_picks=4, per_genre_cap=7)
    _, prompt = df.build_prompt(
        [cand("u0", "A")], taste(clusters={"indie": Counter({"A": 3})}), cfg, compact=True
    )
    assert (
        "Pick 10 songs" in prompt and "at most 4 MAINSTREAM" in prompt and "at most 7 per cluster" in prompt
    )


# --- daily rotation, top-ups, once per day ---------------------------------------------


def test_daily_order_is_stable_within_a_day_and_changes_between_days():
    artists = [f"a{i}" for i in range(50)]
    weight = {a: 1.0 for a in artists}
    day = date(2026, 11, 10)
    assert df.daily_order(artists, weight, day) == df.daily_order(artists, weight, day)
    assert (
        df.daily_order(artists, weight, day)[:10]
        != df.daily_order(artists, weight, day + timedelta(days=1))[:10]
    )
    assert sorted(df.daily_order(artists, weight, day)) == sorted(artists)  # nothing lost


def test_daily_order_favours_closer_matches():
    artists = ["close"] + [f"far{i}" for i in range(20)]
    weight = {"close": 50.0, **{f"far{i}": 0.5 for i in range(20)}}
    firsts = sum(
        df.daily_order(artists, weight, date(2026, 1, 1) + timedelta(days=n))[0] == "close" for n in range(60)
    )
    assert firsts > 40  # usually first, but not always


class FakeDiscovery:
    def __init__(self, spare, per_round):
        self.spare, self.per_round, self.lfm, self.rounds, self.cands = spare, per_round, object(), 0, []

    def deep_cuts(self, batch):
        self.rounds += 1
        new = [
            cand(f"r{self.rounds}-{i}", f"R{self.rounds}{i}", cluster=f"c{i}") for i in range(self.per_round)
        ]
        self.cands += new
        return len(new)

    def candidates(self):
        return self.cands


def test_top_up_digs_deeper_until_the_playlist_can_be_filled(cfg):
    cfg.update(size=10, deep_cut_artists=5, top_up_rounds=5)
    d = FakeDiscovery(spare=[f"s{i}" for i in range(100)], per_round=4)
    left = df.top_up(d, taste(), {}, cfg, [])
    assert len(left) >= 10 and d.rounds == 3  # 4 + 4 + 4, then stop
    assert len(d.spare) == 100 - 3 * 5


def test_top_up_stops_when_enough_or_out_of_artists(cfg):
    cfg.update(size=3, deep_cut_artists=5, top_up_rounds=5)
    full = [cand(f"u{i}", f"A{i}") for i in range(3)]
    d = FakeDiscovery(spare=["x"], per_round=1)
    assert df.top_up(d, taste(), {}, cfg, full) == full and d.rounds == 0
    d = FakeDiscovery(spare=[], per_round=1)
    assert df.top_up(d, taste(), {}, cfg, []) == [] and d.rounds == 0


def test_once_per_day_exits_before_touching_spotify(monkeypatch, tmp_path):
    hist = tmp_path / "finds_history.json"
    hist.write_text('{"runs": [{"date": "%s", "picks": {}}]}' % df.today().isoformat(), encoding="utf-8")
    monkeypatch.setattr(df, "path", lambda name: hist if name == "history" else tmp_path / name)
    monkeypatch.setattr(df, "get_spotify", lambda: pytest.fail("should not log in"))
    monkeypatch.setattr(df, "load_env", lambda: None)  # never read the real .env in tests
    monkeypatch.setattr(df.sys, "argv", ["daily-finds", "--once-per-day"])
    assert df.main() == 0
