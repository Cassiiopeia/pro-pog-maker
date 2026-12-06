"""Look of the UI: app name, labels, timeline colours and the dark theme."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


APP_NAME = "PRO-POG-MAKER"
STYLE_LABELS = {"A": "A · 드랍싱크", "B": "B · 위기→반전", "C": "C · 스피드램프 POG"}
SEG_COLORS = {"hook": "#e0a030", "hook-crisis": "#c04040", "hook-pog": "#e0a030", "rewind": "#7a7a9a",
              "build": "#3a7ac0", "crisis-slowmo": "#a03030", "beat": "#3a9ac0", "slowmo": "#c06a30",
              "drop-freeze": "#f0f0f0", "drop-slowmo": "#e08a30", "tail": "#3ab07a", "replay": "#8a5ac0"}
# status text: ok (connected/done), info (neutral hint), warn (setup needed), error (failed)
STATUS_COLORS = {"ok": "#3ab07a", "info": "#8fa3c8", "warn": "#e0a030", "error": "#c04040"}

# Fallback look when pyqtdarktheme is not installed (and the look before it was adopted).
QSS = """
QWidget { background:#15171c; color:#e6e8ee; font-size:13px; }
QGroupBox { border:1px solid #2c303a; border-radius:6px; margin-top:10px; padding-top:8px; }
QGroupBox::title { subcontrol-origin: margin; left:8px; color:#8fa3c8; }
QPushButton { background:#2a3040; border:1px solid #3a4258; border-radius:5px; padding:6px 10px; }
QPushButton:hover { background:#36405a; } QPushButton:disabled { color:#666; }
QPushButton#primary { background:#2f6fe0; border-color:#4a86f0; font-weight:bold; }
QListWidget, QLineEdit, QComboBox, QPlainTextEdit { background:#1d2027; border:1px solid #2c303a; border-radius:4px; }
QToolButton { background:transparent; border:none; } QToolButton:checked { color:#ffcc33; }
QSlider::groove:horizontal { height:4px; background:#2c303a; } QSlider::handle:horizontal { width:14px; margin:-6px 0; background:#4a86f0; border-radius:7px; }
QProgressBar { border:1px solid #2c303a; border-radius:4px; text-align:center; } QProgressBar::chunk { background:#2f6fe0; }
QSlider { background:transparent; }  /* the QWidget fill would repaint over the trim slider's second handle */
QDoubleRangeSlider { qproperty-barColor:#4a86f0; }
"""

PRIMARY_COLOR = "#4a86f0"
# App-specific rules on top of pyqtdarktheme: the main call-to-action button, the lock toggles, the trim range bar.
APP_QSS = """
QPushButton#primary { background:#2f6fe0; border-color:#4a86f0; color:#ffffff; font-weight:bold; }
QToolButton { background:transparent; border:none; } QToolButton:checked { color:#ffcc33; }
QSlider { background:transparent; }
QDoubleRangeSlider { qproperty-barColor:#4a86f0; }
"""


def apply_theme(app: QApplication) -> str:
    """Dark theme for the whole app; returns which one was applied ("pyqtdarktheme" or "fallback")."""
    try:
        import qdarktheme
    except ImportError:
        app.setStyle("Fusion")
        app.setPalette(fallback_dark_palette())
        app.setStyleSheet(QSS)
        return "fallback"
    qdarktheme.setup_theme("dark", custom_colors={"primary": PRIMARY_COLOR}, additional_qss=APP_QSS)
    return "pyqtdarktheme"


def fallback_dark_palette() -> QPalette:
    palette = QPalette()
    for role, color in ((QPalette.Window, "#15171c"), (QPalette.Base, "#1d2027"), (QPalette.AlternateBase, "#22252d"),
                        (QPalette.Text, "#e6e8ee"), (QPalette.WindowText, "#e6e8ee"), (QPalette.Button, "#2a3040"),
                        (QPalette.ButtonText, "#e6e8ee"), (QPalette.Highlight, PRIMARY_COLOR),
                        (QPalette.HighlightedText, "#ffffff")):
        palette.setColor(role, QColor(color))
    return palette
