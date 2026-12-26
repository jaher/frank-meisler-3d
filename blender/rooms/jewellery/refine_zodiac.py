"""Rebuild X200/X210 from the measured outlines of the two actual gallery pendants.

Run with Python 3, numpy, shapely >= 2.1, trimesh, DracoPy, Pillow, opencv-python.
The source GLBs supply the original metal maps at both resolutions. No photographs
are packaged. Front contours are traced in the plane of the 640-unit bezel.
Reference views are catalog X200 images 0, 1 and 2 and X210 images 0 and 1.
"""
import argparse
import io
import json
import math
import struct
from pathlib import Path

import cv2
import DracoPy
import numpy as np
import shapely as shp
import trimesh
from PIL import Image
from shapely import LineString, Point, Polygon, box
from shapely.affinity import rotate, scale


def bezier(start, *segments):
    path = [start]
    for segment in segments:
        if len(segment) == 2:
            path.append(segment)
        else:
            points = np.array([path[-1], *np.reshape(segment, (3, 2))])
            for t in np.linspace(0, 1, 17)[1:]:
                s = 1 - t
                path.append([s**3, 3*t*s*s, 3*t*t*s, t**3] @ points)
    return path


def mirrored(shape):
    return scale(shape, xfact=-1, origin=(0, 0))


def aries():
    # X200. The two horns have a heavy outer scroll and a tapered return.
    horn = Polygon(bezier((0, 3), (13, 3), (30, 133), (33, 202, 124, 232, 136, 157),
                          (144, 97, 79, 98, 83, 130), (83, 140, 93, 146, 106, 136),
                          (114, 171, 76, 166, 64, 142), (40, 94, 104, 66, 143, 102),
                          (184, 137, 151, 236, 85, 238), (26, 237, 14, 216, 0, 193)))
    return horn | mirrored(horn)


def scorpio():
    # X210. Scorpio arrow terminates above the horizontal bar on the right.
    return Polygon(bezier((-130, 5), (-130, 222), (-111, 224), (-93, 198),
                          (-77, 230, -42, 278, 4, 207), (48, 276, 91, 245, 91, 177),
                          (94, 88), (96, 71, 105, 72, 122, 72), (122, 106),
                          (190, 62), (124, 7), (124, 46), (80, 44, 54, 42, 53, 78),
                          (51, 172), (49, 227, 38, 244, 5, 147), (5, 6),
                          (-37, 6), (-39, 157), (-40, 240, -52, 232, -86, 146),
                          (-88, 6)))


def frame(sku, n, rear=False):
    def disk(x, y, radius):
        return Point(x, y).buffer(radius, quad_segs=n)

    def ring(x, y, inner, outer):
        return disk(x, y, outer) - disk(x, y, inner)

    # Upper astrolabe, cardinal cross and the two round apertures below.
    rim = ring(0, 0, 289, 320)
    inner = ring(0, 83, 193, 218)
    lower = ring(135, -183, 49, 69)
    side = LineString(bezier((211, -207), (208, -112, 215, -117, 279, -85),
                              (224, -57, 263, 8, 288, 62))).buffer(10)
    bottom = LineString(bezier((0, -297), (19, -233, 69, -239, 145, -269))).buffer(7)
    join = Polygon([(162, 244), (163, 210), (112, 258), (47, 288), (75, 300)])
    shapes = [rim, inner, box(-302, -12, 302, 12), box(-12, -300, 12, 28), disk(0, 0, 43)]
    for shape in [lower, side, bottom, join]:
        shapes.extend([shape, mirrored(shape)])
    if rear:
        # Distinct pierced crown on the X210 reverse, visible in photo 1.
        crown = LineString(bezier((0, 210), (11, 151, 91, 164, 93, 208),
                                  (137, 167, 95, 106, 53, 113),
                                  (93, 96, 57, 3, 0, 62))).buffer(11)
        top = LineString(bezier((0, 280), (18, 252, 23, 255, 44, 267),
                                (37, 246, 10, 217, 0, 225))).buffer(9)
        shapes += [crown, mirrored(crown), top, mirrored(top),
                   ring(0, 66, 153, 173), box(-13, 208, 13, 227)]
    else:
        shapes.append(aries() if sku == 'X200' else scorpio())
    return shp.union_all(shapes)


