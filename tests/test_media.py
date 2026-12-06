from pro_pog_maker.core import scan
from pro_pog_maker.media import AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, file_dialog_filter


def test_dialog_filter_lists_every_extension():
    assert file_dialog_filter("Audio", AUDIO_EXTENSIONS) == "Audio (*.mp3 *.wav *.m4a *.flac *.ogg)"


def test_scan_lists_only_video_extensions(tmp_path):
    for name in ["a.MP4", "b.webm", "c.mp3", "d.txt"]:
        (tmp_path / name).write_bytes(b"")
    found = sorted(p.name for p in scan.list_video_files(tmp_path))
    assert found == ["a.MP4", "b.webm"]
    assert all(e.startswith(".") for e in VIDEO_EXTENSIONS + AUDIO_EXTENSIONS)
