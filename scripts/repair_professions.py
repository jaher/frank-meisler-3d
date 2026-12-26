"""Reconnect two fragments of the A255 and A400 photo scans. Units are mm.

Requires numpy, DracoPy, trimesh, Pillow and opencv-python. Use the original
bf345d7 checkout as --source. The full-size reference images and comparisons
are deliberately kept outside the repository.
"""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

import DracoPy
import numpy as np
import trimesh

from audit_base_centering import load_glb
from repair_horse_bull import encode, normalize, smooth


SOURCES = {
    'models/professions/A255.glb': '8733f8d41341eff6a15fb6a8be018a73e2496111a2af241f7c28ca7d39b0ea2b',
    'models/professions/A400.glb': 'bbb1bceb1a0201fb9eab8a1295039c9b8a0b1376738dfc23c7c10cee727c6ef6',
    'models_lod/professions/A255.glb': '370ed44b945d7e8b8f44af59f38ce6033a838cb8c87eff55a086b8ad9b7bb211',
    'models_lod/professions/A400.glb': '65fd7d1cad3b4df0d92c5a0bb3d3cce04484970ee8f4275368c524c666b35484',
}


def fisherman(points, normals):
    # A255_fisherman.jpg. The wire belongs to the rod eye and hangs nearly
    # vertically. Its scan was displaced ~25 mm in depth, floating in midair.
    x, y, z = points.T
    fish = (x > 46) & (z > 35)
    wire = smooth(82, 92, y) * fish
    points[fish, 2] -= 25.1
    tip = smooth(90, 262, y) * fish
    points[:, 0] += wire * (.58 * (67 - x) - 2.6 * tip)
    points[:, 2] += wire * .58 * (19.7 - z)
    points[:, 1] += tip * 2
    normals[:, ::2] /= (1 - .58 * wire[:, None])
    return points, normalize(normals)


def tube(path, radius, sides):
    path = np.asarray(path)
    tangents = normalize(np.gradient(path, axis=0))
    u = normalize(np.cross(tangents, [0, 1, 0]))
    v = np.cross(tangents, u)
    a = np.arange(sides) * math.tau / sides
    rings = path[:, None] + radius * (u[:, None] * np.cos(a)[:, None] + v[:, None] * np.sin(a)[:, None])
    faces = []
    for i in range(len(path) - 1):
        for j in range(sides):
            p = i * sides + j
            q = i * sides + (j + 1) % sides
            faces.extend([(p, q, p+sides), (q, q+sides, p+sides)])
    base = (len(path) - 1) * sides
    for j in range(1, sides-1):
        faces.extend([(0, j+1, j), (base, base+j, base+j+1)])
    mesh = trimesh.Trimesh(rings.reshape(-1, 3), faces, process=False)
    assert mesh.is_volume
    return mesh


def basket(lod):
    # Gallery photos A400 BB.jpg, A.jpg and C.jpg. The rear view provides a
    # 159:95 frame and 56:40 target centered on the rim. The side view gives
    # the bracket profile and the gold diamondwork underneath the silver lip.
    gold, silver = [], []
    def bar(center, size):
        obj = trimesh.creation.box(size)
        obj.apply_translation(center)
        return obj
    for y in (349, 417):
        gold.append(bar([55, y, 16], [6, 6, 124]))
    for sign in (-1, 1):
        gold.append(bar([55, 383, 16 + 59 * sign], [5.95, 62.2, 6]))
        gold.append(bar([55, 372, 16 + 19 * sign], [5.95, 22.2, 5]))
    for y in (358.5, 385.5):
        gold.append(bar([55, y, 16], [6, 5, 43]))
    gold.append(bar([55, 354, 16], [6, 6, 6]))
    silver.append(bar([44, 361, 16], [22, 6, 13]))
    silver.append(bar([50, 360, 16], [6, 13, 17]))
    sides = 5 if lod else 9
    for z in (7.5, 24.5):
        silver.append(trimesh.creation.icosphere(subdivisions=1 if lod else 2, radius=1.6)
                      .apply_translation([50, 360, z]))
    lip = trimesh.creation.torus(21, 2.1, major_sections=24 if lod else 64, minor_sections=sides)
    lip.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2, [1, 0, 0]))
    silver.append(lip.apply_translation([13, 363, 16]))
    for i in range(8):
        for direction in (-1, 1):
            t = np.linspace(0, 1, 7 if lod else 14)
            angle = i * math.tau / 8 + direction * t * math.tau / 4
            r = 20.5 - 5 * np.sin(t * math.pi * .65)
            curve = np.column_stack([13 + r * np.cos(angle), 363 - 39*t, 16 + r * np.sin(angle)])
            gold.append(tube(curve, 1.08, sides))
    # The reference ball contacts the raised hand and sits partially inside
    # the ring. Recessed channels follow the two crossing seams of the ball.
    ball = trimesh.creation.icosphere(subdivisions=3 if lod else 5, radius=15.8)
    ball.apply_transform(trimesh.transformations.rotation_matrix(.49, [0, 0, 1]))
    x, y, z = ball.vertices.T
    seams = np.minimum(abs(x*.88+y*.475), abs(z*.75-y*.66))
    ball.vertices *= 1 - .07 * np.exp(-np.square(seams[:, None] / .76))
    gold.append(ball.apply_translation([11, 366.5, 20]))
    return gold, silver


