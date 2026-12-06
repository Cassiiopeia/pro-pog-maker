"""Timeline planning: map a clip's highlight onto a music drop (styles A/B/C).

Pure functions + dataclasses (no I/O) so they are unit-testable.

Structure of every short (output time):
  hook (2 beats, climax preview) -> rewind (1 beat, reversed) -> build-up (until the drop)
  -> DROP: the anchor KILL lands exactly on the drop beat -> tail.
The first music beat is at output t=0 (music_start is a beat), so the first beat is < 3 s.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import numpy as np

from .meta import ClipInfo

HOOK_BEATS = 2
REWIND_BEATS = 1
MIN_SHORT, MAX_SHORT = 12.0, 59.0


@dataclass
class Segment:
    kind: str                  # play | freeze | reverse
    src_start: float
    src_dur: float             # source seconds consumed (0 for freeze)
    out_dur: float
    fx: dict = field(default_factory=dict)   # flash, punch, ramp, tension, rewind, sway, focus
    label: str = ""
    out_start: float = 0.0

    @property
    def speed(self) -> float:
        return self.src_dur / self.out_dur if self.out_dur > 0 and self.kind != "freeze" else 0.0


@dataclass
class Timeline:
    style: str
    segments: list[Segment]
    total: float
    music_start: float
    drop_out: float            # output time of the drop (anchor kill)
    drop_music: float          # drop time in the music file
    anchor_src: float          # kill time in the clip (before offset)
    beats_out: list[float]
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Timeline":
        d = dict(d)
        d["segments"] = [Segment(**s) for s in d["segments"]]
        return cls(**d)


class PlanError(ValueError):
    pass


def choose_anchor(clip: ClipInfo, override: float | None = None) -> tuple[float, dict]:
    """Anchor = first kill of the densest kill cluster (gap <= 8 s); ties -> later cluster."""
    info: dict = {}
    if override is not None:
        return float(override), {"kills_in_cluster": 1, "manual": True}
    kills = sorted(e.t for e in clip.kills)
    if not kills:
        mid = clip.duration * 0.8
        return mid, {"kills_in_cluster": 0, "fallback": True}
    clusters: list[list[float]] = [[kills[0]]]
    for t in kills[1:]:
        if t - clusters[-1][-1] <= 8.0:
            clusters[-1].append(t)
        else:
            clusters.append([t])
    best = max(clusters, key=lambda c: (len(c), c[0]))
    info["kills_in_cluster"] = len(best)
    return best[0], info


def find_danger(clip: ClipInfo, anchor: float) -> float | None:
    """A DEATH shortly before the anchor kill (<= 20 s) -> 'crisis' moment for style B."""
    ds = [e.t for e in clip.deaths if 0 < anchor - e.t <= 20.0]
    return max(ds) if ds else None


def _nearest(arr: np.ndarray, t: float) -> int:
    return int(np.argmin(np.abs(arr - t)))


def plan_timeline(clip: ClipInfo, beats: list[float], drops: list[dict], style: str = "A",
                  length_sec: float = 30.0, trim: tuple[float | None, float | None] = (None, None),
                  offset_ms: float = 0.0, drop_index: int = 0, drop_time: float | None = None,
                  anchor: float | None = None, music_duration: float | None = None, intro: str = "hook") -> Timeline:
    style = style.upper()
    hb, rbn = (HOOK_BEATS, REWIND_BEATS) if intro != "none" else (0, 0)   # intro 'none': straight into the build-up
    if style not in "ABC" or len(style) != 1:
        raise PlanError(f"unknown style {style}")
    B = np.asarray(beats, dtype=float)
    if len(B) < 12:
        raise PlanError("too few beats detected in the music")
    P = float(np.median(np.diff(B)))
    ts = max(0.0, trim[0] or 0.0)
    te = min(clip.duration, trim[1]) if trim[1] else clip.duration
    notes: list[str] = []

    anc, ainfo = choose_anchor(clip, anchor)
    if not (ts < anc <= te):
        anc = min(max(anc, ts + 1.0), te - 0.5)
        notes.append("anchor clamped into trim range")
    k = anc - offset_ms / 1000.0          # source time that must be visible at the drop
    danger = find_danger(clip, anc) if style == "B" else None

    # ---- choose drop ----
    cand: list[float]
    if drop_time is not None:
        cand = [float(drop_time)]
    else:
        ranked = sorted(drops, key=lambda d: -d["score"])
        cand = [d["time"] for d in ranked[drop_index:]] + [d["time"] for d in ranked[:drop_index]]
        if not cand:                       # no drop found -> pick the beat after the loudest 40% point
            cand = [float(B[int(len(B) * 0.4)])]
            notes.append("no drop detected: using a fallback beat")
    j = None
    for dt in cand:
        jj = _nearest(B, dt)
        if jj >= hb + rbn + 3:
            j = jj
            break
    if j is None:
        raise PlanError("every drop is too close to the start of the music (need >= 6 beats before it)")

    # ---- pre-drop length in beats ----
    target_pre = min(max(length_sec * 0.36, 6.0), 14.0)
    n = int(round(target_pre / P))
    n = min(n, j)
    avail = k - ts
    nb = n - hb - rbn
    speed_b = 1.0
    if avail < nb * P:
        speed_b = max(0.6, avail / (nb * P)) if avail > 0 else 0.6
        if avail < nb * P * speed_b - 1e-6:
            nb = max(3, int(avail / (P * speed_b)))
            notes.append("source before the kill is short: build-up shortened")
        n = nb + hb + rbn
    if nb < 3:
        raise PlanError("not enough footage before the kill")
    ms_idx = j - n
    music_start = float(B[ms_idx])
    out_at = lambda idx: float(B[idx] - music_start)           # noqa: E731  out time of beat idx
    drop_out = out_at(j)

    segs: list[Segment] = []

    def add(kind, src_start, src_dur, out_dur, fx=None, label=""):
        segs.append(Segment(kind, round(src_start, 4), round(src_dur, 4), round(out_dur, 4), fx or {}, label))

    # ---- hook + rewind (skipped when intro == "none") ----
    if hb:
        hook_out = out_at(ms_idx + hb) - out_at(ms_idx)
        if style == "A":
            h0 = max(ts, k - 0.35)
            add("play", h0, hook_out, hook_out, {"flash": 0.35}, "hook")
            hook_end_src = h0 + hook_out
        elif style == "B":
            base = danger if danger is not None else k - 1.6
            h0 = max(ts, base - 0.2)
            add("play", h0, hook_out * 0.7, hook_out, {"tension": True, "flash": 0.25}, "hook-crisis")
            hook_end_src = h0 + hook_out * 0.7
        else:
            h0 = max(ts, k - 0.15)
            add("play", h0, hook_out * 0.55, hook_out, {"flash": 0.55, "punch": 0.2}, "hook-pog")
            hook_end_src = h0 + hook_out * 0.55
        rw_out = out_at(ms_idx + hb + rbn) - out_at(ms_idx + hb)
        rw_src = min(rw_out * 6.0, max(hook_end_src - ts, 0.5))
        add("reverse", max(ts, hook_end_src - rw_src), rw_src, rw_out, {"rewind": True, "flash": 0.2}, "rewind")

    # ---- build-up (source contiguous, ending exactly at k) ----
    b0 = ms_idx + hb + rbn
    if style == "A":
        out_d = out_at(j) - out_at(b0)
        add("play", k - out_d * speed_b, out_d * speed_b, out_d, {"ramp": 0.07}, "build")
    elif style == "B":
        crisis_beats = 2
        out_c = out_at(j) - out_at(j - crisis_beats)
        src_c = out_c * 0.5 * speed_b
        out_n = out_at(j - crisis_beats) - out_at(b0)
        src_n = out_n * speed_b
        add("play", k - src_c - src_n, src_n, out_n, {"ramp": 0.04}, "build")
        add("play", k - src_c, src_c, out_c, {"tension": True, "ramp": 0.12, "sway": 1.0}, "crisis-slowmo")
    else:  # C: per-beat flashes, last beat slow-mo
        cursor = k
        pieces = []
        for bi in range(j - 1, b0 - 1, -1):          # walk backwards from the drop
            out_d = out_at(bi + 1) - out_at(bi)
            sp = speed_b * (0.35 if bi == j - 1 else 1.0)
            src_d = out_d * sp
            cursor -= src_d
            fx = {"flash": 0.22}
            if (j - bi) % 2 == 0:
                fx["punch"] = 0.10
            if bi == j - 1:
                fx = {"flash": 0.1, "ramp": 0.15, "sway": 0.7}
            pieces.append(Segment("play", round(cursor, 4), round(src_d, 4), round(out_d, 4), fx,
                                  "slowmo" if bi == j - 1 else "beat"))
        segs.extend(reversed(pieces))

    # ---- tail ----
    tail_target = max(5.0, length_sec - drop_out)
    end_idx = _nearest(B, music_start + drop_out + tail_target)
    if music_duration:
        while B[end_idx] > music_duration - 0.3 and end_idx > j + 4:
            end_idx -= 1
    tail_out = max(out_at(end_idx) - drop_out, 4 * P)
    if drop_out + tail_out > MAX_SHORT:
        tail_out = MAX_SHORT - drop_out
    cur_src = k
    rem = tail_out
    if style == "C":
        fr = min(0.28, rem * 0.1)
        add("freeze", k, 0.0, fr, {"flash": 0.85, "punch": 0.3}, "drop-freeze")
        rem -= fr
        sm_out = min(P * 1.0, rem)
        sm_src = sm_out * 0.5
        add("play", cur_src, sm_src, sm_out, {"punch": 0.08}, "drop-slowmo")
        cur_src += sm_src
        rem -= sm_out
    avail_after = te - cur_src
    if avail_after > 0.3 and rem > 0.3:
        sp = 1.0 if avail_after >= rem else max(0.75, avail_after / rem)
        play_out = min(rem, avail_after / sp)
        fx = {"flash": 0.6, "punch": 0.14} if style != "C" else {}
        add("play", cur_src, play_out * sp, play_out, fx, "tail")
        rem -= play_out
        cur_src += play_out * sp
    if rem > 1.5:   # not enough footage after the kill: instant replay, slow
        rs = max(ts, k - 1.2)
        rep = min(rem, 6.0)
        add("play", rs, min(rep * 0.5, te - rs), rep, {"flash": 0.3, "punch": 0.08, "ramp": 0.08}, "replay")
        rem = 0.0
        notes.append("short footage after the kill: replay appended")
    elif rem > 0.05 and segs:
        last = segs[-1]
        last.out_dur = round(last.out_dur + rem, 4)
        if last.kind == "play":
            last.src_dur = round(min(last.src_dur + rem * (last.speed or 1.0), max(te - last.src_start, 0.1)), 4)

    t = 0.0
    for s in segs:
        s.out_start = round(t, 4)
        t += s.out_dur
    total = round(t, 4)
    beats_out = [round(out_at(i), 4) for i in range(ms_idx, min(len(B), _nearest(B, music_start + total) + 1))]
    return Timeline(style=style, segments=segs, total=total, music_start=round(music_start, 4),
                    drop_out=round(drop_out, 4), drop_music=round(float(B[j]), 4),
                    anchor_src=round(anc, 4), beats_out=beats_out, notes=notes)


def kill_frame_error(tl: Timeline, offset_ms: float = 0.0) -> float:
    """Where does the anchor kill sit relative to the drop in the built timeline? (seconds; ~0 is perfect)

    Finds the first 'play' segment that ends the build-up / starts the tail around drop_out and maps the
    source anchor to output time.
    """
    k = tl.anchor_src - offset_ms / 1000.0
    for s in tl.segments:
        if s.kind == "play" and s.src_start - 1e-3 <= k <= s.src_start + s.src_dur + 1e-3 \
                and s.label not in ("hook", "hook-crisis", "hook-pog", "rewind", "replay"):
            return s.out_start + (k - s.src_start) / (s.speed or 1.0) - tl.drop_out
    return float("nan")
