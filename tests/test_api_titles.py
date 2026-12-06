from pro_pog_maker.core import api
from pro_pog_maker.core.meta import ClipInfo, Event
from pro_pog_maker.core.project import Project


def make_project(tmp_path):
    p = Project.create(tmp_path / "t.pogproject.json", name="t")
    p.set("clip.path", str(tmp_path / "clip.mp4"), actor="system", record=False)
    clip = ClipInfo(path="clip.mp4", game="League of Legends", duration=59, trigger="low_health_kill",
                    events=[Event("DEATH", 50.0), Event("KILL", 54.0)])
    p.set_derived("analysis.clip", clip.to_dict())
    p.set("style", "C", actor="human")
    p.set("length_sec", 45.0, actor="agent")
    p.save()
    return p


def test_title_candidates_changes_nothing_else(tmp_path):
    p = make_project(tmp_path)
    before = {k: p.get(k) for k in ("style", "length_sec", "title.text", "title.tag", "music", "analysis.timeline")}
    candidates = api.title_candidates(p)
    reloaded = Project.load(p.path)
    assert candidates and reloaded.get("title.candidates") == candidates
    assert {k: reloaded.get(k) for k in before} == before


def test_mcp_suggest_titles_does_not_run_auto_edit(tmp_path, monkeypatch):
    mcp_server = __import__("pytest").importorskip("pro_pog_maker.agent.mcp_server")
    p = make_project(tmp_path)
    monkeypatch.setattr(api, "auto_edit", lambda *a, **k: (_ for _ in ()).throw(AssertionError("auto_edit called")))
    tool = getattr(mcp_server.suggest_titles, "fn", mcp_server.suggest_titles)
    candidates = tool(str(p.path))
    assert candidates and Project.load(p.path).get("style") == "C"
