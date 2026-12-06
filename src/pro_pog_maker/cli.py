"""pro-pog-maker CLI. Every UI action has a CLI twin; all of them print JSON (agent friendly)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import api


def _out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _val(s: str):
    try:
        return json.loads(s)
    except Exception:
        return s


def _proj(a) -> api.Project:
    return api.open_project(a.project)


def main(argv=None):
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")   # Windows cp949 consoles choke on titles
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="pro-pog-maker", description="PRO-POG-MAKER: game clip -> beat-drop 9:16 short")
    from . import __version__
    ap.add_argument("--version", action="version", version=f"PRO-POG-MAKER {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def P(name, help, project=True):
        sp = sub.add_parser(name, help=help)
        if project:
            sp.add_argument("project", help="project file (*.pogproject.json)")
        return sp

    s = sub.add_parser("make", help="one shot: clip + music -> project -> auto edit -> render")
    s.add_argument("clip"); s.add_argument("--music", required=True)
    s.add_argument("--style", choices=list("ABC")); s.add_argument("--length", type=float)
    s.add_argument("--project"); s.add_argument("--out"); s.add_argument("--preview", action="store_true")
    s.add_argument("--no-render", action="store_true")

    s = sub.add_parser("recommend-clips", help="clips ranked by shorts-worthiness (score, reasons, style)")
    s.add_argument("folder", nargs="?"); s.add_argument("--limit", type=int, default=10); s.add_argument("--game")
    s = sub.add_parser("scan", help="list clips in a folder (default: clips_dir, or the GG Moments folder)")
    s.add_argument("folder", nargs="?")
    s.add_argument("--game"); s.add_argument("--limit", type=int, default=30)
    s.add_argument("--events-only", action="store_true"); s.add_argument("--recursive", action="store_true")
    s = sub.add_parser("probe", help="read one clip's metadata"); s.add_argument("clip")

    s = P("new", "create a project"); s.add_argument("--clip", required=True); s.add_argument("--music")
    s.add_argument("--style", choices=list("ABC"))
    P("show", "compact project state")
    s = P("set", "set values: path=value (JSON ok); human edits lock the path")
    s.add_argument("assign", nargs="+"); s.add_argument("--actor", default="agent", choices=["agent", "human"])
    s.add_argument("--force", action="store_true")
    s = P("lock", "lock a path"); s.add_argument("path")
    s = P("unlock", "unlock a path"); s.add_argument("path")
    P("analyze-clip", "read GG meta / estimate highlight")
    P("analyze-music", "beats, drops of the project's music")
    s = sub.add_parser("analyze-track", help="beats, drops, kick, shorts_fit of an audio file (compare candidates)")
    s.add_argument("audio", nargs="+")
    P("auto", "auto edit draft (style, titles, drop sync)")
    s = P("resync", "re-sync drop from the current (human-edited) state"); s.add_argument("--drop-index", type=int)
    P("timeline", "show planned segments + sync error")
    P("titles", "title candidates")
    s = P("pick-title", "choose a title candidate"); s.add_argument("index", type=int)
    s = P("render", "render mp4"); s.add_argument("--preview", action="store_true"); s.add_argument("--out")
    s = P("undo", "undo last (or given) change"); s.add_argument("--id")
    s = P("request", "human -> agent request"); s.add_argument("text")
    P("requests", "pending requests")
    s = P("complete-request", "mark request done"); s.add_argument("id"); s.add_argument("--result", default="")
    s = P("suggest", "agent -> human suggestion card"); s.add_argument("text"); s.add_argument("--patch")
    s = P("resolve-suggestion", "accept/reject"); s.add_argument("id"); s.add_argument("--reject", action="store_true")
    s = P("upload", "YouTube upload (dry-run by default)")
    s.add_argument("--go", action="store_true", help="really upload (needs OAuth)")
    s.add_argument("--privacy", choices=["private", "unlisted", "public"]); s.add_argument("--publish-at")
    s.add_argument("--yes-public", action="store_true")
    s = sub.add_parser("auth", help="connect a YouTube account (browser sign-in, no files to set up)")
    s.add_argument("service", choices=["youtube"])
    s.add_argument("--status", action="store_true", help="only show the connection state")
    s.add_argument("--disconnect", action="store_true", help="revoke and forget the connected account")
    s.add_argument("--no-browser", action="store_true", help="print the sign-in URL to stderr instead of opening a browser")

    s = sub.add_parser("recommend-music", help="trending track candidates")
    s.add_argument("--limit", type=int, default=10); s.add_argument("--region"); s.add_argument("--resolve", action="store_true")
    s.add_argument("--analyze-top", type=int, default=0, help="download + analyse the first N (fills shorts_fit)")
    s = sub.add_parser("search-music", help="search what is popular now (mad movie / kick / trending / phonk / korean)")
    s.add_argument("--mood", default="montage"); s.add_argument("--query", default=""); s.add_argument("--limit", type=int, default=10)
    s.add_argument("--analyze-top", type=int, default=0, help="download + analyse the first N (fills shorts_fit)")
    s = sub.add_parser("fetch-music", help="download audio from a URL (yt-dlp, personal use)"); s.add_argument("url")
    s = sub.add_parser("demo-music", help="write a synthetic build-up+drop test track"); s.add_argument("out")
    sub.add_parser("ui", help="open the UI").add_argument("project", nargs="?")
    s = P("open-in-ui", "list the project in the running window and open it there")
    s.add_argument("--list-only", action="store_true", help="add to the window's project list without opening")
    sub.add_parser("ui-projects", help="projects listed in the window + whether a window is running")
    s = sub.add_parser("ask", help="agent -> human question card in the running window")
    s.add_argument("question"); s.add_argument("--option", action="append", default=[], help="repeat for each choice")
    s.add_argument("--no-text", action="store_true", help="choices only, no free-text answer")
    s.add_argument("--project", default=""); s.add_argument("--context", default="", help="one line: why you ask")
    s = sub.add_parser("answers", help="answered and pending questions"); s.add_argument("--id", action="append")
    s = sub.add_parser("wait-answer", help="wait for the human's answer"); s.add_argument("id")
    s.add_argument("--timeout", type=float, default=60.0, help="seconds")
    sub.add_parser("mcp", help="run the MCP server (stdio)")
    sub.add_parser("doctor", help="show which ffmpeg/ffprobe/encoder and clips folder will be used")

    a = ap.parse_args(argv)
    try:
        return _run(a)
    except api.LockedError as e:
        _out({"error": "locked", "detail": str(e)})
        return 3
    except Exception as e:
        _out({"error": type(e).__name__, "detail": str(e)})
        return 1


def _run(a) -> int:
    c = a.cmd
    if c == "make":
        proj = Path(a.project or (Path(a.clip).with_suffix("").name + ".pogproject.json"))
        p = api.create_project(proj, a.clip, a.music, a.style)
        if a.length:
            api.set_fields(p, {"length_sec": a.length})
        res = api.auto_edit(p)
        out = None
        if not a.no_render:
            out = api.render(p, preview=a.preview, out_path=a.out)
        _out({"project": str(proj), "render": out, "state": res["state"], "sync": api.sync_report(p)})
    elif c == "recommend-clips":
        _out(api.recommend_clips(a.folder, limit=a.limit, game=a.game))
    elif c == "scan":
        _out(api.scan_clips(a.folder, game=a.game, events_only=a.events_only, limit=a.limit, recursive=a.recursive))
    elif c == "probe":
        _out(api.probe_clip(a.clip))
    elif c == "new":
        p = api.create_project(a.project, a.clip, a.music, a.style)
        _out(api.summary(p))
    elif c == "show":
        _out(api.summary(_proj(a)))
    elif c == "set":
        changes = dict(assignment.split("=", 1) for assignment in a.assign)
        _out(api.set_fields(_proj(a), {path: _val(value) for path, value in changes.items()}, actor=a.actor,
                            force=a.force))
    elif c in ("lock", "unlock"):
        _out(api.set_lock(_proj(a), a.path, is_locked=c == "lock"))
    elif c == "analyze-clip":
        p = _proj(a); _out(api.analyze_clip(p))
    elif c == "analyze-track":
        _out([api.analyze_track(path) for path in a.audio] if len(a.audio) > 1 else api.analyze_track(a.audio[0]))
    elif c == "analyze-music":
        _out(api.music_summary(_proj(a)))
    elif c == "auto":
        p = _proj(a); _out(api.auto_edit(p))
    elif c == "resync":
        p = _proj(a); _out(api.resync(p, a.drop_index))
    elif c == "timeline":
        _out(api.timeline_report(_proj(a)))
    elif c == "titles":
        p = _proj(a); _out(p.get("title.candidates"))
    elif c == "pick-title":
        p = _proj(a); _out(api.pick_title(p, a.index, actor="agent"))
    elif c == "render":
        p = _proj(a); _out({"output": api.render(p, preview=a.preview, out_path=a.out)})
    elif c == "undo":
        _out(api.undo(_proj(a), a.id))
    elif c == "request":
        _out(api.add_request(_proj(a), a.text))
    elif c == "requests":
        _out(api.pending_requests(_proj(a)))
    elif c == "complete-request":
        _out(api.complete_request(_proj(a), a.id, a.result))
    elif c == "suggest":
        _out(api.add_suggestion(_proj(a), a.text, json.loads(a.patch) if a.patch else None))
    elif c == "resolve-suggestion":
        _out(api.resolve_suggestion(_proj(a), a.id, is_accepted=not a.reject))
    elif c == "upload":
        _out(api.upload_short(_proj(a), privacy=a.privacy, publish_at=a.publish_at, confirm_public=a.yes_public,
                              dry_run=not a.go))
    elif c == "auth":
        if a.status:
            _out(api.youtube_status())
        elif a.disconnect:
            _out(api.disconnect_youtube())
        else:
            _out(api.connect_youtube(open_browser=not a.no_browser))
    elif c == "recommend-music":
        _out(api.recommend_music(a.limit, a.region, resolve_urls=a.resolve, analyze_top=a.analyze_top))
    elif c == "search-music":
        _out(api.search_music(a.query, a.mood, a.limit, analyze_top=a.analyze_top))
    elif c == "fetch-music":
        _out({"path": api.fetch_music(a.url)})
    elif c == "demo-music":
        _out({"path": a.out, "drop_time": api.make_demo_music(a.out)})
    elif c == "ui":
        from .ui.app import main as ui_main
        return ui_main([a.project] if a.project else [])
    elif c == "open-in-ui":
        _out(api.open_in_ui(a.project, should_focus=not a.list_only))
    elif c == "ui-projects":
        _out(api.list_ui_projects())
    elif c == "ask":
        _out(api.ask_user(a.question, a.option, allows_text=not a.no_text, project=a.project, context=a.context))
    elif c == "answers":
        _out(api.get_answers(a.id))
    elif c == "wait-answer":
        _out(api.wait_answer(a.id, a.timeout))
    elif c == "doctor":
        _out(api.doctor())
    elif c == "mcp":
        from .agent.mcp_server import main as mcp_main
        mcp_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
