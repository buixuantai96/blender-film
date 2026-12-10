"""Tải model + HDRI CC0 từ Poly Haven (api.polyhaven.com) dạng glTF, kiểm md5 khi API có cung cấp.
Ra: assets/polyhaven/<id>/... ; assets/polyhaven/manifest.json (nguồn, giấy phép, kích thước)
"""
import hashlib, json, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "polyhaven"
UA = {"User-Agent": "blender-film-asset-fetch/1.0"}
MODELS = {  # id: độ phân giải texture
    "vintage_pocket_watch": "2k", "wall_clock": "1k", "mantel_clock_01": "1k", "vintage_grandfather_clock_01": "1k",
    "alarm_clock_01": "1k", "vintage_telephone_wall_clock": "1k", "desk_lamp_arm_01": "1k", "magnifying_glass_01": "1k",
    "vintage_suitcase": "1k", "wooden_stool_02": "1k", "vintage_wooden_drawer_01": "1k", "screwdrivers_02": "1k",
    "pliers": "1k", "wooden_display_shelves_01": "1k", "vintage_radio_transceiver": "1k", "potted_plant_02": "1k",
    "street_lamp_01": "1k",
}
HDRI = {"cobblestone_street_night": "1k"}


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            print("  retry", url, e.__class__.__name__); time.sleep(2 + 2 * k)
    raise SystemExit(f"failed: {url}")


def fetch(entry, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and (not entry.get("md5") or hashlib.md5(dest.read_bytes()).hexdigest() == entry["md5"]):
        return dest.stat().st_size
    data = get(entry["url"])
    if entry.get("md5") and hashlib.md5(data).hexdigest() != entry["md5"]:
        raise SystemExit(f"md5 mismatch: {entry['url']}")
    dest.write_bytes(data)
    return len(data)


def main():
    man = {}
    for aid, res in MODELS.items():
        files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
        g = files["gltf"][res]["gltf"]
        base = ROOT / aid
        n = fetch(g, base / pathlib.Path(g["url"]).name)
        for rel, e in g.get("include", {}).items():
            n += fetch(e, base / rel)
        man[aid] = dict(res=res, bytes=n, gltf=str((base / pathlib.Path(g["url"]).name).relative_to(ROOT)),
                        source=f"https://polyhaven.com/a/{aid}", license="CC0")
        print(f"{aid:32s} {res} {n/1e6:6.1f} MB")
    for aid, res in HDRI.items():
        files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
        e = files["hdri"][res]["hdr"]
        n = fetch(e, ROOT / "hdri" / pathlib.Path(e["url"]).name)
        man[aid] = dict(res=res, bytes=n, hdri=f"hdri/{pathlib.Path(e['url']).name}", source=f"https://polyhaven.com/a/{aid}", license="CC0")
        print(f"{aid:32s} {res} {n/1e6:6.1f} MB (HDRI)")
    (ROOT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print("total", round(sum(v["bytes"] for v in man.values()) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
