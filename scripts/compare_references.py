#!/usr/bin/env python3
"""Render two real review-mode views per SKU and build local-only photo contact sheets."""
import argparse
import base64
import json
import math
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageDraw, ImageFont, ImageOps
from playwright.sync_api import sync_playwright

from cache_references import ROOT, canonical_catalog

SETUP = """
async () => {
  const THREE = await import('three');
  const {FrankMeislerGalleryApp, AssetReviewController, ASSET_VERSION} = await import('/js/main.js');
  const {loadReviewFullResSculpture, disposeReviewAssets} = await import('/js/models/index.js');
  const app = Object.create(FrankMeislerGalleryApp.prototype);
  app.canvas = document.createElement('canvas');
  app.getEffectivePixelRatio = () => 1;
  await app.setupThree();
  const review = Object.create(AssetReviewController.prototype);
  review.app = app;
  review._applyStudioLights();
  const {camera, renderer, scene} = app;
  scene.background = new THREE.Color(0xffffff);
  scene.fog = null;
  window.renderSKU = async product => {
    const model = await loadReviewFullResSculpture(product._roomId, product, ASSET_VERSION);
    if (!model || model.userData.lodLevel !== 0) throw new Error('Missing full resolution model');
    model.position.y = 0.92;
    scene.add(model);
    const bounds = new THREE.Box3().setFromObject(model, true);
    const center = bounds.getCenter(new THREE.Vector3());
    const dimensions = bounds.getSize(new THREE.Vector3());
    const extent = Math.max(...dimensions.toArray());
    const render = (angle, tilt) => {
      const offset = new THREE.Vector3().setFromSphericalCoords(3 * extent,
        Math.PI / 2 - tilt * Math.PI / 180, angle * Math.PI / 180);
      camera.position.copy(center).add(offset);
      camera.lookAt(center);
      camera.near = 0.01 * extent;
      camera.far = 10 * extent;
      camera.fov = 35;
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld(true);
      // Preserve proportions and include all vertices, including off-axis overhangs.
      let radius = 0;
      const v = new THREE.Vector3();
      model.traverse(obj => {
        if (!obj.isMesh) return;
        const position = obj.geometry.attributes.position;
        for (let i = 0; i < position.count; i++) {
          v.fromBufferAttribute(position, i).applyMatrix4(obj.matrixWorld).project(camera);
          radius = Math.max(radius, Math.abs(v.x), Math.abs(v.y));
        }
      });
      camera.fov = Math.atan(Math.tan(35 * Math.PI / 360) * radius / 0.9) * 360 / Math.PI;
      camera.updateProjectionMatrix();
      renderer.shadowMap.needsUpdate = true;
      if (app.composer) app.composer.render();
      else renderer.render(scene, camera);
      return app.canvas.toDataURL('image/png').split(',')[1];
    };
    try {
      return {front: render(0, product._isWall ? 0 : 7), side: render(65, 14),
              dimensions: dimensions.multiplyScalar(100).toArray(), version: ASSET_VERSION};
    } finally {
      scene.remove(model);
      disposeReviewAssets();
    }
  };
  const gl = renderer.getContext();
  return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
}
"""


def route_local(route, three):
    url = urlsplit(route.request.url)
    name = unquote(url.path).lstrip('/')
    if url.netloc == 'review.local':
        base = ROOT
    elif url.netloc == 'cdn.jsdelivr.net' and name.startswith('npm/three@0.170.0/'):
        base = three
        name = name.removeprefix('npm/three@0.170.0/')
    else:
        return route.abort()
    path = (base / name).resolve()
    if base not in path.parents or not path.is_file():
        return route.fulfill(status=404)
    if name == 'index.html':
        imports = re.search(r'<script type="importmap">.*?</script>', path.read_text(), re.S)[0]
        return route.fulfill(body=imports, content_type='text/html')
    if name == 'js/main.js':
        # Expose the studio rig and renderer without starting the walkthrough.
        code = path.read_text().replace('new FrankMeislerGalleryApp();',
            'export { FrankMeislerGalleryApp, AssetReviewController };')
        return route.fulfill(body=code, content_type='application/javascript')
    route.fulfill(path=path, headers={'Access-Control-Allow-Origin': '*'})


