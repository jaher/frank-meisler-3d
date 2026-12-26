"""Rebuild matte nickel jewellery from the original GLBs in bf345d7.

The C100A/B face, aperture and brass/silver disc follow primary reference
photos. The lapis outline uses the pre-existing face UV coordinates. A
single view cannot determine the exact bore depth or the reverse relief.
This also corrects C005A nickel and onyx response in both resolutions.
Requires Python with numpy, scipy, Pillow, opencv-python, DracoPy and
manifold3d. Run at repository root with --output /tmp/rebuilt.
"""

import argparse
import io
import json
import struct
import subprocess
from pathlib import Path

import DracoPy
import manifold3d as mm
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix, csgraph
from scipy.spatial import cKDTree


def edit_geo(j, views):
    prims = j["meshes"][0]["primitives"]

    def attrs(p):
        d = p["extensions"]["KHR_draco_mesh_compression"]
        m = DracoPy.decode(views[d["bufferView"]])
        ar = [
            m.get_attribute_by_unique_id(d["attributes"][k])["data"]
            for k in ["POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0", "COLOR_1"]
        ]
        return np.hstack(
            [
                ar[0] * 1000,
                *ar[1:4],
                ar[4] / 65535,
                np.full((len(ar[0]), 1), p["material"] + 1),
            ]
        ).astype(np.float32), m.faces.copy()

    def export(p, a, f):
        d = p["extensions"]["KHR_draco_mesh_compression"]
        keys = d["attributes"]
        assert a.shape[1] == 16
        a[:, 3:6] /= np.maximum(np.linalg.norm(a[:, 3:6], axis=1)[:, None], 1e-7)
        blob = DracoPy.encode(
            (a[:, :3] / 1000).astype(float),
            f,
            quantization_bits=16,
            compression_level=9,
            normals=a[:, 3:6].astype(float),
            tex_coord=a[:, 6:8].astype(float),
            normal_quantization_bits=12,
            tex_coord_quantization_bits=14,
            generic_attributes={
                3: a[:, 8:11].astype(float),
                4: np.rint(a[:, 11:15] * 65535).astype(np.uint16),
            },
        )
        m = DracoPy.decode(blob)
        uid = {att["attribute_type"]: att["unique_id"] for att in m.attributes}
        keys.update(
            POSITION=uid[0], NORMAL=uid[1], TEXCOORD_0=uid[3], COLOR_0=3, COLOR_1=4
        )
        views[d["bufferView"]] = blob
        for k, i in p["attributes"].items():
            acc = j["accessors"][i]
            acc["count"] = len(m.points)
            if k == "POSITION":
                acc.update(min=m.points.min(0).tolist(), max=m.points.max(0).tolist())
        j["accessors"][p["indices"]]["count"] = m.faces.size

    (a, f), (b, g), (eye, ef) = map(attrs, prims)
    data = np.vstack([a, b])
    faces = np.vstack([f, g + len(a)]).astype(np.uint32)
    points = data[:, :3]
    pairs = np.array(list(cKDTree(points).query_pairs(0.012)))
    count, groups = csgraph.connected_components(
        coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(data), len(data))),
        directed=False,
    )
    dest = np.unique(groups, return_index=True)[1][groups]
    data[:, :3] = points[dest]
    src = np.where(dest != np.arange(len(dest)))[0]
    body = mm.Manifold(
        mm.Mesh(
            data,
            faces,
            merge_from_vert=src.astype(np.uint32),
            merge_to_vert=dest[src].astype(np.uint32),
        )
    )
    print(body.status(), body.num_tri())
    # Through-bore along the short axis of the bail, 4.6 x 6.8 mm.
    tool = (
        mm.Manifold.cylinder(14, 1, 1, 40, True)
        .rotate((0, 90, 0))
        .scale((1, 2.3, 3.4))
        .translate((0, 42.1, -0.22))
    )
    result = body - tool
    assert result.genus() == 1
    out = result.to_mesh()
    data = out.vert_properties.copy()
    faces = out.tri_verts.copy()
    side = data[:, 15] < 0.5
    data[side, 3:6] = np.column_stack(
        [
            np.zeros(sum(side)),
            (42.1 - data[side, 1]) / 2.3**2,
            (-0.22 - data[side, 2]) / 3.4**2,
        ]
    )
    data[side, 6:8] = data[side, :2] * 0.1
    data[side, 8:15] = 0.82
    data[side, 14] = 1
    data[side, 15] = 2
    for k, p in enumerate(prims[:2]):
        select = faces[data[faces[:, 0], 15] == k + 1]
        used, idx = np.unique(select, return_inverse=True)
        export(p, data[used], idx.reshape(-1, 3).astype(np.uint32))
    # The inset in the official front view is nearly planar, with a rolled lip.
    z = eye[:, 2]
    eye[:, 2] = z.max() - 0.41 - (z.max() - z) * 0.32
    eye[:, 5] /= 0.32
    export(prims[2], eye, ef)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for tier in ["models", "models_lod"]:
        for sku in ["C100A", "C100B", "C005A"]:
            path = Path(tier, "jewellery", sku + ".glb")
            b = subprocess.check_output(["git", "show", "bf345d7:" + str(path)])
            n = struct.unpack_from("<I", b, 12)[0]
            j = json.loads(b[20 : 20 + n])
            binary = b[28 + n :]
            views = [
                binary[v.get("byteOffset", 0) :][: v["byteLength"]]
                for v in j["bufferViews"]
            ]

            def slot(t):
                return j["images"][
                    j["textures"][t["index"]]["extensions"]["EXT_texture_webp"][
                        "source"
                    ]
                ]["bufferView"]

            def encode(rgb):
                buf = io.BytesIO()
                Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")).save(
                    buf, "WEBP", quality=97, method=6
                )
                return buf.getvalue()

            for m in j["materials"]:
                p = m["pbrMetallicRoughness"]
                name = m["name"]
                if "Onyx" in name:
                    p.update(metallicFactor=0, roughnessFactor=0.19)
                if sku == "C005A":
                    if "baseColorTexture" in p:
                        idx = slot(p["baseColorTexture"])
                        tex = np.asarray(
                            Image.open(io.BytesIO(views[idx])).convert("RGB"), float
                        )
                        # Recover the low-reflectance nickel coating above the black floor.
                        views[idx] = encode(
                            np.minimum(tex + np.array([31, 28, 23]), 255)
                        )
                    continue
                if "Iris" in name:
                    gold = sku == "C100A"
                    # Brass and satin silver discs occupy a separate primitive.
                    albedo = slot(p["baseColorTexture"])
                    tex = np.asarray(
                        Image.open(io.BytesIO(views[albedo])).convert("RGB"), float
                    )
                    relief = np.clip(tex.mean(2) - np.median(tex.mean(2)), -18, 18)
                    views[albedo] = encode(
                        (
                            np.array([212, 162, 87])
                            if gold
                            else np.array([213, 208, 197])
                        )
                        + relief[:, :, None] * 0.55
                    )
                    orm = slot(p["metallicRoughnessTexture"])
                    views[orm] = encode(
                        np.stack(
                            [
                                np.full_like(relief, 255),
                                85 - relief * 0.45,
                                245 + relief * 0.22,
                            ],
                            2,
                        )
                    )
                    m["normalTexture"]["scale"] = 0.24
                    continue
                idx = slot(p["baseColorTexture"])
                tex = np.asarray(
                    Image.open(io.BytesIO(views[idx])).convert("RGB"), float
                )
                lum = tex.mean(2)
                # Remove specular contamination from a prior bake. Retain fine variation.
                val = np.clip(lum - 8, -6, 10)
                albedo = np.array([51, 52, 54]) + val[:, :, None] * 1.1
                metal = 170 + val * 1.8
                rough = 118 - val * 1.35
                if "Face" in name:
                    # Lapis recess under the separate disc. Trace from the two registered
                    # reference silhouettes as normalized UV coordinates.
                    import cv2

                    h, w = lum.shape
                    rim = np.array(
                        [
                            [0.27, 0.486],
                            [0.31, 0.45],
                            [0.37, 0.425],
                            [0.43, 0.410],
                            [0.49, 0.404],
                            [0.55, 0.410],
                            [0.61, 0.43],
                            [0.65, 0.45],
                            [0.69, 0.486],
                            [0.64, 0.51],
                            [0.58, 0.533],
                            [0.51, 0.545],
                            [0.44, 0.546],
                            [0.37, 0.531],
                            [0.32, 0.513],
                        ]
                    )
                    mask = cv2.fillPoly(
                        np.zeros((h, w), np.uint8),
                        [np.rint(rim * [w, h]).astype(np.int32)],
                        255,
                    )
                    mask = cv2.GaussianBlur(mask, (5, 5), 1.1) / 255.0
                    metal *= 1 - mask
                    rough = rough * (1 - mask) + 58 * mask
                    albedo = (
                        albedo * (1 - mask[:, :, None])
                        + np.array([7, 9, 19]) * mask[:, :, None]
                    )
                    m["normalTexture"]["scale"] = 0.62
                views[idx] = encode(albedo)
                # Add a matched packed roughness/metalness map without touching geometry.
                data = encode(np.stack([np.full_like(lum, 255), rough, metal], 2))
                views.append(data)
                j["bufferViews"].append(dict(buffer=0, byteLength=len(data)))
                j["images"].append(
                    dict(bufferView=len(views) - 1, mimeType="image/webp")
                )
                j["textures"].append(
                    dict(
                        sampler=j["textures"][p["baseColorTexture"]["index"]][
                            "sampler"
                        ],
                        extensions={
                            "EXT_texture_webp": dict(source=len(j["images"]) - 1)
                        },
                    )
                )
                p["metallicRoughnessTexture"] = {
                    **p["baseColorTexture"],
                    "index": len(j["textures"]) - 1,
                }
            if sku != "C005A":
                edit_geo(j, views)
            buf = bytearray()
            for v, blob in zip(j["bufferViews"], views):
                v.update(byteOffset=len(buf), byteLength=len(blob))
                buf.extend(blob)
                buf.extend(bytes(-len(buf) % 4))
            j["buffers"][0]["byteLength"] = len(buf)
            a = json.dumps(j, separators=(",", ":")).encode()
            a += b" " * (-len(a) % 4)
            path = args.output / path
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(
                struct.pack(
                    "<4sIII4s", b"glTF", 2, 28 + len(a) + len(buf), len(a), b"JSON"
                )
                + a
                + struct.pack("<I4s", len(buf), b"BIN\0")
                + buf
            )
            print(path, len(b), path.stat().st_size)


if __name__ == "__main__":
    main()
