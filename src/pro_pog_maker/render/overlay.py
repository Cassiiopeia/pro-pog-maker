"""Overlay PNGs (title block, channel block, hook text) drawn with Pillow.

The default 'owner' template reproduces the layout of the owner's existing Shorts
(black canvas, 2-line title on top with a teal hard shadow, channel block bottom-left),
with the Twitch address replaced by a YouTube handle.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import resource_dir
from .layout import W0, H0

TEAL = (0, 214, 214, 255)
NAVY = (8, 20, 36, 255)


def find_font(custom: str = "") -> str:
    cands = [custom] if custom else []
    cands.append(str(resource_dir() / "assets" / "fonts" / "BlackHanSans-Regular.ttf"))
    if sys.platform == "win32":
        cands += [r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf"]
    cands += ["/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"]
    for c in cands:
        if c and Path(c).exists():
            return c
    return ""


def _font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size) if path else ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def _fit(draw, text, path, size, max_w, stroke):
    while size > 28:
        f = _font(path, size)
        w = draw.textlength(text, font=f)
        if w <= max_w:
            return f
        size -= 4
    return _font(path, size)


def shadow_text(draw, xy, text, font, fill=(255, 255, 255, 255), anchor="mm", shadow=TEAL, off=5, stroke=5):
    x, y = xy
    draw.text((x + off, y + off), text, font=font, fill=shadow, anchor=anchor, stroke_width=stroke, stroke_fill=shadow)
    draw.text((x, y), text, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=NAVY)


def _youtube_icon(size_w=96):
    h = int(size_w * 0.7)
    im = Image.new("RGBA", (size_w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, size_w - 1, h - 1), radius=h // 3, fill=(255, 0, 0, 255))
    cx, cy = size_w // 2, h // 2
    d.polygon([(cx - h // 6, cy - h // 4), (cx - h // 6, cy + h // 4), (cx + h // 3.2, cy)], fill=(255, 255, 255, 255))
    return im


def _logo(path: str, d: int):
    if path and Path(path).exists():
        im = Image.open(path).convert("RGBA").resize((d, d))
    else:
        im = Image.new("RGBA", (d, d), (235, 235, 235, 255))
        dr = ImageDraw.Draw(im)
        dr.ellipse((d * 0.25, d * 0.3, d * 0.75, d * 0.8), fill=(60, 60, 60, 255))
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    out = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def build_base_overlay(title_tag: str, title_text: str, ov: dict, out_path: str, tag_box: bool = False) -> str:
    img = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fp = find_font(ov.get("font_path", ""))
    if title_tag:
        f = _fit(d, title_tag, fp, 92, 960, 5)
        if tag_box:
            w = d.textlength(title_tag, font=f)
            d.rectangle((W0 / 2 - w / 2 - 30, 112, W0 / 2 + w / 2 + 30, 228), fill=(255, 255, 255, 255))
            d.text((W0 / 2, 170), title_tag, font=f, fill=(0, 0, 0, 255), anchor="mm")
        else:
            shadow_text(d, (W0 / 2, 160), title_tag, f)
    if title_text:
        f = _fit(d, title_text, fp, 128, 1000, 6)
        shadow_text(d, (W0 / 2, 300), title_text, f, off=6, stroke=6)
    name = ov.get("channel_name", "")
    handle = ov.get("handle", "")
    if ov.get("enabled", True) and (name or handle):   # no channel connected yet: no channel block
        x0, y0 = 195, 1575
        img.alpha_composite(_logo(ov.get("logo_path", ""), 92), (x0, y0))
        fn = _font(fp, 46)
        shadow_text(d, (x0 + 118, y0 + 46), name, fn, anchor="lm", off=3, stroke=3)
        img.alpha_composite(_youtube_icon(96), (x0, y0 + 112))
        shadow_text(d, (x0 + 118, y0 + 112 + 34), handle, _font(fp, 42), anchor="lm", off=3, stroke=3)
    img.save(out_path)
    return out_path


def build_hook_overlay(text: str, out_path: str, ov: dict, color=(255, 236, 64, 255)) -> str:
    img = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fp = find_font(ov.get("font_path", ""))
    lines = text.split("\n")
    size = 190 if len(lines) == 1 else 150
    y = H0 / 2 - (len(lines) - 1) * size * 0.55
    for ln in lines:
        f = _fit(d, ln, fp, size, 980, 8)
        shadow_text(d, (W0 / 2, y), ln, f, fill=color, off=8, stroke=9, shadow=(0, 0, 0, 255))
        y += size * 1.1
    img.save(out_path)
    return out_path
