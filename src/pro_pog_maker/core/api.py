"""Core operations on a project. UI, CLI and the MCP server all call these (and nothing else).

CLI and MCP import only this module: LockedError is re-exported for their error handling.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Callable

from ..config import load_config, preset_for_game, save_config
from .clip_folder import detect_clips_dir
from .meta import ClipInfo, read_clip
from .project import LockedError, Project  # noqa: F401  (LockedError: re-export)
from .recommend import clip_score, recommend_style, suggest_titles, default_description
from .timeline import Timeline, plan_timeline, kill_frame_error
from . import ui_link


# ---------- project lifecycle ----------
def create_project(path: str | Path, clip: str, music: str | None = None, style: str | None = None,
                   name: str | None = None, actor: str = "agent") -> Project:
    path = Path(path)
    if path.suffix != ".json":
        path = path.with_suffix(".pogproject.json")
    p = Project.create(path, name=name or Path(clip).stem)
    cfg = load_config()
    p.set("clip.path", str(clip), actor="system", record=False)
    p.set("layout", cfg.get("layout", "template"), actor="system", record=False)
    ov = dict(cfg["overlay"])
    p.set("overlay", ov, actor="system", record=False)
    if music:
        p.set("music.path", str(music), actor=actor, record=False)
    if style:
        p.set("style", style.upper(), actor=actor, summary=f"style -> {style.upper()} (explicit)")
        p.lock("style")   # an explicit style is a decision: auto_edit must not replace it
    p.log(f"project created for {Path(clip).name}")
    p.save()
    return p


def open_project(path: str | Path) -> Project:
    try:
        return Project.load(path)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"not a project file (*.pogproject.json): {path}; "
                         "for an audio file use analyze_track / analyze-track") from error


# ---------- analysis ----------
def analyze_clip(p: Project) -> dict:
    path = p.get("clip.path")
    if not path or not Path(path).exists():
        raise FileNotFoundError(f"clip not found: {path}")
    info = read_clip(path)
    p.set_derived("analysis.clip", info.to_dict())
    try:
        from .scenes import detect_scenes, edit_window
        start, end = edit_window([e.t for e in info.kills], info.duration)
        p.set_derived("analysis.scenes", detect_scenes(path, start=start, end=end))
    except Exception as e:  # scene cuts are advisory; never block analysis
        p.set_derived("analysis.scenes", {"engine": None, "cuts": [], "error": f"{type(e).__name__}: {e}"[:200]})
    p.set_derived("analysis.style_reco", recommend_style(info))
    p.save()
    return p.get("analysis.clip")


def clip_info(p: Project) -> ClipInfo:
    d = p.get("analysis.clip")
    if not d:
        analyze_clip(p)
        d = p.get("analysis.clip")
    return ClipInfo.from_dict(d)


def _analyze_audio(path: str) -> dict:
    """Full analysis of one audio file plus shorts_fit (from tempo, top drop and kick strength)."""
    from ..music.analyze import analyze_music
    from ..music.recommend import shorts_fit
    a = analyze_music(path).to_dict()
    top = a["drops"][0] if a["drops"] else None
    a["shorts_fit"] = shorts_fit(a["tempo"], top and top["score"], top and top["time"], a.get("kick_strength"))
    return a


MUSIC_SUMMARY_KEYS = ("path", "duration", "tempo", "drops", "kick_strength", "shorts_fit")


def analyze_track(path: str) -> dict:
    """Analyse a candidate track before it is chosen (no project): same fields as music_summary."""
    if not Path(path).is_file():
        raise FileNotFoundError(f"audio file not found: {path}")
    analysis = _analyze_audio(str(path))
    return {key: analysis.get(key) for key in MUSIC_SUMMARY_KEYS} | {"beats": len(analysis["beats"])}


def analyze_music_file(p: Project, force: bool = False) -> dict:
    mp = p.get("music.path")
    if not mp or not Path(mp).exists():
        raise FileNotFoundError(f"music file not found: {mp!r} (set music.path or fetch_music)")
    cur = p.get("analysis.music")
    stamp = os.path.getmtime(mp)
    if cur and not force and cur.get("path") == str(mp) and cur.get("_mtime") == stamp:
        return cur
    a = _analyze_audio(mp)
    a["_mtime"] = stamp
    p.set_derived("analysis.music", a)
    if not p.get("music.title"):
        p.set_derived("music.title", Path(mp).stem)
    p.save()
    return a


def music_summary(p: Project) -> dict:
    """Re-analyse music.path and return what an agent needs (beat list reduced to a count)."""
    analysis = analyze_music_file(p, force=True)
    return {key: analysis.get(key) for key in MUSIC_SUMMARY_KEYS} | {"beats": len(analysis["beats"])}


# ---------- timeline ----------
def plan(p: Project) -> Timeline:
    clip = clip_info(p)
    ma = p.get("analysis.music")
    if not ma:
        ma = analyze_music_file(p)
    tl = plan_timeline(
        clip, ma["beats"], ma["drops"], style=p.get("style", "A"), length_sec=float(p.get("length_sec", 30)),
        trim=(p.get("trim.start"), p.get("trim.end")), offset_ms=float(p.get("sync.offset_ms", 0)),
        drop_index=int(p.get("sync.drop_index", 0)), drop_time=p.get("sync.drop_time"),
        anchor=p.get("clip.anchor"), music_duration=ma.get("duration"), intro=p.get("intro", "hook"),
    )
    p.set_derived("analysis.timeline", tl.to_dict())
    return tl


def timeline_report(p: Project) -> dict:
    """Plan from the current state, save, and report segments and the kill-vs-drop error."""
    plan(p)
    p.save()
    return sync_report(p)


def sync_report(p: Project) -> dict:
    tl = Timeline.from_dict(p.get("analysis.timeline"))
    err = kill_frame_error(tl, float(p.get("sync.offset_ms", 0)))
    return {"style": tl.style, "total_sec": tl.total, "drop_music_time": tl.drop_music, "drop_out_time": tl.drop_out,
            "music_start": tl.music_start, "kill_vs_drop_error_sec": round(err, 4), "notes": tl.notes,
            "segments": [{"label": s.label, "kind": s.kind, "out": [s.out_start, round(s.out_start + s.out_dur, 3)],
                          "src": [s.src_start, round(s.src_start + s.src_dur, 3)]} for s in tl.segments]}


def auto_edit(p: Project, actor: str = "agent") -> dict:
    """One-shot draft: analyse clip+music, recommend style/length/title, sync to the best drop. Respects locks."""
    notes = []
    clip = clip_info(p)
    reco = recommend_style(clip)
    p.set_derived("analysis.style_reco", reco)
    if not _style_chosen(p) and not p.get("analysis.timeline"):
        p.set("style", reco["style"], actor="auto", summary=f"style -> {reco['style']} ({reco['reason']})")
    if not p.is_locked("length_sec") and not p.get("analysis.timeline"):
        p.set("length_sec", reco["length_sec"], actor="auto", record=False)
    cands = suggest_titles(clip, p.get("style"))
    p.set_derived("title.candidates", cands)
    if cands and not p.is_locked("title") and not p.get("title.text"):
        t = cands[0]
        p.set("title.tag", t["tag"], actor="auto", record=False)
        p.set("title.text", t["text"], actor="auto", record=False)
        p.set("title.hook", t["hook"], actor="auto", record=False)
        p.log(f"title -> {t['tag']} / {t['text']}")
    if p.get("music.path"):
        analyze_music_file(p)
        plan(p)
        rep = sync_report(p)
        p.log(f"auto-edit: style {rep['style']}, {rep['total_sec']}s, drop {rep['drop_music_time']}s, "
              f"kill/drop error {rep['kill_vs_drop_error_sec']}s")
    else:
        notes.append("no music yet: pick one (recommend_music / set music.path) then call auto_edit or resync")
    _ensure_upload_meta(p, clip)
    p.bump_revision()
    p.save()
    return {"style_reco": reco, "notes": notes, "state": summary(p)}


def _style_chosen(p: Project) -> bool:
    """True when a human or agent picked the style (lock, or any non-auto history entry touching it)."""
    if p.is_locked("style"):
        return True
    return any("style" in h["patch"] and h["actor"] not in ("auto", "system") and not h["undone"]
               for h in p.get("history"))


def resync(p: Project, drop_index: int | None = None) -> dict:
    """Recompute drop sync from the CURRENT state: human values (trim, length, volume, offset, style...) stay."""
    if drop_index is not None and not p.is_locked("sync.drop_index"):
        p.set("sync.drop_index", int(drop_index), actor="auto", record=False)
    analyze_music_file(p)
    plan(p)
    rep = sync_report(p)
    kept = [l for l in p.data["locks"]]
    p.log(f"resync: kept human values {kept}; drop {rep['drop_music_time']}s, kill/drop error {rep['kill_vs_drop_error_sec']}s")
    p.bump_revision()
    p.save()
    return {"sync": rep, "kept_locked": kept}


def _ensure_upload_meta(p: Project, clip: ClipInfo):
    if p.is_locked("upload"):
        return
    ov = p.get("overlay", {})
    desc, tags = default_description(p.get("title"), clip, ov.get("handle", ""))
    title = f"{p.get('title.tag', '')} {p.get('title.text', '')}".strip()
    if not p.get("upload.title"):
        p.set_derived("upload.title", (title + " #shorts")[:100])
    if not p.get("upload.description"):
        p.set_derived("upload.description", desc)
    p.set_derived("upload.tags", tags)


def title_candidates(p: Project) -> list[dict]:
    """Title candidates for the current clip and style. Writes only title.candidates."""
    candidates = suggest_titles(clip_info(p), p.get("style"))
    p.set_derived("title.candidates", candidates)
    p.save()
    return candidates


def pick_title(p: Project, index: int, actor: str = "human") -> dict:
    c = p.get("title.candidates")[index]
    p.set_many({"title.tag": c["tag"], "title.text": c["text"], "title.hook": c["hook"]}, actor=actor,
               summary=f"title -> {c['tag']} / {c['text']}")
    p.set_derived("upload.title", (f"{c['tag']} {c['text']} #shorts")[:100])
    p.save()
    return c


# ---------- upload metadata (LLM prompt the agent runs, see core/social_meta.py) ----------
def metadata_prompt(p: Project, language: str = "ko") -> dict:
    """Prompt for the agent's own LLM: title, description and hashtags for this short. Changes nothing."""
    from . import social_meta
    clip = p.get("analysis.clip") or clip_info(p).to_dict()
    song = p.get("music.title") or ""
    ctx = social_meta.clip_context(clip, p.get("style", "A"), song)
    return {"prompt": social_meta.build_prompt(ctx, language, p.get("overlay.handle", "")),
            "next": "run the prompt with your model, then apply_metadata(response)"}


