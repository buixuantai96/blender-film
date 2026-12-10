"""FINAL cảnh cánh đồng (cinematic ~45 s): cảnh anime_field + 3 đồ vật AI + Linh (VRoid) đi/dừng/ngồi, 9 góc máy.
Dựa trên build/anime_field.py (địa hình, cỏ cây, lá bay) và build/previz_field.py (kịch bản, vị trí đồ vật).
usage: blender -b --factory-startup -P build/final_field.py [-- test 1 200 ... | render]
Cảnh gốc:
  - cây/cỏ/hoa/đá: Quaternius Stylized Nature MegaKit (CC0)
  - trời mây: Poly Haven kloofendal_48d_partly_cloudy_puresky (CC0)
Địa hình + đường đất + rải thực vật bằng Geometry Nodes (mask theo khoảng cách tới đường).
Ra: blend/anime_field.blend + review/field/*.png
usage: blender -b -P build/anime_field.py [-- render]
"""
import bpy, bmesh, glob, math, os, random, sys
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
QN = os.path.join(ROOT, "assets", "quaternius", "nature", "glTF")
HDRI = os.path.join(ROOT, "assets", "polyhaven", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")
OUT = os.path.join(ROOT, "review", "final")

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
random.seed(7)

# ---------------------------------------------------------------- địa hình
PATH = [(0, -70), (0.5, -50), (-2.5, -34), (0.5, -18), (4, -4), (5.5, 10), (6.5, 22), (7, 30)]
HERO = Vector((8.5, 34, 0))
SIZE, RES = 220, 330


BRANCH = [(4, -4), (14, -1), (26, -3), (42, -1)]          # nhánh rẽ phải ở chỗ biển chỉ đường


def path_dist(xy):
    return np.minimum(_pd(xy, PATH), _pd(xy, BRANCH))


def _pd(xy, poly):
    """khoảng cách (N,2) điểm -> đường gấp khúc"""
    best = np.full(len(xy), 1e9)
    for a, b in zip(poly[:-1], poly[1:]):
        a, b = np.array(a, float), np.array(b, float)
        ab = b - a
        t = np.clip(((xy - a) @ ab) / (ab @ ab), 0, 1)
        best = np.minimum(best, np.linalg.norm(xy - (a + t[:, None] * ab), axis=1))
    return best


def height(x, y, pd):
    h = 2.2 * noise.fractal(Vector((x / 45, y / 45, 0.3)), 0.6, 2.0, 4)
    h += 7.0 * math.exp(-((x - HERO.x) ** 2 + (y - HERO.y) ** 2) / 420)       # đồi có cây lớn
    r = max(0.0, math.hypot(x, y - 10) - 60)
    h += 0.0035 * r * r + 3 * noise.fractal(Vector((x / 25, y / 25, 4.1)), 0.5, 2.0, 3) * min(1, r / 30)  # đồi xa
    h -= 0.35 * math.exp(-(pd / 1.6) ** 2)                                    # đường hơi lõm
    return h


bpy.ops.mesh.primitive_grid_add(x_subdivisions=RES, y_subdivisions=RES, size=SIZE, location=(0, 10, 0))
T = bpy.context.object; T.name = "Terrain"
me = T.data
co = np.array([v.co[:] for v in me.vertices])
co[:, 1] += 10
pd = path_dist(co[:, :2])
for v, (x, y, _), d in zip(me.vertices, co, pd):
    v.co = (x, y - 10, height(x, y, d))
T.location = (0, 10, 0)
bpy.ops.object.transform_apply(location=True)
bpy.ops.object.shade_smooth()

cam0 = np.array([0.0, -62.0])
dc = np.linalg.norm(co[:, :2] - cam0, axis=1)
nz = np.array([noise.noise(Vector((x / 9, y / 9, 1.7))) for x, y, _ in co])


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


masks = {
    "w_path": 1 - smooth(1.0, 1.9, pd),
    "w_grass": smooth(1.3, 2.4, pd) * (1 - smooth(70, 110, dc)),
    "w_grass_far": smooth(1.3, 2.4, pd) * smooth(60, 80, dc),
    "w_flower": smooth(1.6, 3.0, pd) * smooth(0.0, 0.3, nz) * (1 - smooth(60, 90, dc)),
    "w_bush": smooth(2.5, 4.0, pd) * (1 - smooth(9, 14, pd)) * smooth(0.0, 0.3, -nz),
    "w_tree": smooth(14, 22, pd) * smooth(0.05, 0.3, -nz) * smooth(-58, -40, co[:, 1]),
    "w_edge": smooth(1.0, 1.6, pd) * (1 - smooth(1.6, 2.6, pd)),
}
for name, w in masks.items():
    a = me.attributes.new(name, "FLOAT", "POINT")
    a.data.foreach_set("value", w.astype(np.float32))
col = me.color_attributes.new("path", "FLOAT_COLOR", "POINT")
col.data.foreach_set("color", np.repeat(masks["w_path"], 4).astype(np.float32))


def ground_mat():
    m = bpy.data.materials.new("M_Ground"); nt = m.node_tree; N = nt.nodes; L = nt.links
    bs = N["Principled BSDF"]; bs.inputs["Roughness"].default_value = 0.95
    tc = N.new("ShaderNodeTexCoord")
    nzn = N.new("ShaderNodeTexNoise"); nzn.inputs["Scale"].default_value = 0.08; nzn.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], nzn.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.08, 0.30, 0.04, 1)
    ramp.color_ramp.elements[1].color = (0.25, 0.55, 0.06, 1)
    L.new(nzn.outputs["Fac"], ramp.inputs["Fac"])
    dirt = N.new("ShaderNodeTexNoise"); dirt.inputs["Scale"].default_value = 3.0
    L.new(tc.outputs["Object"], dirt.inputs["Vector"])
    dr = N.new("ShaderNodeValToRGB")
    dr.color_ramp.elements[0].color = (0.30, 0.19, 0.10, 1)
    dr.color_ramp.elements[1].color = (0.46, 0.33, 0.19, 1)
    L.new(dirt.outputs["Fac"], dr.inputs["Fac"])
    attr = N.new("ShaderNodeAttribute"); attr.attribute_name = "path"
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    L.new(attr.outputs["Fac"], mix.inputs["Factor"])
    L.new(ramp.outputs["Color"], mix.inputs[6]); L.new(dr.outputs["Color"], mix.inputs[7])
    L.new(mix.outputs[2], bs.inputs["Base Color"])
    return m


