"""LOOKDEV cảnh đánh: thay 2 hình nộm previz bằng nhân vật VRoid thật, dựng nền cánh đồng hoàn chỉnh, cel-shade,
ánh chiều tà, tia lửa phát sáng. Giữ nguyên vũ đạo, shot list, máy quay và đồng hồ thời gian (tua chậm/đóng băng) của previz.
Chạy SAU previz_field.py + fight_previz.py trong cùng phiên Blender:
  PROPS=gen blender -b --factory-startup --python build/previz_field.py --python build/fight_previz.py \
        --python build/lookdev_fight.py -- [test | render]
  - Linh: VRoid Sendagaya Shino (CC0)          - Vi: VRoid AvatarSample_F (VRoid Hub: cho phép sửa, thương mại, bạo lực)
  - nền/cỏ/cây/trời/cel-shade: lấy nguyên các phần 2-6 của build/lookdev_field.py
-> blend/lookdev_fight.blend, review/lookdev_fight/f_####.png (đánh số theo frame phim như previz)
"""
import math
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BUILD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BUILD)
import vroid_walker as vw  # noqa: E402

G = bpy.app.driver_namespace["FIGHT"]          # globals của fight_previz.py
sc = bpy.context.scene
OUT = os.environ.get("OUTDIR") or os.path.join(ROOT, "review", "lookdev_fight")
VRM_L = os.path.join(ROOT, "assets", "vroid", "sendagaya_shino", "Sendagaya Shino.vrm")
VRM_V = os.path.join(ROOT, "assets", "vroid", "avatarsample_f", "AvatarSample_F.vrm")
F0, F1 = 0, 470
up = lambda z: Vector((0, 0, z))  # noqa: E731

# ---------------------------------------------------------------- 1. nhân vật VRoid thay hình nộm (trước khi có cỏ: frame_set còn nhẹ)
ALPHA = ("Eye", "FaceEyeline", "FaceEyelash", "FaceBrow", "FaceMouth", "HAIR")


def dress(pre, vrm, name):
    t = time.time()
    for o in pre.children: o.hide_render = True; o.hide_viewport = True
    coll = bpy.data.collections.new(name.upper()); sc.collection.children.link(coll)
    objs = vw._import(vrm, coll)
    arm = next(o for o in objs if o.type == "ARMATURE"); arm.name = name
    ratio = vw.retarget(pre, arm, sc, (F0, F1 + 1), F0, F1 - F0 + 1)
    arm.rotation_mode = "XYZ"
    for f in range(F0, F1 + 1):          # gốc = gốc hình nộm, xoay 180° (VRM nhìn +Y, UAL nhìn -Y)
        sc.frame_set(f)
        arm.location = pre.matrix_world.translation; arm.rotation_euler = (0, 0, pre.matrix_world.to_euler().z + math.pi)
        arm.keyframe_insert("location", frame=f); arm.keyframe_insert("rotation_euler", frame=f)
    for m in {s.material for o in objs if o.type == "MESH" for s in o.material_slots if s.material}:
        if not m.node_tree or not any(k in m.name for k in ALPHA): continue
        nt = m.node_tree; bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
        if bs and tex and not bs.inputs["Alpha"].is_linked: nt.links.new(tex.outputs["Alpha"], bs.inputs["Alpha"])
        m.surface_render_method = "BLENDED" if ("Highlight" in m.name or "Extra" in m.name) else "DITHERED"
    print(f"@@DRESS {name} ratio {ratio:.3f} {time.time() - t:.0f}s")
    return arm, coll


L0, V0 = G["L"], G["V"]
LINH, CL = dress(L0, VRM_L, "Linh")
VI, CV = dress(V0, VRM_V, "Vi")
RIG = {L0.name: LINH, V0.name: VI}


def B2(ob, b):
    """máy quay nhắm vào xương nhân vật VRoid thay vì hình nộm (HL/HV/B trong shot list gọi hàm này)"""
    t = RIG.get(ob.name)
    if t: return t.matrix_world @ t.pose.bones[vw.MAP[b]].head
    return ob.matrix_world @ ob.pose.bones[b].head


G["B"] = B2
# mặt: xương đầu VRoid bắt đầu ở gáy -> điểm nhìn thấp hơn hình nộm để mắt nằm 1/3 trên khung
G["HL"] = lambda: B2(L0, "DEF-head") + up(0.0)  # noqa: E731
G["HV"] = lambda: B2(V0, "DEF-head") + up(0.0)  # noqa: E731


def palm(rig, bone):
    pb = rig.pose.bones[bone]; return rig.matrix_world @ ((pb.head + pb.tail) / 2)


