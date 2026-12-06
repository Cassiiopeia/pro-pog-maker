"""YouTube connection row: state + channel name, connect (browser sign-in) and disconnect."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..core import api


class _ConnectionCall(QThread):
    done = Signal(object, object)    # status, error

    def __init__(self, call):
        super().__init__()
        self.call = call

    def run(self):
        try:
            self.done.emit(self.call(), None)
        except Exception as error:  # noqa: BLE001  shown in the widget, the thread must not die silently
            self.done.emit(None, error)


class YouTubeConnectWidget(QGroupBox):
    def __init__(self):
        super().__init__("YouTube")
        self.calls: list[_ConnectionCall] = []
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
            self.state_label.setStyleSheet("color:#e0a030;")
        elif status["connected"]:
            self.state_label.setText(f"연결됨: {status.get('channel_title') or '(채널 이름 없음)'}")
            self.state_label.setStyleSheet("color:#3ab07a;")
        else:
            self.state_label.setText("연결 안 됨: 버튼을 누르고 브라우저에서 구글 계정을 고른 뒤 '허용'을 누르세요")
            self.state_label.setStyleSheet("color:#8fa3c8;")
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
        worker = _ConnectionCall(call)
        worker.done.connect(self._on_call_finished)
        self.calls.append(worker)
        worker.start()

    def _on_call_finished(self, status, error):
        if error is not None:
            self.show_status(api.youtube_status())
            self.state_label.setText(f"연결 실패: {error}")
            self.state_label.setStyleSheet("color:#c04040;")
            return
        self.show_status(status)
