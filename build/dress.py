"""Thay đạo cụ tự dựng bằng model Poly Haven (CC0) và nhân vật MPFB/MakeHuman (CC0), look PBR + AgX.
Đầu vào: blend/film_anim.blend (cảnh, camera, diễn), assets/polyhaven/*, assets/mpfb_chars.blend.
Ra: blend/film_dressed.blend
"""
import json, math, os, sys
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PH = os.path.join(ROOT, "assets", "polyhaven")
MAN = json.load(open(os.path.join(PH, "manifest.json"), encoding="utf-8"))
sc = bpy.context.scene
O = bpy.data.objects


def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in sc.collection.children: sc.collection.children.link(c)
    return c


DRESS = coll("DRESS_PolyHaven")
SIT_LIFT = 0.15


def import_ph(aid):
    """Import một glTF Poly Haven một lần, trả về empty gốc (các bản sau dùng instance collection)."""
    src = bpy.data.collections.get(f"PH_{aid}")
    if src is None:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(PH, MAN[aid]["gltf"]))
        new = [o for o in bpy.data.objects if o not in before]
        src = bpy.data.collections.new(f"PH_{aid}")
        for o in new:
            for c in list(o.users_collection): c.objects.unlink(o)
            src.objects.link(o)
        # chuẩn hoá: đáy ở z=0, tâm XY ở gốc
        pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        src.instance_offset = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
        src["size"] = list(hi - lo)
    return src


def place(aid, name, loc, rz=0.0, scale=1.0, rx=0.0):
    src = import_ph(aid)
    e = bpy.data.objects.new(name, None)
    e.instance_type, e.instance_collection = "COLLECTION", src
    e.location, e.rotation_euler, e.scale = loc, (rx, 0, rz), (scale,) * 3
    DRESS.objects.link(e)
    return e


def hide(names):
    for n in names:
        ob = O.get(n)
        if ob:
            ob.hide_render = ob.hide_viewport = True
            if ob.animation_data: ob.animation_data_clear()
            for ch in ob.children_recursive:
                ch.hide_render = ch.hide_viewport = True
                if ch.animation_data: ch.animation_data_clear()


def dress():
    # đồng hồ cây thật thay khối gỗ tự dựng
    hide([n for n in [o.name for o in O] if n.startswith(("Grandfather", "GF_", "Pendulum", "PendRod", "PendBob", "GFWindow"))])
    place("vintage_grandfather_clock_01", "PH_Grandfather", (-2.0, 2.12, 0), math.pi)
    # đèn bàn có tay đòn, kính lúp, tua vít, kìm
    hide(["LampBase", "LampPole", "LampArm", "LampShade", "LampBulb", "LoupeOnBench"] + [f"Screwdriver{i}" for i in range(7)])
    place("desk_lamp_arm_01", "PH_DeskLamp", (-0.62, 0.95, 0.875), math.radians(200))
    place("magnifying_glass_01", "PH_Magnifier", (-0.25, 0.86, 0.875), 0.6)
    place("screwdrivers_02", "PH_Screwdrivers", (0.56, 0.95, 0.875), math.pi / 2)
    place("pliers", "PH_Pliers", (-0.45, 0.55, 0.875), 1.1)
    # đồng hồ quả quýt thật (đạo cụ chính) — đặt cạnh chiếc tự dựng đang diễn; chiếc tự dựng giữ animation nắp/kim
    place("vintage_pocket_watch", "PH_PocketWatch", (0.22, 0.55, 0.875), 0.4)
    # vali cổ, ghế đẩu gỗ, tủ ngăn kéo, radio, chậu cây
    hide(["SuitBody", "SuitLid", "Folded0", "Folded1", "Folded2"])
    place("vintage_suitcase", "PH_Suitcase", (1.7, 1.78, 0.72), math.radians(185))
    for st in ("StoolTu", "StoolLinh"):
        if st in O:
            for ch in O[st].children: ch.hide_render = ch.hide_viewport = True
            e = place("wooden_stool_02", f"PH_{st}", (0, 0, 0)); e.parent = O[st]; e.location = (0, 0, 0)
            # người thật chân dài hơn nhân vật toon: ghế cao lên bằng SIT_LIFT (hông cũng được nâng khi ngồi)
            zs = [(o.matrix_world @ Vector(c)).z for o in bpy.data.collections["PH_wooden_stool_02"].all_objects
                  if o.type == "MESH" for c in o.bound_box]
            e.scale = (1, 1, (0.30 + SIT_LIFT) / (max(zs) - min(zs)))
    place("vintage_wooden_drawer_01", "PH_Drawer", (-1.95, 0.2, 0), math.pi / 2)
    place("vintage_radio_transceiver", "PH_Radio", (2.28, 0.45, 1.215), -math.pi / 2, 0.8)
    place("potted_plant_02", "PH_Plant", (2.1, 2.1, 0.72))
    # đồng hồ thật trên kệ hai bên
    for i, (aid, loc, rz) in enumerate((("mantel_clock_01", (-2.3, 0.2, 1.215), math.pi / 2), ("alarm_clock_01", (-2.3, 0.9, 1.665), math.pi / 2),
                                        ("vintage_telephone_wall_clock", (2.3, 1.2, 1.665), -math.pi / 2), ("mantel_clock_01", (2.3, 0.0, 2.115), -math.pi / 2),
                                        ("alarm_clock_01", (-2.3, 1.3, 2.115), math.pi / 2))):
        place(aid, f"PH_ShelfClock{i}", loc, rz)
    # vài đồng hồ treo tường thật xen giữa đồng hồ tự dựng (xoay mặt về -Y)
    for i, (x, z) in enumerate(((-1.4, 2.62), (0.95, 2.6), (1.95, 1.15))):
        place("wall_clock", f"PH_WallClock{i}", (x, 2.36, z), 0, 1.0, math.pi / 2)
    # ngoại cảnh: cột đèn đường thật
    hide(["LampPole", "StreetLampHead", "StreetBulb"])
    place("street_lamp_01", "PH_StreetLamp", (-3.2, -2.1, 0), -math.pi / 2)


