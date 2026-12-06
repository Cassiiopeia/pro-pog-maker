"""YouTube upload (Data API v3 videos.insert, installed-app OAuth).

- client_secret.json is placed by the user in the config dir (%APPDATA%\\pro-pog-maker); the OAuth token is
  stored there too (token.json, chmod 600) and never in the repo / project file / logs.
- default privacy is private; scheduled publish uses status.publishAt (requires private).
- switching to public needs confirm_public=True (CLI --yes-public, MCP confirm_public) — a human decision.
"""
from __future__ import annotations

import os
import warnings
from datetime import datetime
from pathlib import Path

from ..config import config_dir, resource_dir
from ..core.project import Project

# readonly: read the connected channel's name and @handle for the overlay default (channels.list mine=true)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
CATEGORY_GAMING = "20"


class UploadError(RuntimeError):
    pass


BUNDLED_CLIENT_NAME = "client_secret_bundled.json"   # written by the exe release workflow from an Actions secret


def client_secret_path() -> Path:
    """The user's own OAuth client file wins; otherwise the one bundled into a release exe, if any."""
    own = config_dir() / "client_secret.json"
    bundled = resource_dir() / "assets" / BUNDLED_CLIENT_NAME
    if not own.exists() and bundled.exists():
        return bundled
    return own


def token_path() -> Path:
    return config_dir() / "token.json"


def build_insert_body(p: Project, privacy: str | None = None, publish_at: str | None = None,
                      confirm_public: bool = False) -> dict:
    u = p.get("upload")
    privacy = privacy or u.get("privacy") or "private"
    publish_at = publish_at or u.get("publish_at")
    if privacy not in ("private", "unlisted", "public"):
        raise UploadError(f"invalid privacy {privacy!r}")
    if privacy == "public" and not confirm_public:
        raise UploadError("public upload needs explicit human confirmation (confirm_public / --yes-public)")
    title = (u.get("title") or "").strip()
    if not title:
        raise UploadError("upload.title is empty (run auto_edit or set upload.title)")
    tags = list(u.get("tags") or [])
    if "shorts" not in [t.lower() for t in tags]:
        tags.append("shorts")
    desc = u.get("description") or ""
    if "#shorts" not in desc.lower():
        desc = (desc + "\n\n#shorts").strip()
    status: dict = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if publish_at:
        # publishAt only works while the video is private; YouTube flips it to public at that time.
        datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    return {"snippet": {"title": title[:100], "description": desc[:5000], "tags": tags[:30],
                        "categoryId": CATEGORY_GAMING}, "status": status}


def get_credentials():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = None
    tp = token_path()
    if tp.exists():
        creds = Credentials.from_authorized_user_file(str(tp), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        cs = client_secret_path()
        if not cs.exists():
            raise UploadError(f"put your OAuth client file at {cs} (Google Cloud Console -> OAuth client 'Desktop app')")
        flow = InstalledAppFlow.from_client_secrets_file(str(cs), SCOPES)
        creds = flow.run_local_server(port=0)
    tp.write_text(creds.to_json(), encoding="utf-8")
    try:
        os.chmod(tp, 0o600)
    except OSError:
        pass
    remember_connected_channel(credentials=creds)
    return creds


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
    """Put the connected channel into the overlay defaults when they are still empty (never overwrites)."""
    from ..config import load_config, save_config
    cfg = load_config()
    if cfg["overlay"].get("channel_name") and cfg["overlay"].get("handle"):
        return None
    try:
        if service is None:
            from googleapiclient.discovery import build
            service = build("youtube", "v3", credentials=credentials, cache_discovery=False)
        channel = connected_channel(service)
    except Exception as error:  # a token without the readonly scope must not block uploads
        warnings.warn(f"could not read the connected YouTube channel: {error}")
        return None
    if not channel:
        return None
    for key in ("channel_name", "handle"):
        if not cfg["overlay"].get(key) and channel[key]:
            cfg["overlay"][key] = channel[key]
    cfg.setdefault("youtube", {})["channel_id"] = channel["channel_id"]
    save_config(cfg)
    return channel


# Retry policy of Google's "Upload a Video" guide (developers.google.com/youtube/v3/guides/uploading_a_video,
# code samples Apache-2.0): retry 5xx and connection errors with exponential backoff, at most 10 times.
MAX_RETRIES = 10
RETRIABLE_STATUS_CODES = (500, 502, 503, 504)


def _retriable_exceptions() -> tuple:
    import http.client
    import httplib2
    return (httplib2.HttpLib2Error, OSError, http.client.NotConnected, http.client.IncompleteRead,
            http.client.ImproperConnectionState, http.client.CannotSendRequest, http.client.CannotSendHeader,
            http.client.ResponseNotReady, http.client.BadStatusLine)


# Ported from the YouTube Data API guide "Upload a Video", python sample `resumable_upload` (Apache-2.0).
# Changes: Python 3 exceptions; the error is cleared after every successful chunk (the sample keeps it, so
# every later chunk also slept); sleep and random are injectable; raises UploadError instead of exit().
def resumable_upload(request, log=None, sleep=None, rand=None, max_retries: int = MAX_RETRIES) -> dict:
    """Drive a resumable insert request to completion; returns the API response (with the video id)."""
    import random
    import time

    from googleapiclient.errors import HttpError
    sleep = sleep or time.sleep
    rand = rand or random.random
    retriable = _retriable_exceptions()
    response, retry = None, 0
    while response is None:
        error = None
        try:
            _status, response = request.next_chunk()
        except HttpError as e:
            if e.resp.status not in RETRIABLE_STATUS_CODES:
                raise
            error = f"retriable HTTP error {e.resp.status}"
        except retriable as e:
            error = f"retriable error {type(e).__name__}: {e}"
        if response is not None and "id" not in response:
            raise UploadError(f"upload failed with an unexpected response: {response}")
        if error is None:
            continue
        retry += 1
        if retry > max_retries:
            raise UploadError(f"upload gave up after {max_retries} retries ({error})")
        wait = rand() * (2 ** retry)
        if log:
            log(f"upload: {error}; retry {retry}/{max_retries} in {wait:.1f}s")
        sleep(wait)
    return response


def upload(p: Project, video_path: str | None = None, privacy: str | None = None, publish_at: str | None = None,
           confirm_public: bool = False, dry_run: bool = True, service=None) -> dict:
    """dry_run (default) only builds the request. A real upload needs dry_run=False and the owner's OAuth."""
    video = video_path or p.get("outputs.render")
    if not video or not Path(video).exists():
        raise UploadError(f"rendered video not found: {video!r} (render first)")
    body = build_insert_body(p, privacy, publish_at, confirm_public)
    if dry_run:
        return {"dry_run": True, "file": video, "size_mb": round(Path(video).stat().st_size / 1e6, 2), "body": body}
    from googleapiclient.http import MediaFileUpload
    if service is None:
        from googleapiclient.discovery import build
        service = build("youtube", "v3", credentials=get_credentials(), cache_discovery=False)
    media = MediaFileUpload(video, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = service.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = resumable_upload(req, log=p.log)
    vid = resp.get("id")
    p.set_derived("upload.video_id", vid)
    p.set_derived("upload.privacy", body["status"]["privacyStatus"])
    p.log(f"uploaded video id {vid} ({body['status']['privacyStatus']})")   # id only; never tokens
    p.save()
    return {"dry_run": False, "video_id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "privacy": body["status"]["privacyStatus"]}
