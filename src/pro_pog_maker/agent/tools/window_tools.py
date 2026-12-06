"""The human's running window: list and open projects there, and ask the human question cards."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool


def register_window_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def open_in_ui(project: str, focus: bool = True) -> dict:
        """Show the project in the human's running PRO-POG-MAKER window: listed in its left panel and, with focus,
        opened there. ui_running=false means no window is open (the project is listed for the next start)."""
        return api.open_in_ui(project, should_focus=focus)

    @tool
    def list_ui_projects() -> dict:
        """Projects listed in the window's left panel, the project open there, and whether a window is running."""
        return api.list_ui_projects()

    @tool
    def ask_user(question: str, options: list[str] | None = None, allow_text: bool = True, project: str = "",
                 context: str = "") -> dict:
        """Ask the human in the running window (choice buttons + optional free text). context = one line on why.
        Ask only for key decisions (music, style, title), weak recommendations, or conflicts with locked values.
        asked=false / ui_running=false: no window; ask in your own chat. Then get_answers or wait_answer."""
        return api.ask_user(question, options, allows_text=allow_text, project=project, context=context)

    @tool
    def get_answers(question_ids: list[str] | None = None) -> dict:
        """Answered and still pending question cards (all, or the given ids). Does not wait."""
        return api.get_answers(question_ids)

    @tool
    def wait_answer(question_id: str, timeout_seconds: float = 60) -> dict:
        """Wait up to timeout_seconds (max 600) for the answer; status stays pending on timeout."""
        return api.wait_answer(question_id, timeout_seconds)
