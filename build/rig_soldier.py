"""Gắn xương cho mô hình lính gen bằng AI (tư thế chữ T) vào bộ xương Quaternius UAL (CC0), xuất GLB kèm động tác cho game.
blender -b --factory-startup --python build/rig_soldier.py -- <soldier_hy3d.glb> [số mặt]
Cách gắn: co mô hình khớp khung người Mannequin của UAL, chép trọng số xương từ Mannequin sang (Data Transfer),
rồi gắn Armature. Ra: game/public/assets/soldier.glb + review/soldier_rig.png (ảnh kiểm tra 3 tư thế).
"""
import os
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
SRC = a[0]; FACES = int(a[1]) if len(a) > 1 else 12000
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UAL = os.path.join(ROOT, "assets", "quaternius", "dl", "ual", "Animation Library[Standard]", "Godot", "AnimationLibrary_Godot_Standard.glb")
OUT = os.path.join(ROOT, "game", "public", "assets", "soldier.glb")
KEEP = {"Idle_Loop", "Walk_Loop", "Jog_Fwd_Loop", "Sword_Attack", "Sword_Idle", "Hit_Chest", "Death01", "A_TPose"}

for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene


def imp(p):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p)
    return [o for o in bpy.data.objects if o not in before]


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


# ---------------------------------------------------------- bộ xương + Mannequin
ual = imp(UAL)
rig = next(o for o in ual if o.type == "ARMATURE")
man = next(o for o in ual if o.type == "MESH" and o.name.startswith("Mannequin"))
for o in ual:
    if o.type == "MESH" and o is not man: bpy.data.objects.remove(o)
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis.identity()
bpy.context.view_layer.update()
mlo, mhi = bbox([man])
print("@@MANNEQUIN", [round(v, 3) for v in mlo], [round(v, 3) for v in mhi])

# ---------------------------------------------------------- mô hình lính
new = imp(SRC)
meshes = [o for o in new if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
if len(meshes) > 1: bpy.ops.object.join()
sol = bpy.context.view_layer.objects.active; sol.name = "Soldier"
for o in new:
    if o.name in bpy.data.objects and o is not sol and o.type != "MESH": bpy.data.objects.remove(o)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
lo, hi = bbox([sol])
print("@@RAW", [round(v, 3) for v in lo], [round(v, 3) for v in hi])
# hướng: nếu bề sâu (y) lớn hơn bề ngang (x) thì nhân vật đang nằm ngang trục -> xoay 90°
if (hi.y - lo.y) > (hi.x - lo.x):
    sol.rotation_euler.z = 1.5708; bpy.ops.object.transform_apply(rotation=True); lo, hi = bbox([sol])
# co theo chiều cao, chiều ngang theo sải tay của Mannequin (giới hạn méo)
sz = (mhi.z - mlo.z) / (hi.z - lo.z)
sx = min(max(((mhi.x - mlo.x) / (hi.x - lo.x)) / sz, 0.88), 1.12) * sz
sol.scale = (sx, (sx + sz) / 2, sz); bpy.ops.object.transform_apply(scale=True)
lo, hi = bbox([sol])
c_m = (mlo + mhi) / 2; c_s = (lo + hi) / 2
sol.location = (c_m.x - c_s.x, c_m.y - c_s.y, mlo.z - lo.z); bpy.ops.object.transform_apply(location=True)
lo, hi = bbox([sol])
print("@@FIT", [round(v, 3) for v in lo], [round(v, 3) for v in hi], "scale", round(sx, 3), round(sz, 3))

# nắn dọc từng đoạn: lính tỉ lệ chibi (đầu to, chân ngắn) -> đưa gối/háng/vai/cổ về đúng độ cao khớp của bộ xương
MARKS = [(0.0, 0.0), (0.45, 0.53), (0.70, 0.88), (1.257, 1.441), (1.38, 1.53), (1.829, 1.88)]


def warp(z):
    for (a0, b0), (a1, b1) in zip(MARKS, MARKS[1:]):
        if z <= a1: return b0 + (z - a0) * (b1 - b0) / (a1 - a0)
    return MARKS[-1][1] + (z - MARKS[-1][0])


for v in sol.data.vertices: v.co.z = warp(v.co.z)
sol.data.update()

# giảm mặt + bake: giữ bản đầy đủ (hi) để in chi tiết hình khối + normal map gốc sang normal map của bản nhẹ
TEX = int(os.environ.get("TEX", "2048"))
hi = sol.copy(); hi.data = sol.data.copy(); hi.name = "SoldierHi"; sc.collection.objects.link(hi)
n = len(sol.data.polygons)
if n > FACES:
    d = sol.modifiers.new("dec", "DECIMATE"); d.ratio = FACES / n
    bpy.context.view_layer.objects.active = sol; bpy.ops.object.modifier_apply(modifier="dec")
print("@@FACES", n, "->", len(sol.data.polygons))
bpy.ops.object.select_all(action="DESELECT"); sol.select_set(True); bpy.context.view_layer.objects.active = sol
bpy.ops.object.shade_smooth()
mat = sol.data.materials[0]; nt = mat.node_tree
nmap = next(nd for nd in nt.nodes if nd.type == "NORMAL_MAP")
bimg = bpy.data.images.new("soldier_normal", TEX, TEX, alpha=False); bimg.colorspace_settings.name = "Non-Color"
tnode = nt.nodes.new("ShaderNodeTexImage"); tnode.image = bimg
for nd in nt.nodes: nd.select = False
tnode.select = True; nt.nodes.active = tnode
sc.render.engine = "CYCLES"; sc.cycles.samples = 1; sc.cycles.device = "CPU"
hi.select_set(True); sol.select_set(True); bpy.context.view_layer.objects.active = sol
bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.015, max_ray_distance=0.06,
                    margin=16, normal_space="TANGENT")
