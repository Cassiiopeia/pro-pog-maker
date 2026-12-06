"""Kill-sound template matching and game-track choice (#15).

Synthetic clip: like the owner's GG clips, audio track 0 ("Game") is silent and the game sound is on
track 1, track 2 is the mic. Track 1 holds noise, a kill sound at 3 known times and one louder explosion.
"""
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from pro_pog_maker.core import audio_match as am

SR = 16000
KILLS = [4.0, 9.5, 15.0]
BOOM = 12.0
DUR = 20.0


def kill_sound():
    t = np.arange(int(0.35 * SR)) / SR
    chirp = np.sin(2 * np.pi * (900 + 2400 * t) * t) * np.exp(-6 * t)
    return (0.5 * chirp).astype(np.float32)


def game_track(seed=0):
    rng = np.random.default_rng(seed)
    y = 0.03 * rng.standard_normal(int(DUR * SR)).astype(np.float32)
    k = kill_sound()
    for t in KILLS:
        i = int(t * SR)
        y[i:i + k.size] += k
    boom = (0.9 * rng.standard_normal(int(0.4 * SR)) * np.exp(-np.arange(int(0.4 * SR)) / SR * 8)).astype(np.float32)
    i = int(BOOM * SR)
    y[i:i + boom.size] += boom
    return np.clip(y, -1, 1)


def test_find_template_finds_every_kill_and_not_the_explosion():
    hits = am.find_template(game_track(), kill_sound(), fs=SR)
    times = [t for t, _ in hits]
    assert len(times) == len(KILLS), hits
    for got, want in zip(times, KILLS):
        assert abs(got - want) <= 0.05, (got, want)
    assert all(abs(t - BOOM) > 0.5 for t in times)


def test_find_template_ignores_other_noise():
    rng = np.random.default_rng(5)
    noise = 0.05 * rng.standard_normal(int(DUR * SR)).astype(np.float32)
    assert am.find_template(noise, kill_sound(), fs=SR) == []


def test_audio_peaks_strongest_first():
    peaks = am.audio_peaks(game_track(), fs=SR, count=4)
    assert abs(peaks[0][0] - BOOM) < 0.2, peaks  # the explosion is the loudest rise
    assert peaks[0][1] == 1.0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_game_track_skips_silent_game_and_mic(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    sf.write(tmp_path / "game.wav", game_track(), SR)
    sf.write(tmp_path / "silent.wav", np.zeros(int(DUR * SR), np.float32), SR)
    sf.write(tmp_path / "mic.wav", 0.6 * np.random.default_rng(1).standard_normal(int(DUR * SR)).astype(np.float32), SR)
    clip = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s=160x90:r=10:d={DUR}",
        "-i", str(tmp_path / "silent.wav"), "-i", str(tmp_path / "game.wav"), "-i", str(tmp_path / "mic.wav"),
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a", "-c:v", "libx264", "-c:a", "aac", "-shortest",
        "-metadata:s:a:0", "handler_name=Game", "-metadata:s:a:1", "handler_name=Chat",
        "-metadata:s:a:2", "handler_name=Mic", str(clip)], check=True)
    assert am.game_audio_track(str(clip)) == 1

    # whole path: no KILL tags + configured kill sound -> estimated kills at the right times
    sf.write(tmp_path / "kill.wav", kill_sound(), SR)
    from pro_pog_maker.core.meta import estimate_kills_from_template
    times = estimate_kills_from_template(str(clip), str(tmp_path / "kill.wav"))
    assert len(times) == 3 and all(abs(a - b) <= 0.1 for a, b in zip(times, KILLS)), times
