"""Hoàn thiện mô hình đồ vật gen bằng AI (lưới trắng): co về kích thước khối gốc, giảm lưới, tô vật liệu đá + rêu theo pháp tuyến.
blender -b --factory-startup --python build/gen_prop_finish.py -- <tên> <glb vào> [số mặt]
-> assets/tripo/output/<tên>.glb và <tên>_compare.png (khối | AI từ khối | AI từ concept)
"""
import bpy, json, sys, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
NAME, SRC = a[0], a[1]; FACES = int(a[2]) if len(a) > 2 else 20000
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "tripo"))
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

def load(p):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    extra = [o.name for o in new if o.type != "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for nm in extra:
        if nm in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[nm])
    return ob

def fit(ob, H, x):
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector([min(p[i] for p in bb) for i in range(3)]); hi = Vector([max(p[i] for p in bb) for i in range(3)])
    s = H / (hi.z - lo.z); ob.scale = (s, s, s)
    ob.location = Vector((x, 0, 0)) - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) * s
    bpy.context.view_layer.update()
    return [round(v * s, 3) for v in (hi - lo)]

d = json.load(open(os.path.join(R, "input", NAME, "dims.json")))
blk = load(os.path.join(R, "input", NAME, NAME + "_blockout.glb")); fit(blk, d["height"], -1.6)
raw_path = os.path.join(R, "output", NAME + "_hunyuan.glb")
raw = load(raw_path) if os.path.exists(raw_path) else None
if raw: fit(raw, d["height"], 0.0)
ob = load(SRC); n0 = len(ob.data.polygons)
dm = ob.modifiers.new("dec", "DECIMATE"); dm.ratio = min(1.0, FACES / n0)
bpy.context.view_layer.objects.active = ob; bpy.ops.object.modifier_apply(modifier="dec")
bpy.ops.object.shade_auto_smooth(angle=0.6)
size = fit(ob, d["height"], 0.0)
bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
print("@@", NAME, "faces", n0, "->", len(ob.data.polygons), "size", size, "target", d)

