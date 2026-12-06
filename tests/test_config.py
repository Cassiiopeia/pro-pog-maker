import pytest

from pro_pog_maker import config


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path))
    return tmp_path


def test_broken_config_is_kept_and_warned(home):
    original = '{"output_dir": "D:/shorts", "fps": 30,'          # trailing comma: invalid JSON
    (home / "config.json").write_text(original, encoding="utf-8")
    with pytest.warns(UserWarning, match="could not be read"):
        cfg = config.load_config()
    assert cfg["fps"] == config.DEFAULT_CONFIG["fps"]
    config.save_config(cfg)
    assert (home / "config.json.broken").read_text(encoding="utf-8") == original


def test_valid_config_merges_without_warning(home, recwarn):
    (home / "config.json").write_text('{"fps": 30}', encoding="utf-8")
    assert config.load_config()["fps"] == 30
    assert not (home / "config.json.broken").exists()
    assert not [w for w in recwarn if "could not be read" in str(w.message)]


def test_broken_user_preset_is_skipped_with_warning(home):
    (home / "presets").mkdir()
    (home / "presets" / "bad.json").write_text("{", encoding="utf-8")
    with pytest.warns(UserWarning, match="preset .* skipped"):
        presets = config.load_presets()
    assert any(p.get("id") == "generic" for p in presets)
