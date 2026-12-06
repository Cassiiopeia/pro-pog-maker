"""Energy sections (#17): ported find_top_segments ranks the loudest windows; it is the no-drop fallback."""
import numpy as np
import soundfile as sf

from pro_pog_maker.music import analyze as an
from pro_pog_maker.music.sections import energy_sections, find_top_segments, section_drop
from pro_pog_maker.music.synth import SR, hat, kick


def make_swell_track(path, bpm=120.0, quiet_bars=8, swell_bars=4, loud_bars=8, outro_bars=4, seed=3):
    """No build or break: a quiet groove swells into a loud chorus and falls back. Returns the chorus start."""
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    bar = 4 * beat
    nb = quiet_bars + swell_bars + loud_bars + outro_bars
    y = np.zeros(int((nb * bar + 1) * SR))
    t_ch = (quiet_bars + swell_bars) * bar

    def put(sig, t, g):
        i = int(t * SR)
        j = min(len(y), i + len(sig))
        y[i:j] += sig[: j - i] * g

    for b in range(nb * 4):
        bar_i = b // 4
        if bar_i < quiet_bars:
            g = 0.25
        elif bar_i < quiet_bars + swell_bars:
            g = 0.25 + 0.35 * (b - quiet_bars * 4) / (swell_bars * 4)
        elif bar_i < quiet_bars + swell_bars + loud_bars:
            g = 1.0
        else:
            g = 0.3
        put(kick(), b * beat, g)
        put(hat(rng=rng), b * beat + beat / 2, 0.5 * g)
    tt = np.arange(len(y)) / SR
    y += ((tt >= t_ch) & (tt < t_ch + loud_bars * bar)) * 0.3 * np.sin(2 * np.pi * 55 * tt)
    y /= max(1.0, np.abs(y).max() / 0.9)
    sf.write(path, np.stack([y, y], 1), SR)
    return t_ch, bar


def test_find_top_segments_non_overlapping_and_ranked():
    t = np.arange(0, 60, 0.1)
    e = np.ones_like(t)
    e[(t >= 20) & (t < 30)] = 5.0
    e[(t >= 45) & (t < 50)] = 3.0
    segs = find_top_segments(t, e, target_duration=10.0, num_segments=3)
    assert segs[0]["start"] == 20.0
    assert [s["rank"] for s in segs] == [1, 2, 3]
    for a, b in zip(segs, segs[1:]):
        assert a["avg_energy"] >= b["avg_energy"]
    spans = sorted((s["start"], s["end"]) for s in segs)
    assert all(spans[i][1] <= spans[i + 1][0] for i in range(len(spans) - 1))


def test_short_audio_returns_whole_range():
    t = np.arange(0, 5, 0.1)
    segs = find_top_segments(t, np.ones_like(t), target_duration=30.0)
    assert len(segs) == 1 and segs[0]["start"] == 0.0


def test_section_drop_snaps_to_downbeat():
    sections = energy_sections(np.arange(0, 60, 0.1), np.r_[np.ones(200), 5 * np.ones(200), np.ones(200)], 10.0)
    assert sections[0]["energy"] == 1.0
    assert section_drop(sections, downbeats=[0, 8, 16, 20.4, 24], beats=[]) == 20.4


def test_no_drop_falls_back_to_loudest_section(tmp_path, monkeypatch):
    p = tmp_path / "swell.wav"
    t_ch, bar = make_swell_track(str(p))
    monkeypatch.setattr(an, "detect_drops", lambda *a, **k: [])   # force the no-drop path
    a = an.analyze_music(str(p))
    assert a.drops and a.drops[0].kind == "section"
    assert abs(a.drops[0].time - t_ch) <= bar + 1e-6, (a.drops[0], t_ch)
    assert a.sections and a.sections[0]["energy"] == 1.0


def test_sections_reported_with_drops(tmp_path):
    p = tmp_path / "swell.wav"
    t_ch, _bar = make_swell_track(str(p))
    a = an.analyze_music(str(p))
    assert a.drops[0].kind == "drop" and abs(a.drops[0].time - t_ch) < 0.1
    assert len(a.sections) >= 1
