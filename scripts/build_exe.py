"""Build dist/PRO-POG-MAKER/ (onedir) with a bundled LGPL ffmpeg and trimmed size.

  python scripts/build_exe.py [--console] [--no-ffmpeg] [--ffmpeg-dir DIR] [--zip]

- ffmpeg: BtbN FFmpeg-Builds "win64-lgpl-shared" (LGPL-3.0, no GPL x264; the app then encodes with
  libopenh264). Downloaded once into build/ffmpeg_cache (never committed); ffmpeg.exe, ffprobe.exe, the
  shared DLLs and LICENSE.txt go to dist/PRO-POG-MAKER/ffmpeg/ with a source note (FFMPEG-NOTICE.txt).
- size: Qt modules the app does not use are excluded and unused data pruned after the build.
- UPX: not used. Compressing Qt/Python DLLs breaks Qt plugin loading in practice and raises antivirus
  false positives; distribute the folder as a zip instead (--zip).
"""
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-lgpl-shared.zip"
# Qt modules the app imports: QtCore, QtGui, QtWidgets, QtMultimedia, QtSvg (+ QtNetwork/QtOpenGL they load).
UNUSED_QT = [
    "QtAxContainer", "QtBluetooth", "QtCanvasPainter", "QtCharts", "QtConcurrent", "QtDataVisualization", "QtDBus",
    "QtDesigner", "QtGraphs", "QtGraphsWidgets", "QtHelp", "QtHttpServer", "QtLabsStyleKit", "QtLocation",
    "QtMultimediaWidgets", "QtNetworkAuth", "QtNfc", "QtOpenGLWidgets", "QtPdf", "QtPdfWidgets", "QtPositioning",
    "QtPrintSupport", "QtQml", "QtQmlFeatures", "QtQuick", "QtQuick3D", "QtQuickTest", "QtQuickWidgets",
    "QtRemoteObjects", "QtScxml", "QtSensors", "QtSerialBus", "QtSerialPort", "QtSpatialAudio", "QtSql",
    "QtStateMachine", "QtSvgWidgets", "QtTest", "QtTextToSpeech", "QtUiTools", "QtWebChannel", "QtWebEngineCore",
    "QtWebEngineQuick", "QtWebEngineWidgets", "QtWebSockets", "QtWebView", "QtXml", "Qt3DCore",
]
# Optional features (extras scenes, beats, trends) are imported lazily and stay out of the exe;
# install them from source (pip install -e ".[scenes]") to use them.
OPTIONAL_FEATURES = ["cv2", "scenedetect", "beat_this", "torch", "torchaudio", "ytmusicapi"]
EXCLUDES = ["tkinter", "matplotlib", "IPython", "pytest", "sklearn", "pandas", "mcp.cli"] +     [f"PySide6.{m}" for m in UNUSED_QT] + OPTIONAL_FEATURES
# files left by hooks that this app never loads
PRUNE = [
    "_internal/PySide6/opengl32sw.dll", "_internal/PySide6/translations",
    "_internal/PySide6/Qt6Quick.dll", "_internal/PySide6/Qt6Qml.dll", "_internal/PySide6/Qt6QmlModels.dll",
    "_internal/PySide6/Qt6QmlMeta.dll", "_internal/PySide6/Qt6QmlWorkerScript.dll", "_internal/PySide6/Qt6Pdf.dll",
    "_internal/PySide6/Qt6VirtualKeyboard.dll", "_internal/PySide6/plugins/qmltooling",
    "_internal/PySide6/plugins/platforminputcontexts",
]


def get_ffmpeg(arg_dir: str | None) -> Path:
    if arg_dir:
        return Path(arg_dir)
    cache = ROOT / "build" / "ffmpeg_cache"
    target = cache / "ffmpeg-master-latest-win64-lgpl-shared"
    if not (target / "bin" / "ffmpeg.exe").exists():
        cache.mkdir(parents=True, exist_ok=True)
        z = cache / "ffmpeg-lgpl-shared.zip"
        print("downloading", FFMPEG_URL)
        urllib.request.urlretrieve(FFMPEG_URL, z)
        with zipfile.ZipFile(z) as f:
            f.extractall(cache)
    return target


