"""Ghép review/fight_previz/f_####.png -> review/fight_previz.mp4, có nhãn shot + tốc độ, âm thanh review/fight_audio.wav."""
import json, os, subprocess
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT = r"fontfile='C\:/Windows/Fonts/arial.ttf'"
box = "fontsize=24:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=8"
vf = []
AUD = os.path.join(ROOT, "review", "fight_audio.wav")      # build/fight_audio.py; chưa có thì dùng nhạc game
if not os.path.exists(AUD): AUD = os.path.join(ROOT, "game", "public", "assets", "combat.wav")
for m in json.load(open(os.path.join(ROOT, "blend", "fight_shots.json"), encoding="utf-8")):
    sp = "DONG BANG" if m["speed"] == 0 else ("x%.2f" % m["speed"] if m["speed"] != 1 else "")
    t = (m["name"] + ("  [" + sp + "]" if sp else "")).replace(":", r"\:")
    vf.append(f"drawtext={FONT}:text='{t}':x=20:y=20:{box}:enable='between(n,{m['out0']},{m['out1']})'")
vf.append(rf"drawtext={FONT}:text='%{{eif\:n/24\:d}}s':x=w-80:y=20:{box}")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(ROOT, "review", "fight_previz", "f_%04d.png"),
                "-i", AUD, "-vf", ",".join(vf),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-shortest",
                os.path.join(ROOT, "review", "fight_previz.mp4")], check=True)
print("ok")
