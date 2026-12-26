async (config) => {
  const stream = pinTestLoader.updateModelStreaming;
  const a = galleryApp,
    r = a.currentRoom,
    c = a.camera,
    d = a.detailTransition,
    m = pinTestLoader,
    p = m.getMemoryProfile();
  const all = r.interactables,
    sku = (e) => e.product._canonicalSku,
    X = (e) => e.sculpture;
  const labels = (map) => all.filter((e) => map.has(X(e))).map(sku);
  const target = (s) => all.find((e) => sku(e) === s),
    choice = target(config === "fit" ? "B070" : "SP34");
  let current = choice;
  let rows = [],
    resolved = null;
  // Observe upload callbacks on the full scene before the renderer receives it.
  const uploads = {};
  let upload = null,
    second = null;
  globalThis.testUpload = (code, scene, h) => {
    const watched = [choice, current].find((e) => X(e).userData.skuKey === code);
    if (!watched) return;
    const tex = new Set(),
      attr = new Set();
    if (h?.texture) tex.add(h.texture);
    scene.traverse((o) => {
      if (!o.isMesh) return;
      const geom = o.geometry;
      if (geom.index) attr.add(geom.index);
      for (const item of Object.values(geom.attributes))
        attr.add(item.isInterleavedBufferAttribute ? item.data : item);
      for (const mat of [o.material].flat())
        for (const ob of Object.values(mat)) if (ob?.isTexture) tex.add(ob);
    });
    const bound = () =>
      Array.from(tex).filter((o) => a.renderer.properties.get(o).__webglTexture).length;
    const trace = {
      decodedAt: rows.length,
      tex: tex.size,
      buffers: attr.size,
      alreadyBound: bound(),
      textureTransfers: [],
      bufferTransfers: [],
    };
    if (watched === choice) upload = trace;
    uploads[sku(watched)] = trace;
    for (const t of tex) {
      const original = t.onUpdate;
      t.onUpdate = function (...args) {
        trace.textureTransfers.push(rows.length);
        return original?.apply(this, args);
      };
    }
    for (const g of attr) {
      const original = g.onUploadCallback;
      g.onUploadCallback = function (...args) {
        trace.bufferTransfers.push(rows.length);
        return original?.apply(this, args);
      };
    }
  };
  const frames = {};
  const draw = () => {
    paint();
    if ([2, 5, 17, 19, 26, 34].includes(rows.length))
      frames[rows.length] = a.canvas.toDataURL("image/png").split(",")[1];
  };
  const info = (tag) =>
    rows.push({
      tag,
      camera: [...c.matrixWorld.elements, ...c.projectionMatrix.elements],
      phase: d.phase,
      active: labels(d.active),
      waiting: labels(d.waiting),
      pin: all.filter((e) => X(e).userData.detailBlendActive).map(sku),
      keys: all.filter((e) => m._fullResCache.has(X(e).userData.skuKey)).map(sku),
      visible: all.filter((e) => m.visibleResident.has(X(e).userData.skuKey)).map(sku),
      size: m._fullResCache.size,
      vram: m.getFullResVramBytes(),
      pending: a.getMemoryStats().pendingUploadBytes,
      second,
      gl: a.renderer.getContext().getError(),
      level: X(choice).userData.lodLevel,
      chosen: sku(current),
      chosenlevel: X(current).userData.lodLevel,
      resolved,
    });
  // Drive real animation frames independently of periodic streaming.
  const frame = () => new Promise(requestAnimationFrame);
  const settle = async () => {
    for (let i = 0; i < 1000; i++) {
      if (!m.count()) return;
      await new Promise((rs) => setTimeout(rs, 10));
    }
    throw Error("did not settle");
  };
  const look = (e) => {
    c.position.copy(e.focusPos);
    c.lookAt(e.focusTarget);
    c.fov = 22;
    c.updateProjectionMatrix();
    c.updateMatrixWorld(true);
  };
  const reset = () => {
    d.reset(r);
    m.setFocusedContainer(null);
    m.enforceFullResBudget(new Set(), 0, p.maxFullResSkus);
  };
  reset();
  if (!window.c0) {
    window.c0 = c.matrixWorld.clone();
  } else window.c0.decompose(c.position, c.quaternion, c.scale);
  if (config === "warm") {
    await m.ensureFullResForContainer(X(choice));
    reset();
  }
  // Cold and warm describe the charge known at admission, not the HTTP cache.
  const known = m.known(X(choice).userData.skuKey);
  info("initial");
  c.fov = 85;
  c.updateProjectionMatrix();
  draw();
  info("after eviction");
  stream(c, r, null, null);
  await settle();
  draw();
  info("active");
  // Offset the clock by 30 ms. The production phase increment cap remains in force.
  d.start -= 30;
  draw();
  look(choice);
  a.ensureFullResForEntry(choice).then((v) => (resolved = { v, i: rows.length }));
  stream(c, r, choice, null);
  info("new focus");
  await settle();
  info("network idle");
  draw();
  info("focus paint");
  for (let j = 0; j < 35; j++) {
    if (config === "rapid" && j === 0) {
      current = target("B070");
      look(current);
      a.ensureFullResForEntry(current).then((v) => (second = { v, i: rows.length }));
    }

    // Advance only the transition. No periodic streaming tick may rescue an idle focus.
    await frame();
    d.start -= 30;
    draw();
    if (config === "rapid" && j === 0) stream(c, r, current, null);
    await settle();
    info("settling " + j);
  }
  await frame();
  delete globalThis.testUpload;
  return {
    profile: p,
    version: a.getAssetVersion(),
    known,
    uploads,
    focus: sku(choice),
    rows,
    resolved,
    upload,
    second,
    frames,
  };
};
