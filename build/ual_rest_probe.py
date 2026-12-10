"""Kiểm tra tư thế nghỉ (rest) của bộ xương UAL Mannequin và render ảnh tham chiếu tư thế cho việc gen lính.
blender -b --factory-startup --python build/ual_rest_probe.py
"""
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UAL = os.path.join(ROOT, "assets", "quaternius", "dl", "ual", "Animation Library[Standard]", "Godot", "AnimationLibrary_Godot_Standard.glb")
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=UAL)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("@@MESHES", [(m.name, len(m.data.polygons)) for m in meshes])
sc = bpy.context.scene
if rig.animation_data: rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis.identity()
bpy.context.view_layer.update()


def arm_angle():
    b = rig.pose.bones["DEF-upper_arm.L"]
    d = (rig.matrix_world.to_3x3() @ (b.tail - b.head)).normalized()
    return math.degrees(math.asin(max(-1, min(1, d.z))))


print("@@REST upper_arm.L elevation deg", round(arm_angle(), 1))
rig.animation_data_create(); act = bpy.data.actions["A_TPose"]; rig.animation_data.action = act
if act.slots: rig.animation_data.action_slot = act.slots[0]
sc.frame_set(int(act.frame_range[0])); bpy.context.view_layer.update()
print("@@TPOSE upper_arm.L elevation deg", round(arm_angle(), 1))
bb = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
print("@@BBOX", [round(min(v[i] for v in bb), 3) for i in range(3)], [round(max(v[i] for v in bb), 3) for i in range(3)])
print("@@BONES", len(rig.data.bones), rig.data.bones[0].name)
