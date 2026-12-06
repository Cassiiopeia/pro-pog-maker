"""MCP server (stdio). Same core API as the UI and CLI; every tool takes the project file path.

claude mcp add pro-pog-maker -- <python> -m pro_pog_maker.agent.mcp_server
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from ..core import api

mcp = MCPServer("pro-pog-maker")


def _p(project: str):
    return api.open_project(project)


@mcp.tool()
def scan_clips(folder: str, game: str = "", events_only: bool = True, limit: int = 20) -> list[dict]:
    """List game clips (GG Moments) in a folder with KILL/DEATH events. Humans usually pick the clip; use this to propose."""
    return api.scan_clips(folder, game=game or None, events_only=events_only, limit=limit)


@mcp.tool()
def create_project(project: str, clip: str, music: str = "", style: str = "") -> dict:
    """Create a project file for one clip (music optional). Returns the compact state."""
    return api.summary(api.create_project(project, clip, music or None, style or None))


@mcp.tool()
def get_project(project: str) -> dict:
    """Compact state: style, trim, volume, locks, title candidates, timeline summary, pending requests, suggestions."""
    return api.summary(_p(project))


@mcp.tool()
def set_fields(project: str, changes: dict, actor: str = "agent", force: bool = False) -> dict:
    """Set dotted paths, e.g. {"music.volume":0.5,"trim.start":20,"style":"B","sync.offset_ms":80,"length_sec":28,
    "layout":"blur","overlay.enabled":false,"title.text":"..."}. Paths locked by the human are skipped and reported."""
    return api.set_fields(_p(project), changes, actor=actor, force=force)


@mcp.tool()
def lock(project: str, path: str, locked: bool = True) -> dict:
    """Lock/unlock a path so auto-sync never overwrites it (human edits lock automatically)."""
    return api.set_lock(_p(project), path, is_locked=locked)


@mcp.tool()
def analyze_clip(project: str) -> dict:
    """Read GG Moments meta (KILL/DEATH times, trigger) or estimate a highlight from audio."""
    return api.analyze_clip(_p(project))


@mcp.tool()
def analyze_music(project: str) -> dict:
    """Detect tempo, beats and drops of music.path."""
    summary = api.music_summary(_p(project))
    summary.pop("path")
    return summary


@mcp.tool()
def recommend_music(limit: int = 10, region: str = "", resolve_urls: bool = False) -> dict:
    """Trending track candidates from public charts (iTunes RSS, optional YouTube API key, local folders)."""
    return api.recommend_music(limit, region or None, resolve_urls=resolve_urls)


@mcp.tool()
def search_music(query: str = "", mood: str = "montage", limit: int = 10) -> dict:
    """Search what is popular NOW for a purpose via YouTube search. mood: montage (mad movie), phonk, kick (hard kick/bass drops), trending (shorts/tiktok viral), korean. Or a free-text query. The human picks; then fetch_music + analyze_music (adds drop, kick_strength, shorts_fit)."""
    return api.search_music(query, mood, limit)


@mcp.tool()
def fetch_music(url: str) -> dict:
    """Download audio for a track the human chose (yt-dlp, personal use). Then set_fields music.path."""
    return {"path": api.fetch_music(url)}


@mcp.tool()
def auto_edit(project: str) -> dict:
    """One shot draft: style/length/title recommendation + drop sync with the current music. Respects locks."""
    return api.auto_edit(_p(project))


@mcp.tool()
def resync(project: str, drop_index: int = -1) -> dict:
    """Recompute drop sync from the CURRENT state. Human-edited values (locked) are preserved. drop_index>=0 picks the n-th ranked drop."""
    return api.resync(_p(project), drop_index if drop_index >= 0 else None)


@mcp.tool()
def get_timeline(project: str) -> dict:
    """Planned segments with output/source times and kill-vs-drop error."""
    return api.timeline_report(_p(project))


@mcp.tool()
def suggest_titles(project: str) -> list[dict]:
    """Template-based assertive title candidates for this clip + style (offline). Changes no other field."""
    return api.title_candidates(_p(project))


@mcp.tool()
def pick_title(project: str, index: int) -> dict:
    """Apply title candidate #index (tag/text/hook)."""
    return api.pick_title(_p(project), index, actor="agent")


@mcp.tool()
def metadata_prompt(project: str, language: str = "ko") -> dict:
    """Prompt for YOUR model: upload title/description/hashtags from the clip facts. Run it, then apply_metadata."""
    return api.metadata_prompt(_p(project), language)


@mcp.tool()
def apply_metadata(project: str, response: str) -> dict:
    """Store your model's JSON answer as upload title/description/tags (bad answers fall back to the template)."""
    return api.apply_metadata(_p(project), response, actor="agent")


@mcp.tool()
def render(project: str, preview: bool = False) -> dict:
    """Render the short (1080x1920 mp4; preview=true gives 540x960 fast)."""
    return {"output": api.render(_p(project), preview=preview)}


@mcp.tool()
def undo(project: str, history_id: str = "") -> dict:
    """Undo the last change (or a given history id)."""
    return api.undo(_p(project), history_id or None)


@mcp.tool()
def get_history(project: str, limit: int = 20) -> list[dict]:
    """Recent changes with actor (human/agent/auto)."""
    return api.recent_history(_p(project), limit)


@mcp.tool()
def get_pending_requests(project: str) -> list[dict]:
    """Requests the human typed in the UI agent panel. Process them, then complete_request."""
    return api.pending_requests(_p(project))


@mcp.tool()
def complete_request(project: str, request_id: str, result: str = "", status: str = "done") -> dict:
    """Mark a request done (shows in the UI activity log)."""
    return api.complete_request(_p(project), request_id, result, status)


@mcp.tool()
def suggest(project: str, text: str, patch: dict | None = None) -> dict:
    """Post a suggestion card to the UI (human accepts/rejects). patch = optional {path: value} applied on accept."""
    return api.add_suggestion(_p(project), text, patch)


@mcp.tool()
def upload_short(project: str, privacy: str = "", publish_at: str = "", confirm_public: bool = False,
                 dry_run: bool = True) -> dict:
    """YouTube upload. Default dry_run only builds the request body. privacy defaults to private; public needs confirm_public=true from the human."""
    return api.upload_short(_p(project), privacy=privacy or None, publish_at=publish_at or None,
                            confirm_public=confirm_public, dry_run=dry_run)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
