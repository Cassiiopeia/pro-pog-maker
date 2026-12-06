"""Offscreen UI smoke test: the window builds from its panels and a human edit locks the path in the project file."""
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from pro_pog_maker.core import api  # noqa: E402
from pro_pog_maker.core.project import Project  # noqa: E402


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("PRO_POG_MAKER_HOME", str(tmp_path / "home"))
    from pro_pog_maker.ui.app import MainWindow
    app = QApplication.instance() or QApplication([])
    project = api.create_project(tmp_path / "t.pogproject.json", str(tmp_path / "clip.mp4"))
    win = MainWindow(str(project.path))
    yield win
    win.close()
    app.processEvents()


def test_window_has_clip_edit_and_agent_panels(window):
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == ["편집", "에이전트"]
    assert window.clips.clip_list is not None and window.edit.action_buttons


def test_human_volume_edit_is_saved_and_locked(window):
    window.edit.vol.setValue(35)
    window.set_h("music.volume", window.edit.vol.value() / 100)
    saved = Project.load(window.p.path)
    assert saved.get("music.volume") == 0.35 and saved.is_locked("music.volume")
    assert window.edit.rows[0].lock.text() == "🔒"


def test_request_from_agent_panel_reaches_the_queue(window):
    window.agent.req_edit.setText("shorter")
    window.agent.send_request()
    assert [r["text"] for r in api.pending_requests(Project.load(window.p.path))] == ["shorter"]
