"""Right-hand "에이전트" tab: agent question cards, requests to the agent, its suggestion cards, activity log and undo."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QLineEdit

from ..core.project import Project
from .icons import icon
from .question_panel import QuestionPanel
from .theme import COLORS

if TYPE_CHECKING:
    from .app import MainWindow


class AgentPanel(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        self.question_panel = QuestionPanel()
        v.addWidget(self.question_panel)
        v.addWidget(QLabel("에이전트에게 요청 (MCP get_pending_requests로 가져감)"))
        rr = QHBoxLayout()
        self.req_edit = QLineEdit()
        self.req_edit.setPlaceholderText("예: 지금 수정한 걸로 음악 다시 맞춰줘 / 더 신나는 곡 추천해줘")
        self.req_edit.returnPressed.connect(self.send_request)
        sb = QPushButton(icon("send", COLORS["on_accent"]), "보내기")
        sb.setObjectName("primary")
        sb.clicked.connect(self.send_request)
        rr.addWidget(self.req_edit, 1)
        rr.addWidget(sb)
        v.addLayout(rr)
        self.req_list = QListWidget()
        self.req_list.setMaximumHeight(110)
        v.addWidget(self.req_list)
        v.addWidget(QLabel("에이전트 제안"))
        self.sug_list = QListWidget()
        self.sug_list.setMaximumHeight(150)
        v.addWidget(self.sug_list)
        sr = QHBoxLayout()
        ab = QPushButton(icon("check"), "수락")
        ab.setObjectName("secondary")
        ab.clicked.connect(lambda: self.resolve_sug(True))
        rb = QPushButton(icon("x"), "거절")
        rb.setObjectName("secondary")
        rb.clicked.connect(lambda: self.resolve_sug(False))
        sr.addWidget(ab)
        sr.addWidget(rb)
        v.addLayout(sr)
        hr = QHBoxLayout()
        hr.addWidget(QLabel("활동 로그 / 변경 이력"))
        ub = QPushButton(icon("undo-2"), "마지막 변경 되돌리기")
        ub.setObjectName("secondary")
        ub.clicked.connect(self.do_undo)
        hr.addWidget(ub)
        v.addLayout(hr)
        self.log_list = QListWidget()
        self.log_list.setMinimumHeight(140)
        v.addWidget(self.log_list, 1)

    def send_request(self):
        t = self.req_edit.text().strip()
        if t and self.win.p:
            self.win.p.add_request(t)
            self.win.commit()
            self.req_edit.clear()

    def resolve_sug(self, accept: bool):
        it = self.sug_list.currentItem()
        if it and self.win.p:
            self.win.p.resolve_suggestion(it.data(Qt.UserRole), accept)
            self.win._replan()
            self.win.commit()

    def do_undo(self):
        if self.win.p:
            try:
                self.win.p.undo()
                self.win._replan()
                self.win.commit()
            except ValueError as e:
                self.win.statusBar().showMessage(str(e), 4000)

    def refresh(self, p: Project):
        self.req_list.clear()
        for r in p.get("requests")[-8:]:
            self.req_list.addItem(f"[{r['status']}] {r['text']}" + (f"  · 결과: {r['result']}" if r["result"] else ""))
        self.sug_list.clear()
        for s in p.get("suggestions"):
            if s["status"] == "open":
                it = QListWidgetItem(icon("lightbulb", COLORS["lock"]), s["text"])
                it.setData(Qt.UserRole, s["id"])
                self.sug_list.addItem(it)
        self.log_list.clear()
        for a in reversed(p.get("activity")[-60:]):
            self.log_list.addItem(f"{a['ts'][11:]}  {a['text']}")
