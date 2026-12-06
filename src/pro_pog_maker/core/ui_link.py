"""Files shared by the running UI window and agents (CLI/MCP), in `config_dir()/ui_link/`.

ui_state.json      written by the window: {"pid", "project", "heartbeat_at" (epoch s), "handled_open_id", "is_closed"}
projects.json      shorts listed in the window's left panel: [{"path", "name", "added_at", "by"}]
open_request.json  newest "open this project in the window" request: {"id", "path", "at"}
questions.json     agent -> human question cards: [{"id", "project", "context", "question", "options",
                   "allows_text", "status" (pending|answered), "answer", "asked_at", "answered_at"}]

Every write is atomic (tmp -> rename); the window polls these files with the project file.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

from ..config import config_dir
from .busy_file import retry_while_busy

HEARTBEAT_INTERVAL_SECONDS = 2.0
HEARTBEAT_STALE_SECONDS = 6.0     # no heartbeat for this long -> the window is not running
WAIT_POLL_SECONDS = 0.3
QUESTIONS_KEPT_MAX = 100

UI_STATE_FILE = "ui_state.json"
PROJECTS_FILE = "projects.json"
OPEN_REQUEST_FILE = "open_request.json"
QUESTIONS_FILE = "questions.json"


def link_dir() -> Path:
    d = config_dir() / "ui_link"
    d.mkdir(parents=True, exist_ok=True)
    return d


def link_file(name: str) -> Path:
    return link_dir() / name


def read_link_json(name: str, default):
    path = link_file(name)
    try:
        return json.loads(retry_while_busy(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError:
        # a half-written file from a foreign writer; the next write replaces it
        return default


def write_link_json(name: str, value) -> None:
    path = link_file(name)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    retry_while_busy(lambda: os.replace(tmp, path))


def link_mtime(name: str) -> float:
    try:
        return link_file(name).stat().st_mtime
    except OSError:
        return 0.0


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ---------- window state ----------
def write_heartbeat(project: str | None, handled_open_id: str | None) -> None:
    write_link_json(UI_STATE_FILE, {"pid": os.getpid(), "project": project or "", "heartbeat_at": time.time(),
                                    "handled_open_id": handled_open_id or "", "is_closed": False})


def mark_ui_closed() -> None:
    state = read_link_json(UI_STATE_FILE, {})
    state["is_closed"] = True
    write_link_json(UI_STATE_FILE, state)


def read_ui_state() -> dict:
    return read_link_json(UI_STATE_FILE, {})


def is_ui_running() -> bool:
    state = read_ui_state()
    if not state or state.get("is_closed"):
        return False
    return time.time() - float(state.get("heartbeat_at", 0)) < HEARTBEAT_STALE_SECONDS


# ---------- project list ----------
def list_projects() -> list[dict]:
    return read_link_json(PROJECTS_FILE, [])


def add_project(path: str, name: str, by: str = "agent") -> list[dict]:
    """Already listed projects keep their entry (and who added them)."""
    projects = list_projects()
    if any(_same_path(x["path"], path) for x in projects):
        return projects
    projects.append({"path": str(path), "name": name, "added_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "by": by})
    write_link_json(PROJECTS_FILE, projects)
    return projects


# ---------- open requests ----------
def request_open(path: str) -> str:
    request_id = uuid.uuid4().hex[:8]
    write_link_json(OPEN_REQUEST_FILE, {"id": request_id, "path": str(path), "at": time.time()})
    return request_id


def read_open_request() -> dict:
    return read_link_json(OPEN_REQUEST_FILE, {})


def wait_open_handled(request_id: str, timeout_seconds: float) -> bool:
    deadline = time.time() + timeout_seconds
    while True:
        if read_ui_state().get("handled_open_id") == request_id:
            return True
        if time.time() >= deadline:
            return False
        time.sleep(WAIT_POLL_SECONDS)


# ---------- questions ----------
def list_questions(status: str | None = None) -> list[dict]:
    questions = read_link_json(QUESTIONS_FILE, [])
    return [q for q in questions if status is None or q["status"] == status]


def add_question(question: str, options: list[str], allows_text: bool, project: str = "", context: str = "") -> dict:
    card = {"id": uuid.uuid4().hex[:8], "project": project, "context": context, "question": question,
            "options": list(options), "allows_text": bool(allows_text or not options), "status": "pending",
            "answer": "", "asked_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "answered_at": ""}
    questions = list_questions()
    questions.append(card)
    write_link_json(QUESTIONS_FILE, questions[-QUESTIONS_KEPT_MAX:])
    return card


def get_question(question_id: str) -> dict:
    card = next((q for q in list_questions() if q["id"] == question_id), None)
    if card is None:
        raise KeyError(f"question {question_id} not found")
    return card


def answer_question(question_id: str, answer: str) -> dict:
    questions = list_questions()
    card = next((q for q in questions if q["id"] == question_id), None)
    if card is None or card["status"] != "pending":
        raise KeyError(f"question {question_id} not found or already answered")
    card["status"], card["answer"], card["answered_at"] = "answered", answer, time.strftime("%Y-%m-%dT%H:%M:%S")
    write_link_json(QUESTIONS_FILE, questions)
    return card


def wait_answer(question_id: str, timeout_seconds: float) -> dict:
    deadline = time.time() + timeout_seconds
    while True:
        card = get_question(question_id)
        if card["status"] == "answered" or time.time() >= deadline:
            return card
        time.sleep(WAIT_POLL_SECONDS)
