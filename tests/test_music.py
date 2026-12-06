import shutil
import subprocess

import numpy as np
import pytest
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


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_webm_opus_from_fetch_music_is_analysed(tmp_path):
    wav = tmp_path / "demo.wav"
    t_drop = make_demo_track(str(wav), bpm=128)
    webm = tmp_path / "demo.webm"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "libopus", "-b:a", "128k", str(webm)],
                   check=True)
    a = analyze_music(str(webm))
    assert a.drops and abs(a.drops[0].time - t_drop) < 0.5


def test_undecodable_file_says_so(tmp_path):
    junk = tmp_path / "junk.webm"
    junk.write_bytes(b"\x1a\x45\xdf\xa3 not audio")
    with pytest.raises((ValueError, OSError)):
        analyze_music(str(junk))


def test_analyze_track_without_project(tmp_path):
    from pro_pog_maker.core import api
    wav = tmp_path / "candidate.wav"
    t_drop = make_demo_track(str(wav), bpm=128)
    summary = api.analyze_track(str(wav))
    assert set(summary) == {"path", "duration", "tempo", "drops", "kick_strength", "shorts_fit", "beats"}
    assert abs(summary["drops"][0]["time"] - t_drop) < 0.4 and 0 <= summary["shorts_fit"] <= 1


def test_audio_file_given_as_project_says_what_to_use(tmp_path):
    from pro_pog_maker.core import api
    audio = tmp_path / "x.webm"
    audio.write_bytes(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81")
    with pytest.raises(ValueError, match="analyze_track"):
        api.open_project(audio)
