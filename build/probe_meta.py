import bpy, addon_utils
addon_utils.enable("rigify", default_set=True, persistent=False)
bpy.ops.object.armature_basic_human_metarig_add()
m = bpy.context.object
for b in m.data.bones:
    if any(k in b.name for k in ("f_","thumb","palm")): continue
    print("B", b.name, tuple(round(v,3) for v in b.head_local), tuple(round(v,3) for v in b.tail_local), b.parent.name if b.parent else "-")
