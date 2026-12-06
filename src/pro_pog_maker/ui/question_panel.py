"""Agent -> human question cards in the agent tab: choice buttons and an optional free-text answer."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

from ..core import api
from .icons import icon
from .theme import COLORS


class QuestionPanel(QGroupBox):
    answered = Signal(dict)   # the answered card

    def __init__(self):
        super().__init__("에이전트 질문 (답하면 에이전트가 이어서 진행)")
        self.cards_by_id: dict[str, dict] = {}
        v = QVBoxLayout(self)
        self.question_list = QListWidget()
        self.question_list.setMaximumHeight(90)
        self.question_list.currentItemChanged.connect(lambda *_: self._show_selected())
        v.addWidget(self.question_list)
        self.context_label = QLabel("")
        self.context_label.setWordWrap(True)
        self.context_label.setObjectName("muted")
        v.addWidget(self.context_label)
        self.question_label = QLabel("대기 중인 질문 없음")
        self.question_label.setWordWrap(True)
        self.question_label.setObjectName("emptyTitle")
        v.addWidget(self.question_label)
        self.option_row = QHBoxLayout()
        option_holder = QWidget()
        option_holder.setLayout(self.option_row)
        v.addWidget(option_holder)
        text_row = QHBoxLayout()
        self.answer_edit = QLineEdit()
        self.answer_edit.setPlaceholderText("직접 답하기")
        self.answer_edit.returnPressed.connect(self._on_text_answer)
        self.send_button = QPushButton("답하기")
        self.send_button.clicked.connect(self._on_text_answer)
        text_row.addWidget(self.answer_edit, 1)
        text_row.addWidget(self.send_button)
        v.addLayout(text_row)
        self._show_selected()

    def set_questions(self, cards: list[dict]) -> list[str]:
        """Show the pending cards; returns the ids that were not shown before."""
        new_ids = [c["id"] for c in cards if c["id"] not in self.cards_by_id]
        selected = self._selected_id()
        self.cards_by_id = {c["id"]: c for c in cards}
        self.question_list.blockSignals(True)
        self.question_list.clear()
        for c in cards:
            item = QListWidgetItem(icon("message-circle-question", COLORS["lock"]), c["question"])
            item.setData(Qt.UserRole, c["id"])
            self.question_list.addItem(item)
        self.question_list.blockSignals(False)
        keep = new_ids[-1] if new_ids else selected
        for row in range(self.question_list.count()):
            if self.question_list.item(row).data(Qt.UserRole) == keep:
                self.question_list.setCurrentRow(row)
                break
        else:
            if cards:
                self.question_list.setCurrentRow(0)
        self._show_selected()
        return new_ids

    def _selected_id(self) -> str | None:
        item = self.question_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _show_selected(self):
        while self.option_row.count():
            widget = self.option_row.takeAt(0).widget()
            if widget:
                widget.deleteLater()
        card = self.cards_by_id.get(self._selected_id() or "")
        if not card:
            self.context_label.setText("")
            self.question_label.setText("대기 중인 질문 없음")
            self.answer_edit.setEnabled(False)
            self.send_button.setEnabled(False)
            return
        where = Path(card["project"]).name if card["project"] else ""
        self.context_label.setText(" · ".join(x for x in (where, card["context"]) if x))
        self.question_label.setText(card["question"])
        for option in card["options"]:
            button = QPushButton(option)
            button.clicked.connect(lambda _=False, o=option: self._answer(o))
            self.option_row.addWidget(button)
        self.answer_edit.setEnabled(card["allows_text"])
        self.send_button.setEnabled(card["allows_text"])

    def _on_text_answer(self):
        text = self.answer_edit.text().strip()
        if text:
            self._answer(text)

    def _answer(self, answer: str):
        question_id = self._selected_id()
        if not question_id:
            return
        card = api.answer_question(question_id, answer)
        self.answer_edit.clear()
        self.answered.emit(card)
