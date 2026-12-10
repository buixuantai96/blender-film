"""LOOKDEV cảnh cánh đồng: áp style frame (assets/nanobanana/output/S1-S6.png) lên previz.

Chạy SAU build/previz_field.py trong cùng phiên Blender (giữ nguyên bố cục, máy quay, động tác):
  PROPS=gen blender -b --factory-startup --python build/previz_field.py --python build/lookdev_field.py -- stills
Thay:
  - cây khối -> cây Quaternius (CC0) cùng vị trí; cây đỏ -> TwistedTree lá nhuộm đỏ
  - nền -> cỏ vàng-xanh olive + rải cỏ/hoa/bụi bằng Geometry Nodes; đường đất vàng ấm
  - hình nộm -> Linh (VRoid Sendagaya Shino, CC0) retarget từ chính rig previz từng frame
  - Workbench -> EEVEE cel-shade (toon_setup), trời HDRI, nắng ấm, sương xa
Bảng màu đo từ style frame (sRGB): cỏ gần ~(110,122,58), đường (150-197,140-164,89-106), lá đỏ (168,54,35),
trời đỉnh (82,156,195), đồi xa xanh lơ (89,119,92).
-> blend/lookdev_field.blend, review/lookdev/S1..S6.png (stills), review/lookdev/f_####.png (render)
"""
import glob
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
QN = os.path.join(ROOT, "assets", "quaternius", "nature", "glTF")
HDRI = os.path.join(ROOT, "assets", "polyhaven", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")
VRM = os.path.join(ROOT, "assets", "vroid", "sendagaya_shino", "Sendagaya Shino.vrm")
OUT = os.path.join(ROOT, "review", "lookdev")
sc = bpy.context.scene
STILLS = {"S1": 48, "S2": 144, "S3": 240, "S4": 336, "S5": 450, "S6": 560}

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


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


def lin(c):
    c = np.array(c, float) / 255
    return tuple(float(v) for v in np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


# ---------------------------------------------------------------- 1. Linh thay hình nộm (làm trước khi có cỏ: frame_set còn nhẹ)
import vroid_walker as vw  # noqa: E402

PRE = bpy.data.objects["Linh_Previz"]
for o in PRE.children: o.hide_render = True; o.hide_viewport = True
CHAR = bpy.data.collections.new("LINH"); sc.collection.children.link(CHAR)
cobjs = vw._import(VRM, CHAR)
LINH = next(o for o in cobjs if o.type == "ARMATURE"); LINH.name = "Linh"
ratio = vw.retarget(PRE, LINH, sc, (1, 601), 1, 600)
print("@@RETARGET ratio", round(ratio, 3), "world-scale", round(ratio / 0.9, 3))
# ngồi: động tác UAL dạng gối rộng -> khép đùi vào (xoay quanh trục trước-sau qua khớp hông, chiều làm gối gần đường giữa)
from mathutils import Matrix  # noqa: E402


def close_legs(f0, f1, deg):
    pbs = LINH.pose.bones
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        mid = pbs["J_Bip_C_Hips"].head.x
        for side in "LR":
            pb = pbs[f"J_Bip_{side}_UpperLeg"]; knee = pbs[f"J_Bip_{side}_LowerLeg"]
            h = pb.head.copy(); d0 = abs(knee.head.x - mid); m0 = pb.matrix.copy(); best = None
            for sgn in (1, -1):
                pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(sgn * deg), 4, "Y") @ Matrix.Translation(-h) @ m0
                bpy.context.view_layer.update()
                dd = abs(knee.head.x - mid)
                if best is None or dd < best[0]: best = (dd, pb.matrix.copy())
            pb.matrix = best[1]; bpy.context.view_layer.update()
            pb.keyframe_insert("rotation_quaternion", frame=f)
            # vạt váy trước gắn vào đùi nên bị nâng ngang theo đùi: gập xuống cho rủ che khe giữa hai đùi
            sk = pbs.get(f"J_Sec_{side}_SkirtFront"); end = pbs.get(f"J_Sec_{side}_SkirtFront_end")
            if not (sk and end): continue
            h = sk.head.copy(); m0 = sk.matrix.copy(); best = None
            for sgn in (1, -1):
                sk.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(sgn * skirt), 4, "X") @ Matrix.Translation(-h) @ m0
                bpy.context.view_layer.update()
                if best is None or end.head.z < best[0]: best = (end.head.z, sk.matrix.copy())
            sk.matrix = best[1]; bpy.context.view_layer.update()
            sk.keyframe_insert("rotation_quaternion", frame=f)