def bundle_ffmpeg(src: Path, dist: Path):
    out = dist / "ffmpeg"
    out.mkdir(exist_ok=True)
    for f in (src / "bin").iterdir():
        if f.name == "ffplay.exe":
            continue
        shutil.copy2(f, out / f.name)
    shutil.copy2(src / "LICENSE.txt", out / "LICENSE.txt")
    ver = subprocess.run([str(out / "ffmpeg.exe"), "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    (out / "FFMPEG-NOTICE.txt").write_text(
        "This folder contains FFmpeg (https://ffmpeg.org), licensed under the GNU LGPL v3.0 (see LICENSE.txt).\n"
        f"{ver}\n"
        "Binary: BtbN/FFmpeg-Builds 'win64-lgpl-shared' (https://github.com/BtbN/FFmpeg-Builds), built without\n"
        "GPL components (no libx264/libx265). Source code: https://github.com/FFmpeg/FFmpeg and the build scripts at\n"
        "https://github.com/BtbN/FFmpeg-Builds. FFmpeg is used as a separate program; you may replace these files\n"
        "with any other FFmpeg build (or set \"ffmpeg\" in %APPDATA%\pro-pog-maker\config.json).\n", encoding="utf-8")


def size_report(dist: Path, top: int = 30) -> str:
    """Markdown table of the biggest folders/files under the build (2 levels below _internal), plus the total."""
    sizes: dict[str, int] = {}
    for f in dist.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(dist)
        parts = rel.parts
        key = "/".join(parts[:3] if parts[0] == "_internal" and len(parts) > 3 else parts[:2] if len(parts) > 2 else parts)
        sizes[key] = sizes.get(key, 0) + f.stat().st_size
    total = sum(sizes.values())
    rows = sorted(sizes.items(), key=lambda kv: -kv[1])[:top]
    lines = [f"Total: {total / 1e6:.0f} MB ({sum(1 for f in dist.rglob('*') if f.is_file())} files)", "",
             "| Path | MB |", "|---|---:|"] + [f"| {k} | {v / 1e6:.1f} |" for k, v in rows]
    return "\n".join(lines)


def main():
    console = "--console" in sys.argv
    entry = ROOT / "scripts" / "exe_entry.py"
    sep = ";" if sys.platform == "win32" else ":"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "PRO-POG-MAKER",
           "--console" if console else "--windowed", "--paths", str(ROOT / "src"),
           "--add-data", f"{ROOT / 'src/pro_pog_maker/assets'}{sep}pro_pog_maker/assets",
           "--add-data", f"{ROOT / 'src/pro_pog_maker/presets'}{sep}pro_pog_maker/presets",
           "--collect-data", "librosa", "--collect-submodules", "librosa", "--copy-metadata", "librosa",
           "--copy-metadata", "mcp", "--collect-submodules", "pro_pog_maker",
           "--hidden-import", "pro_pog_maker.agent.mcp_server", "--hidden-import", "pro_pog_maker.agent.upload"]
    for m in EXCLUDES:
        cmd += ["--exclude-module", m]
    rc = subprocess.call(cmd + [str(entry)], cwd=ROOT)
    if rc:
        return rc
    dist = ROOT / "dist" / "PRO-POG-MAKER"
    for rel in PRUNE:
        p = dist / rel
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()
    # keep only the YouTube discovery document (the client ships ~500 APIs)
    disc = dist / "_internal" / "googleapiclient" / "discovery_cache" / "documents"
    if disc.exists():
        for f in disc.iterdir():
            if not f.name.startswith("youtube.v3"):
                f.unlink()
    for d in ("THIRD_PARTY.md", "README.md", "LICENSE"):
        if (ROOT / d).exists():
            shutil.copy2(ROOT / d, dist / d)
    if "--no-ffmpeg" not in sys.argv:
        ffd = sys.argv[sys.argv.index("--ffmpeg-dir") + 1] if "--ffmpeg-dir" in sys.argv else None
        bundle_ffmpeg(get_ffmpeg(ffd), dist)
    size = sum(f.stat().st_size for f in dist.rglob("*") if f.is_file()) / 1e6
    print(f"dist size: {size:.0f} MB")
    report = size_report(dist)
    (dist.parent / "size-report.md").write_text(report + "\n", encoding="utf-8")
    print(report)
    if "--zip" in sys.argv:
        z = shutil.make_archive(str(ROOT / "dist" / "PRO-POG-MAKER-win64"), "zip", dist.parent, dist.name)
        print("zip:", z, f"{Path(z).stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
