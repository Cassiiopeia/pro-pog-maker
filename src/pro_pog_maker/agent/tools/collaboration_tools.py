"""Human <-> agent queue: requests typed in the UI and suggestion cards the human accepts."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool


def register_collaboration_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def get_pending_requests(project: str) -> list[dict]:
        """Requests the human typed in the UI agent panel. Process them, then complete_request."""
        return api.pending_requests(api.open_project(project))

    @tool
    def complete_request(project: str, request_id: str, result: str = "", status: str = "done") -> dict:
        """Mark a request done (shows in the UI activity log)."""
        return api.complete_request(api.open_project(project), request_id, result, status)

    @tool
    def suggest(project: str, text: str, patch: dict | None = None) -> dict:
        """Post a suggestion card to the UI (human accepts/rejects). patch = optional {path: value} applied on accept."""
        return api.add_suggestion(api.open_project(project), text, patch)
