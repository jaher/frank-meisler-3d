#!/usr/bin/env python3
"""Refit the D450 bust support and D304 foreleg using their existing Draco scans.

Requires numpy, scipy, DracoPy >= 2.2, Pillow and opencv-python-headless.
Use the pre-repair models (bf345d7) as --source. Output is kept separate.
References are the catalogue gallery for D450 (views 0, 2, 7 and 8) and
D304 (views 0, 1, 3, 4, 5 and 6). Measurements below are in millimetres.
"""

import argparse
import hashlib
import io
import json
import struct
from pathlib import Path

import cv2
import DracoPy
import numpy as np
from audit_base_centering import load_glb
from PIL import Image
from scipy.spatial import cKDTree

SOURCES = {
    'models/animals/D450.glb': 'e0baa2dfdd540ba21476f3f82a03e57dd7d12ac4e36c586e872c5502b4d1a330',
    'models_lod/animals/D450.glb': '75cc720d92ff4ad32c4304c925fa024fb4604d975cd3e486340e23f246c57010',
    'models/color/D304.glb': '23971fc57e51421120bbbe76b52fc4eb84786f598faff6dc3e381d03f3572942',
    'models_lod/color/D304.glb': '0248ef2358d9dff8b3b8ad8d502c721634a7a23074fb3535b2d0b09059898e14',
}


