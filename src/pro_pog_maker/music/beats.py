"""Beat tracking helpers.

Adapted from devbret/av-sync (MIT, Copyright (c) 2025 Bret Bernhoft), avsync/beats.py:
superflux_onset_env, track_beats, _complete_beat_grid. See THIRD_PARTY.md.
"""
from __future__ import annotations

import numpy as np
import librosa
from scipy.ndimage import uniform_filter1d


def superflux_onset_env(y, sr, hop, n_fft, n_mels=128, smooth_frames=3):
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_fft=n_fft, hop_length=hop, n_mels=n_mels, power=1.0)
    S = np.log1p(S)
    D = np.maximum(np.diff(S, axis=1), 0.0)
    mel_freqs = librosa.mel_frequencies(n_mels=n_mels, fmin=0, fmax=sr / 2)

    def band(lo, hi):
        return D[(mel_freqs >= lo) & (mel_freqs < hi), :]

    low, mid, high = band(20, 200), band(200, 1500), band(1500, 8000)
    env = (0.9 * np.mean(low, axis=0) if low.size else 0) \
        + (1.2 * np.mean(mid, axis=0) if mid.size else 0) \
        + (1.1 * np.mean(high, axis=0) if high.size else 0)
    env = np.asarray(env).ravel()
    if smooth_frames > 1:
        env = uniform_filter1d(env, size=smooth_frames)
    return np.pad(env, (1, 0), mode="edge")


def track_beats(onset_env, sr, hop, start_bpm=120.0, tempo_min=70.0, tempo_max=180.0):
    def fold(bpm):
        if bpm <= 0:
            return start_bpm
        while bpm < tempo_min - 1e-6:
            bpm *= 2.0
        while bpm > tempo_max + 1e-6:
            bpm /= 2.0
        return bpm

    tempo, frames = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop,
                                            start_bpm=start_bpm, units="frames", trim=False)
    tempo = float(np.atleast_1d(tempo)[0])
    corrected = fold(tempo)
    if abs(corrected - tempo) > 1.0:
        try:
            t2, f2 = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop,
                                             start_bpm=corrected, bpm=corrected, units="frames", trim=False)
            if np.size(f2) >= 2:
                frames, tempo = f2, float(np.atleast_1d(t2)[0])
            else:
                tempo = corrected
        except Exception:
            tempo = corrected
    else:
        tempo = corrected
    return float(tempo), np.asarray(frames), librosa.frames_to_time(np.asarray(frames), sr=sr, hop_length=hop)


def complete_beat_grid(beat_times, tempo, duration):
    bt = np.unique(np.asarray(beat_times, dtype=float))
    bt = bt[(bt >= 0.0) & (bt <= duration)]
    period = 60.0 / float(tempo) if tempo and tempo > 0 else (float(np.median(np.diff(bt))) if bt.size >= 2 else 0)
    if period <= 1e-3:
        return bt
    if bt.size == 0:
        return np.arange(0.0, duration, period, dtype=float)
    filled = [float(bt[0])]
    for a, b in zip(bt[:-1], bt[1:]):
        gap = float(b - a)
        miss = int(round(gap / period)) - 1
        if miss >= 1 and gap > 1.5 * period:
            local = gap / (miss + 1)
            filled.extend(float(a + local * k) for k in range(1, miss + 1))
        filled.append(float(b))
    lead, t = [], filled[0] - period
    while t >= 0.0:
        lead.append(t)
        t -= period
    tail, t = [], filled[-1] + period
    while t < duration - 1e-3:
        tail.append(t)
        t += period
    return np.array(sorted(lead) + filled + tail, dtype=float)
