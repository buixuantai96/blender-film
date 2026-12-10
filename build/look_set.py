import bpy, math, sys
from mathutils import Vector
sc = bpy.context.scene
out = sys.argv[-1]
def cam(name, loc, look, lens=28):
    c = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(c)
    c.location = loc; d = Vector(look) - Vector(loc); c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens
    return c
w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.015, 0.03, 1)
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 960, 540
sc.frame_set(100)
for n, loc, look, lens in (("int", (0.9, -1.0, 1.55), (-0.1, 1.3, 1.0), 24), ("ext", (1.5, -6.5, 1.6), (0.3, -1.2, 1.8), 30)):
    sc.camera = cam(n, loc, look, lens); sc.render.filepath = f"{out}_{n}.png"; bpy.ops.render.render(write_still=True)