def apply_metadata(p: Project, response: str, actor: str = "agent") -> dict:
    """Parse the model's answer into upload.title / description / tags. Unusable answers fall back to the
    template title, so upload fields are never left empty. Human-locked upload fields are kept."""
    from . import social_meta
    clip = clip_info(p)
    try:
        meta, error = social_meta.parse_response(response), None
    except ValueError as e:
        title = f"{p.get('title.tag', '')} {p.get('title.text', '')}".strip()
        desc, _tags = default_description(p.get("title") or {}, clip, p.get("overlay.handle", ""))
        meta, error = social_meta.fallback_metadata(title, desc.split("\n")[0], clip.game), str(e)
    handle = p.get("overlay.handle", "")
    description = "\n\n".join(x for x in (meta["description"], handle, " ".join(meta["hashtags"])) if x)
    res = p.set_many({"upload.title": meta["title"], "upload.description": description,
                      "upload.tags": [t.lstrip("#") for t in meta["hashtags"]]},
                     actor=actor, summary=f"upload metadata -> {meta['title']}")
    p.save()
    return {"metadata": meta, "used_fallback": error is not None, "error": error,
            "applied": list(res["applied"]), "skipped_locked": list(res["skipped_locked"])}


# ---------- render ----------
def output_dir(p: Project) -> Path:
    cfg = load_config()
    d = Path(cfg.get("output_dir") or (p.path.parent / "output"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(s: str) -> str:
    s = re.sub(r"[^\w가-힣]+", "_", s, flags=re.UNICODE).strip("_")
    return s[:40] or "short"


def render(p: Project, preview: bool = False, out_path: str | None = None,
           progress: Callable[[float], None] | None = None) -> str:
    from ..render.ffmpeg_render import render_timeline
    tl = plan(p)
    clip = clip_info(p)
    preset = preset_for_game(clip.game)
    cx = float(preset.get("crop", {}).get("center_x", 0.5))
    if not out_path:
        name = _slug(p.get("title.text") or p.get("name"))
        suffix = "_preview" if preview else ""
        out_path = str(output_dir(p) / f"{p.get('name')}_{tl.style}_{name}{suffix}.mp4")
    cfg = load_config()
    render_timeline(
        tl, clip.path, p.get("music.path"), out_path, layout=p.get("layout", "template"), title=p.get("title"),
        overlay=p.get("overlay"), volume=float(p.get("music.volume", 0.9)), fps=int(cfg.get("fps", 60)),
        preview=preview, center_x=cx, progress=progress, encoder=cfg.get("encoder", ""),
        workdir=str(p.path.parent / ".work" / p.path.stem),
    )
    p.set_derived("outputs.preview" if preview else "outputs.render", out_path)
    p.log(f"{'preview' if preview else 'render'} -> {out_path}")
    p.save()
    return out_path


# ---------- edits and human/agent collaboration ----------
def set_fields(p: Project, changes: dict, actor: str = "agent", force: bool = False) -> dict:
    """Apply {dotted.path: value}; paths locked by the human are skipped for agents and reported."""
    result = p.set_many(changes, actor=actor, force=force)
    p.save()
    return result


def set_lock(p: Project, path: str, is_locked: bool = True) -> dict:
    (p.lock if is_locked else p.unlock)(path)
    p.bump_revision()
    p.save()
    return {"locks": p.get("locks")}


def undo(p: Project, history_id: str | None = None) -> dict:
    entry = p.undo(history_id)
    p.save()
    return entry


def recent_history(p: Project, limit: int = 20) -> list[dict]:
    return p.get("history")[-limit:]


def add_request(p: Project, text: str) -> dict:
    request = p.add_request(text)
    p.save()
    return request


def pending_requests(p: Project) -> list[dict]:
    return p.pending_requests()


def complete_request(p: Project, request_id: str, result: str = "", status: str = "done") -> dict:
    request = p.complete_request(request_id, result, status)
    p.save()
    return request


def add_suggestion(p: Project, text: str, patch: dict | None = None) -> dict:
    suggestion = p.add_suggestion(text, patch)
    p.save()
    return suggestion


def resolve_suggestion(p: Project, suggestion_id: str, is_accepted: bool) -> dict:
    suggestion = p.resolve_suggestion(suggestion_id, is_accepted)
    p.save()
    return suggestion


# ---------- clips and music outside a project ----------
def clips_dir(should_save: bool = True) -> dict:
    """The clips folder: config clips_dir, else detected (GG Moments' save path, then common folders) and, with
    should_save, written to config so later starts use it. {"path", "source": config|gg_moments|common_folder},
    or {} when nothing is found."""
    cfg = load_config()
    if cfg.get("clips_dir"):
        return {"path": cfg["clips_dir"], "source": "config"}
    found = detect_clips_dir()
    if found and should_save:
        cfg["clips_dir"] = found["path"]
        save_config(cfg)
    return found


def _clips_folder_or_detected(folder: str | None) -> str:
    if folder:
        return folder
    found = clips_dir()
    if not found:
        raise FileNotFoundError("no clips folder: give one, or set clips_dir in config (GG Moments folder not found)")
    return found["path"]


def find_clips(folder: str | None, game: str | None = None, events_only: bool = False, limit: int | None = None,
               recursive: bool = False) -> list[ClipInfo]:
    """folder None/empty: the clips folder from clips_dir()."""
    from .scan import scan_folder
    return scan_folder(_clips_folder_or_detected(folder), recursive=recursive, game=game, with_events_only=events_only, limit=limit)


def scan_clips(folder: str | None, game: str | None = None, events_only: bool = False, limit: int | None = None,
               recursive: bool = False) -> list[dict]:
    """find_clips as JSON for CLI and MCP (seconds rounded to 0.1)."""
    clips = find_clips(folder, game=game, events_only=events_only, limit=limit, recursive=recursive)
    return [{"path": c.path, "game": c.game, "date": c.date, "duration": round(c.duration, 1), "trigger": c.trigger,
             "events": [(e.type, round(e.t, 1)) for e in c.events]} for c in clips]


def rank_clips(clips: list[ClipInfo]) -> list[tuple[ClipInfo, dict]]:
    """(clip, clip_score) best first; ties -> more kills, then newer."""
    scored = [(c, clip_score(c)) for c in clips]
    return sorted(scored, key=lambda x: (x[1]["score"], len(x[0].kills), x[0].date), reverse=True)


def recommend_clips(folder: str | None = None, limit: int = 10, game: str | None = None,
                    recursive: bool = False) -> list[dict]:
    """The most shorts-worthy clips with events (folder None: clips_dir()), with score, reasons and style."""
    clips = find_clips(folder, game=game, events_only=True, recursive=recursive)
    out = []
    for clip, score in rank_clips(clips)[:limit]:
        style = recommend_style(clip)
        out.append({"path": clip.path, "date": clip.date, "duration": round(clip.duration, 1), "trigger": clip.trigger,
                    "score": score["score"], "reasons": score["reasons"], "style": style["style"],
                    "style_name": style["name"], "events": [(e.type, round(e.t, 1)) for e in clip.events]})
    return out


def probe_clip(path: str) -> dict:
    return read_clip(path).to_dict()


def recommend_music(limit: int = 10, region: str | None = None, resolve_urls: bool = False,
                    analyze_top: int = 0) -> dict:
    """analyze_top=N downloads (fetch_music) and analyses the first N candidates to fill shorts_fit."""
    from ..music.recommend import recommend_music as recommend
    return _analyze_candidates(recommend(limit, region, resolve_urls=resolve_urls or analyze_top > 0), analyze_top)


def search_music(query: str = "", mood: str = "montage", limit: int = 10, analyze_top: int = 0) -> dict:
    """analyze_top=N downloads (fetch_music) and analyses the first N candidates to fill shorts_fit."""
    from ..music.recommend import search_music as search
    return _analyze_candidates(search(query, mood, limit), analyze_top)


def _analyze_candidates(result: dict, analyze_top: int) -> dict:
    """Fill path, tempo, kick_strength, est_drop and shorts_fit of the first analyze_top candidates; a candidate that
    cannot be fetched or decoded keeps null values and gets analysis_error."""
    for candidate in result["candidates"][:max(analyze_top, 0)]:
        try:
            path = candidate.get("path") or fetch_music(candidate["url"])
            summary = analyze_track(path)
        except Exception as error:  # yt-dlp raises its own DownloadError; one bad candidate must not end the list
            candidate["analysis_error"] = f"{type(error).__name__}: {error}"[:200]
            continue
        drops = summary["drops"]
        candidate.update(path=path, tempo=summary["tempo"], kick_strength=summary["kick_strength"],
                         est_drop=drops[0]["time"] if drops else None, shorts_fit=summary["shorts_fit"], analyzed=True)
    return result


def fetch_music(url: str) -> str:
    from ..music.recommend import fetch_music as fetch
    return fetch(url)


def make_demo_music(out_path: str) -> float:
    """Write the synthetic build-up + drop track; returns the drop time in seconds."""
    from ..music.synth import make_demo_track
    return make_demo_track(out_path)


def youtube_status() -> dict:
    """ready (OAuth client present), connected, channel_title; setup_hint when not ready."""
    from ..agent.youtube_auth import youtube_status as read_status
    return read_status()


def connect_youtube(open_browser: bool = True) -> dict:
    """Opens the browser for Google account pick + consent and waits for it (up to 5 minutes)."""
    from ..agent.youtube_auth import connect_youtube as run_connect
    return run_connect(open_browser=open_browser)


def disconnect_youtube() -> dict:
    from ..agent.youtube_auth import disconnect_youtube as run_disconnect
    return run_disconnect()


def upload_short(p: Project, privacy: str | None = None, publish_at: str | None = None, confirm_public: bool = False,
                 dry_run: bool = True) -> dict:
    from ..agent.upload import upload
    return upload(p, privacy=privacy, publish_at=publish_at, confirm_public=confirm_public, dry_run=dry_run)


def doctor() -> dict:
    """Which ffmpeg/ffprobe and video encoder a render would use, where the config lives, and the clips folder."""
    from ..config import config_dir, find_tool
    from ..render.ffmpeg_render import pick_encoder
    ffmpeg = find_tool("ffmpeg")
    return {"ffmpeg": ffmpeg, "ffprobe": find_tool("ffprobe"), "encoder": pick_encoder(ffmpeg),
            "config_dir": str(config_dir()), "clips_dir": clips_dir(should_save=False)}


# ---------- views ----------
def summary(p: Project) -> dict:
    """Compact state for agents (the full document is `p.data`)."""
    tl = p.get("analysis.timeline")
    clip = p.get("analysis.clip") or {}
    return {
        "project": str(p.path), "revision": p.get("revision"), "name": p.get("name"),
        "clip": {"path": p.get("clip.path"), "game": clip.get("game"), "duration": clip.get("duration"),
                 "trigger": clip.get("trigger"), "events": clip.get("events")},
        "style": p.get("style"), "layout": p.get("layout"), "length_sec": p.get("length_sec"),
        "trim": p.get("trim"), "music": p.get("music"), "sync": p.get("sync"), "title": {
            k: v for k, v in p.get("title").items() if k != "candidates"},
        "title_candidates": p.get("title.candidates"), "style_reco": p.get("analysis.style_reco"),
        "overlay": p.get("overlay"), "locks": p.get("locks"),
        "timeline": None if not tl else {"total": tl["total"], "drop_out": tl["drop_out"],
                                         "drop_music": tl["drop_music"], "music_start": tl["music_start"],
                                         "segments": len(tl["segments"]), "notes": tl["notes"]},
        "outputs": p.get("outputs"), "upload": p.get("upload"),
        "pending_requests": p.pending_requests(),
        "open_suggestions": [s for s in p.get("suggestions") if s["status"] == "open"],
    }


# ---------- running UI window (see core/ui_link.py) ----------
ASK_FALLBACK = "no UI window is running: ask the human in your own chat instead"
WAIT_ANSWER_MAX_SECONDS = 600.0
UI_HEARTBEAT_INTERVAL_SECONDS = ui_link.HEARTBEAT_INTERVAL_SECONDS


def open_in_ui(project: str | Path, should_focus: bool = True, wait_seconds: float = 3.0) -> dict:
    """List the project in the running window's left panel and, with should_focus, open it there.
    Without a running window the project is only listed (shown when the window starts)."""
    path = str(Path(project).resolve())
    add_ui_project(path, open_project(path).get("name"))
    is_running = ui_link.is_ui_running()
    is_opened = False
    if should_focus and is_running:
        is_opened = ui_link.wait_open_handled(ui_link.request_open(path), wait_seconds)
    return {"project": path, "listed": True, "ui_running": is_running, "opened": is_opened}


def add_ui_project(project: str | Path, name: str, by: str = "agent") -> list[dict]:
    return ui_link.add_project(str(Path(project).resolve()), name, by)


def list_ui_projects() -> dict:
    is_running = ui_link.is_ui_running()
    projects = [x | {"exists": Path(x["path"]).exists()} for x in ui_link.list_projects()]
    return {"ui_running": is_running, "open_project": ui_link.read_ui_state().get("project") if is_running else "",
            "projects": projects}


def _log_to_project(project: str, line: str):
    if project and Path(project).exists():
        p = open_project(project)
        p.log(line)
        p.save()


def ask_user(question: str, options: list[str] | None = None, allows_text: bool = True, project: str = "",
             context: str = "") -> dict:
    """Show a question card in the running window. Without a window nothing is stored and the caller
    gets ui_running=false (ask in the agent's own chat)."""
    if not ui_link.is_ui_running():
        return {"asked": False, "ui_running": False, "fallback": ASK_FALLBACK}
    project = str(Path(project).resolve()) if project else ""
    card = ui_link.add_question(question, options or [], allows_text, project, context)
    _log_to_project(project, f"[question] {question}")
    return {"asked": True, "ui_running": True, "question": card}


def answer_question(question_id: str, answer: str) -> dict:
    """Log the answer to the project first, then mark the card answered: wait_answer returns on the card, so
    the log line is already saved when the agent continues."""
    card = ui_link.get_question(question_id)
    if card["status"] != "pending":
        raise KeyError(f"question {question_id} not found or already answered")
    _log_to_project(card["project"], f"[answer] {card['question']} -> {answer}")
    return ui_link.answer_question(question_id, answer)


def get_answers(question_ids: list[str] | None = None) -> dict:
    cards = [q for q in ui_link.list_questions() if not question_ids or q["id"] in question_ids]
    return {"answered": [q for q in cards if q["status"] == "answered"],
            "pending": [q for q in cards if q["status"] == "pending"]}


def wait_answer(question_id: str, timeout_seconds: float = 60.0) -> dict:
    """Block until the human answers or the timeout passes (status stays pending)."""
    return ui_link.wait_answer(question_id, min(max(timeout_seconds, 0.0), WAIT_ANSWER_MAX_SECONDS))


def pending_questions() -> list[dict]:
    return ui_link.list_questions("pending")


def ui_heartbeat(project: str | None, handled_open_id: str | None) -> None:
    ui_link.write_heartbeat(project, handled_open_id)


def ui_closed() -> None:
    ui_link.mark_ui_closed()


def take_open_request(handled_open_id: str | None) -> dict | None:
    """The newest open request the window has not handled yet, or None."""
    request = ui_link.read_open_request()
    return request if request and request.get("id") != handled_open_id else None


def ui_link_signature() -> tuple[float, float]:
    """Changes when the project list or the questions change (the window redraws those panels)."""
    return ui_link.link_mtime(ui_link.PROJECTS_FILE), ui_link.link_mtime(ui_link.QUESTIONS_FILE)
