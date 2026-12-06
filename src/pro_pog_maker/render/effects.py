"""Camera-motion filter fragments for a segment (ffmpeg, LGPL filters only: scale, crop).

Ported from ZiadAbdelkarim/beat-synced-edit (MIT, Copyright (c) 2026 Ziad Abdelkarim), flash_montage.py
`item_filter`: the "sway" handheld drift (overscan, then a crop window that circles on sin/cos) and the
subject-anchored punch-in crop (`clip(iw*cx-ow/2, 0, iw-ow)`). See THIRD_PARTY.md.
The white flash and the push-in zoom of the same function already exist in ffmpeg_render.py (flash, ramp).
"""
from __future__ import annotations

SWAY_AMP_PX = 14       # amplitude at 1080 px wide, scaled with the window width
SWAY_PERIOD_S = 3.6
SWAY_OVERSCAN = 1.10   # 10 % larger than the window so the drifting crop never shows an edge


# Ported from ZiadAbdelkarim/beat-synced-edit@48c09c9 flash_montage.py::item_filter (motion == "sway") (MIT)
# Changes: rectangular window (w x h instead of a square S), amplitude scaled to the window, strength factor.
def sway_chain(w: int, h: int, strength: float = 1.0, period: float = SWAY_PERIOD_S) -> str:
    """Handheld drift: scale the frame up by SWAY_OVERSCAN, then move a w x h crop on a circle."""
    ow = int(round(w * SWAY_OVERSCAN / 2)) * 2
    oh = int(round(h * SWAY_OVERSCAN / 2)) * 2
    amp = max(1.0, SWAY_AMP_PX * (w / 1080) * float(strength))
    amp = min(amp, (ow - w) / 2, (oh - h) / 2)   # never crop outside the overscan margin
    return (f"scale={ow}:{oh},"
            f"crop={w}:{h}:x='(iw-{w})/2+{amp:.2f}*sin(2*PI*t/{period})':y='(ih-{h})/2+{amp:.2f}*cos(2*PI*t/{period})'")


# Ported from ZiadAbdelkarim/beat-synced-edit@48c09c9 flash_montage.py::item_filter (zoom punch-in crop) (MIT)
def anchored_crop(w: int, h: int, cx: float = 0.5, cy: float = 0.5) -> str:
    """Crop w x h around (cx, cy) of the input (fractions), clamped to the frame."""
    cx = min(max(float(cx), 0.0), 1.0)
    cy = min(max(float(cy), 0.0), 1.0)
    return f"crop={w}:{h}:x='clip(iw*{cx:.4f}-ow/2,0,iw-ow)':y='clip(ih*{cy:.4f}-oh/2,0,ih-oh)'"