T.data.materials.append(ground_mat())

# ---------------------------------------------------------------- asset Quaternius
LIB = bpy.data.collections.new("LIB_Quaternius"); sc.collection.children.link(LIB)


def load(names):
    """import các gltf vào collection riêng (ẩn), trả về collection"""
    c = bpy.data.collections.new("Q_" + names[0].split("_")[0]); LIB.children.link(c)
    for n in names:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(QN, n + ".gltf"))
        for o in set(bpy.data.objects) - before:
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o); o.location = (0, 0, 0)
    return c


def lib(pattern):
    return sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(QN, pattern + ".gltf")))


GRASS = load(lib("Grass_*"))
FLOWER = load(lib("Flower_*") + ["Clover_1", "Clover_2", "Petal_1", "Petal_3", "Petal_5"])
BUSH = load(["Bush_Common", "Bush_Common_Flowers", "Fern_1", "Plant_1_Big", "Plant_1"])
TREE = load(lib("CommonTree_*") + lib("Pine_*"))
PEBBLE = load(lib("Pebble_*"))
ROCK = load(lib("Rock_Medium_*"))
TWIST = load(["TwistedTree_2"])
for lc in sc.view_layers[0].layer_collection.children:
    if lc.name == "LIB_Quaternius": lc.exclude = True

# ---------------------------------------------------------------- scatter bằng Geometry Nodes


def sock(node, name, out=False):
    return next(s for s in (node.outputs if out else node.inputs) if s.name == name and s.enabled)


