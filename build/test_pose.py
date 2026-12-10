import bpy, sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(bpy.data.filepath), "..", "build"))
import rigpose as rp
from mathutils import Vector
sc = bpy.context.scene; f = 1; sc.frame_set(f)
tu, li, hu = (bpy.data.objects[f"RIG_{t}"] for t in ("TU", "LINH", "HUY"))
for r in (tu, li, hu): rp.setup(r)
# Tư ngồi
t0 = rp.rest_pos(tu, "torso")
rp.put(tu, "torso", t0 + Vector((0, 0.06, -0.27)), f)
rp.rot(tu, "chest", (22, 0, 0), f); rp.rot(tu, "head", (18, 0, 0), f)
for sd, x in (("L", 0.16), ("R", -0.16)):
    rp.put(tu, f"foot_ik.{sd}", rp.rest_pos(tu, f"foot_ik.{sd}") + Vector((0, -0.28, 0)), f)
    rp.put(tu, f"hand_ik.{sd}", Vector((x, 0.72, 0.93)), f)
# Linh tay vào vali
for sd, x in (("L", 1.47), ("R", 1.72)):
    rp.put(li, f"hand_ik.{sd}", Vector((x, 1.7, 0.95)), f)
rp.rot(li, "head", (25, 0, 0), f); rp.rot(li, "chest", (12, 0, 0), f)
# Huy đứng trước bàn
rp.place(hu, (0.02, -0.08, 0), 180, f)
sc.frame_set(f)
rp.put(hu, "hand_ik.L", Vector((-0.2, 0.05, 0.85)), f)
rp.put(hu, "hand_ik.R", Vector((0.08, 0.45, 0.93)), f)
sc.frame_set(f)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(bpy.data.filepath), "pose_test.blend"))
