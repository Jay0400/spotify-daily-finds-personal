import sys

from dailyfinds import makeover


class FakeSpotify:
    def me(self):
        return {"id": "u", "display_name": "u"}

    def current_user_playlists(self, limit, offset):
        pl = {"id": "p1", "name": "mix", "owner": {"id": "u"}, "tracks": {"total": 1}}
        return {"items": [pl], "next": None, "total": 1}

    def playlist_items(self, pid, limit, offset, additional_types):
        track = {"uri": "spotify:track:1", "name": "S", "artists": [{"name": "A"}]}
        return {"items": [{"track": track}], "next": None}


def test_audit_on_a_fresh_copy_creates_state_folders(tmp_path, monkeypatch):
    backups, covers = tmp_path / "state" / "backups", tmp_path / "state" / "covers"
    monkeypatch.setattr(makeover, "BACKUPS", backups)
    monkeypatch.setattr(makeover, "COVERS_DIR", covers)
    monkeypatch.setattr(makeover, "AUDIT_PATH", backups / "my_library_audit.json")
    monkeypatch.setattr(makeover, "TRACKS_PATH", backups / "my_library_tracks.json")
    monkeypatch.setattr(makeover, "get_spotify", lambda: FakeSpotify())
    monkeypatch.setattr(sys, "argv", ["spotify-makeover", "--audit"])
    assert makeover.main() == 0
    assert (backups / "my_library_audit.json").exists() and covers.is_dir()


def test_slugify():
    assert makeover.slugify("✧ late night drives ✧") == "late-night-drives"
    assert makeover.slugify("☾ ⋆") == "master"
