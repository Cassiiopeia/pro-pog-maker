"""Music: analyse the project's track, recommend, search and fetch candidates."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ...core import api
from ..validation import agent_tool, validate_file_path, validate_range, validate_web_url


def register_music_tools(mcp: MCPServer) -> None:
    tool = agent_tool(mcp)

    @tool
    def analyze_music(project: str) -> dict:
        """Detect tempo, beats and drops of music.path."""
        summary = api.music_summary(api.open_project(project))
        summary.pop("path")
        return summary

    @tool
    def analyze_track(path: str) -> dict:
        """Analyse a candidate audio file before it is chosen (no project): tempo, drops, kick_strength, shorts_fit.
        Use it on each fetched candidate to compare them."""
        validate_file_path(path)
        return api.analyze_track(path)

    @tool
    def recommend_music(limit: int = 10, region: str = "", resolve_urls: bool = False) -> dict:
        """Trending track candidates from public charts (iTunes RSS, optional YouTube API key, local folders)."""
        validate_range(limit, 1, 50, "limit")
        return api.recommend_music(limit, region or None, resolve_urls=resolve_urls)

    @tool
    def search_music(query: str = "", mood: str = "montage", limit: int = 10) -> dict:
        """Search what is popular NOW for a purpose via YouTube search. mood: montage (mad movie), phonk, kick (hard kick/bass drops), trending (shorts/tiktok viral), korean. Or a free-text query. The human picks; then fetch_music + analyze_music (adds drop, kick_strength, shorts_fit)."""
        validate_range(limit, 1, 50, "limit")
        return api.search_music(query, mood, limit)

    @tool
    def fetch_music(url: str) -> dict:
        """Download audio for a track the human chose (yt-dlp, personal use). Then set_fields music.path."""
        return {"path": api.fetch_music(validate_web_url(url))}
