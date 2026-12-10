"""Xuất cánh đồng (final_field) ra asset cho game web (three.js).
Chạy qua final_field.py:  blender -b --factory-startup --python build/final_field.py -- game
(file này được exec trong globals của final_field.py, ngay sau khi đặt đồ vật AI)

Ra game/public/assets/:
  terrain.bin + world.json  lưới độ cao + mặt nạ đường/cỏ, vị trí instance, va chạm, điểm xuất phát, ghế
  lib.glb                   lưới gốc của cây/bụi/hoa/đá (mỗi object 1 node, toạ độ local)
  props.glb                 đèn đá, biển gỗ, ghế (đã giảm mặt, ảnh JPEG 1024)
"""
import json
import shutil

import bpy
import numpy as np
from mathutils import Matrix, Vector

GOUT = os.path.join(ROOT, "game", "public", "assets")
os.makedirs(GOUT, exist_ok=True)
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # Blender Z-up -> three Y-up
CI = C.inverted()


def p3(v):
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


# ---------------------------------------------------------------- lưới địa hình
me = T.data
co = np.array([v.co[:] for v in me.vertices]) @ np.array(T.matrix_world.to_3x3()).T + np.array(T.matrix_world.translation)
xs = np.unique(np.round(co[:, 0], 4)); ys = np.unique(np.round(co[:, 1], 4))
nx, ny = len(xs), len(ys)
ix = np.searchsorted(xs, np.round(co[:, 0], 4)); iy = np.searchsorted(ys, np.round(co[:, 1], 4))


def grid(vals):
    g_ = np.zeros((ny, nx), np.float32); g_[iy, ix] = vals; return g_


def attr(name):
    a = np.zeros(len(me.vertices), np.float32); me.attributes[name].data.foreach_get("value", a); return a


H = grid(co[:, 2])
layers = {"h": H, "path": grid(attr("w_path")), "grass": grid(attr("w_grass") + attr("w_grass_far")),
          "flower": grid(attr("w_flower"))}
with open(os.path.join(GOUT, "terrain.bin"), "wb") as f:
    for k in layers: f.write(layers[k].astype(np.float32).tobytes())
print(f"@@GAME terrain {nx}x{ny} x {xs[0]:.2f}..{xs[-1]:.2f} y {ys[0]:.2f}..{ys[-1]:.2f}")

# ---------------------------------------------------------------- instance (bỏ cỏ: game tự vẽ cỏ bằng shader)
for gname, dens in (("GN_Flowers", 1.0), ("GN_Bushes", 0.08), ("GN_Trees", 0.012), ("GN_Pebbles", 0.12)):
    ng = bpy.data.node_groups[gname]
    m = next(n for n in ng.nodes if n.type == "MATH" and n.operation == "MULTIPLY" and n.inputs[1].default_value > 0.001)
    m.inputs[1].default_value = dens
for o in list(sc.objects):
    if o.name in ("SC_Grass", "SC_GrassFar", "SC_Edge", "SC_Leaves"):
        bpy.data.objects.remove(o)
for m in [m for o in sc.objects for m in o.modifiers if m.type == "NODES"]:
    m.show_viewport = True
bpy.context.view_layer.update()

libobjs = [o for o in LIB.all_objects if o.type == "MESH"]
safe = {}
for i, o in enumerate(libobjs):
    safe[o.name] = f"L{i:03d}_{o.name.replace('.', '_').replace(' ', '_')}"
for o in libobjs: o.name = safe[o.name]
kind = {}
for c in LIB.children:
    for o in c.all_objects: kind[o.name] = c.name[2:]

