import pytest
from pro_pog_maker.core.project import Project
from pro_pog_maker.agent import upload as up


@pytest.fixture
def proj(tmp_path):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"0" * 1000)
    p = Project.create(tmp_path / "p.pogproject.json")
    p.set_derived("upload.title", "상위 0.09% 카시 원딜 플레이 #shorts")
    p.set_derived("upload.description", "desc")
    p.set_derived("outputs.render", str(v))
    return p


def test_dry_run_private_default(proj):
    r = up.upload(proj)
    assert r["dry_run"] and r["body"]["status"]["privacyStatus"] == "private"
    assert "shorts" in r["body"]["snippet"]["tags"] and "#shorts" in r["body"]["snippet"]["description"].lower()


def test_public_needs_confirmation(proj):
    with pytest.raises(up.UploadError):
        up.upload(proj, privacy="public")
    assert up.upload(proj, privacy="public", confirm_public=True)["body"]["status"]["privacyStatus"] == "public"


def test_scheduled_publish_forces_private(proj):
    b = up.upload(proj, publish_at="2026-12-25T09:00:00+09:00")["body"]
    assert b["status"]["privacyStatus"] == "private" and b["status"]["publishAt"].startswith("2026-12-25")


def test_real_upload_with_mocked_service(proj):
    calls = {}

    class Req:
        def next_chunk(self):
            return None, {"id": "VID123"}

    class Videos:
        def insert(self, part, body, media_body):
            calls["part"], calls["body"] = part, body
            return Req()

    class Svc:
        def videos(self):
            return Videos()

    r = up.upload(proj, dry_run=False, service=Svc())
    assert r["video_id"] == "VID123" and calls["part"] == "snippet,status"
    assert proj.get("upload.video_id") == "VID123"
    assert "token" not in str(proj.data).lower()


def test_no_video_error(tmp_path):
    p = Project.create(tmp_path / "x.pogproject.json")
    with pytest.raises(up.UploadError):
        up.upload(p)
