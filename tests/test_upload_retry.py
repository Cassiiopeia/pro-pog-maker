"""Resumable upload retry (#25), ported from Google's 'Upload a Video' sample: 5xx and network errors retry
with exponential backoff, other HTTP errors stop at once."""
import http.client

import pytest

pytest.importorskip("googleapiclient")
import httplib2  # noqa: E402
from googleapiclient.errors import HttpError  # noqa: E402

from pro_pog_maker.agent import upload as up  # noqa: E402
from pro_pog_maker.core.project import Project  # noqa: E402


def http_error(status):
    return HttpError(httplib2.Response({"status": status}), b"{}")


class Request:
    """next_chunk() replays a script: an exception to raise, or a (status, response) pair."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def next_chunk(self):
        self.calls += 1
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def run(script, **kw):
    sleeps, logs = [], []
    req = Request(script)
    res = up.resumable_upload(req, log=logs.append, sleep=sleeps.append, rand=lambda: 1.0, **kw)
    return res, req, sleeps, logs


def test_retries_5xx_then_succeeds():
    res, req, sleeps, logs = run([http_error(503), http_error(500), (None, {"id": "V1"})])
    assert res == {"id": "V1"} and req.calls == 3
    assert sleeps == [2.0, 4.0]                     # rand * 2**retry
    assert "retriable HTTP error 503" in logs[0]


def test_network_errors_retry():
    res, _req, sleeps, _ = run([http.client.IncompleteRead(b""), ConnectionResetError("reset"), (None, {"id": "V2"})])
    assert res["id"] == "V2" and len(sleeps) == 2


def test_chunks_after_a_recovered_error_do_not_sleep():
    # progress chunks return (status, None); the sample kept the old error and slept after each of them
    res, req, sleeps, _ = run([http_error(502), ("25%", None), ("50%", None), ("75%", None), (None, {"id": "V3"})])
    assert res["id"] == "V3" and req.calls == 5 and sleeps == [2.0]


def test_non_retriable_http_error_stops():
    with pytest.raises(HttpError):
        run([http_error(403), (None, {"id": "never"})])


def test_gives_up_after_max_retries():
    with pytest.raises(up.UploadError, match="gave up after 3 retries"):
        run([http_error(503)] * 5, max_retries=3)


def test_unexpected_response_without_id():
    with pytest.raises(up.UploadError, match="unexpected response"):
        run([(None, {"error": "x"})])


def test_upload_uses_retry(tmp_path, monkeypatch):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"0" * 1000)
    p = Project.create(tmp_path / "p.pogproject.json")
    p.set_derived("upload.title", "t #shorts")
    p.set_derived("upload.description", "d")
    p.set_derived("outputs.render", str(v))
    req = Request([http_error(503), (None, {"id": "VID9"})])

    class Videos:
        def insert(self, part, body, media_body):
            return req

    class Svc:
        def videos(self):
            return Videos()

    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    logged = []
    monkeypatch.setattr(p, "log", logged.append)
    r = up.upload(p, dry_run=False, service=Svc())
    assert r["video_id"] == "VID9" and req.calls == 2 and r["privacy"] == "private"
    assert any("retry 1/10" in line for line in logged), logged
