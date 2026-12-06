import shutil
import subprocess
import pytest

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_render_preview_from_synthetic_clip(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=640x360:r=30:d=30",
                    "-f", "lavfi", "-i", "sine=f=300:d=30", "-shortest", "-pix_fmt", "yuv420p", str(clip)], check=True)
    from pro_pog_maker.music.synth import make_demo_track
    from pro_pog_maker.core import api
    from pro_pog_maker.core.meta import Event
    music = tmp_path / "m.wav"
    make_demo_track(str(music))
    p = api.create_project(tmp_path / "t", str(clip), str(music), style="C")
    api.analyze_clip(p)
    info = p.get("analysis.clip")
    info["events"] = [{"type": "KILL", "t": 24.0, "estimated": False}]
    p.set_derived("analysis.clip", info)
    api.auto_edit(p)
    rep = api.sync_report(p)
    assert abs(rep["kill_vs_drop_error_sec"]) < 0.05
    out = api.render(p, preview=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                               capture_output=True, text=True).stdout)
    assert abs(dur - rep["total_sec"]) < 0.3
