"""Which OAuth client file the YouTube upload uses: the user's own first, then one bundled into a release exe."""
from pro_pog_maker.agent import upload


def test_user_client_file_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(upload, "resource_dir", lambda: tmp_path / "pkg")
    (tmp_path / "pkg" / "assets").mkdir(parents=True)
    (tmp_path / "pkg" / "assets" / upload.BUNDLED_CLIENT_NAME).write_text("{}", encoding="utf-8")
    own = upload.config_dir() / "client_secret.json"
    own.write_text("{}", encoding="utf-8")
    assert upload.client_secret_path() == own


def test_bundled_client_is_used_when_user_has_none(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(upload, "resource_dir", lambda: tmp_path / "pkg")
    bundled = tmp_path / "pkg" / "assets" / upload.BUNDLED_CLIENT_NAME
    bundled.parent.mkdir(parents=True)
    bundled.write_text("{}", encoding="utf-8")
    assert upload.client_secret_path() == bundled


def test_without_any_client_the_user_path_is_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(upload, "resource_dir", lambda: tmp_path / "pkg")
    assert upload.client_secret_path() == upload.config_dir() / "client_secret.json"
