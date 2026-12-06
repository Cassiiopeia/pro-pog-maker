"""Preview player: rendered short with play/pause/stop, a position slider and elapsed/total time.

Playback-state buttons, error reporting and stop-on-close are ported from the Qt for Python multimedia
player example (pyside/pyside-setup 6.8 examples/multimedia/player/player.py, BSD-3-Clause).
Video goes to a QVideoSink (VideoView) instead of QVideoWidget so the preview stays capturable.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel, QStyle

from .widgets import VideoView


def format_clock(milliseconds: int) -> str:
    seconds = max(0, milliseconds) // 1000
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class PreviewPlayer(QWidget):
    status_message = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.video = VideoView()
        self.video.setMinimumSize(300, 530)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoSink(self.video.sink)

        style = self.style()
        self.play_btn = QPushButton(style.standardIcon(QStyle.SP_MediaPlay), "")
        self.pause_btn = QPushButton(style.standardIcon(QStyle.SP_MediaPause), "")
        self.stop_btn = QPushButton(style.standardIcon(QStyle.SP_MediaStop), "")
        for button, tip in ((self.play_btn, "재생"), (self.pause_btn, "일시정지"), (self.stop_btn, "정지")):
            button.setToolTip(tip)
        self.play_btn.clicked.connect(self.player.play)
        self.pause_btn.clicked.connect(self.player.pause)
        self.stop_btn.clicked.connect(self.ensure_stopped)
        self.position = QSlider(Qt.Horizontal)
        self.position.setRange(0, 0)
        self.position.sliderMoved.connect(self.player.setPosition)
        self.clock = QLabel("00:00 / 00:00")

        controls = QHBoxLayout()
        for widget in (self.play_btn, self.pause_btn, self.stop_btn):
            controls.addWidget(widget)
        controls.addWidget(self.position, 1)
        controls.addWidget(self.clock)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.video, 1)
        layout.addLayout(controls)

        self.player.playbackStateChanged.connect(self.update_buttons)
        self.player.durationChanged.connect(self._on_duration)
        self.player.positionChanged.connect(self._on_position)
        self.player.errorOccurred.connect(self._on_error)
        self.update_buttons(self.player.playbackState())

    def load(self, path: str, position_ms: int = 0):
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.pause()
        self.player.setPosition(position_ms)
        self._on_position(position_ms)

    def toggle(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    # Ported from pyside/pyside-setup@6.8 examples/multimedia/player/player.py::MainWindow._ensure_stopped (BSD-3-Clause)
    def ensure_stopped(self):
        if self.player.playbackState() != QMediaPlayer.StoppedState:
            self.player.stop()

    # Ported from pyside/pyside-setup@6.8 examples/multimedia/player/player.py::MainWindow.update_buttons (BSD-3-Clause)
    def update_buttons(self, state):
        has_media = not self.player.source().isEmpty()
        self.play_btn.setEnabled(has_media and state != QMediaPlayer.PlayingState)
        self.pause_btn.setEnabled(state == QMediaPlayer.PlayingState)
        self.stop_btn.setEnabled(state != QMediaPlayer.StoppedState)

    def _on_duration(self, duration_ms: int):
        self.position.setRange(0, duration_ms)
        self.update_buttons(self.player.playbackState())
        self._on_position(self.player.position())

    def _on_position(self, position_ms: int):
        if not self.position.isSliderDown():
            self.position.setValue(position_ms)
        self._show_clock()

    def _show_clock(self):
        self.clock.setText(f"{format_clock(self.player.position())} / {format_clock(self.player.duration())}")

    # Ported from pyside/pyside-setup@6.8 examples/multimedia/player/player.py::MainWindow._player_error (BSD-3-Clause)
    def _on_error(self, _error, error_string: str):
        self.status_message.emit(f"미리보기 재생 오류: {error_string}")
