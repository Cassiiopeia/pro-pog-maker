"""MCP tools grouped by domain; each module exposes register_<domain>_tools(mcp).

Layout ported from conneroisu/vfx-mcp@1f52aff src/vfx_mcp/tools/__init__.py (MIT).
"""
from .collaboration_tools import register_collaboration_tools
from .edit_tools import register_edit_tools
from .music_tools import register_music_tools
from .project_tools import register_project_tools
from .publish_tools import register_publish_tools
from .window_tools import register_window_tools

__all__ = [
    "register_project_tools",
    "register_music_tools",
    "register_edit_tools",
    "register_collaboration_tools",
    "register_publish_tools",
    "register_window_tools",
]
