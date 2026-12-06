"""Design system guards: UI code uses icons and theme tokens, never emoji/symbol glyphs or its own colours."""
import re
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parents[1] / "src" / "pro_pog_maker" / "ui"
ICONS = Path(__file__).resolve().parents[1] / "src" / "pro_pog_maker" / "assets" / "icons"
GLYPH = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u23E9-\u23FA\u25A0-\u25FF]")
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b")


@pytest.mark.parametrize("path", sorted(p for p in UI.glob("*.py") if p.name != "theme.py"), ids=lambda p: p.name)
def test_ui_code_has_no_glyph_icons_or_own_colours(path):
    text = path.read_text(encoding="utf-8")
    assert not GLYPH.findall(text), f"{path.name}: use ui.icons instead of {GLYPH.findall(text)}"
    assert not HEX_COLOR.findall(text), f"{path.name}: use theme.COLORS instead of {HEX_COLOR.findall(text)}"
    assert "setStyleSheet(" not in text, f"{path.name}: style through theme.py object names"


def test_every_icon_the_ui_asks_for_is_bundled():
    asked = set()
    for path in UI.glob("*.py"):
        asked |= set(re.findall(r"""(?:icon|pixmap|EmptyState)\(\s*["']([a-z0-9-]+)["']""", path.read_text(encoding="utf-8")))
    missing = sorted(name for name in asked if not (ICONS / f"{name}.svg").exists())
    assert asked and not missing, missing
    assert (ICONS / "LICENSE-lucide.txt").exists()


def test_timeline_has_a_colour_for_every_segment_label():
    pytest.importorskip("PySide6")
    from pro_pog_maker.ui.theme import SEG_COLORS
    labels = {"hook", "hook-crisis", "hook-pog", "rewind", "build", "crisis-slowmo", "beat", "slowmo",
              "drop-freeze", "drop-slowmo", "tail", "replay"}
    assert labels <= set(SEG_COLORS)
