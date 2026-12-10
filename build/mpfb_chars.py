"""Dựng 3 nhân vật chi tiết bằng MPFB (MakeHuman CC0) -> assets/mpfb_chars.blend
Mỗi nhân vật: basemesh + da SSS + mắt + lông mày + mi + tóc + quần áo + rig mixamo, trong collection MH_<TAG>.
"""
import bpy, os, glob, shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PICK = os.path.join(ROOT, "assets", "makehuman", "picked")

from bl_ext.blender_org.mpfb.services.humanservice import HumanService  # noqa: E402

USER_DATA = os.path.join(bpy.utils.extension_path_user("bl_ext.blender_org.mpfb", create=True), "data")


def install_assets():
    for d in os.listdir(PICK):
        if d == "packs":
            continue
        shutil.copytree(os.path.join(PICK, d), os.path.join(USER_DATA, d), dirs_exist_ok=True)


def rel(sub, folder, ext):
    f = glob.glob(os.path.join(USER_DATA, sub, folder, "*" + ext))
    assert f, (sub, folder, ext)
    return folder + "/" + os.path.basename(f[0])


def pheno(gender, age, muscle, weight, height, proportions=0.5, cup=0.5, firm=0.5):
    return dict(gender=gender, age=age, muscle=muscle, weight=weight, proportions=proportions,
                height=height, cupsize=cup, firmness=firm,
                race=dict(asian=1.0, caucasian=0.0, african=0.0))


SPEC = {
    # tuổi: 0.5 = 25t, 1.0 = 90t
    "TU": dict(ph=pheno(1.0, 0.86, 0.35, 0.45, 0.50), skin="old_asian_male", hair="short04",
               brows="eyebrow001", clothes=["male_casualsuit04", "shoes01"], hair_tint=(0.0, 2.2), cloth_tint=(0.55, 0.75, 0.97)),
    "LINH": dict(ph=pheno(0.0, 0.49, 0.45, 0.40, 0.62, cup=0.45), skin="young_asian_female", hair="ponytail01",
                 brows="eyebrow010", clothes=["female_casualsuit01", "shoes02"], hair_tint=(0.6, 0.25), cloth_tint=(0.8, 0.9, 0.24)),
    "HUY": dict(ph=pheno(1.0, 0.53, 0.55, 0.50, 0.58), skin="young_asian_male", hair="short02",
                brows="eyebrow001", clothes=["male_casualsuit02", "shoes01"], hair_tint=(0.6, 0.25), cloth_tint=(0.15, 0.55, 0.5)),
}


def tint(obj, sat, val, hue=0.5):
    """Đổi màu tóc/quần áo: chèn Hue/Sat/Value ngay sau texture màu (diffuseTexture)."""
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        for link in list(nt.links):
            if link.from_node.name == "diffuseTexture" and link.from_socket.name == "Color":
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = sat
                hsv.inputs["Value"].default_value = val
                hsv.inputs["Hue"].default_value = hue
                fs, ts = link.from_socket, link.to_socket
                nt.links.remove(link)
                nt.links.new(fs, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], ts)


def build(tag, x):
    s = SPEC[tag]
    info = HumanService._create_default_human_info_dict()
    info.update(
        name=f"MH_{tag}", phenotype=s["ph"], rig="mixamo",
        eyes=rel("eyes", "high-poly", ".mhclo"),
        eyebrows=rel("eyebrows", s["brows"], ".mhclo"),
        eyelashes=rel("eyelashes", "eyelashes01", ".mhclo"),
        hair=rel("hair", s["hair"], ".mhclo"),
        clothes=[rel("clothes", c, ".mhclo") for c in s["clothes"]],
        skin_mhmat=rel("skins", s["skin"], ".mhmat"),
        skin_material_type="ENHANCED_SSS", eyes_material_type="MAKESKIN",
        alternative_materials={},
    )
    st = HumanService.get_default_deserialization_settings()
    st["subdiv_levels"] = 1
    body = HumanService.deserialize_from_dict(info, st)
    rig = body.parent
    assert rig and rig.type == "ARMATURE", body.parent
    rig.name = f"MHRIG_{tag}"
    col = bpy.data.collections.new(f"MH_{tag}")
    bpy.context.scene.collection.children.link(col)
    objs = [rig] + [o for o in bpy.data.objects if o.parent in (rig, body)]
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    for o in objs:
        if o.name.lower().endswith(s["hair"]) or s["hair"] in o.name:
            tint(o, *s["hair_tint"])
        if "casualsuit" in o.name:
            tint(o, *s["cloth_tint"])
    rig.location.x = x
    h = max((rig.matrix_world @ o.matrix_world.inverted() @ o.matrix_world @ __import__("mathutils").Vector(v)).z
            for o in [body] for v in o.bound_box)
    print(f"@@MH {tag}: objs={[o.name for o in objs]} height~{h:.2f}")
    return col


if __name__ == "__main__":
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    install_assets()
    for t, x in (("TU", -0.9), ("LINH", 0.0), ("HUY", 0.9)):
        build(t, x)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "assets", "mpfb_chars.blend"))
