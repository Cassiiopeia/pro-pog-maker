"""Offscreen UI smoke test: the window builds from its panels and a human edit locks the path in the project file."""
import os

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("superqt")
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
    assert window.edit.rows[0].lock.isChecked() and window.edit.rows[0].lock.toolTip().startswith("잠김")


def test_request_from_agent_panel_reaches_the_queue(window):
    window.agent.req_edit.setText("shorter")
    window.agent.send_request()
    assert [r["text"] for r in api.pending_requests(Project.load(window.p.path))] == ["shorter"]


def test_trim_range_slider_commits_and_locks(window):
    window.p.set_derived("analysis.clip", {"duration": 59.0})
    window.edit.trim.setRange(0.0, 59.0)
    window.edit.trim.setValue((12.34, 40.0))
    window.edit.commit_trim()
    saved = Project.load(window.p.path)
    assert (saved.get("trim.start"), saved.get("trim.end")) == (12.3, 40.0) and saved.is_locked("trim")


def test_trim_full_range_is_stored_as_none(window):
    window.p.set_derived("analysis.clip", {"duration": 59.0})
    window.edit.trim.setRange(0.0, 59.0)
    window.edit.trim.setValue((0.0, 59.0))
    window.edit.commit_trim()
    assert Project.load(window.p.path).get("trim") == {"start": None, "end": None}


def test_dragging_trim_previews_without_saving(window, tmp_path):
    from pro_pog_maker.core.meta import ClipInfo, Event
    beats = [round(0.5 + i * 60 / 128, 4) for i in range(120)]
    window.p.set_derived("analysis.clip", ClipInfo(path="clip.mp4", duration=59.0, events=[Event("KILL", 40.0)]).to_dict())
    window.p.set_derived("analysis.music", {"beats": beats, "drops": [{"time": beats[40], "score": 1.0}], "duration": 60.0})
    window.commit()
    saved_before = window.p.path.read_text(encoding="utf-8")
    window.edit.trim.setValue((20.0, 45.0))
    window.edit._preview_trim_now()
    assert window.strip.tl is not None and window.strip.tl.segments
    assert window.p.path.read_text(encoding="utf-8") == saved_before


def test_preview_player_loads_and_reports_duration(window, tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    from PySide6.QtCore import QEventLoop, QTimer
    from pro_pog_maker.ui.preview import format_clock
    video = tmp_path / "preview.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=3", "-pix_fmt", "yuv420p",
                    str(video)], check=True)
    preview = window.preview
    loop = QEventLoop()
    preview.player.durationChanged.connect(lambda duration: duration > 0 and loop.quit())
    QTimer.singleShot(5000, loop.quit)
    preview.load(str(video))
    loop.exec()
    assert preview.player.duration() > 0 and preview.position.maximum() == preview.player.duration()
    assert preview.clock.text().endswith(format_clock(preview.player.duration()))
    assert format_clock(65_400) == "01:05"


def test_theme_falls_back_without_pyqtdarktheme(monkeypatch):
    import sys
    from pro_pog_maker.ui.theme import QSS, apply_theme
    app = QApplication.instance() or QApplication([])
    monkeypatch.setitem(sys.modules, "qdarktheme", None)
    assert apply_theme(app) == "fallback" and app.styleSheet() == QSS


def test_theme_uses_pyqtdarktheme_when_installed():
    pytest.importorskip("qdarktheme")
    from pro_pog_maker.ui.theme import apply_theme
    app = QApplication.instance() or QApplication([])
    assert apply_theme(app) == "pyqtdarktheme" and "QPushButton#primary" in app.styleSheet()
