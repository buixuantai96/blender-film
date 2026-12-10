"""PREVIZ cảnh cánh đồng: toàn bộ bằng khối thô + hình nộm, đủ 6 góc máy, để duyệt bố cục và nhịp trước khi làm chi tiết.

Kịch bản (24 fps, 600 frame = 25 s):
  S1   1- 96  toàn cảnh sau lưng: Linh nhỏ giữa đồng, lên đường
  S2  97-192  máy thấp cạnh đèn đá: Linh đi về phía máy
  S3 193-288  trung cảnh ngang: tới biển chỉ đường ở chỗ rẽ, dừng lại nhìn
  S4 289-384  máy bám sau vai: đi tiếp lên đồi, cây đỏ hiện dần
  S5 385-504  toàn cảnh đỉnh đồi: tới ghế dưới cây đỏ, quay người, ngồi xuống
  S6 505-600  cận trước mặt, máy tiến chậm: ngồi nghỉ
Địa hình và đường đi giống build/anime_field.py. Đồ vật: khối trong assets/tripo/input/*/_blockout.glb.
Hình nộm + động tác: Quaternius Universal Animation Library (CC0).
blender -b --factory-startup --python build/previz_field.py [-- render]
-> blend/previz_field.blend, review/previz/f_####.png, review/previz_field.mp4 (khi có -- render)
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "review", "previz")
UAL = os.path.join(ROOT, "assets", "quaternius", "dl", "ual", "Animation Library[Standard]", "Godot",
                   "AnimationLibrary_Godot_Standard.glb")
BLK = os.path.join(ROOT, "assets", "tripo", "input")
FPS = 24
random.seed(11)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, 600

# ---------------------------------------------------------------- địa hình (cùng hàm với anime_field.py)
PATH = [(0, -70), (0.5, -50), (-2.5, -34), (0.5, -18), (4, -4), (5.5, 10), (6.5, 22), (7, 30)]
BRANCH = [(4, -4), (14, -1), (26, -3), (42, -1)]          # nhánh rẽ phải ở chỗ biển chỉ đường
HERO = Vector((8.5, 34, 0))


def seg_dist(xy, poly):
    best = np.full(len(xy), 1e9)
    for a, b in zip(poly[:-1], poly[1:]):
        a, b = np.array(a, float), np.array(b, float); ab = b - a
        t = np.clip(((xy - a) @ ab) / (ab @ ab), 0, 1)
        best = np.minimum(best, np.linalg.norm(xy - (a + t[:, None] * ab), axis=1))
    return best


def height(x, y):
    pd = min(seg_dist(np.array([[x, y]]), PATH)[0], seg_dist(np.array([[x, y]]), BRANCH)[0])
    h = 2.2 * noise.fractal(Vector((x / 45, y / 45, 0.3)), 0.6, 2.0, 4)
    h += 7.0 * math.exp(-((x - HERO.x) ** 2 + (y - HERO.y) ** 2) / 420)
    r = max(0.0, math.hypot(x, y - 10) - 60)
    h += 0.0035 * r * r + 3 * noise.fractal(Vector((x / 25, y / 25, 4.1)), 0.5, 2.0, 3) * min(1, r / 30)
    h -= 0.35 * math.exp(-(pd / 1.6) ** 2)
    return h


def mat(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1); return m


bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=160, size=220, location=(0, 10, 0))
T = bpy.context.object; T.name = "Terrain"
for v in T.data.vertices:
    x, y = v.co.x, v.co.y + 10
    v.co.z = height(x, y)
bpy.ops.object.shade_smooth(); T.data.materials.append(mat("ground", (0.36, 0.52, 0.28)))


def ribbon(name, poly, width, rgb):
    pts = []
    for a, b in zip(poly[:-1], poly[1:]):
        a, b = Vector(a), Vector(b); n = max(2, int((b - a).length / 0.5))
        pts += [a.lerp(b, k / n) for k in range(n)]
    pts.append(Vector(poly[-1]))
    verts, faces = [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        nrm = Vector((d.y, -d.x))
        for s in (-1, 1):
            q = p + nrm * s * width / 2; verts.append((q.x, q.y, height(q.x, q.y) + 0.03))
        if i: faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.data.materials.append(mat("dirt", (0.55, 0.42, 0.27)))
    return o


ribbon("Path", PATH, 2.0, None); ribbon("Branch", BRANCH, 1.4, None)


# ---------------------------------------------------------------- đo đường theo độ dài cung
def poly_at(poly, s):
    for a, b in zip(poly[:-1], poly[1:]):
        a, b = Vector(a), Vector(b); L = (b - a).length
        if s <= L: return a.lerp(b, s / L), (b - a).normalized()
        s -= L
    a, b = Vector(poly[-2]), Vector(poly[-1]); return b, (b - a).normalized()


def poly_len(poly):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(poly[:-1], poly[1:]))


def on_path(s, side=0.0):
    p, d = poly_at(PATH, s); n = Vector((d.y, -d.x))       # n: bên phải theo hướng đi
    q = p + n * side
    return Vector((q.x, q.y, height(q.x, q.y))), d


# ---------------------------------------------------------------- cây (khối)
trees = []
tries = 0
while len(trees) < 170 and tries < 20000:
    tries += 1
    x, y = random.uniform(-90, 100), random.uniform(-50, 110)
    pd = min(seg_dist(np.array([[x, y]]), PATH)[0], seg_dist(np.array([[x, y]]), BRANCH)[0])
    if pd < 12 or (Vector((x, y)) - HERO.xy).length < 12: continue
    if noise.noise(Vector((x / 9, y / 9, 1.7))) > -0.05 and pd < 35: continue
    trees.append((x, y))
green, dkgreen, trunk = mat("tree", (0.20, 0.42, 0.18)), mat("pine", (0.12, 0.30, 0.16)), mat("trunk", (0.32, 0.22, 0.14))
for i, (x, y) in enumerate(trees):
    z = height(x, y); s = random.uniform(0.8, 1.4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.25 * s, depth=2.5 * s, location=(x, y, z + 1.25 * s))
    bpy.context.object.data.materials.append(trunk)
    if i % 2:
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=1.9 * s, depth=6 * s, location=(x, y, z + 5 * s))
        bpy.context.object.data.materials.append(dkgreen)
    else:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=2.4 * s, location=(x, y, z + 4.2 * s))
        bpy.context.object.data.materials.append(green)
bpy.ops.object.select_all(action="DESELECT")
for o in sc.objects:
    if o.type == "MESH" and o.name.startswith(("Cylinder", "Cone", "Icosphere")): o.select_set(True)
bpy.context.view_layer.objects.active = next(o for o in sc.objects if o.select_get())
bpy.ops.object.join(); bpy.context.object.name = "Trees_Blockout"
# cây đỏ trên đồi
hz = height(HERO.x, HERO.y)
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.45, depth=5, location=(HERO.x, HERO.y, hz + 2.5))
bpy.context.object.name = "HeroTree_Trunk"; bpy.context.object.data.materials.append(trunk)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=3.6, location=(HERO.x, HERO.y, hz + 6.4))
c = bpy.context.object; c.name = "HeroTree_Canopy"; c.scale = (1.2, 1.1, 0.85); c.data.materials.append(mat("red_leaves", (0.75, 0.12, 0.08)))


# ---------------------------------------------------------------- đồ vật: khối đã dựng
# PROPS=gen: dùng mô hình AI đã hoàn thiện (assets/tripo/output/<tên>.glb, đúng kích thước, gốc ở giữa đáy) nếu có.
# GEN_ROT: xoay thêm (độ) để mặt trước mô hình AI trùng mặt trước khối.
GEN = os.path.join(os.path.dirname(BLK), "output")
GEN_ROT = {"stone_lantern": 0.0, "wooden_signpost": 180.0, "wooden_bench": 90.0}


def show_basecolor(objs):
    """Workbench (TEXTURE) hiện ảnh của node ảnh đang active: chọn ảnh nối vào Base Color, không phải ảnh emission"""
    for o in objs:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not (m and m.use_nodes): continue
            for ln in m.node_tree.links:
                if ln.to_socket.name == "Base Color" and ln.from_node.type == "TEX_IMAGE":
                    m.node_tree.nodes.active = ln.from_node


def place_blockout(name, loc, rz):
    before = set(bpy.data.objects)
    gen = os.path.join(GEN, name + ".glb")
    use_gen = os.environ.get("PROPS") == "gen" and os.path.exists(gen)
    bpy.ops.import_scene.gltf(filepath=gen if use_gen else os.path.join(BLK, name, name + "_blockout.glb"))
    if use_gen: rz += math.radians(GEN_ROT.get(name, 0.0))
    new = [o for o in bpy.data.objects if o not in before]
    if use_gen: show_basecolor(new)
    root = bpy.data.objects.new(name, None); sc.collection.objects.link(root)
    for o in new:
        if o.parent is None: o.parent = root
    root.location = loc; root.rotation_euler.z = rz
    return root


lan_p, lan_d = on_path(40.0, 1.8)
place_blockout("stone_lantern", lan_p, math.atan2(lan_d.x, -lan_d.y) + math.pi)
sg_p, sg_d = on_path(66.0, 1.3)
place_blockout("wooden_signpost", sg_p, math.atan2(sg_d.y, sg_d.x))    # mũi tên trên chỉ lên đồi, mũi tên dưới chỉ về đường cũ
BENCH = Vector((7.0, 31.9, 0)); BENCH.z = height(BENCH.x, BENCH.y) - 0.02
place_blockout("wooden_bench", BENCH, 0.0)       # mặt ghế nhìn về -Y (xuống dốc, về phía đường)

# ---------------------------------------------------------------- hình nộm + động tác UAL
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=UAL)
new = [o for o in bpy.data.objects if o not in before]
for o in new:
    if o.name.startswith("Icosphere"): bpy.data.objects.remove(o)
RIG = bpy.data.objects["Rig"]; RIG.name = "Linh_Previz"; RIG.rotation_mode = "XYZ"   # glTF nhập vào là quaternion: khoá Euler sẽ bị bỏ qua
for o in RIG.children: o.data.materials.clear(); o.data.materials.append(mat("mannequin", (0.85, 0.80, 0.95)))
SCALE = 0.9                                       # cao ~1.65 m như Linh
RIG.scale = (SCALE,) * 3
A = bpy.data.actions


def hips_local(action, frame):
    RIG.animation_data.action = A[action]
    if A[action].slots: RIG.animation_data.action_slot = A[action].slots[0]
    sc.frame_set(frame)
    return RIG.pose.bones["DEF-hips"].head.copy() * SCALE


def toe_dir(action):
    """hướng mũi chân (xy, hệ của rig khi xoay 0) trong động tác: mỗi động tác UAL có thể quay khác nhau"""
    RIG.rotation_euler = (0, 0, 0); RIG.location = (0, 0, 0)
    RIG.animation_data.action = A[action]
    if A[action].slots: RIG.animation_data.action_slot = A[action].slots[0]
    v = Vector((0, 0))
    for f in range(int(A[action].frame_range[0]), int(A[action].frame_range[1]) + 1, 4):
        sc.frame_set(f)
        for s in "LR":
            pb = RIG.pose.bones
            v += (pb[f"DEF-toe.{s}"].tail - pb[f"DEF-foot.{s}"].head).xy
    return math.atan2(v.y, v.x)


FACE = {a: toe_dir(a) for a in ("Walk_Loop", "Idle_Loop", "Sitting_Idle_Loop")}
print("@@FACE", {k: round(math.degrees(v)) for k, v in FACE.items()})
sit_hips = hips_local("Sitting_Idle_Loop", int(A["Sitting_Idle_Loop"].frame_range[0]))
RIG.animation_data.action = None
SEAT_TOP = 0.4625
SIT_RZ = math.atan2(-1, 0) - FACE["Sitting_Idle_Loop"]          # ngồi nhìn -Y (xuống dốc, về phía máy S6)
c_, s_ = math.cos(SIT_RZ), math.sin(SIT_RZ)
sh = Vector((c_ * sit_hips.x - s_ * sit_hips.y, s_ * sit_hips.x + c_ * sit_hips.y, sit_hips.z))
# gốc nhân vật khi ngồi: hông rơi vào giữa mặt ghế, khớp hông cao hơn mặt ghế 0.09 m
SIT_ROOT = Vector((BENCH.x - sh.x, BENCH.y - 0.03 - sh.y, BENCH.z + SEAT_TOP + 0.09 - sh.z))
print("@@SIT", tuple(round(v, 3) for v in sit_hips), tuple(round(v, 3) for v in SIT_ROOT), round(math.degrees(SIT_RZ)))
WALK = PATH + [(SIT_ROOT.x, SIT_ROOT.y)]
WL = poly_len(WALK)
V = 1.08 * SCALE / FPS                            # m/frame của Walk_Loop (đo ở bản đi tại chỗ)


def yaw(d, action="Walk_Loop"):
    return math.atan2(d.y, d.x) - FACE[action]    # xoay sao cho mũi chân của động tác chỉ theo d


def key_root(f, p, rz):
    RIG.location = p; RIG.rotation_euler = (0, 0, rz)
    RIG.keyframe_insert("location", frame=f); RIG.keyframe_insert("rotation_euler", frame=f)


def walk(f0, f1, s0):
    for f in range(f0, f1 + 1):
        s = s0 + (f - f0) * V
        p, d = poly_at(WALK, s); key_root(f, Vector((p.x, p.y, height(p.x, p.y))), yaw(d))
    return s0 + (f1 - f0) * V


def hold(f0, f1, rz0=None, rz1=None):
    p = RIG.location.copy(); r = RIG.rotation_euler.z
    for f in range(f0, f1 + 1):
        t = (f - f0) / max(1, f1 - f0); t = t * t * (3 - 2 * t)
        z = r if rz0 is None else rz0 + (rz1 - rz0) * t
        key_root(f, p, z)


# timeline nhân vật (cắt cảnh = nhảy chỗ trên đường, khán giả không thấy)
walk(1, 96, 13.0)                                  # S1
walk(97, 192, 35.0)                                # S2
s3 = walk(193, 260, 62.0)
_, d3 = poly_at(WALK, s3); r3 = yaw(d3, "Idle_Loop"); hold(261, 288, r3, r3)   # S3 dừng nhìn biển
walk(289, 384, 83.5)                               # S4
s5 = WL - (432 - 385) * V
walk(385, 432, s5)                                 # S5 đi tới trước ghế
_, d5 = poly_at(WALK, WL)
r_end = yaw(d5, "Idle_Loop")
r_sit = SIT_RZ + math.tau * round((r_end - SIT_RZ) / math.tau)       # quay đường ngắn nhất
r_sit = r_sit + (math.tau if r_sit - r_end < -math.pi else 0) - (math.tau if r_sit - r_end > math.pi else 0)
hold(433, 446, r_end, r_sit)                       # quay lưng vào ghế
for f in range(446, 601): key_root(f, SIT_ROOT, r_sit)
for fc in RIG.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
root_action = RIG.animation_data.action

# động tác bằng NLA
tr = RIG.animation_data.nla_tracks.new(); tr.name = "Body"


def strip(action, f0, f1, loop=True):
    a = A[action]; a0, a1 = a.frame_range
    s = tr.strips.new(action, f0, a)
    if hasattr(s, "action_slot") and a.slots: s.action_slot = a.slots[0]
    L = a1 - a0
    if loop: s.repeat = max(0.05, (f1 - f0) / L)
    else: s.scale = max(0.05, (f1 - f0) / L)
    s.blend_type = "REPLACE"; s.extrapolation = "NOTHING"
    return s


strip("Walk_Loop", 1, 260)
strip("Idle_Loop", 261, 288)
strip("Walk_Loop", 289, 432)
strip("Idle_Loop", 433, 446)
strip("Sitting_Enter", 446, 486, loop=False)
strip("Sitting_Idle_Loop", 486, 600)

# ---------------------------------------------------------------- máy quay
SHOTS = []


def cam(name, f0, lens, loc=None, look=None, keys=None):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(c)
    c.data.lens = lens; c.data.clip_end = 800
    if keys is None: keys = [(f0, loc, look)]
    for f, lo, lk in keys:
        c.location = lo; c.rotation_euler = (Vector(lk) - Vector(lo)).to_track_quat("-Z", "Y").to_euler()
        if len(keys) > 1:
            c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f)
    m = sc.timeline_markers.new(name, frame=f0); m.camera = c
    SHOTS.append((name, f0))
    return c


def g(x, y, dz):
    return (x, y, height(x, y) + dz)


cam("S1_Wide", 1, 24, g(-7, -64, 4.5), g(1.5, -38, 1.5))
lp = lan_p
cam("S2_LowLantern", 97, 28, g(lp.x + 0.8, lp.y + 3.2, 0.45), g(lp.x - 3.2, lp.y - 7, 1.1))
cam("S3_Signpost", 193, 40, g(-1.8, -3.0, 1.5), g(4.4, -5.6, 1.3))
# S4: máy bám sau vai, tính theo vị trí nhân vật từng frame
keys = []
for f in range(289, 385, 4):
    sc.frame_set(f); p = RIG.location.copy(); sc.frame_set(f + 2); d = (RIG.location - p); d.z = 0; d.normalize(); sc.frame_set(f)
    side = Vector((d.y, -d.x, 0))
    keys.append((f, p - d * 2.6 + side * 0.7 + Vector((0, 0, 1.65)), p + d * 12 + Vector((0, 0, 1.6))))
cam("S4_OverShoulder", 289, 32, keys=keys)
cam("S5_HillWide", 385, 30, g(1.0, 25.0, 1.5), (BENCH.x + 0.8, BENCH.y + 0.3, BENCH.z + 1.6))
sz = BENCH.z + 0.95
cam("S6_CloseSit", 505, 50, keys=[(505, (BENCH.x - 0.5, BENCH.y - 3.0, sz + 0.15), (BENCH.x, BENCH.y, sz)),
                                   (600, (BENCH.x - 0.35, BENCH.y - 2.2, sz + 0.08), (BENCH.x, BENCH.y, sz + 0.02))])
for c in [o for o in sc.objects if o.type == "CAMERA"]:
    if c.animation_data:
        for fc in c.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
sc.camera = bpy.data.objects["S1_Wide"]

# ---------------------------------------------------------------- render kiểu previz (Workbench, nhanh)
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "TEXTURE" if os.environ.get("PROPS") == "gen" else "MATERIAL"; sh.show_shadows = True; sh.shadow_intensity = 0.35
sh.show_cavity = True; sh.cavity_type = "WORLD"
sc.display.light_direction = (-0.45, 0.35, 0.82)
sc.world = sc.world or bpy.data.worlds.new("W"); sc.world.color = (0.55, 0.72, 0.92)
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = 960, 540
os.makedirs(os.path.join(ROOT, "blend"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "previz_field.blend"))
json.dump([{"shot": n, "start": f} for n, f in SHOTS], open(os.path.join(ROOT, "blend", "previz_shots.json"), "w"), indent=1)
if "render" in sys.argv:
    os.makedirs(OUT, exist_ok=True)
    sc.render.filepath = os.path.join(OUT, "f_")
    bpy.ops.render.render(animation=True)
print("@@DONE", SHOTS)
