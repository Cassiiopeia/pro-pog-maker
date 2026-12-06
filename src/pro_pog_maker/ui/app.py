"""PRO-POG-MAKER UI (PySide6): preview + minimal tweaks + agent panel. State lives in the project file;
the UI polls the file so changes made by an agent (MCP/CLI) show up live."""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QUrl, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QImage
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QListWidget, QListWidgetItem, QSlider, QComboBox, QLineEdit, QCheckBox, QFileDialog,
                               QSplitter, QTabWidget, QToolButton, QProgressBar, QMessageBox, QGroupBox)

from ..config import config_dir, load_config, save_config
from ..core import api
from ..core.project import Project
from ..core.timeline import Timeline, PlanError
from ..media import AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, file_dialog_filter
from .question_panel import QuestionPanel

APP_NAME = "PRO-POG-MAKER"
STYLE_LABELS = {"A": "A · 드랍싱크", "B": "B · 위기→반전", "C": "C · 스피드램프 POG"}
SEG_COLORS = {"hook": "#e0a030", "hook-crisis": "#c04040", "hook-pog": "#e0a030", "rewind": "#7a7a9a",
              "build": "#3a7ac0", "crisis-slowmo": "#a03030", "beat": "#3a9ac0", "slowmo": "#c06a30",
              "drop-freeze": "#f0f0f0", "drop-slowmo": "#e08a30", "tail": "#3ab07a", "replay": "#8a5ac0"}

QSS = """
QWidget { background:#15171c; color:#e6e8ee; font-size:13px; }
QGroupBox { border:1px solid #2c303a; border-radius:6px; margin-top:10px; padding-top:8px; }
QGroupBox::title { subcontrol-origin: margin; left:8px; color:#8fa3c8; }
QPushButton { background:#2a3040; border:1px solid #3a4258; border-radius:5px; padding:6px 10px; }
QPushButton:hover { background:#36405a; } QPushButton:disabled { color:#666; }
QPushButton#primary { background:#2f6fe0; border-color:#4a86f0; font-weight:bold; }
QListWidget, QLineEdit, QComboBox, QPlainTextEdit { background:#1d2027; border:1px solid #2c303a; border-radius:4px; }
QToolButton { background:transparent; border:none; } QToolButton:checked { color:#ffcc33; }
QSlider::groove:horizontal { height:4px; background:#2c303a; } QSlider::handle:horizontal { width:14px; margin:-6px 0; background:#4a86f0; border-radius:7px; }
QProgressBar { border:1px solid #2c303a; border-radius:4px; text-align:center; } QProgressBar::chunk { background:#2f6fe0; }
"""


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
        self.setStyleSheet("background:#000;")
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
        p.fillRect(self.rect(), QColor("#1d2027"))
        if not self.tl or self.tl.total <= 0:
            p.setPen(QColor("#667"))
            p.drawText(self.rect(), Qt.AlignCenter, "타임라인 (음악 선택 후 자동 만들기)")
            return
        W, H = self.width() - 8, self.height()
        sc = W / self.tl.total
        for s in self.tl.segments:
            r = QRectF(4 + s.out_start * sc, 8, max(s.out_dur * sc - 1, 1), H - 28)
            p.fillRect(r, QColor(SEG_COLORS.get(s.label, "#556")))
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        for b in self.tl.beats_out:
            x = 4 + b * sc
            p.drawLine(int(x), H - 18, int(x), H - 10)
        x = 4 + self.tl.drop_out * sc
        p.setPen(QPen(QColor("#ff4060"), 2))
        p.drawLine(int(x), 2, int(x), H - 14)
        p.setPen(QColor("#ff8090"))
        p.drawText(int(x) + 4, H - 2, f"DROP/킬 {self.tl.drop_out:.2f}s")
        p.setPen(QColor("#99a"))
        p.drawText(4, H - 2, "0s")
        p.drawText(W - 40, H - 2, f"{self.tl.total:.1f}s")