def normalize(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fit(points, normals, size):
    scale = np.array(size) / np.ptp(points, axis=0)
    return points * scale, normalize(normals / scale)


def horse_head(v, normals):
    # The original photo mesh contains a rough, truncated tang. Fit it
    # INSIDE the metal post until the underside of the neck is reached.
    x, y, z = v.T
    tang = (np.abs(x + 74) < 20) & (np.abs(z) < 20) & (y < 162)
    v[tang, 0] = -74 + (x[tang] + 74) * 0.54
    v[tang, 2] = -1.5 + (z[tang] + 1.5) * 0.54
    # The canonical English product page lists 75 x 40 x 35 cm.
    scale = [400 / np.ptp(x), (750 - y.min()) / np.ptp(y), 350 / np.ptp(z)]
    # The front of the bronze neck has large smooth planes in view 0.
    # Attenuate isolated reconstruction noise without blending across
    # creases, the eye, the nostril, the mane or the base of the bust.
    pts, ix = np.unique(v, axis=0, return_index=True)
    region = (x < 147) & (y > 150) & (y < 633)
    region &= ((y < 442) | (x > -154)) & ((x - 26) ** 2 + (y - 583) ** 2 > 43**2)
    d, sel = cKDTree(pts).query(v[region], k=32)
    close = normals[ix[sel]]
    weights = np.maximum((normals[region, None] * close).sum(axis=2), 0) ** 4 * np.exp(-((d / 19) ** 2))
    normals[region] = normalize((weights[:, :, None] * close).sum(axis=1))
    return v * scale, normalize(normals / scale)


def horse_support(v, normals):
    # The cast post in views 2 and 7 is a dark rectangular section,
    # offset towards the muzzle. Refit the two rings of the existing
    # detached rod to the measured tang. Seat it in both adjoining pieces.
    xz = v[:, ::2] - (v.min(axis=0) + v.max(axis=0))[::2] / 2
    if len(v) > 32:
        # Preserve the narrow rolled edge on the four corners.
        u = xz / np.power((xz**10).sum(axis=1, keepdims=True), 0.1)
        walls = np.abs(normals[:, 1]) < 0.5
        normals[walls, ::2] = normalize(u[walls] ** 9 / [11.7, 14.5])
    else:
        u = np.sign(xz)
        walls = np.abs(normals[:, 1]) < 0.5
        axes = np.argmax(abs(normals[walls, ::2]), axis=1)
        normals[walls, ::2] = np.eye(2)[axes] * np.sign(normals[walls, ::2])
    v[:, ::2] = [-64.6, -1.5] + u * [11.7, 14.5]
    v[:, 1] = np.where(v[:, 1] > 70, 191, 35)
    return v, normalize(normals)


def horse_base(v, normals, faces, uv):
    # The two stepped metal plates appear in the side and rear views.
    # Retain the existing bevels and texture coordinates on both levels.
    p, n = [], []
    for size, bottom in [([282, 8, 257], 0), ([263, 31, 238], 8)]:
        layer, normal = fit(v, normals, size)
        layer[:, 1] += bottom
        p.append(layer)
        n.append(normal)
    return np.vstack(p), np.vstack(n), np.vstack([faces, faces + len(v)]), np.vstack([uv, uv])


def bull(v, normals):
    # The far front hoof is pointed backwards, touching the floor on
    # its toe (side view 5). Bring the knee forward while keeping the
    # shoulder and toe fixed. The side photo shows a short, sloping hoof.
    def bend(points):
        x, y, z = points.T
        fore = smooth(-116, -53, x) * smooth(30, 0, x) * smooth(-49, -62, z)
        knee = smooth(1, 40, y) * smooth(43, 80, y)
        toe = smooth(18, 2, y)
        # Widen the pinched toe of the scan into the sloped hoof visible
        # on the far side. Its heel is raised, with only the toe touching.
        wedge = smooth(17, 6, y) * (x + 14) * 0.95
        return np.column_stack((x - fore * (26 * knee - toe - wedge), y, z + fore * (z + 72) * 0.28 * toe))

    # Inverse transpose of the local deformation keeps split UV seam normals.
    jac = np.stack([(bend(v + e) - bend(v - e)) / 0.02 for e in np.eye(3) * 0.01], axis=1)
    if np.min(np.linalg.det(jac)) < 0.1:
        raise ValueError('Foreleg fold')
    n = np.linalg.solve(jac, normals[:, :, None])[:, :, 0]
    moved = bend(v)
    moved[:, 1] -= moved[:, 1].min()
    return fit(moved, n, [300, 210, 170])


def encode(doc, primitive, chunks, v, n, f, uv):
    ext = primitive['extensions']['KHR_draco_mesh_compression']
    # Original D450 base has duplicate-position triangles at bevel seams.
    edges = v[f[:, 1:]] - v[f[:, :1]]
    areas = np.linalg.norm(np.cross(edges[:, 0], edges[:, 1]), axis=1)
    f = f[areas > 1e-10]
    blob = DracoPy.encode(
        np.ascontiguousarray(v / 1000),
        np.ascontiguousarray(f, dtype=np.uint32),
        normals=np.ascontiguousarray(n),
        tex_coord=np.ascontiguousarray(uv, dtype=float),
        quantization_bits=17,
        normal_quantization_bits=13,
        tex_coord_quantization_bits=16,
        compression_level=9,
    )
    mesh = DracoPy.decode(blob)
    if mesh.faces.size != f.size:
        raise ValueError(f'Lost triangles on primitive {primitive}: {len(f)} -> {len(mesh.faces)}')
    chunks[ext['bufferView']] = blob
    for a in mesh.attributes:
        key = {0: 'POSITION', 1: 'NORMAL', 3: 'TEXCOORD_0'}[a['attribute_type']]
        ext['attributes'][key] = a['unique_id']
        acc = doc['accessors'][primitive['attributes'][key]]
        acc['count'] = len(mesh.points)
        if key == 'POSITION':
            acc.update(min=mesh.points.min(axis=0).tolist(), max=mesh.points.max(axis=0).tolist())
    doc['accessors'][primitive['indices']].update(
        count=mesh.faces.size, componentType=5123 if len(mesh.points) < 65536 else 5125
    )


def texture(doc, chunks, slot):
    tex = doc['textures'][slot['index']]
    idx = doc['images'][tex['extensions']['EXT_texture_webp']['source']]['bufferView']
    with Image.open(io.BytesIO(chunks[idx])) as image:
        pixels = np.asarray(image.convert('RGB'), dtype=np.float32)
    return idx, pixels


def save_map(chunks, idx, pixels):
    packed = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(pixels.round(), 0, 255))).save(packed, 'WEBP', lossless=True, method=5)
    chunks[idx] = packed.getvalue()


def atlas_region(dm, shape, body):
    # Trace the four existing hoof regions into the original atlas.
    # The hoof split is lower on the near leg than on the flexed leg.
    x, y, z = dm.points[dm.faces].mean(axis=1).T * 1000
    hoof = (y < 15) | ((z < -54) & (x < 0) & (y < 27))
    if body:
        # Silver in this edition is confined to eyes, horn tips and
        # suspended details. The shoulder, hip and tail are lacquered.
        hoof = (y > 35) & ((x > -55) | ((x > -100) & (y < 104)) | ((x < -100) & (y < 94)))
    mask = np.zeros(shape[:2], np.uint8)
    coords = np.int32(dm.tex_coord * [shape[1], shape[0]])
    for tri in coords[dm.faces[hoof]]:
        cv2.fillConvexPoly(mask, tri, 255)
    return cv2.GaussianBlur(cv2.dilate(mask, np.ones((3, 3), np.uint8)), (5, 5), 1) / 255


