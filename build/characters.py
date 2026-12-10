"""Dựng 3 nhân vật bằng code, theo quy trình của bộ skill blender-* (EL4CTEO/blender-skills):

1. Metarig Rigify basic_human, scale theo chiều cao nhân vật (blender-character-rigging).
2. Thân: lưới đúc bằng Skin modifier đi theo vị trí xương, Subdivision 2, áp dụng, sau đó smooth.
3. Rigify generate, rồi bind_mesh.py (heat weights, tự lùi sang proxy khi heat lỗi, giới hạn 4 influences).
4. Đầu và phụ kiện (mắt, mũi, tai, tóc, kính, miệng có shape key "open") gắn cứng vào xương đầu DEF-spine.006.
5. Quần áo: garment.py (blender-clothing) chạy trên nhóm đỉnh tính từ trọng số xương. Quần áo copy weights từ thân.
6. Màu: Principled base color. Toon áp dụng sau ở scene.py, bằng toon_setup.py (blender-stylized-npr).
"""
import math, os, sys
import addon_utils, bmesh, bpy
from mathutils import Matrix, Vector

SK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".claude", "skills")
for d in ("blender-character-rigging", "blender-clothing", "blender-stylized-npr", "blender-asset-qa"):
    sys.path.insert(0, os.path.join(SK, d, "scripts"))
import rigify_build, bind_mesh, garment  # noqa: E402

H0 = 1.98  # chiều cao metarig gốc

CHARS = {
    "TU": dict(height=1.62, skin=(0.80, 0.60, 0.46), head=1.12, belly=1.06, build=0.95,
               top=(0.42, 0.27, 0.18), pants=(0.30, 0.30, 0.33), shoes=(0.16, 0.12, 0.10),
               hair="sides", hair_col=(0.88, 0.87, 0.84), glasses=True, mustache=True, brow=(0.85, 0.84, 0.8)),
    "LINH": dict(height=1.58, skin=(0.92, 0.72, 0.58), head=1.16, belly=0.92, build=0.86,
                 top=(0.33, 0.42, 0.30), pants=(0.16, 0.18, 0.26), shoes=(0.85, 0.83, 0.78),
                 hair="ponytail", hair_col=(0.08, 0.06, 0.06), glasses=False, mustache=False, brow=(0.1, 0.07, 0.06)),
    "HUY": dict(height=1.74, skin=(0.86, 0.64, 0.50), head=1.08, belly=1.0, build=1.0,
                top=(0.95, 0.74, 0.12), pants=(0.20, 0.24, 0.32), shoes=(0.22, 0.16, 0.12),
                hair="short", hair_col=(0.07, 0.06, 0.05), glasses=False, mustache=False, brow=(0.08, 0.06, 0.05)),
}


def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


def mat(name, col, rough=0.6):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = srgb(col)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def link(ob, coll):
    coll.objects.link(ob)
    return ob


