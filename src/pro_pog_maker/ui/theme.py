"""Design system of the UI: tokens (colour, spacing, radius, type), timeline colours and the dark theme.

Every colour, spacing and radius the UI uses comes from here; widgets refer to tokens or object names
(`#card`, `#primary`, `#muted`, ...) instead of writing their own style.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from ..config import resource_dir

APP_NAME = "PRO-POG-MAKER"
STYLE_LABELS = {"A": "A · 드랍싱크", "B": "B · 위기→반전", "C": "C · 스피드램프 POG"}

COLORS = {
    "background": "#0f1115",
    "surface": "#171a21",
    "surface_hover": "#1f2430",
    "line": "#232733",
    "line_strong": "#2e3443",
    "text": "#e8eaf0",
    "text_secondary": "#c3c8d4",
    "text_muted": "#8b93a7",
    "text_disabled": "#555c6e",
    "accent": "#3b82f6",
    "accent_hover": "#5b97f8",
    "on_accent": "#ffffff",
    "lock": "#f5b941",
    "danger": "#f43f5e",
    "success": "#10b981",
    "warning": "#f59e0b",
    "video": "#000000",
}
SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16}
RADIUS = {"control": 8, "card": 12}
FONT_FAMILY = "Pretendard"
FONT_FILES = ("Pretendard-Regular.otf", "Pretendard-SemiBold.otf")   # SIL OFL 1.1, assets/fonts/OFL-Pretendard.txt
FONT_POINT_SIZE = 10

# Timeline: one colour per role, so the strip reads as intro -> build-up -> drop -> after the drop.
TIMELINE_ROLES = {
    "intro": ("훅", "#f59e0b"),
    "build": ("빌드업", "#3b82f6"),
    "drop": ("드랍·킬", "#f43f5e"),
    "tail": ("테일", "#10b981"),
    "replay": ("리플레이", "#8b5cf6"),
}
SEGMENT_ROLE = {
    "hook": "intro", "hook-crisis": "intro", "hook-pog": "intro", "rewind": "intro",
    "build": "build", "beat": "build", "crisis-slowmo": "build", "slowmo": "build",
    "drop-freeze": "drop", "drop-slowmo": "drop",
    "tail": "tail", "replay": "replay",
}
SEG_COLORS = {label: TIMELINE_ROLES[role][1] for label, role in SEGMENT_ROLE.items()}


def _qss(template: str) -> str:
    values = {**COLORS, **{f"sp_{k}": v for k, v in SPACING.items()}, **{f"r_{k}": v for k, v in RADIUS.items()}}
    return template.format(**values)


# App rules on top of pyqtdarktheme: cards, button hierarchy, hover/focus, lock toggles, the trim range bar.
APP_QSS = _qss("""
QMainWindow, QSplitter {{ background:{background}; }}
QFrame#card {{ background:{surface}; border:1px solid {line}; border-radius:{r_card}px; }}
QFrame#card QLabel, QFrame#card QCheckBox {{ background:transparent; }}
QPushButton {{ border-radius:{r_control}px; padding:6px 12px; }}
QPushButton#primary {{ background:{accent}; border:1px solid {accent}; color:{on_accent}; font-weight:600; }}
QPushButton#primary:hover {{ background:{accent_hover}; border-color:{accent_hover}; }}
QPushButton#primary:disabled {{ background:{line_strong}; border-color:{line_strong}; color:{text_disabled}; }}
QPushButton#secondary {{ background:transparent; border:1px solid {line_strong}; color:{text_secondary}; }}
QPushButton#secondary:hover {{ background:{surface_hover}; }}
QPushButton:focus {{ border:1px solid {accent_hover}; }}
QPushButton#icon {{ padding:6px; background:transparent; border:1px solid {line_strong}; }}
QPushButton#icon:hover {{ background:{surface_hover}; }}
QToolButton {{ background:transparent; border:none; padding:2px; }}
QToolButton:hover {{ background:{surface_hover}; border-radius:6px; }}
QLabel#muted {{ color:{text_muted}; }}
QLabel#success {{ color:{success}; }}
QLabel#warning {{ color:{warning}; }}
QLabel#danger {{ color:{danger}; }}
QLabel#section {{ color:{text_muted}; font-weight:600; }}
QLabel#emptyTitle {{ color:{text_secondary}; font-weight:600; }}
QFrame#emptyState {{ border:1px dashed {line_strong}; border-radius:{r_control}px; background:transparent; }}
QFrame#busy {{ background:{surface_hover}; border-radius:{r_control}px; }}
QLabel#video {{ background:{video}; border-radius:{r_control}px; }}
QSlider {{ background:transparent; }}
QDoubleRangeSlider {{ qproperty-barColor:{accent}; }}
""")

# Fallback look when pyqtdarktheme is not installed: the same tokens on Qt's Fusion style.
QSS = _qss("""
QWidget {{ background:{background}; color:{text}; }}
QGroupBox {{ border:1px solid {line}; border-radius:{r_control}px; margin-top:10px; padding-top:8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left:8px; color:{text_muted}; }}
QPushButton {{ background:{surface_hover}; border:1px solid {line_strong}; }}
QPushButton:disabled {{ color:{text_disabled}; }}
QListWidget, QLineEdit, QComboBox, QPlainTextEdit {{ background:{surface}; border:1px solid {line_strong}; border-radius:6px; }}
QSlider::groove:horizontal {{ height:4px; background:{line_strong}; }}
QSlider::handle:horizontal {{ width:14px; margin:-6px 0; background:{accent}; border-radius:7px; }}
QProgressBar {{ border:1px solid {line}; border-radius:6px; text-align:center; }} QProgressBar::chunk {{ background:{accent}; }}
""") + APP_QSS


def load_fonts(app: QApplication) -> str | None:
    """Register the bundled Pretendard font and make it the app font; returns the family name, or None."""
    family = None
    for name in FONT_FILES:
        font_id = QFontDatabase.addApplicationFont(str(resource_dir() / "assets" / "fonts" / name))
        if font_id >= 0 and not family:
            families = QFontDatabase.applicationFontFamilies(font_id)
            family = families[0] if families else None
    if family:
        app.setFont(QFont(family, FONT_POINT_SIZE))
    return family


def apply_theme(app: QApplication) -> str:
    """Dark theme for the whole app; returns which one was applied ("pyqtdarktheme" or "fallback")."""
    load_fonts(app)
    try:
        import qdarktheme
    except ImportError:
        app.setStyle("Fusion")
        app.setPalette(fallback_dark_palette())
        app.setStyleSheet(QSS)
        return "fallback"
    qdarktheme.setup_theme("dark", custom_colors={"primary": COLORS["accent"], "background": COLORS["background"]},
                           additional_qss=APP_QSS)
    return "pyqtdarktheme"


def fallback_dark_palette() -> QPalette:
    palette = QPalette()
    for role, token in ((QPalette.Window, "background"), (QPalette.Base, "surface"),
                        (QPalette.AlternateBase, "surface_hover"), (QPalette.Text, "text"),
                        (QPalette.WindowText, "text"), (QPalette.Button, "surface_hover"),
                        (QPalette.ButtonText, "text"), (QPalette.Highlight, "accent"),
                        (QPalette.HighlightedText, "on_accent")):
        palette.setColor(role, QColor(COLORS[token]))
    return palette
