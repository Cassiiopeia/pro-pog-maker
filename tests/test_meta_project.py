import json
import pytest
from pro_pog_maker.core.meta import parse_steelseries_tags, clip_info_from_probe
from pro_pog_maker.core.project import Project, LockedError
from pro_pog_maker.core.recommend import recommend_style, suggest_titles
from pro_pog_maker.core.meta import ClipInfo, Event

META = {"name": "자동 클립: 저체력 상태의 처치", "trigger_name": "low_health_kill", "last_game_name": "League of Legends",
        "recording_timestamp": "2026-12-06T05:46:19+09:00",
        "gamesense_events": [{"type": "DEATH", "clip_timestamp": 50.0}, {"type": "KILL", "clip_timestamp": 54.0}]}


def split_tags(meta, n=5):
    s = json.dumps(meta, ensure_ascii=False)
    size = -(-len(s) // n)
    tags = {f"STEELSERIES_META{i:04d}": s[i * size:(i + 1) * size] for i in range(n)}
    tags["major_brand"] = "isom"
    return tags


def test_parse_split_meta_in_order():
    tags = split_tags(META, 7)
    # dict order must not matter
    shuffled = dict(reversed(list(tags.items())))
    assert parse_steelseries_tags(shuffled) == META


def test_parse_none_without_tags():
    assert parse_steelseries_tags({"major_brand": "isom"}) is None
    assert parse_steelseries_tags({"STEELSERIES_META0000": "{broken"}) is None


def test_clip_info_events():
    probe = {"format": {"duration": "59.03", "tags": split_tags(META)},
             "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "60/1"}]}
    c = clip_info_from_probe("League-of-Legends__2026-12-06__05-46-13.mp4", probe)
    assert c.has_meta and c.trigger == "low_health_kill" and c.game == "League of Legends"
    assert [(e.type, e.t) for e in c.events] == [("DEATH", 50.0), ("KILL", 54.0)]
    assert c.fps == 60.0 and c.duration == pytest.approx(59.03)


def test_style_recommendation():
    mk = lambda ev, trig="": ClipInfo(path="x", game="League of Legends", duration=59, trigger=trig,
                                      events=[Event(t, v) for t, v in ev])
    assert recommend_style(mk([("DEATH", 50), ("KILL", 54)]))["style"] == "B"
    assert recommend_style(mk([("KILL", 50), ("KILL", 52), ("KILL", 55)], "multikill"))["style"] == "C"
    assert recommend_style(mk([("KILL", 50)]))["style"] == "A"
    assert recommend_style(mk([("KILL", 50)], "low_health_kill"))["style"] == "B"


def test_titles_assertive_no_series_numbers():
    c = ClipInfo(path="x", game="League of Legends", duration=59, trigger="low_health_kill",
                 events=[Event("KILL", 54.0)])
    ts = suggest_titles(c, "B", count=5)
    assert len(ts) == 5
    assert all("제" not in (t["tag"] + t["text"]).replace("제목", "") or "장" not in t["text"] for t in ts)
    assert any("카시오페아" in t["tag"] for t in ts)


def test_project_locks_history_undo(tmp_path):
    p = Project.create(tmp_path / "a.pogproject.json")
    p.set("music.volume", 0.4, actor="human")
    assert p.is_locked("music.volume")
    with pytest.raises(LockedError):
        p.set("music.volume", 0.9, actor="agent")
    r = p.set_many({"music.volume": 0.9, "style": "C"}, actor="agent")
    assert "music.volume" in r["skipped_locked"] and r["applied"] == {"style": "C"}
    p.save()
    q = Project.load(p.path)
    assert q.get("music.volume") == 0.4 and q.get("style") == "C" and q.is_locked("music.volume")
    q.undo()
    assert q.get("style") == "A"
    q.unlock("music.volume")
    q.set("music.volume", 0.8, actor="agent")
    assert q.get("music.volume") == 0.8


def test_requests_and_suggestions(tmp_path):
    p = Project.create(tmp_path / "b.pogproject.json")
    r = p.add_request("지금 수정한 걸로 음악 다시 맞춰줘")
    assert p.pending_requests()[0]["id"] == r["id"]
    p.complete_request(r["id"], "resynced")
    assert not p.pending_requests()
    s = p.add_suggestion("길이 28초로", {"length_sec": 28})
    p.resolve_suggestion(s["id"], True)
    assert p.get("length_sec") == 28 and p.is_locked("length_sec")


def test_set_rejects_derived_paths(tmp_path):
    p = Project.create(tmp_path / "c.pogproject.json")
    with pytest.raises(KeyError):
        p.set("analysis.music", {})


def _fake_clip_project(tmp_path, style=None):
    from pro_pog_maker.core import api
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"")
    p = api.create_project(tmp_path / "s", str(clip), None, style)
    info = ClipInfo(path=str(clip), game="League of Legends", duration=59, trigger="low_health_kill",
                    events=[Event("DEATH", 50.0), Event("KILL", 54.0)])
    p.set_derived("analysis.clip", info.to_dict())
    return api, p


def test_explicit_style_not_replaced_by_recommendation(tmp_path):
    api, p = _fake_clip_project(tmp_path, style="A")
    api.auto_edit(p)
    assert p.get("style") == "A" and p.get("analysis.style_reco")["style"] == "B"


def test_agent_chosen_style_kept(tmp_path):
    api, p = _fake_clip_project(tmp_path)
    p.set("style", "C", actor="agent")
    api.auto_edit(p)
    assert p.get("style") == "C"


def test_recommendation_applied_when_no_choice(tmp_path):
    api, p = _fake_clip_project(tmp_path)
    api.auto_edit(p)
    assert p.get("style") == "B"
