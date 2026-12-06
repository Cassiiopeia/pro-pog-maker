"""Find the GG clips folder when config.json has no clips_dir: SteelSeries GG Moments' own save path first,
then common video folders."""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path

# GG Moments keeps its settings in SQLite: table moments_settings, key captureDir = the folder clips are saved to
GG_MOMENTS_DATABASE = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "SteelSeries" / "GG" / "apps" / \
    "moments" / "db" / "database.db"
GG_CAPTURE_DIR_KEY = "captureDir"


def common_clip_folders() -> list[Path]:
    videos = Path.home() / "Videos"
    return [videos / "SteelSeries Moments", videos / "SteelSeries GG", videos / "SteelSeries"]


def read_gg_capture_dir(database: Path | None = None) -> str | None:
    """GG's captureDir setting, or None when GG is not installed or its database cannot be read."""
    database = database or GG_MOMENTS_DATABASE
    if not database.exists():
        return None
    try:
        # read-only: GG keeps the database open while it runs
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
            row = connection.execute("SELECT value FROM moments_settings WHERE key = ?",
                                     (GG_CAPTURE_DIR_KEY,)).fetchone()
    except sqlite3.Error:
        return None
    return row[0] if row and row[0] else None


def detect_clips_dir(database: Path | None = None) -> dict:
    """{"path", "source"}: source gg_moments | common_folder; empty dict when nothing exists."""
    gg_folder = read_gg_capture_dir(database)
    if gg_folder and Path(gg_folder).is_dir():
        return {"path": gg_folder, "source": "gg_moments"}
    for folder in common_clip_folders():
        if folder.is_dir():
            return {"path": str(folder), "source": "common_folder"}
    return {}
