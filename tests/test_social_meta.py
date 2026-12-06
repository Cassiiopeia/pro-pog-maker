"""Upload metadata prompt/parser/fallback (#24), ported from MoneyPrinterTurbo with ShortGPT title rules."""
import pytest

from pro_pog_maker.core import api, social_meta as sm
from pro_pog_maker.core.meta import ClipInfo, Event
from pro_pog_maker.core.project import Project


def make_project(tmp_path):
    p = Project.create(tmp_path / "t.pogproject.json", name="t")
    p.set("clip.path", str(tmp_path / "clip.mp4"), actor="system", record=False)
    clip = ClipInfo(path="clip.mp4", game="League of Legends", duration=59, trigger="low_health_kill",
                    trigger_title="Low health kill", events=[Event("DEATH", 50.0), Event("KILL", 54.0)])
    p.set_derived("analysis.clip", clip.to_dict())
    p.set("style", "B", actor="agent")
    p.set("title", {"tag": "[역전]", "text": "죽는 줄 알았지?", "hook": "죽는 줄?"}, actor="agent")
    p.set("overlay", {"handle": "youtube.com/@Cassiiopeia"}, actor="system", record=False)
    p.set("music", {"title": "Demo Drop"}, actor="agent")
    p.save()
    return p


GOOD = '{"title":"한 피 남기고 역전 🔥😱🤯","description":"죽는 줄 알았는데 살았다. 구독!","hashtags":["#롤 하이라이트","#shorts","#LoL"]}'


@pytest.mark.parametrize("wrap", [
    lambda s: s,
    lambda s: "```json\n" + s + "\n```",
    lambda s: "Sure! Here is the JSON:\n" + s + "\nHope this helps. Example: {\"title\": \"x\"}",
])
def test_parse_handles_fences_and_prose(wrap):
    meta = sm.parse_response(wrap(GOOD))
    assert meta["title"] == "한 피 남기고 역전 🔥😱"          # ShortGPT rule: at most 2 emojis
    assert meta["hashtags"] == ["#shorts", "#롤하이라이트", "#LoL"]   # #shorts first, spaces removed
    assert meta["description"].startswith("죽는 줄")


def test_parse_accepts_caption_key_and_clamps():
    meta = sm.parse_response('{"title":"' + "가" * 150 + '","caption":"설명"}')
    assert len(meta["title"]) == sm.TITLE_MAX and meta["description"] == "설명" and meta["hashtags"] == ["#shorts"]


@pytest.mark.parametrize("bad", ["", "no json here", '{"hashtags":["#a"]}', "[1, 2]"])
def test_parse_rejects_unusable(bad):
    with pytest.raises(ValueError):
        sm.parse_response(bad)


def test_normalize_hashtags_dedupes_and_limits():
    assert sm.normalize_hashtags("#Gaming #gaming, 롤 #shorts #extra", 3) == ["#Gaming", "#롤", "#shorts"]


def test_prompt_carries_only_clip_facts(tmp_path):
    p = make_project(tmp_path)
    before = Project.load(p.path).data
    out = api.metadata_prompt(p)
    prompt = out["prompt"]
    for fact in ("League of Legends", "Kills in the clip: 1", "Deaths before the kill: 1", "Low health kill",
                 "Edit style: B", "Music: Demo Drop", "youtube.com/@Cassiiopeia", "Korean", "at most 2 emojis"):
        assert fact in prompt, fact
    assert Project.load(p.path).data == before   # building the prompt changes nothing


def test_apply_good_answer(tmp_path):
    p = make_project(tmp_path)
    res = api.apply_metadata(p, GOOD)
    q = Project.load(p.path)
    assert res["used_fallback"] is False
    assert q.get("upload.title") == "한 피 남기고 역전 🔥😱"
    assert q.get("upload.tags") == ["shorts", "롤하이라이트", "LoL"]
    assert q.get("upload.description").endswith("#shorts #롤하이라이트 #LoL")
    assert "youtube.com/@Cassiiopeia" in q.get("upload.description")


def test_apply_bad_answer_falls_back_to_template(tmp_path):
    p = make_project(tmp_path)
    res = api.apply_metadata(p, "I cannot help with that.")
    q = Project.load(p.path)
    assert res["used_fallback"] is True and res["error"]
    assert q.get("upload.title") == "[역전] 죽는 줄 알았지?"
    assert q.get("upload.tags")[0] == "shorts" and "LeagueofLegends" in q.get("upload.tags")


def test_apply_keeps_human_locked_title(tmp_path):
    p = make_project(tmp_path)
    p.set("upload.title", "내가 쓴 제목", actor="human")
    p.save()
    res = api.apply_metadata(p, GOOD)
    q = Project.load(p.path)
    assert q.get("upload.title") == "내가 쓴 제목" and "upload.title" in res["skipped_locked"]


def test_mcp_round_trip(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
    from mcp_client import call_tool
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    p = make_project(tmp_path)
    is_error, out = call_tool("metadata_prompt", {"project": str(p.path)})
    assert not is_error and "League of Legends" in out["prompt"]
    is_error, res = call_tool("apply_metadata", {"project": str(p.path), "response": GOOD})
    assert not is_error and res["used_fallback"] is False
    assert Project.load(p.path).get("upload.title") == "한 피 남기고 역전 🔥😱"