skirt = 55
close_legs(447, 600, 22)
# gốc Linh = gốc hình nộm, xoay thêm 180° (VRM nhìn +Y, UAL nhìn -Y). Key từng frame (constraint Copy Rotation bỏ qua góc riêng)
LINH.rotation_mode = "XYZ"
for f in range(1, 601):
    sc.frame_set(f)
    LINH.location = PRE.matrix_world.translation; LINH.rotation_euler = (0, 0, PRE.matrix_world.to_euler().z + math.pi)
    LINH.keyframe_insert("location", frame=f); LINH.keyframe_insert("rotation_euler", frame=f)
ALPHA = ("Eye", "FaceEyeline", "FaceEyelash", "FaceBrow", "FaceMouth", "HAIR")
for m in {s.material for o in cobjs if o.type == "MESH" for s in o.material_slots if s.material}:
    if not m.node_tree or not any(k in m.name for k in ALPHA): continue
    nt = m.node_tree; bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if bs and tex and not bs.inputs["Alpha"].is_linked: nt.links.new(tex.outputs["Alpha"], bs.inputs["Alpha"])
    m.surface_render_method = "BLENDED" if ("Highlight" in m.name or "Extra" in m.name) else "DITHERED"

# S6: khung như style frame (ngang ngực, cắt ở đùi), máy cao hơn previz để không nhìn từ dưới lên váy
C6 = bpy.data.objects["S6_CloseSit"]; C6.animation_data_clear(); C6.data.lens = 65   # cận trung từ eo trở lên (váy mẫu VRoid hở khi ngồi)
Bn = bpy.data.objects["wooden_bench"].location; sz = Bn.z + 0.95
for f, lo, lk in ((505, (Bn.x - 0.5, Bn.y - 3.0, sz + 0.26), (Bn.x, Bn.y, sz + 0.08)),
                  (600, (Bn.x - 0.35, Bn.y - 2.3, sz + 0.24), (Bn.x, Bn.y, sz + 0.12))):
    C6.location = lo; C6.rotation_euler = (Vector(lk) - Vector(lo)).to_track_quat("-Z", "Y").to_euler()
    C6.keyframe_insert("location", frame=f); C6.keyframe_insert("rotation_euler", frame=f)
for fc in C6.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

# ---------------------------------------------------------------- 2. nền: cỏ olive, đường đất ấm
T = bpy.data.objects["Terrain"]
me = T.data
co = np.array([v.co[:] for v in me.vertices]) + np.array([0, 10, 0])   # grid đặt ở (0,10,0)
xy = co[:, :2]
pd = np.minimum(seg_dist(xy, PATH), seg_dist(xy, BRANCH))
nz = np.array([noise.noise(Vector((x / 9, y / 9, 1.7))) for x, y in xy])
masks = {
    "w_grass": smooth(1.2, 2.2, pd) * (1 - smooth(30, 50, pd)),
    "w_grass_far": smooth(30, 50, pd),
    "w_flower": smooth(1.6, 3.0, pd) * smooth(0.0, 0.3, nz) * (1 - smooth(18, 28, pd)),
    "w_bush": smooth(2.5, 4.0, pd) * (1 - smooth(9, 14, pd)) * smooth(0.0, 0.3, -nz),
    "w_edge": smooth(0.9, 1.4, pd) * (1 - smooth(1.4, 2.4, pd)),
    "w_path": 1 - smooth(0.6, 1.2, pd),
}
for name, w in masks.items():
    a = me.attributes.new(name, "FLOAT", "POINT"); a.data.foreach_set("value", w.astype(np.float32))


def noise_ramp(nt, scale, c0, c1, detail=3.0):
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); nzn = N.new("ShaderNodeTexNoise")
    nzn.inputs["Scale"].default_value = scale; nzn.inputs["Detail"].default_value = detail
    L.new(tc.outputs["Object"], nzn.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c0, 1); ramp.color_ramp.elements[1].color = (*c1, 1)
    L.new(nzn.outputs["Fac"], ramp.inputs["Fac"])
    return ramp.outputs["Color"]


g = bpy.data.materials["ground"]; bs = principled(g); bs.inputs["Roughness"].default_value = 1.0
g.node_tree.links.new(noise_ramp(g.node_tree, 0.06, lin((92, 112, 44)), lin((128, 134, 62))), bs.inputs["Base Color"])
d = bpy.data.materials["dirt"]; bs = principled(d); bs.inputs["Roughness"].default_value = 1.0
d.node_tree.links.new(noise_ramp(d.node_tree, 1.5, lin((160, 128, 80)), lin((200, 168, 112))), bs.inputs["Base Color"])

