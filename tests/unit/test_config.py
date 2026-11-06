import os

import pytest

from dailyfinds import config


def test_base_settings_load_without_user_overlay():
    s = config.settings()
    assert s["finds"]["size"] == 25
    assert set(s["llm"]["providers"]) == {"groq", "gemini", "ollama"}
    assert config.path("history").as_posix().endswith("state/finds_history.json")


def test_deep_merge_overrides_nested_keys_only():
    base = {"finds": {"size": 25, "fresh_days": 21}, "sort": {"min_confidence": 0.6}}
    merged = config.deep_merge(base, {"finds": {"size": 50}})
    assert merged == {"finds": {"size": 50, "fresh_days": 21}, "sort": {"min_confidence": 0.6}}
    assert base["finds"]["size"] == 25  # input not mutated


def test_deep_merge_replaces_lists():
    assert config.deep_merge({"a": [1, 2]}, {"a": [3]}) == {"a": [3]}


@pytest.mark.parametrize(
    "line, expected",
    [
        ("A=plain", "plain"),
        ('B="quoted # not a comment"', "quoted # not a comment"),
        ("C=value  # trailing comment", "value"),
        ("D=   # only a comment", ""),
        ("export E=exported", "exported"),
    ],
)
def test_load_env_parsing(tmp_path, monkeypatch, line, expected):
    key = line.removeprefix("export ").split("=", 1)[0]
    monkeypatch.delenv(key, raising=False)
    env = tmp_path / ".env"
    env.write_text(f"# comment line\n\n{line}\n", encoding="utf-8")
    config.load_env(env)
    assert os.environ[key] == expected


def test_load_env_does_not_override_existing(tmp_path, monkeypatch):
    monkeypatch.setenv("KEEP", "from-shell")
    env = tmp_path / ".env"
    env.write_text("KEEP=from-file\n", encoding="utf-8")
    config.load_env(env)
    assert os.environ["KEEP"] == "from-shell"


def _write(tmp_path, text):
    f = tmp_path / "genres.yaml"
    f.write_text(text, encoding="utf-8")
    return f


def test_load_genres_example_is_valid():
    cfg = config.load_genres(config.CONFIG_DIR / "genres.example.yaml")
    assert [m["name"] for m in cfg["masters"]] == ["indie", "hip hop", "electronic", "throwbacks"]
    assert cfg["artist_routes"] == {} and cfg["track_routes"] == {}  # "_example" keys ignored
    assert cfg["genre_rules"].count("\n") == 2


def test_load_genres_rejects_duplicate_names(tmp_path):
    f = _write(tmp_path, "masters:\n- {name: a, description: x}\n- {name: a, description: y}\n")
    with pytest.raises(SystemExit, match="duplicate master name"):
        config.load_genres(f)


def test_load_genres_rejects_route_to_unknown_master(tmp_path):
    f = _write(tmp_path, "masters:\n- {name: a, description: x}\nartist_routes: {Someone: b}\n")
    with pytest.raises(SystemExit, match="unknown master"):
        config.load_genres(f)


def test_load_genres_rejects_shared_source_playlist(tmp_path):
    f = _write(
        tmp_path,
        "masters:\n- {name: a, description: x, source_playlist_ids: [p1]}\n"
        "- {name: b, description: y, source_playlist_ids: [p1]}\n",
    )
    with pytest.raises(SystemExit, match="source of both"):
        config.load_genres(f)


def test_load_genres_reads_json_too(tmp_path):
    f = tmp_path / "genres.json"
    f.write_text('{"masters": [{"name": "a", "description": "x"}], "genre_rules": ["- a is x"]}')
    cfg = config.load_genres(f)
    assert cfg["masters"][0]["source_playlist_ids"] == []
    assert cfg["genre_rules"] == "- a is x"
