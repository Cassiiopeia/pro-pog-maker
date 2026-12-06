"""Beat engine choice (#16): beat_this when available, librosa fallback otherwise."""
import os

import numpy as np
import pytest

from pro_pog_maker.music import analyze as an
from pro_pog_maker.music.synth import make_demo_track

BPM = 128
BAR = 4 * 60 / BPM


@pytest.fixture(scope="module")
def track(tmp_path_factory):
    p = tmp_path_factory.mktemp("beats") / "demo.wav"
    t_drop = make_demo_track(str(p), bpm=BPM)
    return str(p), t_drop


def test_librosa_fallback_when_beat_this_missing(track, monkeypatch):
    def missing(*_a, **_k):
        raise ImportError("beat_this not installed")
    monkeypatch.setattr(an, "beats_beat_this", missing)
    a = an.analyze_music(track[0], engine="auto")
    assert a.beat_engine == "librosa"
    assert abs(a.beat_period() - 60 / BPM) < 0.03
    assert a.drops and abs(a.drops[0].time - track[1]) < 0.4


def test_learned_beats_and_downbeats_are_used(track, monkeypatch):
    beats = np.arange(0, 30, 60 / BPM)
    downs = beats[::4]
    monkeypatch.setattr(an, "beats_beat_this", lambda y, sr: (beats, downs))
    a = an.analyze_music(track[0], engine="auto")
    assert a.beat_engine == "beat_this"
    assert a.downbeats == [round(float(d), 4) for d in downs]
    assert abs(a.tempo - BPM) < 0.5
    assert a.drops and abs(a.drops[0].time - track[1]) < 0.4


def test_forced_beat_this_raises_when_missing(track, monkeypatch):
    def missing(*_a, **_k):
        raise ImportError("beat_this not installed")
    monkeypatch.setattr(an, "beats_beat_this", missing)
    with pytest.raises(ImportError):
        an.analyze_music(track[0], engine="beat_this")


def _checkpoint_cached() -> bool:
    hub = os.path.join(os.path.expanduser("~"), ".cache", "torch", "hub", "checkpoints", "beat_this-final0.ckpt")
    return os.path.exists(hub)


@pytest.mark.skipif(not _checkpoint_cached(), reason="beat_this checkpoint not downloaded (extra `beats`)")
def test_real_beat_this_downbeats_on_bar_lines(track):
    pytest.importorskip("beat_this")
    a = an.analyze_music(track[0], engine="beat_this")
    assert a.beat_engine == "beat_this"
    d = np.asarray(a.downbeats)
    assert len(d) >= 10
    phase = np.abs(((d + BAR / 2) % BAR) - BAR / 2)   # distance to the nearest bar line
    assert np.mean(phase < 0.07) > 0.9, phase
