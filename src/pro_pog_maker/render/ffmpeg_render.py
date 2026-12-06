"""Timeline -> ffmpeg filter graph -> mp4 (1080x1920 final, 540x960 preview)."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from ..config import find_tool
from ..core.timeline import Timeline, Segment
from .layout import get_layout, fit_chain, W0, H0
from .effects import anchored_crop, sway_chain
from .overlay import build_base_overlay, build_hook_overlay


_ENCODERS: dict[str, set] = {}
PREFERRED = ["libx264", "libopenh264", "h264_mf", "h264_nvenc", "h264_qsv", "h264_amf"]


def available_encoders(ff: str) -> set:
    if ff not in _ENCODERS:
        try:
            out = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30).stdout
        except Exception:
            out = ""
        _ENCODERS[ff] = {ln.split()[1] for ln in out.splitlines() if ln.startswith(" V") and len(ln.split()) > 1}
    return _ENCODERS[ff]


def pick_encoder(ff: str, wanted: str = "") -> str:
    """libx264 (GPL ffmpeg) -> libopenh264 (LGPL build bundled with the exe) -> OS/GPU encoders."""
    enc = available_encoders(ff)
    if wanted and wanted in enc:
        return wanted
    for e in PREFERRED:
        if e in enc:
            return e
    return "libx264"


def encoder_args(encoder: str, preview: bool) -> list[str]:
    if encoder == "libx264":
        return ["-c:v", "libx264", "-preset", "ultrafast" if preview else "medium", "-crf", "30" if preview else "19"]
    rate = "3M" if preview else "14M"
    if encoder == "libopenh264":
        return ["-c:v", "libopenh264", "-b:v", rate, "-maxrate", rate, "-profile:v", "high"]
    return ["-c:v", encoder, "-b:v", rate]


def _zoom_expr(seg: Segment) -> str | None:
    ramp = float(seg.fx.get("ramp", 0) or 0)
    punch = float(seg.fx.get("punch", 0) or 0)
    if not ramp and not punch:
        return None
    d = max(seg.out_dur, 0.05)
    return f"(1+{ramp:.4f}*t/{d:.4f})*(1+{punch:.4f}*exp(-9*t))"


def segment_filter(idx: int, seg: Segment, layout: str, fps: int, center_x: float) -> str:
    lay = get_layout(layout)
    _x, _y, ww, wh = lay["win"]
    f = [f"[{idx}:v]setpts=PTS-STARTPTS"]
    if seg.kind == "play" and seg.src_dur > 0:
        sp = seg.src_dur / seg.out_dur
        if abs(sp - 1.0) > 1e-3:
            f.append(f"setpts=PTS/{sp:.5f}")
    f.append(f"fps={fps}")
    f.append(fit_chain(layout, center_x))
    if seg.kind == "reverse":
        sp = seg.src_dur / seg.out_dur
        f.append("reverse")
        f.append(f"setpts=(PTS-STARTPTS)/{sp:.5f}")
        f.append(f"fps={fps}")
    elif seg.kind == "freeze":
        f.append("trim=end_frame=1")
        f.append(f"tpad=stop_mode=clone:stop_duration={seg.out_dur + 0.1:.3f}")
    z = _zoom_expr(seg)
    if z:
        f.append(f"scale=w='trunc({ww}*{z}/2)*2':h='trunc({wh}*{z}/2)*2':eval=frame:flags=bilinear")
        focus = seg.fx.get("focus")          # (cx, cy) the punch-in aims at; default: frame centre
        f.append(anchored_crop(ww, wh, *focus) if focus else f"crop={ww}:{wh}")
    sway = float(seg.fx.get("sway", 0) or 0)
    if sway:
        f.append(sway_chain(ww, wh, strength=sway))
    # Only LGPL filters (the bundled ffmpeg is an LGPL build: no eq/boxblur).
    if seg.fx.get("tension"):
        f.append("hue=s=0.45")
        f.append("curves=preset=medium_contrast")
        f.append("colorlevels=romax=0.95:gomax=0.95:bomax=0.95")
        f.append("colorbalance=rs=0.3:gs=-0.12:bs=-0.15:rm=0.15")
        f.append("vignette=angle=0.9")
    if seg.fx.get("rewind"):
        f.append("hue=s=0.2")
        f.append("curves=preset=medium_contrast")
    f.append(f"tpad=stop_mode=clone:stop_duration=0.2,trim=duration={seg.out_dur:.4f},setpts=PTS-STARTPTS,setsar=1,format=yuv420p")
    fl = float(seg.fx.get("flash", 0) or 0)
    if not fl:
        return ",".join(f) + f"[v{idx}]"
    # flash = white layer at the segment start whose opacity decays (~exp(-9t) look, 0.35 s)
    d = min(0.35, max(seg.out_dur, 0.05))
    return (",".join(f) + f"[pv{idx}];"
            f"color=c=white:s={ww}x{wh}:r={fps}:d={d:.3f},format=rgba,colorchannelmixer=aa={min(fl, 1.0):.3f},"
            f"fade=t=out:st=0:d={d:.3f}:alpha=1[fw{idx}];"
            f"[pv{idx}][fw{idx}]overlay=eof_action=pass:format=auto,format=yuv420p[v{idx}]")


def build_command(tl: Timeline, clip_path: str, music_path: str, out_path: str, *, layout: str = "template",
                  title: dict | None = None, overlay: dict | None = None, volume: float = 0.9,
                  fps: int = 60, preview: bool = False, workdir: str | None = None, center_x: float = 0.5,
                  encoder: str = ""):
    title = title or {}
    overlay = overlay or {}
    wd = Path(workdir or tempfile.mkdtemp(prefix="pogmaker_"))
    wd.mkdir(parents=True, exist_ok=True)
    lay = get_layout(layout)
    scale = 0.5 if preview else 1.0
    W, H = int(W0 * scale), int(H0 * scale)
    if preview:
        fps = min(fps, 30)
    ff = find_tool("ffmpeg")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-progress", "pipe:1", "-nostats"]
    fgs = []
    n = len(tl.segments)
    for i, s in enumerate(tl.segments):
        if s.kind == "freeze":
            cmd += ["-ss", f"{s.src_start:.4f}", "-t", "0.5", "-i", clip_path]
        else:
            cmd += ["-ss", f"{s.src_start:.4f}", "-t", f"{s.src_dur + 0.25:.4f}", "-i", clip_path]
        fgs.append(segment_filter(i, s, layout, fps, center_x))
    mi = n
    cmd += ["-i", music_path]
    labels = "".join(f"[v{i}]" for i in range(n))
    fgs.append(f"{labels}concat=n={n}:v=1:a=0[game]")
    x, y, ww, wh = lay["win"]
    if lay["bg"] == "blur":
        fgs.append("[game]split[ga][gb]")
        fgs.append(f"[ga]scale={W0}:{H0}:force_original_aspect_ratio=increase,crop={W0}:{H0},gblur=sigma=28,"
                   f"colorlevels=romax=0.82:gomax=0.82:bomax=0.82,hue=s=1.2[bg]")
        fgs.append(f"[bg][gb]overlay={x}:{y}[comp]")
    elif lay["bg"] == "black":
        fgs.append(f"color=c=black:s={W0}x{H0}:r={fps}:d={tl.total + 0.5:.3f}[bg]")
        fgs.append(f"[bg][game]overlay={x}:{y}:shortest=1[comp]")
    else:
        fgs.append("[game]null[comp]")
    cur = "comp"
    k = mi + 1
    show_overlay = bool(title.get("tag") or title.get("text") or overlay.get("enabled", True))
    if show_overlay:
        base_png = build_base_overlay(title.get("tag", ""), title.get("text", ""), overlay, str(wd / "overlay.png"),
                                      tag_box=overlay.get("tag_box", False))
        cmd += ["-i", base_png]
        fgs.append(f"[{cur}][{k}:v]overlay=0:0[o1]")
        cur, k = "o1", k + 1
    if title.get("hook"):
        hook_png = build_hook_overlay(title["hook"], str(wd / "hook.png"), overlay)
        cmd += ["-i", hook_png]
        he = min(tl.segments[0].out_dur + tl.segments[1].out_dur + 0.6, 3.0) if n > 1 else 1.5
        fgs.append(f"[{cur}][{k}:v]overlay=0:0:enable='lt(t,{he:.3f})'[o2]")
        cur, k = "o2", k + 1
    if preview:
        fgs.append(f"[{cur}]scale={W}:{H}:flags=bilinear[vout]")
    else:
        fgs.append(f"[{cur}]null[vout]")
    fade = min(0.9, tl.total / 4)
    fgs.append(f"[{mi}:a]atrim=start={tl.music_start:.4f}:duration={tl.total:.4f},asetpts=PTS-STARTPTS,"
               f"volume={volume:.3f},afade=t=out:st={max(tl.total - fade, 0):.3f}:d={fade:.3f},aresample=48000[aout]")
    script = wd / "graph.txt"
    script.write_text(";\n".join(fgs), encoding="utf-8")
    cmd += ["-/filter_complex", str(script), "-map", "[vout]", "-map", "[aout]", "-t", f"{tl.total:.3f}",
            *encoder_args(pick_encoder(ff, encoder), preview), "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_path]
    return cmd


def render_timeline(tl: Timeline, clip_path: str, music_path: str, out_path: str,
                    progress: Callable[[float], None] | None = None, **kw) -> str:
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = build_command(tl, clip_path, music_path, out_path, **kw)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    err_chunks: list[str] = []
    import threading
    t = threading.Thread(target=lambda: err_chunks.append(p.stderr.read()), daemon=True)
    t.start()
    for line in p.stdout:
        if line.startswith("out_time_us=") and progress:
            try:
                progress(min(1.0, int(line.split("=")[1]) / 1e6 / max(tl.total, 0.1)))
            except ValueError:
                pass
    rc = p.wait()
    t.join(timeout=5)
    if rc != 0:
        raise RuntimeError("ffmpeg failed:\n" + "".join(err_chunks)[-3000:])
    return out_path