class Jeweller:
    def __init__(self, sku, lod):
        self.sku = sku
        self.lod = lod
        self.n = 14 if lod else 40
        self.parts = {'Silver': [], 'RoseGold': [], 'Gem': [], 'Gold24K': []}

    def plate(self, material, shape, back, front, bevel=1.65, gain=1.0):
        # Small chamfers break up reflections along the cut silver and prong edges.
        tolerance = .75 if self.lod else .18
        shape = shp.orient_polygons(shape.simplify(tolerance))
        if shape.geom_type != 'Polygon' or not shape.is_valid:
            raise ValueError(f'Broken contour for {material}: {shape.geom_type}')
        # Constrained triangulation preserves long collinear edges of the pierced plate.
        triangles = shp.constrained_delaunay_triangles(shape)
        coords = shp.get_coordinates(shp.orient_polygons(triangles)).reshape(-1, 4, 2)[:, :3]
        pts, indices = np.unique(coords.reshape(-1, 2), axis=0, return_inverse=True)
        mesh = trimesh.creation.extrude_triangulation(pts, indices.reshape(-1, 3), front - back)
        mesh.apply_translation([0, 0, back])
        if not self.lod and bevel:
            # Inset each original contour in its own plane, retaining connectivity.
            # Clamp the miter to avoid spikes at tight corners.
            vertices = mesh.vertices.copy()
            faces = np.array(mesh.faces)
            outer = {tuple(pt.round(7)): i for i, pt in enumerate(vertices)}
            extra, strips = [], []
            front_map, back_map = np.arange(len(vertices)), np.arange(len(vertices))
            for ring in [shape.exterior, *shape.interiors]:
                xy = np.asarray(ring.coords[:-1])
                d = np.roll(xy, -1, axis=0) - xy
                inward = np.column_stack((-d[:, 1], d[:, 0])) / np.linalg.norm(d, axis=1)[:, None]
                offset = (inward + np.roll(inward, 1, axis=0)) * .5
                offset /= np.maximum(.5, (offset**2).sum(axis=1))[:, None]
                for z, direction in [(front, 1), (back, -1)]:
                    ids = [outer[(*pt.round(7), round(z, 7))] for pt in xy]
                    new = np.arange(len(xy)) + len(vertices) + len(extra)
                    extra.extend(np.column_stack((xy + offset * bevel, np.full(len(xy), z))))
                    # Replace only cap vertices belonging to this contour.
                    if z == front:
                        front_map[ids] = new
                    else:
                        back_map[ids] = new
                    vertices[ids, 2] -= direction * bevel
                    for a, b, c, e in zip(ids, np.roll(ids, -1), new, np.roll(new, -1)):
                        for tri in [(a, b, c), (b, e, c)]:
                            strips.append(tri if direction == 1 else tri[::-1])
            for z, remap in [(front, front_map), (back, back_map)]:
                cap = np.all(mesh.vertices[mesh.faces, 2] == z, axis=1)
                faces[cap] = remap[faces[cap]]
            pts = np.vstack([vertices, extra])
            top = np.all(pts[faces, 2] == front, axis=1)
            if np.any(trimesh.triangles.normals(pts[faces[top]])[0][:, 2] <= 0):
                # A tight return can be narrower than two chamfers.
                return self.plate(material, shape, back, front, bevel * .5, gain)
            mesh = trimesh.Trimesh(pts, np.vstack([faces, strips]), process=False)
        if not mesh.is_volume:
            raise ValueError(f'Open plate: {material} {shape.bounds}')
        self.parts[material].append((mesh, gain, False))

    def gem(self, x, y, z, radius):
        # Bezel-set brilliant stones. The pavilion sits below the metal surface.
        count = 8 if self.lod else 16
        vertices, faces = [], []
        for i, (scale_xy, dz, shift) in enumerate([(1, 0, 0), (.84, .21, .5), (.52, .34, 0)]):
            for j in range(count):
                a = (j + shift) * 2 * math.pi / count
                vertices.append([x + radius * scale_xy * math.cos(a),
                                 y + radius * scale_xy * math.sin(a), z + radius * dz])
                k = i * count + j
                m = i * count + (j + 1) % count
                if i:
                    faces += [(k - count, m - count, k), (m - count, m, k)]
                else:
                    faces += [(m, k, count * 3)]
        vertices.append([x, y, z - radius * .6])
        for i in range(1, count - 1):
            faces.append((2*count, 2*count+i, 2*count+i+1))
        mesh = trimesh.Trimesh(vertices, faces, process=False)
        assert mesh.is_volume
        self.parts['Gem'].append((mesh, 1, False))

    def build(self):
        triple = self.sku == 'X210'
        n = self.n
        silver = frame(self.sku, n)
        lug = Point(0, 364 if triple else 343).buffer(35, quad_segs=n // 2)
        hole = Point(0, 364 if triple else 343).buffer(16, quad_segs=n // 2)
        if triple:
            lug |= Polygon([(-80, 303), (-80, 322), (-25, 342), (25, 342), (80, 322), (80, 303)])
            self.plate('Gold24K', (Point(0, 0).buffer(318, quad_segs=n) | lug) - hole, -47, -23.85)
            self.plate('Silver', frame(self.sku, n, rear=True), -70, -46.85)
        else:
            silver = (silver | lug) - hole
        for i in range(12):
            a = math.radians(i * 30)
            x, y = 304 * math.cos(a), 304 * math.sin(a)
            silver -= Point(x, y).buffer(10.2, quad_segs=n // 3)
            self.gem(x, y, -1.8, 10.9)
        self.plate('Silver', silver, -24, 0)
        # Hinged bail through the pierced lug. The wire runs through the page.
        torus = trimesh.creation.torus(55, 10, major_sections=n * 2, minor_sections=n // 2)
        torus.apply_scale([1, 1.18 if triple else 1, 1])
        torus.apply_transform(trimesh.transformations.rotation_matrix(math.radians(85), [0, 1, 0]))
        torus.apply_translation([0, 429 if triple else 398, -35 if triple else -12])
        self.parts['Gold24K' if triple else 'Silver'].append((torus, .56, True))

        # The gallery's side views show a flat channel with raised rails, two square
        # mounts and a circular pivot, not a cylindrical rod.
        angle = -23
        def arm(shape, back, front, bevel=1.65, gain=1.0):
            self.plate('RoseGold', rotate(shape, angle, origin=(0, 0)), back, front, bevel, gain)

        beam = Polygon([(-325, 0), (-303, -17), (-273, -27), (-260, -20), (317, -20),
                        (325, -14), (298, 10), (273, 12), (260, 20), (-317, 20), (-325, 15)])
        arm(beam, 6, 21, gain=.80)
        arm(box(-321, 11, 263, 20), 20, 28)
        arm(box(-263, -20, 321, -11), 20, 28)
        arm(Point(0, 0).buffer(36, quad_segs=n // 2), -24, 21)
        arm(Point(0, 0).buffer(44, quad_segs=n // 2) - Point(0, 0).buffer(22, quad_segs=n // 2), 20, 53, 2)
        self.gem(0, 0, 52, 23)
        for s in (-1, 1):
            x = s * 233
            y = s * 26
            seat = box(x - 25, y - 23, x + 25, y + 23)
            arm(seat.buffer(2.5, quad_segs=3), 11, 34, 1)
            arm(seat - Point(x, y).buffer(15, quad_segs=6), 33, 46, 1)
            center = rotate(Point(x, y), angle, origin=(0, 0))
            self.gem(center.x, center.y, 46, 16)
            # Four rounded claws visible around each of the two shoulder stones.
            for dx in (-14, 14):
                for dy in (-14, 14):
                    arm(Point(x + dx, y + dy).buffer(5.5, quad_segs=3), 45, 53, 1.8)
        if not triple:
            for i in range(4):
                a = math.radians(i * 90 + 45)
                arm(Point(25 * math.cos(a), 25 * math.sin(a)).buffer(4.5, quad_segs=3), 50, 58, 1.5)
        return self.parts


def occlusion(material, parts, size):
    # Orthographic contact bake from the actual, overlapping plate geometry.
    # The silver shadows the backing. The gold arm shadows the silver below.
    occluders = {'Gold24K': 'Silver', 'Silver': 'RoseGold', 'RoseGold': 'Gem'}
    image = np.zeros((size[1], size[0]), dtype=np.uint8)
    for mesh, _, _ in parts[occluders[material]]:
        if mesh.bounds[1, 2] < -.1:
            continue
        faces = mesh.triangles[mesh.face_normals[:, 2] > .001]
        xy = (faces[:, :, :2] / 880 + [.5, .4]) * size
        for triangle in np.rint(xy).astype(np.int32):
            cv2.fillConvexPoly(image, triangle, 255)
    return 255 - .80 * cv2.GaussianBlur(image, (0, 0), max(1, size[0] * .013))


def encode(parts, factor, material):
    vertices, normals, colors = [], [], []
    for mesh, gain, smooth in parts:
        vertices.append(mesh.triangles.reshape(-1, 3))
        normal = mesh.vertex_normals[mesh.faces].reshape(-1, 3) if smooth else np.repeat(
            mesh.face_normals, 3, axis=0)
        normals.append(normal)
        # Cavity attenuation on the interior walls of the pierced filigree.
        light = np.ones((len(normal), 1)) * gain
        if not smooth and material != 'Gem':
            light *= .20 + .80 * np.abs(normal[:, 2:])**3
            # Catch the highlight along the eased lip of a polished edge.
            chamfer = (np.abs(normal[:, 2]) > .25) & (np.abs(normal[:, 2]) < .95)
            normal[chamfer] += mesh.vertex_normals[mesh.faces].reshape(-1, 3)[chamfer] * .7
            normal[chamfer] /= np.linalg.norm(normal[chamfer], axis=1)[:, None]
        colors.append(np.repeat(light, 3, axis=1))
    vertices = np.vstack(vertices)
    normals = np.vstack(normals)
    colors = np.vstack(colors)
    if np.linalg.norm(normals, axis=1).min() < .99:
        raise ValueError('Degenerate normal')
    # Box-project the original grain maps at constant real-world density.
    uvs = vertices[:, :2].copy()
    for axis in (0, 1):
        wall = np.abs(normals[:, axis]) > .8
        uvs[wall, axis] = vertices[wall, 2]
    uvs = uvs / 880 + [.5, .4]
    vertices[:, 1] += 320
    vertices *= factor
    values, faces = np.unique(np.column_stack((vertices, normals, uvs, colors)).round(8),
                              axis=0, return_inverse=True)
    data = DracoPy.encode(values[:, :3].copy(), faces.reshape(-1, 3).astype(np.uint32),
                          normals=values[:, 3:6].copy(), tex_coord=values[:, 6:8].copy(),
                          colors=np.rint(values[:, 8:] * 255).astype(np.uint8),
                          quantization_bits=16, normal_quantization_bits=11,
                          tex_coord_quantization_bits=14, compression_level=8)
    decoded = DracoPy.decode(data)
    if len(decoded.faces) != len(faces) // 3:
        raise ValueError('Draco dropped triangles')
    return data, decoded


def finish_maps(doc, chunks, sku, parts):
    # Keep the embedded metal grain. Re-center its albedo and roughness for
    # the gallery's rhodium plating, gold-filled backing and 9K pointer.
    settings = {
        'Silver': ([240, 240, 239], .352),
        'RoseGold': ([242, 199, 185] if sku == 'X200' else [236, 188, 140], .39),
        'Gold24K': ([219, 177, 118], .420),
    }
    for material in doc['materials']:
        name = material['name'].split('_')[-1]
        if name not in settings:
            continue
        albedo, roughness = settings[name]
        pbr = material['pbrMetallicRoughness']
        for slot in ('baseColorTexture', 'metallicRoughnessTexture', 'normalTexture'):
            texture = doc['textures'][(material if slot == 'normalTexture' else pbr)[slot]['index']]
            source = texture['extensions']['EXT_texture_webp']['source']
            idx = doc['images'][source]['bufferView']
            with Image.open(io.BytesIO(chunks[idx])) as image:
                pixels = np.array(image, dtype=float)
            # Retain fine cast dimples in the existing maps but suppress long
            # brush lines, especially on the roughened Aries/Scorpio emblem.
            y, x = np.indices(pixels.shape[:2])
            x = 880 * (x / image.width - .5)
            y = 880 * (y / image.height - .4)
            glyph = (aries if sku == 'X200' else scorpio)()
            chased = shp.contains_xy(glyph, x, y) if name == 'Silver' else 0.
            grain = pixels - cv2.GaussianBlur(pixels, (11, 3), 2.5, sigmaY=.38)
            if slot == 'normalTexture':
                direction = pixels[..., :2] - 127.5
                detail = grain[..., :2]
                strength = np.expand_dims(.88 + 3.3 * chased, axis=-1)
                slopes = (.30 * direction + strength * detail) / 127.5
                normals = np.dstack([slopes, np.ones_like(x)])
                normals /= np.linalg.norm(normals, axis=2, keepdims=True)
                pixels[:] = 127.5 * (normals + 1)
            elif slot == 'baseColorTexture':
                pixels[:] = albedo + .75 * grain + .25 * (pixels - pixels.mean(axis=(0, 1)))
            else:
                pixels[..., 0] = occlusion(name, parts, image.size)
                green = pixels[..., 1]
                green[:] = roughness * 255 + 13 * chased + .5 * (green - green.mean()) + grain[..., 1]
            buf = io.BytesIO()
            Image.fromarray(pixels.round().clip(0, 255).astype(np.uint8)).save(buf, 'WEBP', quality=90)
            chunks[idx] = buf.getvalue()


def rebuild(original, destination, height):
    sku = original.stem
    parts = Jeweller(sku, 'models_lod' in original.parts).build()
    ymax = max(m.bounds[1, 1] for group in parts.values() for m, _, _ in group)
    factor = height / (320 + ymax)
    raw = original.read_bytes()
    length = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + length])
    chunks = [raw[28 + length + v.get('byteOffset', 0):][:v['byteLength']] for v in doc['bufferViews']]
    generator = 'Frank Meisler gallery / refine_zodiac.py'
    if doc['asset'].get('generator') != generator:
        finish_maps(doc, chunks, sku, parts)
    for primitive in doc['meshes'][0]['primitives']:
        mat = doc['materials'][primitive['material']]
        name = mat['name'].split('_')[-1]
        pbr = mat['pbrMetallicRoughness']
        if name == 'Gem':
            # Gem facets carry the surface normals. Ruby and sapphire are dielectric.
            pbr.update(metallicFactor=0, roughnessFactor=.115, baseColorFactor=(
                [.135, .002, .023, 1] if sku == 'X200' else [.0045, .021, .122, 1]))
            mat['extensions'] = {'KHR_materials_ior': {'ior': 1.76}}
        else:
            mat['occlusionTexture'] = dict(pbr['metallicRoughnessTexture'])
            mat['normalTexture']['scale'] = {'Gold24K': 1.25, 'Silver': 1.32, 'RoseGold': 1.28}[name]
        data, mesh = encode(parts[name], factor, name)
        draco = primitive['extensions']['KHR_draco_mesh_compression']
        chunks[draco['bufferView']] = data
        for attribute in mesh.attributes:
            slot = ['POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0'][attribute['attribute_type']]
            draco['attributes'][slot] = attribute['unique_id']
            acc = doc['accessors'][primitive['attributes'][slot]]
            acc.clear()
            acc.update(count=len(mesh.points), type='VEC' + str(attribute['num_components']), componentType=5126)
            if slot == 'COLOR_0':
                acc.update(componentType=5121, normalized=True)
            if slot == 'POSITION':
                acc.update(min=mesh.points.min(0).tolist(), max=mesh.points.max(0).tolist())
        indices = doc['accessors'][primitive['indices']]
        indices.clear()
        indices.update(count=mesh.faces.size, type='SCALAR', componentType=5123)
        assert len(mesh.points) < 65536
    doc['extensionsUsed'] = ['KHR_draco_mesh_compression', 'KHR_materials_ior', 'EXT_texture_webp']
    doc['asset']['generator'] = generator
    binary = bytearray()
    for chunk, view in zip(chunks, doc['bufferViews']):
        view.update(byteOffset=len(binary), byteLength=len(chunk))
        binary.extend(chunk)
        binary.extend(bytes(-len(binary) % 4))
    doc['buffers'][0]['byteLength'] = len(binary)
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    result = (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(binary), len(header), b'JSON')
              + header + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(result)
    print(f'{destination} {len(raw)} -> {len(result)} bytes')


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=root)
    parser.add_argument('--output', type=Path, default=root)
    args = parser.parse_args()
    # Only heights are retained from the estimates. The visible proportions come
    # from the photographs. The site does not provide absolute dimensions.
    for model, height in [('X200', .032), ('X210', .035)]:
        for level in ['models', 'models_lod']:
            path = Path(level, 'jewellery', model + '.glb')
            rebuild(args.source / path, args.output / path, height)
