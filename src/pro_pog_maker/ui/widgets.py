"""Reusable widgets: background worker, video view, timeline strip, lockable form row."""
from __future__ import annotations

import traceback
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QThread, QTimer, Signal, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QImage, QTransform
from PySide6.QtMultimedia import QVideoSink
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QToolButton

from ..core.project import Project
from ..core.timeline import Timeline
from .icons import icon, pixmap
from .theme import COLORS, SEG_COLORS, SPACING, TIMELINE_ROLES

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
        self.setObjectName("video")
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
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COLORS["background"]))
        p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        if not self.tl or self.tl.total <= 0:
            p.setPen(QColor(COLORS["text_muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "음악을 고르면 타임라인이 여기에 그려집니다")
            return
        W, H = self.width() - 8, self.height()
        sc = W / self.tl.total
        for s in self.tl.segments:
            r = QRectF(4 + s.out_start * sc, 8, max(s.out_dur * sc - 1, 1), H - 28)
            p.fillRect(r, QColor(SEG_COLORS.get(s.label, COLORS["line_strong"])))
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        for b in self.tl.beats_out:
            x = 4 + b * sc
            p.drawLine(int(x), H - 18, int(x), H - 10)
        x = 4 + self.tl.drop_out * sc
        p.setPen(QPen(QColor(COLORS["text"]), 2))
        p.drawLine(int(x), 2, int(x), H - 14)
        p.drawText(int(x) + 4, H - 2, f"드랍·킬 {self.tl.drop_out:.2f}s")
        p.setPen(QColor(COLORS["text_muted"]))
        p.drawText(4, H - 2, "0s")
        p.drawText(W - 40, H - 2, f"{self.tl.total:.1f}s")


class LockedRow(QWidget):
    """control + lock toggle (locked = a human value that agent resync keeps)."""
    def __init__(self, label: str, control: QWidget, path: str, win: "MainWindow"):
        super().__init__()
        self.path, self.win = path, win
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(label)
        self.label.setMinimumWidth(78)
        self.lock = QToolButton()
        self.lock.setCheckable(True)
        self._show_lock(False)
        self.lock.toggled.connect(self._toggled)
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
        self._show_lock(on)

    def _show_lock(self, is_locked: bool):
        self.lock.setIcon(icon("lock", COLORS["lock"]) if is_locked else icon("lock-open", COLORS["text_disabled"]))
        self.lock.setToolTip("잠김: 사람이 정한 값이라 에이전트가 다시 맞춰도 바꾸지 않음" if is_locked
                             else "잠금: 이 값을 사람이 정한 값으로 고정")


def card(content: QWidget) -> QFrame:
    """Wrap a panel in the rounded surface card of the design system."""
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
    layout.addWidget(content)
    return frame


class EmptyState(QFrame):
    """Icon, title and one line of help, shown where a list or preview has nothing yet."""
    def __init__(self, icon_name: str, title: str, text: str):
        super().__init__()
        self.setObjectName("emptyState")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        picture = QLabel()
        picture.setPixmap(pixmap(icon_name, COLORS["text_muted"], 28))
        picture.setAlignment(Qt.AlignCenter)
        self.title = QLabel(title)
        self.title.setObjectName("emptyTitle")
        self.title.setAlignment(Qt.AlignCenter)
        self.text = QLabel(text)
        self.text.setObjectName("muted")
        self.text.setAlignment(Qt.AlignCenter)
        self.text.setWordWrap(True)
        for widget in (picture, self.title, self.text):
            layout.addWidget(widget)


class BusyBanner(QFrame):
    """Loading line with a turning loader icon; hidden when nothing runs."""
    def __init__(self):
        super().__init__()
        self.setObjectName("busy")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACING["sm"], SPACING["sm"], SPACING["sm"], SPACING["sm"])
        self.spinner = QLabel()
        self.text = QLabel("")
        layout.addWidget(self.spinner)
        layout.addWidget(self.text, 1)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._turn)
        self.hide()

    def start(self, text: str):
        self.text.setText(text)
        self._turn()
        self._timer.start(80)
        self.show()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _turn(self):
        self._angle = (self._angle + 30) % 360
        base = pixmap("loader-circle", COLORS["accent"], 16)
        turned = base.transformed(QTransform().rotate(self._angle), Qt.SmoothTransformation)
        self.spinner.setPixmap(turned)


class TimelineLegend(QWidget):
    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING["md"])
        for name, color in TIMELINE_ROLES.values():
            swatch = QPixmap(10, 10)
            swatch.fill(QColor(color))
            dot = QLabel()
            dot.setPixmap(swatch)
            text = QLabel(name)
            text.setObjectName("muted")
            layout.addWidget(dot)
            layout.addWidget(text)
        layout.addStretch(1)
