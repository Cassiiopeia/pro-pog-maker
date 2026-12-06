"""Synthetic test/demo music (numpy only, no copyrighted material).

build-up (riser + accelerating snare roll, kick removed) -> DROP (kick + sub bass + lead).
"""
from __future__ import annotations

import numpy as np
import soundfile as sf

SR = 44100


def _env(n, a=0.002, d=0.15):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1.0) * np.exp(-t / d)


def kick(n=int(0.3 * SR)):
    t = np.arange(n) / SR
    f = 50 + 120 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 9)


def snare(n=int(0.2 * SR), rng=None):
    rng = rng or np.random.default_rng(1)
    return rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 22) * 0.6


def hat(n=int(0.05 * SR), rng=None):
    rng = rng or np.random.default_rng(2)
    x = rng.standard_normal(n)
    x = np.diff(x, prepend=0)
    return x * np.exp(-np.arange(n) / SR * 90) * 0.3


def make_demo_track(path: str, bpm: float = 128.0, intro_bars=4, build_bars=4, drop_bars=8, seed=7) -> float:
    """Writes a wav; returns the drop time in seconds."""
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bar = 4 * beat
    total = (intro_bars + build_bars + drop_bars) * bar + 1.0
    y = np.zeros(int(total * SR) + SR)

    def put(sig, t, g=1.0):
        i = int(t * SR)
        j = min(len(y), i + len(sig))
        if i < len(y):
            y[i:j] += sig[: j - i] * g

    t_drop = (intro_bars + build_bars) * bar
    # intro: soft pad + closed hats on 8ths, kick on beats lightly
    for b in range(intro_bars * 4):
        put(kick(), b * beat, 0.5)
    for b in range(intro_bars * 8):
        put(hat(rng=rng), b * beat / 2, 0.6)
    tt = np.arange(len(y)) / SR
    pad = 0.05 * (np.sin(2 * np.pi * 220 * tt) + np.sin(2 * np.pi * 277.2 * tt) + np.sin(2 * np.pi * 329.6 * tt))
    y += pad * (tt < t_drop)
    # build: no kick, snare roll accelerating, white-noise riser, last beat silent (break)
    t0 = intro_bars * bar
    t = t0
    div = 2.0
    while t < t_drop - beat:
        put(snare(rng=rng), t, 0.5 + 0.5 * (t - t0) / (t_drop - t0))
        frac = (t - t0) / (t_drop - t0)
        div = 2 + 6 * frac
        t += beat / div
    n_r = int((t_drop - beat - t0) * SR)
    riser = rng.standard_normal(n_r) * np.linspace(0.0, 0.5, n_r) ** 2
    y[int(t0 * SR): int(t0 * SR) + n_r] += riser
    # drop section
    for b in range(drop_bars * 4):
        tb = t_drop + b * beat
        put(kick(), tb, 1.0)
        put(hat(rng=rng), tb + beat / 2, 0.8)
        if b % 2 == 1:
            put(snare(rng=rng), tb, 0.6)
    n_s = int(drop_bars * bar * SR)
    ts = np.arange(n_s) / SR
    sub = np.sin(2 * np.pi * 55 * ts) * (0.55 + 0.25 * np.sin(2 * np.pi * ts / beat))
    lead = 0.25 * np.sign(np.sin(2 * np.pi * 440 * ts)) * (np.sin(2 * np.pi * ts / (2 * beat)) > 0)
    y[int(t_drop * SR): int(t_drop * SR) + n_s] += (sub + lead)[: len(y) - int(t_drop * SR)]
    y /= max(1.0, np.abs(y).max() / 0.9)
    stereo = np.stack([y, y], axis=1)
    sf.write(path, stereo, SR)
    return float(t_drop)