# vũ khí: chuyển từ tay hình nộm sang tay VRoid, giữ hướng, dời cho chuôi nằm trong lòng bàn tay mới
sc.frame_set(F0)
for wn, pre, rig in (("Katana", L0, LINH), ("Spear", V0, VI)):
    w = bpy.data.objects[wn]; sc.frame_set(F0)
    # vị trí cũ trên tay hình nộm: tính từ xương (vũ khí đã bị hide_viewport nên matrix_world của nó là số cũ, không tin được)
    pm = pre.pose.bones["DEF-hand.R"]
    M = pre.matrix_world @ pm.matrix @ Matrix.Translation((0, pm.length, 0)) @ w.matrix_parent_inverse @ w.matrix_basis
    d = palm(rig, "J_Bip_R_Hand") - palm(pre, "DEF-hand.R")
    w.parent = rig; w.parent_type = "BONE"; w.parent_bone = "J_Bip_R_Hand"
    # tự tính không gian cha (armature @ pose xương @ dời tới đuôi xương): gán matrix_world sau khi đổi cha bị lệch vài mét
    dg = bpy.context.evaluated_depsgraph_get(); re = rig.evaluated_get(dg); pb = re.pose.bones["J_Bip_R_Hand"]
    P = re.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    w.matrix_parent_inverse = Matrix.Identity(4)
    w.matrix_basis = P.inverted() @ Matrix.Translation(d) @ M
    w.hide_render = False; w.hide_viewport = False          # là con của hình nộm nên đã bị ẩn cùng lúc ở dress()
CH = bpy.data.objects["Chain"]; CH.constraints[0].target = VI; CH.constraints[0].subtarget = "J_Bip_L_Hand"
if os.environ.get("WEAPONS", "detail") == "detail":     # katana/giáo chi tiết thay hộp previz (cùng trục cục bộ)
    import weapons_detail as wd  # noqa: E402
    wd.apply()

# máy quay riêng cho bản lookdev (previz nhắm theo hướng cố định nên bị thân/váy che, hoặc kiếm ra ngoài khung)
def bw(rig, b): return rig.matrix_world @ rig.pose.bones[b].head


def flat(v): v = Vector((v.x, v.y, 0)); return v.normalized()


def cam_A3(u):     # tay phải Vi nắm giáo: máy phía tay phải, chếch trước mặt; khung từ nắm tay lên tới mặt, cán giáo dựng dọc
    h = bw(VI, "J_Bip_R_Hand"); at = h.lerp(bw(VI, "J_Bip_C_Head"), A3_AIM)
    side = flat(bw(VI, "J_Bip_R_UpperArm") - bw(VI, "J_Bip_L_UpperArm"))
    toL = flat(bw(LINH, "J_Bip_C_Hips") - bw(VI, "J_Bip_C_Hips"))
    d = (side * A3_SIDE + toL * A3_FWD).normalized() * (A3_DIST - 0.25 * u)     # đẩy máy vào nhẹ
    return at + d + up(A3_UP), at


def cam_D2(u):     # Linh chém lần 1: qua vai Vi, lùi rộng, nhìn cao hơn để thấy lưỡi kiếm vung
    return HV0() + D2_OFF, bw(LINH, "J_Bip_C_Neck") + up(D2_UP)


A3_AIM, A3_SIDE, A3_FWD, A3_UP, A3_LENS, A3_DIST = (float(v) for v in os.environ.get("A3", "0.45,0.8,0.6,0.1,40,2.4").split(","))
D2_OFF = Vector([float(v) for v in os.environ.get("D2OFF", "0.7,1.6,0.35").split(",")])
D2_UP, D2_LENS = (float(v) for v in os.environ.get("D2", "0.35,32").split(","))
HV0 = G["HV"]
for s_ in G["S"]:
    if s_["name"].startswith("A3 "): s_["cam"], s_["lens"] = cam_A3, A3_LENS
    if s_["name"].startswith("D2 "): s_["cam"], s_["lens"] = cam_D2, D2_LENS

# ---------------------------------------------------------------- 2. nền: chạy nguyên phần 2-6 của lookdev_field.py
SRC = os.path.join(BUILD, "lookdev_field.py")
src = open(SRC, encoding="utf-8").read()
a = src.index("# ---------------------------------------------------------------- 1.")
b = src.index("# ---------------------------------------------------------------- 2.")
z = src.index("bpy.ops.wm.save_as_mainfile")
code = src[:a] + src[b:z]
code = code.replace('linh = [o.name for o in CHAR.all_objects if o.type == "MESH"]',
                    'linh = [o.name for c in ("LINH", "VI") for o in bpy.data.collections[c].all_objects if o.type == "MESH"]')
t = time.time()
exec(compile(code, SRC, "exec"), {"__name__": "lookdev_env", "__file__": SRC})
print(f"@@ENV {time.time() - t:.0f}s")

