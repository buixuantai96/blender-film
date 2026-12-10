"""Cánh đồng kiểu anime, dựng mới hoàn toàn từ asset CC0:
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
OUT = os.path.join(ROOT, "review", "field")

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
random.seed(7)

# ---------------------------------------------------------------- địa hình
PATH = [(0, -70), (0.5, -50), (-2.5, -34), (0.5, -18), (4, -4), (5.5, 10), (6.5, 22), (7, 30)]
HERO = Vector((8.5, 34, 0))
SIZE, RES = 220, 330


def path_dist(xy):
    """khoảng cách (N,2) điểm -> đường gấp khúc"""
    best = np.full(len(xy), 1e9)
    for a, b in zip(PATH[:-1], PATH[1:]):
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
for x, y in ((-4.2, -40), (3.6, -27), (-3.0, -12), (6.8, -2), (9.5, 14), (2.5, 18)):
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


flying_leaves()

# ---------------------------------------------------------------- Linh đi bộ trên đường (MakeHuman CC0 + walk cycle tự viết)
from mathutils import Matrix, Quaternion  # noqa: E402
WALK_SPEED, CYCLE = 1.25, 24      # m/s, frame cho 2 bước


def walker(vrm="sendagaya_shino/Sendagaya Shino.vrm", s_start=27.0, frames=(1, 96)):
    """Nhân vật VRoid CC0 + mocap đi bộ Quaternius UAL CC0 (build/vroid_walker.py)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import vroid_walker as vw
    col = bpy.data.collections.new("WALKER"); sc.collection.children.link(col)
    objs = vw._import(os.path.join(ROOT, "assets", "vroid", vrm), col)
    rig = next(o for o in objs if o.type == "ARMATURE"); rig.name = "WALK_RIG"
    src, tmpc = vw.load_ual(os.path.join(ROOT, "assets", "quaternius", "dl", "ual",
                                        "Animation Library[Standard]", "Godot", "AnimationLibrary_Godot_Standard.glb"))
    rng = (0, 32)
    v = vw.stance_speed(src, sc, rng)
    f0, f1 = frames
    ratio = vw.retarget(src, rig, sc, rng, f0, f1 - f0 + 1)
    speed = v * ratio * 24                                   # m/s, khớp bước chân -> không trượt
    print(f"@@WALK speed {speed:.2f} m/s ratio {ratio:.3f}")
    bpy.data.objects.remove(src); bpy.data.collections.remove(tmpc)
    pts, total = [], 0.0
    for a, b in zip(PATH[:-1], PATH[1:]):
        a, b = Vector(a), Vector(b); n = max(2, int((b - a).length / 0.5))
        for k in range(n):
            p = a.lerp(b, k / n); pts.append((p.x, p.y, ground_z(p.x, p.y) - 0.02))
        total += (b - a).length
    cu = bpy.data.curves.new("WalkPath", "CURVE"); cu.dimensions = "3D"
    sp_ = cu.splines.new("POLY"); sp_.points.add(len(pts) - 1)
    for pt, c in zip(sp_.points, pts): pt.co = (*c, 1)
    cobj = bpy.data.objects.new("WalkPath", cu); sc.collection.objects.link(cobj); cobj.hide_render = True
    rig.location = (0, 0, 0)
    fp = rig.constraints.new("FOLLOW_PATH"); fp.target = cobj
    fp.use_curve_follow = False; fp.use_fixed_location = True
    a, b = Vector(PATH[1]), Vector(PATH[2])                 # VRM nhìn +Y
    rig.rotation_euler.z = math.atan2(-(b - a).x, (b - a).y)
    ob_act = bpy.data.actions.new("WalkPathAct")
    for f, s in ((f0, s_start), (f1, s_start + speed * (f1 - f0) / 24)):
        fp.offset_factor = s / total; fp.keyframe_insert("offset_factor", frame=f)
    for fc in rig.animation_data.action.fcurves if hasattr(rig.animation_data.action, "fcurves") else             rig.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        if "offset_factor" in fc.data_path:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    bpy.data.actions.remove(ob_act)
    return col, rig


WALKER, WALK_RIG = walker(frames=(1, int(os.environ.get("WALK_FRAMES", "96"))))

# ---------------------------------------------------------------- ánh sáng, trời, máy quay
w = bpy.data.worlds.new("W_Sky"); sc.world = w
wn = w.node_tree.nodes; wl = w.node_tree.links
env = wn.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(HDRI)
mp = wn.new("ShaderNodeMapping"); tc = wn.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value[2] = math.radians(200)
d = mp.inputs["Rotation"].driver_add("default_value", 2).driver   # mây trôi
d.expression = f"{math.radians(200)} + frame*0.0007"
wl.new(tc.outputs["Generated"], mp.inputs["Vector"]); wl.new(mp.outputs["Vector"], env.inputs["Vector"])
wl.new(env.outputs["Color"], wn["Background"].inputs["Color"]); wn["Background"].inputs["Strength"].default_value = 0.9

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.2; sun.data.color = (1.0, 0.86, 0.66); sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(66), 0, math.radians(215))   # nắng chiều, ngược sáng nhẹ
sc.collection.objects.link(sun)

