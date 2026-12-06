"""PRO-POG-MAKER UI (PySide6): preview + minimal tweaks + agent panel. State lives in the project file;
the UI polls the file so changes made by an agent (MCP/CLI) show up live."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QFileDialog, QSplitter, QTabWidget,
                               QProgressBar, QMessageBox)

from ..config import config_dir, load_config, save_config
from ..core import api
from ..core.project import Project
from ..core.timeline import Timeline, PlanError
from ..media import AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, file_dialog_filter
from .agent_panel import AgentPanel
from .clip_panel import ClipPanel
from .edit_panel import EditPanel
from .icons import icon
from .theme import APP_NAME, SPACING, apply_theme
from .preview import PreviewPlayer
from .widgets import BusyBanner, TimelineLegend, TimelineStrip, Worker, card


def newest_output(p: Project) -> str | None:
    """The newer of the preview and the final render that exists, so an agent's render-only project still plays."""
    existing = [x for x in (p.get("outputs.preview"), p.get("outputs.render")) if x and Path(x).exists()]
    return max(existing, key=lambda x: Path(x).stat().st_mtime) if existing else None


class MainWindow(QMainWindow):
    def __init__(self, project_path: str | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · 게임 클립을 드랍싱크 쇼츠로")
        self.resize(1360, 820)
        self.setAcceptDrops(True)
        self.p: Project | None = None
        self._mtime = 0.0
        self._loading = False
        self._busy = False
        self.cfg = load_config()
        self.workers: list[Worker] = []
        # open requests made before this window started are not replayed
        self._handled_open_id = (api.take_open_request(None) or {}).get("id")
        self._heartbeat_at = 0.0
        self._link_signature = None
        self._build()
        self.statusBar().showMessage("클립을 고르거나(왼쪽 목록/드래그앤드롭) 프로젝트를 여세요")
        self.poll = QTimer(self)
        self.poll.timeout.connect(self._check_file)
        self.poll.timeout.connect(self._poll_ui_link)
        self.poll.start(700)
        if project_path:
            self.open_project(project_path)
        found_clips_dir = api.clips_dir()
        if found_clips_dir:
            self.cfg = load_config()
            self.scan(found_clips_dir["path"])
            if found_clips_dir["source"] != "config":
                self.statusBar().showMessage(f"클립 폴더를 자동으로 찾았습니다: {found_clips_dir['path']}", 8000)
        self._poll_ui_link()

    # ---------------- UI construction ----------------
    def _build(self):
        self.theme = apply_theme(QApplication.instance())
        split = QSplitter(self)
        self.setCentralWidget(split)
        split.setHandleWidth(SPACING["md"])
        split.setContentsMargins(SPACING["md"], SPACING["md"], SPACING["md"], SPACING["md"])
        self.clips = ClipPanel(self)
        split.addWidget(card(self.clips))
        split.addWidget(card(self._preview_column()))
        self.edit = EditPanel(self)
        self.agent = AgentPanel(self)
        self.agent.question_panel.answered.connect(self.on_question_answered)
        tabs = QTabWidget()
        tabs.addTab(self.edit, icon("sliders-horizontal"), "편집")
        tabs.addTab(self.agent, icon("bot"), "에이전트")
        self.tabs = tabs
        split.addWidget(card(tabs))
        split.setSizes([330, 470, 560])

    def _preview_column(self) -> QWidget:
        center = QWidget()
        cv = QVBoxLayout(center)
        cv.setContentsMargins(0, 0, 0, 0)
        self.preview = PreviewPlayer()
        self.preview.status_message.connect(lambda text: self.statusBar().showMessage(text, 5000))
        self.video, self.player = self.preview.video, self.preview.player
        cv.addWidget(self.preview, 1)
        self.prog = QProgressBar()
        self.prog.setRange(0, 100)
        self.prog.setValue(0)
        self.prog.setFormat("렌더 %p%")
        cv.addWidget(self.prog)
        self.busy = BusyBanner()
        cv.addWidget(self.busy)
        self.strip = TimelineStrip()
        cv.addWidget(self.strip)
        cv.addWidget(TimelineLegend())
        return center

    # ---------------- project IO ----------------
    def projects_dir(self) -> Path:
        d = config_dir() / "projects"
        d.mkdir(exist_ok=True)
        return d

    def open_project(self, path: str):
        try:
            self.p = api.open_project(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, APP_NAME, f"프로젝트를 열 수 없습니다: {e}")
            return
        self._mtime = self.p.mtime()
        api.add_ui_project(path, self.p.get("name"), by="human")
        self.refresh()
        self.clips.refresh_projects(str(self.p.path))
        self.statusBar().showMessage(f"프로젝트: {path}")

    def commit(self):
        if not self.p:
            return
        self.p.save()
        self._mtime = self.p.mtime()
        self.refresh()

    def _check_file(self):
        if not self.p or self._busy:
            return
        m = self.p.mtime()
        if m and m != self._mtime:
            try:
                self.p.reload()
            except Exception:
                return
            self._mtime = m
            self.refresh()
            self.statusBar().showMessage("에이전트나 CLI가 프로젝트를 바꿔서 화면을 새로 그렸습니다", 4000)

    # ---------------- link with agents (core/ui_link.py) ----------------
    def _poll_ui_link(self):
        now = time.time()
        if now - self._heartbeat_at >= api.UI_HEARTBEAT_INTERVAL_SECONDS:
            self._heartbeat_at = now
            api.ui_heartbeat(self._open_path(), self._handled_open_id)
        request = api.take_open_request(self._handled_open_id)
        if request and not self._busy:
            self._handled_open_id = request["id"]
            self.open_project(request["path"])
            self.raise_()
            self.activateWindow()
            api.ui_heartbeat(self._open_path(), self._handled_open_id)
            self.statusBar().showMessage(f"에이전트가 연 프로젝트: {request['path']}", 6000)
        signature = api.ui_link_signature()
        if signature != self._link_signature:
            self._link_signature = signature
            self.clips.refresh_projects(self._open_path() or "")
            new_ids = self.agent.question_panel.set_questions(api.pending_questions())
            if new_ids:
                self.tabs.setCurrentWidget(self.agent)
                QApplication.alert(self)
                self.statusBar().showMessage("에이전트 질문이 도착했습니다 (에이전트 탭)", 8000)

    def _open_path(self) -> str | None:
        return str(self.p.path) if self.p else None

    def on_question_answered(self, card: dict):
        self.agent.question_panel.set_questions(api.pending_questions())
        self._link_signature = api.ui_link_signature()
        self.statusBar().showMessage(f"답변 전달: {card['answer']}", 5000)

    def set_h(self, path: str, value):
        if not self.p or self._loading:
            return
        self.p.set(path, value, actor="human")
        self._replan()
        self.commit()

    def _replan(self):
        if self.p and self.p.get("music.path") and self.p.get("analysis.music"):
            try:
                api.plan(self.p)
            except PlanError as e:
                self.statusBar().showMessage(f"플랜 실패: {e}", 6000)

    # ---------------- refresh from state ----------------
    def refresh(self):
        p = self.p
        if not p:
            return
        self._loading = True
        try:
            self.edit.refresh(p)
            tl = p.get("analysis.timeline")
            self.strip.set_timeline(Timeline.from_dict(tl) if tl else None)
            self.agent.refresh(p)
            pv = newest_output(p)
            if pv and getattr(self, "_loaded_preview", None) != (pv, Path(pv).stat().st_mtime):
                self._loaded_preview = (pv, Path(pv).stat().st_mtime)
                self.preview.load(pv, position_ms=1500)
            self.setWindowTitle(f"{APP_NAME} — {p.get('name')}")
        finally:
            self._loading = False

    # ---------------- actions ----------------
    def closeEvent(self, event):
        self.preview.ensure_stopped()
        api.ui_closed()
        super().closeEvent(event)

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "클립 폴더", self.cfg.get("clips_dir") or str(Path.home()))
        if d:
            self.cfg["clips_dir"] = d
            save_config(self.cfg)
            self.scan(d)

    def pick_project(self):
        f, _ = QFileDialog.getOpenFileName(self, "프로젝트", str(self.projects_dir()), "Project (*.json)")
        if f:
            self.open_project(f)

    def scan(self, folder: str):
        self.clips.scan(folder)

    def new_from_clip(self, clip_path: str):
        stem = Path(clip_path).stem
        proj = self.projects_dir() / f"{stem}.pogproject.json"
        self.p = api.create_project(proj, clip_path, self.p.get("music.path") if self.p else None, actor="human")
        self.cfg = load_config()
        self._mtime = self.p.mtime()
        api.analyze_clip(self.p)
        self.p.set_derived("title.candidates", api.suggest_titles(api.clip_info(self.p), None))
        self.commit()
        if self.p.get("music.path"):
            self.run_auto()
        else:
            self.statusBar().showMessage("음악을 선택하면 자동으로 만들어집니다", 6000)
            self.pick_music()

    def pick_music(self):
        if not self.p:
            QMessageBox.information(self, APP_NAME, "먼저 클립을 고르세요")
            return
        f, _ = QFileDialog.getOpenFileName(self, "음악 파일", "", file_dialog_filter("Audio", AUDIO_EXTENSIONS))
        if f:
            self.p.set("music.path", f, actor="human")
            self.p.set_derived("analysis.music", None)
            self.commit()
            self.run_auto()

    def _run_bg(self, fn, on_done, busy_text: str = "작업 중"):
        if self._busy:
            return
        self._busy = True
        self.busy.start(busy_text)
        for b in self.edit.action_buttons:
            b.setEnabled(False)
        w = Worker(fn)
        w.progress.connect(lambda x: self.prog.setValue(int(x * 100)))

        def fin(res, err):
            self._busy = False
            self.busy.stop()
            for b in self.edit.action_buttons:
                b.setEnabled(True)
            self.prog.setValue(100 if not err else 0)
            if err:
                self.statusBar().showMessage(f"오류: {err}", 10000)
                QMessageBox.warning(self, APP_NAME, str(err))
            else:
                on_done(res)
        w.done.connect(fin)
        self.workers.append(w)
        w.start()

    def run_auto(self):
        if not self.p:
            return
        if not self.p.get("music.path"):
            self.pick_music()
            return
        self._run_bg(lambda prog: api.auto_edit(self.p), lambda _r: (self.commit(), self.run_render(True)),
                     "자동 편집 중: 음악을 분석하고 킬을 드랍에 맞추고 있어요")

    def run_render(self, preview: bool):
        if not self.p:
            return
        if not self.p.get("music.path"):
            self.pick_music()
            return

        def done(out):
            self.commit()
            self.statusBar().showMessage(f"완료: {out}", 10000)
            if not preview:
                QMessageBox.information(self, APP_NAME, f"렌더 완료\n{out}")
            self.player.play()
        self._run_bg(lambda prog: api.render(self.p, preview=preview, progress=prog), done,
                     "미리보기를 만드는 중" if preview else "최종 영상(1080×1920)을 렌더하는 중")

    # ---------------- drag & drop ----------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            f = Path(u.toLocalFile())
            if f.is_dir():
                self.cfg["clips_dir"] = str(f)
                save_config(self.cfg)
                self.scan(str(f))
            elif f.suffix.lower() in VIDEO_EXTENSIONS:
                self.new_from_clip(str(f))
            elif f.suffix.lower() in AUDIO_EXTENSIONS and self.p:
                self.p.set("music.path", str(f), actor="human")
                self.p.set_derived("analysis.music", None)
                self.commit()
                self.run_auto()
            elif f.name.endswith(".json"):
                self.open_project(str(f))


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    win = MainWindow(argv[0] if argv else None)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
