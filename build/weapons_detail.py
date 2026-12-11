"""Vũ khí chi tiết dựng bằng code: thay mesh hộp của Katana (Linh) và Spear (Vi), giữ nguyên trục cục bộ
(chuôi ở gốc, lưỡi dọc +Z) nên mọi chuyển động/khung hình cũ không đổi.

Dùng trong lookdev:  import weapons_detail as wd; wd.apply()
Xem thử riêng:       blender -b --factory-startup --python build/weapons_detail.py -- test
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- vật liệu
def _mat(name, base, metal=0.0, rough=0.5, coat=0.0, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*base, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Sheen Weight"].default_value = sheen
    m.diffuse_color = (*base, 1)
    return m, p


def _link(m, a, b):
    m.node_tree.links.new(a, b)


def materials():
    M = {}
    # lưỡi thép: thuộc tính "edge" (1 ở mép lưỡi) + nhiễu -> đường hamon trắng mờ, nhám hơn
    m, p = _mat("wd_blade", (0.80, 0.82, 0.86), metal=1.0, rough=0.22)
    nt = m.node_tree; N = nt.nodes
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "edge"
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60; nz.inputs["Detail"].default_value = 3
    tc = N.new("ShaderNodeTexCoord"); _link(m, tc.outputs["Object"], nz.inputs["Vector"])
    add = N.new("ShaderNodeMath"); add.operation = "ADD"
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.35
    _link(m, nz.outputs["Fac"], mul.inputs[0]); _link(m, at.outputs["Fac"], add.inputs[0]); _link(m, mul.outputs[0], add.inputs[1])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.62; ramp.color_ramp.elements[1].position = 0.72
    _link(m, add.outputs[0], ramp.inputs["Fac"])
    mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"
    mc.inputs["A"].default_value = (0.80, 0.82, 0.86, 1); mc.inputs["B"].default_value = (0.97, 0.97, 0.98, 1)
    _link(m, ramp.outputs["Color"], mc.inputs["Factor"]); _link(m, mc.outputs["Result"], p.inputs["Base Color"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.22; mr.inputs["To Max"].default_value = 0.34
    _link(m, ramp.outputs["Color"], mr.inputs["Value"]); _link(m, mr.outputs["Result"], p.inputs["Roughness"])
    M["blade"] = m
    # dây quấn chuôi (ito): ô trám đen trên nền da cá đuối trắng ngà
    m, p = _mat("wd_ito", (0.02, 0.02, 0.025), rough=0.75, sheen=0.4)
    N = m.node_tree.nodes
    tc = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); _link(m, tc.outputs["Object"], sx.inputs[0])
    ang = N.new("ShaderNodeMath"); ang.operation = "ARCTAN2"; _link(m, sx.outputs["X"], ang.inputs[0]); _link(m, sx.outputs["Y"], ang.inputs[1])
    ca = N.new("ShaderNodeCombineXYZ")
    s1 = N.new("ShaderNodeMath"); s1.operation = "MULTIPLY"; s1.inputs[1].default_value = 1 / math.pi * 2   # 4 ô quanh chu vi
    _link(m, ang.outputs[0], s1.inputs[0]); _link(m, s1.outputs[0], ca.inputs["X"])
    s2 = N.new("ShaderNodeMath"); s2.operation = "MULTIPLY"; s2.inputs[1].default_value = 1 / 0.032       # 1 ô / 3.2 cm
    _link(m, sx.outputs["Z"], s2.inputs[0]); _link(m, s2.outputs[0], ca.inputs["Y"])
    # xoay 45 độ: u+v, u-v -> lưới trám
    u = N.new("ShaderNodeMath"); u.operation = "ADD"; v = N.new("ShaderNodeMath"); v.operation = "SUBTRACT"
    for o in (u, v): _link(m, s1.outputs[0], o.inputs[0]); _link(m, s2.outputs[0], o.inputs[1])
    fu = N.new("ShaderNodeMath"); fu.operation = "PINGPONG"; fu.inputs[1].default_value = 0.5
    fv = N.new("ShaderNodeMath"); fv.operation = "PINGPONG"; fv.inputs[1].default_value = 0.5
    _link(m, u.outputs[0], fu.inputs[0]); _link(m, v.outputs[0], fv.inputs[0])
    mn = N.new("ShaderNodeMath"); mn.operation = "MINIMUM"; _link(m, fu.outputs[0], mn.inputs[0]); _link(m, fv.outputs[0], mn.inputs[1])
    st = N.new("ShaderNodeMath"); st.operation = "GREATER_THAN"; st.inputs[1].default_value = 0.16
    _link(m, mn.outputs[0], st.inputs[0])
    mc = N.new("ShaderNodeMix"); mc.data_type = "RGBA"
    mc.inputs["A"].default_value = (0.86, 0.83, 0.74, 1); mc.inputs["B"].default_value = (0.03, 0.03, 0.04, 1)
    _link(m, st.outputs[0], mc.inputs["Factor"]); _link(m, mc.outputs["Result"], p.inputs["Base Color"])
    M["ito"] = m
    M["iron"] = _mat("wd_iron", (0.06, 0.055, 0.05), metal=1.0, rough=0.45)[0]
    M["brass"] = _mat("wd_brass", (0.85, 0.62, 0.30), metal=1.0, rough=0.25)[0]
    M["lacquer"] = _mat("wd_lacquer", (0.42, 0.03, 0.04), rough=0.35, coat=0.8)[0]
    M["cord"] = _mat("wd_cord", (0.025, 0.02, 0.02), rough=0.8, sheen=0.3)[0]
    M["tassel"] = _mat("wd_tassel", (0.45, 0.01, 0.015), rough=0.85, sheen=0.8)[0]
    M["steel"] = _mat("wd_steel", (0.55, 0.57, 0.60), metal=1.0, rough=0.3)[0]
    return M


# ---------------------------------------------------------------- hình học
class Builder:
    def __init__(self):
        self.v, self.f, self.mi, self.sm, self.edge = [], [], [], [], []

    def loft(self, rings, mi, smooth=True, cap0=True, cap1=True, edge=None):
        """rings: danh sách vòng điểm (cùng số điểm). Vòng 1 điểm = mũi nhọn."""
        base = len(self.v); idx = []
        for r in rings:
            idx.append(list(range(len(self.v), len(self.v) + len(r))))
            self.v += [tuple(p) for p in r]
            self.edge += (edge or [0.0] * len(r)) if len(r) > 1 else [1.0 if edge else 0.0]
        for a, b in zip(idx, idx[1:]):
            n = len(a)
            if len(b) == 1:
                for i in range(n): self._face([a[i], a[(i + 1) % n], b[0]], mi, smooth)
            elif n == 1:
                for i in range(len(b)): self._face([a[0], b[(i + 1) % len(b)], b[i]], mi, smooth)
            else:
                for i in range(n): self._face([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]], mi, smooth)
        if cap0 and len(idx[0]) > 2: self._face(list(reversed(idx[0])), mi, smooth)
        if cap1 and len(idx[-1]) > 2: self._face(idx[-1], mi, smooth)
        return base

    def _face(self, f, mi, smooth):
        self.f.append(f); self.mi.append(mi); self.sm.append(smooth)

    def mesh(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f); me.update()
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth", self.sm)
        at = me.attributes.new("edge", "FLOAT", "POINT"); at.data.foreach_set("value", self.edge)
        me.update()
        return me


def ring(z, rx, ry=None, n=16, cx=0.0, cy=0.0, rot=0.0):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(rot + 2 * math.pi * i / n), cy + ry * math.sin(rot + 2 * math.pi * i / n), z) for i in range(n)]


def katana(M):
    """Trục cục bộ như hộp previz: chuôi z -0.125..0.125, chắn ở 0.13, lưỡi tới 0.94. Lưỡi bén về +Y."""
    B = Builder(); mats = [M["blade"], M["ito"], M["iron"], M["brass"]]
    # chuôi: oval hơi thắt giữa
    rings = []
    for k in range(13):
        t = k / 12; z = -0.12 + 0.232 * t
        s = 1 - 0.07 * math.sin(math.pi * t)
        rings.append(ring(z, 0.0135 * s, 0.0165 * s, 20))
    B.loft(rings, 1, cap0=False, cap1=False)
    B.loft([ring(-0.12, 0.0142, 0.0172, 20), ring(-0.132, 0.0138, 0.0168, 20), ring(-0.136, 0.010, 0.012, 20)], 2, cap0=False)  # kashira
    B.loft([ring(0.112, 0.0142, 0.0172, 20), ring(0.125, 0.0145, 0.0176, 20)], 2)                                              # fuchi
    B.loft([ring(0.125, 0.036, 0.041, 32), ring(0.133, 0.036, 0.041, 32)], 2, smooth=False)                                  # tsuba
    B.loft([ring(0.133, 0.0058, 0.0185, 8, cy=0.0005), ring(0.163, 0.0052, 0.0178, 8, cy=0.0005)], 3, smooth=False)         # habaki
    # lưỡi: thiết diện 5 điểm (mép, hai sống shinogi, hai sống lưng), cong ngược về -Y
    z0, z1, N = 0.133, 0.94, 56
    rings, edges = [], []
    for k in range(N + 1):
        t = k / N; z = z0 + (z1 - z0) * t
        yb = -0.016 - 0.024 * t * t                     # sống lưng (sori)
        w = 0.032 - 0.006 * t; th = 0.0075 - 0.0025 * t
        if t > 0.9:                                     # kissaki: mép cong lên gặp sống
            q = (t - 0.9) / 0.1; w *= math.sqrt(max(0.0, 1 - q * q)); th *= (1 - 0.6 * q)
        if k == N:
            rings.append([(0.0, yb + 0.002, z)]); continue
        ys = yb + 0.36 * w
        rings.append([(0.0, yb + w, z), (th / 2, ys, z), (th * 0.3, yb, z), (-th * 0.3, yb, z), (-th / 2, ys, z)])
    B.loft(rings, 0, smooth=False, cap0=True, edge=[1.0, 0.0, 0.0, 0.0, 0.0])
    return B.mesh("Katana_detail", mats)


def spear(M):
    """Trục cục bộ như hộp previz: cán z -0.7..1.4, mũi 1.395..1.745 (rộng theo Y)."""
    B = Builder(); mats = [M["lacquer"], M["steel"], M["cord"], M["tassel"], M["brass"], M["blade"]]
    zs = [-0.70 + 2.1 * k / 20 for k in range(21)]
    B.loft([ring(z, 0.0175 - 0.0025 * (z + 0.7) / 2.1, n=16) for z in zs], 0, cap0=False, cap1=False)
    B.loft([ring(-0.71, 0.012, n=16), ring(-0.70, 0.019, n=16), ring(-0.62, 0.0185, n=16), ring(-0.615, 0.0175, n=16)], 1)  # đầu bịt
    for a, b in ((0.02, 0.12), (0.55, 0.60), (1.18, 1.24)):                                                               # quấn dây
        r = 0.0175 - 0.0025 * (a + 0.7) / 2.1 + 0.0012
        B.loft([ring(z, r, n=16) for z in (a, (a + b) / 2, b)], 2)
    B.loft([ring(1.335, 0.0165, n=16), ring(1.34, 0.0175, n=16), ring(1.40, 0.0165, n=16)], 4)                          # đai đồng
    B.loft([ring(1.40, 0.0165, n=8), ring(1.47, 0.0115, n=8), ring(1.475, 0.014, n=8), ring(1.485, 0.010, n=8)], 1, smooth=False)  # họng
    # lưỡi hình lá, thiết diện thoi (mép ±Y, gân ±X)
    z0, z1, N = 1.485, 1.78, 40
    rings = []
    for k in range(N + 1):
        t = k / N; z = z0 + (z1 - z0) * t
        h = 0.034 * (t / 0.3) ** 0.55 if t < 0.3 else 0.034 * (1 - ((t - 0.3) / 0.7) ** 1.7)
        h = max(h, 0.008 * (1 - t)); th = 0.010 * (1 - t) + 0.0015
        rings.append([(0.0, 0.0, z)] if k == N else [(0.0, h, z), (th / 2, 0.0, z), (0.0, -h, z), (-th / 2, 0.0, z)])
    B.loft(rings, 5, smooth=False, edge=[1.0, 0.0, 1.0, 0.0])
    # tua đỏ: 30 dải buông xuống, toả ra
    for i in range(44):
        a = 2 * math.pi * i / 44 + 0.13 * math.sin(i * 7.1)
        L = 0.17 + 0.05 * ((i * 37) % 11) / 11
        pts = []
        for k in range(6):
            s = k / 5; r = 0.018 + 0.022 * s ** 0.7; z = 1.405 - L * s - 0.02 * s * s
            pts.append((r * math.cos(a), r * math.sin(a), z))
        side = Vector((-math.sin(a), math.cos(a), 0)) * 0.006
        rings = [[tuple(Vector(p) - side * (1 - 0.6 * k / 5)), tuple(Vector(p) + side * (1 - 0.6 * k / 5))] for k, p in enumerate(pts)]
        base = len(B.v)
        for r in rings: B.v += r; B.edge += [0.0, 0.0]
        for k in range(5):
            B._face([base + 2 * k, base + 2 * k + 1, base + 2 * k + 3, base + 2 * k + 2], 3, True)
    B.loft([ring(1.395, 0.020, n=16), ring(1.41, 0.020, n=16)], 4)                                                       # vòng buộc tua
    return B.mesh("Spear_detail", mats)


def apply():
    """Thay mesh trong cảnh phim (giữ object, cha-xương, chuyển động)."""
    M = materials()
    for name, fn in (("Katana", katana), ("Spear", spear)):
        o = bpy.data.objects.get(name)
        if o is None: continue
        old = o.data; o.data = fn(M)
        if old.users == 0: bpy.data.meshes.remove(old)
    for name in ("Chain", "Hook"):
        o = bpy.data.objects.get(name)
        if o: o.data.materials.clear(); o.data.materials.append(M["steel"])
    print("@@WEAPONS detail applied")


# ---------------------------------------------------------------- xem thử riêng
def _test():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; M = materials()
    k = bpy.data.objects.new("Katana", katana(M)); s = bpy.data.objects.new("Spear", spear(M))
    for o in (k, s): sc.collection.objects.link(o)
    from mathutils import Matrix
    R = Matrix(((0, 0, 1), (-1, 0, 0), (0, -1, 0))).to_euler()   # cục bộ: Z->+X, X->-Y (mặt phẳng lưỡi nhìn camera), Y->-Z
    for o, loc in ((k, (-0.40, 0, 0.18)), (s, (-1.0, 0, -0.06))): o.rotation_euler = R; o.location = loc
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.25, 0.28, 0.33, 1); bg.inputs[1].default_value = 1.0
    for loc, e, sz, col in (((0.3, -1.2, 1.4), 120, 1.5, (1, 0.9, 0.8)), ((-0.8, 1.0, 0.8), 60, 2.0, (0.7, 0.8, 1)),
                            ((0.4, 0.3, 2.0), 80, 0.6, (1, 1, 1))):
        L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = e; L.data.size = sz; L.data.color = col
        L.location = loc; L.rotation_euler = (Vector((0.3, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(L)
    out = os.path.join(ROOT, "review", "weapons_detail")
    os.makedirs(out, exist_ok=True)
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 32
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.view_settings.view_transform = "AgX"
    shots = {"all": ((-0.45, -2.6, 0.45), (-0.45, 0, 0.05), 40),
             "katana": ((0.07, -1.3, 0.30), (0.07, 0.0, 0.18), 50),
             "spear": ((0.55, -0.55, 0.05), (0.55, 0.0, -0.06), 50)}
    for name, (loc, tgt, lens) in shots.items():
        cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(cam)
        cam.location = loc; cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam; sc.render.filepath = os.path.join(out, name + ".png")
        bpy.ops.render.render(write_still=True); print("@@SHOT", name)


if "test" in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else False:
    _test()
