"""CLI and MCP are thin: they parse input and call core.api, and both give the same results."""
import ast
import contextlib
import io
import json
from pathlib import Path

import pytest

from pro_pog_maker import cli
from pro_pog_maker.core.project import Project

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "pro_pog_maker"
ENTRY_POINTS = [PACKAGE / "cli.py", PACKAGE / "agent" / "mcp_server.py", *sorted((PACKAGE / "agent" / "tools").glob("*_tools.py"))]
# Lazy imports that start another entry point are allowed, and the MCP server's own tool and validation modules;
# logic modules are not.
ALLOWED_INTERNAL = {"core", "core.api", "ui.app", "agent.mcp_server", "tools", "validation", "__version__"}


@pytest.mark.parametrize("path", ENTRY_POINTS, ids=lambda p: p.name)
def test_entry_points_import_only_core_api(path):
    imported = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = node.module or ""
            for alias in node.names:
                imported.add(f"{base}.{alias.name}" if base == "core" else base or alias.name)
    imported = {name.lstrip(".") for name in imported}
    assert imported <= ALLOWED_INTERNAL, f"{path.name} bypasses core.api: {sorted(imported - ALLOWED_INTERNAL)}"


def run_cli(*args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = cli.main(list(args))
    return code, json.loads(buffer.getvalue())


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    path = tmp_path / "t.pogproject.json"
    code, _ = run_cli("new", str(path), "--clip", str(tmp_path / "clip.mp4"))
    assert code == 0
    return path


def test_cli_human_edit_locks_and_agent_is_skipped(project):
    run_cli("set", str(project), "music.volume=0.5", "--actor", "human")
    code, result = run_cli("set", str(project), "music.volume=0.9")
    assert code == 0 and "music.volume" in result["skipped_locked"]
    assert Project.load(project).get("music.volume") == 0.5


def test_cli_lock_unlock_bumps_revision(project):
    before = Project.load(project).get("revision")
    _, locked = run_cli("lock", str(project), "style")
    _, unlocked = run_cli("unlock", str(project), "style")
    assert "style" in locked["locks"] and "style" not in unlocked["locks"]
    assert Project.load(project).get("revision") == before + 2


def test_cli_unknown_path_is_a_json_error(project):
    code, result = run_cli("set", str(project), "nope.x=1")
    assert code == 1 and result["error"] == "KeyError"


def test_mcp_matches_cli_for_requests(project):
    pytest.importorskip("mcp")
    from mcp_client import call_tool
    _, request = run_cli("request", str(project), "shorter please")
    _, pending = call_tool("get_pending_requests", {"project": str(project)})
    assert [r["id"] for r in pending] == [request["id"]]
    _, done = call_tool("complete_request", {"project": str(project), "request_id": request["id"], "result": "ok"})
    assert done["status"] == "done" and run_cli("requests", str(project))[1] == []
