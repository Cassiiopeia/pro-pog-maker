"""YouTube connection card: state + channel name, connect (browser sign-in) and disconnect."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..core import api
from .icons import icon
from .theme import COLORS, SPACING
from .widgets import Worker

# state label object name (colour rule in theme.APP_QSS) per connection state
STATE_STYLES = {"not_ready": "warning", "connected": "success", "disconnected": "muted", "failed": "danger"}


class YouTubeConnectWidget(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.workers: list[Worker] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        title = QLabel("YouTube")
        title.setObjectName("section")
        layout.addWidget(title)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        layout.addWidget(self.state_label)
        buttons = QHBoxLayout()
        self.connect_button = QPushButton(icon("link", COLORS["on_accent"]), "YouTube 연결")
        self.connect_button.setObjectName("primary")
        self.connect_button.clicked.connect(self.on_connect_pressed)
        self.disconnect_button = QPushButton(icon("unlink"), "연결 해제")
        self.disconnect_button.setObjectName("secondary")
        self.disconnect_button.clicked.connect(self.on_disconnect_pressed)
        buttons.addWidget(self.connect_button, 1)
        buttons.addWidget(self.disconnect_button)
        layout.addLayout(buttons)
        self.show_status(api.youtube_status())

    def show_status(self, status: dict):
        if not status["ready"]:
            self._set_state(status["setup_hint"], "not_ready")
        elif status["connected"]:
            self._set_state(f"연결됨: {status.get('channel_title') or '(채널 이름 없음)'}", "connected")
        else:
            self._set_state("연결 안 됨: 버튼을 누르고 브라우저에서 구글 계정을 고른 뒤 '허용'을 누르세요", "disconnected")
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

    def _set_state(self, text: str, state: str):
        self.state_label.setText(text)
        self.state_label.setObjectName(STATE_STYLES[state])
        self.state_label.style().unpolish(self.state_label)   # object name changed: re-apply the theme rule
        self.state_label.style().polish(self.state_label)

    def _run(self, call):
        worker = Worker(lambda _progress: call())
        worker.done.connect(self._on_call_finished)
        self.workers.append(worker)
        worker.start()

    def _on_call_finished(self, status, error):
        if error is not None:
            self.show_status(api.youtube_status())
            self._set_state(f"연결 실패: {error}", "failed")
            return
        self.show_status(status)
