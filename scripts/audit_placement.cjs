#!/usr/bin/env node
/**
 * Measure actual transformed GLBs with the production room builder and loader.
 * Requires Chromium and npm install --prefix /tmp/placement playwright-core three@0.170.0
 * NODE_PATH=/tmp/placement/node_modules node scripts/audit_placement.cjs > /tmp/placement.json
 * Optional switches --check (gate placement), --bounds-only (skip depth renders), --room=jerusalem, --lod=1.
 * Use --navigation for actual collision-resolved direct and glide camera endpoints.
 * Use --portrait for a 390×844 phone screen, --landscape for 844×390.
 * No production files are served externally. The virtual page uses the gallery import map.
 */
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright-core');
const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const importMap = html.match(/<script type="importmap">[\s\S]*?<\/script>/)[0];
const actions = html.match(/<nav id="focus-actions"[\s\S]*?<\/nav>/)[0];
const style = fs.readFileSync(path.join(root, 'styles.css'), 'utf8');
const auditPage = importMap + '<style>' + style + '</style><div class="hud is-focused">' + actions + '</div>';
const three = path.resolve(path.dirname(require.resolve('three')), '..');
const version = JSON.parse(fs.readFileSync(path.join(three, 'package.json'))).version;
const cdn = 'https://cdn.jsdelivr.net/npm/three@' + version + '/';
if (!importMap.includes(cdn)) throw new Error('Installed Three.js mismatches index.html');
const getArg = (key) => process.argv.find((a) => a.startsWith('--' + key + '='))?.split('=')[1];

