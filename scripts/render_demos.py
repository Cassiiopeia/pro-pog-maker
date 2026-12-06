"""Render demo shorts: real GG clips x styles A/B/C with a synthetic (non-copyrighted) beat-drop track."""
import json, subprocess, sys, time
CLIPS = {
 "lowhp_single": r"E:\StealSeriesGG\League-of-Legends__2026-12-05__23-58-27.mp4",
 "death_then_kill": r"E:\StealSeriesGG\League-of-Legends__2026-12-06__02-55-37.mp4",
 "multikill": r"E:\StealSeriesGG\League-of-Legends__2026-12-06__01-47-34.mp4",
 "multikill2": r"E:\StealSeriesGG\League-of-Legends__2026-12-06__05-04-14.mp4",
}
MUSIC = r"E:\pog-maker-output\music\synthetic_demo_140bpm.wav"
OUT = r"E:\pog-maker-output"
res = []
for name, clip in CLIPS.items():
    for st in (sys.argv[1] if len(sys.argv) > 1 else "ABC"):
        t = time.time()
        out = fr"{OUT}\{name}_style{st}.mp4"
        r = subprocess.run([sys.executable, "-m", "pro_pog_maker.cli", "make", clip, "--music", MUSIC, "--style", st,
                            "--project", fr"{OUT}\projects\{name}_{st}.pogproject.json", "--out", out],
                           capture_output=True, text=True, encoding="utf-8")
        ok = r.returncode == 0
        info = json.loads(r.stdout)["sync"] if ok else r.stdout[-500:]
        print(name, st, "OK" if ok else "FAIL", round(time.time() - t, 1), "s",
              (info["total_sec"], info["kill_vs_drop_error_sec"]) if ok else info, flush=True)
        res.append((name, st, ok))
