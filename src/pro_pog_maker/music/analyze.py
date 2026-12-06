"""Music analysis: beats, downbeats, drops (sudden energy rise after a build/break)."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import numpy as np
import librosa

from .beats import superflux_onset_env, track_beats, complete_beat_grid
from .sections import energy_sections, find_top_segments, plateau_start, section_drop

SR = 22050
HOP = 512


@dataclass
class Drop:
    time: float
    score: float      # 0..1 relative strength
    kind: str = "drop"


@dataclass
class MusicAnalysis:
    path: str
    duration: float
    tempo: float
    beats: list[float]
    downbeats: list[float]
    drops: list[Drop] = field(default_factory=list)
    energy: list[float] = field(default_factory=list)   # 10 Hz normalised curve for UI
    kick_strength: float = 0.0                           # 0..1: how punchy the low end hits on the beat
    sections: list[dict] = field(default_factory=list)   # most energetic 30 s windows, ranked (music/sections.py)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "MusicAnalysis":
        d = dict(d)
        d["drops"] = [Drop(**x) for x in d.get("drops", [])]
        return cls(**d)

    def beat_period(self) -> float:
        b = np.asarray(self.beats)
        return float(np.median(np.diff(b))) if len(b) > 1 else 60.0 / max(self.tempo, 1)


def _smooth(x, n):
    return np.convolve(x, np.ones(n) / n, mode="same")


def pick_downbeats(beats: np.ndarray, low_onset_at_beat: np.ndarray) -> np.ndarray:
    if len(beats) < 8:
        return beats[::4]
    best, best_p = -1.0, 0
    for p in range(4):
        s = float(np.sum(low_onset_at_beat[p::4]))
        if s > best:
            best, best_p = s, p
    return beats[best_p::4]


def detect_drops(energy_all, energy_low, frame_t, cand_times, max_drops=8, win=3.0, min_gap=8.0):
    """Score candidate times (downbeats): energy ratio after/before + preceding dip."""
    fs = 1.0 / (frame_t[1] - frame_t[0])
    eps = 1e-4

    def mean_between(x, a, b):
        i, j = int(max(a, 0) * fs), int(max(b, 0) * fs)
        j = min(j, len(x))
        return float(np.mean(x[i:j])) if j > i else 0.0

    scored = []
    dur = frame_t[-1]
    for t in cand_times:
        if t < 2.0 or t > dur - 1.0:
            continue
        pre_all = mean_between(energy_all, t - win, t - 0.15)
        post_all = mean_between(energy_all, t + 0.1, t + win)
        pre_low = mean_between(energy_low, t - win, t - 0.15)
        post_low = mean_between(energy_low, t + 0.1, t + win)
        dip = mean_between(energy_low, t - 1.0, t - 0.05)
        far_pre = mean_between(energy_low, t - 2 * win, t - win)
        r_low = np.log((post_low + eps) / (pre_low + eps))
        r_all = np.log((post_all + eps) / (pre_all + eps))
        dip_bonus = np.log((far_pre + eps) / (dip + eps))  # low end removed right before drop
        score = 0.55 * r_low + 0.35 * r_all + 0.25 * max(dip_bonus, 0)
        scored.append((score, float(t)))
    if not scored:
        return []
    scored.sort(reverse=True)
    picked: list[tuple[float, float]] = []
    for s, t in scored:
        if s <= 0.25:
            break
        if all(abs(t - pt) >= min_gap for _, pt in picked):
            picked.append((s, t))
        if len(picked) >= max_drops:
            break
    if not picked:
        return []
    top = picked[0][0]
    return [Drop(time=round(t, 3), score=round(float(max(0.0, s / top)), 3)) for s, t in picked]


def kick_strength(onset_low, beat_idx) -> float:
    """Low-band onset on beats relative to the loudest onsets in the track (0..1)."""
    if len(beat_idx) == 0 or onset_low.max() <= 0:
        return 0.0
    on = float(np.mean(onset_low[beat_idx]))
    ref = float(np.percentile(onset_low, 99)) + 1e-9
    return round(min(1.0, on / ref * 1.5), 3)


def analyze_music(path: str) -> MusicAnalysis:
    y, sr = librosa.load(path, sr=SR, mono=True)
    duration = len(y) / sr
    env = superflux_onset_env(y, sr, HOP, 2048)
    tempo, _frames, beat_t = track_beats(env, sr, HOP)
    beats = complete_beat_grid(beat_t, tempo, duration)

    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    low = np.sqrt((S[freqs < 200] ** 2).mean(axis=0))
    allv = np.sqrt((S ** 2).mean(axis=0))
    k = max(3, int(0.25 * sr / HOP))
    low_s, all_s = _smooth(low, k), _smooth(allv, k)
    frame_t = librosa.frames_to_time(np.arange(len(low_s)), sr=sr, hop_length=HOP)

    # downbeats: which of 4 phases carries the most low-frequency onset energy
    onset_low = np.maximum(np.diff(low_s, prepend=low_s[0]), 0)
    idx = np.clip((beats * sr / HOP).astype(int), 0, len(onset_low) - 1)
    down = pick_downbeats(beats, onset_low[idx])
    cands = beats  # drops can start on any beat; downbeats are informational
    drops = detect_drops(all_s, low_s, frame_t, cands)
    sections = energy_sections(frame_t, all_s, length_sec=min(30.0, duration * 0.5))
    if not drops:  # no build/drop in the song: the drop is where its loudest 4 bars start
        bar = 4 * float(np.median(np.diff(beats))) if len(beats) > 1 else 2.0
        top = find_top_segments(frame_t, all_s, target_duration=4 * bar, num_segments=1)
        top[0]["start"] = plateau_start(frame_t, all_s, top[0]["start"], window=4 * bar, step=bar)
        t_sec = section_drop(top, down, beats)
        if t_sec is not None:
            drops = [Drop(time=t_sec, score=1.0, kind="section")]

    # UI energy curve @10Hz
    step = int(round(0.1 * sr / HOP)) or 1
    e = all_s[::step]
    e = e / (e.max() + 1e-9)
    return MusicAnalysis(
        path=str(path), duration=round(duration, 3), tempo=round(float(tempo), 2),
        beats=[round(float(b), 4) for b in beats], downbeats=[round(float(b), 4) for b in down],
        drops=drops, energy=[round(float(v), 3) for v in e], kick_strength=kick_strength(onset_low, idx),
        sections=sections,
    )
