"""Render nhanh vài khung previz để kiểm tra đồ vật: blender -b blend/previz_field.blend --python build/previz_stills.py -- 140 230 520"""
import bpy, os, sys
fr = [int(x) for x in sys.argv[sys.argv.index("--") + 1:]]
sc = bpy.context.scene; out = os.path.join(os.path.dirname(bpy.data.filepath), "..", "review", "props_check")
os.makedirs(out, exist_ok=True)
for f in fr:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"f_{f:04d}.png"); bpy.ops.render.render(write_still=True)
