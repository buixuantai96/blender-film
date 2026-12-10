"""Xuất cảnh anime_field.blend sang dự án raea (raea-compare/): cùng tài nguyên, cùng bố cục, cùng máy quay.

blender -b blend/anime_field.blend --python build/export_raea.py -- <thư mục dự án raea>
Blender Z-up -> glTF/Bevy Y-up: (x, y, z) -> (x, z, -y).
"""
import json
import math
import os
import shutil
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTP = sys.argv[sys.argv.index("--") + 1]
MEDIA = os.path.join(OUTP, "media"); os.makedirs(os.path.join(MEDIA, "models"), exist_ok=True)
QN = os.path.join(ROOT, "assets", "quaternius", "nature", "glTF")
sc = bpy.context.scene
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # Z-up -> Y-up
Ci = C.inverted()
r4 = lambda v: round(v, 4)  # noqa: E731


def yup(M):
    return C @ M @ Ci


def place(M):
    """ma trận Z-up -> {position, rotation (Euler XYZ kiểu three.js = Blender 'ZYX'), scale}"""
    loc, q, s = yup(M).decompose()
    e = q.to_euler("ZYX")
    return {"position": [r4(loc.x), r4(loc.y), r4(loc.z)], "rotation": [r4(e.x), r4(e.y), r4(e.z)],
            "scale": [r4(s.x), r4(s.y), r4(s.z)]}


# ---------------------------------------------------------------- vật thể rải (cỏ, hoa, cây, đá): ảnh tĩnh ở frame 1
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
F0, F1 = 1, int(os.environ.get("WALK_FRAMES", "96"))
CAMS = ["CAM_Wide", "CAM_Low", "CAM_Tree", "CAM_Path"]
views = []
for cn in CAMS:
    co = bpy.data.objects[cn]
    th = math.tan(math.atan(co.data.sensor_width / 2 / co.data.lens)) * 1.15
    views.append((co.matrix_world.inverted(), th, th * 9 / 16 * 1.3))
rig0 = bpy.data.objects["WALK_RIG"]
route = []
for f in range(F0, F1 + 1, 12):
    sc.frame_set(f); route.append(rig0.matrix_world.translation.copy())
sc.frame_set(1); dg = bpy.context.evaluated_depsgraph_get()


def seen(q):
    for Mv, th, tv in views:
        p = Mv @ q
        if p.z < -0.3 and -p.z < 150 and abs(p.x) < -p.z * th + 2 and abs(p.y) < -p.z * tv + 2:
            return True
    return any((q.xy - r.xy).length < 14 for r in route)     # quanh đường Linh đi: cho máy bám mặt
groups, leaf_objs = {}, set()
for inst in dg.object_instances:
    if not inst.is_instance: continue
    src = inst.object.original
    par = inst.parent.original.name if inst.parent else ""
    if par == "SC_Leaves": continue
    W = inst.matrix_world.copy()
    if not seen(W.translation): continue     # chỉ giữ những gì các máy quay thấy
    P = W @ src.matrix_world.inverted()          # bỏ biến đổi riêng của vật mẫu (glb tự mang nó)
    groups.setdefault(src.name, []).append(place(P))
for n in groups:
    for ext in (".gltf", ".bin"):
        shutil.copy(os.path.join(QN, n + ext), os.path.join(MEDIA, "models", n + ext))
for f in os.listdir(QN):
    if f.endswith(".png"): shutil.copy(os.path.join(QN, f), os.path.join(MEDIA, "models", f))
print("@@SCATTER", {k: len(v) for k, v in groups.items()})

# ---------------------------------------------------------------- mặt đất: màu đỉnh (cỏ xanh / đường đất)
T = bpy.data.objects["Terrain"]
me = T.data
pa = me.attributes.get("path")
col = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
for a in [a for a in me.color_attributes if a.name != "Col"]: pass   # xoá sau khi đọc xong mặt nạ path
import random  # noqa: E402
random.seed(3)
pw = [0.0] * len(me.vertices)
if pa is not None and pa.domain == "POINT":
    for i, d in enumerate(pa.data): pw[i] = d.color[0] if hasattr(d, "color") else d.value
elif pa is not None:
    for lp in me.loops: pw[lp.vertex_index] = pa.data[lp.index].color[0] if hasattr(pa.data[lp.index], "color") else pa.data[lp.index].value
print("@@PATHATTR", pa.domain if pa else None, max(pw))
for i, v in enumerate(me.vertices):
    w = min(1.0, max(0.0, pw[i]))
    n = 0.85 + 0.3 * random.random()
    g = (0.16 * n, 0.36 * n, 0.08 * n); d = (0.50, 0.37, 0.22)
    col.data[i].color = (*[g[k] * (1 - w) + d[k] * w for k in range(3)], 1)