def body_mesh(name, s, spec, coll):
    """Skin-modifier mannequin built on the metarig joint positions (default-scale coords × s)."""
    b, w = spec["belly"], spec["build"]
    P = {  # name: (pos, radius x, radius y)
        "hip": ((0, 0.03, 1.03), 0.150 * w, 0.110), "waist": ((0, 0.017, 1.16), 0.132 * b, 0.105 * b),
        "belly": ((0, 0.0, 1.29), 0.138 * b, 0.112 * b), "chest": ((0, 0.006, 1.46), 0.158 * w, 0.112),
        "ctop": ((0, 0.01, 1.60), 0.125 * w, 0.090), "neck0": ((0, 0.011, 1.665), 0.056, 0.056),
        "neck1": ((0, -0.02, 1.79), 0.050, 0.050),
    }
    for sd, x in (("L", 1), ("R", -1)):
        P.update({
            f"sho.{sd}": ((0.17 * x, 0.02, 1.60), 0.062 * w, 0.062), f"arm.{sd}": ((0.205 * x, 0.027, 1.585), 0.056 * w, 0.056),
            f"elb.{sd}": ((0.442 * x, 0.089, 1.449), 0.042, 0.042), f"wri.{sd}": ((0.659 * x, 0.049, 1.306), 0.031, 0.031),
            f"hnd.{sd}": ((0.705 * x, 0.045, 1.272), 0.046, 0.024), f"fng.{sd}": ((0.745 * x, 0.04, 1.235), 0.036, 0.020),
            f"thi.{sd}": ((0.098 * x, 0.012, 1.02), 0.088 * w, 0.088), f"kne.{sd}": ((0.098 * x, -0.029, 0.537), 0.058, 0.058),
            f"ank.{sd}": ((0.098 * x, 0.016, 0.10), 0.042, 0.042), f"bal.{sd}": ((0.098 * x, -0.093, 0.035), 0.047, 0.032),
            f"toe.{sd}": ((0.098 * x, -0.17, 0.035), 0.040, 0.028), f"hee.{sd}": ((0.098 * x, 0.05, 0.04), 0.038, 0.032),
        })
    E = [("hip", "waist"), ("waist", "belly"), ("belly", "chest"), ("chest", "ctop"), ("ctop", "neck0"), ("neck0", "neck1")]
    for sd in "LR":
        E += [("ctop", f"sho.{sd}"), (f"sho.{sd}", f"arm.{sd}"), (f"arm.{sd}", f"elb.{sd}"), (f"elb.{sd}", f"wri.{sd}"),
              (f"wri.{sd}", f"hnd.{sd}"), (f"hnd.{sd}", f"fng.{sd}"), ("hip", f"thi.{sd}"), (f"thi.{sd}", f"kne.{sd}"),
              (f"kne.{sd}", f"ank.{sd}"), (f"ank.{sd}", f"bal.{sd}"), (f"bal.{sd}", f"toe.{sd}"), (f"ank.{sd}", f"hee.{sd}")]
    keys = list(P)
    me = bpy.data.meshes.new(name)
    me.from_pydata([Vector(P[k][0]) * s for k in keys], [(keys.index(a), keys.index(c)) for a, c in E], [])
    ob = link(bpy.data.objects.new(name, me), coll)
    sk = ob.modifiers.new("Skin", "SKIN")
    sk.use_smooth_shade = True
    sk.branch_smoothing = 0.6
    for i, k in enumerate(keys):
        sv = me.skin_vertices[0].data[i]
        sv.radius = (P[k][1] * s, P[k][2] * s)
        sv.use_root = (k == "hip")
    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.levels = sub.render_levels = 2
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.modifier_apply(modifier="Skin")
        bpy.ops.object.modifier_apply(modifier="Sub")
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat(f"M_{name}_Skin", spec["skin"], 0.55))
    return ob


def sphere(name, coll, loc, scale, m, segs=32, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), coll)
    ob.location, ob.scale = loc, scale
    me.materials.append(m)
    return ob


def torus(name, coll, loc, R, r, m, rot=(math.pi / 2, 0, 0)):
    bm = bmesh.new()
    segs, rs = 32, 10
    vs = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        for j in range(rs):
            b = 2 * math.pi * j / rs
            vs.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
    for i in range(segs):
        for j in range(rs):
            a, b = i * rs + j, i * rs + (j + 1) % rs
            c, d = ((i + 1) % segs) * rs + (j + 1) % rs, ((i + 1) % segs) * rs + j
            bm.faces.new((vs[a], vs[b], vs[c], vs[d]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), coll)
    ob.location, ob.rotation_euler = loc, rot
    me.materials.append(m)
    return ob


def to_bone(ob, rig, bone):
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw


