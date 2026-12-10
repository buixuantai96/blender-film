"""Khối đá cho boss golem: mô hình Hunyuan nhiều mặt -> bản nhẹ + normal map bake, chuẩn hoá bán kính 1, tâm ở gốc.
blender -b --factory-startup --python build/bake_rock.py -- <rock_hy3d.glb> [số mặt] [cỡ ảnh]
Ra: game/public/assets/rock_boss.glb
"""
import os
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
SRC = a[0]; FACES = int(a[1]) if len(a) > 1 else 3000; TEX = int(a[2]) if len(a) > 2 else 2048
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "game", "public", "assets", "rock_boss.glb")
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
if len(meshes) > 1: bpy.ops.object.join()
lo = bpy.context.view_layer.objects.active; lo.name = "Rock"
for o in list(bpy.data.objects):
    if o is not lo: bpy.data.objects.remove(o)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
vs = [v.co.copy() for v in lo.data.vertices]
c = sum(vs, Vector()) / len(vs)
R = max((v - c).length for v in vs)
for v in lo.data.vertices: v.co = (v.co - c) / R            # tâm ở gốc, bán kính ngoài = 1
lo.data.update()
print("@@RAW", len(lo.data.polygons), "R", round(R, 3))

hi = lo.copy(); hi.data = lo.data.copy(); hi.name = "RockHi"; sc.collection.objects.link(hi)
d = lo.modifiers.new("dec", "DECIMATE"); d.ratio = min(1.0, FACES / len(lo.data.polygons))
bpy.context.view_layer.objects.active = lo; bpy.ops.object.modifier_apply(modifier="dec")
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True); bpy.ops.object.shade_smooth()
print("@@FACES", len(lo.data.polygons))

mat = lo.data.materials[0]; nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
nmap = next((n for n in nt.nodes if n.type == "NORMAL_MAP"), None)
if nmap is None:
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
old = nmap.inputs["Color"].links[0].from_node if nmap.inputs["Color"].links else None
bimg = bpy.data.images.new("rock_normal", TEX, TEX, alpha=False); bimg.colorspace_settings.name = "Non-Color"
tnode = nt.nodes.new("ShaderNodeTexImage"); tnode.image = bimg
for n in nt.nodes: n.select = False
tnode.select = True; nt.nodes.active = tnode
sc.render.engine = "CYCLES"; sc.cycles.samples = 1; sc.cycles.device = "CPU"
hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.02, max_ray_distance=0.08, margin=16,
                    normal_space="TANGENT")
nt.links.new(tnode.outputs["Color"], nmap.inputs["Color"])
if old: nt.nodes.remove(old)
bimg.pack()
bpy.data.objects.remove(hi)
for img in bpy.data.images:
    if img.size[0] > TEX: img.scale(TEX, TEX)
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_image_format="WEBP", export_image_quality=88, export_yup=True)
print("@@EXPORT", OUT, round(os.path.getsize(OUT) / 1e6, 2), "MB")
