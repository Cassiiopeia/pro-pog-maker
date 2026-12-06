"""Look of the UI: app name, labels, timeline colours and the dark style sheet."""

APP_NAME = "PRO-POG-MAKER"
STYLE_LABELS = {"A": "A · 드랍싱크", "B": "B · 위기→반전", "C": "C · 스피드램프 POG"}
SEG_COLORS = {"hook": "#e0a030", "hook-crisis": "#c04040", "hook-pog": "#e0a030", "rewind": "#7a7a9a",
              "build": "#3a7ac0", "crisis-slowmo": "#a03030", "beat": "#3a9ac0", "slowmo": "#c06a30",
              "drop-freeze": "#f0f0f0", "drop-slowmo": "#e08a30", "tail": "#3ab07a", "replay": "#8a5ac0"}
# status text: ok (connected/done), info (neutral hint), warn (setup needed), error (failed)
STATUS_COLORS = {"ok": "#3ab07a", "info": "#8fa3c8", "warn": "#e0a030", "error": "#c04040"}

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
"""

