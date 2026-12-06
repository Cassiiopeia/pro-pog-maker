import numpy as np
from pro_pog_maker.music.synth import make_demo_track
from pro_pog_maker.music.analyze import analyze_music


def test_drop_detection_synthetic(tmp_path):
    p = tmp_path / "demo.wav"
    t_drop = make_demo_track(str(p), bpm=128)
    a = analyze_music(str(p))
    assert 118 <= a.tempo <= 138 or 59 <= a.tempo <= 69
    assert a.drops, "no drop found"
    best = a.drops[0]
    assert abs(best.time - t_drop) < 0.4, (best, t_drop, a.drops)
    # beat grid roughly 128 bpm
    assert abs(a.beat_period() - 60 / 128) < 0.03
