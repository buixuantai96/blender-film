"""Tạo dáng và key cho rig Rigify, theo vị trí trong cảnh (blender-animation: key thẳng lên control rig).

- Tay: IK (IK_FK = 0). hand_ik.* được đặt theo toạ độ world.
- Thân: control `torso` dời theo world (ngồi = hạ thấp), `chest` / `hips` / `neck` / `head` xoay theo độ (local).
- Chân: IK. foot_ik.* đặt theo world để bàn chân bám sàn.
- Cả nhân vật: object RIG_* di chuyển (đi bộ, xoay người).
Mọi key dùng quaternion/euler đúng chế độ xoay của từng bone. Gọi `scene.frame_set(f)` trước khi đặt matrix (skill: Gotchas).
"""
import math
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ARMS = ("upper_arm_parent.L", "upper_arm_parent.R")


def setup(rig):
    for n in ARMS:
        rig.pose.bones[n]["IK_FK"] = 0.0  # IK
        rig.pose.bones[n]["IK_Stretch"] = 0.0  # tay không dài ra để với tới
    for n in ("thigh_parent.L", "thigh_parent.R"):
        rig.pose.bones[n]["IK_FK"] = 0.0
    rig.pose.bones["torso"]["head_follow"] = 1.0
    rig.pose.bones["torso"]["neck_follow"] = 0.5
    for pb in rig.pose.bones:
        if pb.name in ("chest", "hips", "neck", "head", "torso", "spine_fk.001"):
            pb.rotation_mode = "XYZ"


def rest_world(rig, bone):
    return rig.matrix_world @ rig.data.bones[bone].matrix_local


def put(rig, bone, world_pos, frame, rot=None):
    """Đặt control (IK hand/foot, torso) tại world_pos: gán pose_bone.matrix (armature space) để Blender
    tự giải parent (MCH-*.parent của Rigify có biến đổi riêng), rồi key location."""
    pb = rig.pose.bones[bone]
    if rot is not None:
        if pb.rotation_mode == "QUATERNION":
            pb.rotation_quaternion = Euler([math.radians(a) for a in rot], "XYZ").to_quaternion()
        else:
            pb.rotation_euler = [math.radians(a) for a in rot]
    bpy.context.view_layer.update()
    m = pb.matrix.copy()
    m.translation = rig.matrix_world.inverted() @ Vector(world_pos)
    pb.matrix = m
    bpy.context.view_layer.update()
    pb.keyframe_insert("location", frame=frame)
    if rot is not None:
        pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler", frame=frame)


def rest_pos(rig, bone):
    return rest_world(rig, bone).translation.copy()


def rot(rig, bone, deg, frame):
    pb = rig.pose.bones[bone]
    if pb.rotation_mode == "QUATERNION":
        pb.rotation_quaternion = Euler([math.radians(a) for a in deg], "XYZ").to_quaternion()
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    else:
        pb.rotation_euler = [math.radians(a) for a in deg]
        pb.keyframe_insert("rotation_euler", frame=frame)


def body_to_world(rig, local_xyz):
    """Vị trí theo hệ toạ độ của nhân vật (x phải, y sau lưng, z lên; nhân vật nhìn về -Y) sang world."""
    return rig.matrix_world @ Vector(local_xyz)


def place(rig, loc, rz_deg, frame, interp=None):
    rig.location = loc
    rig.rotation_euler = (0, 0, math.radians(rz_deg))
    rig.keyframe_insert("location", frame=frame)
    rig.keyframe_insert("rotation_euler", frame=frame)


def mouth_key(mouth, value, frame):
    kb = mouth.data.shape_keys.key_blocks["open"]
    kb.value = value
    kb.keyframe_insert("value", frame=frame)
