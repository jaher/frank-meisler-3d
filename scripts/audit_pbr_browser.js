// Executed in an isolated Playwright page using the app's own catalog and loaders.
// An entire room is processed before its asset caches are cleared.
async () => {
  const { loadCatalog } = await import('./js/catalog.js');
  const loader = await import('./js/models/glb-loader.js');
  const THREE = await import('three');
  // Retain raw row IDs after the catalog loader annotates and deduplicates them.
  const raw = await (await fetch('data/catalog.json')).json();
  const originalFetch = window.fetch;
  window.fetch = async () => ({ok: true, json: async () => raw});
  const catalog = await loadCatalog();
  window.fetch = originalFetch;
  const cm = vec => vec.toArray().map(x => +(100 * x).toFixed(3));

  function inspect(group, level) {
    if (!group || group.userData.lodLevel !== level) throw Error('Incomplete LOD ' + level);
    group.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(group, true);
    const size = box.getSize(new THREE.Vector3());
    const foot = new THREE.Box3();
    const v = new THREE.Vector3();
    const mats = [];
    group.traverse(obj => {
      if (!obj.isMesh) return;
      const geo = obj.geometry;
      for (let i = 0; i < geo.attributes.position.count; i++) {
        v.fromBufferAttribute(geo.attributes.position, i).applyMatrix4(obj.matrixWorld);
        if (v.y <= box.min.y + 0.05 * size.y) foot.expandByPoint(v);
      }
      for (const m of [obj.material].flat()) {
        mats.push({
          name: m.name, type: m.type, color: m.color.toArray(), m: m.metalness, r: m.roughness,
          normal: m.normalMap && m.normalScale.x, env: m.envMapIntensity,
          clearcoat: m.clearcoat, transmission: m.transmission, pom: m.userData.pom?.source,
          maps: ['map','metalnessMap','roughnessMap','normalMap','aoMap'].filter(k => m[k]?.image),
          uv: !!geo.attributes.uv, normals: !!geo.attributes.normal,
        });
      }
    });
    if (!mats.length || foot.isEmpty()) throw Error('Empty sculpture');
    return {
      size: cm(size), bottom: +(box.min.y * 100).toFixed(4),
      actualSize: cm(group.userData.actualSize),
      productSize: group.userData.productSize ? cm(group.userData.productSize) : null,
      plate: !!group.userData.baseCenterOffset,
      footCenter: cm(foot.getCenter(v)), footSize: cm(foot.getSize(v)), mats,
    };
  }

  const products = [];
  for (const [room, items] of catalog.byRoom) {
    loader.beginRoomSession(room);
    for (const p of items) {
      const low = loader.buildGlbSculpture(room, p, '');
      const full = await loader.loadReviewFullResSculpture(room, p, '');
      await low.userData.readyPromise;
      const key = loader.skuToFilename(p.sku);
      const reg = loader.POM_HEIGHT_REGISTRY[key] || loader.POM_HEIGHT_REGISTRY[p.sku.toUpperCase()];
      products.push({
        room, key, sku: p._canonicalSku, name: p.name, id: p.id, url: p.url, photos: p.images.length,
        rows: raw.filter(r => r._canonicalSku === p._canonicalSku).map(r => r.id),
        wall: p._isWall, dimensions: p.dimensions_cm, source: p.dimensions_source,
        paths: [loader.getGlbUrl(room, p), loader.getLod1GlbUrl(room, p)],
        height: reg ? 'models/' + reg.room + '/' + key + '-height.webp' : '',
        lods: [inspect(full, 0), inspect(low, 1)],
      });
      loader.disposeReviewAssets();
    }
    loader.disposeRoomGlbAssets(room);
    console.log(room + ' ' + products.length + '/' + catalog.items.length);
  }
  return {products, rows: catalog.rawCatalogCount};
}
