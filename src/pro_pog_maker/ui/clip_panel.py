"""Left column: pick a clip folder or project, the shorts projects listed for the window (agent-made ones too),
and the clips found (with KILL/DEATH times)."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QCheckBox

from ..core import api
from ..core.meta import ClipInfo
from .widgets import Worker
from .youtube_connect_widget import YouTubeConnectWidget

NO_CLIPS_FOLDER_HINT = "클립 폴더를 찾지 못했습니다. '폴더 열기…'로 GG 클립 폴더를 고르세요"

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
        b = QPushButton("폴더 열기…")
        b.clicked.connect(win.pick_folder)
        b2 = QPushButton("프로젝트 열기…")
        b2.clicked.connect(win.pick_project)
        row.addWidget(b)
        row.addWidget(b2)
        lv.addLayout(row)
        lv.addWidget(QLabel("쇼츠 프로젝트 (에이전트가 만든 것 포함, 더블클릭으로 열기)"))
        self.project_list = QListWidget()
        self.project_list.setMaximumHeight(170)
        self.project_list.itemDoubleClicked.connect(lambda it: win.open_project(it.data(Qt.UserRole)))
        lv.addWidget(self.project_list)
        self.only_events = QCheckBox("킬 이벤트 있는 클립만")
        self.only_events.setChecked(True)
        lv.addWidget(self.only_events)
        self.clip_list = QListWidget()
        self.clip_list.itemDoubleClicked.connect(lambda it: win.new_from_clip(it.data(Qt.UserRole)))
        lv.addWidget(self.clip_list, 1)
        nb = QPushButton("이 클립으로 쇼츠 만들기")
        nb.setObjectName("primary")
        nb.clicked.connect(lambda: self.clip_list.currentItem() and win.new_from_clip(self.clip_list.currentItem().data(Qt.UserRole)))
        lv.addWidget(nb)
        hint = QLabel("파일/폴더를 창에 끌어다 놓아도 됩니다")
        hint.setStyleSheet("color:#778;")
        lv.addWidget(hint)
        self.youtube = YouTubeConnectWidget()
        lv.addWidget(self.youtube)
        self.clip_list.addItem(NO_CLIPS_FOLDER_HINT)

    def refresh_projects(self, current_path: str):
        """current_path: the project open in the window ('' when none), marked with ▶."""
        self.project_list.clear()
        for x in reversed(api.list_ui_projects()["projects"]):
            is_current = bool(current_path) and Path(x["path"]).resolve() == Path(current_path).resolve()
            mark = "▶ " if is_current else ("🤖 " if x["by"] == "agent" else "")
            it = QListWidgetItem(f"{mark}{x['name']}" + ("" if x["exists"] else " (파일 없음)"))
            it.setData(Qt.UserRole, x["path"])
            it.setToolTip(x["path"])
            self.project_list.addItem(it)

    def scan(self, folder: str):
        self.clip_list.clear()
        self.clip_list.addItem("스캔 중…")
        events_only = self.only_events.isChecked()
        w = Worker(lambda prog: api.find_clips(folder, events_only=events_only, limit=80))
        w.done.connect(self._scan_done)
        self.win.workers.append(w)
        w.start()

    def _scan_done(self, res, err):
        self.clip_list.clear()
        if err:
            self.clip_list.addItem(f"스캔 실패: {err}")
            return
        for c in res:
            it = QListWidgetItem(clip_list_label(c))
            it.setData(Qt.UserRole, c.path)
            self.clip_list.addItem(it)
        self.win.statusBar().showMessage(f"{len(res)}개 클립")
