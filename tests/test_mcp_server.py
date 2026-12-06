"""The MCP server as an agent sees it: tool list, results, and error messages it can act on."""
import pytest

pytest.importorskip("mcp")
from mcp_client import call_tool, list_tool_names  # noqa: E402

from pro_pog_maker.core import api  # noqa: E402

TOOLS = ["analyze_clip", "analyze_music", "analyze_track", "apply_metadata", "ask_user", "auto_edit", "complete_request",
         "create_project", "fetch_music", "get_answers", "get_history", "get_pending_requests", "get_project",
         "get_timeline", "list_ui_projects", "lock", "metadata_prompt", "open_in_ui", "pick_title", "recommend_clips", "recommend_music",
         "render", "resync", "scan_clips", "search_music", "set_fields", "suggest", "suggest_titles", "undo",
         "upload_short", "wait_answer", "youtube_connect",
         "youtube_status"]


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"")
    return str(api.create_project(tmp_path / "t.pogproject.json", str(clip)).path)


def test_tool_list():
    assert list_tool_names() == TOOLS


def test_locked_path_message_reaches_the_agent(project):
    call_tool("lock", {"project": project, "path": "music.volume"})
    api.set_fields(api.open_project(project), {"music.volume": 0.4}, actor="human")
    is_error, result = call_tool("set_fields", {"project": project, "changes": {"music.volume": 0.9}})
    assert not is_error and "locked by the human" in result["skipped_locked"]["music.volume"]


def test_anticipated_errors_are_readable(project, tmp_path):
    cases = {
        "create_project": {"project": str(tmp_path / "x.json"), "clip": str(tmp_path / "missing.mp4")},
        "scan_clips": {"folder": str(tmp_path / "no-such-folder")},
        "get_history": {"project": project, "limit": 0},
        "fetch_music": {"url": "file:///etc/passwd"},
        "undo": {"project": project},
        "analyze_music": {"project": project},
    }
    expected = {
        "create_project": "File not found",
        "scan_clips": "Folder not found",
        "get_history": "limit must be between 1 and 300",
        "fetch_music": "Expected an http(s) URL",
        "undo": "nothing to undo",
        "analyze_music": "music file not found",
    }
    for name, arguments in cases.items():
        is_error, message = call_tool(name, arguments)
        assert is_error and expected[name] in message, (name, message)


def test_valid_call_returns_the_state(project):
    is_error, state = call_tool("get_project", {"project": project})
    assert not is_error and state["project"] == project and state["style"] == "A"
