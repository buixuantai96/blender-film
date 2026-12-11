"""PREVIZ trận đấu cinematic: Linh (kiếm) vs Vi (nữ chiến binh giáo xích), trên cánh đồng, cây đỏ làm nền.

Chạy SAU build/previz_field.py trong cùng phiên Blender (dùng lại địa hình, cây, đồ vật, hình nộm UAL):
  blender -b --factory-startup --python build/previz_field.py --python build/fight_previz.py -- fight [test]
Hai đồng hồ:
  - "thời gian truyện" (story frame): mọi động tác/vị trí được key ở đây, 24 fps như thật.
  - "thời gian phim" (output frame): mỗi shot lấy một đoạn thời gian truyện với tốc độ riêng
    (1 = thường, 0.13-0.5 = tua chậm, 0 = đóng băng thời gian) -> máy vẫn chạy khi thời gian đứng yên.
Nhịp học từ phân tích video tham khảo (chỉ học ngữ pháp, không chép shot): mở chậm 2-3 s/shot,
giao chiến 0.4-0.7 s/shot, khung chớp 2-3 frame ở mỗi va chạm, đóng băng + xoay máy ở đỉnh trận.
-> review/fight_previz/f_####.png, blend/fight_previz.blend, blend/fight_shots.json
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector, noise

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "review", "fight_previz")
sc = bpy.context.scene
A = bpy.data.actions
random.seed(7)

# ---------------------------------------------------------------- hàm địa hình (giống previz_field.py)
PATH = [(0, -70), (0.5, -50), (-2.5, -34), (0.5, -18), (4, -4), (5.5, 10), (6.5, 22), (7, 30)]
BRANCH = [(4, -4), (14, -1), (26, -3), (42, -1)]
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


# Sân đấu: trục a chạy theo +Y (Linh ở a=0 nhìn lên đồi, Vi ở a=12 nhìn xuống), x là lệch ngang.
AX = 4.0


def W(a, x=0.0, dz=0.0):
    X = AX + x; return Vector((X, a, height(X, a) + dz))


# ---------------------------------------------------------------- dọn previz đi bộ, dựng 2 võ sĩ
for o in [o for o in sc.objects if o.type == "CAMERA"]: bpy.data.objects.remove(o)
sc.timeline_markers.clear()
L = bpy.data.objects["Linh_Previz"]; L.animation_data_clear(); L.name = "Linh_Fight"
L.rotation_mode = "XYZ"; L.scale = (0.9,) * 3
V = L.copy(); V.data = L.data.copy(); sc.collection.objects.link(V); V.name = "Vi_Fight"; V.scale = (0.95,) * 3
for ch in list(L.children):
    c = ch.copy(); c.data = ch.data.copy(); sc.collection.objects.link(c); c.parent = V
    for m in c.modifiers:
        if m.type == "ARMATURE": m.object = V
for ob, rgb in ((L, (0.22, 0.27, 0.55)), (V, (0.62, 0.12, 0.14))):
    for ch in ob.children:
        if ch.type == "MESH": ch.data.materials.clear(); ch.data.materials.append(mat(ob.name + "_suit", rgb))

FACE_OFF = -math.pi / 2           # hình nộm UAL nhìn -Y


def key_root(ob, keys):
    prev = None
    for f, a, x, dz, face in keys:
        ob.location = W(a, x, dz)
        rz = math.radians(face) - FACE_OFF
        if prev is not None:
            while rz - prev > math.pi: rz -= math.tau
            while rz - prev < -math.pi: rz += math.tau
        prev = rz; ob.rotation_euler = (0, 0, rz)
        ob.keyframe_insert("location", frame=f); ob.keyframe_insert("rotation_euler", frame=f)


def strips(ob, items):
    tr = ob.animation_data.nla_tracks.new(); tr.name = "Body"
    for i, (act, f0, f1, loop) in enumerate(items):
        a = A[act]; a0, a1 = a.frame_range; n = a1 - a0
        s = tr.strips.new(f"{act}_{f0}", int(f0), a)
        if hasattr(s, "action_slot") and a.slots: s.action_slot = a.slots[0]
        d = f1 - f0 - 0.05                                   # chừa khe nhỏ: strip sau bắt đầu đúng f1
        if loop and d >= n: s.repeat = d / n
        else: s.scale = d / n                               # đoạn ngắn: phát một phần, tua nhanh
        s.blend_type = "REPLACE"; s.extrapolation = "HOLD" if i == 0 else "HOLD_FORWARD"


# ---------------------------------------------------------------- vũ đạo (thời gian truyện, frame 24 fps)
# (frame, a, x, dz, hướng nhìn độ: 90 = +Y)
key_root(L, [(0, 0, 0, 0, 90), (112, 0, 0, 0, 90), (121, 0.6, 0, 0, 90), (128, -0.4, 0, 0, 90),
             (166, -0.4, 0, 0, 90), (170, -0.3, 0.3, 0, 20), (194, 0.6, 2.5, 0, 20), (198, 0.8, 2.5, 0, 107),
             (214, 8.4, 0.5, 0, 95), (232, 9.0, 0.4, 0, 92), (250, 9.6, 0.3, 0, 91), (272, 10.0, 0.2, 0, 90),
             (281, 7.8, 0.2, 0.9, 90), (288, 5.8, 0.2, 0, 90), (298, 5.8, 0.2, 0, 90), (310.5, 9.3, 0.1, 2.2, 90),
             (326, 13.2, 0, 0, 90), (380, 13.2, 0, 0, 90), (396, 13.2, 0, 0, 268), (470, 13.2, 0, 0, 268)])
key_root(V, [(0, 12, 0, 0, 270), (96, 12, 0, 0, 270), (114, 2.2, 0, 0, 270), (121, 1.9, 0, 0, 270),
             (128, 3.0, 0, 0, 270), (144, 3.0, 0, 0, 270), (151, 6.0, 0, 1.6, 270), (158, 9.0, 0, 0, 270),
             (212, 9.0, 0, 0, 270), (222, 10.0, 0, 0, 268), (240, 10.8, 0, 0, 268), (258, 11.6, 0, 0, 269),
             (272, 12.4, 0, 0, 270), (281, 13.4, 0, 0.8, 270), (288, 14.2, 0, 0, 270), (298, 14.2, 0, 0, 270),
             (310.5, 10.1, 0, 2.2, 270), (326, 6.0, 0, 0, 270), (470, 6.0, 0, 0, 270)])
LO, SH = True, False
strips(L, [("Sword_Idle", 0, 116, LO), ("Sword_Attack", 116, 138, SH), ("Sword_Idle", 138, 166, LO),
           ("Roll", 166, 196, SH), ("Sprint_Loop", 196, 219, LO),
           ("Sword_Attack", 219, 237, SH), ("Sword_Attack", 237, 255, SH), ("Sword_Attack", 255, 273, SH),
           ("Jump_Start", 273, 280, SH), ("Jump_Loop", 280, 283, LO), ("Jump_Land", 283, 290, SH),
           ("Jump_Start", 290, 298, SH), ("Jump_Loop", 298, 306, LO), ("Sword_Attack", 306, 324, SH),
           ("Jump_Loop", 324, 326, LO), ("Jump_Land", 326, 336, SH), ("Sword_Idle", 336, 380, LO),
           ("Idle_Loop", 380, 470, LO)])
strips(V, [("Sword_Idle", 0, 96, LO), ("Sprint_Loop", 96, 116, LO), ("Punch_Cross", 116, 132, SH),
           ("Idle_Loop", 132, 144, LO), ("Jump_Start", 144, 150, SH), ("Jump_Loop", 150, 154, LO),
           ("Jump_Land", 154, 160, SH), ("Spell_Simple_Enter", 160, 166, SH), ("Spell_Simple_Shoot", 166, 178, SH),
           ("Sword_Idle", 178, 222, LO), ("Hit_Chest", 222, 234, SH), ("Sword_Idle", 234, 240, LO),
           ("Hit_Chest", 240, 252, SH), ("Sword_Idle", 252, 258, LO), ("Hit_Chest", 258, 270, SH),
           ("Sword_Idle", 270, 273, LO), ("Jump_Start", 273, 280, SH), ("Jump_Loop", 280, 283, LO),
           ("Jump_Land", 283, 290, SH), ("Jump_Start", 290, 298, SH), ("Jump_Loop", 298, 305, LO),
           ("Punch_Cross", 305, 321, SH), ("Jump_Loop", 321, 326, LO), ("Jump_Land", 326, 336, SH),
           ("Idle_Loop", 336, 342, LO), ("Hit_Chest", 342, 354, SH), ("Crouch_Idle_Loop", 354, 470, LO)])
CLASH = [121.4, 223.5, 241.5, 259.5, 310.5]


def root(ob, f):
    fcs = ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    return Vector([fcs.find("location", index=i).evaluate(f) for i in range(3)])


# ---------------------------------------------------------------- vũ khí (khối thô, gắn vào xương bàn tay phải)
WROT = [float(v) for v in os.environ.get("WROT", "90,0,0").split(",")]


def box(name, size, off, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=off); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True, location=False); o.data.materials.append(m)
    return o


def weapon(name, parts, rig, bone):
    objs = [box(f"{name}_{i}", s, off, m) for i, (s, off, m) in enumerate(parts)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for o in objs: o.location = Vector(o.location)
    bpy.ops.object.transform_apply(location=True)
    bpy.ops.object.join(); w = bpy.context.object; w.name = name
    w.parent = rig; w.parent_type = "BONE"; w.parent_bone = bone
    w.location = (0, -0.06, 0); w.rotation_euler = Euler([math.radians(v) for v in WROT])
    return w


steel, grip, red = mat("steel", (0.85, 0.88, 0.95)), mat("grip", (0.1, 0.08, 0.1)), mat("spear_red", (0.5, 0.06, 0.08))
# kiếm Linh: chuôi 0.25 m, lưỡi 0.8 m dọc +Z cục bộ
weapon("Katana", [((0.035, 0.035, 0.25), (0, 0, 0), grip), ((0.12, 0.05, 0.02), (0, 0, 0.13), grip),
                  ((0.012, 0.035, 0.8), (0, 0, 0.54), steel)], L, "DEF-hand.R")
# giáo Vi: cán 2.1 m (cầm ở 1/3), mũi 0.35 m
weapon("Spear", [((0.04, 0.04, 2.1), (0, 0, 0.35), red), ((0.02, 0.09, 0.35), (0, 0, 1.57), steel),
                 ((0.14, 0.03, 0.03), (0, 0, 1.38), steel)], V, "DEF-hand.R")

# xích: trụ dài 1 m dọc +Y, gốc ở bàn tay trái của Vi, kéo dài tới móc bằng Stretch To
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.018, depth=1, location=(0, 0.5, 0), rotation=(math.pi / 2, 0, 0))
CH = bpy.context.object; CH.name = "Chain"; bpy.ops.object.transform_apply(location=True, rotation=True)
bpy.ops.object.origin_set(type="ORIGIN_CURSOR"); CH.data.materials.append(steel)
bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.08, depth=0.28, location=(0, 0, 0), rotation=(math.pi / 2, 0, 0))
HOOK = bpy.context.object; HOOK.name = "Hook"; HOOK.data.materials.append(steel)
c = CH.constraints.new("COPY_LOCATION"); c.target = V; c.subtarget = "DEF-hand.L"; c.head_tail = 1.0
c = CH.constraints.new("STRETCH_TO"); c.target = HOOK; c.rest_length = 1.0; c.volume = "NO_VOLUME"


def vis(o, f_on, f_off):
    for f, h in ((0, True), (f_on, False), (f_off, True)):
        o.hide_render = h; o.hide_viewport = h; o.keyframe_insert("hide_render", frame=f); o.keyframe_insert("hide_viewport", frame=f)


sc.frame_set(166); hand = V.matrix_world @ V.pose.bones["DEF-hand.L"].head
HIT = W(-0.2, 0.5, 0.05)
for f, p in ((164, hand), (166, hand), (172, HIT), (190, HIT), (200, hand)):
    HOOK.location = p; HOOK.rotation_euler = (math.pi / 2 - 0.4, 0, math.pi); HOOK.keyframe_insert("location", frame=f)
vis(HOOK, 164, 200); vis(CH, 164, 200)

# đá vụn khi móc cắm đất + tia lửa ở mỗi va chạm
rock = mat("rock", (0.42, 0.36, 0.3))
for i in range(16):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.04, 0.12), location=HIT)
    d = bpy.context.object; d.name = f"Debris_{i}"; d.data.materials.append(rock)
    v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0)).normalized() * random.uniform(1.0, 3.5)
    vz = random.uniform(2.5, 5.0)
    for k in range(0, 25, 2):
        t = k / 24; z = HIT.z + vz * t - 4.9 * t * t
        d.location = (HIT.x + v.x * t, HIT.y + v.y * t, max(height(HIT.x + v.x * t, HIT.y + v.y * t) + 0.05, z))
        d.keyframe_insert("location", frame=172 + k)
    vis(d, 172, 210)
gold = mat("spark", (1.0, 0.85, 0.3))
for ci, cf in enumerate(CLASH):
    sc.frame_set(int(cf), subframe=cf % 1)
    p = ((L.matrix_world @ L.pose.bones["DEF-hand.R"].head) + (V.matrix_world @ V.pose.bones["DEF-hand.R"].head)) / 2
    parts = []
    for j in range(7):
        bpy.ops.mesh.primitive_cube_add(size=1, location=p)
        s = bpy.context.object; s.scale = (0.02, 0.02, random.uniform(0.25, 0.55))
        s.rotation_euler = (random.uniform(0, math.pi), random.uniform(0, math.pi), random.uniform(0, math.pi))
        s.data.materials.append(gold); parts.append(s)
        bpy.ops.object.select_all(action="DESELECT"); s.select_set(True)
        bpy.context.view_layer.objects.active = s; bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")
    for s in parts: s.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join()
    sp = bpy.context.object; sp.name = f"Spark_{ci}"
    for f, k in ((cf - 0.5, 0.2), (cf, 1.0), (cf + 3, 1.6), (cf + 4, 0.1)):
        sp.scale = (k * 0.8,) * 3; sp.keyframe_insert("scale", frame=f)
    vis(sp, cf - 0.5, cf + 4)

# ---------------------------------------------------------------- shot list (thời gian phim)
P = lambda ob: ob.matrix_world.translation.copy()                       # noqa: E731
B = lambda ob, b: ob.matrix_world @ ob.pose.bones[b].head               # noqa: E731
HL = lambda: B(L, "DEF-head") + Vector((0, 0, 0.08))                     # noqa: E731
HV = lambda: B(V, "DEF-head") + Vector((0, 0, 0.08))                     # noqa: E731
MID = lambda: (P(L) + P(V)) / 2                                         # noqa: E731
up = lambda z: Vector((0, 0, z))                                        # noqa: E731


def fwd(ob):
    t = ob.rotation_euler.z + FACE_OFF; return Vector((math.cos(t), math.sin(t), 0))


def fixed(fn):
    """vị trí máy chốt tại frame đầu shot"""
    box_ = {}

    def g(u):
        if "v" not in box_: box_["v"] = fn()
        return box_["v"]
    return g


def orbit(u):
    c = box_freeze["c"] if "c" in box_freeze else box_freeze.setdefault("c", MID() + up(1.0))
    ang = math.radians(-10 + 200 * (u * u * (3 - 2 * u))); r = 4.2 - 1.0 * u
    return c + Vector((math.cos(ang) * r, math.sin(ang) * r, 0.6 * math.sin(u * math.pi) - 0.2)), c


box_freeze = {}
FL = lambda u: (MID() + Vector((-3.8, -0.3, 1.0)), MID() + up(1.1))   # noqa: E731
# (tên, số frame phim, frame truyện bắt đầu, tốc độ, máy(u)->(vị trí, nhìn vào), tiêu cự, rung, kiểu)
S = []


def shot(name, n, s0, speed, cam, lens, shake=0.0, kind="", roll=0.0):
    S.append(dict(name=name, n=n, s0=s0, speed=speed, cam=cam, lens=lens, shake=shake, kind=kind, roll=roll))


shot("A1 Toan canh doi mat", 72, 0, 1, lambda u: (MID() + Vector((-12, 1.0 + 2 * u, 3.0)), MID() + up(1.0)), 28)
shot("A2 Mat Linh", 40, 20, 1, lambda u: (HL() + Vector((0.05, 1.05 - 0.15 * u, -0.02)), HL()), 85)
shot("A3 Tay Vi nam giao", 36, 40, 1, lambda u: (B(V, "DEF-hand.R") + Vector((1.0, -0.7, 0.15)), B(V, "DEF-hand.R")), 70)
shot("A4 Mat Vi", 30, 60, 1, lambda u: (HV() + Vector((-0.05, -1.05 + 0.12 * u, -0.02)), HV()), 85)
shot("A5 Qua vai Linh - Vi lao toi", 40, 74, 1, lambda u: (HL() + Vector((0.45, -0.95, 0.12)), HV()), 40)
f1 = fixed(lambda: root(V, 100) + Vector((1.4, -3.2, 0.25)))
shot("B1 Goc thap chan Vi", 10, 100, 1, lambda u: (f1(u), P(V) + up(0.5)), 24)
shot("B2 Bam ngang Vi", 10, 108, 1, lambda u: (P(V) + Vector((-3.0, -0.6, 0.9)), P(V) + Vector((0, -0.8, 1.0))), 35)
shot("B3 Cham: mui giao toi mat", 30, 117, 0.13, lambda u: (HV() + Vector((-0.5, 0.85, 0.12)), HL()), 50)
shot("FLASH", 2, 121.4, 0, FL, 35, kind="flash_w")
shot("B4 Va cham", 14, 121.4, 0.5, lambda u: (MID() + Vector((3.2, 0, 0.3)), MID() + up(1.1)), 40, shake=0.08)
shot("B5 Toan canh day lui", 16, 124, 1, lambda u: (MID() + Vector((-9, -3, 4)), MID() + up(0.8)), 30)
f2 = fixed(lambda: root(V, 143) + Vector((2.5, -2.5, 0.2)))
shot("C1 Vi nhay lui goc thap", 18, 143, 1, lambda u: (f2(u), P(V) + up(1.2)), 24)
shot("C2 Vi phong xich", 14, 159, 1, lambda u: (P(V) + Vector((-1.2, -2.4, 1.3)), P(V) + up(1.2)), 45)
shot("C3 Bam theo moc xich", 10, 166, 0.6, lambda u: (HOOK.matrix_world.translation + Vector((0.3, 1.6, 0.35)),
                                                     HOOK.matrix_world.translation + Vector((0, -3, -0.3))), 30)
f3 = fixed(lambda: root(L, 170) + Vector((-6, -4, 2.2)))
shot("C4 Linh lan ne", 24, 169, 1, lambda u: (f3(u), P(L) + up(0.6)), 32)
shot("C5 Mat Linh", 12, 194, 1, lambda u: (HL() + fwd(L) * 0.95 + up(-0.02), HL()), 85)
shot("D1 Linh lao toi", 16, 198, 1, lambda u: (P(L) + Vector((-2.4, -1.2, 0.8)), P(L) + Vector((0, 2.5, 1.0))), 28)
shot("D2 Chem 1", 12, 216, 1, lambda u: (HV() + Vector((0.5, 0.9, 0.1)), HL() + up(-0.2)), 45, shake=0.03)
shot("FLASH", 2, 223.5, 0, FL, 35, kind="flash_r")
shot("D3 Chem 2 tren cao", 12, 234, 1, lambda u: (MID() + Vector((1.0, -1.0, 4.5)), MID()), 30, roll=20)
shot("D4 Chem 3 goc ngua", 14, 254, 0.7, lambda u: (MID() + Vector((-1.8, -0.6, 0.2)), MID() + up(1.5)), 22, roll=-12)
shot("FLASH", 2, 259.5, 0, FL, 35, kind="flash_w")
shot("D5 Toan canh tach ra", 18, 264, 1, lambda u: (MID() + Vector((7, -2, 1.8)), MID() + up(1.0)), 35, shake=0.04)
shot("E1 Hai nguoi lay da", 18, 286, 1, lambda u: (MID() + Vector((-10, 0, 0.6)), MID() + up(1.2)), 35)
f4 = fixed(lambda: W(10.0, -6.5, 0.3))
shot("E2 Bat nhay goc thap", 10, 298, 1, lambda u: (f4(u), MID() + up(1.6)), 18)
shot("E3 Cham dan", 24, 305, 0.23, lambda u: (MID() + Vector((3.2, -0.4, 1.6)), MID() + up(1.0)), 40)
shot("E4 DONG BANG thoi gian", 96, 310.5, 0, orbit, 35, kind="freeze")
shot("FLASH", 3, 310.5, 0, FL, 35, kind="flash_w")
shot("F1 Luot qua nhau", 12, 311, 1, lambda u: (MID() + Vector((-5.5, 0, 1.2)), MID() + up(1.3)), 28, shake=0.05)
f5 = fixed(lambda: W(15.2, 0.8, 0.3))
shot("F2 Linh tiep dat", 24, 322, 0.5, lambda u: (f5(u), root(L, 326) + up(0.8)), 30)
f6 = fixed(lambda: W(9.6, -11, 2.0))
shot("F3 Lung doi lung", 48, 334, 1, lambda u: (f6(u), W(9.6, 0, 1.0)), 30)
shot("F4 Vi quy xuong", 24, 350, 1, lambda u: (HV() + Vector((-0.6, -1.1, 0.0)), HV()), 60)
shot("G1 Linh quay lai", 36, 380, 1, lambda u: (HL() + Vector((0.6, -1.6, 0.05)), HL()), 60)
shot("G2 Ket - cau len", 72, 396, 1, lambda u: (W(9.6, -9, 1.5) + Vector((0, -2 * u, 5 * u * u)), W(9.6, 4, 1.0)), 28)

# ---------------------------------------------------------------- máy quay + render từng frame phim
C = bpy.data.objects.new("FightCam", bpy.data.cameras.new("FightCam")); sc.collection.objects.link(C)
C.data.clip_end = 800; C.data.sensor_width = 36; sc.camera = C
sh = sc.display.shading
BASE = dict(light=sh.light, color_type=sh.color_type, show_shadows=sh.show_shadows, show_cavity=sh.show_cavity)
WORLD0 = tuple(sc.world.color)


def look(kind):
    for k, v in BASE.items(): setattr(sh, k, v)
    sc.world.color = WORLD0
    if kind.startswith("flash"):
        sh.light = "FLAT"; sh.color_type = "SINGLE"; sh.single_color = (0.02, 0.02, 0.03)
        sh.show_shadows = False; sh.show_cavity = False
        sc.world.color = (1, 1, 1) if kind == "flash_w" else (0.9, 0.06, 0.05)
    elif kind == "freeze":
        sc.world.color = (0.16, 0.17, 0.3)


def place(loc, at, lens, roll, shake, k):
    if shake:
        loc = loc + Vector((noise.noise(Vector((k * 0.9, 1, 0))), noise.noise(Vector((k * 0.9, 2, 0))),
                            noise.noise(Vector((k * 0.9, 3, 0))))) * shake
    gz = height(loc.x, loc.y) + 0.12
    if loc.z < gz: loc.z = gz
    q = (at - loc).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
    C.location = loc; C.rotation_mode = "QUATERNION"; C.rotation_quaternion = q; C.data.lens = lens


prev_cam = None
meta, k = [], 0
for s in S:
    meta.append({"name": s["name"], "out0": k, "out1": k + s["n"] - 1, "story0": s["s0"], "speed": s["speed"], "kind": s["kind"]})
    k += s["n"]
TOTAL = k
os.makedirs(os.path.join(ROOT, "blend"), exist_ok=True)
json.dump(meta, open(os.path.join(ROOT, "blend", "fight_shots.json"), "w"), indent=1, ensure_ascii=False)
print("@@SHOTS", len(S), "frames", TOTAL, "sec", round(TOTAL / 24, 1))
sc.frame_start, sc.frame_end = 0, 470
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "fight_previz.blend"))

bpy.app.driver_namespace["FIGHT"] = globals()   # cho build/lookdev_fight.py dùng lại shot list, máy quay, hàm B/HL/HV

if "fight" in sys.argv:
    os.makedirs(OUT, exist_ok=True)
    TEST = "test" in sys.argv
    only = None
    if TEST:   # vài frame kiểm tra: giữa mỗi shot đại diện
        only = {m["out0"] + m["n"] // 2 if False else (m["out0"] + m["out1"]) // 2 for m in meta}
    k = 0
    for s in S:
        cam_prev = None
        if s["cam"] is None:                                    # khung chớp dùng máy của shot trước
            cam_prev = (C.location.copy(), C.rotation_quaternion.copy(), C.data.lens)
        for i in range(s["n"]):
            if only is not None and k not in only: k += 1; continue
            st = s["s0"] + s["speed"] * i
            sc.frame_set(int(st), subframe=st - int(st))
            look(s["kind"])
            if s["cam"] is not None:
                u = i / max(1, s["n"] - 1)
                loc, at = s["cam"](u)
                place(Vector(loc), Vector(at), s["lens"], s["roll"], s["shake"] * math.exp(-3 * u), k)
            out = os.path.join(OUT, f"f_{k:04d}.png")
            if not os.path.exists(out) or TEST:
                sc.render.filepath = out; bpy.ops.render.render(write_still=True)
            k += 1
        box_freeze.clear()
    print("@@RENDERED", k)
