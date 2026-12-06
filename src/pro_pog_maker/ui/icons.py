"""Lucide icons (ISC, assets/icons/LICENSE-lucide.txt) tinted to the theme and rendered for Qt."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..config import resource_dir
from .theme import COLORS

ICON_DIR = resource_dir() / "assets" / "icons"


def icon_names() -> list[str]:
    return sorted(p.stem for p in ICON_DIR.glob("*.svg"))


@lru_cache(maxsize=256)
def pixmap(name: str, color: str = COLORS["text_secondary"], size: int = 16, scale: int = 2) -> QPixmap:
    svg = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8").replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    image = QPixmap(size * scale, size * scale)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    image.setDevicePixelRatio(scale)
    return image


def icon(name: str, color: str = COLORS["text_secondary"], disabled_color: str = COLORS["text_disabled"]) -> QIcon:
    result = QIcon(pixmap(name, color))
    result.addPixmap(pixmap(name, disabled_color), QIcon.Disabled)
    return result
