"""Camera-motion fragments (#19): sway drifts on a circle of the expected size; anchored crop aims the punch-in."""
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from pro_pog_maker.core.timeline import Segment
from pro_pog_maker.render import effects
from pro_pog_maker.render.ffmpeg_render import segment_filter

ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
W, H, FPS = 320, 180, 30


def _frames(src_png, vf, seconds):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-t", str(seconds), "-i", str(src_png),
         "-vf", vf + ",format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def _shift(a, b):
    """Integer (dx, dy) that moves frame a onto frame b (phase correlation)."""
    r = np.fft.fft2(a) * np.conj(np.fft.fft2(b))
    c = np.abs(np.fft.ifft2(r / (np.abs(r) + 1e-9)))
    dy, dx = np.unravel_index(np.argmax(c), c.shape)
    return (dx if dx <= W // 2 else dx - W), (dy if dy <= H // 2 else dy - H)


@pytest.fixture(scope="module")
def noise_png(tmp_path_factory):
    p = tmp_path_factory.mktemp("fx") / "noise.png"
    rng = np.random.default_rng(0)
    img = rng.integers(0, 255, (360, 640), dtype=np.uint8)
    Image.fromarray(img).resize((640, 360)).save(p)
    return p


def test_sway_chain_text():
    s = effects.sway_chain(1080, 1100)
    assert s.startswith("scale=1188:1210,crop=1080:1100:")
    assert "14.00*sin(2*PI*t/3.6)" in s and "14.00*cos(2*PI*t/3.6)" in s


def test_sway_amplitude_never_exceeds_overscan():
    s = effects.sway_chain(100, 100, strength=50)
    assert "5.00*sin" in s   # (110 - 100) / 2


def test_anchored_crop_clamps():
    assert effects.anchored_crop(100, 50, 1.7, -1) == "crop=100:50:x='clip(iw*1.0000-ow/2,0,iw-ow)':y='clip(ih*0.0000-oh/2,0,ih-oh)'"


def test_segment_filter_uses_fragments():
    seg = Segment("play", 0.0, 1.0, 1.0, {"punch": 0.2, "focus": (0.4, 0.6), "sway": 1.0})
    f = segment_filter(0, seg, "template", 30, 0.5)
    assert "clip(iw*0.4000-ow/2" in f and "sin(2*PI*t/3.6)" in f
    plain = segment_filter(0, Segment("play", 0.0, 1.0, 1.0, {"punch": 0.2}), "template", 30, 0.5)
    assert "crop=1080:1100," in plain and "sin(" not in plain


@ffmpeg
def test_sway_moves_the_picture_on_a_circle(noise_png):
    base = f"scale={W}:{H}"
    still = _frames(noise_png, base, 0.2)
    moving = _frames(noise_png, base + "," + effects.sway_chain(W, H), effects.SWAY_PERIOD_S)
    amp = effects.SWAY_AMP_PX * W / 1080   # 4.1 px at 320 wide
    shifts = np.array([_shift(moving[0], fr) for fr in moving])
    assert _shift(still[0], still[-1]) == (0, 0)
    radius = np.hypot(shifts[:, 0] - shifts[:, 0].mean(), shifts[:, 1] - shifts[:, 1].mean())
    assert shifts[:, 0].max() - shifts[:, 0].min() >= 2 * amp - 2, shifts[:, 0]
    assert shifts[:, 1].max() - shifts[:, 1].min() >= 2 * amp - 2, shifts[:, 1]
    assert np.all(radius <= amp + 1.5), radius.max()
