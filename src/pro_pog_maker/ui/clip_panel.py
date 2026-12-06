"""Left column: pick a clip folder or project, the shorts projects listed for the window (agent-made ones too),
and the clips found (with KILL/DEATH times)."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem,
                               QCheckBox, QStackedWidget)

from ..core import api
from ..core.meta import ClipInfo
from .icons import icon
from .theme import COLORS
from .widgets import BusyBanner, EmptyState, Worker
from .youtube_connect_widget import YouTubeConnectWidget

NEWEST_CLIPS_SHOWN = 80
NO_CLIPS_FOLDER_HINT = "클립 폴더를 찾지 못했습니다. '폴더 열기'로 GG 클립 폴더를 고르거나 창에 끌어다 놓으세요"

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
        projects_label = QLabel("쇼츠 프로젝트 (에이전트가 만든 것 포함, 더블클릭으로 열기)")
        projects_label.setObjectName("section")
        lv.addWidget(projects_label)
        self.project_list = QListWidget()
        self.project_list.setMaximumHeight(170)
        self.project_list.itemDoubleClicked.connect(lambda it: win.open_project(it.data(Qt.UserRole)))
        lv.addWidget(self.project_list)
        filter_row = QHBoxLayout()
        self.only_events = QCheckBox("킬 이벤트 있는 클립만")
        self.only_events.setChecked(True)
        filter_row.addWidget(self.only_events)
        self.sort_by_score = QCheckBox("쇼츠감 높은 순")
        self.sort_by_score.setChecked(True)
        self.sort_by_score.setToolTip("멀티킬·위기→반전·저체력 킬 점수(0~100) 순. 끄면 최신순")
        self.sort_by_score.toggled.connect(lambda _on: self._show_clips())
        filter_row.addWidget(self.sort_by_score)
        lv.addLayout(filter_row)
        self.clips: list[ClipInfo] = []
        self.clip_list = QListWidget()
        self.clip_list.itemDoubleClicked.connect(lambda it: win.new_from_clip(it.data(Qt.UserRole)))
        self.empty = EmptyState("inbox", "클립이 없어요", NO_CLIPS_FOLDER_HINT)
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
        self.youtube = YouTubeConnectWidget()
        lv.addWidget(self.youtube)

    def refresh_projects(self, current_path: str):
        """current_path: the project open in the window ('' when none), marked with the play icon."""
        self.project_list.clear()
        for x in reversed(api.list_ui_projects()["projects"]):
            is_current = bool(current_path) and Path(x["path"]).resolve() == Path(current_path).resolve()
            it = QListWidgetItem(f"{x['name']}" + ("" if x["exists"] else " (파일 없음)"))
            if is_current:
                it.setIcon(icon("play", COLORS["accent"]))
            elif x["by"] == "agent":
                it.setIcon(icon("bot"))
            it.setData(Qt.UserRole, x["path"])
            it.setToolTip(x["path"] + ("  (열려 있음)" if is_current else "  (에이전트가 만듦)" if x["by"] == "agent" else ""))
            self.project_list.addItem(it)

    def scan(self, folder: str):
        self.clip_list.clear()
        self.busy.start("클립을 찾는 중")
        events_only = self.only_events.isChecked()
        # ranking needs every clip with events, not only the newest
        limit = None if events_only else NEWEST_CLIPS_SHOWN
        w = Worker(lambda prog: api.find_clips(folder, events_only=events_only, limit=limit))
        w.done.connect(self._scan_done)
        self.win.workers.append(w)
        w.start()

    def _scan_done(self, res, err):
        self.busy.stop()
        self.clips = []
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
        self.clips = res
        self._show_clips()
        self.win.statusBar().showMessage(f"{len(res)}개 클립")

    def _show_clips(self):
        self.clip_list.clear()
        if self.sort_by_score.isChecked():
            shown = [(c, f"{score['score']:>3}  {clip_list_label(c)}", " · ".join(score["reasons"]))
                     for c, score in api.rank_clips(self.clips)]
        else:
            shown = [(c, clip_list_label(c), "") for c in self.clips]
        for c, label, tooltip in shown[:NEWEST_CLIPS_SHOWN]:
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, c.path)
            it.setToolTip(tooltip or c.path)
            self.clip_list.addItem(it)
