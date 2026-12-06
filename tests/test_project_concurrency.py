"""Two writers on one project file (UI and an agent): optimistic save keeps both sides' changes."""
import subprocess
import sys
from pathlib import Path

from pro_pog_maker.core.project import Project


def make(tmp_path) -> Path:
    path = tmp_path / "p.pogproject.json"
    Project.create(path, name="p")
    return path


def test_both_sides_edits_survive(tmp_path):
    path = make(tmp_path)
    ui, agent = Project.load(path), Project.load(path)
    ui.set("music.volume", 0.4, actor="human")
    ui.save()
    agent.set("style", "C", actor="agent")
    agent.add_request("shorter")
    agent.save()
    final = Project.load(path)
    assert final.get("music.volume") == 0.4 and final.get("style") == "C"
    assert final.is_locked("music.volume")
    assert [r["text"] for r in final.get("requests")] == ["shorter"]
    assert final.get("revision") > ui.get("revision")


def test_agent_write_to_a_path_the_human_just_locked_is_dropped(tmp_path):
    path = make(tmp_path)
    ui, agent = Project.load(path), Project.load(path)
    ui.set("length_sec", 28.0, actor="human")
    ui.save()
    agent.set("length_sec", 40.0, actor="agent")
    agent.set("layout", "blur", actor="agent")
    agent.save()
    final = Project.load(path)
    assert final.get("length_sec") == 28.0 and final.get("layout") == "blur"
    assert agent.dropped == ["length_sec"]


def test_save_without_own_changes_adopts_the_disk_state(tmp_path):
    path = make(tmp_path)
    ui, agent = Project.load(path), Project.load(path)
    agent.set("style", "B", actor="agent")
    agent.save()
    ui.save()
    assert ui.get("style") == "B" and Project.load(path).get("style") == "B"


def test_requests_and_suggestions_merge_by_id(tmp_path):
    path = make(tmp_path)
    ui, agent = Project.load(path), Project.load(path)
    request = ui.add_request("louder")
    ui.save()
    agent.reload()
    agent.complete_request(request["id"], "volume 0.95")
    ui.add_suggestion("try style C", {"style": "C"})
    agent.save()
    ui.save()
    final = Project.load(path)
    assert final.get("requests")[0]["status"] == "done"
    assert [s["text"] for s in final.get("suggestions")] == ["try style C"]


WRITER = """
import sys
from pro_pog_maker.core.project import Project
path, key = sys.argv[1], sys.argv[2]
for i in range(20):
    p = Project.load(path)
    p.add_request(f"{key}-{i}")
    p.save()
"""


def test_two_processes_writing_at_once_lose_nothing(tmp_path):
    path = make(tmp_path)
    src = str(Path(__file__).resolve().parents[1] / "src")
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(path), key], env={"PYTHONPATH": src, "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})
             for key in ("ui", "agent")]
    assert all(p.wait(timeout=60) == 0 for p in procs)
    texts = sorted(r["text"] for r in Project.load(path).get("requests"))
    assert texts == sorted([f"ui-{i}" for i in range(20)] + [f"agent-{i}" for i in range(20)])
    assert not path.with_suffix(path.suffix + ".lock").exists()


def test_reading_while_another_thread_saves_never_fails(tmp_path):
    import threading
    path = make(tmp_path)
    errors = []

    def writer():
        for i in range(60):
            p = Project.load(path)
            p.set("length_sec", 20.0 + i % 10, actor="agent")
            p.save()

    def reader():
        try:
            for _ in range(200):
                Project.load(path)
        except Exception as error:  # the assertion below reports it
            errors.append(error)

    threads = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert not errors, errors


def test_log_line_from_another_process_survives_a_stale_save(tmp_path):
    path = make(tmp_path)
    ui, agent = Project.load(path), Project.load(path)
    agent.log("[answer] which song? -> REDRED")
    agent.save()
    ui.set("music.volume", 0.4, actor="human")
    ui.save()
    final = Project.load(path)
    assert "[answer] which song? -> REDRED" in [a["text"] for a in final.get("activity")]
    assert final.get("music.volume") == 0.4