async function test({ roomFilter, lod, boundsOnly, navigation, portrait, landscape }) {
  const T = await import('three');
  const { FirstPersonWalkthrough } = await import('/js/walkthrough.js');
  const { FrankMeislerGalleryApp } = await import('/js/main.js');
  const { ROOM_META_MAP, loadCatalog } = await import('/js/catalog.js');
  const { buildGalleryRoom, disposeLabelMaterialsExcept } = await import('/js/gallery.js');
  const { beginRoomSession, buildSculptureForProduct, disposeRoomGlbAssets } = await import('/js/models/index.js');
  const { items, byRoom } = await loadCatalog('audit');
  const rooms = [...ROOM_META_MAP.values()];
  const results = [];
  const W = portrait ? 390 : landscape ? 844 : 640,
    H = portrait ? 844 : landscape ? 390 : 400;
  const renderer = !boundsOnly && new T.WebGLRenderer();
  const target = renderer && new T.WebGLRenderTarget(W, H);
  const camera = new T.PerspectiveCamera(54, W / H, 0.04, 80);
  const walkthrough = navigation && renderer && new FirstPersonWalkthrough(camera, renderer.domElement);
  const app = Object.create(FrankMeislerGalleryApp.prototype);
  app.camera = camera;
  app.focusActions = document.getElementById('focus-actions');
  const controls = app.focusActions.getBoundingClientRect();
  if (controls.height < 1) throw Error('Missing focus controls');
  app.walkthrough = walkthrough;
  const v = new T.Vector3();
  const round = (x) => +x.toFixed(3);
  const cm = (x) => round(x * 100);
  // A long object may be displayed at an angle to its catalog axes.
  // Find the best possible width/length match without changing geometry.
  // The convex hull has identical extrema to the original footprint.
  function horizontalFit(points, d) {
    points.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    function half(list) {
      const result = [];
      for (const point of list) {
        while (result.length > 1) {
          const a = result[result.length - 2],
            b = result[result.length - 1];
          if ((b[0] - a[0]) * (point[1] - a[1]) > (b[1] - a[1]) * (point[0] - a[0])) break;
          result.pop();
        }
        result.push(point);
      }
      return result.slice(0, -1);
    }
    const hull = half(points).concat(half(points.reverse()));
    let best = Infinity;
    for (let deg = 0; deg < 180; deg += 0.5) {
      const c = Math.cos((deg * Math.PI) / 180),
        s = Math.sin((deg * Math.PI) / 180);
      let minX = Infinity,
        maxX = -Infinity,
        minZ = Infinity,
        maxZ = -Infinity;
      for (const [x, z] of hull) {
        const a = x * c + z * s,
          b = z * c - x * s;
        minX = Math.min(minX, a);
        maxX = Math.max(maxX, a);
        minZ = Math.min(minZ, b);
        maxZ = Math.max(maxZ, b);
      }
      best = Math.min(
        best,
        Math.max(Math.abs(((maxX - minX) * 100) / d.width - 1), Math.abs(((maxZ - minZ) * 100) / d.length - 1))
      );
    }
    return round(100 * best);
  }
  // Work in the stand's local reference frame, separately for each loaded LOD.
  function measure(e) {
    const s = e.sculpture;
    if (!s.userData.glbLoaded || s.userData.lodLevel !== lod) throw new Error('LOD missing ' + e.product.sku);
    const inv = e.plinthGroup.matrixWorld.clone().invert();
    const meshes = [];
    const box = new T.Box3();
    s.traverse((o) => {
      if (!o.isMesh) return;
      const m = new T.Matrix4().multiplyMatrices(inv, o.matrixWorld);
      const attr = o.geometry.attributes.position;
      meshes.push([m, attr]);
      for (let j = 0; j < attr.count; ++j) box.expandByPoint(v.fromBufferAttribute(attr, j).applyMatrix4(m));
    });
    const size = box.getSize(new T.Vector3());
    if (![size.x, size.y, size.z].every((a) => a > 0 && Number.isFinite(a)))
      throw new Error('Bad bounds ' + e.product.sku);
    const band = new T.Box3();
    const points = lod === 0 && !s.userData.productSize ? [] : null;
    for (const [m, attr] of meshes)
      for (let j = 0; j < attr.count; ++j) {
        v.fromBufferAttribute(attr, j).applyMatrix4(m);
        if (v.y <= box.min.y + 0.05 * size.y) band.expandByPoint(v);
        if (points) points.push([v.x, v.z]);
      }
    const base = band.getCenter(new T.Vector3());
    const full = box.getCenter(new T.Vector3());
    const mode = e.isWallMounted ? 'wall' : s.userData.baseCenterOffset ? 'support' : 'body';
    const d = e.product.dimensions_cm;
    const expected = [d.width, d.height, d.length];
    const display = size.toArray().map(cm);
    // The loader isolates articles from chains, candles and stone mounts.
    // Retain the complete assembly for camera and plaque checks.
    const actual = s.userData.productSize?.toArray().map(cm) || display;
    const errors = expected.map((n, i) => round(100 * (actual[i] / n - 1)));
    const plaque = new T.Box3().setFromObject(e.labelMesh.parent, true);
    const gap = e.plinthGroup.getWorldPosition(v).y + box.min.y - plaque.max.y;
    return {
      sku: e.product.sku,
      mode,
      source: e.product.dimensions_source,
      expected,
      actual,
      display,
      errors,
      bestHorizontalErrorPct: points ? horizontalFit(points, d) : null,
      centerCm: cm(
        mode === 'wall' ? Math.abs(full.x) : Math.hypot(...(mode === 'support' ? [base.x, base.z] : [full.x, full.z]))
      ),
      footprintCm: cm(Math.hypot(base.x, base.z)),
      bottomCm: cm(box.min.y - s.position.y),
      plaqueGapCm: cm(gap),
    };
  }

  // Red and green encode product and plaque IDs respectively. Compare two
  // depth-tested renders with all opaque fixtures present. Skip glass, decals and
  // hitboxes. Include the price cards, frames, backing plates and mounting pins.
  function checkSigns(room, rows) {
    const objects = room.interactables;
    const restore = [],
      materials = [],
      signs = [];
    const scene = new T.Scene();
    scene.add(room.root);
    const make = (r, g, side = T.FrontSide) => {
      const m = new T.MeshBasicMaterial({ color: new T.Color(r / 255, g / 255, 0), side });
      materials.push(m);
      return m;
    };
    const black = [0, 1, 2].map((side) => make(0, 0, side));
    const ids = new Map();
    objects.forEach((e, i) => {
      const sculpture = make(i + 1, 0, T.DoubleSide),
        sign = make(0, i + 1, T.DoubleSide);
      const group = e.labelGroup || (e.isWallMounted ? e.labelMesh.parent : e.labelMesh.parent.parent);
      signs.push(group);
      e.sculpture.traverse((o) => ids.set(o, sculpture));
      group.traverse((o) => ids.set(o, sign));
    });
    room.root.traverse((o) => {
      if (!o.isMesh) return;
      const mat = Array.isArray(o.material) ? o.material[0] : o.material;
      restore.push([o, o.material, o.visible]);
      if (!mat.visible || !mat.depthWrite || (mat.transparent && mat.opacity < 0.9)) {
        o.visible = false;
      } else {
        o.material = ids.get(o) || black[mat.side];
      }
    });
    renderer.setRenderTarget(target);
    const pixels = [new Uint8Array(4 * W * H), new Uint8Array(4 * W * H)];
    const issues = [];
    if (walkthrough) walkthrough.setRoom(room);
    const views = [
      ['entry', room.entranceSpawn],
      ['mezzanine', room.mezzanineSpawn],
      ['detail', room.mezzanineDetailPose],
      ...objects.map((e, i) => [e.product.sku, { pos: e.focusPos, target: e.focusTarget }, i]),
      ...objects.map((e, i) => [
        (navigation ? 'glide/' : 'walk/') + e.product.sku,
        { pos: e.focusPos, target: e.focusTarget },
        navigation ? i : undefined,
        navigation,
      ]),
    ];
    for (const [view, pose, focus, glide] of views) {
      camera.fov = focus === undefined ? 54 : app.getZoomFovForEntry(objects[focus]);
      if (focus === undefined) app.focusPan = app.focusRise = 0;
      app.updateFocusOffset();
      if (focus !== undefined) {
        rows[focus].shift = app.focusRise;
        rows[focus].pan = app.focusPan;
      }
      camera.updateProjectionMatrix();
      if (glide) {
        walkthrough.walkTo(pose.pos, pose.target);
        walkthrough.update(1);
      } else if (walkthrough) {
        walkthrough.teleportTo(pose.pos, pose.target);
      } else {
        camera.position.copy(pose.pos);
        camera.lookAt(pose.target);
      }
      room.updatePortals(camera);
      const shown = signs.map((o) => o.visible);
      for (const [i, e] of objects.entries()) {
        if (shown[i] !== e.plinthPickMeshes.includes(e.labelMesh))
          throw Error('Plaque picking mismatch ' + view + ' ' + e.product.sku);
      }
      if (focus !== undefined) {
        rows[focus][glide ? 'glidePlaque' : 'focusPlaque'] = shown[focus];
        rows[focus].focusFov = round(camera.fov);
        // Project the actual settled endpoint independently of the zoom
        // calculation. Non-zero visible pixels alone miss partial clipping.
        camera.updateMatrixWorld();
        const card = objects[focus].labelMesh.parent;
        const corners = new T.Box3();
        card.updateWorldMatrix(true, true);
        card.traverse((part) => {
          if (!part.isMesh) return;
          const coords = part.geometry.attributes.position;
          for (let j = 0; j < coords.count; j++) {
            v.fromBufferAttribute(coords, j).applyMatrix4(part.matrixWorld).project(camera);
            corners.expandByPoint(v);
          }
        });
        const live =
          shown[focus] &&
          corners.min.z < 1 &&
          corners.max.z > -1 &&
          corners.max.x > -1 &&
          corners.min.x < 1 &&
          corners.min.y < 1 &&
          corners.max.y > -1;
        const name = glide ? 'glideSign' : 'directSign';
        rows[focus][name] = {
          live,
          min: corners.min.toArray().map(round),
          max: corners.max.toArray().map(round),
          partial: live && Math.max(-corners.min.y, corners.max.y, -corners.min.x, corners.max.x) > 1,
        };
        const product = objects[focus].sculpture;
        const extents = new T.Box3();
        product.traverseVisible((o) => {
          if (!o.isMesh) return;
          const positions = o.geometry.attributes.position;
          for (let j = 0; j < positions.count; ++j) {
            v.fromBufferAttribute(positions, j).applyMatrix4(o.matrixWorld).project(camera);
            extents.expandByPoint(v);
          }
        });
        const { min, max } = extents;
        const edge = Math.max(-min.x, max.x, -min.y, max.y);
        rows[focus][glide ? 'glideEdge' : 'focusEdge'] = round(edge);
        rows[focus][glide ? 'glideSpan' : 'focusSpan'] = round(Math.max(max.x - min.x, max.y - min.y) / 2);
        const clearance = ((1 - max.y) * window.innerHeight) / 2 - controls.bottom;
        rows[focus][glide ? 'glideClearance' : 'focusClearance'] = round(clearance);
        if (!(edge <= 1 && min.z >= -1 && max.z <= 1)) rows[focus].clipped = true;
      }
      for (let k = 0; k < 2; k++) {
        signs.forEach((o, i) => (o.visible = !!k && shown[i]));
        renderer.render(scene, camera);
        renderer.readRenderTargetPixels(target, 0, 0, W, H, pixels[k]);
      }
      const visible = new Uint32Array(objects.length + 1);
      const hits = new Map();
      for (let p = 0; p < pixels[0].length; p += 4) {
        const id = pixels[0][p],
          covering = pixels[1][p + 1];
        if (!id) continue;
        ++visible[id];
        if (!covering) continue;
        const key = id * 256 + covering;
        hits.set(key, (hits.get(key) || 0) + 1);
      }
      if (focus !== undefined) rows[focus][glide ? 'glidePixels' : 'focusPixels'] = visible[focus + 1];
      for (const [key, count] of hits) {
        const a = key >> 8,
          b = key & 255;
        issues.push({ view, subject: rows[a - 1].sku, plaque: rows[b - 1].sku, pixels: count, of: visible[a] });
      }
    }
    for (const [o, mat, vis] of restore) {
      o.material = mat;
      o.visible = vis;
    }
    for (const m of materials) m.dispose();
    scene.remove(room.root);
    return issues;
  }

  for (const [i, meta] of rooms.entries()) {
    const id = meta.id;
    if (roomFilter && roomFilter !== id) continue;
    beginRoomSession(id);
    const room = buildGalleryRoom({
      roomMeta: meta,
      prevRoomMeta: rooms[i - 1],
      nextRoomMeta: rooms[i + 1],
      products: byRoom.get(id),
      buildModelFn: (p, opts) => buildSculptureForProduct(id, p, 'audit', opts),
    });
    await room.readyPromise;
    room.root.updateMatrixWorld(true);
    const rows = room.interactables.map(measure);
    const overlaps = boundsOnly ? null : checkSigns(room, rows);
    results.push({ room: id, lod, rows, overlaps });
    console.info(id, lod, rows.length, 'loaded, overlaps', overlaps?.length);
    room.dispose();
    disposeRoomGlbAssets();
    disposeLabelMaterialsExcept(new Set());
  }
  if (!results.length || (!roomFilter && results.flatMap((r) => r.rows).length !== items.length))
    throw new Error('Incomplete room coverage');
  if (renderer) {
    target.dispose();
    renderer.dispose();
  }
  return results;
}

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM || '/usr/bin/chromium',
    args: process.env.VK_ICD_FILENAMES
      ? [
          '--use-gl=angle',
          '--use-angle=vulkan',
          '--enable-features=Vulkan',
          '--disable-vulkan-surface',
          '--enable-gpu',
          '--ignore-gpu-blocklist',
          '--disable-dev-shm-usage',
        ]
      : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  });
  const results = [];
  try {
    for (const lod of getArg('lod') ? [Number(getArg('lod'))] : [0, 1]) {
      const portrait = process.argv.includes('--portrait');
      const landscape = process.argv.includes('--landscape');
      const viewport = portrait
        ? { width: 390, height: 844 }
        : landscape
          ? { width: 844, height: 390 }
          : { width: 1280, height: 800 };
      const page = await browser.newPage({ viewport });
      page.on('console', (m) => {
        if (['error', 'info'].includes(m.type())) console.error(m.text());
      });
      page.on('pageerror', (e) => console.error(e.message));
      await page.route('**/*', (route) => {
        const url = route.request().url();
        const base = 'http://localhost/';
        if (url.startsWith(base + '?')) return route.fulfill({ contentType: 'text/html', body: auditPage });
        const prefix = url.startsWith(cdn) ? cdn : base;
        if (!url.startsWith(prefix)) return route.abort();
        const dir = prefix === cdn ? three : root;
        const file = path.resolve(dir, decodeURIComponent(url.slice(prefix.length).split('?')[0]));
        if (!file.startsWith(dir + path.sep) || !fs.existsSync(file)) throw new Error('Unknown resource ' + file);
        if (file === path.join(root, 'js/main.js')) {
          const code = fs
            .readFileSync(file, 'utf8')
            .replace('new FrankMeislerGalleryApp();', 'export { FrankMeislerGalleryApp };');
          return route.fulfill({ contentType: 'application/javascript', body: code });
        }
        return route.fulfill({ path: file, headers: { 'Access-Control-Allow-Origin': '*' } });
      });
      await page.goto('http://localhost/?lod=' + lod);
      results.push(
        ...(await page.evaluate(test, {
          lod,
          roomFilter: getArg('room'),
          portrait,
          landscape,
          boundsOnly: process.argv.includes('--bounds-only'),
          navigation: process.argv.includes('--navigation'),
        }))
      );
      await page.close();
    }
    console.log(JSON.stringify(results, null, 2));
    if (process.argv.includes('--check')) {
      const overlaps = results.flatMap((r) => r.overlaps || []);
      const placementErrors = results.flatMap((r) =>
        r.rows
          .filter(
            (row) =>
              row.centerCm > (r.lod === 0 ? 0.01 : 0.5) ||
              Math.abs(row.bottomCm) > 0.01 ||
              row.plaqueGapCm <= 0 ||
              row.clipped ||
              (process.argv.includes('--navigation') && (row.directSign?.partial || row.glideSign?.partial)) ||
              row.focusClearance < 0 ||
              row.glideClearance < 0 ||
              row.focusPixels === 0 ||
              row.glidePixels === 0 ||
              (['F080', 'F100', 'G010', 'G140'].includes(row.sku) &&
                (row.display[1] <= row.actual[1] || Math.abs(row.errors[1]) > 3)) ||
              row.mode === 'body'
          )
          .map((row) => [r.lod, row.sku])
      );
      if (overlaps.length || placementErrors.length) {
        console.error({ overlaps, placementErrors });
        process.exitCode = 1;
      }
    }
  } finally {
    await browser.close();
  }
})();
