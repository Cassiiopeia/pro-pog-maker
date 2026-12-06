"""Game audio of a clip: pick the right track, find audio peaks, find a known sound (kill-sound template).

GG Moments clips carry several audio tracks (handler names Game / Chat / Mic). Which one holds the game
sound depends on the capture setup: on the owner's 2026-12 League clips the "Game" track is digital
silence (-91 dB) and the game sound is on track 1. Reading the default (first) track therefore analysed
silence. `game_audio_track` picks the loudest non-Mic track instead.

Template matching (MFCC cross-correlation) is ported from bbc/audio-offset-finder (Apache-2.0,
Copyright (c) 2014-24 British Broadcasting Corporation), see THIRD_PARTY.md. The original returns one
best offset between two recordings of the same thing; here the short template slides over a long clip
and every correlation peak above a standard score is an event.
"""
from __future__ import annotations

import json
import subprocess

import numpy as np

from ..config import find_tool

SR = 16000
MFCC_HOP = 128
SILENT_RMS = 1e-4  # ~ -80 dBFS


def _probe_audio_streams(path: str) -> list[str]:
    out = subprocess.run(
        [find_tool("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries",
         "stream=index:stream_tags=handler_name", "-of", "json", str(path)],
        capture_output=True, timeout=60,
    ).stdout
    streams = json.loads(out.decode("utf-8", "replace") or "{}").get("streams", [])
    return [((s.get("tags") or {}).get("handler_name") or "") for s in streams]


def load_audio(path: str, sr: int = SR, track: int | None = 0) -> np.ndarray:
    """Mono float32 audio of one audio track (index among audio streams)."""
    cmd = [find_tool("ffmpeg"), "-v", "error", "-i", str(path)]
    if track is not None:
        cmd += ["-map", f"0:a:{track}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def game_audio_track(path: str, sr: int = 8000) -> int | None:
    """Index of the loudest non-Mic audio track, None when the clip has no audio."""
    names = _probe_audio_streams(path)
    if not names:
        return None
    best, best_rms = 0, -1.0
    for i, name in enumerate(names):
        if name.strip().lower() == "mic" and len(names) > 1:
            continue
        y = load_audio(path, sr=sr, track=i)
        rms = float(np.sqrt(np.mean(y ** 2))) if y.size else 0.0
        if rms > best_rms:
            best, best_rms = i, rms
    return best


def load_game_audio(path: str, sr: int = SR) -> np.ndarray:
    return load_audio(path, sr=sr, track=game_audio_track(path))


# ---------- ported from bbc/audio-offset-finder ----------
# Ported from bbc/audio-offset-finder@6b8b12b audio_offset_finder/audio_offset_finder.py::mfcc (Apache-2.0)
def mfcc(audio, win_length=256, nfft=512, fs=SR, hop_length=MFCC_HOP, numcep=26):
    import librosa
    return np.transpose(
        librosa.feature.mfcc(y=audio, sr=fs, n_fft=nfft, win_length=win_length, hop_length=hop_length, n_mfcc=numcep)
    )


# Ported from bbc/audio-offset-finder@6b8b12b audio_offset_finder/audio_offset_finder.py::std_mfcc (Apache-2.0)
def std_mfcc(array):
    """Standard score of each coefficient (column) over time."""
    return (array - np.mean(array, axis=0)) / (np.std(array, axis=0) + 1e-9)


# Adapted from bbc/audio-offset-finder@6b8b12b audio_offset_finder/audio_offset_finder.py::cross_correlation
# (Apache-2.0): only the "template inside clip" half, for a template much shorter than the clip.
def template_correlation(clip_mfcc, template_mfcc):
    """Correlation of the template at every frame offset inside the clip (len = n_clip - n_template + 1)."""
    from scipy.signal import fftconvolve
    ccs = fftconvolve(clip_mfcc, template_mfcc[::-1], mode="valid", axes=0)
    return np.linalg.norm(ccs, axis=1)
# ---------- end of ported code ----------


def find_template(audio: np.ndarray, template: np.ndarray, fs: int = SR, min_score: float = 7.0,
                  min_gap: float = 0.8) -> list[tuple[float, float]]:
    """Times (s) where `template` occurs in `audio`, with the standard score of each correlation peak."""
    from scipy.signal import find_peaks
    if template.size < fs * 0.05 or audio.size <= template.size:
        return []
    c = template_correlation(std_mfcc(mfcc(audio, fs=fs)), std_mfcc(mfcc(template, fs=fs)))
    if c.size < 3 or np.std(c) < 1e-10:
        return []
    z = (c - np.mean(c)) / np.std(c)
    peaks, _ = find_peaks(z, height=min_score, distance=max(1, int(min_gap * fs / MFCC_HOP)))
    return [(round(float(p * MFCC_HOP / fs), 3), round(float(z[p]), 2)) for p in peaks]


def audio_peaks(audio: np.ndarray, fs: int = SR, count: int = 3, min_gap: float = 2.0,
                edge: float = 2.0) -> list[tuple[float, float]]:
    """The `count` strongest sudden loudness rises (librosa RMS), strongest first: [(time, strength 0..1)]."""
    import librosa
    from scipy.signal import find_peaks
    hop = int(fs * 0.05)
    if audio.size < fs * 2 * edge:
        return []
    rms = librosa.feature.rms(y=audio, frame_length=hop * 4, hop_length=hop)[0] + 1e-6
    base = np.convolve(rms, np.ones(20) / 20, mode="full")[: rms.size]  # trailing 1 s average
    rise = np.maximum(rms - np.concatenate([[base[0]] * 5, base[:-5]]), 0)
    e = int(edge * fs / hop)
    rise[:e] = 0
    rise[-e:] = 0
    peaks, props = find_peaks(rise, height=1e-6, distance=max(1, int(min_gap * fs / hop)))
    if not peaks.size:
        return []
    order = np.argsort(-props["peak_heights"])[:count]
    top = float(props["peak_heights"][order[0]])
    return [(round(float(peaks[i] * hop / fs), 3), round(float(props["peak_heights"][i] / top), 3)) for i in order]