def head_parts(tag, s, spec, rig, coll):
    """Head (rigid, on DEF-spine.006) with eyes, brows, nose, ears, mouth (shape key 'open'), hair, glasses."""
    k = spec["head"]
    hc = Vector((0, -0.03, 1.875)) * s  # head centre
    R = 0.122 * s * k
    skin = bpy.data.materials[f"M_{tag}_Body_Skin"]
    white, dark = mat("M_EyeWhite", (0.96, 0.95, 0.92), 0.3), mat("M_EyeDark", (0.05, 0.04, 0.04), 0.2)
    mouthm = mat("M_Mouth", (0.35, 0.10, 0.10), 0.5)
    hairm = mat(f"M_{tag}_Hair", spec["hair_col"], 0.7)
    browm = mat(f"M_{tag}_Brow", spec["brow"], 0.8)
    parts = []
    head = sphere(f"{tag}_Head", coll, hc, (R * 0.93, R * 0.98, R * 1.06), skin); parts.append(head)
    jaw = sphere(f"{tag}_Jaw", coll, hc + Vector((0, -0.012 * s, -0.055 * s * k)), (R * 0.72, R * 0.78, R * 0.6), skin); parts.append(jaw)
    for x in (1, -1):
        e = hc + Vector((0.042 * x * s * k, -R * 0.86, 0.012 * s * k))
        ew = sphere(f"{tag}_Eye.{'L' if x > 0 else 'R'}", coll, e, (0.021 * s * k, 0.012 * s * k, 0.024 * s * k), white, 16, 8)
        pu = sphere(f"{tag}_Pupil.{'L' if x > 0 else 'R'}", coll, e + Vector((0, -0.010 * s * k, -0.002 * s)), (0.011 * s * k, 0.006 * s * k, 0.014 * s * k), dark, 16, 8)
        br = sphere(f"{tag}_Brow.{'L' if x > 0 else 'R'}", coll, e + Vector((0.004 * x * s, 0.004 * s, 0.040 * s * k)), (0.024 * s * k, 0.007 * s, 0.0065 * s * k), browm, 12, 6)
        br.rotation_euler = (0, -0.12 * x, 0)
        ear = sphere(f"{tag}_Ear.{'L' if x > 0 else 'R'}", coll, hc + Vector((R * 0.92 * x, 0.004 * s, -0.004 * s)), (0.012 * s, 0.024 * s, 0.034 * s * k), skin, 12, 8)
        parts += [ew, pu, br, ear]
    nose = sphere(f"{tag}_Nose", coll, hc + Vector((0, -R * 1.0, -0.022 * s * k)), (0.018 * s * k, 0.022 * s * k, 0.022 * s * k), skin, 16, 8); parts.append(nose)
    mouth = sphere(f"{tag}_Mouth", coll, hc + Vector((0, -R * 0.86, -0.062 * s * k)), (0.026 * s * k, 0.010 * s, 0.006 * s * k), mouthm, 16, 8)
    mouth.shape_key_add(name="Basis")
    op = mouth.shape_key_add(name="open")
    for v in op.data: v.co.z *= 2.8; v.co.x *= 0.85
    op.value = 0.0
    parts.append(mouth)
    hs = spec["hair"]
    if hs in ("short", "ponytail"):
        cap = sphere(f"{tag}_Hair", coll, hc + Vector((0, 0.012 * s, 0.022 * s * k)), (R * 1.0, R * 1.04, R * 0.98), hairm)
        # cắt phần mặt: xoá đỉnh ở phía trước-dưới
        bm = bmesh.new(); bm.from_mesh(cap.data)
        kill = [v for v in bm.verts if (v.co.z < -0.15 and v.co.y < 0.35) or (v.co.y < -0.55 and v.co.z < 0.45) or v.co.z < -0.62]
        bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(cap.data); bm.free()
        sol = cap.modifiers.new("Thick", "SOLIDIFY"); sol.thickness = 0.008 * s; sol.offset = 1
        parts.append(cap)
        if hs == "ponytail":
            bang = sphere(f"{tag}_Bangs", coll, hc + Vector((0.02 * s, -R * 0.62, R * 0.62)), (R * 0.78, R * 0.32, R * 0.22), hairm)
            bang.rotation_euler = (0.5, 0.0, -0.15)
            parts.append(bang)
            for x in (1, -1):
                lock = sphere(f"{tag}_Lock.{x}", coll, hc + Vector((R * 0.9 * x, -R * 0.25, -R * 0.35)), (0.022 * s, 0.04 * s, R * 0.75), hairm, 16, 8)
                lock.rotation_euler = (0.15, 0, 0.08 * x); parts.append(lock)
                lash = sphere(f"{tag}_Lash.{x}", coll, hc + Vector((0.044 * x * s * k, -R * 0.9, 0.034 * s * k)), (0.024 * s * k, 0.006 * s, 0.004 * s * k), bpy.data.materials["M_EyeDark"], 12, 6)
                lash.rotation_euler = (0, 0.15 * x, 0); parts.append(lash)
            pt = sphere(f"{tag}_Ponytail", coll, hc + Vector((0, R * 1.15, -0.06 * s)), (0.05 * s, 0.055 * s, 0.14 * s), hairm)
            pt.rotation_euler = (0.35, 0, 0)
            tie = torus(f"{tag}_HairTie", coll, hc + Vector((0, R * 0.98, 0.035 * s)), 0.026 * s, 0.008 * s, mat("M_Tie", (0.8, 0.25, 0.2)), (math.pi / 2 - 0.35, 0, 0))
            parts += [pt, tie]
    elif hs == "sides":
        for x in (1, -1):
            sdh = sphere(f"{tag}_HairSide.{x}", coll, hc + Vector((R * 0.8 * x, R * 0.25, -0.005 * s)), (0.035 * s, R * 0.7, 0.055 * s), hairm)
            parts.append(sdh)
        back = sphere(f"{tag}_HairBack", coll, hc + Vector((0, R * 0.78, -0.01 * s)), (R * 0.75, 0.04 * s, 0.06 * s), hairm)
        parts.append(back)
    if tag == "HUY":
        hood = sphere(f"{tag}_Hood", coll, hc + Vector((0, R * 0.72, -R * 1.18)), (R * 0.78, R * 0.34, R * 0.36), bpy.data.materials.get("M_HUY_Top") or mat("M_HUY_Top", spec["top"], 0.25))
        parts.append(hood)
    if spec["mustache"]:
        for x in (1, -1):
            mu = sphere(f"{tag}_Mustache.{x}", coll, hc + Vector((0.017 * x * s, -R * 0.93, -0.045 * s * k)), (0.026 * s, 0.012 * s, 0.009 * s), hairm, 12, 6)
            mu.rotation_euler = (0, 0.25 * x, 0); parts.append(mu)
    if spec["glasses"]:
        gm = mat("M_Glasses", (0.12, 0.10, 0.08), 0.3)
        for x in (1, -1):
            parts.append(torus(f"{tag}_Lens.{x}", coll, hc + Vector((0.042 * x * s * k, -R * 1.02, 0.01 * s * k)), 0.025 * s * k, 0.0028 * s, gm))
        br = sphere(f"{tag}_Bridge", coll, hc + Vector((0, -R * 1.03, 0.014 * s * k)), (0.017 * s, 0.003 * s, 0.003 * s), gm, 8, 4); parts.append(br)
    for p in parts:
        to_bone(p, rig, "DEF-spine.006")
    return {p.name: p for p in parts}


