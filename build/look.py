"""Look: đêm, mưa, mặt đường ướt, toon cho nhân vật và nội thất, render settings. Dùng script của bộ skill:
- blender-time-of-day/scene_mood.py: bầu trời đêm, ánh sáng thành phố, sương
- blender-weather-fx/precipitation.py: mưa Geometry Nodes, lặp liền mạch, dừng ở mặt đường / mái / trần tiệm
- blender-weather-fx/surface_weather.py: mặt đường ướt, vũng nước có gợn, vệt nước trên tường
- blender-stylized-npr/toon_setup.py: toon 3 dải, ánh sáng của cảnh (EEVEE), viền mực cho nhân vật
Chạy: blender -b blend/film_anim.blend -P build/look.py   → blend/film_final.blend
"""
import json, os, sys
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SK = os.path.join(ROOT, ".claude", "skills")
for d in ("blender-time-of-day", "blender-weather-fx", "blender-stylized-npr"):
    sys.path.insert(0, os.path.join(SK, d, "scripts"))
import scene_mood, precipitation, surface_weather, toon_setup  # noqa: E402

sc = bpy.context.scene
out = {}
# keep our practical lights: scene_mood only adds ENV_* objects and the world
out["mood"] = scene_mood.run(time="night", city_glow=0.25, stars=0.0, fog_visibility=160, keep_view=True)
ext = [n for n in ("Street", "Kerb", "Awning", "FacadeL", "FacadeR", "FacadeUp", "SignBoard", "Opp0", "Opp1", "Opp2", "Opp3") if n in bpy.data.objects]
out["surface"] = surface_weather.run(objects=ext, wetness=0.75, puddles=0.45, ripples=1.0, streaks=0.4)
sc.camera = bpy.data.objects["S01_ext"]
out["rain"] = precipitation.run(type="rain", intensity="heavy", ground=["Street", "Kerb", "Awning"],
                                wind=(0.6, 0.2), distance=14.0, max_count=250000)
# chỉ mưa ngoài ngõ: box từ y = -12 tới mặt tiền (-1.32), x -7..7, cao 6 m (mưa nhìn qua cửa kính vẫn thấy)
rain = bpy.data.objects["ENV_Weather_Rain"]; rm = rain.modifiers[0]
ids = {i.name: i.identifier for i in rm.node_group.interface.items_tree if getattr(i, "in_out", "") == "INPUT"}
vol0 = out["rain"]["box_m"][0] * out["rain"]["box_m"][1] * out["rain"]["box_m"][2]
size = (14.0, 10.68, 6.0)
getattr(rm.properties.inputs, ids["Size"]).value = size
getattr(rm.properties.inputs, ids["Count"]).value = int(out["rain"]["count"] * size[0] * size[1] * size[2] / vol0)
rain.location = (0.0, -12.0 + size[1] / 2, 0.0)
out["rain"]["box_m"] = size
fog = bpy.data.objects.get("ENV_Mood_Fog")
if fog: bpy.data.objects.remove(fog)   # sương thể tích làm loá biển hiệu và cửa kính
for n, e in (("L_StreetSodium", 2600), ("L_SignGlow", 400), ("L_ShopSpill", 600)):
    bpy.data.objects[n].data.energy = e

chars = [o.name for c in ("CH_TU", "CH_LINH", "CH_HUY") for o in bpy.data.collections[c].all_objects if o.type == "MESH"]
props = [o.name for o in bpy.data.collections["SET_Interior"].all_objects if o.type == "MESH"] + \
        [o.name for o in bpy.data.collections["PROP_Watch"].all_objects if o.type == "MESH"] + \
        [o.name for o in bpy.data.objects if o.name.startswith(("Tweezers", "WatchInHand")) and o.type == "MESH"]
skip = {"LampBulb", "CeilBulb"}
props = [n for n in props if n not in skip and not bpy.data.objects[n].name.endswith("Bulb")]
# toon "key": N·L theo một đèn sun riêng (ánh đèn bàn ấm hắt từ trước-trái-trên), không phụ thuộc độ sáng cảnh
import math
key = bpy.data.objects.new("NPR_KeySun", bpy.data.lights.new("NPR_KeySun", "SUN")); sc.collection.objects.link(key)
key.data.energy = 0.0; key.rotation_euler = (math.radians(50), math.radians(-18), math.radians(-35))
out["toon_set"] = {k: v for k, v in toon_setup.run(objects=props, bands=3, lighting="key", light="NPR_KeySun", shadow_tint=(0.60, 0.50, 0.58),
                                                   rim=0.1, outline=0.0).items() if k != "objects"}
out["toon_chars"] = {k: v for k, v in toon_setup.run(objects=chars, bands=3, lighting="key", light="NPR_KeySun", shadow_tint=(0.72, 0.56, 0.62),
                                                     rim=0.35, outline=0.0035, outline_color=(0.12, 0.07, 0.06)).items() if k != "objects"}

# render
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.eevee.taa_render_samples = 24
sc.eevee.use_shadows = True
sc.render.use_motion_blur = False
sc.view_settings.view_transform = "Standard"  # toon_setup: màu chọn là màu ra
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.render.film_transparent = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blend", "film_final.blend"))
print("@@JSON@@" + json.dumps({k: (v if k != "toon_set" else {"materials": len(v.get("materials", []))}) for k, v in out.items()}, default=str)[:3000])