# ---------------------------------------------------------------- 3. chiều tà: nắng thấp, cam ấm, bóng dài
SUN = bpy.data.objects["Sun"]
SUN.rotation_euler = (math.radians(68), 0, math.radians(300))      # mặt trời thấp (cao ~22°), chiếu xiên ngang sân
SUN.data.color = (1.0, 0.68, 0.42); SUN.data.energy = 3.6
W = sc.world; HS = next(n for n in W.node_tree.nodes if n.type == "HUE_SAT")
BG = W.node_tree.nodes["Background"]
HS.inputs["Value"].default_value = 0.85
tint = W.node_tree.nodes.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"
sk = lambda socks, ident: next(s for s in socks if s.identifier == ident)  # noqa: E731  (Mix có nhiều cổng trùng tên A/B)
tint.inputs["Factor"].default_value = 0.55; sk(tint.inputs, "B_Color").default_value = (1.0, 0.72, 0.55, 1)
W.node_tree.links.new(HS.outputs["Color"], sk(tint.inputs, "A_Color"))
W.node_tree.links.new(sk(tint.outputs, "Result_Color"), BG.inputs["Color"])

# ---------------------------------------------------------------- 4. tia lửa / thép: phát sáng (anime VFX)
sp = bpy.data.materials["spark"]; spn = sp.node_tree.nodes
em = spn.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.75, 0.3, 1); em.inputs["Strength"].default_value = 25
sp.node_tree.links.new(em.outputs[0], next(n for n in spn if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
try:   # bloom: compositor Glare (Blender 5: node group gắn vào scene)
    ng = bpy.data.node_groups.new("FightComp", "CompositorNodeTree")
    rl = ng.nodes.new("CompositorNodeRLayers"); gl = ng.nodes.new("CompositorNodeGlare")
    out = ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    go = ng.nodes.new("NodeGroupOutput")
    gl.glare_type = "BLOOM" if hasattr(gl, "glare_type") else gl.glare_type
    for k, v in (("threshold", 1.2), ("size", 7), ("mix", 0.0)):
        if hasattr(gl, k): setattr(gl, k, v)
        elif k.capitalize() in gl.inputs: gl.inputs[k.capitalize()].default_value = v
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"]); ng.links.new(gl.outputs["Image"], go.inputs[0])
    sc.compositing_node_group = ng; sc.render.use_compositing = True
    print("@@BLOOM ok")
except Exception as e:  # noqa: BLE001
    print("@@BLOOM skip", e)

# ---------------------------------------------------------------- 5. render theo đồng hồ phim
C = G["C"]; S = G["S"]; place = G["place"]; box_freeze = G["box_freeze"]
sc.camera = C
SUN0 = (tuple(SUN.data.color), SUN.data.energy); SAT0 = HS.inputs["Saturation"].default_value


HZ = bpy.data.objects["Haze"]


def look(kind):
    sc.render.engine = "BLENDER_EEVEE"; HZ.hide_render = False
    SUN.data.color, SUN.data.energy = SUN0; HS.inputs["Saturation"].default_value = SAT0
    if kind.startswith("flash"):        # khung chớp: bóng đen trên nền trắng/đỏ, như previz
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading; sh.light = "FLAT"; sh.color_type = "SINGLE"; sh.single_color = (0.02, 0.02, 0.03)
        sh.show_shadows = False; sh.show_cavity = False; sh.show_object_outline = False
        sh.background_type = "VIEWPORT"
        W.color = sh.background_color[:]
        HZ.hide_render = True             # khối sương bao cả cảnh: Workbench vẽ nó thành hộp xám che nền
        sh.background_color = (1, 1, 1) if kind == "flash_w" else (0.9, 0.06, 0.05)
    elif kind == "freeze":              # đóng băng: nắng lạnh, trời bạc màu
        SUN.data.color = (0.62, 0.72, 1.0); SUN.data.energy = 2.4; HS.inputs["Saturation"].default_value = 0.35


sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = int(os.environ.get("PCT", "50"))
sc.eevee.taa_render_samples = int(os.environ.get("SAMPLES", "16"))
ONLY = {int(v) for v in os.environ.get("ONLY", "").split(",") if v}   # chỉ render vài khung xuất (thử nhanh)
if not ONLY: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "lookdev_fight.blend"))
os.makedirs(OUT, exist_ok=True)
TEST = "test" in sys.argv
if TEST or ONLY or "render" in sys.argv:
    k = 0; t0 = time.time(); n_done = 0
    for s in S:
        mid = s["n"] // 2
        for i in range(s["n"]):
            if (TEST and i != mid) or (ONLY and k not in ONLY): k += 1; continue
            st = s["s0"] + s["speed"] * i
            sc.frame_set(int(st), subframe=st - int(st))
            look(s["kind"])
            u = i / max(1, s["n"] - 1)
            loc, at = s["cam"](u)
            place(Vector(loc), Vector(at), s["lens"], s["roll"], s["shake"] * math.exp(-3 * u), k)
            out = os.path.join(OUT, f"f_{k:04d}.png")
            if TEST or ONLY or not os.path.exists(out):
                sc.render.filepath = out; bpy.ops.render.render(write_still=True); n_done += 1
                if n_done % 10 == 1: print(f"@@FRAME {k} {s['name']} {(time.time() - t0) / n_done:.1f}s/frame", flush=True)
            k += 1
        box_freeze.clear()
    print(f"@@RENDERED {n_done} in {time.time() - t0:.0f}s")
print("@@LOOKDEV_FIGHT DONE")