for nm in [a.name for a in me.color_attributes if a.name != "Col"]:
    me.color_attributes.remove(me.color_attributes[nm])
me.color_attributes.active_color = me.color_attributes["Col"]
m = bpy.data.materials.new("M_TerrainVC"); nt = m.node_tree
ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Col"
nt.links.new(ca.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
me.materials.clear(); me.materials.append(m)
T.modifiers.clear()


def export(objs, path, anim=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.hide_set(False); o.hide_viewport = False; o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_animations=anim,
                              export_animation_mode="ACTIONS", export_force_sampling=True, export_apply=True,
                              export_yup=True, export_vertex_color="MATERIAL",
                              export_all_vertex_colors=False)


export([T], os.path.join(MEDIA, "models", "terrain.glb"))
if "terrain-only" in sys.argv: sys.exit(0)

# ---------------------------------------------------------------- lá bay: vị trí từng frame
leaves = {}
for f in range(F0, F1 + 1):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    per = {}
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original.name == "SC_Leaves":
            pl = place(inst.matrix_world)
            per.setdefault(inst.object.original.name, []).append(pl)
    for k, v in per.items(): leaves.setdefault(k, []).append(v)
leaf_info = {}
for k in leaves:
    o = bpy.data.objects[k]
    bc = o.active_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
    leaf_info[k] = [r4(bc[0]), r4(bc[1]), r4(bc[2])]
    lo = o.copy(); lo.data = o.data.copy(); sc.collection.objects.link(lo); lo.matrix_world = Matrix()
    export([lo], os.path.join(MEDIA, "models", k + ".glb"))
print("@@LEAVES", {k: len(v[0]) for k, v in leaves.items()})

# ---------------------------------------------------------------- nhân vật: đường đi (vị trí + hướng từng frame), clip tại chỗ
rig = bpy.data.objects["WALK_RIG"]
walk = []
for f in range(F0, F1 + 1):
    sc.frame_set(f)
    walk.append(place(rig.matrix_world))
fp = rig.constraints[0]; rig.constraints.remove(fp)
ad = rig.animation_data
for fc in list(ad.action.layers[0].strips[0].channelbags[0].fcurves):
    if not fc.data_path.startswith("pose.bones"):
        ad.action.layers[0].strips[0].channelbags[0].fcurves.remove(fc)
ad.action.name = "Walk"
rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0)
sc.frame_start, sc.frame_end = F0, F1
for o in bpy.data.collections["WALKER"].all_objects:   # bỏ toon, trả Principled (có texture) về output cho glTF
    for s in getattr(o, "material_slots", []):
        nt = s.material.node_tree if s.material else None
        bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) if nt else None
        if bs and out: nt.links.new(bs.outputs[0], out.inputs["Surface"])
wobjs = [o for o in bpy.data.collections["WALKER"].all_objects if o.type in ("ARMATURE", "MESH")]
export([rig] + [o for o in wobjs if o is not rig], os.path.join(MEDIA, "models", "walker.glb"), anim=True)

# ---------------------------------------------------------------- máy quay, mặt trời
cams = {}
for cn in CAMS:
    cam = bpy.data.objects[cn]
    pos = C.to_3x3() @ cam.matrix_world.translation
    fwd = (C.to_3x3() @ cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    hfov = 2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens)
    cams[cn] = {"position": [r4(v) for v in pos], "target": [r4(v) for v in pos + fwd * 10],
                "fov": r4(2 * math.atan(math.tan(hfov / 2) * 9 / 16))}
sun = bpy.data.objects["Sun"]
to_sun = (C.to_3x3() @ (sun.matrix_world.to_3x3() @ Vector((0, 0, 1)))).normalized()
scene = {
    "fps": 24, "frames": F1 - F0 + 1,
    "camera": cams["CAM_Low"], "cameras": cams,
    "sun": {"dir": [r4(v) for v in to_sun], "color": list(sun.data.color)},
    "scatter": groups, "walk": walk, "leafColor": leaf_info,
}
DATA = os.path.join(OUTP, "data"); os.makedirs(DATA, exist_ok=True)
json.dump(scene, open(os.path.join(DATA, "scene.json"), "w"), separators=(",", ":"))
json.dump(leaves, open(os.path.join(DATA, "leaves.json"), "w"), separators=(",", ":"))
shutil.copy(os.path.join(ROOT, "assets", "polyhaven", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr"),
            os.path.join(MEDIA, "sky.hdr"))
print("@@DONE", os.path.getsize(os.path.join(DATA, "scene.json")), os.path.getsize(os.path.join(DATA, "leaves.json")))
