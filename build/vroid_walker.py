"""Nhân vật VRoid (CC0) + chu kỳ đi mocap Quaternius UAL (CC0), retarget theo hướng xương trong không gian thế giới.

UAL: nhân vật nhìn -Y, trái ở +X. VRM 0.x (nhập như glb): nhìn +Y, trái ở -X  -> xoay 180° quanh Z.
"""
import math
import os
import shutil
import tempfile

import bpy
from mathutils import Matrix, Quaternion, Vector

MAP = {
    "DEF-hips": "J_Bip_C_Hips", "DEF-spine.001": "J_Bip_C_Spine", "DEF-spine.002": "J_Bip_C_Chest",
    "DEF-spine.003": "J_Bip_C_UpperChest", "DEF-neck": "J_Bip_C_Neck", "DEF-head": "J_Bip_C_Head",
}
for s, S in (("L", "L"), ("R", "R")):
    MAP.update({f"DEF-shoulder.{s}": f"J_Bip_{S}_Shoulder", f"DEF-upper_arm.{s}": f"J_Bip_{S}_UpperArm",
                f"DEF-forearm.{s}": f"J_Bip_{S}_LowerArm", f"DEF-hand.{s}": f"J_Bip_{S}_Hand",
                f"DEF-thigh.{s}": f"J_Bip_{S}_UpperLeg", f"DEF-shin.{s}": f"J_Bip_{S}_LowerLeg",
                f"DEF-foot.{s}": f"J_Bip_{S}_Foot", f"DEF-toe.{s}": f"J_Bip_{S}_ToeBase"})
# UAL .L là bên trái nhân vật (+X), VRM _L cũng là bên trái nhân vật (-X): khớp theo tên là đúng


def _import(path, coll):
    before = set(bpy.data.objects)
    if not path.lower().endswith((".glb", ".gltf")):
        tmp = os.path.join(tempfile.gettempdir(), os.path.basename(path) + ".glb"); shutil.copy(path, tmp); path = tmp
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection): c.objects.unlink(o)
        coll.objects.link(o)
    for o in [o for o in new if o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o); new.remove(o)
    return new


def load_ual(ual_glb, action="Walk_Loop"):
    tmpc = bpy.data.collections.new("TMP_UAL"); bpy.context.scene.collection.children.link(tmpc)
    objs = _import(ual_glb, tmpc)
    rig = next(o for o in objs if o.type == "ARMATURE")
    for o in objs:
        if o is not rig: bpy.data.objects.remove(o)
    rig.animation_data_create(); rig.animation_data.action = bpy.data.actions[action]
    if rig.animation_data.action_slot is None and bpy.data.actions[action].slots:
        rig.animation_data.action_slot = bpy.data.actions[action].slots[0]
    return rig, tmpc


def retarget(src, tgt, sc, src_frames, tgt_start, n_frames, step=1):
    """Ghi action cho tgt: n_frames frame, lặp chu kỳ src_frames=(a,b) (b không lặp lại)."""
    A = Matrix.Rotation(math.pi, 4, "Z")                    # hướng UAL -> hướng VRM
    sb, tb = src.data.bones, tgt.data.bones
    ratio = tb["J_Bip_C_Hips"].head_local.z / sb["DEF-hips"].head_local.z
    inv = {v: k for k, v in MAP.items()}
    order = [b for b in tgt.data.bones]                     # bones đã theo thứ tự cha trước con
    a, b = src_frames; L = b - a
    for pb in tgt.pose.bones: pb.rotation_mode = "QUATERNION"
    for i in range(0, n_frames, step):
        sc.frame_set(a + (i % L))
        SP = {n: src.pose.bones[n].matrix.copy() for n in MAP}
        pose = {}
        for bone in order:
            rest = bone.matrix_local
            par = bone.parent
            chain = (pose[par.name] @ par.matrix_local.inverted() @ rest) if par else rest.copy()
            n = inv.get(bone.name)
            if n:
                rs = sb[n].matrix_local.to_3x3(); ps = SP[n].to_3x3()
                d = A.to_3x3() @ (ps @ rs.inverted()) @ A.to_3x3().inverted()
                rot = (d @ rest.to_3x3()).normalized()
                loc = chain.translation
                if n == "DEF-hips":
                    off = SP[n].translation - sb[n].head_local
                    loc = rest.translation + (A.to_3x3() @ off) * ratio
                P = Matrix.Translation(loc) @ rot.to_4x4()
            else:
                P = chain
            pose[bone.name] = P
            if n:
                parm = (pose[par.name] @ par.matrix_local.inverted() @ rest) if par else rest
                basis = parm.inverted() @ P
                pb = tgt.pose.bones[bone.name]
                pb.rotation_quaternion = basis.to_quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=tgt_start + i)
                if n == "DEF-hips":
                    pb.location = basis.translation; pb.keyframe_insert("location", frame=tgt_start + i)
    return ratio


def stance_speed(src, sc, src_frames):
    """Tốc độ bàn chân trụ (m/frame) của chu kỳ tại chỗ -> tốc độ tiến để chân không trượt."""
    a, b = src_frames; ys, zs = {}, {}
    for f in range(a, b + 1):
        sc.frame_set(f)
        for s in "LR":
            h = src.pose.bones[f"DEF-foot.{s}"].head; ys.setdefault(s, []).append(h.y); zs.setdefault(s, []).append(h.z)
    v = []
    for s in "LR":
        zmin = min(zs[s])
        for k in range(len(ys[s]) - 1):
            if zs[s][k] < zmin + 0.01 and zs[s][k + 1] < zmin + 0.01:
                v.append(abs(ys[s][k + 1] - ys[s][k]))
    return sum(v) / len(v)