def lacquer(doc, chunks, mat, dm):
    # Retain the photographed highlights and wear. Photographs 0, 3,
    # and 5 distinguish satin dark steel hooves from polished horns.
    pbr = mat['pbrMetallicRoughness']
    orm_idx, orm = texture(doc, chunks, pbr['metallicRoughnessTexture'])
    col_idx, rgb = texture(doc, chunks, pbr['baseColorTexture'])
    for image, is_orm in [(orm, True), (rgb, False)]:
        mask = atlas_region(dm, image.shape, False)
        body = atlas_region(dm, image.shape, True)
        if is_orm:
            metal = smooth(70, 180, image[:, :, 2])
            image[:, :, 1] += (1 - metal) * 51 + metal * (mask * 97 + body * 58)
            image[:, :, 2] *= (0.27 + 0.73 * metal) * (1 - 0.95 * body)
        else:
            red = smooth(18, 58, image[:, :, 0] - image[:, :, 1:].max(axis=2))
            image[:, :, 0] *= 1 - 0.27 * red
            image[:, :, 1:] += red[:, :, None] * [18, 14]
            bleed = (body * (1 - red))[:, :, None]
            image *= 1 - bleed * [0.61, 0.91, 0.93]
            image *= 1 - 0.48 * (mask * (1 - red))[:, :, None]
    save_map(chunks, orm_idx, orm)
    save_map(chunks, col_idx, rgb)
    mat['extensions']['KHR_materials_clearcoat'].update(clearcoatFactor=0.13, clearcoatRoughnessFactor=0.34)


def support_metal(doc, chunks, mat):
    # The product description explicitly specifies a metal base.
    mat['name'] = mat['name'].replace('NeroGranite', 'DarkMetalPlinth')
    pbr = mat['pbrMetallicRoughness']
    pbr['metallicFactor'] = 0.84
    ci, color = texture(doc, chunks, pbr['baseColorTexture'])
    oi, orm = texture(doc, chunks, pbr['metallicRoughnessTexture'])
    color = color * 2.8 + [22, 20, 17]
    orm[:, :, 1] += 69
    save_map(chunks, ci, color)
    save_map(chunks, oi, orm)
    mat['extensions']['KHR_materials_clearcoat'].update(clearcoatFactor=0.07, clearcoatRoughnessFactor=0.34)


def rebuild(src, dst):
    doc, binary = load_glb(src)
    chunks = [binary[view.get('byteOffset', 0) :][: view['byteLength']] for view in doc['bufferViews']]
    for pr in doc['meshes'][0]['primitives']:
        mat = doc['materials'][pr['material']]
        draco = pr['extensions']['KHR_draco_mesh_compression']
        dm = DracoPy.decode(chunks[draco['bufferView']])
        v, n = dm.points.astype(float) * 1000, dm.normals.astype(float)
        f, uv = dm.faces, dm.tex_coord
        if src.stem == 'D304':
            v, n = bull(v, n)
            lacquer(doc, chunks, mat, dm)
        elif pr['material'] == 0:
            v, n = horse_head(v, n)
            oi, orm = texture(doc, chunks, mat['pbrMetallicRoughness']['metallicRoughnessTexture'])
            orm[:, :, 1] += 38
            mat['pbrMetallicRoughness']['baseColorFactor'] = [0.58, 0.60, 0.61, 1]
            mat['normalTexture']['scale'] = 0.18
            save_map(chunks, oi, orm)
        else:
            if pr['material'] == 1:
                v, n, f, uv = horse_base(v, n, f, uv)
            else:
                v, n = horse_support(v, n)
            support_metal(doc, chunks, mat)
        encode(doc, pr, chunks, v, n, f, uv)
    payload = bytearray()
    for chunk, view in zip(chunks, doc['bufferViews']):
        view.update(byteOffset=len(payload), byteLength=len(chunk))
        payload.extend(chunk)
        payload.extend(bytes(-len(payload) % 4))
    doc['buffers'][0]['byteLength'] = len(payload)
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(
        struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(payload), len(header), b'JSON')
        + header
        + struct.pack('<I4s', len(payload), b'BIN\0')
        + payload
    )
    print(src, src.stat().st_size, '->', dst.stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    for path, digest in SOURCES.items():
        original = args.source / path
        if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
            raise ValueError(f'{original} differs from the base scan. Use the version from bf345d7.')
        rebuild(original, args.output / path)
