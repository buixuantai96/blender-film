"""Khối dựng sẵn (blockout) có tô màu phẳng cho Tripo image/multiview-to-3D.

Mỗi mô hình: kích thước thật (mét), render vuông góc trước / phải / sau / trái + một góc 3/4, nền trắng.
blender -b --factory-startup --python build/tripo_blockouts.py
-> assets/tripo/input/<tên>/{front,right,back,left,three_quarter}.png, <tên>_blockout.glb, dims.json
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "assets", "tripo", "input")
os.makedirs(OUT, exist_ok=True)


def reset():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)


_mats = {}


def mat(name, rgb):
    if name not in _mats:
        m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
        _mats[name] = m
    return _mats[name]


def box(name, size, loc, m, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("bv", "BEVEL"); b.width = bevel; b.segments = 2
    o.data.materials.append(m)
    return o


def cyl(name, r, h, loc, m, verts=16, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=h, location=loc)
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    return o


def sphere(name, r, loc, m):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=16, ring_count=8)
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def roof(name, w, h, z, m, lift=0.05):
    """mái đèn: chóp 4 mặt dẹt, 4 góc vểnh lên"""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    s = w / 2
    corners = [bm.verts.new((x * s, y * s, z + lift)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mids = [bm.verts.new((x * s * 0.92, y * s * 0.92, z)) for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0))]
    top = bm.verts.new((0, 0, z + h))
    under = bm.verts.new((0, 0, z - 0.03))
    ring = []
    for i in range(4): ring += [corners[i], mids[i]]
    for i in range(8):
        a, b = ring[i], ring[(i + 1) % 8]
        bm.faces.new((a, b, top)); bm.faces.new((b, a, under))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(m)
    return o


def arrow_board(name, length, height, thick, loc, direction, m):
    """tấm biển hình mũi tên, mũi chỉ theo +X (direction=1) hoặc -X (-1)"""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    L, H, tip = length, height, height * 0.7
    pts2 = [(-L / 2, -H / 2), (L / 2 - tip, -H / 2), (L / 2, 0), (L / 2 - tip, H / 2), (-L / 2, H / 2)]
    for y in (-thick / 2, thick / 2):
        for x, z in pts2: bm.verts.new((x * direction, y, z))
    bm.verts.ensure_lookup_table()
    v = bm.verts; n = len(pts2)
    f1 = bm.faces.new([v[i] for i in range(n)]); f2 = bm.faces.new([v[n + i] for i in reversed(range(n))])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v[i], v[n + i], v[n + j], v[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = loc; o.data.materials.append(m)
    return o


STONE = (0.42, 0.40, 0.37); STONE_D = (0.30, 0.29, 0.27); MOSS = (0.22, 0.36, 0.12)
GLOW = (1.0, 0.62, 0.22); DARK = (0.05, 0.04, 0.04)
WOOD = (0.36, 0.20, 0.10); WOOD_L = (0.55, 0.36, 0.20); WOOD_D = (0.22, 0.12, 0.06); ROCK = (0.40, 0.39, 0.38)


def lantern():
    s, sd, mo = mat("stone", STONE), mat("stone_dark", STONE_D), mat("moss", MOSS)
    box("base", (0.56, 0.56, 0.12), (0, 0, 0.06), sd, 0.015)
    cyl("base_moss", 0.2, 0.02, (0.12, 0.12, 0.125), mo, 12)
    cyl("post", 0.09, 0.38, (0, 0, 0.31), s, 12)
    box("platform", (0.44, 0.44, 0.08), (0, 0, 0.54), sd, 0.012)
    box("firebox", (0.30, 0.30, 0.28), (0, 0, 0.72), s, 0.01)
    box("window_f", (0.14, 0.02, 0.14), (0, -0.152, 0.73), mat("glow", GLOW))      # cửa sổ vuông trước / sau
    box("window_b", (0.14, 0.02, 0.14), (0, 0.152, 0.73), mat("glow", GLOW))
    cyl("window_r", 0.06, 0.02, (0.152, 0, 0.73), mat("dark", DARK), 16).rotation_euler.y = math.pi / 2   # cửa tròn hai bên
    cyl("window_l", 0.06, 0.02, (-0.152, 0, 0.73), mat("dark", DARK), 16).rotation_euler.y = math.pi / 2
    roof("roof", 0.62, 0.20, 0.87, s, 0.05)
    cyl("roof_moss", 0.16, 0.03, (-0.06, -0.05, 0.94), mo, 10).rotation_euler.x = 0.35
    cyl("finial_neck", 0.035, 0.05, (0, 0, 1.09), s, 10)
    sphere("finial", 0.06, (0, 0, 1.15), s)
    cyl("finial_tip", 0.035, 0.05, (0, 0, 1.22), s, 10, r2=0.0)
    return dict(name="stone_lantern", height=1.25, width=0.62, depth=0.62,
                prompt="stylized anime japanese stone lantern (toro), weathered warm grey granite, patches of green moss on the "
                       "roof and base, warm glowing square paper window, ghibli style, hand-painted texture, game-ready, "
                       "clean silhouette, no ground plane")


def signpost():
    w, wl, wd, rk = mat("wood", WOOD), mat("wood_light", WOOD_L), mat("wood_dark", WOOD_D), mat("rock", ROCK)
    box("post", (0.1, 0.1, 1.75), (0, 0, 0.875), w, 0.01)
    box("cap", (0.18, 0.18, 0.03), (0, 0, 1.765), wd, 0.005)
    roof("cap_roof", 0.22, 0.08, 1.78, wd, 0.0)
    arrow_board("board_upper", 0.62, 0.15, 0.03, (0.26, -0.066, 1.48), 1, wl)
    arrow_board("board_lower", 0.55, 0.15, 0.03, (-0.23, -0.066, 1.24), -1, wl)
    for i, (x, y, r) in enumerate(((0.12, 0.05, 0.09), (-0.1, 0.1, 0.07), (0.02, -0.13, 0.08), (-0.13, -0.07, 0.06))):
        o = sphere(f"stone{i}", r, (x, y, r * 0.45), rk); o.scale.z = 0.6
    return dict(name="wooden_signpost", height=1.86, width=0.85, depth=0.3,
                prompt="stylized anime wooden roadside signpost, one square post with a small pitched cap, two arrow-shaped "
                       "boards pointing left and right (blank, no text), a few small stones around the foot, ghibli style, "
                       "hand-painted wood texture, game-ready, clean silhouette, no ground plane")


def bench():
    w, wl, wd = mat("wood", WOOD), mat("wood_light", WOOD_L), mat("wood_dark", WOOD_D)
    for i, y in enumerate((-0.13, 0.0, 0.13)):                     # 3 tấm ván mặt ghế
        box(f"seat{i}", (1.5, 0.12, 0.045), (0, y, 0.44), wl, 0.008)
    for x in (-0.6, 0.6):
        for y in (-0.15, 0.15):
            box(f"leg_{x}_{y}", (0.07, 0.07, 0.42), (x, y, 0.21), w, 0.006)
        box(f"rail_{x}", (0.07, 0.36, 0.06), (x, 0, 0.12), wd, 0.006)          # thanh giằng
        box(f"back_post_{x}", (0.06, 0.06, 0.42), (x, 0.17, 0.66), w, 0.006).rotation_euler.x = -0.15
    for i, z in enumerate((0.62, 0.78)):                             # 2 ván tựa lưng
        box(f"back{i}", (1.45, 0.035, 0.1), (0, 0.2 + (z - 0.62) * 0.15, z), wl, 0.008).rotation_euler.x = -0.15
    return dict(name="wooden_bench", height=0.86, width=1.5, depth=0.45,
                prompt="stylized anime wooden park bench with backrest, three plank seat, two plank backrest, chunky square "
                       "legs, slightly worn warm brown wood, ghibli style, hand-painted texture, game-ready, clean "
                       "silhouette, no ground plane")


def render_views(info):
    d = os.path.join(OUT, info["name"]); os.makedirs(d, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.cavity_type = "BOTH"
    sh.show_shadows = True; sh.shadow_intensity = 0.25; sh.show_object_outline = False
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.display.shading.background_type = "VIEWPORT"; sh.background_color = (1, 1, 1)
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 1024
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    H, W = info["height"], max(info["width"], info["depth"])
    zc = H / 2
    span = max(H, W) * 1.25
    views = {"front": (0, -1, 0), "right": (1, 0, 0), "back": (0, 1, 0), "left": (-1, 0, 0)}
    for vn, (x, y, z) in views.items():
        cam.data.type = "ORTHO"; cam.data.ortho_scale = span
        cam.location = Vector((x, y, 0)) * 10 + Vector((0, 0, zc))
        cam.rotation_euler = (-(Vector((x, y, 0)))).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(d, vn + ".png"); bpy.ops.render.render(write_still=True)
    cam.data.type = "PERSP"; cam.data.lens = 50
    dirv = Vector((0.75, -1.0, 0.55)).normalized()
    cam.location = dirv * (span * 1.7) + Vector((0, 0, zc))
    cam.rotation_euler = (Vector((0, 0, zc)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(d, "three_quarter.png"); bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    # khối để so sánh / làm mốc kích thước khi thay bằng mô hình Tripo
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=os.path.join(d, info["name"] + "_blockout.glb"), use_selection=True,
                              export_format="GLB", export_apply=True)
    json.dump({k: info[k] for k in ("name", "height", "width", "depth")}, open(os.path.join(d, "dims.json"), "w"), indent=2)
    with open(os.path.join(d, "prompt.txt"), "w", encoding="utf8") as f: f.write(info["prompt"] + "\n")


summary = []
for build in (lantern, signpost, bench):
    reset(); info = build(); render_views(info)
    summary.append({k: info[k] for k in ("name", "height", "width", "depth")})
print("@@DONE", summary)
