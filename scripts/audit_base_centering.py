#!/usr/bin/env python3
"""Center gallery pieces on their physical support at both levels of detail.

The lowest 5% of the full-resolution model captures plinths, feet and paws.
This contact box excludes many silhouette
overhangs, including lion tails and camel heads. Record offsets normalized by
height so LOD1 decimation cannot change which contact points set the pivot.
Wall-mounted pieces have no floor contact. Center those on their full bounds.

Run python3 scripts/audit_base_centering.py [--check] with DracoPy.
"""
import glob
import json
import math
import os
import re
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_glb(path):
    d = open(path, "rb").read()
    assert d[:4] == b"glTF", path
    ln = struct.unpack("<I", d[12:16])[0]
    js = json.loads(d[20:20 + ln])
    off = 20 + ln
    binchunk = None
    if off < len(d):
        bln = struct.unpack("<I", d[off:off + 4])[0]
        binchunk = d[off + 8:off + 8 + bln]
    return js, binchunk


def accessor(js, binchunk, idx):
    acc = js["accessors"][idx]
    bv = js["bufferViews"][acc["bufferView"]]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    fmt = {5126: "f", 5123: "H", 5125: "I", 5121: "B", 5122: "h"}[acc["componentType"]]
    stride = bv.get("byteStride", struct.calcsize(fmt) * comps)
    return [struct.unpack_from("<" + fmt * comps, binchunk, start + i * stride)
            for i in range(acc["count"])]


def mat_mul(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4))
            for r in range(4) for c in range(4)]


def node_mat(node):
    if "matrix" in node:
        m = node["matrix"]  # column-major
        return [m[c * 4 + r] for r in range(4) for c in range(4)]
    t = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    s = node.get("scale", [1, 1, 1])
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    M = [0] * 16
    for r in range(3):
        for c in range(3):
            M[r * 4 + c] = R[r][c] * s[c]
        M[r * 4 + 3] = t[r]
    M[15] = 1
    return M


IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def world_verts(path):
    import DracoPy
    js, binchunk = load_glb(path)
    verts = []

    def walk(ni, M):
        node = js["nodes"][ni]
        M2 = mat_mul(M, node_mat(node))
        if "mesh" in node:
            for prim in js["meshes"][node["mesh"]]["primitives"]:
                ext = prim.get("extensions", {}).get("KHR_draco_mesh_compression")
                if ext:
                    bv = js["bufferViews"][ext["bufferView"]]
                    start = bv.get("byteOffset", 0)
                    dm = DracoPy.decode(binchunk[start:start + bv["byteLength"]])
                    pos = [tuple(float(c) for c in p) for p in dm.points]
                else:
                    pos = accessor(js, binchunk, prim["attributes"]["POSITION"])
                for p in pos:
                    verts.append(tuple(
                        M2[r * 4] * p[0] + M2[r * 4 + 1] * p[1] +
                        M2[r * 4 + 2] * p[2] + M2[r * 4 + 3] for r in range(3)))
        for c in node.get("children", []):
            walk(c, M2)

    for ni in js["scenes"][js.get("scene", 0)]["nodes"]:
        walk(ni, IDENT)
    return verts


def bbox(vs):
    return (min(v[0] for v in vs), max(v[0] for v in vs),
            min(v[1] for v in vs), max(v[1] for v in vs),
            min(v[2] for v in vs), max(v[2] for v in vs))


def is_wall(p):
    """Mirror isWallMountedProduct() in js/catalog.js."""
    if not p:
        return False
    name = (p.get("name") or "").lower()
    cats = [c.lower() for c in p.get("categories") or []]
    d = p.get("dimensions_cm")
    if any("wall art" in c or "настенные" in c for c in cats):
        return True
    description = (p.get("description") or "").lower().replace("-", " ")
    if "wall mounted composition" in description:
        return True
    if "wall panel" in name or "принт" in name or "print" in name:
        return True
    if "иерусалимская стена" in name:
        return True
    if d and d["length"] <= 4.5 and d["height"] >= 20 and d["width"] >= 20:
        return True
    return False


def analyze(path, product):
    vs = world_verts(path)
    x0, x1, y0, y1, z0, z1 = bbox(vs)
    H = y1 - y0
    band = [v for v in vs if v[1] <= y0 + 0.05 * H]
    bx0, bx1, _, _, bz0, bz1 = bbox(band)
    off = ((bx0 + bx1) / 2 - (x0 + x1) / 2, (bz0 + bz1) / 2 - (z0 + z1) / 2)
    return {"supported": not is_wall(product), "off_m": off, "off_cm": math.hypot(*off) * 100,
            "height_m": H, "name": (product or {}).get("name", "?")}


def main():
    check = "--check" in sys.argv
    cat = json.load(open(os.path.join(REPO, "data/catalog.json")))
    by_sku = {}
    for it in cat:
        sku = re.sub(r"[^A-Za-z0-9._-]+", "_", (it.get("sku") or "").strip())
        if sku and (sku not in by_sku or "/ru/" not in it["url"]):
            by_sku[sku] = it
    results = {}
    for path in sorted(glob.glob(os.path.join(REPO, "models/*/*.glb"))):
        stem = os.path.basename(path)[:-4]
        results[stem] = analyze(path, by_sku.get(stem))
    gated = {k: v for k, v in results.items() if v["supported"]}
    print(f"models {len(results)}, supported {len(gated)}, "
          f"shift >0.5cm {sum(v['off_cm'] > 0.5 for v in gated.values())}, "
          f">1cm {sum(v['off_cm'] > 1 for v in gated.values())}, "
          f">2cm {sum(v['off_cm'] > 2 for v in gated.values())}")
    for k, v in sorted(gated.items(), key=lambda kv: -kv[1]["off_cm"])[:10]:
        print(f"  {k} {v['name'][:36]} off {v['off_cm']:.2f} cm "
              f"({v['off_m'][0] * 100:.2f}, {v['off_m'][1] * 100:.2f})")
    lines = [
        "/**",
        " * Generated by scripts/audit_base_centering.py from full-resolution GLBs.",
        " * SKU filename -> [dx, dz] of the support footprint center relative",
        " * to the full bounding-box center, in units of sculpture height.",
        " * Includes feet and base plates. Wall-mounted pieces stay centered",
        " * on their full bounds.",
        " */",
        "export const BASE_CENTER_OFFSETS = {",
    ]
    for k in sorted(gated):
        v = gated[k]
        lines.append(f"  '{k}': [{v['off_m'][0] / v['height_m']:.5f}, "
                     f"{v['off_m'][1] / v['height_m']:.5f}],")
    lines.append("};")
    out = os.path.join(REPO, "js/models/base-centers.js")
    source = "\n".join(lines) + "\n"
    if check:
        if open(out).read() != source:
            sys.exit("Stale base-centers.js. Regenerate with scripts/audit_base_centering.py")
        return
    open(out, "w").write(source)
    print("wrote", out, len(gated), "entries")


if __name__ == "__main__":
    main()
