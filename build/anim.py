"""Diễn xuất, camera và dựng cảnh cho "LÊN DÂY CÓT". Đọc timeline.json (mốc từng câu và từng chữ từ voice.py).

Quy trình theo skill blender-animation: key pose trên control rig (blocking), in-between bằng Bezier tự động,
moving holds (thở, đầu khẽ động), khẩu hình theo chữ, chớp mắt. Camera mỗi shot là một object riêng, gắn bằng
timeline marker (marker.camera), nên một lần render ra cả phim đã dựng.
Chạy: blender -b blend/film.blend -P build/anim.py   → blend/film_anim.blend
"""
import json, math, os, random, sys
import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "build"))
import rigpose as rp  # noqa: E402

TL = json.load(open(os.path.join(ROOT, "timeline.json"), encoding="utf-8"))
FPS = 24
LN = TL["lines"]
F = lambda t: int(round(t * FPS)) + 1  # noqa: E731
END = F(TL["total"])
sc = bpy.context.scene
rnd = random.Random(3)
TU, LI, HU = (bpy.data.objects[f"RIG_{t}"] for t in ("TU", "LINH", "HUY"))
for r in (TU, LI, HU):
    rp.setup(r)
O = bpy.data.objects
V = Vector


def at(f):
    sc.frame_set(f)


def S(i):
    return LN[i]["start"]


def E(i):
    return LN[i]["end"]


# ── shot list (giây) ───────────────────────────────────────────────────────────────────────────────
SHOTS = [  # (tên, bắt đầu, camera from→to, nhìn from→to, lens)
    ("S01_ext",   0.0,          ((2.4, -7.2, 1.5), (1.4, -4.6, 1.6)),  ((0.6, -1.2, 1.9), (0.9, -1.2, 1.7)), 30),
    ("S02_wide",  S(0) - 2.2,   ((1.15, -0.95, 1.55), (1.0, -0.9, 1.5)), ((0.6, 1.4, 1.0), (0.7, 1.4, 1.0)), 24),
    ("S03_tu",    S(1) - 0.25,  ((0.55, -0.15, 1.18), (0.5, -0.1, 1.16)), ((0.0, 1.0, 1.0), (0.0, 1.0, 1.0)), 50),
    ("S04_door",  E(1) + 0.5,   ((0.35, 1.75, 1.45), (0.3, 1.7, 1.42)), ((-0.9, -1.2, 1.15), (-0.3, -0.4, 1.2)), 30),
    ("S05_two",   S(3) - 0.3,   ((1.35, 0.25, 1.35), (1.3, 0.3, 1.33)), ((-0.1, 0.3, 1.1), (-0.1, 0.35, 1.1)), 32),
    ("S06_hands", S(4) - 0.4,   ((0.3, 0.3, 1.15), (0.25, 0.35, 1.1)), ((0.06, 0.68, 0.9), (0.06, 0.68, 0.9)), 55),
    ("S07_shake", S(5) - 1.8,   ((-0.35, 0.38, 1.1), (-0.32, 0.42, 1.08)), ((0.07, 0.7, 0.95), (0.07, 0.7, 0.95)), 50),
    ("S08_three", E(5) + 0.6,   ((0.2, -1.05, 1.5), (0.25, -1.0, 1.45)), ((0.5, 1.2, 1.0), (0.4, 1.2, 1.0)), 26),
    ("S09_teach", S(7) - 0.5,   ((0.75, 0.1, 1.2), (0.65, 0.2, 1.18)), ((0.2, 0.9, 1.05), (0.2, 0.9, 1.03)), 40),
    ("S10_tick",  E(7) + 0.3,   ((0.08, 0.56, 0.99), (0.075, 0.59, 0.975)), ((0.06, 0.64, 0.9), (0.06, 0.64, 0.9)), 70),
    ("S11_huy",   S(8) - 0.5,   ((0.72, 0.78, 1.45), (0.68, 0.74, 1.45)), ((0.06, 0.06, 1.56), (0.06, 0.06, 1.56)), 45),
    ("S12_tu",    S(9) - 0.3,   ((-0.25, -0.22, 1.5), (-0.23, -0.18, 1.49)), ((0.0, 1.15, 1.1), (0.0, 1.15, 1.1)), 45),
    ("S13_ticket", E(9) + 0.4,  ((0.95, -0.1, 1.55), (0.9, 0.0, 1.5)), ((0.3, 0.85, 0.95), (0.3, 0.85, 0.95)), 30),
    ("S14_linh",  S(11) - 0.4,  ((0.0, 0.1, 1.2), (0.02, 0.13, 1.2)), ((0.5, 1.2, 1.1), (0.5, 1.2, 1.1)), 55),
    ("S15_tu",    S(12) - 0.4,  ((0.62, 0.18, 1.2), (0.58, 0.22, 1.22)), ((-0.05, 1.25, 1.12), (-0.05, 1.25, 1.16)), 40),
    ("S16_end",   E(12) + 0.6,  ((0.6, -0.4, 1.35), (1.3, -5.6, 1.7)), ((0.25, 1.2, 1.05), (0.6, -1.2, 1.6)), 32),
]


