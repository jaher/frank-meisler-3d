// Exercise the same loader functions without rendering. The test controls
// request order, the byte estimates, the measured sizes and frame callbacks.
const assert = require("node:assert/strict");
const path = require("node:path");
const { test } = require("node:test");
const source = require("node:fs").readFileSync(
  path.join(__dirname, "../js/models/glb-loader.js"),
  "utf8",
);
const vm = require("vm");
function setup(src = source) {
  const take = (start, end) => {
    const i = src.indexOf(start),
      j = src.indexOf(end, i);
    assert(i >= 0 && j > i, "missing loader section " + start);
    return src.slice(i, j).replace(/^export /gm, "");
  };
  const snips = [
    take("export function getGlbMemoryStats", "/**"),
    take("function getFullResVramBytes", "function pumpQueue"),
    take("function disposeNonAdjacentRooms", "export function getPreloadStats"),
    take("function loadCachedFullResGltf", "function productBounds"),
    take("function applyFullResToSkuContainers", "const _streamFrustum"),
  ];
  const q = [],
    log = [],
    cache = new Map(),
    vis = new Set(),
    desired = new Set(),
    peers = new Map(),
    links = new Map(),
    profile = { maxFullResSkus: 3, maxFullResVramBytes: 100 };
  // Fake completed downloads have a measured cost but need no geometry or textures.
  const env = {
    _preloadEpoch: 0,
    _preloadedRoomIds: new Set(),
    _primaryPreloadRoomId: null,
    _inFlight: 0,
    resetPreloadStats() {},
    getLod1GlbUrl: (r, p) => p.sku,
    _roomEpoch: 1,
    _activeRoomId: "X",
    _fullResCache: cache,
    _skuContainers: peers,
    visibleResident: vis,
    _desiredSkuKeys: desired,
    _focusedSkuKey: null,
    _focusDecode: null,
    _heightTexCache: new Map(),
    _lod1Cache: new Map(),
    _nextRoomFullResCache: new Map(),
    _taskQueue: [],
    _pendingSwaps: [],
    _evictingKeys: new Set(),
    _measuredBytes: new Map(),
    POM_HEIGHT_REGISTRY: {},
    performance,
    requestAnimationFrame: (fn) => q.push(fn),
    getMemoryProfile: () => profile,
    costOf: (k) =>
      env._measuredBytes.get(k) || { A: 40, B: 30, C: 20 }[k.at(-1)],
    skuToFilename: (x) => x,
    getGlbUrl: (r, p) => p.sku,
    loadRawGltfQueued: (url) =>
      new Promise((resolve) =>
        links.set(url, (sz) => resolve({ sku: url, sz, traverse() {} })),
      ),
    estimateSceneVramBytes: (scene) => scene.sz,
    disposeObject3DGpu: (scene) => log.push("drop " + scene.sku),
    fitCloneIntoContainer: (c, s, p, l) => {
      c.userData.lodLevel = l;
      log.push("attach " + s.sku);
    },
  };
  for (const k of ["A", "B", "C"])
    env._lod1Cache.set(k, { roomId: "X", scene: { sku: "lod1-" + k } });
  vm.createContext(env);
  vm.runInContext(
    snips
      .join("\n")
      .replaceAll(".catch(() => false)", ".catch(e => {throw e})"),
    env,
  );
  const container = (k, level = 1) => {
    const c = {
      userData: {
        roomId: "X",
        skuKey: "X:" + k,
        product: { sku: k },
        roomEpoch: 1,
        lodLevel: level,
      },
    };
    peers.set("X:" + k, new Set([c]));
    return c;
  };
  const a = container("A", 0),
    b = container("B"),
    c = container("C");
  a.userData.detailBlendActive = true;
  vis.add("X:A");
  cache.set("X:A", {
    scene: { sku: "A" },
    roomId: "X",
    epoch: 1,
    vramBytes: 40,
  });
  const drain = async () => {
    await new Promise(setImmediate);
    q.splice(0).forEach((fn) => fn());
    await new Promise(setImmediate);
  };
  return { a, b, c, cache, vis, desired, env, q, profile, links, drain, log };
}
test("a lower priority decode cannot replace a pending higher priority peer", async () => {
  const { a, b, c, cache, desired, env, links, drain, log } = setup();
  // B and C fit at estimated costs 30 and 20. When C finishes first, its
  // measured cost of 40 is too large with A (40) and B still reserved.
  for (const key of ["X:A", "X:B", "X:C"]) desired.add(key);
  const background = { isFocused: false, immediate: false };
  const first = env.ensureFullResForContainer(b, background);
  const second = env.ensureFullResForContainer(c, background);
  links.get("C")(40);
  await drain();
  assert(cache.has("X:B"));
  assert(!log.includes("attach C"));
  delete a.userData.detailBlendActive;
  links.get("B")(30);
  await drain();
  assert.equal(await first, true);
  assert.equal(await second, false);
  assert.deepEqual([...cache.keys()], ["X:A", "X:B"]);
  assert(log.includes("drop C"));
  assert(!log.includes("attach C"));
});
const cancel = {
  "keep active room but discard pending loads": (e) =>
    e.disposeAllExceptRoom("X"),
  "dispose one": (e) => e.disposeRoomGlbAssets("X"),
  "dispose all": (e) => e.disposeRoomGlbAssets(),
  demote: (e) => e.disposeNonAdjacentRooms(["X", "Y"], "Y"),
  "retain another room": (e) => e.disposeAllExceptRoom("Y"),
  "reset session": (e) => e.beginRoomSession("Y"),
  cancel: (e) => e.setFocusedContainer(null),
  "new selection": (e, c) => e.setFocusedContainer(c),
  "keep focus": () => {},
};
for (const [name, action] of Object.entries(cancel)) {
  test("pending focus during a fade / " + name, async () => {
    const { a, b, c, cache, env, profile, links, drain, log } = setup();
    profile.maxFullResSkus = 1;
    const ready = env.ensureFullResForContainer(b);
    links.get("B")(30);
    await drain();
    assert(!cache.has("X:B"));
    assert(!log.includes("attach B"));
    action(env, c);
    delete a.userData.detailBlendActive;
    await drain();
    const accepted = name === "keep focus";
    assert.equal(await ready, accepted);
    assert.equal(log.includes("attach B"), accepted);
    assert.equal(cache.has("X:B"), accepted);
    if (!accepted) assert(log.includes("drop B"));
    assert.equal(env._focusDecode, null);
  });
}

test("count unresolved room detail before upload sizes are measured", async () => {
  for (const staged of [false, true]) {
    const { env, profile, b, links, drain, a, vis } = setup();
    env._nextRoomFullResCache.set("Y:A", { roomId: "Y", scene: null });
    if (staged) profile.maxFullResSkus = 1;
    assert.equal(env.getGlbMemoryStats().pendingFullRes, 0);
    const loaded = env.ensureFullResForContainer(b);
    assert.equal(env.getGlbMemoryStats().pendingFullRes, 1);
    assert.equal(env.getGlbMemoryStats().pendingUploadBytes, 0);
    links.get("B")(30);
    a.userData.detailBlendActive = false;
    vis.clear();
    await drain();
    assert.equal(await loaded, true);
    assert.equal(env.getGlbMemoryStats().pendingFullRes, 0);
  }
});
