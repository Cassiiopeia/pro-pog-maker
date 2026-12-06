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
    from ..core.scan import scan_folder
    cl = scan_folder(folder, game=game or None, with_events_only=events_only, limit=limit)
    return [{"path": x.path, "game": x.game, "date": x.date, "duration": round(x.duration, 1), "trigger": x.trigger,
             "events": [(e.type, round(e.t, 1)) for e in x.events]} for x in cl]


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
    p = _p(project)
    r = p.set_many(changes, actor=actor, force=force)
    p.save()
    return r


@mcp.tool()
def lock(project: str, path: str, locked: bool = True) -> dict:
    """Lock/unlock a path so auto-sync never overwrites it (human edits lock automatically)."""
    p = _p(project)
    (p.lock if locked else p.unlock)(path)
    p.data["revision"] += 1
    p.save()
    return {"locks": p.get("locks")}


@mcp.tool()
def analyze_clip(project: str) -> dict:
    """Read GG Moments meta (KILL/DEATH times, trigger) or estimate a highlight from audio."""
    p = _p(project)
    return api.analyze_clip(p)


@mcp.tool()
def analyze_music(project: str) -> dict:
    """Detect tempo, beats and drops of music.path."""
    p = _p(project)
    m = api.analyze_music_file(p, force=True)
    return {"duration": m["duration"], "tempo": m["tempo"], "drops": m["drops"], "beats": len(m["beats"]),
            "kick_strength": m.get("kick_strength"), "shorts_fit": m.get("shorts_fit")}


@mcp.tool()
def recommend_music(limit: int = 10, region: str = "", resolve_urls: bool = False) -> dict:
    """Trending track candidates from public charts (iTunes RSS, optional YouTube API key, local folders)."""
    from ..music.recommend import recommend_music as rec
    return rec(limit, region or None, resolve_urls=resolve_urls)


@mcp.tool()
def search_music(query: str = "", mood: str = "montage", limit: int = 10) -> dict:
    """Search what is popular NOW for a purpose via YouTube search. mood: montage (mad movie), phonk, kick (hard kick/bass drops), trending (shorts/tiktok viral), korean. Or a free-text query. The human picks; then fetch_music + analyze_music (adds drop, kick_strength, shorts_fit)."""
    from ..music.recommend import search_music as sm
    return sm(query, mood, limit)


@mcp.tool()
def fetch_music(url: str) -> dict:
    """Download audio for a track the human chose (yt-dlp, personal use). Then set_fields music.path."""
    from ..music.recommend import fetch_music as fm
    return {"path": fm(url)}


@mcp.tool()
def auto_edit(project: str) -> dict:
    """One shot draft: style/length/title recommendation + drop sync with the current music. Respects locks."""
    p = _p(project)
    return api.auto_edit(p)


@mcp.tool()
def resync(project: str, drop_index: int = -1) -> dict:
    """Recompute drop sync from the CURRENT state. Human-edited values (locked) are preserved. drop_index>=0 picks the n-th ranked drop."""
    p = _p(project)
    return api.resync(p, drop_index if drop_index >= 0 else None)


@mcp.tool()
def get_timeline(project: str) -> dict:
    """Planned segments with output/source times and kill-vs-drop error."""
    p = _p(project)
    api.plan(p)
    p.save()
    return api.sync_report(p)


@mcp.tool()
def suggest_titles(project: str) -> list[dict]:
    """Template-based assertive title candidates for this clip + style (offline). Changes no other field."""
    return api.title_candidates(_p(project))


@mcp.tool()
def pick_title(project: str, index: int) -> dict:
    """Apply title candidate #index (tag/text/hook)."""
    p = _p(project)
    return api.pick_title(p, index, actor="agent")


@mcp.tool()
def render(project: str, preview: bool = False) -> dict:
    """Render the short (1080x1920 mp4; preview=true gives 540x960 fast)."""
    p = _p(project)
    return {"output": api.render(p, preview=preview)}


@mcp.tool()
def undo(project: str, history_id: str = "") -> dict:
    """Undo the last change (or a given history id)."""
    p = _p(project)
    h = p.undo(history_id or None)
    p.save()
    return h


@mcp.tool()
def get_history(project: str, limit: int = 20) -> list[dict]:
    """Recent changes with actor (human/agent/auto)."""
    return _p(project).get("history")[-limit:]


@mcp.tool()
def get_pending_requests(project: str) -> list[dict]:
    """Requests the human typed in the UI agent panel. Process them, then complete_request."""
    return _p(project).pending_requests()


@mcp.tool()
def complete_request(project: str, request_id: str, result: str = "", status: str = "done") -> dict:
    """Mark a request done (shows in the UI activity log)."""
    p = _p(project)
    r = p.complete_request(request_id, result, status)
    p.save()
    return r


@mcp.tool()
def suggest(project: str, text: str, patch: dict | None = None) -> dict:
    """Post a suggestion card to the UI (human accepts/rejects). patch = optional {path: value} applied on accept."""
    p = _p(project)
    s = p.add_suggestion(text, patch)
    p.save()
    return s


@mcp.tool()
def upload_short(project: str, privacy: str = "", publish_at: str = "", confirm_public: bool = False,
                 dry_run: bool = True) -> dict:
    """YouTube upload. Default dry_run only builds the request body. privacy defaults to private; public needs confirm_public=true from the human."""
    from .upload import upload
    p = _p(project)
    return upload(p, privacy=privacy or None, publish_at=publish_at or None, confirm_public=confirm_public,
                  dry_run=dry_run)


@mcp.tool()
def open_in_ui(project: str, focus: bool = True) -> dict:
    """Show the project in the human's running PRO-POG-MAKER window: listed in its left panel and, with focus,
    opened there. ui_running=false means no window is open (the project is listed for the next start)."""
    return api.open_in_ui(project, should_focus=focus)


@mcp.tool()
def list_ui_projects() -> dict:
    """Projects listed in the window's left panel, the project open there, and whether a window is running."""
    return api.list_ui_projects()


@mcp.tool()
def ask_user(question: str, options: list[str] | None = None, allow_text: bool = True, project: str = "",
             context: str = "") -> dict:
    """Ask the human in the running window (choice buttons + optional free text). context = one line on why.
    Ask only for key decisions (music, style, title), weak recommendations, or conflicts with locked values.
    asked=false / ui_running=false: no window; ask in your own chat. Then get_answers or wait_answer."""
    return api.ask_user(question, options, allows_text=allow_text, project=project, context=context)


@mcp.tool()
def get_answers(question_ids: list[str] | None = None) -> dict:
    """Answered and still pending question cards (all, or the given ids). Does not wait."""
    return api.get_answers(question_ids)


@mcp.tool()
def wait_answer(question_id: str, timeout_seconds: float = 60) -> dict:
    """Wait up to timeout_seconds (max 600) for the answer; status stays pending on timeout."""
    return api.wait_answer(question_id, timeout_seconds)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