def look_rot(frm, to):
    return (V(to) - V(frm)).to_track_quat("-Z", "Y").to_euler()


def cameras():
    for i, (name, t0, (p0, p1), (l0, l1), lens) in enumerate(SHOTS):
        t1 = SHOTS[i + 1][1] if i + 1 < len(SHOTS) else TL["total"]
        f0, f1 = F(t0), F(t1)
        cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_start = 0.01
        cam = bpy.data.objects.new(name, cd); sc.collection.objects.link(cam)
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = 11.0 if lens >= 65 else (2.8 if lens >= 45 else 4.0)
        cd.dof.focus_distance = (V(l0) - V(p0)).length
        for f, p, l in ((f0, p0, l0), (f1, p1, l1)):
            cam.location = p; cam.rotation_euler = look_rot(p, l)
            cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
            cd.dof.focus_distance = (V(l) - V(p)).length; cd.dof.keyframe_insert("focus_distance", frame=f)
        m = sc.timeline_markers.new(name, frame=f0); m.camera = cam
        if i == 0: sc.camera = cam
    return [(s[0], F(s[1])) for s in SHOTS]


# ── tiện ích diễn ──────────────────────────────────────────────────────────────────────────────────
def key_hands(rig, f, L=None, R=None):
    at(f)
    if L is not None: rp.put(rig, "hand_ik.L", L, f)
    if R is not None: rp.put(rig, "hand_ik.R", R, f)


def key_rot(rig, bone, f, deg):
    rp.rot(rig, bone, deg, f)


def sit(rig, f, stool_xy, foot_fwd=0.28, lean=(0, 0, 0)):
    at(f)
    t0 = rp.rest_world(rig, "torso").translation
    target = V((stool_xy[0], stool_xy[1] + 0.05, 0.52 + (t0.z - rp.rest_world(rig, "hips").translation.z) * 0 + 0.16))
    # hông ngay trên mặt ghế (0.52 m); torso cách hông một đoạn bằng ở tư thế rest
    hip_to_torso = t0.z - rp.rest_world(rig, "hips").translation.z
    target.z = 0.56 + hip_to_torso
    rp.put(rig, "torso", target, f)
    fwd = rig.matrix_world.to_3x3() @ V((0, -1, 0))
    for sd in "LR":
        p = rp.rest_world(rig, f"foot_ik.{sd}").translation + fwd * foot_fwd
        p.z = rp.rest_world(rig, f"foot_ik.{sd}").translation.z
        rp.put(rig, f"foot_ik.{sd}", p, f)


def stand(rig, f):
    at(f)
    rp.put(rig, "torso", rp.rest_world(rig, "torso").translation, f)
    for sd in "LR":
        rp.put(rig, f"foot_ik.{sd}", rp.rest_world(rig, f"foot_ik.{sd}").translation, f)


def arms_down(rig, f):
    at(f)
    m = rig.matrix_world
    rp.put(rig, "hand_ik.L", m @ V((0.26, 0.02, 0.78 * rig.dimensions.z / 1.0 * 0 + 0.8 * (rig["h"] if "h" in rig else 1))), f)


def rest_hands(rig, f, swing=0.0):
    """Tay buông tự nhiên, theo hệ toạ độ nhân vật."""
    at(f)
    h = rp.rest_world(rig, "torso").translation.z - rig.location.z
    for sd, x in (("L", 1), ("R", -1)):
        p = rig.matrix_world @ V((0.24 * x, 0.02 + swing * x, h * 0.55))
        rp.put(rig, f"hand_ik.{sd}", p, f)


