import sqlite3

import pytest

from pro_pog_maker.config import load_config
from pro_pog_maker.core import api, clip_folder


def _gg_database(path, capture_dir):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE moments_settings (id INTEGER PRIMARY KEY, key TEXT, value TEXT)")
        connection.execute("INSERT INTO moments_settings (key, value) VALUES ('captureDir', ?)", (capture_dir,))
    return path


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(clip_folder, "GG_MOMENTS_DATABASE", tmp_path / "missing.db")
    monkeypatch.setattr(clip_folder.Path, "home", lambda: tmp_path / "user")
    return tmp_path


def test_gg_moments_capture_dir_is_found_and_saved(home, monkeypatch):
    clips = home / "StealSeriesGG"
    clips.mkdir()
    monkeypatch.setattr(clip_folder, "GG_MOMENTS_DATABASE", _gg_database(home / "database.db", str(clips)))
    assert api.clips_dir() == {"path": str(clips), "source": "gg_moments"}
    assert load_config()["clips_dir"] == str(clips)
    assert api.clips_dir() == {"path": str(clips), "source": "config"}


def test_common_folder_when_gg_has_no_folder(home, monkeypatch):
    monkeypatch.setattr(clip_folder, "GG_MOMENTS_DATABASE", _gg_database(home / "database.db", str(home / "gone")))
    videos = home / "user" / "Videos" / "SteelSeries Moments"
    videos.mkdir(parents=True)
    assert api.clips_dir(should_save=False) == {"path": str(videos), "source": "common_folder"}
    assert load_config()["clips_dir"] == ""


def test_unreadable_database_is_ignored(home, monkeypatch):
    broken = home / "database.db"
    broken.write_bytes(b"not sqlite")
    assert clip_folder.read_gg_capture_dir(broken) is None


def test_scan_without_folder_and_nothing_found_says_so(home):
    assert api.clips_dir() == {}
    with pytest.raises(FileNotFoundError, match="no clips folder"):
        api.scan_clips(None)