def paste_image(canvas, path, x, y, size):
    with Image.open(path) as image:
        picture = ImageOps.contain(ImageOps.exif_transpose(image).convert('RGBA'),
                                   (size, size), Image.Resampling.LANCZOS)
    canvas.paste(picture, (x + (size - picture.width) // 2, y + (size - picture.height) // 2), picture)


def triptych(out, product, size, data):
    sku = product['_canonicalSku']
    image = Image.new('RGB', (3 * size, size + 68), '#1d242a')
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('DejaVuSans.ttf', 17)
    bold = ImageFont.truetype('DejaVuSans-Bold.ttf', 18)
    draw.text((12, 6), f"{sku}   {product['name']}   /   {product['_roomId']}", 'white', bold)
    for i, label in enumerate(['Official photo, first view', 'Front', '65° side']):
        draw.text((i * size + 12, 35), label, '#cbd5dd', font)
    dims = ' × '.join(f'{data["dimensions"][i]:.2f}' for i in (1, 0, 2))
    draw.text((size + 85, 35), f'H/W/D   {dims} cm', '#cbd5dd', font)
    draw.rectangle((0, 68, image.width, image.height), fill='white')
    photo = out.parent / f'{sku}-00{Path(product["images"][0]).suffix}'
    paste_image(image, photo, 0, 68, size)
    for i, view in enumerate(['front', 'side'], 1):
        paste_image(image, out / 'renders' / f'{sku}-{view}.png', i * size, 68, size)
        draw.line((i * size, 68, i * size, image.height), '#cbd5dd', 2)
    image.save(out / f'{sku}.jpg', quality=95, subsampling=0)


def make_sheets(out, items):
    for room in sorted({p['_roomId'] for p in items}):
        pictures = [out / f"{p['_canonicalSku']}.jpg" for p in items if p['_roomId'] == room]
        w, h = 900, 345
        columns = 2
        sheet = Image.new('RGB', (columns * w, math.ceil(len(pictures) / columns) * h), '#e0e0e0')
        for i, path in enumerate(pictures):
            with Image.open(path) as image:
                image.thumbnail((w - 4, h - 4), Image.Resampling.LANCZOS)
                sheet.paste(image, (i % columns * w, i // columns * h))
        sheet.save(out / 'sheets' / (room + '.jpg'), quality=95, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', help='Name of local comparison set, e.g. before or after')
    parser.add_argument('--cache', type=Path, default=Path('/tmp/meisler-refs'))
    parser.add_argument('--three', type=Path, required=True, help='Local npm three@0.170.0 package directory')
    parser.add_argument('--sku', nargs='+', help='Restrict to canonical SKU(s)')
    parser.add_argument('--size', type=int, default=800)
    parser.add_argument('--vulkan', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]+', args.run):
        parser.error('Invalid run name')
    out = (args.cache / args.run).resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error('Keep official photos and comparisons outside the repository')
    if json.loads((args.three / 'package.json').read_text())['version'] != '0.170.0':
        parser.error('Use three@0.170.0')
    for sub in ('renders', 'sheets'):
        (out / sub).mkdir(parents=True, exist_ok=True)
    items = [p for p in canonical_catalog() if not args.sku or p['_canonicalSku'] in args.sku]
    if args.sku and len(items) != len(set(args.sku)):
        parser.error('Unknown SKU')
    flags = ['--disable-dev-shm-usage', '--enable-gpu', '--ignore-gpu-blocklist']
    if args.vulkan:
        flags += ['--use-gl=angle', '--use-angle=vulkan', '--enable-features=Vulkan', '--disable-vulkan-surface']
    else:
        flags += ['--enable-unsafe-swiftshader']
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=flags)
        page = browser.new_page(viewport={'width': args.size, 'height': args.size})
        page.route('**/*', lambda route: route_local(route, args.three.resolve()))
        page.on('console', lambda msg: print(msg.text, flush=True) if msg.type == 'error' else None)
        page.goto('https://review.local/index.html')
        gpu = page.evaluate(SETUP)
        print(gpu, flush=True)
        for index, product in enumerate(items):
            sku = product['_canonicalSku']
            data = page.evaluate('p => renderSKU(p)', product)
            for view in ('front', 'side'):
                (out / 'renders' / f'{sku}-{view}.png').write_bytes(base64.b64decode(data.pop(view)))
            (out / 'renders' / f'{sku}.json').write_text(json.dumps(dict(gpu=gpu, **data)))
            triptych(out, product, args.size, data)
            print(f'{index + 1}/{len(items)} {sku}', flush=True)
        browser.close()
    make_sheets(out, items)


if __name__ == '__main__':
    main()
