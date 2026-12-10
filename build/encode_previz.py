"""Ghép review/previz/f_####.png -> review/<tên>.mp4 có nhãn cảnh + giây. python build/encode_previz.py [tên]"""
import subprocess, sys, os
NAME = sys.argv[1] if len(sys.argv) > 1 else "previz_field"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT = r"fontfile='C\:/Windows/Fonts/arial.ttf'"
SHOTS = [("S1 Wide", 0, 95), ("S2 Low Lantern", 96, 191), ("S3 Signpost", 192, 287),
         ("S4 Over Shoulder", 288, 383), ("S5 Hill Wide", 384, 503), ("S6 Close Sit", 504, 600)]
box = "fontsize=26:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=8"
vf = [f"drawtext={FONT}:text='{t}':x=20:y=20:{box}:enable='between(n,{a},{b})'" for t, a, b in SHOTS]
vf.append(rf"drawtext={FONT}:text='%{{eif\:n/24\:d}}s':x=w-80:y=20:{box}")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", os.path.join(ROOT, "review", "previz", "f_%04d.png"),
                "-vf", ",".join(vf), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                os.path.join(ROOT, "review", NAME + ".mp4")], check=True)
print("ok", NAME)
