"""Right-hand "편집" tab: music, composition, title/overlay controls and the action buttons."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QComboBox, QLineEdit,
                               QCheckBox, QGroupBox)
from superqt import QLabeledDoubleRangeSlider
from superqt.utils import qthrottled

from ..core import api
from ..core.project import Project
from ..core.timeline import PlanError
from .theme import COLORS, STYLE_LABELS
from .icons import icon
from .widgets import LockedRow

if TYPE_CHECKING:
    from .app import MainWindow


class EditPanel(QWidget):
    def __init__(self, win: "MainWindow"):
        super().__init__()
        self.win = win
        self.rows: list[LockedRow] = []
        v = QVBoxLayout(self)
        v.addWidget(self._music_group())
        v.addWidget(self._composition_group())
        v.addWidget(self._title_group())
        v.addLayout(self._action_row())
        v.addStretch(1)
        self._wire_controls()

    def _row(self, label: str, control: QWidget, path: str) -> LockedRow:
        row = LockedRow(label, control, path, self.win)
        self.rows.append(row)
        return row

    def _music_group(self) -> QGroupBox:
        g = QGroupBox("음악")
        gv = QVBoxLayout(g)
        mrow = QHBoxLayout()
        self.music_lbl = QLabel("(없음)")
        self.music_lbl.setWordWrap(True)
        mb = QPushButton(icon("music"), "음악 선택")
        mb.setObjectName("secondary")
        mb.clicked.connect(self.win.pick_music)
        mrow.addWidget(self.music_lbl, 1)
        mrow.addWidget(mb)
        gv.addLayout(mrow)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        gv.addWidget(self._row("음악 볼륨", self.vol, "music.volume"))
        self.drop_combo = QComboBox()
        gv.addWidget(self._row("드랍 선택", self.drop_combo, "sync.drop_index"))
        self.offset = QSlider(Qt.Horizontal)
        self.offset.setRange(-600, 600)
        self.offset_lbl = QLabel("0 ms")
        orow = QWidget()
        oh = QHBoxLayout(orow)
        oh.setContentsMargins(0, 0, 0, 0)
        oh.addWidget(self.offset, 1)
        oh.addWidget(self.offset_lbl)
        gv.addWidget(self._row("킬·드랍 미세조정", orow, "sync.offset_ms"))
        return g

    def _composition_group(self) -> QGroupBox:
        g = QGroupBox("구성")
        gv = QVBoxLayout(g)
        self.reco_lbl = QLabel("")
        self.reco_lbl.setWordWrap(True)
        self.reco_lbl.setObjectName("muted")
        gv.addWidget(self.reco_lbl)
        self.style_combo = QComboBox()
        for k, t in STYLE_LABELS.items():
            self.style_combo.addItem(t, k)
        gv.addWidget(self._row("스타일", self.style_combo, "style"))
        self.layout_combo = QComboBox()
        for k, t in (("template", "채널 템플릿(검정+제목)"), ("blur", "블러 배경+16:9"), ("crop", "꽉찬 중앙 크롭")):
            self.layout_combo.addItem(t, k)
        gv.addWidget(self._row("레이아웃", self.layout_combo, "layout"))
        self.intro_combo = QComboBox()
        self.intro_combo.addItem("훅 1초 + 되감기", "hook")
        self.intro_combo.addItem("인트로 없음 (바로 본론)", "none")
        gv.addWidget(self._row("인트로", self.intro_combo, "intro"))
        self.len_s = QSlider(Qt.Horizontal)
        self.len_s.setRange(15, 45)
        self.len_lbl = QLabel("30s")
        lrow = QWidget()
        lh = QHBoxLayout(lrow)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.addWidget(self.len_s, 1)
        lh.addWidget(self.len_lbl)
        gv.addWidget(self._row("전체 길이", lrow, "length_sec"))
        # Two-handle start/end slider with editable second fields (superqt, BSD-3-Clause).
        self.trim = QLabeledDoubleRangeSlider(Qt.Horizontal)
        self.trim.setDecimals(1)
        self.trim.setSingleStep(0.1)
        self.trim.setRange(0.0, 60.0)
        self.trim.setValue((0.0, 60.0))
        gv.addWidget(self._row("원본 구간(시작/끝)", self.trim, "trim"))
        return g

    def _title_group(self) -> QGroupBox:
        g = QGroupBox("제목 · 오버레이")
        gv = QVBoxLayout(g)
        self.title_combo = QComboBox()
        self.title_combo.activated.connect(self.on_title_pick)
        gv.addWidget(QLabel("제목 후보 (고르면 적용)"))
        gv.addWidget(self.title_combo)
        self.tag_edit, self.text_edit, self.hook_edit = QLineEdit(), QLineEdit(), QLineEdit()
        for lab, ed, path in (("윗줄", self.tag_edit, "title.tag"), ("제목", self.text_edit, "title.text"),
                              ("훅 텍스트", self.hook_edit, "title.hook")):
            gv.addWidget(self._row(lab, ed, path))
            ed.editingFinished.connect(lambda e=ed, pth=path: self.on_text(pth, e))
        self.ov_check = QCheckBox("채널 오버레이 표시")
        gv.addWidget(self._row("오버레이", self.ov_check, "overlay.enabled"))
        self.handle_edit = QLineEdit()
        self.handle_edit.editingFinished.connect(lambda: self.on_text("overlay.handle", self.handle_edit))
        gv.addWidget(self._row("채널 주소", self.handle_edit, "overlay.handle"))
        return g

    def _action_row(self) -> QHBoxLayout:
        br = QHBoxLayout()
        self.auto_btn = QPushButton(icon("sparkles", COLORS["on_accent"]), "자동 만들기")
        self.auto_btn.setObjectName("primary")
        self.auto_btn.clicked.connect(self.win.run_auto)
        self.prev_btn = QPushButton(icon("refresh-cw"), "미리보기 갱신")
        self.prev_btn.setObjectName("secondary")
        self.prev_btn.clicked.connect(lambda: self.win.run_render(True))
        self.render_btn = QPushButton(icon("film"), "최종 렌더 1080×1920")
        self.render_btn.setObjectName("secondary")
        self.render_btn.clicked.connect(lambda: self.win.run_render(False))
        for b in (self.auto_btn, self.prev_btn, self.render_btn):
            br.addWidget(b)
        return br

    def _wire_controls(self):
        self.vol.sliderReleased.connect(lambda: self.win.set_h("music.volume", self.vol.value() / 100))
        self.vol.actionTriggered.connect(lambda *_: not self.vol.isSliderDown() and QTimer.singleShot(0, lambda: self.win.set_h("music.volume", self.vol.value() / 100)))
        self.offset.valueChanged.connect(lambda v_: self.offset_lbl.setText(f"{v_} ms"))
        self.offset.sliderReleased.connect(lambda: self.win.set_h("sync.offset_ms", float(self.offset.value())))
        self.len_s.valueChanged.connect(lambda v_: self.len_lbl.setText(f"{v_}s"))
        self.len_s.sliderReleased.connect(lambda: self.win.set_h("length_sec", float(self.len_s.value())))
        self.trim.sliderReleased.connect(self.commit_trim)
        self.trim.editingFinished.connect(self.commit_trim)
        self._preview_trim = qthrottled(self._preview_trim_now, timeout=80)
        self.trim.valueChanged.connect(lambda _value: self._preview_trim())
        self.style_combo.activated.connect(lambda i: self.win.set_h("style", self.style_combo.itemData(i)))
        self.layout_combo.activated.connect(lambda i: self.win.set_h("layout", self.layout_combo.itemData(i)))
        self.intro_combo.activated.connect(lambda i: self.win.set_h("intro", self.intro_combo.itemData(i)))
        self.drop_combo.activated.connect(lambda i: self.win.set_h("sync.drop_index", i))
        self.ov_check.toggled.connect(lambda on: self.win.set_h("overlay.enabled", bool(on)))

    @property
    def action_buttons(self) -> tuple[QPushButton, ...]:
        return (self.auto_btn, self.prev_btn, self.render_btn)

    def on_text(self, path, edit: QLineEdit):
        if self.win.p and not self.win._loading and edit.text() != (self.win.p.get(path) or ""):
            self.win.set_h(path, edit.text())

    def on_title_pick(self, i):
        if self.win.p and not self.win._loading:
            api.pick_title(self.win.p, i, actor="human")
            self.win.commit()

    def commit_trim(self):
        if not self.win.p or self.win._loading:
            return
        a, b = (round(v, 1) for v in self.trim.value())
        dur = (self.win.p.get("analysis.clip") or {}).get("duration", 0)
        ch = {"trim.start": a if a > 0.05 else None, "trim.end": b if b < dur - 0.05 else None}
        self.win.p.set_many(ch, actor="human", summary=f"trim {a:.1f}–{b:.1f}s")
        self.win.p.lock("trim")
        self.win._replan()
        self.win.commit()

    def _preview_trim_now(self):
        """While a handle is dragged, redraw the timeline strip for that trim without saving anything."""
        p = self.win.p
        if not p or self.win._loading or not (p.get("analysis.clip") and p.get("analysis.music")):
            return
        draft = Project(p.path, copy.deepcopy(p.data))
        start, end = self.trim.value()
        draft.data["trim"] = {"start": start, "end": end}
        try:
            self.win.strip.set_timeline(api.plan(draft))
        except PlanError as error:
            self.win.statusBar().showMessage(f"이 구간으로는 플랜 불가: {error}", 2000)

    def refresh(self, p: Project):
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
        last = int(dur * 10) / 10            # whole tenths, like the trim values stored on commit
        self.trim.setRange(0.0, last)
        self.trim.setValue((float(p.get("trim.start") or 0.0), float(p.get("trim.end") or last)))
        ma = p.get("analysis.music")
        self.drop_combo.clear()
        if ma:
            ranked = sorted(ma["drops"], key=lambda d: -d["score"])
            for i, d in enumerate(ranked):
                self.drop_combo.addItem(f"#{i + 1}  {d['time']:.1f}s (강도 {d['score']:.2f})")
            self.drop_combo.setCurrentIndex(min(int(p.get("sync.drop_index", 0)), max(self.drop_combo.count() - 1, 0)))
        reco = p.get("analysis.style_reco")
        if reco:
            self.reco_lbl.setText(f"추천: {reco['style']} {reco['name']} — {reco['reason']}\n권장 길이 25~38초 (채널 데이터상 조회가 더 많음)")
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
