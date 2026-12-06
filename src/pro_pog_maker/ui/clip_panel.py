"""Left column: pick a clip folder or project, list the clips found (with KILL/DEATH times)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem,
                               QCheckBox, QStackedWidget)

from ..core import api
from ..core.meta import ClipInfo
from .icons import icon
from .theme import COLORS
from .widgets import BusyBanner, EmptyState, Worker

if TYPE_CHECKING:
    from .app import MainWindow


def clip_list_label(c: ClipInfo) -> str:
    """'12-06 05:46 59s  [low_health_kill]  D50 K54'."""
    ev = " ".join(f"{'K' if e.type == 'KILL' else 'D' if e.type == 'DEATH' else e.type[0]}{e.t:.0f}" for e in c.events if e.type in ("KILL", "DEATH"))
    return f"{c.date[5:16]} {c.duration:.0f}s  [{c.trigger or '-'}]  {ev}"


class ClipPanel(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        lv = QVBoxLayout(self)
        row = QHBoxLayout()
        b = QPushButton(icon("folder-open"), "폴더 열기")
        b.setObjectName("secondary")
        b.clicked.connect(win.pick_folder)
        b2 = QPushButton(icon("file-json"), "프로젝트 열기")
        b2.setObjectName("secondary")
        b2.clicked.connect(win.pick_project)
        row.addWidget(b)
        row.addWidget(b2)
        lv.addLayout(row)
        self.only_events = QCheckBox("킬 이벤트 있는 클립만")
        self.only_events.setChecked(True)
        lv.addWidget(self.only_events)
        self.clip_list = QListWidget()
        self.clip_list.itemDoubleClicked.connect(lambda it: win.new_from_clip(it.data(Qt.UserRole)))
        self.empty = EmptyState("inbox", "클립이 없어요", "GG 클립 폴더를 고르거나 파일·폴더를 창에 끌어다 놓으세요")
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.clip_list)
        lv.addWidget(self.stack, 1)
        self.busy = BusyBanner()
        lv.addWidget(self.busy)
        nb = QPushButton(icon("film", COLORS["on_accent"]), "이 클립으로 쇼츠 만들기")
        nb.setObjectName("primary")
        nb.clicked.connect(lambda: self.clip_list.currentItem() and win.new_from_clip(self.clip_list.currentItem().data(Qt.UserRole)))
        lv.addWidget(nb)

    def scan(self, folder: str):
        self.clip_list.clear()
        self.busy.start("클립을 찾는 중")
        events_only = self.only_events.isChecked()
        w = Worker(lambda prog: api.find_clips(folder, events_only=events_only, limit=80))
        w.done.connect(self._scan_done)
        self.win.workers.append(w)
        w.start()

    def _scan_done(self, res, err):
        self.busy.stop()
        self.clip_list.clear()
        if err:
            self.empty.title.setText("폴더를 읽지 못했어요")
            self.empty.text.setText(str(err))
            self.stack.setCurrentWidget(self.empty)
            return
        if not res:
            self.empty.title.setText("이 폴더에 클립이 없어요")
            self.stack.setCurrentWidget(self.empty)
            self.win.statusBar().showMessage("0개 클립")
            return
        self.stack.setCurrentWidget(self.clip_list)
        for c in res:
            it = QListWidgetItem(clip_list_label(c))
            it.setData(Qt.UserRole, c.path)
            self.clip_list.addItem(it)
        self.win.statusBar().showMessage(f"{len(res)}개 클립")
