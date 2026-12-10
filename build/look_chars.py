import bpy, math, sys
from mathutils import Vector
sc = bpy.context.scene
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam)
cam.location = (0, -5.2, 1.15); cam.rotation_euler = (math.radians(88), 0, 0); cam.data.lens = 50; sc.camera = cam
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-30)); sun.data.energy = 3
w = bpy.data.worlds.new("W"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.33, 0.32, 1)
sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.filepath = sys.argv[-1]; bpy.ops.render.render(write_still=True)