old_n = nmap.inputs["Color"].links[0].from_node
nt.links.new(tnode.outputs["Color"], nmap.inputs["Color"])
nt.nodes.remove(old_n)
bimg.filepath_raw = os.path.join(ROOT, "review", "soldier_normal_baked.png"); bimg.file_format = "PNG"; bimg.save()
bimg.pack()
bpy.data.objects.remove(hi)
for img in bpy.data.images:
    if img.size[0] > TEX: img.scale(TEX, TEX)
print("@@BAKED", TEX)

# ---------------------------------------------------------- chép trọng số từ Mannequin
for vg in man.vertex_groups: sol.vertex_groups.new(name=vg.name)
dt = sol.modifiers.new("wt", "DATA_TRANSFER")
dt.object = man; dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}
dt.vert_mapping = "POLYINTERP_NEAREST"
dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
bpy.context.view_layer.objects.active = sol
bpy.ops.object.modifier_apply(modifier="wt")
sol.parent = rig
am = sol.modifiers.new("Armature", "ARMATURE"); am.object = rig
# đỉnh không có trọng số (nếu có) -> gán theo xương gần nhất
unw = [v.index for v in sol.data.vertices if not v.groups]
print("@@UNWEIGHTED", len(unw))
bpy.data.objects.remove(man)

# ---------------------------------------------------------- giữ động tác cần dùng
for act in list(bpy.data.actions):
    if act.name not in KEEP: bpy.data.actions.remove(act)
print("@@ACTIONS", sorted(a.name for a in bpy.data.actions))

# ---------------------------------------------------------- ảnh kiểm tra: 3 tư thế
cam_d = bpy.data.cameras.new("C"); cam = bpy.data.objects.new("C", cam_d); sc.collection.objects.link(cam)
cam.location = (0, -5.2, 1.0); cam.rotation_euler = (1.5708, 0, 0); cam_d.type = "ORTHO"; cam_d.ortho_scale = 2.4
sc.camera = cam
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.color_type = "TEXTURE"; sc.display.shading.light = "STUDIO"
sc.render.resolution_x, sc.render.resolution_y = 600, 700
os.makedirs(os.path.join(ROOT, "review"), exist_ok=True)
shots = []
for i, (act, fr) in enumerate((("A_TPose", None), ("Walk_Loop", 0.3), ("Sword_Attack", 0.45))):
    rig.animation_data_create(); A = bpy.data.actions[act]; rig.animation_data.action = A
    if A.slots: rig.animation_data.action_slot = A.slots[0]
    f0, f1 = A.frame_range
    sc.frame_set(int(f0 + (f1 - f0) * (fr or 0)))
    p = os.path.join(ROOT, "review", f"soldier_rig_{i}.png"); sc.render.filepath = p
    bpy.ops.render.render(write_still=True); shots.append(p)
rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis.identity()
sc.frame_set(1)

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True); sol.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, use_selection=True, export_animations=True, export_animation_mode="ACTIONS",
                          export_image_format="WEBP", export_image_quality=90, export_yup=True, export_apply=False)
print("@@EXPORT", OUT, round(os.path.getsize(OUT) / 1e6, 2), "MB")
print("@@SHOTS", shots)
