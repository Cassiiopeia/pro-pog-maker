"""Editing: set fields, locks, auto edit and resync, timeline, titles, undo and history."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool, validate_range


def register_edit_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def set_fields(project: str, changes: dict, actor: str = "agent", force: bool = False) -> dict:
        """Set dotted paths, e.g. {"music.volume":0.5,"trim.start":20,"style":"B","sync.offset_ms":80,"length_sec":28,
        "layout":"blur","overlay.enabled":false,"title.text":"..."}. Paths locked by the human are skipped and reported."""
        return api.set_fields(api.open_project(project), changes, actor=actor, force=force)

    @tool
    def lock(project: str, path: str, locked: bool = True) -> dict:
        """Lock/unlock a path so auto-sync never overwrites it (human edits lock automatically)."""
        return api.set_lock(api.open_project(project), path, is_locked=locked)

    @tool
    def auto_edit(project: str) -> dict:
        """One shot draft: style/length/title recommendation + drop sync with the current music. Respects locks."""
        return api.auto_edit(api.open_project(project))

    @tool
    def resync(project: str, drop_index: int = -1) -> dict:
        """Recompute drop sync from the CURRENT state. Human-edited values (locked) are preserved. drop_index>=0 picks the n-th ranked drop."""
        return api.resync(api.open_project(project), drop_index if drop_index >= 0 else None)

    @tool
    def get_timeline(project: str) -> dict:
        """Planned segments with output/source times and kill-vs-drop error."""
        return api.timeline_report(api.open_project(project))

    @tool
    def suggest_titles(project: str) -> list[dict]:
        """Template-based assertive title candidates for this clip + style (offline). Changes no other field."""
        return api.title_candidates(api.open_project(project))

    @tool
    def pick_title(project: str, index: int) -> dict:
        """Apply title candidate #index (tag/text/hook)."""
        return api.pick_title(api.open_project(project), index, actor="agent")

    @tool
    def metadata_prompt(project: str, language: str = "ko") -> dict:
        """Prompt for YOUR model: upload title/description/hashtags from the clip facts. Run it, then apply_metadata."""
        return api.metadata_prompt(api.open_project(project), language)

    @tool
    def apply_metadata(project: str, response: str) -> dict:
        """Store your model's JSON answer as upload title/description/tags (bad answers fall back to the template)."""
        return api.apply_metadata(api.open_project(project), response, actor="agent")

    @tool
    def undo(project: str, history_id: str = "") -> dict:
        """Undo the last change (or a given history id)."""
        return api.undo(api.open_project(project), history_id or None)

    @tool
    def get_history(project: str, limit: int = 20) -> list[dict]:
        """Recent changes with actor (human/agent/auto)."""
        validate_range(limit, 1, 300, "limit")
        return api.recent_history(api.open_project(project), limit)