def add_wind(ng, src, dst, amp, freq=0.12, speed=0.9):
    """Gió: noise trôi theo thời gian -> nghiêng từng instance quanh gốc của nó (trục thế giới, cùng hướng gió)."""
    N, L = ng.nodes, ng.links
    st = N.new("GeometryNodeInputSceneTime")
    pos = N.new("GeometryNodeInputPosition")
    mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; mt.inputs[1].default_value = speed
    L.new(sock(st, "Seconds", True), mt.inputs[0])
    off = N.new("ShaderNodeCombineXYZ"); L.new(mt.outputs[0], off.inputs["X"]); L.new(mt.outputs[0], off.inputs["Z"])
    sv = N.new("ShaderNodeVectorMath"); sv.operation = "SCALE"; sock(sv, "Scale").default_value = freq
    L.new(pos.outputs[0], sv.inputs[0])
    ad = N.new("ShaderNodeVectorMath"); ad.operation = "ADD"
    L.new(sv.outputs[0], ad.inputs[0]); L.new(off.outputs[0], ad.inputs[1])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 1.0
    L.new(ad.outputs[0], nz.inputs["Vector"])
    sb = N.new("ShaderNodeVectorMath"); sb.operation = "SUBTRACT"; sb.inputs[1].default_value = (0.5, 0.40, 0.5)
    L.new(nz.outputs["Color"], sb.inputs[0])
    mu = N.new("ShaderNodeVectorMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = (amp, amp, 0.0)
    L.new(sb.outputs[0], mu.inputs[0])
    ri = N.new("GeometryNodeRotateInstances"); ri.inputs["Local Space"].default_value = False
    L.new(src, ri.inputs["Instances"]); L.new(mu.outputs[0], ri.inputs["Rotation"]); L.new(pos.outputs[0], ri.inputs["Pivot Point"])
    L.new(ri.outputs["Instances"], dst)


def scatter(name, coll, weight, density, smin, smax, seed, tilt=0.0, wind=0.0):
    ng = bpy.data.node_groups.new("GN_" + name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    out = N.new("NodeGroupOutput")
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = T; oi.transform_space = "RELATIVE"
    na = N.new("GeometryNodeInputNamedAttribute"); na.data_type = "FLOAT"; na.inputs["Name"].default_value = weight
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = density
    L.new(sock(na, "Attribute", True), mul.inputs[0])
    dp = N.new("GeometryNodeDistributePointsOnFaces"); dp.distribute_method = "RANDOM"
    dp.inputs["Seed"].default_value = seed
    L.new(oi.outputs["Geometry"], dp.inputs["Mesh"]); L.new(mul.outputs[0], sock(dp, "Density"))
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    n_items = len(coll.objects)
    ri = N.new("FunctionNodeRandomValue"); ri.data_type = "INT"
    sock(ri, "Min").default_value = 0; sock(ri, "Max").default_value = n_items - 1; sock(ri, "Seed").default_value = seed + 1
    rr = N.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"
    sock(rr, "Min").default_value = (-tilt, -tilt, 0); sock(rr, "Max").default_value = (tilt, tilt, 6.283)
    sock(rr, "Seed").default_value = seed + 2
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
    sock(rs, "Min").default_value = smin; sock(rs, "Max").default_value = smax; sock(rs, "Seed").default_value = seed + 3
    ip = N.new("GeometryNodeInstanceOnPoints")
    L.new(sock(dp, "Points", True), ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"])
    ip.inputs["Pick Instance"].default_value = True
    L.new(sock(ri, "Value", True), ip.inputs["Instance Index"])
    L.new(sock(rr, "Value", True), ip.inputs["Rotation"])
    L.new(sock(rs, "Value", True), ip.inputs["Scale"])
    if wind:
        add_wind(ng, ip.outputs["Instances"], out.inputs[0], wind)
    else:
        L.new(ip.outputs["Instances"], out.inputs[0])
    holder = bpy.data.objects.new("SC_" + name, bpy.data.meshes.new("SC_" + name))
    sc.collection.objects.link(holder)
    holder.modifiers.new("scatter", "NODES").node_group = ng
    return holder


scatter("Grass", GRASS, "w_grass", 7.0, 0.22, 0.42, 1, tilt=0.12, wind=0.55)
scatter("GrassFar", GRASS, "w_grass_far", 0.8, 0.6, 1.0, 2, tilt=0.1, wind=0.3)
scatter("Flowers", FLOWER, "w_flower", 4.0, 0.2, 0.36, 3, tilt=0.15, wind=0.5)
scatter("Bushes", BUSH, "w_bush", 0.08, 0.35, 0.65, 4, wind=0.08)
scatter("Trees", TREE, "w_tree", 0.012, 0.8, 1.3, 5, wind=0.035)
scatter("Pebbles", PEBBLE, "w_path", 0.25, 0.5, 1.1, 6)
scatter("Edge", GRASS, "w_edge", 3.0, 0.15, 0.28, 7, tilt=0.25, wind=0.5)


def ground_z(x, y):
    return height(x, y, float(path_dist(np.array([[x, y]]))[0]))


def put(coll, x, y, s=1.0, rz=None):
    e = bpy.data.objects.new(coll.name + "_inst", None)
    e.instance_type = "COLLECTION"; e.instance_collection = coll
    e.location = (x, y, ground_z(x, y) - 0.1); e.scale = (s, s, s)
    e.rotation_euler.z = random.uniform(0, 6.28) if rz is None else rz
    sc.collection.objects.link(e)
    return e


hero = put(TWIST, HERO.x, HERO.y, 0.9, 0.6)                 # cây lớn trên đồi
for i, (amp, f) in enumerate(((0.018, 1.1), (0.012, 0.8))):   # cây lớn đung đưa chậm
    d = hero.driver_add("rotation_euler", i).driver
    d.expression = f"{amp}*sin(frame/24*{f}) + {amp*0.5}*sin(frame/24*{f*2.3}+1)"
for x, y in ((-4.2, -40), (3.6, -27), (-3.0, -12), (9.5, 14), (2.5, 18)):
    put(ROCK, x, y, random.uniform(0.35, 0.6))

# ---------------------------------------------------------------- lá đỏ bay theo gió (Geometry Nodes)
LEAF = bpy.data.collections.new("Q_Leaf"); LIB.children.link(LEAF)
for i, colr in enumerate(((0.80, 0.10, 0.08), (0.95, 0.38, 0.10), (0.70, 0.06, 0.12))):
    bm = bmesh.new()
    vs = [bm.verts.new((0.028 * math.sin(a) * (1 - 0.3 * math.cos(a)), 0.055 * math.cos(a), 0.012 * math.cos(2 * a)))
          for a in (2 * math.pi * k / 12 for k in range(12))]
    bm.faces.new(vs)
    lm = bpy.data.meshes.new(f"Leaf{i}"); bm.to_mesh(lm); bm.free()
    mt = bpy.data.materials.new(f"M_Leaf{i}"); mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colr, 1)
    lm.materials.append(mt)
    lo = bpy.data.objects.new(f"Leaf{i}", lm); LEAF.objects.link(lo)


class G:
    """trợ giúp viết biểu thức toán trong node tree GN cho gọn"""
    def __init__(self, ng): self.N, self.L = ng.nodes, ng.links

    def _in(self, s, v):
        if isinstance(v, bpy.types.NodeSocket): self.L.new(v, s)
        else: s.default_value = v

    def m(self, op, a, b=0.0):
        n = self.N.new("ShaderNodeMath"); n.operation = op
        self._in(n.inputs[0], a); self._in(n.inputs[1], b); return n.outputs[0]

    def xyz(self, x, y, z):
        n = self.N.new("ShaderNodeCombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)): self._in(s, v)
        return n.outputs[0]

    def sep(self, v):
        n = self.N.new("ShaderNodeSeparateXYZ"); self._in(n.inputs[0], v); return n.outputs


def flying_leaves(count=1200, y0=38.0, length=104.0, speed=2.6, width=18.0):
    ng = bpy.data.node_groups.new("GN_Leaves", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    g = G(ng); N, L = ng.nodes, ng.links
    out = N.new("NodeGroupOutput")
    rnd = N.new("FunctionNodeRandomValue"); rnd.data_type = "FLOAT_VECTOR"; sock(rnd, "Seed").default_value = 11
    pts = N.new("GeometryNodePoints"); pts.inputs["Count"].default_value = count
    L.new(sock(rnd, "Value", True), pts.inputs["Position"])            # vị trí tạm = số ngẫu nhiên [0,1]^3
    t = sock(N.new("GeometryNodeInputSceneTime"), "Seconds", True)
    r = g.sep(N.new("GeometryNodeInputPosition").outputs[0])
    prog = g.m("FRACT", g.m("ADD", g.m("MULTIPLY", t, speed / length), r[1]))   # 0..1 dọc dòng gió
    y = g.m("SUBTRACT", y0, g.m("MULTIPLY", prog, length))
    xc = g.m("MULTIPLY", g.m("ADD", y, 60.0), 7.5 / 98)                        # tâm dòng lá bám theo con đường
    x = g.m("ADD", g.m("ADD", xc, g.m("MULTIPLY", g.m("SUBTRACT", r[0], 0.5), width)),
            g.m("MULTIPLY", g.m("SINE", g.m("ADD", g.m("MULTIPLY", t, 1.9), g.m("MULTIPLY", r[0], 50))), 0.6))
    hgt = g.m("ADD", g.m("ADD", 0.4, g.m("MULTIPLY", g.m("POWER", r[2], 1.6), 5.0)),
              g.m("MULTIPLY", g.m("SINE", g.m("ADD", g.m("MULTIPLY", t, 1.4), g.m("MULTIPLY", r[1], 70))), 0.35))
    oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = T; oi.transform_space = "RELATIVE"
    rc = N.new("GeometryNodeRaycast")                                           # bám mặt đất
    L.new(oi.outputs["Geometry"], rc.inputs["Target Geometry"])
    L.new(g.xyz(x, y, 200.0), rc.inputs["Source Position"])
    rc.inputs["Ray Direction"].default_value = (0, 0, -1); rc.inputs["Ray Length"].default_value = 500
    gz = g.sep(sock(rc, "Hit Position", True))[2]
    sp = N.new("GeometryNodeSetPosition")
    L.new(pts.outputs[0], sp.inputs["Geometry"]); L.new(g.xyz(x, y, g.m("ADD", gz, hgt)), sp.inputs["Position"])
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = LEAF
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    ri = N.new("FunctionNodeRandomValue"); ri.data_type = "INT"
    sock(ri, "Min").default_value = 0; sock(ri, "Max").default_value = 2; sock(ri, "Seed").default_value = 12
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
    sock(rs, "Min").default_value = 1.2; sock(rs, "Max").default_value = 2.0; sock(rs, "Seed").default_value = 13
    rot = g.xyz(g.m("MULTIPLY", t, g.m("ADD", 2.0, g.m("MULTIPLY", r[0], 4))),
                g.m("MULTIPLY", t, g.m("ADD", 1.5, g.m("MULTIPLY", r[2], 3))), g.m("MULTIPLY", r[1], 40))
    ip = N.new("GeometryNodeInstanceOnPoints")
    L.new(sp.outputs[0], ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"])
    ip.inputs["Pick Instance"].default_value = True
    L.new(sock(ri, "Value", True), ip.inputs["Instance Index"])
    L.new(rot, ip.inputs["Rotation"]); L.new(sock(rs, "Value", True), ip.inputs["Scale"])
    L.new(ip.outputs["Instances"], out.inputs[0])
    holder = bpy.data.objects.new("SC_Leaves", bpy.data.meshes.new("SC_Leaves")); sc.collection.objects.link(holder)
    holder.modifiers.new("leaves", "NODES").node_group = ng


flying_leaves(count=480)
# lá ở quá gần máy quay đang dùng (< 2.5 m) thì bỏ: tránh một chiếc lá to che kín khung hình
_ng = bpy.data.node_groups["GN_Leaves"]; _N, _L = _ng.nodes, _ng.links
_sp = next(n for n in _N if n.type == "SET_POSITION"); _ip = next(n for n in _N if n.type == "INSTANCE_ON_POINTS")
_oi = _N.new("GeometryNodeObjectInfo"); _L.new(_N.new("GeometryNodeInputActiveCamera").outputs[0], _oi.inputs["Object"])
_ds = _N.new("ShaderNodeVectorMath"); _ds.operation = "DISTANCE"
_L.new(_N.new("GeometryNodeInputPosition").outputs[0], _ds.inputs[0]); _L.new(_oi.outputs["Location"], _ds.inputs[1])
_lt = _N.new("ShaderNodeMath"); _lt.operation = "LESS_THAN"; _lt.inputs[1].default_value = 2.5
_L.new(_ds.outputs["Value"], _lt.inputs[0])
_dg = _N.new("GeometryNodeDeleteGeometry"); _dg.domain = "POINT"
_L.new(_sp.outputs[0], _dg.inputs["Geometry"]); _L.new(_lt.outputs[0], _dg.inputs["Selection"]); _L.new(_dg.outputs[0], _ip.inputs["Points"])

# ================================================================ FINAL: đồ vật AI, Linh, máy quay
from mathutils import Matrix, Quaternion  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vroid_walker as vw  # noqa: E402

FPS = 24
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, 1080
UAL = os.path.join(ROOT, "assets", "quaternius", "dl", "ual", "Animation Library[Standard]", "Godot",
                   "AnimationLibrary_Godot_Standard.glb")
GEN = os.path.join(ROOT, "assets", "tripo", "output")
TAU = math.tau


def ease(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def poly_at(poly, s):
    for a, b in zip(poly[:-1], poly[1:]):
        a, b = Vector(a), Vector(b); L = (b - a).length
        if s <= L: return a.lerp(b, s / L), (b - a).normalized()
        s -= L
    a, b = Vector(poly[-2]), Vector(poly[-1]); return b, (b - a).normalized()


def poly_len(poly):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(poly[:-1], poly[1:]))


def on_path(s, side=0.0):
    p, d = poly_at(PATH, s); n = Vector((d.y, -d.x))
    q = p + n * side
    return Vector((q.x, q.y, ground_z(q.x, q.y))), d


def g(x, y, dz):
    return Vector((x, y, ground_z(x, y) + dz))


# ---------------------------------------------------------------- đồ vật AI (đúng kích thước, gốc giữa đáy)
PROPS = bpy.data.collections.new("PROPS"); sc.collection.children.link(PROPS)


def place(name, loc, rz):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(GEN, name + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name, None); PROPS.objects.link(root)
    for o in new:
        for c in list(o.users_collection): c.objects.unlink(o)
        PROPS.objects.link(o)
        if o.parent is None: o.parent = root
    root.location = loc; root.rotation_euler.z = rz
    return [o for o in new if o.type == "MESH"]


lan_p, lan_d = on_path(40.0, 1.8)
LANTERN = place("stone_lantern", lan_p - Vector((0, 0, 0.03)), math.atan2(lan_d.x, -lan_d.y) + math.pi)
sg_p, sg_d = on_path(66.0, 1.3)
place("wooden_signpost", sg_p - Vector((0, 0, 0.03)), math.atan2(sg_d.y, sg_d.x) + math.pi)
BENCH = Vector((7.0, 31.9, 0)); BENCH.z = ground_z(BENCH.x, BENCH.y) - 0.02
BENCH_M = place("wooden_bench", BENCH, math.pi / 2)                 # mặt ghế nhìn -Y (xuống dốc)
bpy.context.view_layer.update()


def ray_down(objs, x, y, z0):
    best = None
    for o in objs:
        mi = o.matrix_world.inverted()
        ok, loc, _, _ = o.ray_cast(mi @ Vector((x, y, z0)), (mi.to_3x3() @ Vector((0, 0, -1))).normalized())
        if ok:
            w = o.matrix_world @ loc
            best = w.z if best is None else max(best, w.z)
    return best


seat = [(BENCH.y + dy, z) for dy in np.linspace(-0.45, 0.45, 31)
        if (z := ray_down(BENCH_M, BENCH.x, BENCH.y + dy, BENCH.z + 1.5)) is not None and 0.3 < z - BENCH.z < 0.62]
SEAT_Y = sum(y for y, _ in seat) / len(seat); SEAT_TOP = sorted(z for _, z in seat)[len(seat) // 2]
print(f"@@SEAT y {SEAT_Y - BENCH.y:+.3f} top {SEAT_TOP - BENCH.z:.3f} n {len(seat)}")
if "game" in sys.argv:                                              # xuất asset cho game web rồi thoát
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "game_export.py"), encoding="utf-8").read())
    sys.stdout.flush(); os._exit(0)

# ---------------------------------------------------------------- Linh: VRoid (CC0) + động tác UAL (CC0)
GN_MODS = [m for o in sc.objects for m in o.modifiers if m.type == "NODES"]
for m in GN_MODS: m.show_viewport = False                          # frame_set nhanh khi ghi key
LINH = bpy.data.collections.new("LINH"); sc.collection.children.link(LINH)
objs = vw._import(os.path.join(ROOT, "assets", "vroid", "sendagaya_shino", "Sendagaya Shino.vrm"), LINH)
RIG = next(o for o in objs if o.type == "ARMATURE"); RIG.name = "Linh_Rig"
RIG.rotation_mode = "XYZ"; RIG.location = (0, 0, 0); RIG.rotation_euler = (0, 0, 0)
# VRM nhập vào là vật liệu unlit (Emission + Transparent): đổi sang Principled giữ texture + alpha để toon tô bóng như cảnh
for m in {sl.material for o in objs for sl in getattr(o, "material_slots", []) if sl.material and sl.material.node_tree}:
    nt = m.node_tree; N = nt.nodes
    em = next((n for n in N if n.type == "EMISSION"), None)
    out = next((n for n in N if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if not (em and out) or any(n.type == "BSDF_PRINCIPLED" for n in N): continue
    bs = N.new("ShaderNodeBsdfPrincipled"); bs.inputs["Roughness"].default_value = 0.8
    ec = em.inputs["Color"]
    if ec.is_linked: nt.links.new(ec.links[0].from_socket, bs.inputs["Base Color"])
    else: bs.inputs["Base Color"].default_value = ec.default_value
    alpha_src = next((ln.from_socket for ln in nt.links if ln.to_node.type == "MIX_SHADER" and ln.to_socket.name in ("Fac", "Factor")
                      and ln.from_node.type != "LIGHT_PATH"), None)
    if alpha_src: nt.links.new(alpha_src, bs.inputs["Alpha"])
    nt.links.new(bs.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED" if ("Highlight" in m.name or "Extra" in m.name) else "DITHERED"
SRC, tmpc = vw.load_ual(UAL)


def use(action):
    a = bpy.data.actions[action]; SRC.animation_data.action = a
    if a.slots: SRC.animation_data.action_slot = a.slots[0]
    return a


def toe_dir(action):
    a = use(action); v = Vector((0, 0))
    for f in range(int(a.frame_range[0]), int(a.frame_range[1]) + 1, 4):
        sc.frame_set(f)
        for s_ in "LR":
            pb = SRC.pose.bones
            v += (pb[f"DEF-toe.{s_}"].tail - pb[f"DEF-foot.{s_}"].head).xy
    return math.atan2(v.y, v.x)


FACE = {a: toe_dir(a) + math.pi for a in ("Walk_Loop", "Idle_Loop", "Sitting_Idle_Loop")}   # +180°: UAL -> VRM
RATIO = RIG.data.bones["J_Bip_C_Hips"].head_local.z / SRC.data.bones["DEF-hips"].head_local.z
use("Walk_Loop"); V = vw.stance_speed(SRC, sc, (0, 32)) * RATIO     # m/frame, chân không trượt
print("@@LINH", {k: round(math.degrees(v)) for k, v in FACE.items()}, f"ratio {RATIO:.3f} speed {V * FPS:.2f} m/s")


def pose(action, f0, n, loop=None):
    a = use(action); a0 = int(a.frame_range[0])
    vw.retarget(SRC, RIG, sc, (a0, a0 + (loop or int(a.frame_range[1] - a0))), f0, n)


# ---- động tác theo shot (khoảng trống giữa các đoạn = Blender tự nội suy -> chuyển động mượt)
pose("Walk_Loop", 1, 496)                    # A..E: đi
pose("Idle_Loop", 503, 50)                   # E: dừng nhìn biển
pose("Walk_Loop", 553, 206)                  # F, G: đi lên đồi
pose("Idle_Loop", 763, 12)                   # quay lưng vào ghế
pose("Sitting_Enter", 775, 32, loop=32)      # ngồi xuống
pose("Sitting_Idle_Loop", 807, 274)          # ngồi nghỉ tới hết


def fcurves(act):
    return act.fcurves if hasattr(act, "fcurves") else [fc for cb in act.layers[0].strips[0].channelbags for fc in cb.fcurves]


def fix_quat_signs(act):
    """quaternion liền kề cùng bán cầu -> nội suy không lật"""
    q = {}
    for fc in fcurves(act):
        if fc.data_path.endswith("rotation_quaternion"): q.setdefault(fc.data_path, [None] * 4)[fc.array_index] = fc
    for fcs in q.values():
        prev = None
        for k in range(len(fcs[0].keyframe_points)):
            v = [fcs[i].keyframe_points[k].co[1] for i in range(4)]
            if prev is not None and sum(a * b for a, b in zip(v, prev)) < 0:
                v = [-x for x in v]
                for i in range(4):
                    kp = fcs[i].keyframe_points[k]; kp.co[1] = kp.handle_left[1] = kp.handle_right[1] = v[i]
            prev = v
        for fc in fcs: fc.update()


fix_quat_signs(RIG.animation_data.action)

# ---- chỗ ngồi: hông rơi vào giữa mặt ghế
r_sit = math.atan2(-1, 0) - FACE["Sitting_Idle_Loop"]
RIG.rotation_euler = (0, 0, r_sit); sc.frame_set(900)
hp = RIG.matrix_world @ RIG.pose.bones["J_Bip_C_Hips"].head
SIT_ROOT = Vector((BENCH.x - hp.x, SEAT_Y + 0.04 - hp.y, SEAT_TOP + 0.10 - hp.z))
WALK = PATH + [(SIT_ROOT.x, SIT_ROOT.y)]
WL = poly_len(WALK)
POS, _last = {}, [None]


def key_root(f, p, rz):
    if _last[0] is not None: rz = _last[0] + ((rz - _last[0] + math.pi) % TAU - math.pi)   # không xoay vòng
    _last[0] = rz
    RIG.location = p; RIG.rotation_euler = (0, 0, rz)
    RIG.keyframe_insert("location", frame=f); RIG.keyframe_insert("rotation_euler", frame=f)
    POS[f] = p.copy()


def yaw(d, action="Walk_Loop"):
    return math.atan2(d.y, d.x) - FACE[action]


def walk(f0, f1, s0):
    for f in range(f0, f1 + 1):
        s = s0 + (f - f0) * V; p, d = poly_at(WALK, s)
        key_root(f, Vector((p.x, p.y, ground_z(p.x, p.y) - 0.02)), yaw(d))
    return s0 + (f1 - f0) * V


def hold(f0, f1, rz0, rz1):
    p = RIG.location.copy()
    for f in range(f0, f1 + 1):
        key_root(f, p, lerp(rz0, rz1, ease((f - f0) / max(1, f1 - f0))))


walk(1, 120, 8.0)                                     # A  cỏ -> toàn cảnh
walk(121, 192, 26.0)                                  # B  bàn chân
walk(193, 312, 35.0)                                  # C  đèn đá
walk(313, 408, 46.5)                                  # D  máy lùi trước mặt
s_e = walk(409, 502, 64.4 - 93 * V)                   # E  tới biển chỉ đường
_, de = poly_at(WALK, s_e); r0 = _last[0]
look_sg = sg_p - RIG.location
r1 = math.atan2(look_sg.y, look_sg.x) - FACE["Idle_Loop"]
r1 = r0 + ((r1 - r0 + math.pi) % TAU - math.pi) * 0.6               # quay nửa người về phía biển
hold(503, 552, r0, r1)
_last[0] = None
walk(553, 672, 80.0)                                  # F  sau vai lên đồi
walk(673, 762, WL - 89 * V)                           # G  tới trước ghế
r_end = _last[0]
r_s = r_end + ((r_sit - r_end + math.pi) % TAU - math.pi)
hold(763, 776, r_end, r_s)                            # quay lưng vào ghế
for f in range(777, 1081): key_root(f, SIT_ROOT, r_s)
for fc in fcurves(RIG.animation_data.action):
    if fc.data_path in ("location", "rotation_euler"):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
bpy.data.objects.remove(SRC); bpy.data.collections.remove(tmpc)

HEAD = {}
# ---- tóc + váy: lò xo kiểu VRM spring bone (quán tính, trọng lực, gió nhẹ, va chạm cầu với đầu/thân), bake thành key
SPRING = [b for b in RIG.data.bones if b.name.startswith("HairJoint") or "Skirt" in b.name]   # thứ tự cha trước con
_hc = RIG.data.bones["J_Bip_C_Head"].head_local


def _chain_root(b):
    while b.parent and b.parent.name.startswith("HairJoint"): b = b.parent
    return b


def _param(b):
    if not b.name.startswith("HairJoint"): return (0.30, 0.50, 0.0010, 0.0003)        # váy: theo đùi, lắc nhẹ
    if _chain_root(b).head_local.y > _hc.y + 0.03: return (0.35, 0.45, 0.0010, 0.0003)  # mái trước (VRM nhìn +Y): cứng, không lộ trán
    return (0.09, 0.30, 0.0030, 0.0009)                                               # tóc dài sau/hai bên


PARAM = {b.name: _param(b) for b in SPRING}
print("@@BANGS", sum(1 for b in SPRING if PARAM[b.name][0] == 0.35))                                   # (độ cứng, cản, trọng lực, gió) theo đơn vị m/frame
CUTS = {1, 121, 193, 313, 409, 553, 673, 841, 961}       # frame đầu mỗi shot
STATE = {}
SEG = {}                                                   # đoạn tóc thật = tới khớp con (xương VRoid không nối liền, trục Y không chỉ về khớp con)
for b in SPRING:
    RIG.pose.bones[b.name].rotation_mode = "QUATERNION"
    v = (b.children[0].head_local - b.head_local) if b.children else (b.head_local - b.parent.head_local) * 0.7
    SEG[b.name] = b.matrix_local.inverted().to_3x3() @ v


def colliders(mw):
    P = RIG.pose.bones; out = []
    hd = P["J_Bip_C_Head"]; out.append((mw @ hd.head.lerp(hd.tail, 0.6), 0.115))
    for n, r in (("J_Bip_C_Neck", 0.06), ("J_Bip_C_UpperChest", 0.105), ("J_Bip_C_Chest", 0.10),
                 ("J_Bip_C_Spine", 0.10), ("J_Bip_C_Hips", 0.12)):
        out.append((mw @ P[n].head, r))
    for s_ in "LR":
        ul = P[f"J_Bip_{s_}_UpperLeg"]
        for t in (0.25, 0.6): out.append((mw @ ul.head.lerp(ul.tail, t), 0.08))
    return out


def spring_step(f, cols, mw, settle=False):
    mwi = mw.inverted(); arm = {}
    for i, b in enumerate(SPRING):
        k, drag, grav, wind = PARAM[b.name]
        par = b.parent
        PA = arm.get(par.name) or RIG.pose.bones[par.name].matrix
        M0 = PA @ par.matrix_local.inverted() @ b.matrix_local
        W0 = mw @ M0; head = W0.translation
        seg = W0.to_3x3() @ SEG[b.name]; L = seg.length; rest_tail = head + seg
        p, pp = STATE.get(b.name, (rest_tail.copy(), rest_tail.copy()))
        if settle: pp = p
        wv = Vector((math.sin(f * 0.17 + i * 0.7), math.cos(f * 0.11 + i * 0.4), 0)) * wind
        nxt = p + (p - pp) * (1 - drag) + (rest_tail - p) * k + Vector((0, 0, -grav)) + wv
        nxt = head + (nxt - head).normalized() * L
        if b.name.startswith("HairJoint"):
            for c, r in cols:
                r = min(r + 0.02, (rest_tail - c).length)          # không đẩy ra xa hơn dáng nghỉ
                if (nxt - c).length < r:
                    nxt = c + (nxt - c).normalized() * r
                    nxt = head + (nxt - head).normalized() * L
        STATE[b.name] = (nxt, p)
        R = (rest_tail - head).normalized().rotation_difference((nxt - head).normalized()).to_matrix().to_4x4()
        An = mwi @ (Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ W0)
        arm[b.name] = An
        pb = RIG.pose.bones[b.name]; pb.rotation_quaternion = (M0.inverted() @ An).to_quaternion()


# ---- tay đặt lên đùi khi ngồi: IK 2 xương, đích = mặt trên đùi (key theo từng frame)
HAND_T = {s_: bpy.data.objects.new(f"HandTgt_{s_}", None) for s_ in "LR"}
for s_, e in HAND_T.items():
    sc.collection.objects.link(e)
    ik = RIG.pose.bones[f"J_Bip_{s_}_LowerArm"].constraints.new("IK")
    ik.target = e; ik.chain_count = 2; ik.use_tail = True; ik.name = "HandIK"
    for f, v in ((1, 0.0), (800, 0.0), (820, 1.0)):
        ik.influence = v; ik.keyframe_insert("influence", frame=f)
    ik.influence = 0.0

for f in range(1, 1081):
    sc.frame_set(f); mw = RIG.matrix_world.copy()
    HEAD[f] = mw @ RIG.pose.bones["J_Bip_C_Head"].tail
    cols = colliders(mw)
    if f in CUTS:                                   # đầu mỗi shot: thả tóc về dáng nghỉ rồi để rơi tự nhiên
        STATE.clear()
        for _ in range(20): spring_step(f, cols, mw, settle=True)
    spring_step(f, cols, mw)
    for b in SPRING: RIG.pose.bones[b.name].keyframe_insert("rotation_quaternion", frame=f)
    if f >= 790:
        for s_, e in HAND_T.items():
            ul = RIG.pose.bones[f"J_Bip_{s_}_UpperLeg"]
            out = (mw.to_3x3() @ Vector((-0.06 if s_ == "L" else 0.06, 0, 0)))   # hơi ra phía ngoài đùi
            e.location = mw @ ul.head.lerp(ul.tail, 0.55) + Vector((0, 0, 0.085)) + out
            e.keyframe_insert("location", frame=f)
print("@@HEAD", tuple(round(v, 2) for v in HEAD[1]), tuple(round(v, 2) for v in HEAD[1000]))
head_e = bpy.data.objects.new("Linh_Head", None); sc.collection.objects.link(head_e)
cl = head_e.constraints.new("COPY_LOCATION"); cl.target = RIG; cl.subtarget = "J_Bip_C_Head"; cl.head_tail = 1.0

# ---------------------------------------------------------------- máy quay: 9 shot
SHOTS = []


def shot(name, f0, f1, fn, lens, fstop=None, step=1):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(c)
    c.data.lens = lens; c.data.clip_start = 0.03; c.data.clip_end = 600
    if fstop:
        c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_object = head_e
    prev = None
    for f in list(range(f0, f1 + 1, step)) + ([f1] if (f1 - f0) % step else []):
        loc, look = fn(f, (f - f0) / (f1 - f0))
        loc = Vector(loc); gz = ground_z(loc.x, loc.y) + 0.08
        if loc.z < gz: loc.z = gz
        q = (Vector(look) - loc).to_track_quat("-Z", "Y")
        e = q.to_euler("XYZ", prev) if prev else q.to_euler("XYZ"); prev = e
        c.location = loc; c.rotation_euler = e
        c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f)
    for fc in fcurves(c.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    sc.timeline_markers.new(name, frame=f0).camera = c
    SHOTS.append((name, f0, f1))
    return c


def heading(f, k=10):
    a, b = POS[max(1, f - k)], POS[min(1080, f + k)]
    if a.xy == b.xy: b = a + Vector((0, 1, 0))
    d = (b - a); d.z = 0; return d.normalized()


def side(d):
    return Vector((d.y, -d.x, 0))


Z = Vector((0, 0, 1))


# A: máy nằm sát ngọn cỏ, vừa lùi vừa nâng lên, Linh đi tới từ xa
def fA(f, t):
    e = ease(t); p, _ = on_path(23.0 + 2.5 * e, 2.3 + 0.8 * e)
    return p + Z * lerp(0.10, 2.0, e), POS[f] + Z * lerp(0.25, 1.35, e)


shot("A_GrassRise", 1, 120, fA, 30, 2.8)


# B: bám ngang sát đất theo bàn chân, cỏ lướt qua tiền cảnh
def fB(f, t):
    d = heading(f); p = POS[f]
    loc = p + side(d) * 1.45 - d * 0.25; loc.z = ground_z(loc.x, loc.y) + 0.20
    return loc, p + d * 0.35 + Z * 0.28


cB = shot("B_Feet", 121, 192, fB, 45, 2.0)
cB.data.dof.focus_object = None; cB.data.dof.focus_distance = 1.5


# C: máy thấp bên trái đường, đèn đá trung cảnh, Linh đi về phía máy rồi lướt qua đèn
def fC(f, t):
    e = ease(t); p, _ = on_path(45.0 - 0.6 * e, -2.6)
    lk = HEAD[f].lerp(lan_p + Z * 1.0, 0.35)
    return p + Z * lerp(0.45, 0.6, e), lk


shot("C_Lantern", 193, 312, fC, 28, 4.0)


# D: máy lùi trước mặt, trung cận
def fD(f, t):
    d = heading(f, 14); p = POS[f]
    return p + d * 2.9 + side(d) * 0.45 + Z * 1.5, HEAD[f] - Z * 0.05


shot("D_FrontDolly", 313, 408, fD, 50, 2.8)


# E: lia vòng quanh biển chỉ đường, Linh tới, dừng, quay nhìn biển
n_sg = side(Vector((sg_d.x, sg_d.y, 0)))
def fE(f, t):
    e = ease(t)
    u = (-n_sg * lerp(6.5, 5.2, e)) + Vector((sg_d.x, sg_d.y, 0)) * lerp(-3.0, 2.0, e)
    loc = sg_p + u; loc.z = ground_z(loc.x, loc.y) + lerp(1.1, 1.6, e)
    return loc, (sg_p + Z * 1.2).lerp(HEAD[f] - Z * 0.3, 0.5)


shot("E_Signpost", 409, 552, fE, 35)


# F: bám sau vai lên đồi, cây đỏ hiện ra phía trước
def fF(f, t):
    d = heading(f, 14); p = POS[f]
    return p - d * 2.3 + side(d) * 0.6 + Z * 1.62, p + d * 14 + Z * 2.4


shot("F_OverShoulder", 553, 672, fF, 32)


# G: từ xa đẩy máy dài tới gốc cây: Linh tới ghế, quay người, ngồi
def fG(f, t):
    e = ease(t)
    loc = g(lerp(3.0, 5.4, e), lerp(14.0, 25.0, e), lerp(1.1, 1.5, e))
    return loc, (HERO + Vector((0, 0, ground_z(HERO.x, HERO.y) + 3.5))).lerp(BENCH + Z * 1.0, e)


shot("G_FarToNear", 673, 840, fG, 32, step=2)


# H: cận trước mặt khi ngồi, máy tiến chậm, lá bay
def fH(f, t):
    e = ease(t)
    loc = Vector((BENCH.x + lerp(-0.55, -0.3, e), SEAT_Y - lerp(2.9, 2.0, e), SEAT_TOP + lerp(0.55, 0.5, e)))
    return loc, HEAD[f] - Z * 0.12


shot("H_CloseSit", 841, 960, fH, 50, 2.0, step=2)


# I: kéo lùi + nâng cao: cây đỏ, ghế, trời
def fI(f, t):
    e = ease(t)
    loc = Vector((BENCH.x + lerp(0.8, -3.0, e), BENCH.y - lerp(3.5, 17.0, e), 0))
    loc.z = max(ground_z(loc.x, loc.y), BENCH.z) + lerp(1.0, 7.0, e)
    tgt = HEAD[f].lerp(HERO + Vector((0, 0, ground_z(HERO.x, HERO.y) + 4.0)), e)
    return loc, tgt


shot("I_CraneOut", 961, 1080, fI, 28, step=2)
sc.camera = bpy.data.objects["A_GrassRise"]
for m in GN_MODS: m.show_viewport = True
print("@@SHOTS", SHOTS)

# ---------------------------------------------------------------- ánh sáng, trời
w = bpy.data.worlds.new("W_Sky"); sc.world = w
wn = w.node_tree.nodes; wl = w.node_tree.links
env = wn.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(HDRI)
mp = wn.new("ShaderNodeMapping"); tc = wn.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value[2] = math.radians(200)
d = mp.inputs["Rotation"].driver_add("default_value", 2).driver
d.expression = f"{math.radians(200)} + frame*0.0007"
wl.new(tc.outputs["Generated"], mp.inputs["Vector"]); wl.new(mp.outputs["Vector"], env.inputs["Vector"])
wl.new(env.outputs["Color"], wn["Background"].inputs["Color"]); wn["Background"].inputs["Strength"].default_value = 0.9

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.2; sun.data.color = (1.0, 0.86, 0.66); sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(66), 0, math.radians(215))
sc.collection.objects.link(sun)

haze = bpy.data.materials.new("M_Haze"); hn = haze.node_tree.nodes
hn.remove(hn["Principled BSDF"])
pv = hn.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value = 0.0012
pv.inputs["Color"].default_value = (0.55, 0.75, 1.0, 1)
haze.node_tree.links.new(pv.outputs[0], hn["Material Output"].inputs["Volume"])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 10, 20)); hz = bpy.context.object
hz.name = "Haze"; hz.scale = (SIZE, SIZE, 40); hz.data.materials.append(haze)

sc.render.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = int(os.environ.get("SAMPLES", "32"))
sc.eevee.use_raytracing = True
sc.eevee.volumetric_end = 250
if os.environ.get("FAST") == "1":                    # card yếu: tắt raytracing (toon gần như không khác), sương rẻ hơn
    sc.eevee.use_raytracing = False
    sc.eevee.volumetric_tile_size = "16"; sc.eevee.volumetric_samples = 32
    sc.eevee.use_shadow_jitter_viewport = False
# ---------------------------------------------------------------- cel-shade (skill blender-stylized-npr)
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "blender-stylized-npr", "scripts"))
import toon_setup  # noqa: E402
TOON = dict(lighting="scene", bands=2, shadow_tint=(0.50, 0.58, 0.85), softness=0.03, rim=0.08)
allm = [o.name for c in (GRASS, FLOWER, PEBBLE, TREE, ROCK, TWIST, BUSH, LEAF, LINH, PROPS)
        for o in c.all_objects if o.type == "MESH"] + ["Terrain"]
print("@@TOON", toon_setup.run(objects=allm, outline=0.03, outline_color=(0.10, 0.07, 0.08), **TOON).get("outline"))
for n in allm:
    o = bpy.data.objects[n]
    if o.users_collection[0] is not ROCK and o.modifiers.get("NPR_Outline"):
        o.modifiers.remove(o.modifiers["NPR_Outline"])
for m in bpy.data.materials:
    nt = m.node_tree if m.use_nodes else None
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
    toon = nt.nodes.get("NPR_toon") if nt else None
    if not (bs and toon): continue
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    last = toon.outputs[0]
    ec = bs.inputs["Emission Color"]
    if ec.is_linked:                                   # cửa sổ đèn đá vẫn sáng sau khi toon
        em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.6
        nt.links.new(ec.links[0].from_socket, em.inputs["Color"])
        ad = nt.nodes.new("ShaderNodeAddShader"); nt.links.new(last, ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1])
        last = ad.outputs[0]
    if bs.inputs["Alpha"].is_linked:                   # giữ alpha (lá cắt, mi mắt, tóc)
        mx = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(bs.inputs["Alpha"].links[0].from_socket, mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(last, mx.inputs[2])
        last = mx.outputs[0]
    nt.links.new(last, out.inputs["Surface"])
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = int(os.environ.get("RES", "67"))

os.makedirs(os.path.join(ROOT, "blend"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "final_field.blend"))

if "test" in sys.argv:
    import time
    frames = [int(x) for x in sys.argv[sys.argv.index("test") + 1:]]
    os.makedirs(os.path.join(OUT, "test"), exist_ok=True)
    for f in frames:
        sc.frame_set(f); t = time.time()
        sc.render.filepath = os.path.join(OUT, "test", f"f_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"@@T {f} {sc.camera.name} {time.time() - t:.1f}s")

if "render" in sys.argv:
    sc.render.filepath = os.path.join(OUT, "f_")
    sc.render.use_overwrite = False                    # chạy lại thì render tiếp chỗ còn thiếu
    bpy.ops.render.render(animation=True)
print("@@DONE")
