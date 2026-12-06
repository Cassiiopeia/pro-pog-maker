import threading
import time

import pytest

from pro_pog_maker.core import api, ui_link
from pro_pog_maker.core.project import Project


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(ui_link, "WAIT_POLL_SECONDS", 0.02)
    return tmp_path


def _project(tmp_path, name="demo") -> str:
    p = Project.create(tmp_path / f"{name}.pogproject.json", name=name)
    p.save()
    return str(p.path)


def _window_running(project=None, handled_open_id=None):
    api.ui_heartbeat(project, handled_open_id)


def test_open_in_ui_without_window_only_lists(home):
    path = _project(home)
    r = api.open_in_ui(path, wait_seconds=0.1)
    assert r["ui_running"] is False and r["opened"] is False and r["listed"] is True
    assert ui_link.read_open_request() == {}
    listed = api.list_ui_projects()
    assert listed["ui_running"] is False
    assert [x["name"] for x in listed["projects"]] == ["demo"] and listed["projects"][0]["exists"]


def test_open_in_ui_is_handled_by_running_window(home):
    path = _project(home)
    _window_running()

    def window():
        # the window's poll: pick up the request, open it, acknowledge in the heartbeat
        for _ in range(100):
            request = api.take_open_request(None)
            if request:
                api.ui_heartbeat(request["path"], request["id"])
                return
            time.sleep(0.01)

    t = threading.Thread(target=window)
    t.start()
    r = api.open_in_ui(path, wait_seconds=2)
    t.join()
    assert r == {"project": r["project"], "listed": True, "ui_running": True, "opened": True}
    assert api.take_open_request(ui_link.read_ui_state()["handled_open_id"]) is None
    assert api.list_ui_projects()["open_project"] == r["project"]


def test_listed_project_keeps_who_added_it(home):
    path = _project(home)
    api.open_in_ui(path, should_focus=False)
    api.add_ui_project(path, "demo", by="human")
    assert [x["by"] for x in api.list_ui_projects()["projects"]] == ["agent"]


def test_stale_or_closed_window_is_not_running(home, monkeypatch):
    _window_running()
    assert ui_link.is_ui_running()
    api.ui_closed()
    assert not ui_link.is_ui_running()
    _window_running()
    monkeypatch.setattr(ui_link.time, "time", lambda: 10 ** 12)
    assert not ui_link.is_ui_running()


def test_ask_user_without_window_falls_back(home):
    r = api.ask_user("어느 곡?", ["A", "B"])
    assert r["asked"] is False and r["ui_running"] is False and "chat" in r["fallback"]
    assert ui_link.list_questions() == []


def test_question_answer_round_trip_logs_to_project(home):
    path = _project(home)
    _window_running(path)
    r = api.ask_user("어느 곡으로 할까요?", ["NO BATIDÃO", "REDRED"], project=path, context="음원 선택")
    card = r["question"]
    assert r["asked"] and card["status"] == "pending" and card["allows_text"]
    assert [q["id"] for q in api.pending_questions()] == [card["id"]]
    assert api.wait_answer(card["id"], 0.05)["status"] == "pending"

    threading.Timer(0.1, lambda: api.answer_question(card["id"], "REDRED")).start()
    answered = api.wait_answer(card["id"], 2)
    assert answered["status"] == "answered" and answered["answer"] == "REDRED"
    assert api.get_answers([card["id"]])["answered"][0]["answer"] == "REDRED"
    assert api.pending_questions() == []
    log = [a["text"] for a in Project.load(path).get("activity")]
    assert "[question] 어느 곡으로 할까요?" in log and "[answer] 어느 곡으로 할까요? -> REDRED" in log
    with pytest.raises(KeyError):
        api.answer_question(card["id"], "again")


def test_answer_is_logged_before_the_card_shows_answered(home, monkeypatch):
    path = _project(home)
    _window_running(path)
    card = api.ask_user("어느 곡으로 할까요?", ["REDRED"], project=path)["question"]
    mark_answered = ui_link.answer_question
    seen_at_mark = []
    monkeypatch.setattr(ui_link, "answer_question", lambda *a: (
        seen_at_mark.extend(x["text"] for x in Project.load(path).get("activity")), mark_answered(*a))[1])
    api.answer_question(card["id"], "REDRED")
    assert "[answer] 어느 곡으로 할까요? -> REDRED" in seen_at_mark


def test_question_without_options_always_takes_text(home):
    _window_running()
    card = api.ask_user("제목 문구?", [], allows_text=False)["question"]
    assert card["allows_text"] is True
