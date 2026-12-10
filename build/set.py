"""Bối cảnh: tiệm sửa đồng hồ (nội) và ngõ mưa (ngoại). Mọi thứ dựng bằng code, 1 unit = 1 m.

Mặt tiền tiệm ở y = -1.2 nhìn ra ngõ (-Y). Bàn thợ ở giữa tiệm, Ông Tư ngồi sau bàn, nhìn về phía cửa.
Tường sau (y = 2.4) treo 18 đồng hồ. Kim giây nhảy từng giây; con lắc của đồng hồ cây đung đưa.
Chạy: blender -b -P build/set.py  (cần blend/characters.blend). Ra file blend/film.blend.
"""
import math, os, random, sys
import bmesh, bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "build"))
from characters import mat, srgb, sphere, torus  # noqa: E402

FONT = r"C:\Users\Trinity\Workspace\Tools\raea\shorts-content-id\media\fonts\BeVietnamPro-ExtraBold.ttf"
FPS = 24
rnd = random.Random(7)


def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def box(name, c, center, size, m, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    ob.location = center
    me.materials.append(m)
    if bevel:
        bv = ob.modifiers.new("Bevel", "BEVEL"); bv.width = bevel; bv.segments = 2; bv.limit_method = "ANGLE"
    return ob


def cyl(name, c, center, r, depth, m, rot=(0, 0, 0), verts=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        if abs(p.normal.z) < 0.5: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    ob.location, ob.rotation_euler = center, rot
    me.materials.append(m)
    return ob


def emit(name, col, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL": nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = srgb(col); e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    return m


def text(name, c, body, size, loc, rot, m, extrude=0.004, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.size = size; cu.extrude = extrude
    cu.align_x = align; cu.align_y = "CENTER"
    if os.path.exists(FONT): cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    ob = bpy.data.objects.new(name, cu); c.objects.link(ob)
    ob.location, ob.rotation_euler = loc, rot
    cu.materials.append(m)
    return ob


# ── vật liệu ──────────────────────────────────────────────────────────────────────────────────────
M = {}
def build_mats():
    M.update(
        floor=mat("M_Floor", (0.42, 0.28, 0.19), 0.55), wall=mat("M_Wall", (0.78, 0.66, 0.48), 0.9),
        wall2=mat("M_WallLow", (0.36, 0.44, 0.38), 0.8), wood=mat("M_Wood", (0.50, 0.31, 0.18), 0.5),
        dark=mat("M_DarkWood", (0.24, 0.15, 0.10), 0.5), brass=mat("M_Brass", (0.85, 0.66, 0.30), 0.3),
        face=mat("M_ClockFace", (0.96, 0.92, 0.82), 0.6), ink=mat("M_Ink", (0.08, 0.07, 0.07), 0.5),
        red=mat("M_RedHand", (0.80, 0.16, 0.12), 0.4), steel=mat("M_Steel", (0.70, 0.72, 0.74), 0.25),
        lamp=mat("M_LampGreen", (0.15, 0.36, 0.30), 0.35), suit=mat("M_Suitcase", (0.62, 0.20, 0.16), 0.5),
        cloth=mat("M_Folded", (0.86, 0.82, 0.70), 0.9), ticket=mat("M_Ticket", (0.93, 0.88, 0.70), 0.8),
        street=mat("M_Street", (0.20, 0.20, 0.22), 0.7), facade=mat("M_Facade", (0.64, 0.56, 0.42), 0.9),
        shutter=mat("M_Shutter", (0.38, 0.42, 0.44), 0.6), frame=mat("M_Frame", (0.20, 0.30, 0.28), 0.5),
        mat_=mat("M_BenchMat", (0.22, 0.38, 0.30), 0.9),
    )
    M["glow"] = emit("M_Bulb", (1.0, 0.82, 0.55), 18.0)
    M["sign"] = emit("M_Sign", (1.0, 0.55, 0.30), 6.0)
    M["win"] = emit("M_FarWindow", (1.0, 0.75, 0.45), 2.2)
    M["winb"] = emit("M_FarWindowBlue", (0.45, 0.60, 0.85), 1.4)


# ── đồng hồ ───────────────────────────────────────────────────────────────────────────────────────
HANDS = []  # (object, kind, phase)


def clock(name, c, loc, r, frame_col, shape="round", normal=(0, -1, 0)):
    rot = Euler((math.pi / 2, 0, 0)) if normal == (0, -1, 0) else Euler((math.pi / 2, 0, math.pi / 2))
    fm = mat(f"M_ClockFrame_{name}", frame_col, 0.4)
    if shape == "round":
        body = cyl(f"{name}_Body", c, loc, r, 0.06, fm, rot)
    else:
        body = box(f"{name}_Body", c, loc, (r * 2, 0.06, r * 2.3), fm, bevel=0.01)
    fwd = Vector(normal)
    face = cyl(f"{name}_Face", c, Vector(loc) + fwd * 0.031, r * 0.84, 0.004, M["face"], rot)
    for i in range(12):
        a = i / 12 * 2 * math.pi
        p = Vector(loc) + fwd * 0.034 + Vector((math.sin(a) * r * 0.7, 0, math.cos(a) * r * 0.7))
        box(f"{name}_Tick{i}", c, p, (0.008 if i % 3 else 0.014, 0.003, 0.02 if i % 3 else 0.03), M["ink"])
    hands = []
    for kind, ln, w, m, dz in (("h", 0.45, 0.018, M["ink"], 0.036), ("m", 0.68, 0.012, M["ink"], 0.039), ("s", 0.78, 0.005, M["red"], 0.042)):
        piv = bpy.data.objects.new(f"{name}_{kind}Pivot", None); c.objects.link(piv)
        piv.location = Vector(loc) + fwd * dz
        piv.rotation_euler = (0, 0, 0)
        h = box(f"{name}_{kind}Hand", c, (0, 0, r * ln * 0.42), (w, 0.003, r * ln), m)
        h.parent = piv
        hands.append((piv, kind))
    pin = cyl(f"{name}_Pin", c, Vector(loc) + fwd * 0.045, 0.01, 0.01, M["brass"], rot)
    for piv, kind in hands:
        HANDS.append((piv, kind, rnd.random(), Vector(normal)))
    return body


def animate_clocks(total_frames):
    """Kim giây nhảy mỗi giây (nội suy CONSTANT); kim phút/giờ chỉnh giờ ~23:52."""
    for piv, kind, ph, n in HANDS:
        axis = 1  # quay quanh trục Y thế giới (mặt nhìn -Y); mặt nhìn +X thì quanh X
        if abs(n.x) > 0.5: axis = 0
        sgn = 1 if axis == 1 else -1
        if kind == "h":
            piv.rotation_euler[axis] = sgn * (23 + 52 / 60 + ph * 0.3) / 12 * 2 * math.pi
        elif kind == "m":
            piv.rotation_euler[axis] = sgn * (52 + ph * 4) / 60 * 2 * math.pi
        else:
            start = int(ph * 60)
            for sec in range(0, int(total_frames / FPS) + 2):
                piv.rotation_euler[axis] = sgn * (start + sec) / 60 * 2 * math.pi
                piv.keyframe_insert("rotation_euler", index=axis, frame=1 + sec * FPS + int(ph * 6))
            for fc in piv.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"


# ── nội thất ──────────────────────────────────────────────────────────────────────────────────────
def interior():
    c = coll("SET_Interior")
    box("Floor", c, (0, 0.6, -0.01), (4.8, 3.6, 0.02), M["floor"])
    for i in range(12):  # ván sàn
        box(f"Plank{i}", c, (-2.4 + 0.4 * i + 0.2, 0.6, 0.001), (0.006, 3.6, 0.002), M["dark"])
    box("WallBack", c, (0, 2.45, 1.4), (4.8, 0.1, 2.8), M["wall"])
    box("WallBackLow", c, (0, 2.39, 0.45), (4.8, 0.02, 0.9), M["wall2"])
    box("WallL", c, (-2.45, 0.6, 1.4), (0.1, 3.8, 2.8), M["wall"])
    box("WallR", c, (2.45, 0.6, 1.4), (0.1, 3.8, 2.8), M["wall"])
    box("Ceiling", c, (0, 0.6, 2.82), (5, 3.8, 0.04), M["wall"])
    box("Beam", c, (0, 0.6, 2.74), (5, 0.18, 0.12), M["dark"])
    # mặt tiền: cửa (x -1.6..-0.7) và cửa kính (x 0.2..2.2)
    fw = []
    fw.append(box("FrontA", c, (-2.0, -1.2, 1.4), (0.8, 0.1, 2.8), M["wall"]))
    fw.append(box("FrontB", c, (-0.25, -1.2, 1.4), (0.9, 0.1, 2.8), M["wall"]))
    fw.append(box("FrontC", c, (2.32, -1.2, 1.4), (0.26, 0.1, 2.8), M["wall"]))
    fw.append(box("FrontTop", c, (0, -1.2, 2.55), (4.8, 0.1, 0.5), M["wall"]))
    fw.append(box("FrontSill", c, (1.2, -1.2, 0.45), (2.0, 0.1, 0.9), M["wall2"]))
    for x in (0.2, 0.86, 1.53, 2.2):
        box(f"Mullion{x}", c, (x, -1.2, 1.6), (0.05, 0.08, 1.4), M["frame"])
    box("WinTop", c, (1.2, -1.2, 2.3), (2.05, 0.08, 0.05), M["frame"])
    box("WinBot", c, (1.2, -1.2, 0.92), (2.05, 0.14, 0.05), M["frame"])
    # cánh cửa có bản lề ở x = -1.6
    hinge = bpy.data.objects.new("DoorHinge", None); c.objects.link(hinge); hinge.location = (-1.6, -1.2, 0)
    door = box("Door", c, (0.45, 0, 1.05), (0.88, 0.05, 2.08), M["frame"], bevel=0.01); door.parent = hinge
    pane = box("DoorPane", c, (0.45, -0.03, 1.35), (0.6, 0.01, 0.9), mat("M_DoorGlass", (0.10, 0.14, 0.18), 0.05)); pane.parent = hinge
    knob = sphere("DoorKnob", c, (0.82, -0.06, 1.0), (0.03, 0.03, 0.03), M["brass"], 12, 6); knob.parent = hinge
    bell_arm = box("BellArm", c, (-0.75, -1.12, 2.16), (0.02, 0.16, 0.02), M["brass"])
    bellp = bpy.data.objects.new("BellPivot", None); c.objects.link(bellp); bellp.location = (-0.75, -1.05, 2.15)
    bell = cyl("Bell", c, (0, 0, -0.05), 0.04, 0.07, M["brass"], verts=24); bell.parent = bellp
    # tường đồng hồ
    cols = [(0.45, 0.28, 0.16), (0.20, 0.32, 0.30), (0.62, 0.20, 0.16), (0.85, 0.66, 0.30), (0.24, 0.15, 0.10), (0.30, 0.38, 0.55)]
    k = 0
    for row, z in enumerate((2.35, 1.88, 1.40)):
        for j in range(6):
            x = -1.75 + j * 0.7 + (0.18 if row % 2 else 0) + rnd.uniform(-0.05, 0.05)
            r = rnd.uniform(0.13, 0.22)
            clock(f"WC{k}", c, (x, 2.36, z + rnd.uniform(-0.05, 0.05)), r, cols[(k * 5) % 6], "round" if k % 4 else "square")
            k += 1
    # đồng hồ cây có con lắc
    gf = box("Grandfather", c, (-2.05, 2.15, 1.0), (0.5, 0.36, 2.0), M["dark"], bevel=0.02)
    clock("GF", c, (-2.05, 1.96, 1.72), 0.18, (0.85, 0.66, 0.30))
    pend = bpy.data.objects.new("PendulumPivot", None); c.objects.link(pend); pend.location = (-2.05, 1.95, 1.45)
    rod = box("PendRod", c, (0, 0, -0.3), (0.012, 0.01, 0.6), M["brass"]); rod.parent = pend
    bob = cyl("PendBob", c, (0, 0, -0.62), 0.07, 0.02, M["brass"], (math.pi / 2, 0, 0)); bob.parent = pend
    box("GFWindow", c, (-2.05, 1.965, 1.12), (0.3, 0.005, 0.7), mat("M_GFGlass", (0.06, 0.05, 0.05), 0.1))
    # kệ hai bên
    for side, x in (("L", -2.32), ("R", 2.32)):
        for z in (1.2, 1.65, 2.1):
            box(f"Shelf{side}{z}", c, (x, 0.7, z), (0.22, 1.6, 0.03), M["wood"])
            for t in range(5):
                y = 0.05 + t * 0.3 + rnd.uniform(-0.05, 0.05)
                if rnd.random() < 0.6:
                    clock(f"SC{side}{z}{t}", c, (x + (0.06 if side == "L" else -0.06), y, z + 0.11), rnd.uniform(0.06, 0.09),
                          cols[rnd.randrange(6)], "round" if rnd.random() < 0.7 else "square", normal=(1, 0, 0) if side == "L" else (-1, 0, 0))
                else:
                    box(f"Box{side}{z}{t}", c, (x, y, z + 0.06), (0.12, 0.16, 0.1), mat(f"M_Box{t}", cols[t % 6], 0.7), bevel=0.005)
    # bàn thợ
    box("BenchTop", c, (0, 0.72, 0.85), (1.8, 0.72, 0.05), M["wood"], bevel=0.008)
    box("BenchMat", c, (0, 0.62, 0.878), (0.9, 0.42, 0.006), M["mat_"])
    box("BenchFront", c, (0, 0.38, 0.58), (1.8, 0.04, 0.5), M["dark"])
    for x in (-0.86, 0.86):
        box(f"BenchSide{x}", c, (x, 0.72, 0.42), (0.06, 0.7, 0.84), M["dark"])
    for i, x in enumerate((-0.6, -0.2, 0.2, 0.6)):
        box(f"Drawer{i}", c, (x, 0.355, 0.72), (0.34, 0.02, 0.14), M["wood"], bevel=0.004)
        sphere(f"DrawerKnob{i}", c, (x, 0.34, 0.72), (0.012, 0.012, 0.012), M["brass"], 8, 4)
    # đèn bàn: đế, cột đứng, tay ngang, chao đèn úp xuống
    cyl("LampBase", c, (-0.62, 0.95, 0.89), 0.08, 0.025, M["lamp"])
    box("LampPole", c, (-0.62, 0.95, 1.07), (0.022, 0.022, 0.36), M["steel"])
    arm = box("LampArm", c, (-0.47, 0.86, 1.25), (0.36, 0.022, 0.022), M["steel"]); arm.rotation_euler = (0, 0, math.atan2(-0.2, 0.32))
    cyl("LampShade", c, (-0.32, 0.77, 1.21), 0.085, 0.11, M["lamp"])
    sphere("LampBulb", c, (-0.32, 0.77, 1.15), (0.032, 0.032, 0.032), M["glow"], 12, 6)
    # dụng cụ trên bàn
    for i in range(7):
        cyl(f"Screwdriver{i}", c, (0.48 + i * 0.035, 0.92, 0.905), 0.006, 0.16, mat(f"M_Tool{i}", cols[i % 6], 0.4), (0, math.pi / 2 - 0.05, math.pi / 2))
    tray = box("PartsTray", c, (0.45, 0.62, 0.885), (0.2, 0.14, 0.015), M["brass"])
    for i in range(14):
        sphere(f"Part{i}", c, (0.37 + rnd.random() * 0.16, 0.57 + rnd.random() * 0.1, 0.895), (0.007, 0.007, 0.003), M["brass"] if i % 2 else M["steel"], 8, 4)
    loupe = cyl("LoupeOnBench", c, (-0.25, 0.85, 0.9), 0.02, 0.03, M["ink"])
    # vé tàu
    tk = box("Ticket", c, (0.62, 0.52, 0.884), (0.15, 0.07, 0.002), M["ticket"]); tk.rotation_euler = (0, 0, 0.25)
    tt = text("TicketText", c, "HÀ NỘI → SÀI GÒN  06:00", 0.011, (0.62, 0.52, 0.886), (0, 0, 0.25), M["ink"], extrude=0)
    tt.parent = tk; tt.location = (0, 0, 0.0015); tt.rotation_euler = (0, 0, 0)
    tk_red = box("TicketStripe", c, (0, 0.025, 0.0012), (0.15, 0.012, 0.0005), M["red"]); tk_red.parent = tk
    # ghế đẩu
    for name, loc in (("StoolTu", (0, 1.18, 0)), ("StoolLinh", (1.25, 1.55, 0))):
        st = bpy.data.objects.new(name, None); c.objects.link(st); st.location = loc
        seat = cyl(f"{name}Seat", c, (0, 0, 0.5), 0.17, 0.04, M["wood"]); seat.parent = st
        for i in range(3):
            a = i / 3 * 2 * math.pi
            leg = box(f"{name}Leg{i}", c, (math.cos(a) * 0.11, math.sin(a) * 0.11, 0.24), (0.025, 0.025, 0.48), M["dark"]); leg.parent = st
    # bàn phụ + vali
    box("SideTable", c, (1.75, 1.85, 0.36), (0.9, 0.6, 0.72), M["dark"], bevel=0.01)
    vali = bpy.data.objects.new("Suitcase", None); c.objects.link(vali); vali.location = (1.7, 1.75, 0.72)
    sb = box("SuitBody", c, (0, 0, 0.09), (0.62, 0.42, 0.18), M["suit"], bevel=0.015); sb.parent = vali
    lidp = bpy.data.objects.new("SuitLidPivot", None); c.objects.link(lidp); lidp.parent = vali; lidp.location = (0, 0.21, 0.18)
    lid = box("SuitLid", c, (0, -0.21, 0.03), (0.62, 0.42, 0.06), M["suit"], bevel=0.015); lid.parent = lidp
    lidp.rotation_euler = (-1.9, 0, 0)
    for i in range(3):
        f = box(f"Folded{i}", c, (rnd.uniform(-0.1, 0.1), rnd.uniform(-0.05, 0.05), 0.2 + i * 0.03), (0.4, 0.28, 0.03), mat(f"M_Fold{i}", [(0.86, 0.82, 0.7), (0.33, 0.42, 0.3), (0.6, 0.3, 0.3)][i], 0.9), bevel=0.01)
        f.parent = vali
    # đèn trần
    cord = box("Cord", c, (0, 0.5, 2.45), (0.008, 0.008, 0.7), M["ink"])
    shade2 = cyl("CeilShade", c, (0, 0.5, 2.08), 0.2, 0.1, M["lamp"], verts=32)
    sphere("CeilBulb", c, (0, 0.5, 2.0), (0.05, 0.05, 0.05), M["glow"], 12, 6)
    return c


# ── đồng hồ quả quýt (đạo cụ chính) ─────────────────────────────────────────────────────────────
def pocket_watch():
    c = coll("PROP_Watch")
    root = bpy.data.objects.new("Watch", None); c.objects.link(root)
    root.location = (0.06, 0.64, 0.885)
    case = cyl("WatchCase", c, (0, 0, 0.008), 0.032, 0.014, M["brass"]); case.parent = root
    face = cyl("WatchFace", c, (0, 0, 0.0155), 0.027, 0.002, M["face"]); face.parent = root
    for i in range(12):
        a = i / 12 * 2 * math.pi
        t = box(f"WatchTick{i}", c, (math.sin(a) * 0.022, math.cos(a) * 0.022, 0.017), (0.002, 0.004, 0.0008), M["ink"]); t.parent = root
    for kind, ln, w, m in (("h", 0.012, 0.0022, M["ink"]), ("m", 0.018, 0.0016, M["ink"]), ("s", 0.02, 0.0008, M["red"])):
        piv = bpy.data.objects.new(f"Watch_{kind}Pivot", None); c.objects.link(piv); piv.parent = root; piv.location = (0, 0, 0.0175 + {"h": 0, "m": 0.0006, "s": 0.0012}[kind])
        h = box(f"Watch_{kind}Hand", c, (0, ln * 0.4, 0), (w, ln, 0.0006), m); h.parent = piv
    lidp = bpy.data.objects.new("WatchLidPivot", None); c.objects.link(lidp); lidp.parent = root; lidp.location = (0, 0.032, 0.016)
    lid = cyl("WatchLid", c, (0, -0.032, 0.002), 0.032, 0.004, M["brass"]); lid.parent = lidp
    crown = cyl("WatchCrown", c, (0, -0.037, 0.008), 0.006, 0.01, M["brass"], (math.pi / 2, 0, 0)); crown.parent = root
    ring = torus("WatchRing", c, (0, -0.046, 0.008), 0.007, 0.0015, M["brass"], (0, math.pi / 2, 0)); ring.parent = root
    # bánh răng lộ ra khi mở nắp (một bánh răng nhỏ bị lệch)
    gear = cyl("WatchGear", c, (0.008, -0.006, 0.019), 0.007, 0.0015, M["brass"], verts=12); gear.parent = root
    # nhíp: hai bản, gắn vào tay sau ở anim.py
    tw = bpy.data.objects.new("Tweezers", None); c.objects.link(tw)
    for x in (1, -1):
        p = box(f"TweezerBlade{x}", c, (0.003 * x, 0, 0.05), (0.003, 0.002, 0.11), M["steel"]); p.parent = tw
        p.rotation_euler = (0, 0.03 * x, 0)
    tw.location = (0.25, 0.75, 0.885); tw.rotation_euler = (math.pi / 2, 0, 0.5)
    return c


# ── ngoại cảnh: ngõ mưa ───────────────────────────────────────────────────────────────────────────
def exterior():
    c = coll("SET_Exterior")
    box("Street", c, (0, -6, -0.02), (16, 10, 0.04), M["street"])
    box("Kerb", c, (0, -1.45, 0.04), (16, 0.5, 0.08), mat("M_Kerb", (0.45, 0.44, 0.42), 0.8))
    # mặt tiền tiệm nhìn từ ngoài (vỏ ngoài của tường trước)
    box("FacadeL", c, (-4.2, -1.27, 2.2), (3.6, 0.05, 4.4), M["facade"])
    box("FacadeR", c, (4.2, -1.27, 2.2), (3.6, 0.05, 4.4), mat("M_Facade2", (0.48, 0.55, 0.52), 0.9))
    box("FacadeUp", c, (0, -1.27, 3.6), (4.8, 0.05, 1.6), M["facade"])
    box("Awning", c, (0.3, -1.6, 2.95), (3.4, 0.7, 0.04), mat("M_Awning", (0.62, 0.20, 0.16), 0.7)).rotation_euler = (-0.25, 0, 0)
    # biển hiệu
    box("SignBoard", c, (0.6, -1.33, 3.35), (2.6, 0.06, 0.48), M["dark"], bevel=0.01)
    text("SignText", c, "SỬA ĐỒNG HỒ", 0.28, (0.6, -1.37, 3.35), (math.pi / 2, 0, 0), M["sign"], extrude=0.01)
    # nhà bên kia ngõ
    for i, x in enumerate((-5, -1.5, 2.2, 5.6)):
        h = 5 + (i % 2) * 1.5
        box(f"Opp{i}", c, (x, -8.2, h / 2), (3.4, 0.6, h), mat(f"M_Opp{i}", [(0.42, 0.40, 0.36), (0.36, 0.42, 0.40), (0.48, 0.40, 0.33), (0.34, 0.36, 0.42)][i], 0.9))
        for fl in range(2):
            for wx in (-0.8, 0.8):
                lit = rnd.random() < 0.55
                box(f"OppWin{i}{fl}{wx}", c, (x + wx, -7.88, 1.6 + fl * 1.8), (0.7, 0.02, 0.9), (M["win"] if rnd.random() < 0.6 else M["winb"]) if lit else M["shutter"])
    # dây điện & cột đèn
    pole = cyl("LampPole", c, (-3.2, -2.1, 1.8), 0.05, 3.6, M["ink"])
    head = box("StreetLampHead", c, (-2.9, -2.1, 3.55), (0.5, 0.18, 0.08), M["ink"])
    sphere("StreetBulb", c, (-2.75, -2.1, 3.48), (0.07, 0.07, 0.04), emit("M_Sodium", (1.0, 0.6, 0.3), 30), 12, 6)
    for i in range(3):
        w = box(f"Wire{i}", c, (0, -4 - i * 1.3, 4.6 - i * 0.2), (16, 0.01, 0.01), M["ink"]); w.rotation_euler = (0, 0.02 * (i - 1), 0)
    # xe máy dựng dưới mái hiên
    bike = bpy.data.objects.new("Scooter", None); c.objects.link(bike); bike.location = (-2.2, -2.3, 0)
    for y in (0.45, -0.45):
        t = torus(f"ScooterWheel{y}", c, (0, y, 0.22), 0.18, 0.06, M["ink"], (0, math.pi / 2, 0)); t.parent = bike
    bd = box("ScooterBody", c, (0, 0.05, 0.5), (0.3, 0.9, 0.35), mat("M_Scooter", (0.25, 0.45, 0.62), 0.3), bevel=0.05); bd.parent = bike
    st = box("ScooterSeat", c, (0, 0.15, 0.72), (0.28, 0.5, 0.08), M["ink"], bevel=0.03); st.parent = bike
    hb = box("ScooterBar", c, (0, -0.45, 0.95), (0.55, 0.04, 0.04), M["steel"]); hb.parent = bike
    bike.rotation_euler = (0, 0, 0.3)
    return c


def lights():
    c = coll("LIGHTS")
    def L(name, kind, loc, energy, col, rot=(0, 0, 0), size=None, spot=None, shadow=True):
        ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col
        if size is not None:
            if kind == "AREA": ld.size = size
            else: ld.shadow_soft_size = size
        if spot: ld.spot_size, ld.spot_blend = spot
        ld.use_shadow = shadow
        ob = bpy.data.objects.new(name, ld); c.objects.link(ob); ob.location, ob.rotation_euler = loc, rot
        return ob
    L("L_BenchLamp", "SPOT", (-0.32, 0.77, 1.14), 140, (1.0, 0.78, 0.52), (0, 0, 0), 0.04, (math.radians(80), 0.45))
    L("L_Ceiling", "POINT", (0, 0.5, 1.95), 220, (1.0, 0.80, 0.58), size=0.1)
    L("L_WindowCool", "AREA", (1.2, -1.6, 1.6), 260, (0.55, 0.68, 1.0), (math.radians(90), 0, 0), 2.0)
    L("L_BackFill", "AREA", (0, 1.9, 2.6), 90, (1.0, 0.72, 0.48), (0, 0, 0), 3.0, shadow=False)
    L("L_StreetSodium", "POINT", (-2.75, -2.1, 3.4), 900, (1.0, 0.58, 0.30), size=0.15)
    L("L_SignGlow", "AREA", (0.6, -1.7, 3.2), 120, (1.0, 0.55, 0.30), (math.radians(-60), 0, 0), 2.4, shadow=False)
    L("L_ShopSpill", "AREA", (1.2, -1.9, 1.5), 200, (1.0, 0.75, 0.48), (math.radians(-90), 0, 0), 2.0)
    L("L_Moon", "SUN", (0, 0, 10), 0.25, (0.55, 0.65, 1.0), (math.radians(40), 0, math.radians(200)))


def place_characters():
    """Ghép 3 nhân vật từ characters.blend vào cảnh."""
    path = os.path.join(ROOT, "blend", "characters.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [n for n in src.collections if n.startswith("CH_")]
    for c in dst.collections:
        bpy.context.scene.collection.children.link(c)
    pos = {"TU": ((0, 1.12, 0), 0), "LINH": ((1.55, 1.25, 0), math.pi), "HUY": ((-1.15, -2.2, 0), math.pi)}
    for t, (loc, rz) in pos.items():
        rig = bpy.data.objects[f"RIG_{t}"]
        rig.location, rig.rotation_euler = loc, (0, 0, rz)
    return [c.name for c in dst.collections]


def main(total_frames=2230):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, total_frames
    sc.unit_settings.system = "METRIC"
    build_mats()
    interior(); pocket_watch(); exterior(); lights()
    animate_clocks(total_frames)
    pend = bpy.data.objects["PendulumPivot"]
    for f in range(1, total_frames + 1, FPS):  # con lắc 1 s mỗi nhịp
        pend.rotation_euler[1] = 0.12 if (f // FPS) % 2 else -0.12
        pend.keyframe_insert("rotation_euler", index=1, frame=f)
    chars = place_characters()
    os.makedirs(os.path.join(ROOT, "blend"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "film.blend"))
    print("@@JSON@@" + str(dict(objects=len(bpy.data.objects), clocks=len([h for h in HANDS if h[1] == 's']), chars=chars)))


if __name__ == "__main__":
    import json
    tl = json.load(open(os.path.join(ROOT, "timeline.json"), encoding="utf-8"))
    main(int(math.ceil(tl["total"] * FPS)) + 1)