def world_hdri():
    w = bpy.data.worlds.new("W_NightHDRI"); sc.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_WORLD": nt.nodes.remove(n)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(PH, MAN["cobblestone_street_night"]["hdri"]))
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = 0.6
    nt.links.new(env.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_WORLD").inputs[0])


def characters():
    """Thay ba nhân vật tự dựng bằng nhân vật MPFB (đã tạo dáng trong assets/mpfb_chars.blend)."""
    path = os.path.join(ROOT, "assets", "mpfb_chars.blend")
    if not os.path.exists(path):
        return "no mpfb_chars.blend"
    # rig cũ vẫn chạy (nguồn chuyển động), chỉ ẩn mesh/phụ kiện của nhân vật tự dựng
    old_rigs = {O[f"RIG_{t}"] for t in ("TU", "LINH", "HUY")}
    for o in list(bpy.data.objects):
        chain, p = [], o.parent
        while p: chain.append(p); p = p.parent
        in_ch = any(c.name.startswith("CH_") for c in o.users_collection)
        prop = o.name.startswith(("Tweezer", "Watch"))
        if o.type != "ARMATURE" and not prop and (in_ch or old_rigs & set(chain)):
            o.hide_render = True; o.hide_viewport = True; print("@@HIDE", o.name)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [n for n in src.collections if n.startswith("MH_")]
    for c in dst.collections: sc.collection.children.link(c)
    frames = [int(v) for v in os.environ.get("RETARGET_FRAMES", f"{sc.frame_start} {sc.frame_end}").split()]
    out = {}
    for tag in ("TU", "LINH", "HUY"):
        src, tgt = O[f"RIG_{tag}"], O[f"MHRIG_{tag}"]
        tgt.matrix_world = src.matrix_world.copy()
        out[tag] = retarget_aligned(src, tgt, frames[0], frames[1])
    return out


def retarget_aligned(src, tgt, f0, f1):
    """Như skill blender-animation/retarget.py nhưng nắn hướng xương rest của đích theo nguồn
    (rig Rigify T-pose vs MakeHuman A-pose), tránh tay bị lệch 40°."""
    sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "blender-animation", "scripts"))
    import retarget as rt
    from bpy_extras import anim_utils
    bmap, hips = rt.auto_map(src, tgt)
    bmap = {t: s for t, s in bmap.items() if t in tgt.data.bones and s in src.data.bones}
    R = rt._rot
    Y = Vector((0, 1, 0))
    tw = R(tgt.matrix_world)
    order = sorted(tgt.data.bones, key=lambda b: len(b.parent_recursive))
    rest_rel = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy())
                for b in order}
    s_rest = {s: R(src.matrix_world @ src.data.bones[s].matrix_local) for s in bmap.values()}
    t_rest = {}
    for b, s in bmap.items():
        tr = R(tgt.matrix_world @ tgt.data.bones[b].matrix_local)
        t_rest[b] = (tr @ Y).rotation_difference(s_rest[s] @ Y) @ tr  # đích "giả" cùng hướng với nguồn
    sh = src.matrix_world @ src.data.bones[bmap[hips]].head_local
    th = tgt.matrix_world @ tgt.data.bones[hips].head_local
    stand_z = sh.z
    ratio = 1.0  # chiều cao hai bộ gần bằng nhau: giữ nguyên độ dịch hông (ngồi/đứng) của nguồn
    keys, locs = {b: [] for b in bmap}, []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        pose = {}
        for b in order:
            base = (pose[b.parent.name] if b.parent else Matrix.Identity(4)) @ rest_rel[b.name]
            if b.name not in bmap:
                pose[b.name] = base; continue
            s = bmap[b.name]
            sw = R(src.matrix_world @ src.pose.bones[s].matrix)
            da = tw.inverted() @ (sw @ s_rest[s].inverted() @ t_rest[b.name])
            lq = R(base).inverted() @ da
            if keys[b.name] and lq.dot(keys[b.name][-1][1]) < 0: lq.negate()
            loc = Vector()
            if b.name == hips:
                hs = src.matrix_world @ src.pose.bones[s].head
                sit = min(1.0, max(0.0, (stand_z - hs.z) / (stand_z - 0.33)))
                want = tgt.matrix_world.inverted() @ (th + (hs - sh) * ratio + Vector((0, 0, SIT_LIFT * sit)))
                loc = base.to_3x3().inverted() @ (want - base.translation)
                locs.append((f, loc.copy()))
            pose[b.name] = base @ Matrix.Translation(loc) @ lq.to_matrix().to_4x4()
            keys[b.name].append((f, lq))
    act = bpy.data.actions.new(f"{tgt.name}|retarget")
    tgt.animation_data_create(); tgt.animation_data.action = act
    slot = tgt.animation_data.action_slot or act.slots.new(id_type="OBJECT", name=tgt.name)
    tgt.animation_data.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    lin = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value

    def write(path, i, g, pts):
        fc = cb.fcurves.ensure(path, index=i, group_name=g)
        fc.keyframe_points.add(len(pts))
        fc.keyframe_points.foreach_set("co", [v for p in pts for v in p])
        fc.keyframe_points.foreach_set("interpolation", [lin] * len(pts))
        fc.update()
    for b, ks in keys.items():
        tgt.pose.bones[b].rotation_mode = "QUATERNION"
        for i in range(4): write(f'pose.bones["{b}"].rotation_quaternion', i, b, [(f, q[i]) for f, q in ks])
    for i in range(3): write(f'pose.bones["{hips}"].location', i, hips, [(f, v[i]) for f, v in locs])
    sc.frame_set(f0)
    return dict(mapped=len(bmap), hips=hips, ratio=round(ratio, 3))


def look():
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.view_settings.exposure = 0.0
    sc.eevee.taa_render_samples = 32
    sc.eevee.use_raytracing = True
    for n, e in (("L_BenchLamp", 60), ("L_Ceiling", 120), ("L_WindowCool", 120), ("L_BackFill", 40)):
        if n in O: O[n].data.energy = e


if __name__ == "__main__":
    dress(); world_hdri()
    chars = characters()
    print("@@CHARS", chars)
    look()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "film_dressed.blend"))
    print("@@JSON@@" + json.dumps(dict(ph_collections=sorted(c.name for c in bpy.data.collections if c.name.startswith("PH_")), chars=chars)))