def add_metal(doc, chunks, source, name, meshes):
    # Share the gallery's existing plated finishes, including normals and ORM.
    base, binary = load_glb(source)
    mat = next(m for m in base['materials'] if m['name'] == name)
    mat['name'] = 'FM_A400_' + name[3:]
    pbr = mat['pbrMetallicRoughness']
    for slot in (mat['normalTexture'], pbr['baseColorTexture'], pbr['metallicRoughnessTexture']):
        texture = base['textures'][slot['index']]
        ref = texture['extensions']['EXT_texture_webp']
        image = base['images'][ref['source']]
        view = base['bufferViews'][image['bufferView']]
        image['bufferView'] = len(chunks)
        chunks.append(binary[view.get('byteOffset', 0):][:view['byteLength']])
        doc['bufferViews'].append({'buffer': 0})
        ref['source'] = len(doc['images'])
        doc['images'].append(image)
        slot.pop('extensions', None)
        slot['index'] = len(doc['textures'])
        doc['textures'].append(texture)
    start = len(doc['accessors'])
    for kind in ['VEC3', 'VEC3', 'VEC2', 'SCALAR']:
        doc['accessors'].append(dict(type=kind, componentType=5126))
    attrs = dict(POSITION=start, NORMAL=start+1, TEXCOORD_0=start+2)
    primitive = dict(attributes=attrs, indices=start+3, material=len(doc['materials']),
                     extensions={'KHR_draco_mesh_compression': dict(bufferView=len(chunks), attributes={})})
    doc['materials'].append(mat)
    doc['meshes'][0]['primitives'].append(primitive)
    chunks.append(b'')
    doc['bufferViews'].append({'buffer': 0})
    for mesh in meshes:
        if len(mesh.faces) == 12:
            mesh.unmerge_vertices()
    joined = trimesh.util.concatenate(meshes)
    xyz = np.array(joined.vertices)
    normal = np.array(joined.vertex_normals)
    uv = xyz[:, :2].copy()
    for axis in (0, 1):
        wall = np.abs(normal[:, axis]) > .75
        uv[wall, axis] = xyz[wall, 2]
    encode(doc, primitive, chunks, xyz, normal, joined.faces, uv / 58)


def rebuild(src, dst):
    doc, binary = load_glb(src)
    chunks = [binary[v.get('byteOffset', 0):][:v['byteLength']] for v in doc['bufferViews']]
    primitive = doc['meshes'][0]['primitives'][0]
    draco = primitive['extensions']['KHR_draco_mesh_compression']
    dm = DracoPy.decode(chunks[draco['bufferView']])
    v, n, f, uv = dm.points.astype(float) * 1000, dm.normals.astype(float), dm.faces, dm.tex_coord
    if src.stem == 'A255':
        v, n = fisherman(v, n)
    else:
        x, y, z = v[f].mean(axis=1).T
        # Remove only the detached frame and the fused net above the player's
        # elbow. Preserve both scanned figures, all UV seams and the plinth.
        board = (x > 47) & (y > 343)
        boundary = 31.5 + 5.8 * smooth(-4, 7, x)
        net = (x > np.where(y < 334, -2, -14)) & (x < 42) & (y > 317) & (z > -16) & (z < boundary)
        # Keep only the connected body of the scan after separating the fused
        # net. Use shared positions because the texture atlas splits vertices.
        subset = f[~(board | net)]
        _, merged = np.unique(v, axis=0, return_inverse=True)
        connected = merged[subset]
        groups = trimesh.graph.connected_component_labels(
            np.vstack((connected[:, :2], connected[:, 1:])), node_count=merged.max() + 1)
        labels = groups[connected[:, 0]]
        retained = subset[labels == np.bincount(labels).argmax()]
        kept, f = np.unique(retained, return_inverse=True)
        v, n, uv, f = v[kept], n[kept], uv[kept], f.reshape(-1, 3)
        # Close the cut at the palm against the new ball. Ignore unrelated
        # open scan boundaries underneath the feet.
        _, merged = np.unique(v, axis=0, return_inverse=True)
        edges = f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
        _, idx, count = np.unique(np.sort(merged[edges], axis=1), axis=0,
                                  return_counts=True, return_index=True)
        contour = edges[idx[count == 1]]
        contour = contour[v[contour[:, 0], 1] > 350]
        if len(contour) < 3:
            raise ValueError('Unexpected palm boundary')
        palm = len(v)
        v = np.vstack((v, [4, 368, 29]))
        n = np.vstack((n, [0, 0, -1]))
        uv = np.vstack((uv, uv[contour[0, 0]]))
        f = np.vstack((f, np.column_stack((contour[:, ::-1], np.full(len(contour), palm)))))
        for name, meshes in zip(['FM_Gold', 'FM_SilverSatin'], basket('models_lod' in src.parts)):
            add_metal(doc, chunks, src.parents[1] / 'animals/P730.glb', name, meshes)
    encode(doc, primitive, chunks, v, n, f, uv)
    payload = bytearray()
    for chunk, view in zip(chunks, doc['bufferViews']):
        view.update(byteOffset=len(payload), byteLength=len(chunk))
        payload.extend(chunk)
        payload.extend(bytes(-len(payload) % 4))
    doc['buffers'][0]['byteLength'] = len(payload)
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(payload), len(header), b'JSON')
                    + header + struct.pack('<I4s', len(payload), b'BIN\0') + payload)
    print(src, src.stat().st_size, '->', dst.stat().st_size)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    for path, digest in SOURCES.items():
        original = args.source / path
        if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
            raise ValueError(f'{original} differs from the base scan. Use the version from bf345d7.')
        rebuild(original, args.output / path)
