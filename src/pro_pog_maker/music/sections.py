"""Most energetic sections of a song (the "best 30 s" for a short).

`find_top_segments` is ported from ZiadAbdelkarim/beat-synced-edit (MIT, Copyright (c) 2026 Ziad Abdelkarim),
see THIRD_PARTY.md. Measured as a *drop* detector it lost to `analyze.detect_drops` (5/20 vs 15/20 synthetic
drops within 0.1 s, docs in #17): the loudest window lands on noise risers or inside long drop sections.
So it is used for what it is good at: ranking sections, and as the fallback drop when no drop is detected.
"""
from __future__ import annotations

import numpy as np


# Ported from ZiadAbdelkarim/beat-synced-edit@48c09c9 beat_map.py::find_top_segments (MIT)
# Changes: numpy-vectorised window sums, returns floats, keeps the overlap-exclusion search.
def find_top_segments(times, energy, target_duration=15.0, num_segments=3) -> list[dict]:
    """Top N non-overlapping windows of `target_duration` s by mean energy, highest first."""
    times = np.asarray(times, dtype=float)
    energy = np.asarray(energy, dtype=float)
    if len(times) < 2:
        return [{"rank": 1, "start": 0.0, "end": 0.0, "duration": 0.0, "avg_energy": 0.0}]
    time_step = times[1] - times[0]
    window_size = int(target_duration / time_step)
    if window_size >= len(energy) or window_size < 1:
        return [{"rank": 1, "start": round(float(times[0]), 2), "end": round(float(times[-1]), 2),
                 "duration": round(float(times[-1] - times[0]), 2), "avg_energy": round(float(np.mean(energy)), 3)}]
    cumsum = np.concatenate([[0.0], np.cumsum(energy)])
    starts = np.arange(len(energy) - window_size)
    avg = (cumsum[starts + window_size] - cumsum[starts]) / window_size
    win_start = times[starts]
    win_end = times[np.minimum(starts + window_size, len(times) - 1)]
    segments: list[dict] = []
    used: list[tuple[float, float]] = []
    for _ in range(num_segments):
        ok = np.ones(len(starts), dtype=bool)
        for us, ue in used:
            ok &= (win_end <= us) | (win_start >= ue)
        if not ok.any():
            break
        i = int(np.argmax(np.where(ok, avg, -np.inf)))
        used.append((float(win_start[i]), float(win_end[i])))
        segments.append({"rank": len(segments) + 1, "start": round(float(win_start[i]), 2),
                         "end": round(float(win_end[i]), 2), "duration": round(float(win_end[i] - win_start[i]), 2),
                         "avg_energy": round(float(avg[i]), 3)})
    return segments


def energy_sections(frame_t, energy, length_sec: float = 30.0, count: int = 3) -> list[dict]:
    """Ranked sections of the short's length with energy normalised to the loudest one (0..1)."""
    segs = find_top_segments(frame_t, energy, target_duration=length_sec, num_segments=count)
    top = max((s["avg_energy"] for s in segs), default=0.0) or 1.0
    for s in segs:
        s["energy"] = round(s.pop("avg_energy") / top, 3)
    return segs


def section_drop(sections: list[dict], downbeats, beats) -> float | None:
    """Fallback drop time: start of the most energetic section, snapped to the nearest downbeat (else beat)."""
    if not sections:
        return None
    grid = np.asarray(downbeats if len(downbeats) else beats, dtype=float)
    start = float(sections[0]["start"])
    if not grid.size:
        return round(start, 3)
    return round(float(grid[int(np.argmin(np.abs(grid - start)))]), 4)


def plateau_start(times, energy, start: float, window: float, step: float, keep: float = 0.85) -> float:
    """Walk back from a loud window's start (in `step`s) while the `step` just before it keeps >= `keep`
    of the window's mean energy.

    On a flat loud chorus the loudest window can sit anywhere inside it; the drop is where the plateau begins.
    """
    times = np.asarray(times, dtype=float)
    energy = np.asarray(energy, dtype=float)

    def mean_in(a: float, b: float) -> float:
        m = (times >= a) & (times < b)
        return float(energy[m].mean()) if m.any() else 0.0

    ref = mean_in(start, start + window)
    t = start
    while t - step >= times[0] and mean_in(t - step, t) >= keep * ref:
        t -= step
    return t
