"""Ảnh đầu vào cho Tripo (image/multiview-to-3D) của nhân vật Linh: mẫu VRoid Sendagaya Shino (CC0) ở tư thế A-pose.

A-pose (tay dang chéo ~45°, chân hơi tách) để mô hình Tripo trả về gắn khung xương được.
blender -b --factory-startup --python build/tripo_character_input.py
-> assets/tripo/input/character_linh/{front,right,back,left,three_quarter}.png, prompt.txt, dims.json
"""
import json
import math
import os
import shutil
import tempfile

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VRM = os.path.join(ROOT, "assets", "vroid", "sendagaya_shino", "Sendagaya Shino.vrm")
D = os.path.join(ROOT, "assets", "tripo", "input", "character_linh"); os.makedirs(D, exist_ok=True)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
tmp = os.path.join(tempfile.gettempdir(), "linh_vrm.glb"); shutil.copy(VRM, tmp)
bpy.ops.import_scene.gltf(filepath=tmp)
for o in list(bpy.data.objects):
    if o.name.startswith("Icosphere"): bpy.data.objects.remove(o)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
sc = bpy.context.scene


def turn(bone, axis, deg):
    """xoay xương quanh trục thế giới đi qua khớp của nó (rig không xoay, không co giãn)"""
    pb = rig.pose.bones[bone]
    h = pb.head.copy()
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()


# VRM 0.x: nhìn +Y, tay trái ở -X. Hạ tay từ T-pose xuống 45°, khuỷu hơi cong, chân tách nhẹ
turn("J_Bip_L_UpperArm", "Y", -45); turn("J_Bip_R_UpperArm", "Y", 45)
turn("J_Bip_L_LowerArm", "Z", 8); turn("J_Bip_R_LowerArm", "Z", -8)
turn("J_Bip_L_UpperLeg", "Y", 4); turn("J_Bip_R_UpperLeg", "Y", -4)
turn("J_Bip_L_Foot", "Y", -4); turn("J_Bip_R_Foot", "Y", 4)

# kích thước thật
deps = bpy.context.evaluated_depsgraph_get()
pts = []
for o in bpy.data.objects:
    if o.type == "MESH" and o.visible_get():
        ev = o.evaluated_get(deps); me = ev.to_mesh()
        pts += [o.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear()
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
dims = {"name": "character_linh", "height": round(hi.z - lo.z, 3), "width": round(hi.x - lo.x, 3),
        "depth": round(hi.y - lo.y, 3), "pose": "A-pose, arms 45 deg", "facing": "front view looks at her face"}

# lớp mặt/tóc VRoid dùng alpha của texture (MToon); glTF nhập vào không nối alpha -> nối lại để mắt, mi, tóc không bị đục
ALPHA = ("Eye", "FaceEyeline", "FaceEyelash", "FaceBrow", "FaceMouth", "HAIR")
for m in bpy.data.materials:
    if not m.node_tree or not any(k in m.name for k in ALPHA): continue
    nt = m.node_tree; bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if bs and tex and not bs.inputs["Alpha"].is_linked:
        nt.links.new(tex.outputs["Alpha"], bs.inputs["Alpha"])
    m.surface_render_method = "BLENDED" if ("Highlight" in m.name or "Extra" in m.name) else "DITHERED"
# ánh sáng phẳng, đều: nền trắng chiếu sáng, không đổ bóng -> giữ đúng màu texture cho Tripo
sc.render.engine = "BLENDER_EEVEE"
sc.world = sc.world or bpy.data.worlds.new("W")
wn = sc.world.node_tree.nodes; wn["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
wn["Background"].inputs["Strength"].default_value = 1.0
sc.eevee.taa_render_samples = 32
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = sc.render.resolution_y = 1024
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
c = (lo + hi) / 2
span = (hi.z - lo.z) * 1.12
# mặt nhân vật nhìn +Y -> ảnh "front" chụp từ +Y; "left" là bên trái của nhân vật (-X)
VIEWS = {"front": (0, 1), "left": (-1, 0), "back": (0, -1), "right": (1, 0)}
for vn, (x, y) in VIEWS.items():
    cam.data.type = "ORTHO"; cam.data.ortho_scale = span
    cam.location = c + Vector((x, y, 0)) * 10
    cam.rotation_euler = Vector((-x, -y, 0)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(D, vn + ".png"); bpy.ops.render.render(write_still=True)
cam.data.type = "PERSP"; cam.data.lens = 50
dv = Vector((-0.7, 1.0, 0.25)).normalized()          # 3/4 phía trước-trái của nhân vật
cam.location = c + dv * span * 1.45
cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = os.path.join(D, "three_quarter.png"); bpy.ops.render.render(write_still=True)

json.dump(dims, open(os.path.join(D, "dims.json"), "w"), indent=2)
open(os.path.join(D, "prompt.txt"), "w", encoding="utf8").write(
    "stylized anime girl, full body, standing in A-pose with arms 45 degrees away from the body, legs slightly apart, "
    "fingers separated, long straight dark navy-black hair with blunt bangs, small blue x-shaped hair clip, large amber eyes, white short-sleeve "
    "school shirt, light blue bow tie, navy knit vest, navy pleated skirt, black knee socks, brown loafers, "
    "cel-shaded anime game character, clean topology, symmetrical, neutral expression, mouth closed\n")
print("@@DIMS", dims)
