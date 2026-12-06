from pro_pog_maker.core import api
from pro_pog_maker.music import recommend
from pro_pog_maker.music.synth import make_demo_track


def _search_result(urls):
    return {"candidates": [{"title": u, "url": u, **recommend.NOT_ANALYSED} for u in urls], "errors": {}}


def test_unanalysed_candidates_have_no_score(monkeypatch):
    monkeypatch.setattr(recommend, "search_music", lambda q, m, n: _search_result(["a", "b"]))
    result = api.search_music("x")
    assert [c["shorts_fit"] for c in result["candidates"]] == [None, None]
    assert not any(c["analyzed"] for c in result["candidates"])


def test_analyze_top_fills_the_first_candidates(monkeypatch, tmp_path):
    good = tmp_path / "good.wav"
    t_drop = make_demo_track(str(good), bpm=128)
    fetched = {"good": str(good)}

    def fake_fetch(url):
        if url not in fetched:
            raise RuntimeError("download failed")
        return fetched[url]

    monkeypatch.setattr(recommend, "search_music", lambda q, m, n: _search_result(["good", "broken", "third"]))
    monkeypatch.setattr(api, "fetch_music", fake_fetch)
    first, second, third = api.search_music("x", analyze_top=2)["candidates"]
    assert first["analyzed"] and 0 <= first["shorts_fit"] <= 1 and abs(first["est_drop"] - t_drop) < 0.4
    assert first["path"] == str(good) and first["tempo"] > 0
    assert not second["analyzed"] and second["shorts_fit"] is None and "download failed" in second["analysis_error"]
    assert not third["analyzed"] and "analysis_error" not in third