# ---------------------------------------------------------------- 3. cây Quaternius thay cây khối
LIB = bpy.data.collections.new("LIB_Quaternius"); sc.collection.children.link(LIB)


def lib(pattern):
    return sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(QN, pattern + ".gltf")))


def load(names, tag):
    c = bpy.data.collections.new("Q_" + tag); LIB.children.link(c)
    for n in names:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(QN, n + ".gltf"))
        for o in set(bpy.data.objects) - before:
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o); o.location = (0, 0, 0)
    return c


def sub(name, objs):
    c = bpy.data.collections.new(name); LIB.children.link(c)
    for o in objs: c.objects.link(o)
    return c


def top(c):
    return max((o.matrix_world @ Vector(b)).z for o in c.all_objects if o.type == "MESH" for b in o.bound_box)


GRASS = load(lib("Grass_*"), "Grass")
FLOWER = load(lib("Flower_*") + ["Clover_1", "Clover_2"], "Flower")
BUSH = load(["Bush_Common", "Bush_Common_Flowers", "Fern_1"], "Bush")
BROAD = load(lib("CommonTree_*"), "Broad")
PINE = load(lib("Pine_*"), "Pine")
TWIST = load(["TwistedTree_2"], "Twist")
for lc in sc.view_layers[0].layer_collection.children:
    if lc.name == "LIB_Quaternius": lc.exclude = True
# mỗi mẫu cây một collection để đặt riêng
broad = [sub("T_" + o.name, [o]) for o in BROAD.objects if o.type == "MESH"]
pine = [sub("T_" + o.name, [o]) for o in PINE.objects if o.type == "MESH"]

# vị trí cây khối: chạy lại đúng thuật toán (cùng seed) của previz_field.py
random.seed(11)
trees, tries = [], 0
while len(trees) < 170 and tries < 20000:
    tries += 1
    x, y = random.uniform(-90, 100), random.uniform(-50, 110)
    p = min(seg_dist(np.array([[x, y]]), PATH)[0], seg_dist(np.array([[x, y]]), BRANCH)[0])
    if p < 12 or (Vector((x, y)) - HERO.xy).length < 12: continue
    if noise.noise(Vector((x / 9, y / 9, 1.7))) > -0.05 and p < 35: continue
    trees.append((x, y))
for o in [o for o in sc.objects if o.name.startswith(("Trees_Blockout", "HeroTree"))]: bpy.data.objects.remove(o)


def put(coll, x, y, h, rz=None, sink=0.15):
    e = bpy.data.objects.new(coll.name + "_i", None); e.instance_type = "COLLECTION"; e.instance_collection = coll
    s = h / top(coll)
    e.location = (x, y, height(x, y) - sink); e.scale = (s, s, s)
    e.rotation_euler.z = random.uniform(0, math.tau) if rz is None else rz
    sc.collection.objects.link(e)
    return e


for i, (x, y) in enumerate(trees):
    s = random.uniform(0.8, 1.4)
    if i % 2: put(random.choice(pine), x, y, 10.0 * s)
    else: put(random.choice(broad), x, y, 8.5 * s)