def walk(rig, pts, f0, f1, rz=None):
    """Đi theo các điểm (x, y): rig di chuyển đều, bàn chân đặt-nhấc luân phiên (IK, không trượt), hông nhún."""
    segs = [(V(pts[i]), V(pts[i + 1])) for i in range(len(pts) - 1)]
    total = sum((b - a).length for a, b in segs)
    def pos_at(u):
        d = u * total
        for a, b in segs:
            L = (b - a).length
            if d <= L or (a, b) == segs[-1]:
                k = min(1, d / max(L, 1e-6)); return a.lerp(b, k), (b - a)
            d -= L
    step = 0.42
    n = max(2, int(total / step) + 1)
    dur = f1 - f0
    torso_rest = None
    for k in range(n + 1):
        u = k / n
        f = f0 + int(round(u * dur))
        p, d = pos_at(u)
        heading = math.degrees(math.atan2(-d.x, d.y)) + 180 if d.length > 1e-6 else (rz or 0)
        rig.location = (p.x, p.y, 0); rig.rotation_euler = (0, 0, math.radians(heading))
        rig.keyframe_insert("location", frame=f); rig.keyframe_insert("rotation_euler", frame=f)
    # chân: ở mỗi nửa bước, một chân đứng yên (world), chân kia vung về trước
    for k in range(n + 1):
        f = f0 + int(round(k / n * dur))
        at(f)
        planted = "L" if k % 2 == 0 else "R"
        for sd in "LR":
            restp = rp.rest_world(rig, f"foot_ik.{sd}").translation
            if sd == planted:
                rp.put(rig, f"foot_ik.{sd}", restp, f)
            else:
                lift = restp + V((0, 0, 0.06))
                fm = f + max(1, int(dur / n / 2))
                rp.put(rig, f"foot_ik.{sd}", restp, f)
        # nhún hông và đánh tay
        t = rp.rest_world(rig, "torso").translation + V((0, 0, -0.025 if k % 2 else 0.0))
        rp.put(rig, "torso", t, f)
        rest_hands(rig, f, swing=0.06 if k % 2 else -0.06)
    at(f1)
    stand(rig, f1)


def breathe(rig, f0, f1, base=(0, 0, 0), amp=2.0, period=3.4):
    for f in range(f0, f1, int(period * FPS / 2)):
        ph = ((f - f0) / (period * FPS)) * 2 * math.pi
        rp.rot(rig, "chest", (base[0] + amp * math.sin(ph), base[1], base[2]), f)


def head(rig, f, pitch=0, yaw=0, roll=0):
    rp.rot(rig, "head", (pitch, yaw, roll), f)


def lipsync(tag, line):
    mouth = O[f"{tag}_Mouth"]
    words = line["words"] or [dict(start=line["start"], end=line["end"])]
    rp.mouth_key(mouth, 0.0, F(line["start"]) - 2)
    for w in words:
        a, b = F(w["start"]), max(F(w["start"]) + 2, F(w["end"]))
        rp.mouth_key(mouth, 0.65 + rnd.random() * 0.35, a + 1)
        rp.mouth_key(mouth, 0.12 + rnd.random() * 0.1, b)
    rp.mouth_key(mouth, 0.0, F(line["end"]) + 2)


def blinks(tag, f0, f1):
    parts = [o for o in bpy.data.objects if o.name.startswith((f"{tag}_Eye.", f"{tag}_Pupil.", f"{tag}_Lash."))]
    base = {o.name: o.scale.z for o in parts}
    f = f0 + rnd.randint(20, 60)
    while f < f1:
        for o in parts:
            for df, k in ((0, 1.0), (2, 0.12), (4, 1.0)):
                o.scale.z = base[o.name] * k
                o.keyframe_insert("scale", index=2, frame=f + df)
        f += rnd.randint(int(2.6 * FPS), int(5.0 * FPS))


def show(ob, f, visible):
    ob.hide_render = ob.hide_viewport = not visible
    ob.keyframe_insert("hide_render", frame=f); ob.keyframe_insert("hide_viewport", frame=f)


