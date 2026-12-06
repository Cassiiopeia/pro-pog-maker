"""Clips and project files: scan, create, read state, analyse the clip."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool, validate_directory, validate_file_path, validate_range


def register_project_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def scan_clips(folder: str = "", game: str = "", events_only: bool = True, limit: int = 20) -> list[dict]:
        """List game clips (GG Moments) in a folder with KILL/DEATH events. Humans usually pick the clip; use this to propose.
        folder empty: the configured clips folder, else the GG Moments save folder."""
        if folder:
            validate_directory(folder)
        validate_range(limit, 1, 500, "limit")
        return api.scan_clips(folder, game=game or None, events_only=events_only, limit=limit)

    @tool
    def recommend_clips(folder: str = "", limit: int = 10, game: str = "") -> list[dict]:
        """Clips ranked by how well they fit a short (score 0..100: multikill, death -> kill reversal, low-health
        kill), with reasons and the recommended style. folder empty: the configured or GG Moments folder."""
        if folder:
            validate_directory(folder)
        validate_range(limit, 1, 100, "limit")
        return api.recommend_clips(folder or None, limit=limit, game=game or None)

    @tool
    def create_project(project: str, clip: str, music: str = "", style: str = "") -> dict:
        """Create a project file for one clip (music optional). Returns the compact state."""
        validate_file_path(clip)
        if music:
            validate_file_path(music)
        return api.summary(api.create_project(project, clip, music or None, style or None))

    @tool
    def get_project(project: str) -> dict:
        """Compact state: style, trim, volume, locks, title candidates, timeline summary, pending requests, suggestions."""
        return api.summary(api.open_project(project))

    @tool
    def analyze_clip(project: str) -> dict:
        """Read GG Moments meta (KILL/DEATH times, trigger) or estimate a highlight from audio."""
        return api.analyze_clip(api.open_project(project))
