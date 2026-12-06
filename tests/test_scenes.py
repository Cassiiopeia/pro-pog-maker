"""Scene cut detection (#14): PySceneDetect engine and the ffmpeg fallback find the same hard cuts."""
import shutil
import subprocess

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

FPS = 30
CUTS = [2.0, 4.0]  # three 2 s solid-colour shots: cuts at 2 s and 4 s


def _make_clip(path, colors):
    shots = []
    for color in colors:
        shots += ["-f", "lavfi", "-i", f"color=c={color}:s=320x180:r={FPS}:d=2"]
    graph = "[0:v][1:v][2:v]concat=n=3:v=1:a=0,format=yuv420p[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *shots, "-filter_complex", graph, "-map", "[v]", str(path)], check=True)
    return str(path)


@pytest.fixture(scope="module")
def three_shot_clip(tmp_path_factory):
    """Shots differ in brightness: every engine must find both cuts."""
    return _make_clip(tmp_path_factory.mktemp("scenes") / "bright.mp4", ("red", "white", "blue"))


@pytest.fixture(scope="module")
def hue_only_clip(tmp_path_factory):
    """red -> green -> blue: similar brightness, different hue. The reason PySceneDetect is the default engine."""
    return _make_clip(tmp_path_factory.mktemp("scenes") / "hue.mp4", ("red", "green", "blue"))


def _assert_cuts(cuts):
    assert len(cuts) == len(CUTS), cuts
    for got, want in zip(cuts, CUTS):
        assert abs(got - want) <= 1.0 / FPS + 1e-6, (got, want)


def test_pyscenedetect_engine(three_shot_clip):
    pytest.importorskip("scenedetect")
    from pro_pog_maker.core.scenes import detect_scenes
    res = detect_scenes(three_shot_clip, engine="pyscenedetect")
    assert res["engine"] == "pyscenedetect"
    _assert_cuts(res["cuts"])


def test_ffmpeg_fallback_engine(three_shot_clip):
    from pro_pog_maker.core.scenes import detect_scenes
    res = detect_scenes(three_shot_clip, engine="ffmpeg")
    assert res["engine"] == "ffmpeg"
    _assert_cuts(res["cuts"])


def test_auto_falls_back_without_scenedetect(three_shot_clip, monkeypatch):
    import builtins
    real_import = builtins.__import__

    def no_scenedetect(name, *a, **kw):
        if name.startswith("scenedetect"):
            raise ImportError("not installed")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", no_scenedetect)
    from pro_pog_maker.core.scenes import detect_scenes
    res = detect_scenes(three_shot_clip)
    assert res["engine"] == "ffmpeg"
    _assert_cuts(res["cuts"])


def test_pyscenedetect_catches_hue_only_cuts(hue_only_clip):
    pytest.importorskip("scenedetect")
    from pro_pog_maker.core.scenes import detect_scenes
    _assert_cuts(detect_scenes(hue_only_clip, engine="pyscenedetect")["cuts"])


def test_window_maps_back_to_clip_time(three_shot_clip):
    from pro_pog_maker.core.scenes import detect_scenes
    for engine in ("ffmpeg", "pyscenedetect"):
        if engine == "pyscenedetect":
            pytest.importorskip("scenedetect")
        res = detect_scenes(three_shot_clip, engine=engine, start=3.0, end=6.0)
        assert len(res["cuts"]) == 1 and abs(res["cuts"][0] - 4.0) <= 1.0 / FPS + 1e-6, (engine, res)


def test_edit_window():
    from pro_pog_maker.core.scenes import edit_window
    assert edit_window([], 60.0) == (0.0, 60.0)
    assert edit_window([50.0, 54.0], 59.0) == (20.0, 59.0)
    assert edit_window([10.0], 59.0) == (0.0, 16.0)
