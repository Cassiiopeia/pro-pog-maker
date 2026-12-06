"""Clip metadata: SteelSeries GG Moments tags (STEELSERIES_META0000..NN) + ffprobe."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field, asdict
from pathlib import Path

from ..config import find_tool

META_RE = re.compile(r"^STEELSERIES_META(\d+)$")
DATE_RE = re.compile(r"__(\d{4}-\d{2}-\d{2})__(\d{2}-\d{2}-\d{2})")


@dataclass
class Event:
    type: str            # KILL | DEATH | (other gamesense types)
    t: float             # clip timestamp, seconds
    estimated: bool = False


@dataclass
class ClipInfo:
    path: str
    game: str = ""
    date: str = ""
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    trigger: str = ""            # e.g. low_health_kill, multikill
    trigger_title: str = ""
    events: list[Event] = field(default_factory=list)
    has_meta: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ClipInfo":
        d = dict(d)
        d["events"] = [Event(**e) for e in d.get("events", [])]
        return cls(**d)

    @property
    def kills(self) -> list[Event]:
        return [e for e in self.events if e.type == "KILL"]

    @property
    def deaths(self) -> list[Event]:
        return [e for e in self.events if e.type == "DEATH"]


def parse_steelseries_tags(tags: dict) -> dict | None:
    """Join STEELSERIES_META0000.. in numeric order and parse the JSON."""
    parts = []
    for k, v in tags.items():
        m = META_RE.match(k.upper())
        if m:
            parts.append((int(m.group(1)), v))
    if not parts:
        return None
    parts.sort()
    try:
        return json.loads("".join(v for _, v in parts))
    except json.JSONDecodeError:
        return None


def ffprobe_json(path: str) -> dict:
    out = subprocess.run(
        [find_tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, check=True, timeout=60,
    ).stdout
    return json.loads(out.decode("utf-8", "replace"))


def _date_from_name(name: str) -> str:
    m = DATE_RE.search(name)
    if m:
        return f"{m.group(1)} {m.group(2).replace('-', ':')}"
    return ""


def clip_info_from_probe(path: str, probe: dict) -> ClipInfo:
    fmt = probe.get("format", {})
    v = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), {})
    fps = 0.0
    try:
        a, b = v.get("avg_frame_rate", "0/1").split("/")
        fps = float(a) / float(b) if float(b) else 0.0
    except Exception:
        pass
    info = ClipInfo(
        path=str(path),
        duration=float(fmt.get("duration") or v.get("duration") or 0),
        width=int(v.get("width") or 0), height=int(v.get("height") or 0), fps=round(fps, 2),
        date=_date_from_name(Path(path).name),
        game=_game_from_name(Path(path).name),
    )
    meta = parse_steelseries_tags(fmt.get("tags", {}))
    if meta:
        info.has_meta = True
        info.game = meta.get("last_game_name") or info.game
        info.trigger = meta.get("trigger_name", "") or ""
        info.trigger_title = meta.get("name", "") or ""
        ts = meta.get("recording_timestamp")
        if ts:
            info.date = ts.replace("T", " ")[:19]
        for e in meta.get("gamesense_events", []) or []:
            if "clip_timestamp" in e and e.get("type"):
                info.events.append(Event(type=str(e["type"]).upper(), t=float(e["clip_timestamp"])))
        info.events.sort(key=lambda e: e.t)
    return info


def _game_from_name(name: str) -> str:
    base = name.split("__")[0]
    return base.replace("-", " ").replace("_", " ").strip()


def read_clip(path: str | Path, estimate_if_missing: bool = True) -> ClipInfo:
    info = clip_info_from_probe(str(path), ffprobe_json(str(path)))
    if estimate_if_missing and not info.kills:
        times = estimate_kills_from_template(str(path))
        if not times:
            est = estimate_highlight(str(path), info.duration)
            times = [est] if est is not None else []
        for t in times:
            info.events.append(Event("KILL", t, estimated=True))
        info.events.sort(key=lambda e: e.t)
    return info


def estimate_kills_from_template(path: str, template_path: str | None = None, min_score: float = 7.0) -> list[float]:
    """Kills by a user-supplied kill-sound sample (config `kill_sound`, a short wav cut from one clip).

    Opt-in: on League clips a fixed template found 1-3% of tagged kills (the sound is buried in the mix
    and differs by champion), so it only helps games with one distinct kill/headshot sound.
    """
    from ..config import load_config
    tp = template_path or (load_config().get("kill_sound") or "")
    if not tp or not Path(tp).exists():
        return []
    try:
        from .audio_match import SR, find_template, load_game_audio
        from ..media import load_audio
        hits = find_template(load_game_audio(path), load_audio(tp, sr=SR, track=None), min_score=min_score)
    except Exception:
        return []
    return [t for t, _z in hits]


def estimate_highlight(path: str, duration: float) -> float | None:
    """Fallback when a clip has no KILL tag: loudest sudden rise in the game audio track."""
    import numpy as np
    try:
        from .audio_match import load_game_audio
        y = load_game_audio(path, sr=8000)
    except Exception:
        return None
    if y.size < 8000:
        return None
    win = 2000  # 0.25 s
    n = y.size // win
    rms = np.sqrt((y[: n * win].reshape(n, win) ** 2).mean(axis=1)) + 1e-6
    base = np.convolve(rms, np.ones(8) / 8, mode="same")
    rise = rms - np.roll(base, 4)
    # ignore the first and last 2 s
    rise[:8] = -1
    rise[-8:] = -1
    i = int(np.argmax(rise))
    return round(i * win / 8000.0 + 0.25, 3)
