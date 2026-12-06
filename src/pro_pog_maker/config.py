"""User config (%APPDATA%/pro-pog-maker/config.json) and game presets."""
from __future__ import annotations

import json
import os
import shutil
import sys
import warnings
from pathlib import Path

APP_DIR_NAME = "pro-pog-maker"

DEFAULT_CONFIG = {
    "clips_dir": "",
    "output_dir": "",
    "ffmpeg": "",            # empty -> PATH / bundled
    "fps": 60,
    "encoder": "",           # empty -> auto: libx264 > libopenh264 (bundled LGPL ffmpeg) > h264_mf/nvenc/qsv/amf
    "overlay": {
        "enabled": True,
        "channel_name": "",     # filled from the connected YouTube channel (agent/youtube_auth.py)
        "handle": "",
        "logo_path": "",
        "template": "owner",
        "font_path": "",
    },
    "layout": "template",
    "music_dirs": [],
    "beats_engine": "auto",  # auto: beat_this (extra `beats`) when installed, else librosa
    "kill_sound": "",        # optional short wav of the game's kill sound: clips without KILL tags are matched against it
    "recommend": {"region": "kr", "providers": ["itunes", "ytmusic", "youtube_api"], "youtube_api_key": ""},
    "llm": {"provider": "", "note": "optional title plugin hook, see docs/agent.md"},
}


def config_dir() -> Path:
    base = os.environ.get("PRO_POG_MAKER_HOME")
    if base:
        p = Path(base)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA", Path.home())) / APP_DIR_NAME
    else:
        p = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_DIR_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def _merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    p = config_dir() / "config.json"
    if p.exists():
        try:
            return _merge(DEFAULT_CONFIG, json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError) as error:
            # The next save_config would replace the file with defaults, so keep the user's original.
            broken = p.with_name(p.name + ".broken")
            shutil.copyfile(p, broken)
            warnings.warn(f"{p} could not be read ({error}); using defaults. Original kept at {broken}")
    return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> Path:
    p = config_dir() / "config.json"
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def resource_dir() -> Path:
    """Package data dir; works from source and from a PyInstaller bundle."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "pro_pog_maker"
    return Path(__file__).resolve().parent


def find_tool(name: str) -> str:
    """ffmpeg / ffprobe: config path -> bundled next to exe -> PATH."""
    cfg = load_config().get("ffmpeg") or ""
    exe = name + (".exe" if sys.platform == "win32" else "")
    cands = []
    if cfg:
        d = Path(cfg)
        cands.append(d / exe if d.is_dir() else d.parent / exe)
    if getattr(sys, "frozen", False):
        cands.append(Path(sys.executable).parent / exe)
        cands.append(Path(sys.executable).parent / "ffmpeg" / exe)
    for c in cands:
        if c.is_file():   # on Linux 'ffmpeg' next to the exe may be the bundled folder itself
            return str(c)
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f"{name} not found. Install ffmpeg or set 'ffmpeg' in {config_dir() / 'config.json'}")
    return found


def load_presets() -> list[dict]:
    out = []
    for d in (resource_dir() / "presets", config_dir() / "presets"):
        if d.exists():
            for f in sorted(d.glob("*.json")):
                try:
                    out.append(json.loads(f.read_text(encoding="utf-8")))
                except (OSError, ValueError) as error:
                    warnings.warn(f"preset {f} skipped: {error}")
    return out


def preset_for_game(game: str | None) -> dict:
    presets = load_presets()
    g = (game or "").lower()
    generic = next((p for p in presets if p.get("id") == "generic"), {})
    for p in presets:
        if p.get("id") != "generic" and any(m.lower() in g for m in p.get("match", [])):
            return _merge(generic, p)
    return generic
