"""Trend sources (#18): ytmusicapi provider (charts or region-gated playlist fallback) and the offline cache.

No network: YTMusic and the other providers are replaced with fakes.
"""
import json
import sys
import types

import pytest

from pro_pog_maker.music import recommend as rec


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


def _fake_ytmusic(monkeypatch, charts=None, gated=False, playlist=None):
    class FakeYT:
        def get_charts(self, country="ZZ"):
            if gated:
                raise KeyError("Unable to find 'musicShelfRenderer' (YouTube Music is only available to Premium members)")
            return charts

        def get_playlist(self, playlist_id, limit=100):
            assert playlist_id == rec.YT_GLOBAL_CHART_PLAYLIST
            return {"tracks": playlist or []}

    monkeypatch.setitem(sys.modules, "ytmusicapi", types.SimpleNamespace(YTMusic=FakeYT))


def test_ytmusic_country_chart_gives_youtube_urls(monkeypatch):
    _fake_ytmusic(monkeypatch, charts={"videos": [
        {"title": "Song A", "videoId": "abc123", "artists": [{"name": "Artist A"}]},
        {"title": "Song B", "videoId": "def456", "artists": [{"name": "B1"}, {"name": "B2"}]},
    ]})
    got = rec._ytmusic("kr", 10, {})
    assert got[0] == {"title": "Song A", "artist": "Artist A", "rank": 1, "source": "ytmusic_charts",
                      "url": "https://www.youtube.com/watch?v=abc123"}
    assert got[1]["artist"] == "B1, B2"


def test_ytmusic_region_gate_falls_back_to_global_playlist(monkeypatch):
    _fake_ytmusic(monkeypatch, gated=True, playlist=[
        {"title": "Global 1", "videoId": None, "artists": [{"name": "X"}]},
        {"title": "Global 2", "videoId": "zzz", "artists": [{"name": "Y"}]},
    ])
    got = rec._ytmusic("kr", 10, {})
    assert [c["source"] for c in got] == ["ytmusic_global_playlist"] * 2
    assert "url" not in got[0]            # gated regions return no videoId; resolve_urls fills it later
    assert got[1]["url"].endswith("v=zzz")


def test_providers_interleave_by_rank(monkeypatch):
    monkeypatch.setitem(rec.PROVIDERS, "p1", lambda r, n, c: [{"title": f"a{i}", "artist": "A", "rank": i} for i in range(1, 6)])
    monkeypatch.setitem(rec.PROVIDERS, "p2", lambda r, n, c: [{"title": f"b{i}", "artist": "B", "rank": i} for i in range(1, 6)])
    out = rec.recommend_music(limit=4, providers=["p1", "p2"])
    assert [c["title"] for c in out["candidates"]] == ["a1", "b1", "a2", "b2"]


def test_offline_returns_last_good_list_marked_cached(monkeypatch, home):
    monkeypatch.setitem(rec.PROVIDERS, "ok", lambda r, n, c: [{"title": "Hit", "artist": "Z", "rank": 1}])
    first = rec.recommend_music(limit=5, providers=["ok"])
    assert first["cached"] is False and first["candidates"][0]["title"] == "Hit"

    def offline(*_a):
        raise ConnectionError("no network")
    monkeypatch.setitem(rec.PROVIDERS, "ok", offline)
    second = rec.recommend_music(limit=5, providers=["ok"])
    assert second["cached"] is True and second["cached_at"]
    assert second["candidates"][0]["title"] == "Hit"
    assert "ConnectionError" in second["errors"]["ok"]


def test_old_list_cache_still_read(monkeypatch, home):
    home.mkdir(parents=True, exist_ok=True)
    (home / "recommend_cache.json").write_text(json.dumps([{"title": "Old", "artist": "O"}]), encoding="utf-8")
    monkeypatch.setitem(rec.PROVIDERS, "none", lambda r, n, c: [])
    out = rec.recommend_music(limit=5, providers=["none"])
    assert out["cached"] is True and out["candidates"][0]["title"] == "Old"
