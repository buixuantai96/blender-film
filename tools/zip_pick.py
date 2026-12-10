"""Fetch selected entries from a remote zip using HTTP range requests (no full download).
usage: python zip_pick.py list            -> writes zip_index.json
       python zip_pick.py get PATTERN...  -> extracts matching entries into OUT (parallel)
"""
import sys, os, json, struct, zlib, urllib.request, concurrent.futures as cf, fnmatch

URL = "https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"
ROOT = os.path.join(os.path.dirname(__file__), "..", "assets", "makehuman")
OUT = os.path.join(ROOT, "picked")
IDX = os.path.join(ROOT, "zip_index.json")
UA = {"User-Agent": "asset-fetch/1.0"}


def rng(a, b):
    req = urllib.request.Request(URL, headers={**UA, "Range": f"bytes={a}-{b}"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            err = e
    raise err


def size():
    req = urllib.request.Request(URL, method="HEAD", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def build_index():
    n = size()
    tail = rng(n - 65536 - 22, n - 1)
    p = tail.rfind(b"PK\x05\x06")
    _, _, _, _, cnt, cd_size, cd_off, _ = struct.unpack("<4sHHHHIIH", tail[p:p + 22])
    cd = rng(cd_off, cd_off + cd_size - 1)
    ents, i = [], 0
    while i < len(cd):
        (sig, _, _, flag, meth, _, _, crc, csz, usz, fnl, exl, cml, _, _, _, off) = struct.unpack(
            "<IHHHHHHIIIHHHHHII", cd[i:i + 46])
        name = cd[i + 46:i + 46 + fnl].decode("utf-8", "replace")
        ents.append(dict(name=name, meth=meth, csz=csz, usz=usz, off=off, crc=crc))
        i += 46 + fnl + exl + cml
    json.dump(ents, open(IDX, "w"), indent=0)
    print(len(ents), "entries; total", sum(e["usz"] for e in ents))


def fetch(e):
    dst = os.path.join(OUT, e["name"])
    if os.path.exists(dst) and os.path.getsize(dst) == e["usz"]:
        return e["name"], "cached"
    hdr = rng(e["off"], e["off"] + 29)
    fnl, exl = struct.unpack("<HH", hdr[26:30])
    start = e["off"] + 30 + fnl + exl
    data = rng(start, start + e["csz"] - 1) if e["csz"] else b""
    if e["meth"] == 8:
        data = zlib.decompress(data, -15)
    assert zlib.crc32(data) & 0xFFFFFFFF == e["crc"], e["name"]
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(data)
    return e["name"], len(data)


def get(patterns):
    ents = [e for e in json.load(open(IDX)) if not e["name"].endswith("/")
            and any(fnmatch.fnmatch(e["name"], p) for p in patterns)]
    print(len(ents), "files,", sum(e["csz"] for e in ents) // 1024, "KB compressed", flush=True)
    with cf.ThreadPoolExecutor(8) as ex:
        for name, r in ex.map(fetch, ents):
            print(r, name, flush=True)


if __name__ == "__main__":
    os.makedirs(ROOT, exist_ok=True)
    if sys.argv[1] == "list":
        build_index()
    else:
        get(sys.argv[2:])
