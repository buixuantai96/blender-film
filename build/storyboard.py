import bpy, sys, json
sc = bpy.context.scene
out, frames = sys.argv[-2], [int(x) for x in sys.argv[-1].split(",")]
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 8
sc.render.resolution_x, sc.render.resolution_y = 640, 360
if not sc.world:
    w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.015, 0.03, 1)
for f in frames:
    sc.frame_set(f)
    ms = [m for m in sc.timeline_markers if m.frame <= f and m.camera]
    sc.camera = max(ms, key=lambda m: m.frame).camera
    sc.render.filepath = f"{out}/sb_{f:05d}.png"; bpy.ops.render.render(write_still=True)
