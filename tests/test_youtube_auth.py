import json

import pytest

from pro_pog_maker.agent import youtube_auth as auth
from pro_pog_maker.core import api

FAKE_CLIENT = {"installed": {"client_id": "fake-id.apps.googleusercontent.com", "client_secret": "FAKE-SECRET",
                             "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                             "token_uri": "https://oauth2.googleapis.com/token", "redirect_uris": ["http://localhost"]}}


class FakeCredentials:
    def to_json(self):
        return json.dumps({"token": "ACCESS-TOKEN", "refresh_token": "REFRESH-TOKEN", "client_secret": "FAKE-SECRET"})


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path))
    monkeypatch.setattr(auth, "_bundled_client", lambda: None)
    return tmp_path


def test_not_ready_without_client(home):
    status = api.youtube_status()
    assert not status["ready"] and not status["connected"]
    assert "setup_youtube_oauth.md" in status["setup_hint"]
    with pytest.raises(auth.YouTubeAuthError):
        api.connect_youtube(open_browser=False)


def test_config_dir_client_is_ready(home):
    (home / "oauth_client.json").write_text(json.dumps(FAKE_CLIENT), encoding="utf-8")
    status = api.youtube_status()
    assert status["ready"] and status["client_source"] == "config:oauth_client.json"
    assert not status["connected"] and "setup_hint" not in status


def test_bundled_client_wins(home, monkeypatch):
    (home / "oauth_client.json").write_text(json.dumps(FAKE_CLIENT), encoding="utf-8")
    monkeypatch.setattr(auth, "_bundled_client", lambda: FAKE_CLIENT)
    assert api.youtube_status()["client_source"] == "bundled"


def test_connect_then_disconnect(home, monkeypatch):
    (home / "oauth_client.json").write_text(json.dumps(FAKE_CLIENT), encoding="utf-8")
    monkeypatch.setattr(auth, "_run_browser_flow", lambda client, open_browser: FakeCredentials())
    monkeypatch.setattr(auth, "_fetch_channel", lambda credentials: {"id": "UC123", "title": "Cassiiopeia 새찬"})
    status = api.connect_youtube(open_browser=False)
    assert status["connected"] and status["channel_title"] == "Cassiiopeia 새찬"
    assert (home / "token.json").exists()
    shown = json.dumps(status)
    assert "TOKEN" not in shown and "FAKE-SECRET" not in shown

    revoked = []
    monkeypatch.setattr(auth, "_revoke", lambda token: revoked.append(token["refresh_token"]) or True)
    status = api.disconnect_youtube()
    assert revoked == ["REFRESH-TOKEN"] and status["revoked"]
    assert not status["connected"] and status["channel_title"] is None
    assert not (home / "token.json").exists() and not (home / "youtube_account.json").exists()


def test_credentials_need_connection(home):
    with pytest.raises(auth.YouTubeAuthError):
        auth.get_credentials()


def test_bundled_module_round_trip(tmp_path, monkeypatch):
    import importlib.util
    import sys
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("build_exe", Path(__file__).parents[1] / "scripts" / "build_exe.py")
    build_exe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_exe)
    target = tmp_path / "_oauth_client.py"
    monkeypatch.setattr(build_exe, "OAUTH_CLIENT_MODULE", target)
    monkeypatch.setenv(build_exe.OAUTH_CLIENT_ENV, json.dumps(FAKE_CLIENT))
    assert build_exe.write_oauth_client_module(build_exe.read_oauth_client())
    generated = importlib.util.spec_from_file_location("_oauth_client", target)
    module = importlib.util.module_from_spec(generated)
    generated.loader.exec_module(module)
    assert module.CLIENT_CONFIG == FAKE_CLIENT
    assert "build_exe" not in sys.modules