# cây đỏ: TwistedTree, lá nhuộm đỏ-cam (giữ độ sáng tối của texture lá)
for m in {s.material for o in TWIST.objects if o.type == "MESH" for s in o.material_slots if s.material}:
    if "Leaves" not in m.name: continue
    nt = m.node_tree; bs = principled(m)
    ln = bs.inputs["Base Color"].links[0]; src = ln.from_socket
    bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(src, bw.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*lin((110, 22, 16)), 1)
    ramp.color_ramp.elements[1].position = 0.6; ramp.color_ramp.elements[1].color = (*lin((214, 92, 44)), 1)
    nt.links.new(bw.outputs[0], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
for m in {s.material for o in TWIST.objects if o.type == "MESH" for s in o.material_slots if s.material}:
    if "Bark" not in m.name: continue          # vỏ cây nâu ấm như style frame (texture gốc quá tối)
    nt = m.node_tree; bs = principled(m); src = bs.inputs["Base Color"].links[0].from_socket
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
    nt.links.new(src, mx.inputs[6]); mx.inputs[7].default_value = (*lin((255, 214, 170)), 1)
    br = nt.nodes.new("ShaderNodeBrightContrast"); br.inputs["Bright"].default_value = 0.12
    nt.links.new(mx.outputs[2], br.inputs["Color"]); nt.links.new(br.outputs["Color"], bs.inputs["Base Color"])
hz = height(HERO.x, HERO.y)
hero = put(TWIST, HERO.x + 0.6, HERO.y + 1.2, 11.0, rz=0.6, sink=0.3); hero.name = "HeroTree"

# ---------------------------------------------------------------- 4. rải cỏ / hoa / bụi (GN), có gió nhẹ


def sock(node, name, out=False):
    return next(s for s in (node.outputs if out else node.inputs) if s.name == name and s.enabled)


def add_wind(ng, src, dst, amp, freq=0.12, speed=0.9):
    N, L = ng.nodes, ng.links
    st = N.new("GeometryNodeInputSceneTime"); pos = N.new("GeometryNodeInputPosition")
    mt = N.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; mt.inputs[1].default_value = speed
    L.new(sock(st, "Seconds", True), mt.inputs[0])
    off = N.new("ShaderNodeCombineXYZ"); L.new(mt.outputs[0], off.inputs["X"]); L.new(mt.outputs[0], off.inputs["Z"])
    sv = N.new("ShaderNodeVectorMath"); sv.operation = "SCALE"; sock(sv, "Scale").default_value = freq
    L.new(pos.outputs[0], sv.inputs[0])
    ad = N.new("ShaderNodeVectorMath"); ad.operation = "ADD"
    L.new(sv.outputs[0], ad.inputs[0]); L.new(off.outputs[0], ad.inputs[1])
    nzn = N.new("ShaderNodeTexNoise"); nzn.inputs["Scale"].default_value = 1.0; nzn.inputs["Detail"].default_value = 1.0
    L.new(ad.outputs[0], nzn.inputs["Vector"])
    sb = N.new("ShaderNodeVectorMath"); sb.operation = "SUBTRACT"; sb.inputs[1].default_value = (0.5, 0.40, 0.5)
    L.new(nzn.outputs["Color"], sb.inputs[0])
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
    dp = N.new("GeometryNodeDistributePointsOnFaces"); dp.distribute_method = "RANDOM"; dp.inputs["Seed"].default_value = seed
    L.new(oi.outputs["Geometry"], dp.inputs["Mesh"]); L.new(mul.outputs[0], sock(dp, "Density"))
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    ri = N.new("FunctionNodeRandomValue"); ri.data_type = "INT"
    sock(ri, "Min").default_value = 0; sock(ri, "Max").default_value = len(coll.objects) - 1; sock(ri, "Seed").default_value = seed + 1
    rr = N.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"
    sock(rr, "Min").default_value = (-tilt, -tilt, 0); sock(rr, "Max").default_value = (tilt, tilt, 6.283); sock(rr, "Seed").default_value = seed + 2
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
    sock(rs, "Min").default_value = smin; sock(rs, "Max").default_value = smax; sock(rs, "Seed").default_value = seed + 3
    ip = N.new("GeometryNodeInstanceOnPoints")
    L.new(sock(dp, "Points", True), ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"])
    ip.inputs["Pick Instance"].default_value = True
    L.new(sock(ri, "Value", True), ip.inputs["Instance Index"]); L.new(sock(rr, "Value", True), ip.inputs["Rotation"])
    L.new(sock(rs, "Value", True), ip.inputs["Scale"])
    if wind: add_wind(ng, ip.outputs["Instances"], out.inputs[0], wind)
    else: L.new(ip.outputs["Instances"], out.inputs[0])
    holder = bpy.data.objects.new("SC_" + name, bpy.data.meshes.new("SC_" + name)); sc.collection.objects.link(holder)
    holder.modifiers.new("scatter", "NODES").node_group = ng
    return holder


scatter("Grass", GRASS, "w_grass", 14.0, 0.09, 0.17, 1, tilt=0.15, wind=0.5)   # cỏ thấp, dày: style frame là thảm cỏ mịn
scatter("Flowers", FLOWER, "w_flower", 1.2, 0.12, 0.2, 3, tilt=0.15, wind=0.45)
scatter("Bushes", BUSH, "w_bush", 0.06, 0.35, 0.6, 4, wind=0.08)
scatter("Edge", GRASS, "w_edge", 6.0, 0.08, 0.15, 7, tilt=0.25, wind=0.45)

# ---------------------------------------------------------------- 5. trời, nắng, sương xa
w = bpy.data.worlds.new("W_Sky"); sc.world = w
wn, wl = w.node_tree.nodes, w.node_tree.links
env = wn.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(HDRI)
mp = wn.new("ShaderNodeMapping"); tc = wn.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value[2] = math.radians(200)
dr = mp.inputs["Rotation"].driver_add("default_value", 2).driver; dr.expression = f"{math.radians(200)} + frame*0.0007"
wl.new(tc.outputs["Generated"], mp.inputs["Vector"]); wl.new(mp.outputs["Vector"], env.inputs["Vector"])
hs = wn.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 1.35   # trời anime xanh đậm hơn HDRI thật
wl.new(env.outputs["Color"], hs.inputs["Color"])
wl.new(hs.outputs["Color"], wn["Background"].inputs["Color"]); wn["Background"].inputs["Strength"].default_value = 1.0

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.4; sun.data.color = (1.0, 0.92, 0.78); sun.data.angle = math.radians(2)
sun.rotation_euler = (math.radians(50), 0, math.radians(340))    # nắng chiếu từ sau-trái máy (máy phần lớn nhìn +Y): mặt nhân vật, thân cây được sáng
sc.collection.objects.link(sun)

haze = bpy.data.materials.new("M_Haze"); hn = haze.node_tree.nodes
hn.remove(hn["Principled BSDF"])
pv = hn.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value = 0.0018
pv.inputs["Color"].default_value = (0.55, 0.75, 1.0, 1)
haze.node_tree.links.new(pv.outputs[0], hn["Material Output"].inputs["Volume"])
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 10, 20)); hzo = bpy.context.object
hzo.name = "Haze"; hzo.scale = (220, 220, 40); hzo.data.materials.append(haze)

