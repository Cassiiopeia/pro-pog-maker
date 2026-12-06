"""Build dist/PRO-POG-MAKER/PRO-POG-MAKER.exe (onedir; Qt stays replaceable, see THIRD_PARTY.md)."""
import subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
entry = root / "scripts" / "exe_entry.py"
entry.write_text("from pro_pog_maker.__main__ import run\nimport sys\nsys.exit(run())\n", encoding="utf-8")
sep = ";" if sys.platform == "win32" else ":"
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "PRO-POG-MAKER", "--windowed" if "--console" not in sys.argv else "--console",
       "--paths", str(root / "src"),
       "--add-data", f"{root / 'src/pro_pog_maker/assets'}{sep}pro_pog_maker/assets",
       "--add-data", f"{root / 'src/pro_pog_maker/presets'}{sep}pro_pog_maker/presets",
       "--collect-all", "librosa", "--collect-data", "soundfile", "--copy-metadata", "mcp", "--exclude-module", "mcp.cli",
       "--hidden-import", "pro_pog_maker.agent.mcp_server", "--hidden-import", "pro_pog_maker.agent.upload",
       "--hidden-import", "numba", "--collect-submodules", "pro_pog_maker",
       "--exclude-module", "tkinter", str(entry)]
sys.exit(subprocess.call(cmd, cwd=root))
