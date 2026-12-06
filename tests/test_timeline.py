import numpy as np
import pytest
from pro_pog_maker.core.meta import ClipInfo, Event
from pro_pog_maker.core.timeline import plan_timeline, kill_frame_error, choose_anchor, find_danger, PlanError

BEATS = [i * 60 / 128 for i in range(200)]
DROPS = [{"time": BEATS[32], "score": 1.0}, {"time": BEATS[64], "score": 0.7}]


def clip(events, dur=59.0, trigger=""):
    return ClipInfo(path="x.mp4", duration=dur, events=[Event(t, v) for t, v in events], trigger=trigger)


def _c(events, **kw):
    return ClipInfo(path="x.mp4", duration=kw.get("dur", 59.0), trigger=kw.get("trigger", ""),
                    events=[Event(type=t, t=v) for t, v in events])


@pytest.mark.parametrize("style", ["A", "B", "C"])
def test_kill_lands_on_drop(style):
    c = _c([("DEATH", 50.0), ("KILL", 54.0)])
    tl = plan_timeline(c, BEATS, DROPS, style=style, length_sec=30)
    assert abs(kill_frame_error(tl)) < 0.02
    assert abs(tl.total - sum(s.out_dur for s in tl.segments)) < 1e-3
    assert 12 <= tl.total <= 59
    # first beat is at output 0 and the hook is inside the first 3 s
    assert tl.beats_out[0] == 0.0 and tl.beats_out[1] < 3.0
    # drop is on a beat of the music
    assert min(abs(np.array(BEATS) - tl.drop_music)) < 1e-6


def test_offset_shifts_kill():
    c = _c([("KILL", 40.0)])
    tl = plan_timeline(c, BEATS, DROPS, style="A", offset_ms=120)
    assert abs(kill_frame_error(tl, 120) ) < 0.02
    tl0 = plan_timeline(c, BEATS, DROPS, style="A", offset_ms=0)
    # offset moves the source start of the build-up
    b = lambda t: next(s for s in t.segments if s.label == "build").src_start
    assert abs((b(tl0) - b(tl)) - 0.12) < 0.01


def test_anchor_densest_cluster():
    c = _c([("KILL", 10), ("KILL", 30), ("KILL", 33), ("KILL", 36)])
    assert choose_anchor(c)[0] == 30


def test_danger_only_before_anchor():
    c = _c([("DEATH", 5), ("KILL", 30)])
    assert find_danger(c, 30) is None
    c = _c([("DEATH", 25), ("KILL", 30)])
    assert find_danger(c, 30) == 25


def test_short_footage_replay_and_trim():
    c = _c([("KILL", 55.0)], dur=58.0)
    tl = plan_timeline(c, BEATS, DROPS, style="A", length_sec=30)
    assert any(s.label == "replay" for s in tl.segments) or tl.total >= 12
    tl2 = plan_timeline(c, BEATS, DROPS, style="A", trim=(30.0, 57.0))
    assert all(s.src_start >= 30.0 - 1e-6 for s in tl2.segments)


def test_early_kill_shortens_build():
    c = _c([("KILL", 5.0)])
    tl = plan_timeline(c, BEATS, DROPS, style="A")
    assert abs(kill_frame_error(tl)) < 0.05


def test_no_drop_early_raises():
    c = _c([("KILL", 30.0)])
    with pytest.raises(PlanError):
        plan_timeline(c, BEATS, [{"time": 0.5, "score": 1.0}], style="A")


@pytest.mark.parametrize("style", ["A", "B", "C"])
def test_intro_none_starts_with_build(style):
    c = _c([("DEATH", 50.0), ("KILL", 54.0)])
    tl = plan_timeline(c, BEATS, DROPS, style=style, length_sec=30, intro="none")
    assert not any(s.label.startswith("hook") or s.label == "rewind" for s in tl.segments)
    assert abs(kill_frame_error(tl)) < 0.02 and tl.segments[0].out_start == 0


@pytest.mark.parametrize("style", ["A", "B", "C"])
@pytest.mark.parametrize("length", [25, 30, 34])
def test_kill_at_the_end_of_the_clip_still_fills_length(style, length):
    # GG clips end ~5 s after the kill: the build-up takes what the tail cannot
    c = _c([("DEATH", 52.5), ("KILL", 54.5)], dur=59.4)
    tl = plan_timeline(c, BEATS, [{"time": BEATS[64], "score": 1.0}], style=style, length_sec=length)
    assert abs(tl.total - length) < 1.5, (tl.total, tl.notes)
    assert abs(kill_frame_error(tl)) < 0.02


def test_too_little_music_before_the_drop_is_noted():
    c = _c([("KILL", 54.5)], dur=59.4)
    tl = plan_timeline(c, BEATS, [{"time": BEATS[20], "score": 1.0}], style="A", length_sec=38)
    assert tl.total < 36 and any("shorter than length_sec" in n for n in tl.notes)
