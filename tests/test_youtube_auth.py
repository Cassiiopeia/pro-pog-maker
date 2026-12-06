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
    monkeypatch.setattr(auth, "resource_dir", lambda: tmp_path / "pkg")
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


def test_connect_then_disconnect(home, monkeypatch):
    (home / "oauth_client.json").write_text(json.dumps(FAKE_CLIENT), encoding="utf-8")
    monkeypatch.setattr(auth, "_run_browser_flow", lambda client, open_browser: FakeCredentials())
    monkeypatch.setattr(auth, "connected_channel", lambda service: {"channel_name": "Cassiiopeia 새찬",
                                                                     "handle": "youtube.com/@x", "channel_id": "UC123"})
    monkeypatch.setattr("googleapiclient.discovery.build", lambda *args, **kwargs: object())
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