haze = bpy.data.materials.new("M_Haze"); hn = haze.node_tree.nodes
hn.remove(hn["Principled BSDF"])
pv = hn.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value = 0.0012
pv.inputs["Color"].default_value = (0.55, 0.75, 1.0, 1)
haze.node_tree.links.new(pv.outputs[0], hn["Material Output"].inputs["Volume"])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 10, 20)); hz = bpy.context.object
hz.name = "Haze"; hz.scale = (SIZE, SIZE, 40); hz.data.materials.append(haze)


def cam(name, loc, look, lens, fstop=None, focus=None):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(c)
    gz = ground_z(loc[0], loc[1])
    c.location = (loc[0], loc[1], gz + loc[2])
    tgt = Vector((look[0], look[1], ground_z(look[0], look[1]) + look[2]))
    c.rotation_euler = (tgt - c.location).to_track_quat("-Z", "Y").to_euler()
    c.data.lens = lens; c.data.clip_end = 600
    if fstop:
        c.data.dof.use_dof = True; c.data.dof.aperture_fstop = fstop; c.data.dof.focus_distance = focus
    return c


SHOTS = [
    cam("CAM_Wide", (0.6, -60, 1.6), (6, 20, 6), 28),
    cam("CAM_Low", (1.9, -48, 0.32), (0.4, -38, 0.6), 35, 2.8, 4.5),
    cam("CAM_Tree", (-10, 14, 3.4), (8.5, 34, 8), 42),
    cam("CAM_Path", (4.8, -6, 1.5), (7, 30, 5), 40),
]
SHOTS[1].data.dof.focus_object = WALK_RIG   # góc thấp lấy nét theo Linh

sc.render.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = 48
sc.eevee.use_raytracing = True
sc.eevee.volumetric_end = 250
# ---------------------------------------------------------------- cel-shade (skill blender-stylized-npr)
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "blender-stylized-npr", "scripts"))
import toon_setup  # noqa: E402
TOON = dict(lighting="scene", bands=2, shadow_tint=(0.50, 0.58, 0.85), softness=0.03, rim=0.08)
# gọi MỘT lần (gọi lại sẽ dựng lại node group và làm rơi dây của lần trước); viền chỉ giữ cho đá
# (lá là thẻ alpha: vỏ viền inverted-hull sẽ thành ô vuông tối)
allm = [o.name for c in (GRASS, FLOWER, PEBBLE, TREE, ROCK, TWIST, BUSH, LEAF, WALKER) for o in c.all_objects if o.type == "MESH"] + ["Terrain"]
for o in [o for o in WALKER.all_objects if o.type == 'MESH']:   # da MPFB là node group SSS, không có Principled: nối texture da vào Base Color để toon lấy màu
    for s in o.material_slots:
        nt = s.material.node_tree if s.material else None
        if nt and not any(n.type == "BSDF_PRINCIPLED" for n in nt.nodes):
            tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and "diffuse" in n.name.lower()), None) or \
                next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            if tex: nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            if not tex: bs.inputs["Base Color"].default_value = (0.62, 0.36, 0.25, 1)   # tông da (linear)
            nt.links.new(bs.outputs[0], out.inputs["Surface"])
print("@@TOON", toon_setup.run(objects=allm, outline=0.03, outline_color=(0.10, 0.07, 0.08), **TOON).get("outline"))
for n in allm:
    o = bpy.data.objects[n]
    if o.users_collection[0] is not ROCK and o.modifiers.get("NPR_Outline"):
        o.modifiers.remove(o.modifiers["NPR_Outline"])
for m in bpy.data.materials:   # giữ alpha (lá cắt) sau khi thay surface bằng toon
    nt = m.node_tree if m.use_nodes else None
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
    if bs and bs.inputs["Alpha"].is_linked and nt.nodes.get("NPR_toon"):
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        mx = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(bs.inputs["Alpha"].links[0].from_socket, mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(nt.nodes["NPR_toon"].outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = 67

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "anime_field.blend"))

if "clip" in sys.argv:
    # đoạn ngắn xem gió: 4 giây, 960x540, ít sample
    cname = sys.argv[sys.argv.index("clip") + 1]
    sc.camera = bpy.data.objects[cname]
    sc.frame_start, sc.frame_end = 1, 96
    sc.render.fps = 24; sc.render.resolution_percentage = 50; sc.eevee.taa_render_samples = 16
    sc.render.filepath = os.path.join(OUT, "clip_" + cname, "f_")
    bpy.ops.render.render(animation=True)

if "render" in sys.argv:
    import time
    os.makedirs(OUT, exist_ok=True)
    for c in SHOTS:
        sc.camera = c; t = time.time()
        sc.render.filepath = os.path.join(OUT, c.name + ".png")
        bpy.ops.render.render(write_still=True)
        print(f"@@T {c.name} {time.time() - t:.1f}s")