def bone_attach(ob, rig, bone, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    ob.matrix_parent_inverse.identity()
    ob.location, ob.rotation_euler = loc, rot


def tremble(rig, side, f0, f1, base, amp=0.004):
    for f in range(f0, f1, 2):
        j = V((rnd.uniform(-amp, amp), rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)))
        at(f); rp.put(rig, f"hand_ik.{side}", V(base) + j, f)


# ── diễn ───────────────────────────────────────────────────────────────────────────────────────────
def perform():
    shots = dict((n, f) for n, f in cameras())
    f_door = F(E(1) + 0.8)
    WATCH = V((0.02, 0.55, 0.885))

    # Ông Tư: ngồi cả phim
    sit(TU, 1, (0.0, 1.18))
    key_rot(TU, "chest", 1, (20, 0, 0)); head(TU, 1, 22)
    key_hands(TU, 1, L=V((0.17, 0.74, 0.93)), R=V((-0.12, 0.70, 0.93)))
    # đang lau linh kiện: tay phải nhích nhẹ
    for f in range(1, F(S(2)), 30):
        key_hands(TU, f, R=V((-0.12 + 0.02 * math.sin(f / 9), 0.70, 0.93 + 0.01 * (f // 30 % 2))))
    head(TU, F(E(1)), 22)
    head(TU, f_door + 6, 2, 8)                   # ngẩng lên nhìn cửa
    key_rot(TU, "chest", f_door + 6, (10, 0, 0))
    head(TU, F(S(2)) + 10, 0, 0, 0)
    head(TU, F(E(3)), 4, 0)
    # shot 6: mở nắp đồng hồ (tay về phía đồng hồ)
    f6 = F(S(4)) - 6
    key_hands(TU, f6 - 14, L=V((0.17, 0.74, 0.93)), R=V((-0.12, 0.70, 0.93)))
    key_hands(TU, f6, L=V((0.12, 0.66, 0.92)), R=V((0.0, 0.7, 0.94)))
    head(TU, f6, 26); key_rot(TU, "chest", f6, (24, 0, 0))
    lid = O["WatchLidPivot"]
    lid.rotation_euler = (0, 0, 0); lid.keyframe_insert("rotation_euler", frame=f6 + 4)
    lid.rotation_euler = (-2.2, 0, 0); lid.keyframe_insert("rotation_euler", frame=f6 + 14)
    # shot 7: cầm nhíp, tay run, đặt xuống
    f7 = F(S(5)) - 34
    tw_tu = O["Tweezers"].copy(); sc.collection.objects.link(tw_tu); tw_tu.name = "TweezersTu"
    for ch in O["Tweezers"].children:
        c2 = ch.copy(); sc.collection.objects.link(c2); c2.parent = tw_tu
    bone_attach(tw_tu, TU, "DEF-hand.R", (0.0, 0.05, 0.0), (-math.pi / 2, 0, 0))
    show(tw_tu, 1, False); show(tw_tu, f7, True); show(O["Tweezers"], 1, True); show(O["Tweezers"], f7, False)
    key_hands(TU, f7 - 8, R=V((0.0, 0.7, 0.94)))
    key_hands(TU, f7, R=V((0.14, 0.78, 0.93)))      # nhặt nhíp
    tremble(TU, "R", f7 + 8, F(S(5)) - 2, (0.07, 0.66, 0.985), 0.006)
    key_hands(TU, F(S(5)) + 4, R=V((0.12, 0.74, 0.935)))  # đặt nhíp xuống
    show(tw_tu, F(S(5)) + 6, False); show(O["Tweezers"], F(S(5)) + 6, True)
    head(TU, F(S(5)) - 6, 24); head(TU, F(S(5)) + 10, 10, 0, 4)
    key_rot(TU, "chest", F(S(5)) + 10, (14, 0, 0))
    key_hands(TU, F(E(5)) + 6, L=V((0.15, 0.72, 0.93)), R=V((-0.1, 0.72, 0.93)))
    # shot 9: ông nghiêng sang cháu, tay chỉ
    f9 = F(S(7))
    head(TU, f9 - 6, 22, -12, -6); key_rot(TU, "chest", f9 - 6, (20, -10, -4))
    key_hands(TU, f9, R=V((-0.08, 0.68, 0.93)), L=V((0.12, 0.6, 0.96)))
    key_hands(TU, f9 + 30, L=V((0.1, 0.62, 0.95)))
    key_hands(TU, F(E(7)), L=V((0.15, 0.72, 0.93)))
    # shot 10-12: ngẩng nhìn Huy, lắc đầu
    head(TU, F(E(7)) + 20, 6, 0)
    key_rot(TU, "chest", F(E(7)) + 20, (8, 0, 0))
    f12 = F(S(9))
    for k, y in enumerate((0, -10, 10, -8, 6, 0)):
        head(TU, f12 + k * 5, 4, y)
    head(TU, F(E(9)), 6, 0, -3)
    # shot 13: đẩy vé tàu về phía Linh
    f13 = F(S(10)) - 24
    tk = O["Ticket"]
    key_hands(TU, f13 - 10, R=V((-0.1, 0.72, 0.93)), L=V((0.15, 0.72, 0.93)))
    key_hands(TU, f13, L=V((0.58, 0.52, 0.9)))
    tk.keyframe_insert("location", frame=f13); tk.keyframe_insert("rotation_euler", frame=f13)
    key_hands(TU, f13 + 22, L=V((0.42, 0.76, 0.9)))
    tk.location = (0.46, 0.76, 0.884); tk.rotation_euler = (0, 0, -0.1)
    tk.keyframe_insert("location", frame=f13 + 22); tk.keyframe_insert("rotation_euler", frame=f13 + 22)
    key_hands(TU, f13 + 40, L=V((0.2, 0.74, 0.93)))
    head(TU, f13, 18, -20, -4); head(TU, F(S(10)) + 30, 8, -30, -6)
    # shot 15: nhìn lên tường đồng hồ (quay người ra sau)
    f15 = F(S(12)) - 6
    head(TU, f15, -14, 55, 0); key_rot(TU, "chest", f15, (2, 30, 0))
    head(TU, F(E(12)) + 2, -10, 50, 0)
    # shot 16: Linh ôm ông
    head(TU, F(E(12)) + 20, 6, -15, -8); key_rot(TU, "chest", F(E(12)) + 20, (8, -6, 0))
    breathe(TU, 1, END, base=(10, 0, 0), amp=1.5)

    # Linh: xếp vali → nhìn → sang ngồi cạnh ông → làm → ôm
    rp.place(LI, (1.62, 1.28, 0), 180, 1)
    key_hands(LI, 1, L=V((1.52, 1.72, 0.95)), R=V((1.78, 1.70, 0.95)))
    for f in range(1, F(S(0)), 26):
        key_hands(LI, f, L=V((1.52 + 0.06 * math.sin(f / 7), 1.72, 0.92 + 0.04 * (f // 26 % 2))))
    head(LI, 1, 28); key_rot(LI, "chest", 1, (14, 0, 0))
    head(LI, F(S(0)) - 8, 8, -35, 0); key_rot(LI, "chest", F(S(0)) - 8, (6, -10, 0))  # quay đầu hỏi ông
    head(LI, F(E(1)) + 6, 26, -10)
    rp.place(LI, (1.62, 1.28, 0), 180, f_door - 2)
    rp.place(LI, (1.62, 1.28, 0), 125, f_door + 12)                               # quay ra nhìn khách
    head(LI, f_door + 12, 4, 10); rest_hands(LI, f_door + 12)
    # shot 8: đi sang ghế cạnh ông (ghế cũng được kéo sang)
    f8 = F(S(6)) - 40
    stool = O["StoolLinh"]
    stool.keyframe_insert("location", frame=f8 - 6)
    walk(LI, [(1.62, 1.28), (1.0, 1.02), (0.36, 1.08)], f8 - 6, f8 + 18)
    stool.location = (0.36, 1.2, 0); stool.keyframe_insert("location", frame=f8 + 16)
    rp.place(LI, (0.36, 1.1, 0), 0, f8 + 22)
    sit(LI, f8 + 30, (0.36, 1.2))
    rest_hands(LI, f8 + 22)
    key_hands(LI, f8 + 30, L=V((0.44, 0.8, 0.93)), R=V((0.26, 0.8, 0.93)))
    head(LI, f8 + 30, 12, 20)
    # shot 9-10: cầm nhíp chữa bánh răng
    tw_li = O["Tweezers"].copy(); sc.collection.objects.link(tw_li); tw_li.name = "TweezersLinh"
    for ch in O["Tweezers"].children:
        c2 = ch.copy(); sc.collection.objects.link(c2); c2.parent = tw_li
    bone_attach(tw_li, LI, "DEF-hand.R", (0.0, 0.05, 0.0), (-math.pi / 2, 0, 0))
    show(tw_li, 1, False); show(tw_li, F(S(7)) - 4, True); show(O["Tweezers"], F(S(7)) - 4, False)
    show(tw_li, F(E(7)) + 30, False); show(O["Tweezers"], F(E(7)) + 30, True)
    key_hands(LI, F(S(7)) - 8, R=V((0.25, 0.76, 0.93)))
    key_hands(LI, F(S(7)) + 6, R=V((0.09, 0.66, 0.99)), L=V((0.18, 0.62, 0.92)))
    head(LI, F(S(7)) + 6, 30, 12); key_rot(LI, "chest", F(S(7)) + 6, (26, 6, 0))
    for k, f in enumerate(range(F(S(7)) + 12, F(E(7)) + 6, 10)):  # những nhát nhíp rất nhẹ
        key_hands(LI, f, R=V((0.09 + 0.004 * math.sin(k), 0.66, 0.985 + 0.004 * (k % 2))))
    key_hands(LI, F(E(7)) + 8, R=V((0.26, 0.8, 0.93)), L=V((0.44, 0.8, 0.93)))
    head(LI, F(E(7)) + 34, 4, 0); key_rot(LI, "chest", F(E(7)) + 34, (6, 0, 0))
    head(LI, F(S(10)) + 10, 16, 10)                       # nhìn tấm vé
    head(LI, F(S(11)) - 4, 2, -38, 4)                     # "Thế còn ông?"
    key_rot(LI, "chest", F(S(11)) - 4, (4, -10, 0))
    # shot 16: ôm ông
    fh = F(E(12)) + 12
    key_rot(LI, "chest", fh, (18, -30, -6)); head(LI, fh, 10, -40, -10)
    key_hands(LI, fh - 12, L=V((0.44, 0.8, 0.93)), R=V((0.26, 0.8, 0.93)))
    key_hands(LI, fh + 8, L=V((0.14, 1.2, 1.22)), R=V((-0.12, 1.02, 1.2)))
    breathe(LI, 1, END, base=(6, 0, 0), amp=1.8, period=3.0)

    # Huy: vào cửa, đặt đồng hồ, nhận đồng hồ, ra về
    hinge, bellp = O["DoorHinge"], O["BellPivot"]
    def door(f, open_):
        hinge.rotation_euler = (0, 0, 1.45 if open_ else 0); hinge.keyframe_insert("rotation_euler", frame=f)
    def ring(f):
        for k, a in enumerate((0, 0.5, -0.4, 0.3, -0.2, 0.1, 0)):
            bellp.rotation_euler = (a, 0, 0); bellp.keyframe_insert("rotation_euler", frame=f + k * 3)
    rp.place(HU, (-1.15, -2.2, 0), 180, 1)
    rest_hands(HU, 1)
    door(1, False); door(f_door - 2, False); door(f_door + 10, True); ring(f_door)
    walk(HU, [(-1.15, -2.2), (-1.1, -0.9), (-0.45, -0.3), (0.06, 0.06)], f_door + 2, f_door + 58)
    door(f_door + 64, True); door(f_door + 86, False)
    rp.place(HU, (0.06, 0.06, 0), 180, f_door + 60)
    # đồng hồ trong tay Huy → đặt lên bàn (khi bắt đầu câu 2)
    wroot = O["Watch"]
    hand_watch = bpy.data.objects.new("WatchInHand", None); sc.collection.objects.link(hand_watch)
    proxy = O["WatchCase"].copy(); sc.collection.objects.link(proxy); proxy.parent = hand_watch; proxy.location = (0, 0, 0)
    proxy_face = O["WatchFace"].copy(); sc.collection.objects.link(proxy_face); proxy_face.parent = hand_watch; proxy_face.location = (0, 0, 0.0075)
    bone_attach(hand_watch, HU, "DEF-hand.R", (0.0, 0.06, 0.02), (math.pi / 2, 0, 0))
    fput = F(S(2)) + 30
    for ob in [wroot] + list(wroot.children_recursive):
        if ob.type == "MESH": show(ob, 1, False); show(ob, fput, True); show(ob, F(S(8)) + 30, False)
    for ob in (proxy, proxy_face):
        show(ob, 1, True); show(ob, fput, False); show(ob, F(S(8)) + 30, True)
    key_hands(HU, f_door + 62, R=V((0.14, 0.2, 0.98)))
    key_rot(HU, "chest", fput - 10, (0, 0, 0)); key_rot(HU, "chest", fput, (22, 0, 0)); key_rot(HU, "chest", fput + 20, (6, 0, 0))
    key_rot(HU, "chest", F(S(8)) + 14, (6, 0, 0)); key_rot(HU, "chest", F(S(8)) + 24, (22, 0, 0)); key_rot(HU, "chest", F(S(8)) + 44, (0, 0, 0))
    key_hands(HU, fput - 10, R=V((0.08, 0.5, 0.98)))
    key_hands(HU, fput, R=V((0.07, 0.6, 0.93)))
    key_hands(HU, fput + 18, R=V((0.16, 0.38, 0.92)), L=V((-0.14, 0.38, 0.92)))
    head(HU, f_door + 62, 14, 0); head(HU, F(S(3)), 26, 0, 6)       # "Thứ bảy này cháu cưới" cúi xuống
    head(HU, F(E(3)) + 10, 10, 0)
    head(HU, F(S(5)), 16, 0)
    head(HU, F(E(7)) + 10, 30, 0)                                     # nhìn đồng hồ chạy
    # nhận đồng hồ, áp vào ngực
    key_hands(HU, F(S(8)) + 20, R=V((0.07, 0.6, 0.95)))
    key_hands(HU, F(S(8)) + 32, R=V((0.07, 0.45, 1.0)))
    key_hands(HU, F(S(8)) + 50, R=V((0.1, 0.16, 1.22)), L=V((-0.06, 0.18, 1.18)))
    head(HU, F(S(8)) + 50, 6, 0, -4)
    key_hands(HU, F(E(9)) + 10, R=V((0.12, 0.16, 1.2)), L=V((-0.06, 0.18, 1.16)))
    # cúi chào rồi về
    fb = F(E(9)) + 16
    key_rot(HU, "chest", fb, (0, 0, 0)); key_rot(HU, "chest", fb + 10, (24, 0, 0)); key_rot(HU, "chest", fb + 24, (0, 0, 0))
    rp.place(HU, (0.06, 0.06, 0), 180, fb + 26)
    walk(HU, [(0.06, 0.06), (-0.45, -0.4), (-1.1, -0.95), (-1.15, -2.3)], fb + 28, fb + 84)
    door(fb + 60, False); door(fb + 70, True); ring(fb + 70); door(fb + 100, False)
    breathe(HU, 1, END, amp=1.4, period=3.6)

    # kim giây đồng hồ quả quýt bắt đầu chạy ở shot 10
    sp = O["Watch_sPivot"]
    sp.rotation_euler = (0, 0, 0)
    for k in range(0, int((TL["total"] - E(7))) + 2):
        f = F(E(7) + 0.6 + k)
        sp.rotation_euler[2] = -k / 60 * 2 * math.pi; sp.keyframe_insert("rotation_euler", index=2, frame=f)
    for fc in sp.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
    O["WatchGear"].rotation_euler = (0.25, 0, 0); O["WatchGear"].keyframe_insert("rotation_euler", frame=1)
    O["WatchGear"].rotation_euler = (0, 0, 0); O["WatchGear"].keyframe_insert("rotation_euler", frame=F(E(7)) - 4)

    # khẩu hình + chớp mắt
    who = {"TU": "TU", "LINH": "LINH", "HUY": "HUY"}
    for ln in LN:
        lipsync(who[ln["who"]], ln)
    for t in ("TU", "LINH", "HUY"):
        blinks(t, 1, END)
    return shots


def main():
    sc.frame_start, sc.frame_end = 1, END
    sc.render.fps = FPS
    shots = perform()
    out = os.path.join(ROOT, "blend", "film_anim.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("@@JSON@@" + json.dumps(dict(frames=END, shots=shots)))


if __name__ == "__main__":
    main()
