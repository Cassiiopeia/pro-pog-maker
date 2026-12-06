"""Scene change (hard cut) detection in a game clip.

Engine 1 (extra `scenes`): PySceneDetect, BSD-3-Clause, https://github.com/Breakthrough/PySceneDetect,
used as a library through `SceneManager` + `ContentDetector`. See THIRD_PARTY.md.
Engine 2 (always available): ffmpeg's `select='gt(scene,T)'` score, so the app works without the extra.
The ffmpeg score is brightness-driven: it misses a cut between two shots of similar brightness but
different hue (red -> green), which PySceneDetect's HSV content score catches (tests/test_scenes.py).

Speed: OpenCV decodes 1080p60 on one thread (~21 s for a 60 s GG clip). PySceneDetect therefore runs on a
small proxy that ffmpeg (multi-threaded) cuts from the analysed window only: ~9 s for a whole 60 s clip,
less for the kill window. Cut times are mapped back to clip time.

Cuts tell the editor where the picture jumps (death cam, respawn, replay, alt-tab), so a highlight
segment should not straddle one.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile

from ..config import find_tool

# ContentDetector default; game footage with fast camera pans needs a higher value than film.
DEFAULT_THRESHOLD = 27.0
FFMPEG_SCENE_THRESHOLD = 0.3
PROXY_WIDTH = 320
_PTS_RE = re.compile(r"pts_time:([0-9.]+)")


def _window_args(start: float | None, end: float | None) -> list[str]:
    args: list[str] = []
    if start:
        args += ["-ss", f"{start:.3f}"]
    if end is not None:
        args += ["-t", f"{max(end - (start or 0.0), 0.1):.3f}"]
    return args


def _make_proxy(path: str, start: float | None, end: float | None, out: str) -> str:
    subprocess.run(
        [find_tool("ffmpeg"), "-v", "error", "-y", *_window_args(start, end), "-i", path, "-an",
         "-vf", f"scale={PROXY_WIDTH}:-2", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-g", "1", out],
        check=True, capture_output=True, timeout=600,
    )
    return out


def _scenedetect_cuts(path: str, threshold: float, min_scene_sec: float, start: float | None,
                      end: float | None) -> list[float]:
    from scenedetect import ContentDetector, SceneManager, open_video

    with tempfile.TemporaryDirectory(prefix="pogmaker_scenes_") as tmp:
        proxy = _make_proxy(path, start, end, os.path.join(tmp, "proxy.mp4"))
        video = open_video(proxy)
        fps = float(video.frame_rate or 30.0)
        manager = SceneManager()
        manager.auto_downscale = False  # the proxy is already small
        manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=max(1, int(round(min_scene_sec * fps)))))
        manager.detect_scenes(video)
        scenes = manager.get_scene_list()
        del video  # release the file handle before the temp dir is removed (Windows)

    def seconds(tc) -> float:  # `seconds` property since 0.7, get_seconds() before
        return float(tc.seconds) if hasattr(type(tc), "seconds") else float(tc.get_seconds())

    # scene i starts at a cut, except the first one which starts at the window start
    return [round(seconds(s) + (start or 0.0), 3) for s, _e in scenes[1:]]


def _ffmpeg_cuts(path: str, scene_threshold: float, min_scene_sec: float, start: float | None,
                 end: float | None) -> list[float]:
    proc = subprocess.run(
        [find_tool("ffmpeg"), "-hide_banner", "-nostats", *_window_args(start, end), "-i", path, "-an",
         "-vf", f"select='gt(scene,{scene_threshold})',showinfo", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
    )
    times = [float(m.group(1)) + (start or 0.0) for m in _PTS_RE.finditer(proc.stderr)]
    out: list[float] = []
    for t in sorted(times):
        if not out or t - out[-1] >= min_scene_sec:
            out.append(round(t, 3))
    return out


def detect_scenes(path: str, threshold: float = DEFAULT_THRESHOLD, min_scene_sec: float = 0.5,
                  engine: str = "auto", start: float | None = None, end: float | None = None) -> dict:
    """Return {"engine": "pyscenedetect"|"ffmpeg", "cuts": [clip seconds, ...], "window": [start, end]}.

    engine="auto" uses PySceneDetect when installed (pip install pro-pog-maker[scenes]) and ffmpeg otherwise.
    start/end limit the analysis to the part of the clip the edit can use.
    """
    window = [start, end]
    if engine in ("auto", "pyscenedetect"):
        try:
            cuts = _scenedetect_cuts(str(path), threshold, min_scene_sec, start, end)
            return {"engine": "pyscenedetect", "cuts": cuts, "window": window}
        except ImportError:
            if engine == "pyscenedetect":
                raise
    return {"engine": "ffmpeg", "cuts": _ffmpeg_cuts(str(path), FFMPEG_SCENE_THRESHOLD, min_scene_sec, start, end),
            "window": window}


def edit_window(kill_times: list[float], duration: float, before: float = 30.0, after: float = 6.0) -> tuple[float, float]:
    """The part of a clip an edit can use: from `before` s ahead of the first kill to `after` s past the last."""
    if not kill_times:
        return 0.0, duration
    return max(0.0, min(kill_times) - before), min(duration, max(kill_times) + after)
