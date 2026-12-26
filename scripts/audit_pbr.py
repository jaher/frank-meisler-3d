#!/usr/bin/env python3
"""Inventory local GLBs, their textures and the effective three.js loader output.

Python dependencies: playwright, Pillow, numpy, DracoPy, trimesh, manifold3d.
Use Chromium on PATH and a local three.js package matching the site's import map.
"""

import argparse
import csv
import functools
import io
import json
import math
import re
import shutil
import threading
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import DracoPy
import manifold3d
import numpy as np
import trimesh
from audit_base_centering import load_glb
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def runtime(three):
    index = (ROOT / 'index.html').read_text()
    version = json.loads((three / 'package.json').read_text())['version']
    cdn = f'https://cdn.jsdelivr.net/npm/three@{version}/'
    if cdn not in index:
        raise ValueError('Install the three.js version specified by index.html')
    imports = index.split('<script type="importmap">')[1].split('</script>')[0]

    def local_three(route):
        file = (three / unquote(urlparse(route.request.url[len(cdn) :]).path)).resolve()
        if not file.is_relative_to(three) or not file.is_file():
            return route.abort()
        route.fulfill(path=file, headers={'Access-Control-Allow-Origin': '*'})

    handler = functools.partial(QuietHandler, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        page = browser.new_page()
        page.route(cdn + '**', local_three)
        page.route(
            '**/audit.html',
            lambda route: route.fulfill(
                content_type='text/html', body=f'<script type="importmap">{imports}</script>'
            ),
        )
        page.on('console', lambda m: print(m.text, flush=True))
        page.goto(f'http://127.0.0.1:{server.server_port}/audit.html')
        result = page.evaluate(Path(__file__).with_name('audit_pbr_browser.js').read_text())
        browser.close()
        server.shutdown()
    return result


def sample_image(glb, binary, slot, uv):
    """Return nearest texels at sampled UVs. Both tiers use WebP and repeat addressing."""
    texture = glb['textures'][slot['index']]
    source = texture.get('extensions', {}).get('EXT_texture_webp', texture)['source']
    view = glb['bufferViews'][glb['images'][source]['bufferView']]
    transform = slot.get('extensions', {}).get('KHR_texture_transform', {})
    if transform.get('rotation') or slot.get('texCoord'):
        raise ValueError('Unsupported texture transform')
    sampler = glb['samplers'][texture['sampler']]
    if any(sampler.get(k, 10497) != 10497 for k in ('wrapS', 'wrapT')):
        raise ValueError('Unsupported sampler')
    coords = (uv * transform.get('scale', 1) + transform.get('offset', 0)) % 1
    start = view.get('byteOffset', 0)
    with Image.open(io.BytesIO(binary[start : start + view['byteLength']])) as source_image:
        image = np.asarray(source_image.convert('RGB'))
        w, h = source_image.size
        u, v = (coords * [w, h]).astype(int).T
        return image[v, u].astype(float) / 255, f'{w}x{h}'


def surface_uv(mesh, uv):
    # Sample uniformly by surface area so empty texture atlas space is excluded.
    # Mesh transforms are rigid/uniform in the current library.
    rng = np.random.default_rng(0)
    areas = mesh.area_faces
    if not areas.sum():
        raise ValueError('Zero-area primitive')
    indices = rng.choice(len(areas), size=4096, p=areas / areas.sum())
    a, b = rng.random((2, 4096, 1))
    sam = uv[mesh.faces[indices]]
    return (1 - np.sqrt(a)) * sam[:, 0] + np.sqrt(a) * ((1 - b) * sam[:, 1] + b * sam[:, 2])


def inspect_glb(path, runtime_data):
    glb, binary = load_glb(ROOT / path)
    prims = [p for mesh in glb['meshes'] for p in mesh['primitives']]
    groups = defaultdict(list)
    for m in runtime_data['mats']:
        groups[m['name']].append(m)
    for pr in prims:
        material = glb['materials'][pr['material']]
        m = groups[material['name']].pop(0)
        ext = pr['extensions']['KHR_draco_mesh_compression']
        view = glb['bufferViews'][ext['bufferView']]
        start = view.get('byteOffset', 0)
        dm = DracoPy.decode(binary[start : start + view['byteLength']])
        mesh = trimesh.Trimesh(vertices=dm.points, faces=dm.faces, process=False)
        uv = dm.get_attribute_by_unique_id(ext['attributes']['TEXCOORD_0'])['data']
        coords = surface_uv(mesh, uv)
        m['tris'] = len(mesh.faces)
        m['degenerate'] = int(np.count_nonzero(mesh.area_faces <= 1e-14))
        mesh.merge_vertices()
        try:
            man = manifold3d.Manifold(
                manifold3d.Mesh(
                    vert_properties=np.ascontiguousarray(mesh.vertices, dtype=np.float32),
                    tri_verts=np.ascontiguousarray(mesh.faces, dtype=np.uint32),
                )
            )
            m['solid'] = man.status().name
        except manifold3d.ManifoldError as exc:
            m['solid'] = str(exc)
        pbr = material.get('pbrMetallicRoughness', {})
        m['params'] = ''.join(
            letter
            for letter, attr in [('A', 'baseColorFactor'), ('M', 'metallicFactor'), ('R', 'roughnessFactor')]
            if attr in pbr
        )
        for channel, slot in [
            ('albedo', pbr.get('baseColorTexture')),
            ('mr', pbr.get('metallicRoughnessTexture')),
            ('normalMap', material.get('normalTexture')),
        ]:
            if not slot:
                continue
            texels, m[channel + 'Size'] = sample_image(glb, binary, slot, coords)
            if channel == 'mr':
                m['metal'] = np.percentile(texels[:, 2] * m['m'], [5, 50, 95]).tolist()
                m['rough'] = np.percentile(texels[:, 1] * m['r'], [5, 50, 95]).tolist()
            elif channel == 'normalMap':
                # Standard deviation of tangent-space X and Y after normal scale.
                m['normalVariation'] = float(
                    np.linalg.norm((2 * texels[:, :2] - 1).std(axis=0)) * abs(m['normal'] or 0)
                )
            elif channel == 'albedo':
                m['rgb'] = np.round(255 * np.median(texels, axis=0)).astype(int).tolist()
        m.setdefault('metal', [m['m']] * 3)
        m.setdefault('rough', [m['r']] * 3)
    if any(groups.values()):
        raise ValueError('Missing primitives in ' + path)


def analyze(product):
    for path, runtime_data in zip(product['paths'], product['lods']):
        try:
            inspect_glb(path, runtime_data)
        except Exception as exc:
            raise RuntimeError(path) from exc
    return product


def product_class(p):
    sku, room = p['sku'], p['room']
    name = p['name'].upper()
    if p['wall']:
        return 'Wall art'
    if room == 'jewellery':
        if sku in {'C100A', 'C100B', 'C005A'}:
            return 'Matte black'
        if sku.startswith('X'):
            return 'Zodiac gem'
        if 'KEY ' in name:
            return 'Key holder'
        if 'CHAIN' in name:
            return 'Chain'
        return 'Pendant'
    if 'CONCRETE' in name:
        return 'Concrete'
    if 'MENORAH' in name and room == 'candlesticks':
        return 'Menorah'
    if 'SPHERE' in name:
        return 'Sphere'
    if 'PLAQUE' in name or 'PANEL' in name:
        return 'Relief'
    if room == 'mezuzahs':
        return 'Scroll' if sku == 'Q' else 'Mezuzah'
    if room == 'candlesticks':
        return 'Candlestick'
    if room == 'color' or sku in {'D100-W', 'DA150-W', 'DA100-BL', 'DA130-G'}:
        return 'Colour finish'
    if 'BRONZE' in name:
        return 'Bronze edition'
    if 'MINI' in name:
        return 'Miniature'
    return 'Sculpture'


def material_class(name):
    for pattern, label in [
        ('Sig(nature)?([.]00[0-9])?$', 'Signature'),
        ('Marble|Granite|Nero|Verde|Emperador|JerusalemCream|CreamStone', 'Stone'),
        ('Gem|Onyx|EilatEmerald|TealAgate|Lapis', 'Gem'),
        ('Glass', 'Glass'),
        ('Wick|Beeswax', 'Candle'),
        ('Walnut|Wood|Felt|Velvet|Cloth|Pages|PBR_Q$', 'Wood, fabric, paper'),
        ('^FM_WA|Print', 'Wall face'),
        ('_PhotoSphere$', 'Sphere face'),
        ('^FM_J_', 'Jewellery face'),
        ('^FM_PBR_', 'Sculpture surface'),
        ('Gold|Brass|Silver|Sterling|Chrome|Bronze|Steel|Pewter|Aluminum|Gilded|DarkMetalPlinth', 'Metal'),
    ]:
        if re.search(pattern, name, re.IGNORECASE):
            return label
    return 'Other detail'


def fmt(numbers):
    return ' '.join(f'{value:.4f}'.rstrip('0').rstrip('.') for value in numbers)


def map_flags(m):
    return ''.join(
        letter if slot in m['maps'] else '-'
        for letter, slot in zip('AMRNO', ['map', 'metalnessMap', 'roughnessMap', 'normalMap', 'aoMap'])
    )


def inspect_material(m):
    flags = []
    if m['type'] not in {'MeshStandardMaterial', 'MeshPhysicalMaterial'}:
        flags.append('non-PBR')
    if not m['normals'] or (m['maps'] and not m['uv']):
        flags.append('missing attributes')
    if 'metalnessMap' not in m['maps'] and m['m'] == m['r'] == 1:
        flags.append('uniform M=R=1')
    if material_class(m['name']) == 'Gem' and m['metal'][1] > 0.2:
        flags.append('metallic gem')
    return flags


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def dimensions(p):
    d = p['dimensions']
    target = [d['width'], d['height'], d['length']]
    if p['source'] != 'page' or product_class(p) == 'Chain':
        return target, None
    full = p['lods'][0]
    actual = full.get('productSize') or full.get('actualSize') or full['size']
    ratio = min(max(max(a / b, b / a) for a, b in zip(actual, expected)) for expected in (target, target[::-1]))
    return target, ratio


def inventory(products, baseline=False):
    for p in products:
        full, low = p['lods']
        target, ratio = dimensions(p)
        errors = sorted({flag for tier in p['lods'] for m in tier['mats'] for flag in inspect_material(m)})
        if ratio and ratio > 1.25:
            errors.append('size discrepancy')
        plate_max = max(math.hypot(t['footCenter'][0], t['footCenter'][2]) for t in p['lods'])
        support = 'plate' if baseline else 'support'
        if full['plate'] and plate_max > 0.5:
            errors.append(support + ' offset')
        if any(abs(t['bottom']) > 0.1 for t in p['lods']):
            errors.append('vertical offset')
        pom = ', '.join(sorted({m['pom'] for m in full['mats'] if m['pom']}))
        warnings = []
        if not ratio:
            warnings.append('unverified dimensions')
        if p['height'] and 'heightMap' not in pom:
            warnings.append('height texture unused')
        product_sizes = (
            {}
            if baseline
            else {
                'full_product_whd_cm': fmt(full.get('productSize') or []),
                'low_product_whd_cm': fmt(low.get('productSize') or []),
            }
        )
        yield dict(
            room=p['room'],
            product_class=product_class(p),
            sku=p['sku'],
            name=p['name'],
            verdict='FAIL' if errors else 'UNVERIFIED',
            issues=', '.join(errors),
            notes=', '.join(warnings),
            canonical_id=p['id'],
            row_ids=' '.join(map(str, p['rows'])),
            url=p['url'],
            photos=p['photos'],
            dimensions_source=p['source'],
            target_whd_cm=fmt(target),
            full_whd_cm=fmt(full['size']),
            low_whd_cm=fmt(low['size']),
            **product_sizes,
            size_ratio=round(ratio, 4) if ratio else '',
            mount='wall' if p['wall'] else support if full['plate'] else 'body',
            full_foot_xz_cm=fmt(full['footCenter'][::2]),
            low_foot_xz_cm=fmt(low['footCenter'][::2]),
            path=p['paths'][0],
            low_path=p['paths'][1],
            full_bytes=(ROOT / p['paths'][0]).stat().st_size,
            low_bytes=(ROOT / p['paths'][1]).stat().st_size,
            full_triangles=sum(m['tris'] for m in full['mats']),
            low_triangles=sum(m['tris'] for m in low['mats']),
            height=p['height'],
            height_bytes=(ROOT / p['height']).stat().st_size if p['height'] else 0,
            pom=pom,
            full_maps=' '.join(map_flags(m) for m in full['mats']),
            low_maps=' '.join(map_flags(m) for m in low['mats']),
        )


def materials(products):
    for p in products:
        for i, tier in enumerate(p['lods']):
            for m in tier['mats']:
                flags = inspect_material(m)
                yield {
                    'room': p['room'],
                    'sku': p['sku'],
                    'lod': i,
                    'material_class': material_class(m['name']),
                    'material': m['name'],
                    'shader': m['type'],
                    'maps': map_flags(m),
                    'explicit_glb_factors': m['params'],
                    'linear_rgb_factor': fmt(m['color']),
                    'metal_factor': round(m['m'], 4),
                    'rough_factor': round(m['r'], 4),
                    'normal_scale': round(m['normal'], 4) if m['normal'] is not None else '',
                    'env_multiplier': m['env'],
                    'clearcoat': round(m.get('clearcoat') or 0, 4),
                    'transmission': round(m.get('transmission') or 0, 4),
                    'pom': m['pom'],
                    'albedo_size': m.get('albedoSize'),
                    'mr_size': m.get('mrSize'),
                    'normal_size': m.get('normalMapSize'),
                    'median_texture_rgb': fmt(m.get('rgb', [])),
                    'metal_p05_p50_p95': fmt(m['metal']),
                    'rough_p05_p50_p95': fmt(m['rough']),
                    'normal_std_xy': round(m.get('normalVariation', 0), 5),
                    'triangles': m['tris'],
                    'tiny_faces': m['degenerate'],
                    'manifold': m['solid'],
                    'verdict': 'FAIL' if flags else 'UNVERIFIED',
                    'issues': ', '.join(flags),
                }


def report(out, data, label):
    products = data['products']
    expected = {path for p in products for path in p['paths']}
    found = {
        str(path.relative_to(ROOT))
        for folder in ['models', 'models_lod']
        for path in (ROOT / folder).rglob('*.glb')
    }
    if found != expected or len(expected) != 2 * len(products):
        raise ValueError(f'GLB inventory mismatch or duplicate path: {found ^ expected}')
    ids = [row for p in products for row in p['rows']]
    if len(ids) != data['rows'] or len(set(ids)) != len(ids):
        raise ValueError('Missing or duplicate raw catalogue row')
    rows = list(inventory(products, baseline=label == 'baseline'))
    mats = list(materials(products))
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / f'{label}-inventory.csv', rows)
    write_csv(out / f'{label}-material-audit.csv', mats)
    rooms = list(dict.fromkeys(r['room'] for r in rows))
    full = [m for m in mats if m['lod'] == 0]
    failed = sum(r['verdict'] == 'FAIL' for r in rows)
    total = len(rows)
    unused = [r['sku'] for r in rows if 'height texture unused' in r['notes']]
    scales = sorted([r for r in rows if r['size_ratio']], key=lambda r: -r['size_ratio'])
    flags = Counter(f for r in rows for f in r['issues'].split(', ') if f)
    lines = [
        f'# {label.title()} product inventory and PBR audit',
        '',
        (
            f'{data["rows"]} catalogue rows resolve to {total} unique products in {len(rooms)} rooms. '
            f'All {len(expected)} GLBs loaded in Chromium. {data["rows"] - total} duplicate listings '
            f'are retained as row IDs in the [inventory]({label}-inventory.csv). '
            f'The mission specified 599 rows. The local catalogue differs by {599 - data["rows"]}.'
        ),
        '',
        (
            f'**{failed} FAIL · {total - failed} UNVERIFIED · 0 visual passes awarded by this audit.** '
            'FAIL means at least one measurement requires investigation. UNVERIFIED still requires independent '
            'review against official photos, gallery screenshots, scale, lighting and sign visibility. '
            'Automated checks cannot establish fidelity.'
        ),
        '',
        '## Findings',
        '',
        (
            f'- The catalogue lists page dimensions for {sum(r["dimensions_source"] == "page" for r in rows)} products. '
            f'{sum(r["dimensions_source"] != "page" for r in rows)} use estimates.'
        ),
        '- The largest measured dimension ratios are '
        + ', '.join(f'{r["sku"]} {r["size_ratio"]:.2f}×' for r in scales[:5])
        + '.',
        '- Flags can overlap. ' + ', '.join(f'{key} ({n})' for key, n in flags.items()) + '.',
        f'- {len(full)} material uses at full resolution. '
        + ', '.join(
            f'{sum(letter in m["maps"] for m in full)} with {label_name}'
            for letter, label_name in zip('AMRNO', ['albedo', 'metalness', 'roughness', 'normal', 'occlusion'])
        )
        + ' maps.',
        '- Registered height maps without a height assignment on any material are '
        + (', '.join(unused) if unused else 'absent')
        + '.',
        '- Local file sizes are '
        + ', '.join(
            f'{sum(r[k] for r in rows):,} bytes for {title}'
            for k, title in [
                ('full_bytes', 'LOD0'),
                ('low_bytes', 'LOD1'),
                ('height_bytes', 'registered height maps'),
            ]
        )
        + '.',
        '',
        '## Room and product class',
        '',
        (
            'A, M, R, N and O count material uses with albedo, metalness, roughness, normal and occlusion maps '
            'respectively at LOD0. Subtract each from Uses for the missing count. '
            'A scalar can be appropriate for a uniform surface. POM counts products using a height texture. '
            'A class fails if any member fails.'
        ),
        '',
        '| Room | Class | SKUs | Uses | A | M | R | N | O | POM | Failed SKUs | Verdict |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for room in rooms:
        for name in sorted({r['product_class'] for r in rows if r['room'] == room}):
            group = [r for r in rows if r['room'] == room and r['product_class'] == name]
            maps = [value for r in group for value in r['full_maps'].split()]
            count = sum(r['verdict'] == 'FAIL' for r in group)
            values = [
                room,
                name,
                len(group),
                len(maps),
                *(sum(k in m for m in maps) for k in 'AMRNO'),
                sum('heightMap' in r['pom'] for r in group),
                count,
                'FAIL' if count else 'UNVERIFIED',
            ]
            lines.append('| ' + ' | '.join(map(str, values)) + ' |')
    lines += [
        '',
        '## Reading the measurements',
        '',
        (
            f'- [Material audit]({label}-material-audit.csv) lists every primitive in both tiers. Class labels group material '
            'names and product descriptions for triage. They do not certify the physical substance. '
            'A dash in AMRNO means an absent runtime map. Explicit factors list GLB properties before loading. '
            'Runtime factors include glTF defaults and loader adjustments.'
        ),
        (
            '- Chromium used the production catalogue, distant room loader and full review loader. '
            'Bounds are measured from decoded vertices after fitting, before any gallery placement. '
            'Foot coordinates are the lower 5% bounds centre. A plate shift above 0.5 cm in either tier or '
            'a bottom more than 0.1 cm from zero triggers investigation. Body and wall offsets are advisory.'
        ),
        (
            '- Size ratio is the largest axis ratio in either direction, using the better of the two horizontal '
            'orientations. Ratios above 1.25× trigger review. Verify chain length, object orientation and '
            'the original listing before changing geometry. Estimates and draped chains are excluded.'
        ),
        (
            '- Each material uses 4,096 deterministic surface-area samples on Draco-decoded triangles. '
            'Texture statistics use nearest WebP texels at transformed UVs. RGB is median encoded colour, '
            'M and R are the 5th, 50th and 95th percentiles including runtime factors. Normal variation '
            'combines the two tangent components after normal scale. These statistics exclude illumination, '
            'mipmapping, alpha tests, vertex colours and shader effects.'
        ),
        (
            '- Non-PBR shaders, missing normals or required UVs, uniform metalness and roughness both at 1, '
            'or median gem metalness above 0.2 trigger review. These thresholds are screening choices. '
            'The environment multiplier is the material property before rendering.'
        ),
        (
            '- Tiny faces have area at most 1e-14 square metres. Manifold3D tests each material primitive '
            'after trimesh merges shared vertices. Open seams between material regions and decals are expected. '
            'These topology diagnostics alone do not fail a displayed product.'
        ),
        '',
        '## Reproduce',
        '',
        '```sh',
        'python -m pip install playwright Pillow numpy DracoPy trimesh manifold3d',
        'npm install --prefix /tmp/pbr-audit three@0.170.0',
        f'python scripts/audit_pbr.py --three /tmp/pbr-audit/node_modules/three --label {label}',
        '```',
        '',
        (
            'Use Chromium on PATH or install it with Playwright. The audit serves the repository '
            'on loopback and uses the local three.js package for the CDN imports. '
            'Use `--json /tmp/inventory.json` to retain all raw measurements for independent review.'
        ),
        '',
    ]
    if label != 'baseline':
        lines = [line.replace('A plate shift', 'A support shift') for line in lines]
        lines.insert(
            lines.index('## Reading the measurements') + 2,
            '- Full and low dimensions include the entire display. The product columns record '
            'dimensions excluding display accessories. Exclusions include optional chains, external '
            'jump rings on flat pendants, wax and wicks on G010 and G140, and the F080 and F100 mounts. '
            'Size ratios use these measurements when available, otherwise the loader’s actual size '
            'at LOD0. All columns use width, height and depth in centimetres.',
        )
    (out / f'{label}-audit.md').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines[:14]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--three', type=Path, required=True, help='Path to local three package')
    parser.add_argument('--out', type=Path, default=ROOT / 'docs/pbr')
    parser.add_argument('--label', default='current', choices=['baseline', 'current'])
    parser.add_argument('--json', type=Path, help='Optional runtime and static measurement dump')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    data = runtime(args.three.resolve())
    with ProcessPoolExecutor(args.jobs) as pool:
        data['products'] = list(pool.map(analyze, data['products']))
    if args.json:
        args.json.write_text(json.dumps(data), encoding='utf-8')
    report(args.out, data, args.label)


if __name__ == '__main__':
    main()
