import bpy, sys, time
sc = bpy.context.scene
out, frames = sys.argv[-2], [int(x) for x in sys.argv[-1].split(",")]
pct = int(sys.argv[-3]) if sys.argv[-3].isdigit() else 100
sc.render.resolution_percentage = pct
for f in frames:
    sc.frame_set(f)
    ms = [m for m in sc.timeline_markers if m.frame <= f and m.camera]
    sc.camera = max(ms, key=lambda m: m.frame).camera
    t = time.time(); sc.render.filepath = f"{out}/f_{f:05d}.png"; bpy.ops.render.render(write_still=True)
    print(f"@@T {f} {time.time()-t:.1f}s")