if os.environ.get("KEEP_MAT"):
    # mô hình đã có texture (HY 3D Global): giữ vật liệu gốc, chỉ co kích thước + giảm lưới
    sc = bpy.context.scene; blk.hide_render = True
    if raw: raw.hide_render = True
    for o in list(bpy.data.objects):
        if o not in (ob, blk, raw): bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(R, "output", NAME + ".glb"), use_selection=True, export_apply=True)
    import math as M
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = 800; sc.render.resolution_y = 900
    sc.world = sc.world or bpy.data.worlds.new("W"); bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.78, 0.84, 0.9, 1); bg.inputs["Strength"].default_value = 0.6
    sc.view_settings.view_transform = "Standard"
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 2.6; sun.rotation_euler = (0.85, 0.15, 0.6)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    H = d["height"]; ext = max(H, d["width"], d["depth"])
    for i, ang in enumerate((-0.55, 2.3)):
        cam.location = (M.sin(ang) * ext * 2.6, -M.cos(ang) * ext * 2.6, H * 0.9 + 0.3)
        cam.rotation_euler = (Vector((0, 0, H * 0.45)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(R, "output", f"{NAME}_baked{i}.png"); bpy.ops.render.render(write_still=True)
    raise SystemExit

# ---- vật liệu theo concept: đá xám ấm có vết nứt + bẩn ở khe, rêu loang trên mặt ngửa, cửa sổ giấy sáng cam
m = bpy.data.materials.new(NAME + "_mat"); nt = m.node_tree; N = nt.nodes; L = nt.links
bs = N["Principled BSDF"]; bs.inputs["Roughness"].default_value = 0.9


def node(t, **kw):
    n = N.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n


def ramp(stops, interp="LINEAR"):
    r = node("ShaderNodeValToRGB"); r.color_ramp.interpolation = interp; el = r.color_ramp.elements
    while len(el) < len(stops): el.new(0)
    for e, (p, c) in zip(el, stops): e.position = p; e.color = (*c, 1)
    return r


def op(kind, a, b=None, clamp=True):
    n = node("ShaderNodeMath", operation=kind); n.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: L.new(x, n.inputs[i])
    return n.outputs[0]


tc = node("ShaderNodeTexCoord"); geo = node("ShaderNodeNewGeometry")
nrm = node("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], nrm.inputs[0])
gen = node("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], gen.inputs[0])


def noise(scale, detail=4, rough=0.55):
    n = node("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough; L.new(tc.outputs["Object"], n.inputs["Vector"]); return n.outputs["Fac"]


ao = node("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.08
# đá: hai tông xám ấm theo noise lớn, vân nhỏ, khe tối theo AO, vết nứt voronoi
stone = ramp([(0.35, (0.26, 0.26, 0.26)), (0.65, (0.44, 0.43, 0.41))]); L.new(noise(4), stone.inputs[0])
grain = op("MULTIPLY", op("SUBTRACT", noise(40, 6, 0.7), 0.5, False), 0.25, False)
vor = node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE"); vor.inputs["Scale"].default_value = 5
L.new(tc.outputs["Object"], vor.inputs["Vector"])
crack = op("MULTIPLY", op("LESS_THAN", vor.outputs["Distance"], 0.016), op("GREATER_THAN", noise(2.5, 2), 0.56))
dark = op("ADD", op("MULTIPLY", crack, 0.45), op("MULTIPLY", op("SUBTRACT", 1.0, ao.outputs["AO"]), 0.6))
shade = op("SUBTRACT", op("ADD", 1.0, grain, False), dark)
cm = node("ShaderNodeCombineColor")
for i in range(3): L.new(shade, cm.inputs[i])
sc_stone = node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); sc_stone.inputs["Factor"].default_value = 1
L.new(stone.outputs["Color"], sc_stone.inputs["A"]); L.new(cm.outputs[0], sc_stone.inputs["B"])
# rêu: mặt ngửa x mảng noise lớn, rìa lởm chởm bằng noise nhỏ
up = op("GREATER_THAN", nrm.outputs["Z"], 0.55)
patch = op("GREATER_THAN", op("ADD", noise(2.2, 3, 0.5), op("MULTIPLY", noise(25, 4), 0.25, False), False), 0.68)
moss_m = op("MULTIPLY", up, patch)
moss_c = ramp([(0.3, (0.20, 0.36, 0.06)), (0.7, (0.46, 0.66, 0.14))]); L.new(noise(18, 5), moss_c.inputs[0])
col = node("ShaderNodeMix", data_type="RGBA"); L.new(moss_m, col.inputs["Factor"])
L.new(sc_stone.outputs["Result"], col.inputs["A"]); L.new(moss_c.outputs["Color"], col.inputs["B"])
# cửa sổ: giữa mỗi mặt của hộp đèn. WIN = "z0,z1,nửa rộng" (z theo tỉ lệ chiều cao, nửa rộng theo m)
WZ = [float(x) for x in os.environ.get("WIN", "0.49,0.60,0.08").split(",")]
band = op("MULTIPLY", op("GREATER_THAN", gen.outputs["Z"], WZ[0]), op("LESS_THAN", gen.outputs["Z"], WZ[1]))
side = op("LESS_THAN", op("ABSOLUTE", nrm.outputs["Z"]), 0.3)
ob_xyz = node("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], ob_xyz.inputs[0])
lat = op("MINIMUM", op("ABSOLUTE", ob_xyz.outputs["X"]), op("ABSOLUTE", ob_xyz.outputs["Y"]))
win = op("MULTIPLY", op("MULTIPLY", band, side), op("LESS_THAN", lat, WZ[2]))
fin = node("ShaderNodeMix", data_type="RGBA"); L.new(win, fin.inputs["Factor"])
L.new(col.outputs["Result"], fin.inputs["A"]); fin.inputs["B"].default_value = (0.95, 0.55, 0.12, 1)
L.new(fin.outputs["Result"], bs.inputs["Base Color"])
em = node("ShaderNodeMix", data_type="RGBA"); L.new(win, em.inputs["Factor"]); em.inputs["A"].default_value = (0, 0, 0, 1)
em.inputs["B"].default_value = (1.0, 0.5, 0.1, 1); L.new(em.outputs["Result"], bs.inputs["Emission Color"])
bs.inputs["Emission Strength"].default_value = 0.9
ob.data.materials.clear(); ob.data.materials.append(m)

sc = bpy.context.scene
blk.hide_render = True
if raw: raw.hide_render = True
ob.location = (0, 0, 0)


def setup_view():
    sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x = 800; sc.render.resolution_y = 900
    sc.world = sc.world or bpy.data.worlds.new("W"); bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.78, 0.84, 0.9, 1); bg.inputs["Strength"].default_value = 0.45
    sc.view_settings.view_transform = "Standard"
    if "sun" not in bpy.data.objects:
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
        sun.data.energy = 2.6; sun.data.color = (1, 0.95, 0.85); sun.rotation_euler = (0.85, 0.15, 0.6)
        cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
        cam.data.lens = 50


def render_views(tag):
    import math as M
    setup_view(); cam = sc.camera; H = d["height"]
    for i, ang in enumerate((-0.55, 2.3)):
        cam.location = (M.sin(ang) * 3.0, -M.cos(ang) * 3.0, H * 1.1)
        cam.rotation_euler = (Vector((0, 0, H * 0.5)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(R, "output", f"{NAME}_{tag}{i}.png"); bpy.ops.render.render(write_still=True)


if os.environ.get("PREVIEW_ONLY"):
    render_views("view"); raise SystemExit

# ---- bake màu (base + emission) ra texture để GLB/raea mang theo được
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004); bpy.ops.object.mode_set(mode="OBJECT")
RES = 2048


def bake(kind, name):
    img = bpy.data.images.new(name, RES, RES); tn = N.new("ShaderNodeTexImage"); tn.image = img
    for n in N: n.select = False
    tn.select = True; N.active = tn
    sc.render.engine = "CYCLES"; sc.cycles.samples = 16; sc.cycles.device = "CPU"
    sc.render.bake.margin = 8; sc.render.bake.use_pass_direct = False; sc.render.bake.use_pass_indirect = False
    bpy.ops.object.bake(type=kind, pass_filter={"COLOR"} if kind == "DIFFUSE" else set())
    img.filepath_raw = os.path.join(R, "output", name + ".png"); img.file_format = "PNG"; img.save()
    N.remove(tn); return img


img_col = bake("DIFFUSE", NAME + "_basecolor")
img_em = bake("EMIT", NAME + "_emission")
baked = bpy.data.materials.new(NAME); baked.use_nodes = True
bn = baked.node_tree.nodes; bl = baked.node_tree.links; bb = bn["Principled BSDF"]; bb.inputs["Roughness"].default_value = 0.9
t1 = bn.new("ShaderNodeTexImage"); t1.image = img_col; bl.new(t1.outputs["Color"], bb.inputs["Base Color"])
t2 = bn.new("ShaderNodeTexImage"); t2.image = img_em; bl.new(t2.outputs["Color"], bb.inputs["Emission Color"])
bb.inputs["Emission Strength"].default_value = 0.9
ob.data.materials.clear(); ob.data.materials.append(baked)
bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(R, "output", NAME + ".glb"), use_selection=True, export_apply=True)
render_views("baked")
