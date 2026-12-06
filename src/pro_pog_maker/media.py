"""File extensions accepted as clips and as music (UI, folder scan, local music provider), and audio decoding
through ffmpeg (any container ffmpeg reads: mp4 clips, webm/opus from fetch_music, mp3, m4a)."""
from __future__ import annotations

import subprocess

import numpy as np

from .config import find_tool

VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".webm")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac", ".ogg")


def load_audio(path: str, sr: int, track: int | None = 0) -> np.ndarray:
    """Mono float32 audio of one audio track (index among audio streams; None = ffmpeg's default stream).
    Empty when ffmpeg cannot decode the file."""
    cmd = [find_tool("ffmpeg"), "-v", "error", "-i", str(path)]
    if track is not None:
        cmd += ["-map", f"0:a:{track}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def file_dialog_filter(label: str, extensions: tuple[str, ...]) -> str:
    """Qt file dialog filter, e.g. 'Audio (*.mp3 *.wav)'."""
    return f"{label} ({' '.join('*' + extension for extension in extensions)})"
