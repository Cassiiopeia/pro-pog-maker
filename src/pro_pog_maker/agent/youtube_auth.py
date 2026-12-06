"""YouTube account connection (installed-app OAuth: desktop client + PKCE + loopback redirect).

The OAuth client ships with the app, so a user only picks a Google account in the browser:
- config dir: oauth_client.json (or client_secret.json), written once by the setup agent
  (scripts/setup_youtube_oauth.md); wins so a developer or fork can use its own client
- release exe: assets/client_secret_bundled.json, written by the exe release workflow from the
  YOUTUBE_OAUTH_CLIENT_JSON Actions secret (never committed)
The token (token.json) and the connected channel (youtube_account.json) live only in the config dir
(%APPDATA%\\pro-pog-maker). Neither is ever logged or written to a project file.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import warnings
from pathlib import Path

from ..config import config_dir, resource_dir

# readonly: the connected channel's name and @handle (status display, overlay default) via channels.list mine=true
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
CONNECT_TIMEOUT_SECONDS = 300
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CLIENT_FILE_NAMES = ("oauth_client.json", "client_secret.json")
BUNDLED_CLIENT_NAME = "client_secret_bundled.json"
SETUP_HINT = ("YouTube 연결 준비 안 됨: 이 앱에 OAuth 클라이언트가 없습니다. "
              "에이전트에게 'scripts/setup_youtube_oauth.md 대로 YouTube OAuth 설정해줘'라고 요청하세요.")


class YouTubeAuthError(RuntimeError):
    pass


def token_path() -> Path:
    return config_dir() / "token.json"


def account_path() -> Path:
    return config_dir() / "youtube_account.json"


def find_oauth_client() -> tuple[dict | None, str | None]:
    """OAuth client config ({"installed": {...}}) and where it came from: config dir > bundled > (None, None)."""
    for name in CLIENT_FILE_NAMES:
        path = config_dir() / name
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8")), f"config:{name}"
    bundled = bundled_client_path()
    if bundled.exists():
        return json.loads(bundled.read_text(encoding="utf-8")), "bundled"
    return None, None


def bundled_client_path() -> Path:
    return resource_dir() / "assets" / BUNDLED_CLIENT_NAME


def is_client_ready() -> bool:
    return find_oauth_client()[0] is not None


def youtube_status() -> dict:
    """Offline status: client ready, connected, channel. Never contains token or client secret values."""
    client, source = find_oauth_client()
    account = _read_account()
    has_token = token_path().exists()
    status = {"ready": client is not None, "client_source": source, "connected": has_token,
              "channel_title": account.get("channel_name") if has_token else None,
              "channel_id": account.get("channel_id") if has_token else None}
    if client is None:
        status["setup_hint"] = SETUP_HINT
    return status


def connect_youtube(open_browser: bool = True) -> dict:
    """Browser sign-in (account pick + consent) > token.json > connected channel (status, overlay default) > status."""
    client, _source = find_oauth_client()
    if client is None:
        raise YouTubeAuthError(SETUP_HINT)
    credentials = _run_browser_flow(client, open_browser)
    _save_token(credentials)
    remember_connected_channel(credentials=credentials)
    return youtube_status()


def disconnect_youtube() -> dict:
    """Revoke the token at Google (best effort) and delete the local token and channel files."""
    revoked = False
    if token_path().exists():
        revoked = _revoke(json.loads(token_path().read_text(encoding="utf-8")))
    for path in (token_path(), account_path()):
        path.unlink(missing_ok=True)
    return youtube_status() | {"revoked": revoked}


def get_credentials():
    """Valid credentials for API calls, refreshed when expired. Not connected -> YouTubeAuthError."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    if not token_path().exists():
        raise YouTubeAuthError("YouTube 미연결: UI의 'YouTube 연결' 버튼이나 `pro-pog-maker auth youtube`로 연결하세요")
    credentials = Credentials.from_authorized_user_file(str(token_path()), SCOPES)
    if credentials.valid:
        return credentials
    if not credentials.refresh_token:
        raise YouTubeAuthError("YouTube 연결이 만료됨: 다시 연결하세요")
    credentials.refresh(Request())
    _save_token(credentials)
    return credentials


def _run_browser_flow(client: dict, open_browser: bool):
    from google_auth_oauthlib.flow import InstalledAppFlow
    # from_client_config generates the PKCE code verifier; run_local_server listens on a free loopback port
    flow = InstalledAppFlow.from_client_config(client, SCOPES, autogenerate_code_verifier=True)
    # stdout carries the MCP stdio protocol, so the sign-in URL (no secret in it) goes to stderr
    with contextlib.redirect_stdout(sys.stderr):
        return flow.run_local_server(host="localhost", port=0, open_browser=open_browser,
                                     authorization_prompt_message="YouTube sign-in: {url}",
                                     success_message="PRO-POG-MAKER: YouTube 연결 완료. 이 창을 닫아도 됩니다.",
                                     timeout_seconds=CONNECT_TIMEOUT_SECONDS)


def connected_channel(service) -> dict | None:
    """Name and youtube.com/@handle of the channel the OAuth token belongs to, or None."""
    items = service.channels().list(part="snippet", mine=True).execute().get("items") or []
    if not items:
        return None
    snippet = items[0]["snippet"]
    custom_url = (snippet.get("customUrl") or "").strip()
    handle = f"youtube.com/{custom_url if custom_url.startswith('@') else '@' + custom_url}" if custom_url else ""
    return {"channel_name": snippet.get("title", ""), "handle": handle, "channel_id": items[0].get("id", "")}


def remember_connected_channel(service=None, credentials=None) -> dict | None:
    """Save the connected channel for the status display and put it into the overlay defaults that are still
    empty (never overwrites). A failed lookup only warns: the connection itself is already saved."""
    try:
        if service is None:
            from googleapiclient.discovery import build
            service = build("youtube", "v3", credentials=credentials, cache_discovery=False)
        channel = connected_channel(service)
    except Exception as error:  # noqa: BLE001  a token without the readonly scope must not block the connection
        warnings.warn(f"could not read the connected YouTube channel: {error}")
        return None
    if not channel:
        return None
    _save_account(channel)
    _fill_overlay_defaults(channel)
    return channel


def _fill_overlay_defaults(channel: dict):
    from ..config import load_config, save_config
    cfg = load_config()
    for key in ("channel_name", "handle"):
        if not cfg["overlay"].get(key) and channel[key]:
            cfg["overlay"][key] = channel[key]
    cfg.setdefault("youtube", {})["channel_id"] = channel["channel_id"]
    save_config(cfg)


def _save_token(credentials):
    _write_private(token_path(), credentials.to_json())


def _save_account(account: dict):
    _write_private(account_path(), json.dumps(account, ensure_ascii=False))


def _read_account() -> dict:
    path = account_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write_private(path: Path, text: str):
    path.write_text(text, encoding="utf-8")
    if os.name != "nt":   # Windows keeps %APPDATA% per-user already; chmod there only toggles read-only
        os.chmod(path, 0o600)


def _revoke(token: dict) -> bool:
    import requests
    value = token.get("refresh_token") or token.get("token")
    if not value:
        return False
    try:
        response = requests.post(REVOKE_URL, data={"token": value}, timeout=10)
    except requests.RequestException:
        return False   # offline: the local token is still deleted; the grant expires or is removed in the Google account
    return response.status_code == 200
