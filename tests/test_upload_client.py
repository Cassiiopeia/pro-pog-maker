"""Which OAuth client the YouTube connection uses: the config dir file first, then one bundled into a release exe."""
import json

from pro_pog_maker.agent import youtube_auth

CLIENT = {"installed": {"client_id": "x"}}


def _bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(youtube_auth, "resource_dir", lambda: tmp_path / "pkg")
    bundled = tmp_path / "pkg" / "assets" / youtube_auth.BUNDLED_CLIENT_NAME
    bundled.parent.mkdir(parents=True)
    bundled.write_text(json.dumps(CLIENT), encoding="utf-8")


def test_config_dir_client_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    _bundle(tmp_path, monkeypatch)
    (youtube_auth.config_dir() / "oauth_client.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    assert youtube_auth.find_oauth_client()[1] == "config:oauth_client.json"


def test_bundled_client_is_used_when_user_has_none(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    _bundle(tmp_path, monkeypatch)
    assert youtube_auth.find_oauth_client() == (CLIENT, "bundled")


def test_without_any_client_nothing_is_found(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(youtube_auth, "resource_dir", lambda: tmp_path / "pkg")
    assert youtube_auth.find_oauth_client() == (None, None)
