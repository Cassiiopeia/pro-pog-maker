"""9:16 layouts. Geometry is defined for 1080x1920 and scaled for previews.

Fit/blur ideas follow beat-synced-edit/vertical_style.py (MIT, Ziad Abdelkarim) `fit_filter`; see THIRD_PARTY.md.
"""
from __future__ import annotations

W0, H0 = 1080, 1920

LAYOUTS = {
    # owner's existing channel template: black canvas, title on top, square-ish game window, channel at the bottom-left
    "template": {"win": (0, 410, 1080, 1100), "bg": "black", "src_h": 1100},
    # blurred full-bleed background + whole 16:9 frame (HUD/minimap kept) in the middle
    "blur": {"win": (0, 656, 1080, 608), "bg": "blur", "src_h": 608},
    # full-bleed centre crop 9:16 (zoomed in, HUD mostly cropped)
    "crop": {"win": (0, 0, 1080, 1920), "bg": "none", "src_h": 1920},
}


def get_layout(name: str) -> dict:
    if name not in LAYOUTS:
        raise ValueError(f"unknown layout {name!r}; choose from {list(LAYOUTS)}")
    return LAYOUTS[name]


def fit_chain(layout: str, center_x: float = 0.5) -> str:
    """scale source (16:9) so its height fills the window height, then crop to window width around center_x."""
    lay = get_layout(layout)
    _x, _y, w, h = lay["win"]
    # scale to height h (width follows), then crop w around centre; if the scaled width < w, scale by width instead
    return (f"scale='if(gte(a,{w}/{h}),-2,{w})':'if(gte(a,{w}/{h}),{h},-2)':flags=bicubic,"
            f"crop={w}:{h}:'min(max((iw-{w})*{center_x},0),iw-{w})':'(ih-{h})/2',setsar=1")