class LockedRow(QWidget):
    """control + lock toggle (🔒 = human value preserved on agent resync)."""
    def __init__(self, label: str, control: QWidget, path: str, win: "MainWindow"):
        super().__init__()
        self.path, self.win = path, win
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel(label)
        self.label.setMinimumWidth(78)
        self.lock = QToolButton()
        self.lock.setCheckable(True)
        self.lock.setText("🔓")
        self.lock.setToolTip("잠금: 사람이 정한 값 — 에이전트 resync가 덮어쓰지 않음")
        self.lock.toggled.connect(self._toggled)
        self.lock.setStyleSheet('color:#445;')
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
        self.lock.setText("🔒" if on else "🔓")
        self.lock.setStyleSheet("" if on else "color:#445;")


class MainWindow(QMainWindow):
    def __init__(self, project_path: str | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — 게임 클립 → 드랍싱크 쇼츠")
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
        if self.cfg.get("clips_dir"):
            self.scan(self.cfg["clips_dir"])
        self._poll_ui_link()

    # ---------------- UI construction ----------------
    def _build(self):
        self.setStyleSheet(QSS)
        split = QSplitter(self)
        self.setCentralWidget(split)
        # left: clips
        left = QWidget()
        lv = QVBoxLayout(left)
        row = QHBoxLayout()
        b = QPushButton("폴더 열기…")
        b.clicked.connect(self.pick_folder)
        b2 = QPushButton("프로젝트 열기…")
        b2.clicked.connect(self.pick_project)
        row.addWidget(b)
        row.addWidget(b2)
        lv.addLayout(row)
        lv.addWidget(QLabel("쇼츠 프로젝트 (에이전트가 만든 것 포함, 더블클릭으로 열기)"))
        self.project_list = QListWidget()
        self.project_list.setMaximumHeight(170)
        self.project_list.itemDoubleClicked.connect(lambda it: self.open_project(it.data(Qt.UserRole)))
        lv.addWidget(self.project_list)
        self.only_events = QCheckBox("킬 이벤트 있는 클립만")
        self.only_events.setChecked(True)
        lv.addWidget(self.only_events)
        self.clip_list = QListWidget()
        self.clip_list.itemDoubleClicked.connect(lambda it: self.new_from_clip(it.data(Qt.UserRole)))
        lv.addWidget(self.clip_list, 1)
        nb = QPushButton("이 클립으로 쇼츠 만들기")
        nb.setObjectName("primary")
        nb.clicked.connect(lambda: self.clip_list.currentItem() and self.new_from_clip(self.clip_list.currentItem().data(Qt.UserRole)))
        lv.addWidget(nb)
        hint = QLabel("파일/폴더를 창에 끌어다 놓아도 됩니다")
        hint.setStyleSheet("color:#778;")
        lv.addWidget(hint)
        split.addWidget(left)
        # center: preview
        center = QWidget()
        cv = QVBoxLayout(center)
        self.video = VideoView()
        self.video.setMinimumSize(300, 530)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.setVideoSink(self.video.sink)
        cv.addWidget(self.video, 1)
        pr = QHBoxLayout()
        self.play_btn = QPushButton("▶ / ⏸")
        self.play_btn.clicked.connect(self.toggle_play)
        self.prog = QProgressBar()
        self.prog.setRange(0, 100)
        self.prog.setValue(0)
        pr.addWidget(self.play_btn)
        pr.addWidget(self.prog, 1)
        cv.addLayout(pr)
        self.strip = TimelineStrip()
        cv.addWidget(self.strip)
        split.addWidget(center)
        # right: tabs
        tabs = QTabWidget()
        tabs.addTab(self._edit_tab(), "편집")
        tabs.addTab(self._agent_tab(), "에이전트")
        self.tabs = tabs
        split.addWidget(tabs)
        split.setSizes([330, 470, 560])

    def _edit_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.rows: list[LockedRow] = []

        def add(label, ctrl, path):
            r = LockedRow(label, ctrl, path, self)
            self.rows.append(r)
            return r

        g = QGroupBox("음악")
        gv = QVBoxLayout(g)
        mrow = QHBoxLayout()
        self.music_lbl = QLabel("(없음)")
        self.music_lbl.setWordWrap(True)
        mb = QPushButton("음악 선택…")
        mb.clicked.connect(self.pick_music)
        mrow.addWidget(self.music_lbl, 1)
        mrow.addWidget(mb)
        gv.addLayout(mrow)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        gv.addWidget(add("음악 볼륨", self.vol, "music.volume"))
        self.drop_combo = QComboBox()
        gv.addWidget(add("드랍 선택", self.drop_combo, "sync.drop_index"))
        self.offset = QSlider(Qt.Horizontal)
        self.offset.setRange(-600, 600)
        self.offset_lbl = QLabel("0 ms")
        orow = QWidget()
        oh = QHBoxLayout(orow)
        oh.setContentsMargins(0, 0, 0, 0)
        oh.addWidget(self.offset, 1)
        oh.addWidget(self.offset_lbl)
        gv.addWidget(add("킬↔드랍 미세조정", orow, "sync.offset_ms"))
        v.addWidget(g)

        g = QGroupBox("구성")
        gv = QVBoxLayout(g)
        self.reco_lbl = QLabel("")
        self.reco_lbl.setWordWrap(True)
        self.reco_lbl.setStyleSheet("color:#9ab;")
        gv.addWidget(self.reco_lbl)
        self.style_combo = QComboBox()
        for k, t in STYLE_LABELS.items():
            self.style_combo.addItem(t, k)
        gv.addWidget(add("스타일", self.style_combo, "style"))
        self.layout_combo = QComboBox()
        for k, t in (("template", "채널 템플릿(검정+제목)"), ("blur", "블러 배경+16:9"), ("crop", "꽉찬 중앙 크롭")):
            self.layout_combo.addItem(t, k)
        gv.addWidget(add("레이아웃", self.layout_combo, "layout"))
        self.intro_combo = QComboBox()
        self.intro_combo.addItem("훅 1초 + 되감기", "hook")
        self.intro_combo.addItem("인트로 없음 (바로 본론)", "none")
        gv.addWidget(add("인트로", self.intro_combo, "intro"))
        self.len_s = QSlider(Qt.Horizontal)
        self.len_s.setRange(15, 45)
        self.len_lbl = QLabel("30s")
        lrow = QWidget()
        lh = QHBoxLayout(lrow)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.addWidget(self.len_s, 1)
        lh.addWidget(self.len_lbl)
        gv.addWidget(add("전체 길이", lrow, "length_sec"))
        self.trim_a = QSlider(Qt.Horizontal)
        self.trim_b = QSlider(Qt.Horizontal)
        self.trim_lbl = QLabel("")
        trow = QWidget()
        th = QVBoxLayout(trow)
        th.setContentsMargins(0, 0, 0, 0)
        th.addWidget(self.trim_a)
        th.addWidget(self.trim_b)
        th.addWidget(self.trim_lbl)
        gv.addWidget(add("원본 구간(시작/끝)", trow, "trim"))
        v.addWidget(g)

        g = QGroupBox("제목 · 오버레이")
        gv = QVBoxLayout(g)
        self.title_combo = QComboBox()
        self.title_combo.activated.connect(self.on_title_pick)
        gv.addWidget(QLabel("제목 후보 (고르면 적용)"))
        gv.addWidget(self.title_combo)
        self.tag_edit, self.text_edit, self.hook_edit = QLineEdit(), QLineEdit(), QLineEdit()
        for lab, ed, path in (("윗줄", self.tag_edit, "title.tag"), ("제목", self.text_edit, "title.text"),
                              ("훅 텍스트", self.hook_edit, "title.hook")):
            gv.addWidget(add(lab, ed, path))
            ed.editingFinished.connect(lambda e=ed, pth=path: self.on_text(pth, e))
        self.ov_check = QCheckBox("채널 오버레이 표시")
        gv.addWidget(add("오버레이", self.ov_check, "overlay.enabled"))
        self.handle_edit = QLineEdit()
        self.handle_edit.editingFinished.connect(lambda: self.on_text("overlay.handle", self.handle_edit))
        gv.addWidget(add("채널 주소", self.handle_edit, "overlay.handle"))
        v.addWidget(g)

        br = QHBoxLayout()
        self.auto_btn = QPushButton("자동 만들기")
        self.auto_btn.setObjectName("primary")
        self.auto_btn.clicked.connect(self.run_auto)
        self.prev_btn = QPushButton("미리보기 갱신")
        self.prev_btn.clicked.connect(lambda: self.run_render(True))
        self.render_btn = QPushButton("최종 렌더 (1080×1920)")
        self.render_btn.clicked.connect(lambda: self.run_render(False))
        for b in (self.auto_btn, self.prev_btn, self.render_btn):
            br.addWidget(b)
        v.addLayout(br)
        v.addStretch(1)
        # wire controls
        self.vol.sliderReleased.connect(lambda: self.set_h("music.volume", self.vol.value() / 100))
        self.vol.actionTriggered.connect(lambda *_: not self.vol.isSliderDown() and QTimer.singleShot(0, lambda: self.set_h("music.volume", self.vol.value() / 100)))
        self.offset.valueChanged.connect(lambda v_: self.offset_lbl.setText(f"{v_} ms"))
        self.offset.sliderReleased.connect(lambda: self.set_h("sync.offset_ms", float(self.offset.value())))
        self.len_s.valueChanged.connect(lambda v_: self.len_lbl.setText(f"{v_}s"))
        self.len_s.sliderReleased.connect(lambda: self.set_h("length_sec", float(self.len_s.value())))
        self.trim_a.sliderReleased.connect(self.commit_trim)
        self.trim_b.sliderReleased.connect(self.commit_trim)
        self.trim_a.valueChanged.connect(self._trim_label)
        self.trim_b.valueChanged.connect(self._trim_label)
        self.style_combo.activated.connect(lambda i: self.set_h("style", self.style_combo.itemData(i)))
        self.layout_combo.activated.connect(lambda i: self.set_h("layout", self.layout_combo.itemData(i)))
        self.intro_combo.activated.connect(lambda i: self.set_h("intro", self.intro_combo.itemData(i)))
        self.drop_combo.activated.connect(lambda i: self.set_h("sync.drop_index", i))
        self.ov_check.toggled.connect(lambda on: self.set_h("overlay.enabled", bool(on)))
        return w

    def _agent_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.question_panel = QuestionPanel()
        self.question_panel.answered.connect(self.on_question_answered)
        v.addWidget(self.question_panel)
        v.addWidget(QLabel("에이전트에게 요청 (MCP get_pending_requests로 가져감)"))
        rr = QHBoxLayout()
        self.req_edit = QLineEdit()
        self.req_edit.setPlaceholderText("예: 지금 수정한 걸로 음악 다시 맞춰줘 / 더 신나는 곡 추천해줘")
        self.req_edit.returnPressed.connect(self.send_request)
        sb = QPushButton("보내기")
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
        ab = QPushButton("수락")
        ab.clicked.connect(lambda: self.resolve_sug(True))
        rb = QPushButton("거절")
        rb.clicked.connect(lambda: self.resolve_sug(False))
        sr.addWidget(ab)
        sr.addWidget(rb)
        v.addLayout(sr)
        hr = QHBoxLayout()
        hr.addWidget(QLabel("활동 로그 / 변경 이력"))
        ub = QPushButton("마지막 변경 되돌리기")
        ub.clicked.connect(self.do_undo)
        hr.addWidget(ub)
        v.addLayout(hr)
        self.log_list = QListWidget()
        self.log_list.setMinimumHeight(140)
        v.addWidget(self.log_list, 1)
        return w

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
        self._refresh_project_list()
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
            self.statusBar().showMessage("프로젝트 파일 변경 감지 → 화면 갱신 (에이전트/CLI 수정)", 4000)

    # ---------------- link with agents (core/ui_link.py) ----------------
    def _poll_ui_link(self):
        now = time.time()
        if now - self._heartbeat_at >= api.UI_HEARTBEAT_INTERVAL_SECONDS:
            self._heartbeat_at = now
            api.ui_heartbeat(str(self.p.path) if self.p else None, self._handled_open_id)
        request = api.take_open_request(self._handled_open_id)
        if request and not self._busy:
            self._handled_open_id = request["id"]
            self.open_project(request["path"])
            self.raise_()
            self.activateWindow()
            api.ui_heartbeat(str(self.p.path) if self.p else None, self._handled_open_id)
            self.statusBar().showMessage(f"에이전트가 연 프로젝트: {request['path']}", 6000)
        signature = api.ui_link_signature()
        if signature != self._link_signature:
            self._link_signature = signature
            self._refresh_project_list()
            new_ids = self.question_panel.set_questions(api.pending_questions())
            if new_ids:
                self.tabs.setCurrentIndex(1)
                QApplication.alert(self)
                self.statusBar().showMessage("에이전트 질문이 도착했습니다 (에이전트 탭)", 8000)

    def _refresh_project_list(self):
        current = str(self.p.path.resolve()) if self.p else ""
        self.project_list.clear()
        for x in reversed(api.list_ui_projects()["projects"]):
            is_current = Path(x["path"]).resolve() == Path(current) if current else False
            mark = "▶ " if is_current else ("🤖 " if x["by"] == "agent" else "")
            item = QListWidgetItem(f"{mark}{x['name']}" + ("" if x["exists"] else " (파일 없음)"))
            item.setData(Qt.UserRole, x["path"])
            item.setToolTip(x["path"])
            self.project_list.addItem(item)

    def on_question_answered(self, card: dict):
        self.question_panel.set_questions(api.pending_questions())
        self._link_signature = api.ui_link_signature()
        self.statusBar().showMessage(f"답변 전달: {card['answer']}", 5000)

    def closeEvent(self, e):
        api.ui_closed()
        super().closeEvent(e)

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

    def on_text(self, path, edit: QLineEdit):
        if self.p and not self._loading and edit.text() != (self.p.get(path) or ""):
            self.set_h(path, edit.text())

    def on_title_pick(self, i):
        if self.p and not self._loading:
            api.pick_title(self.p, i, actor="human")
            self.commit()

    def commit_trim(self):
        if not self.p or self._loading:
            return
        a, b = self.trim_a.value() / 10, self.trim_b.value() / 10
        dur = (self.p.get("analysis.clip") or {}).get("duration", 0)
        ch = {"trim.start": a if a > 0.05 else None, "trim.end": b if b < dur - 0.05 else None}
        self.p.set_many(ch, actor="human", summary=f"trim {a:.1f}–{b:.1f}s")
        self.p.lock("trim")
        self._replan()
        self.commit()

    def _trim_label(self):
        self.trim_lbl.setText(f"{self.trim_a.value() / 10:.1f}s – {self.trim_b.value() / 10:.1f}s")

    # ---------------- refresh from state ----------------
    def refresh(self):
        p = self.p
        if not p:
            return
        self._loading = True
        try:
            m = p.get("music.path")
            self.music_lbl.setText(Path(m).name if m else "(음악을 선택하세요)")
            self.vol.setValue(int(float(p.get("music.volume", 0.9)) * 100))
            self.offset.setValue(int(float(p.get("sync.offset_ms", 0))))
            self.offset_lbl.setText(f"{self.offset.value()} ms")
            self.style_combo.setCurrentIndex(max(0, self.style_combo.findData(p.get("style", "A"))))
            self.layout_combo.setCurrentIndex(max(0, self.layout_combo.findData(p.get("layout", "template"))))
            self.intro_combo.setCurrentIndex(max(0, self.intro_combo.findData(p.get("intro", "hook"))))
            self.len_s.setValue(int(float(p.get("length_sec", 30))))
            clip = p.get("analysis.clip") or {}
            dur = float(clip.get("duration", 60) or 60)
            for s in (self.trim_a, self.trim_b):
                s.setRange(0, int(dur * 10))
            self.trim_a.setValue(int((p.get("trim.start") or 0) * 10))
            self.trim_b.setValue(int((p.get("trim.end") or dur) * 10))
            self._trim_label()
            ma = p.get("analysis.music")
            self.drop_combo.clear()
            if ma:
                ranked = sorted(ma["drops"], key=lambda d: -d["score"])
                for i, d in enumerate(ranked):
                    self.drop_combo.addItem(f"#{i + 1}  {d['time']:.1f}s (강도 {d['score']:.2f})")
                self.drop_combo.setCurrentIndex(min(int(p.get("sync.drop_index", 0)), max(self.drop_combo.count() - 1, 0)))
            reco = p.get("analysis.style_reco")
            if reco:
                self.reco_lbl.setText(f"추천: {reco['style']} {reco['name']} — {reco['reason']}\n권장 길이 25~38초 (채널 데이터상 조회 ↑)")
            self.title_combo.clear()
            for c in p.get("title.candidates") or []:
                self.title_combo.addItem(f"{c['tag']} / {c['text']}")
            self.tag_edit.setText(p.get("title.tag") or "")
            self.text_edit.setText(p.get("title.text") or "")
            self.hook_edit.setText(p.get("title.hook") or "")
            self.ov_check.setChecked(bool(p.get("overlay.enabled", True)))
            self.handle_edit.setText(p.get("overlay.handle") or "")
            for r in self.rows:
                r.refresh(p)
            tl = p.get("analysis.timeline")
            self.strip.set_timeline(Timeline.from_dict(tl) if tl else None)
            # agent panel
            self.req_list.clear()
            for r in p.get("requests")[-8:]:
                self.req_list.addItem(f"[{r['status']}] {r['text']}" + (f"  → {r['result']}" if r["result"] else ""))
            self.sug_list.clear()
            for s in p.get("suggestions"):
                if s["status"] == "open":
                    it = QListWidgetItem("💡 " + s["text"])
                    it.setData(Qt.UserRole, s["id"])
                    self.sug_list.addItem(it)
            self.log_list.clear()
            for a in reversed(p.get("activity")[-60:]):
                self.log_list.addItem(f"{a['ts'][11:]}  {a['text']}")
            pv = p.get("outputs.preview")
            if pv and Path(pv).exists() and getattr(self, "_loaded_preview", None) != (pv, Path(pv).stat().st_mtime):
                self._loaded_preview = (pv, Path(pv).stat().st_mtime)
                self.player.setSource(QUrl.fromLocalFile(pv))
                self.player.pause()
                self.player.setPosition(1500)
            self.setWindowTitle(f"{APP_NAME} — {p.get('name')}")
        finally:
            self._loading = False

    # ---------------- actions ----------------
    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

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
        from ..core.scan import scan_folder
        self.clip_list.clear()
        self.clip_list.addItem("스캔 중…")
        ev = self.only_events.isChecked()
        w = Worker(lambda prog: scan_folder(folder, with_events_only=ev, limit=80))
        w.done.connect(self._scan_done)
        self.workers.append(w)
        w.start()

    def _scan_done(self, res, err):
        self.clip_list.clear()
        if err:
            self.clip_list.addItem(f"스캔 실패: {err}")
            return
        for c in res:
            ev = " ".join(f"{'K' if e.type == 'KILL' else 'D' if e.type == 'DEATH' else e.type[0]}{e.t:.0f}" for e in c.events if e.type in ("KILL", "DEATH"))
            it = QListWidgetItem(f"{c.date[5:16]} {c.duration:.0f}s  [{c.trigger or '-'}]  {ev}")
            it.setData(Qt.UserRole, c.path)
            self.clip_list.addItem(it)
        self.statusBar().showMessage(f"{len(res)}개 클립")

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

    def _run_bg(self, fn, on_done):
        if self._busy:
            return
        self._busy = True
        for b in (self.auto_btn, self.prev_btn, self.render_btn):
            b.setEnabled(False)
        w = Worker(fn)
        w.progress.connect(lambda x: self.prog.setValue(int(x * 100)))

        def fin(res, err):
            self._busy = False
            for b in (self.auto_btn, self.prev_btn, self.render_btn):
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
        self.statusBar().showMessage("자동 편집 중… (음악 분석 → 드랍 싱크)")
        self._run_bg(lambda prog: api.auto_edit(self.p), lambda _r: (self.commit(), self.run_render(True)))

    def run_render(self, preview: bool):
        if not self.p:
            return
        if not self.p.get("music.path"):
            self.pick_music()
            return
        self.statusBar().showMessage("렌더 중…")

        def done(out):
            self.commit()
            self.statusBar().showMessage(f"완료: {out}", 10000)
            if not preview:
                QMessageBox.information(self, APP_NAME, f"렌더 완료\n{out}")
            self.player.play()
        self._run_bg(lambda prog: api.render(self.p, preview=preview, progress=prog), done)

    def send_request(self):
        t = self.req_edit.text().strip()
        if t and self.p:
            self.p.add_request(t)
            self.commit()
            self.req_edit.clear()

    def resolve_sug(self, accept: bool):
        it = self.sug_list.currentItem()
        if it and self.p:
            self.p.resolve_suggestion(it.data(Qt.UserRole), accept)
            self._replan()
            self.commit()

    def do_undo(self):
        if self.p:
            try:
                self.p.undo()
                self._replan()
                self.commit()
            except ValueError as e:
                self.statusBar().showMessage(str(e), 4000)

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
