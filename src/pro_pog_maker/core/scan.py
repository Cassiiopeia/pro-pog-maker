"""Folder scan -> clip list (with a small on-disk cache)."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import config_dir
from .meta import ClipInfo, read_clip

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm"}
SKIP_DIRS = {"thumbs", "thumbnails", "Exported Clips"}


def _cache_path() -> Path:
    return config_dir() / "scan_cache.json"


def list_video_files(folder: str | Path, recursive: bool = False) -> list[Path]:
    root = Path(folder)
    if root.is_file():
        return [root]
    it = root.rglob("*") if recursive else root.iterdir()
    files = [p for p in it if p.is_file() and p.suffix.lower() in VIDEO_EXT
             and not (set(p.parts) & SKIP_DIRS)]
    return sorted(files)


def scan_folder(folder: str | Path, recursive: bool = False, game: str | None = None,
                with_events_only: bool = False, limit: int | None = None,
                newest_first: bool = True, workers: int = 8) -> list[ClipInfo]:
    files = list_video_files(folder, recursive)
    if game:
        g = game.lower().replace(" ", "-")
        files = [f for f in files if g in f.name.lower() or game.lower() in f.name.lower()]
    files.sort(key=lambda p: p.name, reverse=newest_first)
    cache: dict = {}
    cp = _cache_path()
    if cp.exists():
        try:
            cache = json.loads(cp.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    def one(p: Path):
        st = p.stat()
        key = f"{p}|{st.st_size}|{int(st.st_mtime)}"
        if key in cache:
            return key, ClipInfo.from_dict(cache[key])
        try:
            info = read_clip(p, estimate_if_missing=False)
        except Exception:
            return key, None
        return key, info

    out: list[ClipInfo] = []
    todo = files
    # With limits/filters we must probe progressively; probe in chunks.
    chunk = max(workers * 4, 32)
    i = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        while i < len(todo):
            batch = todo[i:i + chunk]
            i += chunk
            for key, info in ex.map(one, batch):
                if info is None:
                    continue
                cache[key] = info.to_dict()
                if with_events_only and not info.kills:
                    continue
                out.append(info)
            if limit and len(out) >= limit:
                break
    try:
        cp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return out[:limit] if limit else out