dg = bpy.context.evaluated_depsgraph_get()
inst, colliders = {}, []
for di in dg.object_instances:
    if not di.is_instance: continue
    ob = di.object.original
    if ob.name not in kind: continue
    M = di.matrix_world.copy()
    m3 = C @ M @ CI
    inst.setdefault(ob.name, []).extend(round(v, 4) for col in range(4) for v in (m3[0][col], m3[1][col], m3[2][col], m3[3][col]))
    k = kind[ob.name]
    if k in ("CommonTree", "TwistedTree", "Rock"):
        s = M.to_scale().x
        r = {"CommonTree": 0.45, "TwistedTree": 1.1, "Rock": 1.2}[k] * s
        colliders.append(p3(M.translation)[:1] + p3(M.translation)[2:] + [round(r, 3)])
print("@@GAME instances", {k: len(v) // 16 for k, v in inst.items()} and sum(len(v) // 16 for v in inst.values()))

# lưới gốc: đặt về gốc toạ độ, xuất riêng
for o in libobjs:
    o.matrix_world = Matrix.Identity(4)
bpy.ops.object.select_all(action="DESELECT")
used = [o for o in libobjs if o.name in inst]
EXP = bpy.data.collections.new("GAME_EXPORT"); sc.collection.children.link(EXP)
for o in used:
    o.parent = None; o.matrix_world = Matrix.Identity(4)
    EXP.objects.link(o); o.hide_viewport = False; o.hide_set(False); o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(GOUT, "lib.glb"), use_selection=True, export_apply=True,
                          export_yup=True, export_animations=False, export_image_format="JPEG")

# ---------------------------------------------------------------- đồ vật AI: giảm mặt + ảnh nhỏ
bpy.ops.object.select_all(action="DESELECT")
props = [o for o in PROPS.all_objects]
for o in props:
    o.select_set(True)
    if o.type == "MESH":
        n = len(o.data.polygons)
        if n > 6000:
            d = o.modifiers.new("dec", "DECIMATE"); d.ratio = 6000 / n
        for mat in o.data.materials:
            if not mat or not mat.use_nodes: continue
            for nd in mat.node_tree.nodes:
                if nd.type == "TEX_IMAGE" and nd.image and max(nd.image.size) > 1024:
                    nd.image.scale(1024, 1024)
        # collider theo khung bao
        bb = [o.matrix_world @ Vector(c_) for c_ in o.bound_box]
        cx = sum(v.x for v in bb) / 8; cy = sum(v.y for v in bb) / 8
        r = max(max(v.x for v in bb) - min(v.x for v in bb), max(v.y for v in bb) - min(v.y for v in bb)) / 2
        colliders.append([round(cx, 3), round(-cy, 3), round(r * 0.8, 3)])
bpy.ops.export_scene.gltf(filepath=os.path.join(GOUT, "props.glb"), use_selection=True, export_apply=True,
                          export_yup=True, export_animations=False, export_image_format="JPEG")

# ---------------------------------------------------------------- điểm xuất phát, ghế, đường
sp, sd = on_path(8.0)
seat = Vector((BENCH.x, SEAT_Y, SEAT_TOP))
world = {
    "grid": {"nx": nx, "ny": ny, "x0": float(xs[0]), "x1": float(xs[-1]), "y0": float(ys[0]), "y1": float(ys[-1]),
             "layers": list(layers)},
    "instances": inst, "kinds": {k: kind[k] for k in inst},
    "colliders": colliders,
    "spawn": p3(sp), "spawn_dir": p3(Vector((sd.x, sd.y, 0))),
    "bench": {"pos": p3(BENCH), "seat": p3(seat), "face": p3(Vector((0, -1, 0)))},
    "path": [p3(Vector((x, y, ground_z(x, y)))) for x, y in PATH],
}
with open(os.path.join(GOUT, "world.json"), "w") as f:
    json.dump(world, f, separators=(",", ":"))
shutil.copy(HDRI, os.path.join(GOUT, "sky.hdr"))
shutil.copy(os.path.join(ROOT, "assets", "vroid", "sendagaya_shino", "Sendagaya Shino.vrm"), os.path.join(GOUT, "linh.vrm"))
shutil.copy(UAL, os.path.join(GOUT, "ual.glb"))
print("@@GAME done", len(colliders), "colliders")
