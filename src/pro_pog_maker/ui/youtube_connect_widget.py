"""YouTube connection row: state + channel name, connect (browser sign-in) and disconnect."""
from __future__ import annotations

from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..core import api
from .theme import STATUS_COLORS
from .widgets import Worker


class YouTubeConnectWidget(QGroupBox):
    def __init__(self):
        super().__init__("YouTube")
        self.workers: list[Worker] = []
        layout = QVBoxLayout(self)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        layout.addWidget(self.state_label)
        buttons = QHBoxLayout()
        self.connect_button = QPushButton("YouTube 연결")
        self.connect_button.setObjectName("primary")
        self.connect_button.clicked.connect(self.on_connect_pressed)
        self.disconnect_button = QPushButton("연결 해제")
        self.disconnect_button.clicked.connect(self.on_disconnect_pressed)
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)
        layout.addLayout(buttons)
        self.show_status(api.youtube_status())

    def show_status(self, status: dict):
        if not status["ready"]:
            self.state_label.setText(status["setup_hint"])
            self.state_label.setStyleSheet(f"color:{STATUS_COLORS['warn']};")
        elif status["connected"]:
            self.state_label.setText(f"연결됨: {status.get('channel_title') or '(채널 이름 없음)'}")
            self.state_label.setStyleSheet(f"color:{STATUS_COLORS['ok']};")
        else:
            self.state_label.setText("연결 안 됨: 버튼을 누르고 브라우저에서 구글 계정을 고른 뒤 '허용'을 누르세요")
            self.state_label.setStyleSheet(f"color:{STATUS_COLORS['info']};")
        self.connect_button.setEnabled(status["ready"] and not status["connected"])
        self.connect_button.setText("YouTube 연결")
        self.disconnect_button.setEnabled(status["connected"])

    def on_connect_pressed(self):
        self.connect_button.setEnabled(False)
        self.connect_button.setText("브라우저에서 허용 대기 중…")
        self._run(api.connect_youtube)

    def on_disconnect_pressed(self):
        self.disconnect_button.setEnabled(False)
        self._run(api.disconnect_youtube)

    def _run(self, call):
        worker = Worker(lambda _progress: call())
        worker.done.connect(self._on_call_finished)
        self.workers.append(worker)
        worker.start()

    def _on_call_finished(self, status, error):
        if error is not None:
            self.show_status(api.youtube_status())
            self.state_label.setText(f"연결 실패: {error}")
            self.state_label.setStyleSheet(f"color:{STATUS_COLORS['error']};")
            return
        self.show_status(status)