def weight_region(body, prefixes, zmin=None, zmax=None, name="R"):
    """Vertex group from summed bone weights (> 0.5) of the given DEF- prefixes, optional z band."""
    idx = {g.index: g.name for g in body.vertex_groups}
    vg = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
    sel = []
    for v in body.data.vertices:
        w = sum(g.weight for g in v.groups if any(idx[g.group].startswith(p) for p in prefixes))
        z = (body.matrix_world @ v.co).z
        if w > 0.5 and (zmin is None or z >= zmin) and (zmax is None or z <= zmax):
            sel.append(v.index)
    vg.add(sel, 1.0, "REPLACE")
    return name, len(sel)


def build(tag, x_off=0.0):
    spec = CHARS[tag]
    s = spec["height"] / H0
    coll = bpy.data.collections.new(f"CH_{tag}")
    bpy.context.scene.collection.children.link(coll)
    # 1. metarig
    addon_utils.enable("rigify", default_set=True, persistent=False)
    bpy.ops.object.armature_basic_human_metarig_add()
    meta = bpy.context.view_layer.objects.active
    meta.name = f"META_{tag}"
    meta.scale = (s, s, s)
    with bpy.context.temp_override(object=meta, active_object=meta, selected_objects=[meta], selected_editable_objects=[meta]):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    # 2. body
    body = body_mesh(f"{tag}_Body", s, spec, coll)
    # 3. rig + skin
    gen = rigify_build.run(metarig=meta.name, generate=True)
    rig = bpy.data.objects[gen["rig"]]
    rig.name = f"RIG_{tag}"
    for c in list(rig.users_collection): c.objects.unlink(rig)
    coll.objects.link(rig)
    bind = bind_mesh.run(armature=rig.name, meshes=[body.name])
    # 4. head
    head = head_parts(tag, s, spec, rig, coll)
    # 5. clothes from weight regions
    top_g = weight_region(body, ("DEF-thigh",) * (tag == "HUY") + ("DEF-spine", "DEF-upper_arm", "DEF-forearm", "DEF-shoulder", "DEF-breast", "DEF-pelvis"),
                          zmin=(0.80 if tag == "HUY" else 0.93) * s, zmax=1.66 * s, name="TopRegion")
    leg_g = weight_region(body, ("DEF-thigh", "DEF-shin", "DEF-spine", "DEF-pelvis"), zmin=0.12 * s, zmax=1.13 * s, name="LegRegion")
    shoe_g = weight_region(body, ("DEF-foot", "DEF-toe", "DEF-shin"), zmax=0.13 * s, name="ShoeRegion")
    gt = garment.run(body=body.name, group="TopRegion", name=f"{tag}_Top", hide_body=True, offset=0.013 if tag != "HUY" else 0.02, thickness=0.004)
    gl = garment.run(body=body.name, group="LegRegion", name=f"{tag}_Pants", hide_body=True, offset=0.008, thickness=0.003)
    gs = garment.run(body=body.name, group="ShoeRegion", name=f"{tag}_Shoes", offset=0.006, thickness=0.004)
    for gname, col, r in ((f"{tag}_Top", spec["top"], 0.8 if tag != "HUY" else 0.25), (f"{tag}_Pants", spec["pants"], 0.8), (f"{tag}_Shoes", spec["shoes"], 0.45)):
        g = bpy.data.objects[gname]
        bm = bmesh.new(); bm.from_mesh(g.data)  # đỉnh rời không thuộc mặt nào
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(g.data); bm.free()
        g.data.materials.clear(); g.data.materials.append(mat(f"M_{gname}", col, r))
        sm = g.modifiers.new("EdgeSmooth", "SMOOTH"); sm.factor = 0.5; sm.iterations = 3  # rìa áo hết nhọn
        g.modifiers.move(len(g.modifiers) - 1, 0)
        for c in list(g.users_collection): c.objects.unlink(g)
        coll.objects.link(g)
    rig.location.x = x_off
    meta.hide_render = True
    for c in list(meta.users_collection): c.objects.unlink(meta)
    return dict(tag=tag, rig=rig.name, body=body.name, bind=bind["meshes"], regions=[top_g, leg_g, shoe_g],
                garments={k: {kk: v.get(kk) for kk in ("garment", "poke_verts", "covered_verts")} for k, v in (("top", gt), ("pants", gl), ("shoes", gs))},
                head_parts=len(head), tris=sum(len(o.data.loop_triangles) for o in coll.objects if o.type == "MESH" and not o.data.calc_loop_triangles()))


def set_fk_arms(rig):
    """Rigify arms to FK so we pose by rotating upper_arm_fk / forearm_fk / hand_fk."""
    for pb in rig.pose.bones:
        if "IK_FK" in pb.keys() and ("upper_arm" in pb.name):
            pb["IK_FK"] = 1.0


if __name__ == "__main__":
    import json
    bpy.ops.wm.read_factory_settings(use_empty=True)
    out = [build(t, x) for t, x in (("TU", -0.9), ("LINH", 0.0), ("HUY", 0.9))]
    for t in ("TU", "LINH", "HUY"): set_fk_arms(bpy.data.objects[f"RIG_{t}"])
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "blend", "characters.blend")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("@@JSON@@" + json.dumps(out, default=str))
