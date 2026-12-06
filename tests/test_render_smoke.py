import shutil
import subprocess
import pytest

needs_ff = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@needs_ff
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


def test_encoder_choice_prefers_x264_then_openh264(monkeypatch):
    from pro_pog_maker.render import ffmpeg_render as fr
    monkeypatch.setitem(fr._ENCODERS, "ff", {"libopenh264", "h264_mf"})
    assert fr.pick_encoder("ff") == "libopenh264"
    assert fr.pick_encoder("ff", "h264_mf") == "h264_mf"
    monkeypatch.setitem(fr._ENCODERS, "ff2", {"libx264", "libopenh264"})
    assert fr.pick_encoder("ff2") == "libx264"
    assert "-crf" in fr.encoder_args("libx264", False) and "-b:v" in fr.encoder_args("libopenh264", True)


def test_find_tool_order(tmp_path, monkeypatch):
    """config 'ffmpeg' path > bundled ffmpeg/ next to the exe > PATH."""
    import sys
    from pro_pog_maker import config
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    bundled = tmp_path / "app" / "ffmpeg"
    bundled.mkdir(parents=True)
    (bundled / exe).write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "PRO-POG-MAKER.exe"))
    assert config.find_tool("ffmpeg") == str(bundled / exe)
    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / exe).write_bytes(b"")
    config.save_config({**config.load_config(), "ffmpeg": str(custom)})
    assert config.find_tool("ffmpeg") == str(custom / exe)


GPL_ONLY_FILTERS = {"eq", "boxblur", "delogo", "mpdecimate", "pp", "smartblur", "stereo3d", "super2xsai", "uspp", "hqdn3d", "perspective"}


def test_filtergraph_uses_only_lgpl_filters(tmp_path):
    """The exe bundles an LGPL ffmpeg: the graph must not use GPL-only filters."""
    import re
    from pro_pog_maker.core.meta import ClipInfo, Event
    from pro_pog_maker.core.timeline import plan_timeline
    from pro_pog_maker.render.ffmpeg_render import segment_filter
    beats = [i * 60 / 128 for i in range(200)]
    c = ClipInfo(path="x", duration=59, events=[Event("DEATH", 50.0), Event("KILL", 54.0)])
    used = set()
    for style in "ABC":
        tl = plan_timeline(c, beats, [{"time": beats[32], "score": 1}], style=style)
        for i, s in enumerate(tl.segments):
            for layout in ("template", "blur", "crop"):
                g = segment_filter(i, s, layout, 30, 0.5)
                used |= set(re.findall(r"(?:^|[,;\]])\s*([a-z0-9_]+)(?==|,|\[|$)", g))
    assert not (used & GPL_ONLY_FILTERS), used & GPL_ONLY_FILTERS
