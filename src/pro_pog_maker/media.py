"""File extensions accepted as clips and as music (UI, folder scan, local music provider)."""
from __future__ import annotations

VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".webm")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac", ".ogg")


def file_dialog_filter(label: str, extensions: tuple[str, ...]) -> str:
    """Qt file dialog filter, e.g. 'Audio (*.mp3 *.wav)'."""
    return f"{label} ({' '.join('*' + extension for extension in extensions)})"
