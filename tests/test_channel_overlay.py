"""Channel overlay defaults: empty until a YouTube channel is connected, then filled from that channel."""
import warnings

import pytest

from pro_pog_maker import config
from pro_pog_maker.agent import youtube_auth


class FakeChannels:
    def __init__(self, items):
        self.items = items

    def channels(self):
        return self

    def list(self, part, mine):
        assert part == "snippet" and mine is True
        return self

    def execute(self):
        return {"items": self.items}


CHANNEL = [{"id": "UC123", "snippet": {"title": "Test Channel", "customUrl": "@testchannel"}}]


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path))


def test_no_channel_is_hardcoded_by_default():
    overlay = config.load_config()["overlay"]
    assert overlay["channel_name"] == "" and overlay["handle"] == ""


def test_connected_channel_reads_name_and_handle():
    assert youtube_auth.connected_channel(FakeChannels(CHANNEL)) == {
        "channel_name": "Test Channel", "handle": "youtube.com/@testchannel", "channel_id": "UC123"}
    assert youtube_auth.connected_channel(FakeChannels([])) is None


def test_connecting_fills_empty_overlay_defaults():
    youtube_auth.remember_connected_channel(service=FakeChannels(CHANNEL))
    cfg = config.load_config()
    assert cfg["overlay"]["channel_name"] == "Test Channel"
    assert cfg["overlay"]["handle"] == "youtube.com/@testchannel"
    assert cfg["youtube"]["channel_id"] == "UC123"


def test_connecting_never_overwrites_values_the_user_has():
    cfg = config.load_config()
    cfg["overlay"].update(channel_name="Mine", handle="youtube.com/@mine")
    config.save_config(cfg)
    youtube_auth.remember_connected_channel(service=FakeChannels(CHANNEL))
    assert config.load_config()["overlay"]["handle"] == "youtube.com/@mine"


def test_a_failing_channel_lookup_only_warns():
    class Broken:
        def channels(self):
            raise RuntimeError("insufficient scope")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        assert youtube_auth.remember_connected_channel(service=Broken()) is None
    assert any("could not read the connected YouTube channel" in str(w.message) for w in caught)


def test_overlay_without_channel_draws_no_channel_block(tmp_path):
    from PIL import Image
    from pro_pog_maker.render.overlay import build_base_overlay
    empty = build_base_overlay("", "", {"enabled": True, "channel_name": "", "handle": ""}, str(tmp_path / "a.png"))
    named = build_base_overlay("", "", {"enabled": True, "channel_name": "X", "handle": "youtube.com/@x"},
                               str(tmp_path / "b.png"))
    assert Image.open(empty).getbbox() is None and Image.open(named).getbbox() is not None
