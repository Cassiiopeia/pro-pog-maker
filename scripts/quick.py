import sys, time, os
from pro_pog_maker.core.meta import read_clip
from pro_pog_maker.music.synth import make_demo_track
from pro_pog_maker.music.analyze import analyze_music
from pro_pog_maker.core.timeline import plan_timeline
from pro_pog_maker.render.ffmpeg_render import render_timeline
out = os.environ["TEMP"] + "/pmq"; os.makedirs(out, exist_ok=True)
mp = out + "/demo.wav"
if not os.path.exists(mp): make_demo_track(mp)
ma = analyze_music(mp)
print("drops", ma.drops, "tempo", ma.tempo)
clip = read_clip(sys.argv[1])
style = sys.argv[2]; prev = len(sys.argv) > 3 and sys.argv[3] == "p"
tl = plan_timeline(clip, ma.beats, [d.__dict__ for d in ma.drops], style=style, length_sec=30)
for s in tl.segments: print(s.label, s.kind, round(s.out_start,2), round(s.out_dur,2), round(s.src_start,2), round(s.src_dur,2), s.fx)
print("total", tl.total, "drop_out", tl.drop_out, tl.notes)
t=time.time()
render_timeline(tl, clip.path, mp, f"{out}/{style}{'_p' if prev else ''}.mp4", layout=os.environ.get("LAYOUT","template"),
  title={"tag":"상위 0.09%","text":"카시 원딜 플레이","hook":"POG" if style=="C" else ""}, overlay={"enabled":True,"channel_name":"Cassiiopeia 새찬","handle":"youtube.com/@Cassiiopeia"}, preview=prev, workdir=out+"/w")
print("render s", time.time()-t, out)
