"""Reusable widgets: background worker, video view, timeline strip, lockable form row."""
from __future__ import annotations

import traceback
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QThread, Signal, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QImage
from PySide6.QtMultimedia import QVideoSink
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QToolButton

from ..core.project import Project
from ..core.timeline import Timeline
from .theme import SEG_COLORS

if TYPE_CHECKING:
    from .app import MainWindow


class Worker(QThread):
    done = Signal(object, object)    # result, error
    progress = Signal(float)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(self.progress.emit), None)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self.done.emit(None, e)


class VideoView(QLabel):
    """Frames come from QVideoSink so the preview is also capturable (screenshots, remote desktops)."""
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:#000;")
        self._img: QImage | None = None
        self.sink = QVideoSink(self)
        self.sink.videoFrameChanged.connect(self._frame)

    def _frame(self, frame):
        img = frame.toImage()
        if not img.isNull():
            self._img = img
            self._paint()

    def _paint(self):
        if self._img is not None:
            self.setPixmap(QPixmap.fromImage(self._img).scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._paint()


class TimelineStrip(QWidget):
    def __init__(self):
        super().__init__()
        self.tl: Timeline | None = None
        self.setMinimumHeight(64)

    def set_timeline(self, tl: Timeline | None):
        self.tl = tl
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1d2027"))
        if not self.tl or self.tl.total <= 0:
            p.setPen(QColor("#667"))
            p.drawText(self.rect(), Qt.AlignCenter, "타임라인 (음악 선택 후 자동 만들기)")
            return
        W, H = self.width() - 8, self.height()
        sc = W / self.tl.total
        for s in self.tl.segments:
            r = QRectF(4 + s.out_start * sc, 8, max(s.out_dur * sc - 1, 1), H - 28)
            p.fillRect(r, QColor(SEG_COLORS.get(s.label, "#556")))
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        for b in self.tl.beats_out:
            x = 4 + b * sc
            p.drawLine(int(x), H - 18, int(x), H - 10)
        x = 4 + self.tl.drop_out * sc
        p.setPen(QPen(QColor("#ff4060"), 2))
        p.drawLine(int(x), 2, int(x), H - 14)
        p.setPen(QColor("#ff8090"))
        p.drawText(int(x) + 4, H - 2, f"DROP/킬 {self.tl.drop_out:.2f}s")
        p.setPen(QColor("#99a"))
        p.drawText(4, H - 2, "0s")
        p.drawText(W - 40, H - 2, f"{self.tl.total:.1f}s")


class LockedRow(QWidget):
    """control + lock toggle (🔒 = human value preserved on agent resync)."""
    def __init__(self, label: str, control: QWidget, path: str, win: "MainWindow"):
        super().__init__()
        self.path, self.win = path, win
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(label)
        self.label.setMinimumWidth(78)
        self.lock = QToolButton()
        self.lock.setCheckable(True)
        self.lock.setText("🔓")
        self.lock.setToolTip("잠금: 사람이 정한 값 — 에이전트 resync가 덮어쓰지 않음")
        self.lock.toggled.connect(self._toggled)
        self.lock.setStyleSheet('color:#445;')
        h.addWidget(self.label)
        h.addWidget(control, 1)
        h.addWidget(self.lock)

    def _toggled(self, on):
        if self.win._loading or not self.win.p:
            return
        (self.win.p.lock if on else self.win.p.unlock)(self.path)
        self.win.commit()

    def refresh(self, p: Project):
        on = p.is_locked(self.path)
        self.lock.blockSignals(True)
        self.lock.setChecked(on)
        self.lock.blockSignals(False)
        self.lock.setText("🔒" if on else "🔓")
        self.lock.setStyleSheet("" if on else "color:#445;")