# ---------------------------------------------------------------- 6. cel-shade + viền
sc.render.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = 32
sc.eevee.use_raytracing = True
sc.eevee.volumetric_end = 250
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "blender-stylized-npr", "scripts"))
import toon_setup  # noqa: E402

veg = [o.name for c in (GRASS, FLOWER, BUSH, BROAD, PINE, TWIST) for o in c.all_objects if o.type == "MESH"]
props = [o.name for n in ("stone_lantern", "wooden_signpost", "wooden_bench") for o in bpy.data.objects[n].children_recursive
         if o.type == "MESH"]
linh = [o.name for o in CHAR.all_objects if o.type == "MESH"]
allm = veg + props + ["Terrain", "Path", "Branch"]   # Linh giữ vật liệu VRoid gốc (toon làm hỏng alpha tóc/mắt)
for o in []:     # vật liệu VRoid không có Principled: nối texture vào Base Color
    for s in o.material_slots:
        nt = s.material.node_tree if s.material else None
        if nt and not any(n.type == "BSDF_PRINCIPLED" for n in nt.nodes):
            tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
            bsn = nt.nodes.new("ShaderNodeBsdfPrincipled")
            if tex: nt.links.new(tex.outputs["Color"], bsn.inputs["Base Color"])
            outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            nt.links.new(bsn.outputs[0], outn.inputs["Surface"])
TOON = dict(lighting="scene", bands=2, shadow_tint=(0.50, 0.58, 0.85), softness=0.03, rim=0.06)
print("@@TOON", toon_setup.run(objects=allm, outline=0.012, outline_color=(0.16, 0.11, 0.09), **TOON).get("outline"))
keep_outline = set(props)
for n in allm:
    o = bpy.data.objects[n]
    if n not in keep_outline and o.modifiers.get("NPR_Outline"): o.modifiers.remove(o.modifiers["NPR_Outline"])
for n in linh:   # viền nhân vật mảnh hơn đồ vật
    md = bpy.data.objects[n].modifiers.get("NPR_Outline")
    if md and hasattr(md, "thickness"): md.thickness = -0.004 if md.thickness < 0 else 0.004
for m in bpy.data.materials:   # giữ alpha (lá cắt, mi mắt, tóc) sau khi thay surface bằng toon
    nt = m.node_tree if m.use_nodes else None
    bsn = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
    if bsn and bsn.inputs["Alpha"].is_linked and nt.nodes.get("NPR_toon"):
        outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        mx = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(bsn.inputs["Alpha"].links[0].from_socket, mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(nt.nodes["NPR_toon"].outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], outn.inputs["Surface"])
        if m.surface_render_method != "BLENDED": m.surface_render_method = "DITHERED"
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = 50

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "lookdev_field.blend"))
os.makedirs(OUT, exist_ok=True)
if "stills" in sys.argv:
    import time
    for name, f in STILLS.items():
        t = time.time(); sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
        print(f"@@STILL {name} f{f} {time.time() - t:.1f}s")
if "render" in sys.argv:
    # cả đoạn: ít sample hơn khung tĩnh; bỏ qua frame đã có để chạy lại được nếu bị ngắt
    sc.eevee.taa_render_samples = int(os.environ.get("SAMPLES", "16"))
    sc.render.use_overwrite = False; sc.render.use_placeholder = True
    sc.render.filepath = os.path.join(OUT, "f_")
    bpy.ops.render.render(animation=True)
print("@@LOOKDEV DONE")
