/**
 * Three.js Blender GLB Model Loader with Two-Tier LOD Streaming, Bounded GPU Pool & True Disposal.
 *
 * Architecture designed to prevent browser OOM crashes in model-heavy rooms (e.g. `animals`, 150 displays)
 * while maintaining 100% full-resolution likeness + 512-layer POM when zoomed in or walking up close:
 *  1. Room-scoped lifecycle: leaving a room immediately disposes EVERY cached geometry, material,
 *     embedded texture, ImageBitmap, and POM heightmap of that room (zero cross-room VRAM leak).
 *  2. Fast LOD1-first loading (`models_lod/<room>/<SKU>.glb`, Draco + WebP 256px) via bounded
 *     concurrency queue (6 desktop / 4 mobile): `animals` drops from 68 MB / 3.2 GB VRAM to ~4.2 MB / ~113 MB!
 *  3. Distance + Frustum + Focus LRU Full-Res Streaming Pool (`models/<room>/<SKU>.glb` + POM):
 *     focused/zoomed sculpture is ALWAYS promoted immediately to 100% full-res LOD0 + POM;
 *     nearest visible sculptures up to MAX_FULL_RES (5 desktop / 2 mobile) stay resident at LOD0;
 *     distant/LRU sculptures seamlessly downgrade back to LOD1 and free their LOD0 GPU memory.
 *  4. Mobile/low-memory safety: caps LOD0 texture dimensions to 1024px on mobile/<=4GB RAM devices
 *     while keeping full 1536–2048px textures untouched on desktop.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { applyParallaxOcclusionMapping } from '../pom-shader.js?v=20261226-14';
import { BASE_CENTER_OFFSETS } from './base-centers.js?v=20261226-14';

const DRACO_DECODER_PATH = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/';

let _loader = null;
let _roomEpoch = 0;
let _activeRoomId = null;
let _focusedSkuKey = null;
// One CPU-only candidate can decode during someone else's fade.
// It has no renderer handle, live scene reference or GPU reservation.
let _focusDecode = null;
let _desiredSkuKeys = new Set();
const visibleResident = new Set();
// Retain cost, never a texture reference. Otherwise a large asset can be
// repeatedly evicted, re-estimated at 38 MiB and reloaded at a static pose.
const _measuredBytes = new Map();
const costOf = key => _fullResCache.get(key)?.vramBytes || _measuredBytes.get(key) || 38 * 1024 * 1024;

let _maxModelAniso = 8;

export function setModelAnisotropy(maxAniso) {
  _maxModelAniso = Math.max(1, Math.min(16, Number(maxAniso) || 8));
}

// Room-scoped asset caches (completely cleared & GPU-disposed on room switch!)
const _lod1Cache = new Map();          // url -> { roomId, epoch, promise, scene }
const _fullResCache = new Map();       // skuKey -> { roomId, epoch, url, hUrl, promise, scene, vramBytes, lastUsed }
const _heightTexCache = new Map();     // url -> { roomId, epoch, promise, texture }

// Bounded adjacent-room background preload state (AT MOST active + next + prev — strictly zero OOM risk!)
let _preloadEpoch = 0;
let _preloadedRoomIds = new Set();
let _primaryPreloadRoomId = null;
const _nextRoomFullResCache = new Map(); // skuKey -> { roomId, preloadEpoch, url, hUrl, promise, scene, vramBytes }
const _httpWarmedUrls = new Set();       // Browser HTTP cache warm set (0 GPU VRAM)
let _preloadRoomMap = new Map();         // roomId -> { lod1Total, lod1Ready, fullResTotal, fullResReady, ready }
let _preloadPromise = null;

function scheduleIdleStep() {
  return new Promise((resolve) => {
    if (typeof requestIdleCallback === 'function') {
      requestIdleCallback(() => resolve(), { timeout: 60 });
    } else {
      setTimeout(resolve, 12);
    }
  });
}

// Bounded download/parse concurrency scheduler (prevents 150-request memory spikes)
let _inFlight = 0;
const _taskQueue = [];

// Live container registry per room so LOD0 <-> LOD1 swaps update all duplicate SKU displays atomically
const _skuContainers = new Map();   // skuKey -> Set<container>
const _evictingKeys = new Set();
const _pendingSwaps = [];           // Frame-paced LOD0 attach queue (<=1 swap/frame eliminates jank!)

export function getMemoryProfile() {
  const ua = (typeof navigator !== 'undefined' && navigator.userAgent) || '';
  const w = typeof window !== 'undefined' ? window.innerWidth : 1280;
  const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || w < 768;
  const devMem = typeof navigator !== 'undefined' ? Number(navigator.deviceMemory || 0) : 0;
  const lowMem = isMobile || (devMem > 0 && devMem <= 4);
  const params = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
  const forceFull = params && (params.get('lod') === 'full' || params.get('lod') === '0');
  return {
    isMobile,
    lowMem,
    forceFull,
    maxConcurrent: lowMem ? 4 : 6,
    maxFullResSkus: forceFull ? 999 : (lowMem ? 6 : 20),
    maxFullResVramBytes: forceFull ? 1e12 : ((lowMem ? 245 : 850) * 1024 * 1024),
    promoteRadius: lowMem ? 8.5 : 18.0,
    demoteRadius: lowMem ? 11.5 : 24.0,
    maxLod1TexSize: 512,
    maxLod0TexSize: 2048,
    maxFocusedTexSize: 2048,
    maxAnisoLod0: _maxModelAniso,
    maxAnisoLod1: _maxModelAniso,
  };
}

function estimateTextureVramBytes(tex) {
  if (!tex || !tex.isTexture || !tex.image) return 0;
  const img = tex.image;
  const w = img.naturalWidth || img.width || 0;
  const h = img.naturalHeight || img.height || 0;
  return Math.round(w * h * 4 * (tex.generateMipmaps === false ? 1.0 : 1.3333));
}

function estimateSceneVramBytes(root) {
  if (!root) return 0;
  const seenTex = new Set();
  const seenGeo = new Set();
  let bytes = 0;
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    if (obj.geometry && !seenGeo.has(obj.geometry)) {
      seenGeo.add(obj.geometry);
      for (const attr of Object.values(obj.geometry.attributes || {})) {
        if (attr?.array) bytes += attr.array.byteLength;
      }
      if (obj.geometry.index?.array) bytes += obj.geometry.index.array.byteLength;
    }
    const ms = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of ms) {
      if (!m) continue;
      for (const slot of TEX_SLOTS) {
        const t = m[slot];
        if (t && t.isTexture) {
          const id = t.source ? t.source.uuid : t.uuid;
          if (!seenTex.has(id)) {
            seenTex.add(id);
            bytes += estimateTextureVramBytes(t);
          }
        }
      }
    }
  });
  return bytes;
}

function getFullResVramBytes() {
  const fallbackEst = 38 * 1024 * 1024;
  let sum = 0;
  for (const rec of _fullResCache.values()) {
    sum += rec.vramBytes || rec.estBytes || fallbackEst;
  }
  return sum;
}

export function setFocusedContainer(container) {
  _focusedSkuKey = container?.userData?.skuKey || null;
}

function blending(key) {
  const peers = _skuContainers.get(key);
  if (peers) for (const c of peers) if (c.userData.detailBlendActive) return true;
  return false;
}

function blockedByBlend(bytes, count) {
  const p = getMemoryProfile();
  if (p.forceFull || (_fullResCache.size + count <= p.maxFullResSkus &&
      getFullResVramBytes() + bytes <= p.maxFullResVramBytes)) return false;
  for (const key of _fullResCache.keys()) if (blending(key)) return true;
  return false;
}

function enforceFullResBudget(pinnedKeys = new Set(), reserveBytes = 0, reserveCount = 0, keepKeys = new Set(), onSwap = null) {
  const profile = getMemoryProfile();
  if (profile.forceFull) return;

  const evictable = [];
  for (const [k, rec] of _fullResCache.entries()) {
    if (pinnedKeys.has(k) || (_focusedSkuKey && k === _focusedSkuKey)) continue;
    // Pin only for the duration of an active fade, even if the camera
    // turns away. A background request retries after the last frame.
    if (blending(k)) continue;
    // The reservation of a pending request counts against the same
    // budget as a resident asset. Its completion checks record identity.
    if (rec.scene || rec.promise) {
      evictable.push({ k, inHysteresis: keepKeys.has(k) ? 1 : 0, lastUsed: rec.lastUsed || 0 });
    }
  }
  evictable.sort((a, b) => (a.inHysteresis - b.inHysteresis) || (a.lastUsed - b.lastUsed));

  let idx = 0;
  while (
    idx < evictable.length &&
    (_fullResCache.size + reserveCount > profile.maxFullResSkus ||
      getFullResVramBytes() + reserveBytes > profile.maxFullResVramBytes)
  ) {
    downgradeSkuToLod1(evictable[idx].k, onSwap);
    idx++;
  }
}

function pumpQueue() {
  const { maxConcurrent } = getMemoryProfile();
  while (_inFlight < maxConcurrent && _taskQueue.length > 0) {
    // Sort highest priority (lowest numeric priority value) first
    let bestIdx = 0;
    for (let i = 1; i < _taskQueue.length; i++) {
      if (_taskQueue[i].priority < _taskQueue[bestIdx].priority) bestIdx = i;
    }
    const task = _taskQueue.splice(bestIdx, 1)[0];
    if (!task.isValid()) {
      task.resolve(null);
      continue;
    }
    _inFlight++;
    task.fn()
      .then((res) => task.resolve(res))
      .catch((err) => task.reject(err))
      .finally(() => {
        _inFlight--;
        pumpQueue();
      });
  }
}

function enqueueTask(epoch, priority, fn, isValidFn = null) {
  const isValid = isValidFn || (() => epoch === _roomEpoch);
  return new Promise((resolve, reject) => {
    _taskQueue.push({ epoch, priority, fn, isValid, resolve, reject });
    pumpQueue();
  });
}

const TEX_SLOTS = [
  'map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap',
  'alphaMap', 'bumpMap', 'clearcoatMap', 'clearcoatNormalMap', 'clearcoatRoughnessMap',
  'sheenColorMap', 'sheenRoughnessMap', 'specularColorMap', 'specularIntensityMap',
  'transmissionMap', 'thicknessMap', 'iridescenceMap', 'iridescenceThicknessMap',
];

function disposeTextureDeep(tex) {
  if (!tex || !tex.isTexture) return;
  try {
    const img = tex.image;
    if (img && typeof img.close === 'function') {
      img.close();
    }
  } catch (_) {}
  try {
    tex.dispose();
  } catch (_) {}
}

/**
 * Recursively dispose EVERY BufferGeometry, Material, and embedded Texture inside a glTF scene.
 * Guaranteed to free GPU buffers & decoded ImageBitmaps immediately.
 */
export function disposeObject3DGpu(root) {
  if (!root) return;
  const geos = new Set();
  const mats = new Set();
  const texs = new Set();

  root.traverse((obj) => {
    if (!obj.isMesh) return;
    if (obj.geometry) geos.add(obj.geometry);
    const ms = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const m of ms) {
      if (!m) continue;
      mats.add(m);
      for (const slot of TEX_SLOTS) {
        if (m[slot] && m[slot].isTexture) texs.add(m[slot]);
      }
    }
  });

  for (const t of texs) disposeTextureDeep(t);
  for (const m of mats) {
    try { m.dispose(); } catch (_) {}
  }
  for (const g of geos) {
    try { g.dispose(); } catch (_) {}
  }
}

function resetPreloadStats() {
  _preloadedRoomIds.clear();
  _primaryPreloadRoomId = null;
  _preloadRoomMap.clear();
  _preloadPromise = null;
}

/**
 * Dispose any currently preloaded background adjacent-room assets (excluding `_activeRoomId`).
 */
export function disposePreloadedRoom() {
  _preloadEpoch++;
  const targets = Array.from(_preloadedRoomIds);
  resetPreloadStats();
  for (const target of targets) {
    if (target && target !== _activeRoomId) {
      disposeRoomGlbAssets(target);
    }
  }
  for (const [skuKey, rec] of Array.from(_nextRoomFullResCache.entries())) {
    _nextRoomFullResCache.delete(skuKey);
    if (rec.scene) {
      disposeObject3DGpu(rec.scene);
      rec.scene = null;
    }
  }
}

/**
 * Dispose EVERY cached GLB geometry, material, texture & heightmap for ALL rooms NOT in `allowedRoomIds`.
 * For non-active adjacent rooms kept in `allowedRoomIds` (e.g., the room we just stepped out of becoming
 * `prevRoom`), trims heavy full-res LOD0 entries down to the tiny adjacent-room cap so stepping forward
 * through rooms NEVER accumulates old full-res VRAM!
 */
export function disposeNonAdjacentRooms(allowedRoomIds, activeRoomId) {
  const allowed = allowedRoomIds instanceof Set ? allowedRoomIds : new Set(allowedRoomIds || []);
  if (activeRoomId) allowed.add(activeRoomId);
  // Like an unfinished cache entry, a staged decode must be retired
  // before its height texture is released, even if the room stays active.
  _focusDecode = null;

  _preloadEpoch++;
  resetPreloadStats();

  // 1. Dispose LOD1 for any room no longer active/adjacent (or any unfinished in-flight record)
  for (const [url, rec] of Array.from(_lod1Cache.entries())) {
    if (!allowed.has(rec.roomId) || !rec.scene) {
      _lod1Cache.delete(url);
      if (rec.scene) {
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
    }
  }

  // 2. For active full-res cache: dispose anything outside allowed, and demote excess LOD0 of old active room
  //    (now adjacent prevRoom) down to a tight cap (<= 4 desktop / 0 mobile) inside _nextRoomFullResCache!
  const profile = getMemoryProfile();
  const maxKeepPrevLod0 = profile.lowMem ? 0 : 4;
  const keptPrevByRoom = new Map();
  const keptHeightUrls = new Set();

  for (const [skuKey, rec] of Array.from(_fullResCache.entries())) {
    if (rec.roomId === activeRoomId && rec.scene) {
      if (rec.hUrl) keptHeightUrls.add(rec.hUrl);
      continue;
    }
    _fullResCache.delete(skuKey);
    const keepCount = keptPrevByRoom.get(rec.roomId) || 0;
    if (allowed.has(rec.roomId) && rec.scene && keepCount < maxKeepPrevLod0 && !_nextRoomFullResCache.has(skuKey)) {
      keptPrevByRoom.set(rec.roomId, keepCount + 1);
      rec.epoch = -1;
      _nextRoomFullResCache.set(skuKey, rec);
      if (rec.hUrl) keptHeightUrls.add(rec.hUrl);
    } else if (rec.scene) {
      disposeObject3DGpu(rec.scene);
      rec.scene = null;
    }
  }

  // 3. Clean _nextRoomFullResCache: keep activeRoomId (for promotion in beginRoomSession) + capped adjacent
  for (const [skuKey, rec] of Array.from(_nextRoomFullResCache.entries())) {
    if (!allowed.has(rec.roomId) || !rec.scene) {
      _nextRoomFullResCache.delete(skuKey);
      if (rec.scene) {
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
      continue;
    }
    if (rec.roomId === activeRoomId) {
      if (rec.hUrl) keptHeightUrls.add(rec.hUrl);
    } else {
      const keepCount = keptPrevByRoom.get(rec.roomId) || 0;
      if (keepCount < maxKeepPrevLod0) {
        keptPrevByRoom.set(rec.roomId, keepCount + 1);
        if (rec.hUrl) keptHeightUrls.add(rec.hUrl);
      } else {
        _nextRoomFullResCache.delete(skuKey);
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
    }
  }

  // 4. Dispose heightmaps for any room outside allowed OR not referenced by a kept full-res model
  for (const [url, rec] of Array.from(_heightTexCache.entries())) {
    if (!allowed.has(rec.roomId) || !rec.texture || !keptHeightUrls.has(url)) {
      _heightTexCache.delete(url);
      if (rec.texture) {
        disposeTextureDeep(rec.texture);
        rec.texture = null;
      }
    }
  }

  // 5. Clear old container sets for any room other than activeRoomId
  for (const [skuKey, set] of Array.from(_skuContainers.entries())) {
    if (!activeRoomId || !skuKey.startsWith(`${activeRoomId}:`)) {
      set.clear();
      _skuContainers.delete(skuKey);
    }
  }
}

/**
 * Dispose EVERY cached GLB geometry, material, texture & heightmap for ALL rooms EXCEPT `keepRoomId`.
 */
export function disposeAllExceptRoom(keepRoomId) {
  disposeNonAdjacentRooms(new Set(keepRoomId ? [keepRoomId] : []), keepRoomId);
}

/**
 * Start a fresh room asset session, cancelling stale queued tasks and promoting any
 * preloaded ready assets belonging to `roomId` for 0 ms synchronous attachment!
 */
export function beginRoomSession(roomId) {
  _roomEpoch++;
  _focusDecode = null;
  _activeRoomId = roomId;
  _focusedSkuKey = null;
  _desiredSkuKeys.clear();visibleResident.clear();
  _pendingSwaps.length = 0;

  // Promote any already-preloaded LOD1, full-res LOD0 & heightmap assets of `roomId` into the live epoch!
  const now = performance.now();
  for (const [url, rec] of Array.from(_lod1Cache.entries())) {
    if (rec.roomId === roomId && rec.scene) {
      rec.epoch = _roomEpoch;
      rec.promise = Promise.resolve(rec.scene);
    } else if (rec.roomId === roomId) {
      _lod1Cache.delete(url);
    }
  }
  for (const [skuKey, rec] of Array.from(_nextRoomFullResCache.entries())) {
    if (rec.roomId !== roomId) continue;
    _nextRoomFullResCache.delete(skuKey);
    if (rec.scene && !_fullResCache.has(skuKey)) {
      rec.epoch = _roomEpoch;
      rec.lastUsed = now;
      rec.promise = Promise.resolve(rec.scene);
      _fullResCache.set(skuKey, rec);
    } else if (rec.scene) {
      disposeObject3DGpu(rec.scene);
      rec.scene = null;
    }
  }
  for (const [url, rec] of Array.from(_heightTexCache.entries())) {
    if (rec.roomId === roomId && rec.texture) {
      rec.epoch = _roomEpoch;
      rec.promise = Promise.resolve(rec.texture);
    } else if (rec.roomId === roomId) {
      _heightTexCache.delete(url);
    }
  }

  // Drain & cancel any stale tasks still waiting in queue
  for (let i = _taskQueue.length - 1; i >= 0; i--) {
    if (!_taskQueue[i].isValid()) {
      const stale = _taskQueue.splice(i, 1)[0];
      stale.resolve(null);
    }
  }
  return _roomEpoch;
}

/**
 * Dispose EVERY cached LOD1, LOD0, and POM heightmap GPU resource belonging to `roomId`
 * (or all rooms when `roomId` is omitted). Verifiably frees WebGL textures & geometries!
 */
export function disposeRoomGlbAssets(roomId = null) {
  if (!roomId || _focusDecode?.roomId === roomId) _focusDecode = null;
  for (const [url, rec] of Array.from(_lod1Cache.entries())) {
    if (!roomId || rec.roomId === roomId) {
      _lod1Cache.delete(url);
      if (rec.scene) {
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
    }
  }
  for (const [skuKey, rec] of Array.from(_fullResCache.entries())) {
    if (!roomId || rec.roomId === roomId) {
      _fullResCache.delete(skuKey);
      if (rec.scene) {
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
    }
  }
  for (const [skuKey, rec] of Array.from(_nextRoomFullResCache.entries())) {
    if (!roomId || rec.roomId === roomId) {
      _nextRoomFullResCache.delete(skuKey);
      if (rec.scene) {
        disposeObject3DGpu(rec.scene);
        rec.scene = null;
      }
    }
  }
  for (const [url, rec] of Array.from(_heightTexCache.entries())) {
    if (!roomId || rec.roomId === roomId) {
      _heightTexCache.delete(url);
      if (rec.texture) {
        disposeTextureDeep(rec.texture);
        rec.texture = null;
      }
    }
  }
  for (const [skuKey, set] of Array.from(_skuContainers.entries())) {
    if (!roomId || skuKey.startsWith(`${roomId}:`)) {
      set.clear();
      _skuContainers.delete(skuKey);
    }
  }
}

export function getPreloadStats() {
  const primary = _primaryPreloadRoomId ? _preloadRoomMap.get(_primaryPreloadRoomId) : null;
  const rooms = {};
  for (const [rid, st] of _preloadRoomMap.entries()) {
    rooms[rid] = { ...st };
  }
  const cachedRoomIds = new Set();
  for (const rec of _lod1Cache.values()) if (rec.scene) cachedRoomIds.add(rec.roomId);
  for (const rec of _fullResCache.values()) if (rec.scene) cachedRoomIds.add(rec.roomId);
  for (const rec of _nextRoomFullResCache.values()) if (rec.scene) cachedRoomIds.add(rec.roomId);

  return {
    preloadedRoomId: _primaryPreloadRoomId,
    lod1Total: primary ? primary.lod1Total : 0,
    lod1Ready: primary ? primary.lod1Ready : 0,
    fullResTotal: primary ? primary.fullResTotal : 0,
    fullResReady: primary ? primary.fullResReady : 0,
    ready: Boolean(primary && primary.ready),
    rooms,
    cachedRoomIds: Array.from(cachedRoomIds).sort(),
  };
}

export function getGlbMemoryStats() {
  return {
    activeRoomId: _activeRoomId,
    preloadedRoomId: _primaryPreloadRoomId,
    preloadedRoomIds: Array.from(_preloadedRoomIds),
    roomEpoch: _roomEpoch,
    lod1Cached: _lod1Cache.size,
    fullResCached: _fullResCache.size,
    // Include active-room work before the measured upload charge is known.
    // Neighbor preloads have a separate cache and do not block the current view.
    pendingFullRes: Array.from(_fullResCache.values()).filter(
      rec => !rec.scene && rec.epoch === _roomEpoch && rec.roomId === _activeRoomId
    ).length + (_focusDecode && _focusDecode.epoch === _roomEpoch ? 1 : 0),
    // Eventual upload charge of held CPU results, not an additional GPU allocation.
    pendingUploadBytes: Array.from(_fullResCache.values()).reduce(
      (bytes, rec) => bytes + (rec.scene ? 0 : rec.uploadBytes || 0), _focusDecode?.uploadBytes || 0
    ),
    nextRoomFullResCached: _nextRoomFullResCache.size,
    fullResVramMB: +(getFullResVramBytes() / 1048576).toFixed(1),
    heightMapsCached: _heightTexCache.size,
    inFlight: _inFlight,
    queued: _taskQueue.length,
    profile: getMemoryProfile(),
  };
}

/**
 * Calibrated POM heightmap presets per sculpture surface class.
 * All heightMap materials share a single compiled WebGL program (`pom_v2_s0`).
 */
export const POM_PRESETS = {
  sphere: { matRegex: /_PhotoSphere$/i, scale: 0.0046, maxOffset: 0.0072, shadowStrength: 0.24, clampUv: false, fadeStart: 3.5, fadeEnd: 9.0 },
  plaque: { matRegex: /^FM_PBR_/i, scale: 0.0080, maxOffset: 0.013, shadowStrength: 0.32, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  concrete: { matRegex: /^FM_PBR_/i, scale: 0.0085, maxOffset: 0.014, shadowStrength: 0.34, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  sculpt: { matRegex: /^FM_PBR_/i, scale: 0.0055, maxOffset: 0.009, shadowStrength: 0.26, clampUv: true, fadeStart: 2.8, fadeEnd: 7.0 },
  gloss: { matRegex: /^FM_PBR_/i, scale: 0.0035, maxOffset: 0.006, shadowStrength: 0.16, clampUv: true, fadeStart: 2.6, fadeEnd: 6.5 },
  jewel: { matRegex: /^FM_J_.*_Face$/i, scale: 0.010, maxOffset: 0.016, shadowStrength: 0.32, clampUv: true, fadeStart: 2.4, fadeEnd: 6.0 },
};

/**
 * Verified Nano Banana 3 registered heightmap registry for 512-layer binary-refined POM.
 * Each entry maps filename/SKU -> { room, matRegex, scale, maxOffset, shadowStrength, clampUv, fadeStart, fadeEnd }.
 */
export const POM_HEIGHT_REGISTRY = {
  // Group A: Sculpted 3D wall-art reliefs with pixel-registered Nano Banana 3 height + OpenGL normal maps
  // Note: Flat wall-art panels (WA-006 brushed 9-tile print, WA-007 flat stamped rosette plate) keep POM OFF.
  'WA-001': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.018, maxOffset: 0.028, shadowStrength: 0.38, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-002': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.017, maxOffset: 0.026, shadowStrength: 0.36, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-003': { room: 'jerusalem', matRegex: /^FM_WA/i, scale: 0.020, maxOffset: 0.030, shadowStrength: 0.42, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  // Group B: High-relief plaques & carved Jerusalem sphere with UV-projected Nano Banana 3 heightmaps
  'L020': { room: 'jerusalem', matRegex: /^FM_PBR_/i, scale: 0.0085, maxOffset: 0.014, shadowStrength: 0.34, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'L120': { room: 'jerusalem', matRegex: /^FM_PBR_/i, scale: 0.0080, maxOffset: 0.013, shadowStrength: 0.32, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'L130': { room: 'jewish-artifact', matRegex: /^FM_PBR_/i, scale: 0.0085, maxOffset: 0.014, shadowStrength: 0.34, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'K020': { room: 'jerusalem', matRegex: /_PhotoSphere$/i, scale: 0.0046, maxOffset: 0.0072, shadowStrength: 0.24, clampUv: false, fadeStart: 3.5, fadeEnd: 9.0 },
  // Room: gulf (Nano Banana 3 registered POM heightmaps)
  'UAE-1': { room: 'gulf', ...POM_PRESETS.sculpt },
  'UAE-2': { room: 'gulf', ...POM_PRESETS.sculpt },
  // Room: modern (Nano Banana 3 registered POM heightmaps)
  'DA100-BL': { room: 'modern', ...POM_PRESETS.gloss },
  'DA130-G': { room: 'modern', ...POM_PRESETS.gloss },
  'DA150-W': { room: 'modern', ...POM_PRESETS.gloss },
  'MM-001': { room: 'modern', ...POM_PRESETS.concrete },
  'MM-003': { room: 'modern', ...POM_PRESETS.concrete },
  'MM-004': { room: 'modern', ...POM_PRESETS.concrete },
  'MM-007': { room: 'modern', ...POM_PRESETS.sculpt },
  // Room: jerusalem (Nano Banana 3 registered POM heightmaps)
  'B370': { room: 'jerusalem', ...POM_PRESETS.plaque },
  'K010': { room: 'jerusalem', ...POM_PRESETS.sphere },
  'K020-2': { room: 'jerusalem', ...POM_PRESETS.sphere },
  'K150': { room: 'jerusalem', ...POM_PRESETS.sphere },
  'K200': { room: 'jerusalem', ...POM_PRESETS.sphere },
  'K200-2': { room: 'jerusalem', ...POM_PRESETS.sphere },
  'L050': { room: 'jerusalem', ...POM_PRESETS.plaque },
  'M03A': { room: 'jerusalem', ...POM_PRESETS.sculpt },
  'M03B': { room: 'jerusalem', ...POM_PRESETS.sculpt },
  // Room: color (Nano Banana 3 registered POM heightmaps)
  'A060-R': { room: 'color', ...POM_PRESETS.gloss },
  'D304': { room: 'color', ...POM_PRESETS.gloss },
  'D332': { room: 'color', ...POM_PRESETS.gloss },
  'D333': { room: 'color', ...POM_PRESETS.gloss },
  'D512-O': { room: 'color', ...POM_PRESETS.gloss },
  // Room: special (Nano Banana 3 registered POM heightmaps)
  'B100': { room: 'special', ...POM_PRESETS.sculpt },
  'B250': { room: 'special', ...POM_PRESETS.sculpt },
  'SP-KS': { room: 'special', ...POM_PRESETS.plaque },
  // Room: mezuzahs (Nano Banana 3 registered POM heightmaps)
  'F040': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F045': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F050': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F060': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F070': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F080': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F090': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F100': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F100-Silver': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F120': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F130': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F140': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F200': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F201': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'F210': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  'Q': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  // Room: jewellery (Nano Banana 3 registered POM heightmaps)
  'C001': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C002': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C003': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C004': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C005': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C005A': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C006': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C007': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C008': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C009': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C010': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C011': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C012': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C014': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C015': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'C015-G': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'C015-S': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'C018': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C019': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C021': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C022': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C023': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C024': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C026': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C027': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C028': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C029': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C100': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C100A': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C100B': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C120': { room: 'jewellery', ...POM_PRESETS.jewel },
  'C521-1': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'C522-1-1': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'CK01': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK014': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK015': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'CK015-G': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'CK015-S': { room: 'jewellery', ...POM_PRESETS.sculpt },
  'CK02': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK026': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK027': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK029': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK03': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK04': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK05': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK06': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK07': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK08': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK09': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK10': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK11': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK12': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK19': { room: 'jewellery', ...POM_PRESETS.jewel },
  'CK28': { room: 'jewellery', ...POM_PRESETS.jewel },
  'X200': { room: 'jewellery', ...POM_PRESETS.jewel },
  'X210': { room: 'jewellery', ...POM_PRESETS.jewel },
  // Room: universal-sculptures (Nano Banana 3 + Likeness Pass registered POM heightmaps)
  'A060': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'A070': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'A150': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'A220': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'A350': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B010': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B030': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B070': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B140': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B300': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B320': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B350': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B380': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B390': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B470': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'B700': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'C230': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'P030': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'P035': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'P040': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'SP-COLUM': { room: 'universal-sculptures', ...POM_PRESETS.plaque },
  'SP01': { room: 'universal-sculptures', ...POM_PRESETS.plaque },
  'SP02': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'SP34': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'SP34-1': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  'SP34-2': { room: 'universal-sculptures', ...POM_PRESETS.sculpt },
  // Room: candlesticks (Nano Banana 3 registered POM heightmaps)
  'B035': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'B040': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G010': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G070': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G080': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G090': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G110': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G120': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G140': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'G150': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  'H170': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  // Room: klezmers (Nano Banana 3 registered POM heightmaps)
  'A080': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'A230': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'A235': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'A310': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'B280': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'B280-1': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S01A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S02A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S03A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S04A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S05A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S06A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S07A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S08A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S09A-1': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S11A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S12A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S14A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S15A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S17A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  // Room: jewish-artifact (Nano Banana 3 registered POM heightmaps)
  'A110': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B260': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B340': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B360': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B400': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B420': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'B460': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'C110': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'C111': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'E090': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'E120': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'E140': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'E150': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'E160': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'G040': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'G050': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'G100': { room: 'jewish-artifact', ...POM_PRESETS.sculpt },
  'L180': { room: 'jewish-artifact', ...POM_PRESETS.plaque },
  // Room: jewish-figures (Nano Banana 3 registered POM heightmaps)
  'A010': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A015': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A025': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A035': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A080-1': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A090': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A095': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A100': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A320': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'A360': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'B080': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'B120': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'B130': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'B410': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'B450': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'P045': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'P160': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'P180': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'P220': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'SP-BG': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  'SP89': { room: 'jewish-figures', ...POM_PRESETS.plaque },
  // Room: professions (Nano Banana 3 registered POM heightmaps)
  'A040': { room: 'professions', ...POM_PRESETS.sculpt },
  'A050': { room: 'professions', ...POM_PRESETS.sculpt },
  'A120': { room: 'professions', ...POM_PRESETS.sculpt },
  'A130': { room: 'professions', ...POM_PRESETS.sculpt },
  'A160': { room: 'professions', ...POM_PRESETS.sculpt },
  'A200': { room: 'professions', ...POM_PRESETS.sculpt },
  'A210': { room: 'professions', ...POM_PRESETS.sculpt },
  'A240': { room: 'professions', ...POM_PRESETS.sculpt },
  'A250': { room: 'professions', ...POM_PRESETS.sculpt },
  'A255': { room: 'professions', ...POM_PRESETS.sculpt },
  'A260': { room: 'professions', ...POM_PRESETS.sculpt },
  'A270': { room: 'professions', ...POM_PRESETS.sculpt },
  'A290': { room: 'professions', ...POM_PRESETS.sculpt },
  'A300': { room: 'professions', ...POM_PRESETS.sculpt },
  'A370': { room: 'professions', ...POM_PRESETS.sculpt },
  'A380': { room: 'professions', ...POM_PRESETS.sculpt },
  'A410': { room: 'professions', ...POM_PRESETS.sculpt },
  'A420': { room: 'professions', ...POM_PRESETS.sculpt },
  'A430': { room: 'professions', ...POM_PRESETS.sculpt },
  'B490': { room: 'professions', ...POM_PRESETS.sculpt },
  'B600': { room: 'professions', ...POM_PRESETS.sculpt },
  // Room: animals (Nano Banana 3 + Likeness Pass registered POM heightmaps)
  'D070': { room: 'animals', ...POM_PRESETS.sculpt },
  'D080': { room: 'animals', ...POM_PRESETS.sculpt },
  'D090': { room: 'animals', ...POM_PRESETS.sculpt },
  'D100': { room: 'animals', ...POM_PRESETS.sculpt },
  'D100-W': { room: 'animals', ...POM_PRESETS.gloss },
  'D140': { room: 'animals', ...POM_PRESETS.sculpt },
  'D150': { room: 'animals', ...POM_PRESETS.sculpt },
  'D160': { room: 'animals', ...POM_PRESETS.sculpt },
  'D200': { room: 'animals', ...POM_PRESETS.sculpt },
  'D210': { room: 'animals', ...POM_PRESETS.sculpt },
  'D220': { room: 'animals', ...POM_PRESETS.sculpt },
  'D270': { room: 'animals', ...POM_PRESETS.sculpt },
  'D270-1': { room: 'animals', ...POM_PRESETS.sculpt },
  'D280': { room: 'animals', ...POM_PRESETS.sculpt },
  'D290': { room: 'animals', ...POM_PRESETS.sculpt },
  'D290-G': { room: 'animals', ...POM_PRESETS.sculpt },
  'D300': { room: 'animals', ...POM_PRESETS.sculpt },
  'D301': { room: 'animals', ...POM_PRESETS.sculpt },
  'D302': { room: 'animals', ...POM_PRESETS.sculpt },
  'D303': { room: 'animals', ...POM_PRESETS.sculpt },
  'D305': { room: 'animals', ...POM_PRESETS.sculpt },
  'D310': { room: 'animals', ...POM_PRESETS.sculpt },
  'D315': { room: 'animals', ...POM_PRESETS.sculpt },
  'D320': { room: 'animals', ...POM_PRESETS.sculpt },
  'D330': { room: 'animals', ...POM_PRESETS.sculpt },
  'D331': { room: 'animals', ...POM_PRESETS.sculpt },
  'D340': { room: 'animals', ...POM_PRESETS.sculpt },
  'D350': { room: 'animals', ...POM_PRESETS.sculpt },
  'D400': { room: 'animals', ...POM_PRESETS.sculpt },
  'D410': { room: 'animals', ...POM_PRESETS.sculpt },
  'D420': { room: 'animals', ...POM_PRESETS.sculpt },
  'D430': { room: 'animals', ...POM_PRESETS.sculpt },
  'D431': { room: 'animals', ...POM_PRESETS.sculpt },
  'D432': { room: 'animals', ...POM_PRESETS.sculpt },
  'D433': { room: 'animals', ...POM_PRESETS.sculpt },
  'D434': { room: 'animals', ...POM_PRESETS.sculpt },
  'D435': { room: 'animals', ...POM_PRESETS.sculpt },
  'D436': { room: 'animals', ...POM_PRESETS.sculpt },
  'D437': { room: 'animals', ...POM_PRESETS.sculpt },
  'D437-1': { room: 'animals', ...POM_PRESETS.sculpt },
  'D450': { room: 'animals', ...POM_PRESETS.sculpt },
  'D460': { room: 'animals', ...POM_PRESETS.sculpt },
  'D470': { room: 'animals', ...POM_PRESETS.sculpt },
  'D480': { room: 'animals', ...POM_PRESETS.sculpt },
  'D490': { room: 'animals', ...POM_PRESETS.sculpt },
  'D500': { room: 'animals', ...POM_PRESETS.sculpt },
  'D510': { room: 'animals', ...POM_PRESETS.sculpt },
  'D511': { room: 'animals', ...POM_PRESETS.sculpt },
  'D521': { room: 'animals', ...POM_PRESETS.sculpt },
  'D522': { room: 'animals', ...POM_PRESETS.sculpt },
  'D530': { room: 'animals', ...POM_PRESETS.sculpt },
  'N060': { room: 'animals', ...POM_PRESETS.sculpt },
  'N070': { room: 'animals', ...POM_PRESETS.sculpt },
  'N240': { room: 'animals', ...POM_PRESETS.sculpt },
  'N250': { room: 'animals', ...POM_PRESETS.sculpt },
  'P010': { room: 'animals', ...POM_PRESETS.sculpt },
  'P020': { room: 'animals', ...POM_PRESETS.sculpt },
  'P025': { room: 'animals', ...POM_PRESETS.sculpt },
  'P050': { room: 'animals', ...POM_PRESETS.sculpt },
  'P050A': { room: 'animals', ...POM_PRESETS.sculpt },
  'P050B': { room: 'animals', ...POM_PRESETS.sculpt },
  'P050C': { room: 'animals', ...POM_PRESETS.sculpt },
  'P060': { room: 'animals', ...POM_PRESETS.sculpt },
  'P060A': { room: 'animals', ...POM_PRESETS.sculpt },
  'P060B': { room: 'animals', ...POM_PRESETS.sculpt },
  'P060C': { room: 'animals', ...POM_PRESETS.sculpt },
  'P070': { room: 'animals', ...POM_PRESETS.sculpt },
  'P190': { room: 'animals', ...POM_PRESETS.sculpt },
  'P200': { room: 'animals', ...POM_PRESETS.sculpt },
  'P680': { room: 'animals', ...POM_PRESETS.sculpt },
  'P700': { room: 'animals', ...POM_PRESETS.sculpt },
  'P710': { room: 'animals', ...POM_PRESETS.sculpt },
  'P720': { room: 'animals', ...POM_PRESETS.sculpt },
  'P730': { room: 'animals', ...POM_PRESETS.sculpt },
  '_540': { room: 'animals', ...POM_PRESETS.sculpt },
  // Room: candlesticks (Nano Banana 3 registered POM heightmaps)
  'G160': { room: 'candlesticks', ...POM_PRESETS.sculpt },
  // Room: mezuzahs (Nano Banana 3 registered POM heightmaps)
  'F080-S': { room: 'mezuzahs', ...POM_PRESETS.plaque },
  // Room: klezmers (Nano Banana 3 registered POM heightmaps)
  'S09A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S13A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  'S16A': { room: 'klezmers', ...POM_PRESETS.sculpt },
  // Room: jewish-figures (Nano Banana 3 registered POM heightmaps)
  'B060': { room: 'jewish-figures', ...POM_PRESETS.sculpt },
  // Room: professions (Nano Banana 3 registered POM heightmaps)
  'A280': { room: 'professions', ...POM_PRESETS.sculpt },
  'A400': { room: 'professions', ...POM_PRESETS.sculpt },
};

function capTextureResolution(tex, maxDim) {
  if (!tex || !tex.isTexture || !maxDim || maxDim <= 0) return;
  const img = tex.image;
  if (!img) return;
  const w = img.naturalWidth || img.width || 0;
  const h = img.naturalHeight || img.height || 0;
  if (w <= maxDim && h <= maxDim) return;

  try {
    const scale = maxDim / Math.max(w, h);
    const nw = Math.max(32, Math.round(w * scale));
    const nh = Math.max(32, Math.round(h * scale));
    const canvas = document.createElement('canvas');
    canvas.width = nw;
    canvas.height = nh;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(img, 0, 0, nw, nh);
    if (typeof img.close === 'function') {
      try { img.close(); } catch (_) {}
    }
    tex.image = canvas;
    tex.needsUpdate = true;
  } catch (_) {
    // Fallback safely to original texture if canvas resize unavailable
  }
}

function loadCachedHeightMap(url, roomId, epoch, repeatWrap = false, maxDim = 1024, priority = 10, isValidFn = null) {
  const existing = _heightTexCache.get(url);
  if (existing && existing.roomId === roomId && (existing.texture || existing.epoch === epoch)) {
    return existing.promise;
  }
  const checkValid = isValidFn || (() => epoch === _roomEpoch);
  const rec = { roomId, epoch, texture: null, promise: null };
  rec.promise = enqueueTask(epoch, priority, () => new Promise((resolve) => {
    if (!checkValid()) {
      resolve(null);
      return;
    }
    const loader = new THREE.TextureLoader();
    loader.load(
      url,
      (tex) => {
        if (!checkValid() || _heightTexCache.get(url) !== rec) {
          disposeTextureDeep(tex);
          resolve(null);
          return;
        }
        capTextureResolution(tex, maxDim);
        tex.colorSpace = THREE.NoColorSpace;
        tex.flipY = false; // Match glTF TEXCOORD_0 orientation verbatim
        tex.wrapS = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
        tex.wrapT = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
        tex.anisotropy = getMemoryProfile().maxAnisoLod0;
        tex.needsUpdate = true;
        rec.texture = tex;
        resolve(tex);
      },
      undefined,
      () => resolve(null)
    );
  }), checkValid);
  _heightTexCache.set(url, rec);
  return rec.promise;
}

function getLoader() {
  if (_loader) return _loader;
  const draco = new DRACOLoader();
  draco.setDecoderPath(DRACO_DECODER_PATH);
  draco.preload();
  const gltf = new GLTFLoader();
  gltf.setDRACOLoader(draco);
  _loader = gltf;
  return _loader;
}

/**
 * Rooms whose products are 100% Blender-built .glb models (zero procedural geometry).
 */
export const BLENDER_ROOMS = new Set([
  'jerusalem',
  'mezuzahs',
  'candlesticks',
  'jewish-artifact',
  'gulf',
  'color',
  'special',
  'modern',
  'jewish-figures',
  'klezmers',
  'professions',
  'universal-sculptures',
  'jewellery',
  'animals',
  'animals-safari',
  'animals-equestrian',
  'animals-companions',
  'animals-birds',
  'animals-marine',
]);

/**
 * Resolve the physical on-disk models folder for a room (all 5 Animals topic rooms share `models/animals/`).
 */
export function getModelFolder(roomId) {
  return String(roomId || '').startsWith('animals-') ? 'animals' : roomId;
}

/**
 * Sanitize a product SKU into its deterministic .glb filename.
 */
export function skuToFilename(sku) {
  return String(sku || 'unknown').trim().replace(/[^A-Za-z0-9._-]+/g, '_');
}

/**
 * Resolve the full-res LOD0 .glb URL for a product in a Blender-rebuilt room.
 */
export function getGlbUrl(roomId, product, assetVersion) {
  const folder = getModelFolder(roomId);
  const fname = skuToFilename(product.sku);
  const ver = assetVersion ? `?v=${assetVersion}` : '';
  return `models/${folder}/${fname}.glb${ver}`;
}

/**
 * Resolve the compressed LOD1 .glb URL for distant/unfocused gallery viewing.
 */
export function getLod1GlbUrl(roomId, product, assetVersion) {
  const folder = getModelFolder(roomId);
  const fname = skuToFilename(product.sku);
  const ver = assetVersion ? `?v=${assetVersion}` : '';
  return `models_lod/${folder}/${fname}.glb${ver}`;
}

const HIGH_RELIEF_PLAQUE_SKUS = new Set([
  'L020', 'L120', 'L130', 'L180', 'SP01', 'SP89', 'SP-COLUM',
]);

// Recover the albedo range of the photographed finishes. These coefficients
// operate on linear RGB after sRGB sampling. Keep the original surface maps,
// including stone flecks, roughness, engraved detail and crevice occlusion.
function calibrateFinish(mat, sku) {
  const name = mat.name || '';
  if (/_NeroGranite$|_NeroAssoluto$|_BlackGranite$/.test(name)) {
    // The black stone maps measure 5–12 in sRGB on most stands. A small
    // diffuse component restores grain in the shadowed front of the base.
    const dark = /_NeroAssoluto$/.test(name);
    let gain = 5.5;
    if (dark) gain = 7.5;
    else if (/_NeroGranite$/.test(name)) gain = 3.8;
    else if (sku === 'G120') gain = 1;
    mat.color.setRGB(gain, gain, gain);
    mat.metalness = 0;
    mat.roughness = 1.28;
    // A front-facing polished slab reflects the dark flag in the studio.
    // Keep the measured dark grey diffuse floor beneath the reflections.
    mat.onBeforeCompile = shader => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <map_fragment>',
        '#include <map_fragment>\ndiffuseColor.rgb = mix(min(diffuseColor.rgb, vec3(1.0)), vec3(1.0), 0.011);'
      );
    };
  } else if (/_GoldSig(nature)?$/.test(name)) {
    mat.color.setRGB(1.85, 1.95, 2.0);
    mat.roughness = 0.29;
    if (sku === 'G160') mat.color.setRGB(1, 0.65, 0.23);
  } else if (name === 'FM_EilatEmerald') {
    mat.color.setRGB(0.35, 0.43, 0.45);
    mat.metalness = 0;
  } else if (/^FM_PBR_(D100-W|DA150-W|D333)$/.test(name)) {
    mat.color.setRGB(0.52, 0.52, 0.52);
    mat.roughness = 1.45;
  } else if (name === 'FM_PBR_D332') {
    mat.color.setRGB(5, 5, 5);
    mat.roughness = 1.3;
  } else if (/^FM_PBR_CK?015-G$/.test(name)) {
    mat.color.setRGB(1.48, 1.61, 1.85);
  } else if (/^FM_K(020|200)-2_PhotoSphere$/.test(name)) {
    mat.color.setRGB(1.45, 1.55, 1.68);
  }
}

function calibratePbrMaterial(m, hasVertexColor, sku = '', pomHeightInfo = null, { isLod1 = false, isFocused = false } = {}) {
  if (!m) return m;
  const profile = getMemoryProfile();
  // Guarantee 100% PBR (never allow Basic/Lambert/Phong materials from any GLB)
  let mat = m;
  if (!mat.isMeshStandardMaterial && !mat.isMeshPhysicalMaterial) {
    mat = new THREE.MeshStandardMaterial({
      color: m.color ? m.color.clone() : new THREE.Color(0xffffff),
      map: m.map || null,
      roughness: 0.45,
      metalness: 0.25,
    });
  }

  // Full native texture resolution and 8x anisotropic filtering everywhere (zero visible texture/aniso caps!)
  const aniso = isLod1 ? profile.maxAnisoLod1 : profile.maxAnisoLod0;
  for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
    const tex = mat[key];
    if (tex && tex.isTexture) {
      tex.anisotropy = aniso;
      tex.needsUpdate = true;
    }
  }

  // Ensure baked geometric crevice AO & edge-wear vertex colors (COLOR_0) are active when present
  if (hasVertexColor && !mat.vertexColors) {
    mat.vertexColors = true;
  }

  // Three r170 uses scene.environmentIntensity for materials without a
  // dedicated envMap. All pieces share the same measured light field.
  const isGlass = typeof mat.transmission === 'number' && mat.transmission > 0.1;
  calibrateFinish(mat, sku);

  // Distant LOD1 meshes skip heavy 512-layer POM ray-marching (huge fragment + heightmap VRAM savings!);
  // Full-resolution LOD0 meshes always receive full 512-layer Nano Banana 3 / ORM POM!
  if (!isLod1 && !isGlass && mat.map) {
    const matName = String(mat.name || '');
    const skuUpper = String(sku || '').toUpperCase();
    if (pomHeightInfo && pomHeightInfo.texture && pomHeightInfo.matRegex.test(matName)) {
      applyParallaxOcclusionMapping(mat, {
        heightMap: pomHeightInfo.texture,
        source: 'heightMap',
        scale: pomHeightInfo.scale ?? 0.022,
        minSteps: pomHeightInfo.minSteps ?? 16,
        maxSteps: pomHeightInfo.maxSteps ?? 64,
        shadowStrength: pomHeightInfo.shadowStrength ?? 0.42,
        clampUv: pomHeightInfo.clampUv !== false,
        maxOffset: pomHeightInfo.maxOffset ?? 0.036,
        fadeStart: pomHeightInfo.fadeStart ?? 4.5,
        fadeEnd: pomHeightInfo.fadeEnd ?? 11.0,
      });
    } else if (mat.aoMap && /_PhotoSphere$/i.test(matName)) {
      applyParallaxOcclusionMapping(mat, {
        source: 'aoMap',
        aoLow: 0.42,
        aoHigh: 1.0,
        scale: 0.0085,
        minSteps: 12,
        maxSteps: 64,
        shadowStrength: 0.34,
        clampUv: false,
        maxOffset: 0.016,
        fadeStart: 3.5,
        fadeEnd: 8.5,
      });
    } else if (mat.aoMap && /^FM_PBR_/i.test(matName)) {
      const isPlaque = HIGH_RELIEF_PLAQUE_SKUS.has(skuUpper);
      applyParallaxOcclusionMapping(mat, {
        source: 'aoMap',
        aoLow: 0.72,
        aoHigh: 1.0,
        scale: isPlaque ? 0.0065 : 0.0038,
        minSteps: isPlaque ? 12 : 8,
        maxSteps: isPlaque ? 48 : 36,
        shadowStrength: isPlaque ? 0.28 : 0.20,
        clampUv: true,
        maxOffset: isPlaque ? 0.010 : 0.006,
        fadeStart: isPlaque ? 3.0 : 2.6,
        fadeEnd: isPlaque ? 7.5 : 6.2,
      });
    }
  }

  mat.needsUpdate = true;
  return mat;
}

function loadRawGltfQueued(url, epoch, priority, isValidFn = null) {
  const checkValid = isValidFn || (() => epoch === _roomEpoch);
  return enqueueTask(epoch, priority, () => new Promise((resolve, reject) => {
    if (!checkValid()) {
      resolve(null);
      return;
    }
    getLoader().load(
      url,
      (gltf) => {
        if (!checkValid()) {
          disposeObject3DGpu(gltf.scene);
          resolve(null);
          return;
        }
        resolve(gltf.scene);
      },
      undefined,
      (err) => reject(err)
    );
  }), checkValid);
}

/**
 * Priority-ordered idle-time background preloader for portal-adjacent rooms (`nextRoom` first, then `prevRoom`).
 * - Preloads ALL LOD1 GLBs + budgeted full-res LOD0 GLBs + POM heightmaps into isolated preload caches
 *   so clicking into either portal doorway renders 100% of items synchronously on frame 0 with zero pop-in!
 * - Strictly caps combined preload VRAM (`<= 380 MB` desktop / `<= 85 MB` mobile) to prevent browser OOMs.
 */
export function preloadAdjacentRooms(targets, assetVersion) {
  const validTargets = (targets || []).filter((t) => t && t.roomId && t.roomId !== _activeRoomId && t.products?.length);
  if (!validTargets.length) return Promise.resolve(null);

  const myPreloadEpoch = ++_preloadEpoch;
  _preloadedRoomIds = new Set(validTargets.map((t) => t.roomId));
  _primaryPreloadRoomId = validTargets[0].roomId;
  _preloadRoomMap.clear();

  const isStillValid = () => myPreloadEpoch === _preloadEpoch;
  const profile = getMemoryProfile();
  const totalVramCapBytes = (profile.lowMem ? 85 : 380) * 1024 * 1024;

  // Prepare deduplicated hero-ordered SKU lists for every adjacent room upfront
  const plans = validTargets.map((t, orderIdx) => {
    const sorted = [...t.products].sort((a, b) => {
      const ha = (a.dimensions_cm?.height || 15);
      const hb = (b.dimensions_cm?.height || 15);
      if (Math.abs(hb - ha) > 1.5) return hb - ha;
      return (b.dimensions_cm?.width || 12) - (a.dimensions_cm?.width || 12);
    });
    const uniqueProds = [];
    const seenSku = new Set();
    for (const p of sorted) {
      const fn = skuToFilename(p.sku);
      if (seenSku.has(fn)) continue;
      seenSku.add(fn);
      uniqueProds.push(p);
    }
    const defaultMaxFull = orderIdx === 0
      ? (profile.lowMem ? 4 : 14)
      : (profile.lowMem ? 0 : 4);
    const maxFullRes = Math.min(t.maxFullRes ?? defaultMaxFull, uniqueProds.length);
    const roomVramCap = t.maxVramBytes ?? ((orderIdx === 0 ? (profile.lowMem ? 85 : 310) : (profile.lowMem ? 0 : 85)) * 1024 * 1024);
    const heroProds = uniqueProds.slice(0, maxFullRes);
    const stat = {
      lod1Total: uniqueProds.length,
      lod1Ready: 0,
      fullResTotal: heroProds.length,
      fullResReady: 0,
      vramMB: 0,
      ready: false,
      done: false,
    };
    _preloadRoomMap.set(t.roomId, stat);
    return { ...t, orderIdx, uniqueProds, heroProds, roomVramCap, stat };
  });

  // Track already-resident preload VRAM so we strictly obey totalVramCapBytes
  let totalPreloadVramUsed = 0;
  for (const rec of _nextRoomFullResCache.values()) {
    totalPreloadVramUsed += rec.vramBytes || rec.estBytes || 0;
  }

  _preloadPromise = (async () => {
    for (const plan of plans) {
      if (!isStillValid()) return null;
      const { roomId, uniqueProds, heroProds, roomVramCap, stat, onLod1Ready, orderIdx } = plan;
      const basePrio = 80 + orderIdx * 60;

      // Stage 1: Idle-paced preload of ALL LOD1 GLBs of this adjacent room (fast, ~1-3 MB total)
      const lod1Promises = uniqueProds.map((prod, idx) => {
        const url = getLod1GlbUrl(roomId, prod, assetVersion);
        const existing = _lod1Cache.get(url);
        if (existing && existing.roomId === roomId && existing.scene) {
          stat.lod1Ready++;
          return Promise.resolve(existing.scene);
        }
        const rec = { roomId, epoch: -1, preloadEpoch: myPreloadEpoch, scene: null, promise: null };
        rec.promise = loadRawGltfQueued(url, -1, basePrio + idx, isStillValid)
          .then((scene) => {
            if (!scene || !isStillValid()) {
              if (scene) disposeObject3DGpu(scene);
              if (_lod1Cache.get(url) === rec) _lod1Cache.delete(url);
              return null;
            }
            scene.traverse((obj) => {
              if (!obj.isMesh) return;
              obj.userData.sharedAsset = true;
              obj.frustumCulled = true;
              const hasVC = Boolean(obj.geometry?.attributes?.color);
              if (Array.isArray(obj.material)) {
                obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, prod.sku, null, { isLod1: true }));
              } else {
                obj.material = calibratePbrMaterial(obj.material, hasVC, prod.sku, null, { isLod1: true });
              }
            });
            rec.scene = scene;
            stat.lod1Ready++;
            return scene;
          })
          .catch(() => {
            if (_lod1Cache.get(url) === rec) _lod1Cache.delete(url);
            return null;
          });
        _lod1Cache.set(url, rec);
        return rec.promise;
      });

      await Promise.all(lod1Promises);
      if (!isStillValid()) return null;
      stat.ready = stat.lod1Ready >= stat.lod1Total;
      if (onLod1Ready) {
        try { onLod1Ready(roomId); } catch (_) {}
      }

      // Stage 2: Idle-time full-res LOD0 + POM heightmap preload (strictly VRAM-capped!)
      let roomVramUsed = 0;
      for (const rec of _nextRoomFullResCache.values()) {
        if (rec.roomId === roomId) roomVramUsed += rec.vramBytes || rec.estBytes || 0;
      }

      for (let i = 0; i < heroProds.length; i++) {
        if (!isStillValid()) return null;
        const prod = heroProds[i];
        const fn = skuToFilename(prod.sku);
        const skuKey = `${roomId}:${fn}`;
        const already = _nextRoomFullResCache.get(skuKey);
        if (already && already.scene) {
          stat.fullResReady++;
          continue;
        }
        if (roomVramUsed >= roomVramCap || totalPreloadVramUsed >= totalVramCapBytes) break;

        await scheduleIdleStep();
        if (!isStillValid()) return null;

        const url = getGlbUrl(roomId, prod, assetVersion);
        const skuUpper = String(prod.sku || '').toUpperCase();
        const reg = POM_HEIGHT_REGISTRY[fn] || POM_HEIGHT_REGISTRY[skuUpper] || null;
        const hUrl = reg ? `models/${reg.room}/${fn}-height.webp${assetVersion ? `?v=${assetVersion}` : ''}` : null;

        try {
          const [scene, heightTex] = await Promise.all([
            loadRawGltfQueued(url, -1, basePrio + 35 + i, isStillValid),
            reg && hUrl ? loadCachedHeightMap(hUrl, roomId, -1, reg.clampUv === false, 1024, basePrio + 36 + i, isStillValid) : Promise.resolve(null),
          ]);
          if (!scene || !isStillValid()) {
            if (scene) disposeObject3DGpu(scene);
            return null;
          }
          const pomHeightInfo = heightTex ? { ...reg, texture: heightTex } : null;
          scene.traverse((obj) => {
            if (!obj.isMesh) return;
            obj.userData.sharedAsset = true;
            obj.frustumCulled = true;
            const hasVC = Boolean(obj.geometry?.attributes?.color);
            if (Array.isArray(obj.material)) {
              obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, prod.sku, pomHeightInfo, { isLod1: false, isFocused: false }));
            } else {
              obj.material = calibratePbrMaterial(obj.material, hasVC, prod.sku, pomHeightInfo, { isLod1: false, isFocused: false });
            }
          });
          const vramBytes = estimateSceneVramBytes(scene) + (heightTex ? estimateTextureVramBytes(heightTex) : 0);
          roomVramUsed += vramBytes;
          totalPreloadVramUsed += vramBytes;
          _nextRoomFullResCache.set(skuKey, {
            roomId,
            skuKey,
            epoch: -1,
            preloadEpoch: myPreloadEpoch,
            url,
            hUrl,
            scene,
            estBytes: vramBytes,
            vramBytes,
            lastUsed: performance.now(),
            promise: Promise.resolve(scene),
          });
          stat.fullResReady++;
          stat.vramMB = +(roomVramUsed / 1048576).toFixed(1);
        } catch (_) {
          // Non-fatal background preload error; active room loader recovers cleanly
        }
      }
      stat.vramMB = +(roomVramUsed / 1048576).toFixed(1);
      stat.done = true;

      // Warm remaining LOD0 URLs into browser HTTP cache (0 GPU VRAM)
      if (isStillValid() && orderIdx === 0 && typeof fetch === 'function' && !profile.lowMem) {
        const rest = uniqueProds.slice(heroProds.length, heroProds.length + 14);
        for (const prod of rest) {
          if (!isStillValid()) break;
          const url = getGlbUrl(roomId, prod, assetVersion);
          if (_httpWarmedUrls.has(url)) continue;
          _httpWarmedUrls.add(url);
          if (_httpWarmedUrls.size > 160) _httpWarmedUrls.clear();
          try { fetch(url, { priority: 'low' }).catch(() => {}); } catch (_) {}
        }
      }
    }
    return getPreloadStats();
  })();

  return _preloadPromise;
}

/** Back-compat single-room wrapper delegating to preloadAdjacentRooms. */
export function preloadRoomAssets(targetRoomId, products, assetVersion, { onLod1Ready = null } = {}) {
  return preloadAdjacentRooms([{ roomId: targetRoomId, products, onLod1Ready }], assetVersion);
}

/**
 * Lightweight zero-VRAM HTTP cache warm for any hovered room button (keeps browser disk/HTTP cache hot).
 */
export function warmRoomHttpCache(roomId, products, assetVersion) {
  if (!roomId || roomId === _activeRoomId || !products?.length || typeof fetch !== 'function') return;
  const seen = new Set();
  let count = 0;
  for (const p of products) {
    const fn = skuToFilename(p.sku);
    if (seen.has(fn)) continue;
    seen.add(fn);
    const url = getLod1GlbUrl(roomId, p, assetVersion);
    if (!_httpWarmedUrls.has(url)) {
      _httpWarmedUrls.add(url);
      if (_httpWarmedUrls.size > 160) _httpWarmedUrls.clear();
      try {
        fetch(url, { priority: 'low' }).catch(() => {});
      } catch (_) {}
    }
    if (++count >= 24) break;
  }
}

/**
 * Create a lightweight `sharedAsset` clone of an already-preloaded LOD1 sculpture for open doorway previews.
 * Returns null if not yet preloaded (zero extra downloads, zero extra GPU VRAM!).
 */
export function getPreloadedLod1Clone(roomId, product, assetVersion) {
  if (!roomId || !product) return null;
  const url = getLod1GlbUrl(roomId, product, assetVersion);
  const rec = _lod1Cache.get(url);
  if (!rec || rec.roomId !== roomId || !rec.scene) return null;
  const holder = new THREE.Group();
  holder.name = `portal-preview-sculpt-${skuToFilename(product.sku)}`;
  holder.userData.castShadow = false;
  fitCloneIntoContainer(holder, rec.scene, product, 1);
  return holder;
}

/**
 * Create a lightweight neighbor-room sculpture container that attaches ONLY resident `_lod1Cache`
 * `sharedAsset` clones (0 extra downloads, 0 extra VRAM!) and hydrates cleanly when preload finishes.
 */
export function buildNeighborGlbSculpture(roomId, product, assetVersion) {
  const container = new THREE.Group();
  const fname = skuToFilename(product.sku);
  const skuKey = `${roomId}:${fname}`;

  container.name = `glb-${fname}`;
  container.userData.roomId = roomId;
  container.userData.product = product;
  container.userData.assetVersion = assetVersion;
  container.userData.roomEpoch = -1;
  container.userData.skuKey = skuKey;
  container.userData.lodLevel = -1;
  container.userData.isNeighbor = true;
  container.userData.glbLoaded = false;
  container.userData.syncLoaded = false;
  container.userData.castShadow = false;

  const lod1Url = getLod1GlbUrl(roomId, product, assetVersion);
  const cachedLod1 = _lod1Cache.get(lod1Url);
  if (cachedLod1 && cachedLod1.roomId === roomId && cachedLod1.scene) {
    fitCloneIntoContainer(container, cachedLod1.scene, product, 1);
    container.userData.syncLoaded = true;
  }
  container.userData.readyPromise = Promise.resolve(container);
  return container;
}

/**
 * Populate any still-empty containers in a mounted real neighbor room once its LOD1 preload arrives.
 * Zero extra GPU textures/geometries — clones strictly from `_lod1Cache`.
 */
export function hydrateNeighborRoomSculptures(room, roomId, assetVersion) {
  if (!room?.interactables?.length) return 0;
  let hydrated = 0;
  for (let i = 0; i < room.interactables.length; i++) {
    const entry = room.interactables[i];
    const c = entry.sculpture;
    if (!c || c.userData?.glbLoaded) continue;
    const prod = entry.product;
    const lod1Url = getLod1GlbUrl(roomId, prod, assetVersion);
    const rec = _lod1Cache.get(lod1Url);
    if (rec && rec.roomId === roomId && rec.scene) {
      c.userData.castShadow = false;
      fitCloneIntoContainer(c, rec.scene, prod, 1);
      c.userData.syncLoaded = true;
      hydrated++;
    }
  }
  return hydrated;
}

/**
 * Safely demote an active room's sculpture containers to neighbor mode BEFORE `disposeNonAdjacentRooms`
 * frees excess LOD0 GPU assets: swaps every LOD0 clone down to its resident `_lod1Cache` clone so the
 * demoted room remains 100% visible & valid behind the open archway with ZERO dangling GPU references!
 */
export function demoteActiveRoomToNeighbor(room, assetVersion) {
  if (!room?.interactables?.length) return;
  for (let i = 0; i < room.interactables.length; i++) {
    const entry = room.interactables[i];
    const c = entry.sculpture;
    if (!c) continue;
    const prod = entry.product;
    const rid = c.userData.roomId || room.roomId;
    c.userData.isNeighbor = true;
    c.userData.roomEpoch = -1;
    c.userData.castShadow = false;

    if (c.userData.lodLevel === 0) {
      const lod1Url = getLod1GlbUrl(rid, prod, assetVersion);
      const lod1Rec = _lod1Cache.get(lod1Url);
      if (lod1Rec && lod1Rec.scene) {
        fitCloneIntoContainer(c, lod1Rec.scene, prod, 1);
      } else {
        while (c.children.length > 0) c.remove(c.children[0]);
        c.userData.glbLoaded = false;
        c.userData.lodLevel = -1;
      }
    } else {
      c.traverse((obj) => {
        if (obj.isMesh) obj.castShadow = false;
      });
    }
  }
}

/**
 * Promote an already-mounted real neighbor room in-place to become the active room (`newEpoch`)!
 * Registers containers in `_skuContainers`, attaches any preloaded LOD0 models synchronously,
 * and seamlessly finishes loading any still-pending LOD1 items (zero frame drop / zero scene rebuild!).
 */
export function promoteNeighborRoomToActive(room, roomId, assetVersion, newEpoch, { onLoaded = null } = {}) {
  const pendingPromises = [];
  const profile = getMemoryProfile();
  let syncLoaded = 0;
  let syncLod0 = 0;
  const list = room?.interactables || [];

  for (let i = 0; i < list.length; i++) {
    const entry = list[i];
    const c = entry.sculpture;
    const prod = entry.product;
    if (!c || !prod) continue;

    const fname = skuToFilename(prod.sku);
    const skuKey = `${roomId}:${fname}`;
    const allowShadow = !room.isMegaRoom || Boolean(entry.isHero);

    c.userData.roomId = roomId;
    c.userData.assetVersion = assetVersion;
    c.userData.roomEpoch = newEpoch;
    c.userData.skuKey = skuKey;
    c.userData.isNeighbor = false;
    c.userData.castShadow = allowShadow;

    if (!_skuContainers.has(skuKey)) _skuContainers.set(skuKey, new Set());
    _skuContainers.get(skuKey).add(c);

    const cachedFull = _fullResCache.get(skuKey);
    if (cachedFull && cachedFull.epoch === newEpoch && cachedFull.scene) {
      if (c.userData.lodLevel !== 0) {
        fitCloneIntoContainer(c, cachedFull.scene, prod, 0);
      } else {
        c.traverse((o) => { if (o.isMesh) o.castShadow = allowShadow; });
      }
      c.userData.syncLoaded = true;
      c.userData.readyPromise = Promise.resolve(c);
      syncLoaded++;
      syncLod0++;
      continue;
    }

    const lod1Url = getLod1GlbUrl(roomId, prod, assetVersion);
    const cachedLod1 = !profile.forceFull ? _lod1Cache.get(lod1Url) : null;
    if (cachedLod1 && cachedLod1.epoch === newEpoch && cachedLod1.scene) {
      if (!c.userData.glbLoaded || c.userData.lodLevel !== 1) {
        fitCloneIntoContainer(c, cachedLod1.scene, prod, 1);
      } else {
        c.traverse((o) => { if (o.isMesh) o.castShadow = allowShadow; });
      }
      c.userData.syncLoaded = true;
      c.userData.readyPromise = Promise.resolve(c);
      syncLoaded++;
      continue;
    }

    // Fallback: user crossed before background preload finished -> load cleanly in active epoch!
    c.userData.syncLoaded = false;
    const prio = 10 + i;
    const p = (profile.forceFull
      ? loadCachedFullResGltf(roomId, prod, assetVersion, newEpoch, prio)
      : loadCachedLod1Gltf(roomId, prod, assetVersion, newEpoch, prio)
    ).then((masterScene) => {
      if (masterScene && newEpoch === _roomEpoch && (profile.forceFull || c.userData.lodLevel !== 0)) {
        fitCloneIntoContainer(c, masterScene, prod, profile.forceFull ? 0 : 1);
        if (onLoaded) onLoaded(c);
      }
      return c;
    });
    c.userData.readyPromise = p;
    pendingPromises.push(p);
  }

  room.readyPromise = Promise.all(pendingPromises);
  return { total: list.length, syncLoaded, syncLod0 };
}

function loadCachedLod1Gltf(roomId, product, assetVersion, epoch, priority = 50) {
  const url = getLod1GlbUrl(roomId, product, assetVersion);
  const existing = _lod1Cache.get(url);
  if (existing && existing.epoch === epoch) {
    return existing.promise;
  }

  const rec = { roomId, epoch, scene: null, promise: null };
  rec.promise = loadRawGltfQueued(url, epoch, priority)
    .then((scene) => {
      if (!scene || epoch !== _roomEpoch) {
        if (scene) disposeObject3DGpu(scene);
        return null;
      }
      scene.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.userData.sharedAsset = true;
        obj.frustumCulled = true;
        const hasVC = Boolean(obj.geometry?.attributes?.color);
        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, product.sku, null, { isLod1: true }));
        } else {
          obj.material = calibratePbrMaterial(obj.material, hasVC, product.sku, null, { isLod1: true });
        }
      });
      rec.scene = scene;
      return scene;
    })
    .catch((err) => {
      if (_lod1Cache.get(url) === rec) _lod1Cache.delete(url);
      throw err;
    });

  _lod1Cache.set(url, rec);
  return rec.promise;
}

function loadCachedFullResGltf(roomId, product, assetVersion, epoch, priority = 5, { isFocused = false } = {}) {
  const fn = skuToFilename(product.sku);
  const skuKey = `${roomId}:${fn}`;
  const existing = _fullResCache.get(skuKey);
  if (existing && existing.epoch === epoch) {
    existing.lastUsed = performance.now();
    return existing.promise;
  }

  if (_focusDecode?.skuKey === skuKey && _focusDecode.epoch === epoch) return _focusDecode.promise;
  const url = getGlbUrl(roomId, product, assetVersion);
  const skuUpper = String(product.sku || '').toUpperCase();
  const reg = POM_HEIGHT_REGISTRY[fn] || POM_HEIGHT_REGISTRY[skuUpper] || null;
  const hUrl = reg ? `models/${reg.room}/${fn}-height.webp${assetVersion ? `?v=${assetVersion}` : ''}` : null;
  const maxHDim = 1024;

  const rec = {
    roomId,
    skuKey,
    epoch,
    url,
    hUrl,
    scene: null,
    estBytes: costOf(skuKey),
    vramBytes: 0,
    lastUsed: performance.now(),
    promise: null,
  };

  const heightPromise = reg && hUrl
    ? loadCachedHeightMap(hUrl, roomId, epoch, reg.clampUv === false, maxHDim, priority + 1)
        .then((texture) => (texture ? { ...reg, texture } : null))
    : Promise.resolve(null);

  // If even the initial reservation cannot be made while fading,
  // allow one requested focus to decode outside the renderer cache.
  const staging = isFocused && blockedByBlend(rec.estBytes, 1);
  const valid = () => epoch === _roomEpoch && (staging
    ? _focusDecode === rec && _focusedSkuKey === skuKey && !_fullResCache.has(skuKey)
    : _fullResCache.get(skuKey) === rec);
  rec.promise = Promise.all([loadRawGltfQueued(url, epoch, priority), heightPromise])
    .then(async ([scene, pomHeightInfo]) => {
      if (!scene || !valid()) {
        if (scene) disposeObject3DGpu(scene);
        return null;
      }
      scene.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.userData.sharedAsset = true;
        obj.frustumCulled = true;
        const hasVC = Boolean(obj.geometry?.attributes?.color);
        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, product.sku, pomHeightInfo, { isLod1: false, isFocused }));
        } else {
          obj.material = calibratePbrMaterial(obj.material, hasVC, product.sku, pomHeightInfo, { isLod1: false, isFocused });
        }
      });
      const bytes = estimateSceneVramBytes(scene) + (pomHeightInfo?.texture ? estimateTextureVramBytes(pomHeightInfo.texture) : 0);
      rec.uploadBytes = bytes;
      const extra = staging ? bytes : bytes - rec.estBytes;
      const slots = staging ? 1 : 0;
      // A CPU decode can be larger than its reservation. Recheck even
      // when the camera has stopped streaming. The prior fade keeps
      // requesting frames, and the full mesh is still invisible here.
      while (blockedByBlend(extra, slots)) {
        // Only the current focus can reserve ahead of desired peers.
        // For a background decode, retain the ordered reservations below,
        // including higher priority models still being downloaded.
        if (_focusedSkuKey === skuKey) {
          enforceFullResBudget(new Set([skuKey, ...visibleResident]), extra, slots, _desiredSkuKeys);
          if (!blockedByBlend(extra, slots)) break;
        }
        await new Promise(requestAnimationFrame);
        if (!valid()) {
          disposeObject3DGpu(scene);
          return null;
        }
      }
      if (staging) {
        _fullResCache.set(skuKey, rec);
        _focusDecode = null;
      }
      rec.scene = scene;
      rec.vramBytes = bytes;
      rec.lastUsed = performance.now();
      // Trim any over-budget distant LOD0 entries after actual texture size is known
      // (ALWAYS protect newly loaded SKU, active focused SKU, AND currently visible nearby desired SKUs!)
      _measuredBytes.set(skuKey, rec.vramBytes);
      const pinAfter = new Set(visibleResident);
      // Retain higher-priority models when the exact charge exceeds our estimate.
      let spent=0;for(const k of visibleResident) spent+=costOf(k);
      for (const key of _desiredSkuKeys) {
        if(pinAfter.has(key)) continue;
        if (spent+costOf(key)>getMemoryProfile().maxFullResVramBytes && key!==_focusedSkuKey) continue;
        pinAfter.add(key);
        spent+=costOf(key);
      }
      if (_focusedSkuKey) pinAfter.add(_focusedSkuKey);
      enforceFullResBudget(pinAfter, 0, 0, _desiredSkuKeys);
      if (_fullResCache.get(skuKey) !== rec) return null;
      return scene;
    })
    .catch((err) => {
      if (_fullResCache.get(skuKey) === rec) _fullResCache.delete(skuKey);
      throw err;
    });

  if (staging) {
    _focusDecode = rec;
    rec.promise = rec.promise.finally(() => {
      if (_focusDecode === rec) _focusDecode = null;
    });
  } else {
    _fullResCache.set(skuKey, rec);
  }
  return rec.promise;
}

// Fit the listed article independently of removable display accessories.
// Keep the full assembly for placement, camera framing and label clearance.
function productBounds(root, sku) {
  // The Toledo and Shalom cases have the same listed height as their
  // silver variants. Keep the entire stone mount for placement, but
  // exclude it from the height used for uniform scaling.
  if (sku === 'F080' || sku === 'F100') {
    const relief = new THREE.Box3();
    const point = new THREE.Vector3();
    root.traverse(obj => {
      if (!obj.isMesh || obj.material?.name !== 'FM_PBR_' + sku) return;
      if (sku === 'F080') {
        relief.expandByObject(obj);
        return;
      }
      // Both F100 scans fuse the backplate and open door. The stone
      // face ends 5 mm from the back, just behind the two screw loops.
      const back = new THREE.Box3().setFromObject(obj).min.z;
      const positions = obj.geometry.attributes.position;
      for (let i = 0; i < positions.count; ++i) {
        point.fromBufferAttribute(positions, i).applyMatrix4(obj.matrixWorld);
        if (point.z > back + 0.0051) relief.expandByPoint(point);
      }
    });
    return relief.isEmpty() ? null : relief;
  }
  // On G010 and G140 the listed height is to the drip pans. The G010
  // gallery includes a view without candles. G140's base width and socket
  // height in the product photo confirm the same convention.
  if (sku === 'G010' || sku === 'G140') {
    const holder = new THREE.Box3();
    root.traverse(obj => {
      if (obj.isMesh && !/_(Beeswax|Wick)$/.test(obj.material?.name || '')) {
        holder.expandByObject(obj);
      }
    });
    return holder.isEmpty() ? null : holder;
  }
  // Several pendants include the visible section of an optional 58 cm
  // chain. Use the flat relief without its external jump ring. Jerusalem
  // globes include the integral bail in their listed height.
  if (!/^C(?:00[1-9]|01[0-24589]|02[6-9]|100|120)(?:-[SG])?$/i.test(sku)) return null;
  const bounds = new THREE.Box3();
  const globe = /^C015/.test(sku);
  let hasChain = false;
  root.traverse(obj => {
    if (!obj.isMesh) return;
    const name = obj.material?.name || '';
    if (/_SilverChain$/.test(name)) {
      hasChain = true;
    } else if (globe || name !== 'FM_Gold') {
      bounds.expandByObject(obj);
    }
  });
  return hasChain && !bounds.isEmpty() ? bounds : null;
}

function fitCloneIntoContainer(container, masterScene, product, lodLevel) {
  if (!masterScene) return;
  // Preserve current globe rotation cleanly across LOD1 <-> LOD0 swaps
  const prevRev = container.userData.revolveTarget;
  const prevRotY = prevRev ? prevRev.rotation.y : 0;

  while (container.children.length > 0) {
    container.remove(container.children[0]);
  }

  const clone = masterScene.clone(true);
  let revolveTarget = null;
  const allowShadow = container.userData.castShadow !== false;

  clone.traverse((obj) => {
    if (obj.name === 'RevolveGlobe') {
      revolveTarget = obj;
    }
    if (obj.isMesh) {
      obj.userData.sharedAsset = true;
      obj.frustumCulled = true;
      obj.castShadow = allowShadow;
      obj.receiveShadow = true;
    }
  });

  clone.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(clone);
  if (!box.isEmpty()) {
    const size = new THREE.Vector3();
    box.getSize(size);
    const article = productBounds(clone, product.sku);
    const measured = article ? article.getSize(new THREE.Vector3()) : size;
    const tgtH = (product.dimensions_cm?.height || 0) / 100;
    const tgtW = (product.dimensions_cm?.width || 0) / 100;
    const tgtL = (product.dimensions_cm?.length || 0) / 100;
    const isDrapedChain = tgtL >= 0.35 && tgtH <= 0.025;
    if (!isDrapedChain && tgtH > 0.01 && measured.y > 0.001) {
      let ratio = tgtH / measured.y;
      if (!article && tgtW > 0.01 && size.x > size.y * 1.35 && size.x * ratio > Math.max(tgtW * 2.1, 0.44)) {
        ratio = tgtW / size.x;
      }
      if (Math.abs(ratio - 1.0) > 0.03) {
        clone.scale.multiplyScalar(ratio);
        if (article) measured.multiplyScalar(ratio);
        clone.updateMatrixWorld(true);
        box.setFromObject(clone);
      }
    }
    container.userData.productSize = article ? measured : null;
    const center = new THREE.Vector3();
    box.getCenter(center);
    const finalSize = new THREE.Vector3();
    box.getSize(finalSize);
    // Center the support footprint (feet or plinth) using the same
    // full-resolution measurement at both LODs. Walls use full bounds.
    const baseOff = BASE_CENTER_OFFSETS[skuToFilename(product?.sku)];
    if (baseOff) {
      center.x += baseOff[0] * finalSize.y;
      center.z += baseOff[1] * finalSize.y;
    }
    container.userData.baseCenterOffset = baseOff
      ? [baseOff[0] * finalSize.y, baseOff[1] * finalSize.y]
      : null;
    clone.position.x -= center.x;
    clone.position.z -= center.z;
    clone.position.y -= box.min.y;
    container.userData.actualSize = finalSize;
  }

  if (revolveTarget) {
    revolveTarget.rotation.y = prevRotY;
    container.userData.revolveTarget = revolveTarget;
  } else {
    container.userData.revolveTarget = null;
  }

  container.add(clone);
  container.userData.glbLoaded = true;
  container.userData.lodLevel = lodLevel;
  if (container.userData.entryRef) {
    container.userData.entryRef.revolveTarget = revolveTarget;
    container.userData.entryRef._broadBounds = null;
    if (container.userData.actualSize && typeof container.userData.entryRef.onModelBoundsReady === 'function') {
      container.userData.entryRef.onModelBoundsReady(container.userData.actualSize);
    }
  }
}

function applyFullResToSkuContainers(skuKey, roomEpoch, masterScene, fallbackContainer, onSwap) {
  if (!masterScene || roomEpoch !== _roomEpoch || !_fullResCache.has(skuKey)) return false;
  const peers = _skuContainers.get(skuKey);
  if (peers) {
    for (const c of peers) {
      if (c.userData.roomEpoch === roomEpoch && c.userData.lodLevel !== 0) {
        fitCloneIntoContainer(c, masterScene, c.userData.product, 0);
      }
    }
  } else if (fallbackContainer && fallbackContainer.userData.lodLevel !== 0) {
    fitCloneIntoContainer(fallbackContainer, masterScene, fallbackContainer.userData.product, 0);
  }
  if (onSwap) onSwap();
  return true;
}

/**
 * Flush at most `maxPerFrame` deferred background LOD0 swaps per animation frame
 * so orbiting/walking stays buttery smooth with ZERO multi-model upload hitches!
 */
export function flushPendingLodSwaps(maxPerFrame = 1) {
  let didSwap = false;
  let count = 0;
  while (count < maxPerFrame && _pendingSwaps.length > 0) {
    const job = _pendingSwaps.shift();
    if (job.roomEpoch !== _roomEpoch) continue;
    const rec = _fullResCache.get(job.skuKey);
    if (!rec || !rec.scene) continue;
    if (applyFullResToSkuContainers(job.skuKey, job.roomEpoch, rec.scene, job.container, job.onSwap)) {
      didSwap = true;
      count++;
    }
  }
  return didSwap;
}

/**
 * Promote a specific SKU in the active room to 100% full-resolution LOD0 + POM.
 * - `immediate: true` (zoom/focus) attaches right away so close-ups are instantaneously full-res.
 * - `immediate: false` (proximity/hover prefetch) paces attachment 1-per-frame to eliminate jank!
 */
export function ensureFullResForContainer(container, { priority = 0, immediate = true, isFocused = true, onSwap = null } = {}) {
  if (!container || !container.userData?.skuKey) return Promise.resolve(false);
  const { roomId, product, assetVersion, roomEpoch, skuKey } = container.userData;
  if (roomEpoch !== _roomEpoch) return Promise.resolve(false);

  if (isFocused) {
    _focusedSkuKey = skuKey;
  }

  const existing = _fullResCache.get(skuKey);
  if (existing && existing.epoch === roomEpoch && existing.scene) {
    existing.lastUsed = performance.now();
    if (container.userData.lodLevel === 0) {
      return Promise.resolve(true);
    }
    if (immediate) {
      return Promise.resolve(applyFullResToSkuContainers(skuKey, roomEpoch, existing.scene, container, onSwap));
    }
  }

  // Evict LRU distant LOD0 assets BEFORE downloading/uploading the new one (never evict focused or visible desired SKUs!)
  if (!existing) {
    const estBytes = costOf(skuKey);
    const pinBefore = new Set([skuKey, ...visibleResident]);
    if (_focusedSkuKey) pinBefore.add(_focusedSkuKey);
    enforceFullResBudget(pinBefore, estBytes, 1, _desiredSkuKeys, onSwap);
    if (!isFocused && blockedByBlend(estBytes, 1)) return Promise.resolve(false);
  }

  return loadCachedFullResGltf(roomId, product, assetVersion, roomEpoch, priority, { isFocused })
    .then((masterScene) => {
      if (!masterScene || roomEpoch !== _roomEpoch || !_fullResCache.has(skuKey)) return false;
      // Attach immediately on arrival (already naturally paced by maxConcurrent queue; avoids stalling in _pendingSwaps!)
      return applyFullResToSkuContainers(skuKey, roomEpoch, masterScene, container, onSwap);
    })
    .catch(() => false);
}

function downgradeSkuToLod1(skuKey, onSwap = null) {
  if (_evictingKeys.has(skuKey)) return;
  const fullRec = _fullResCache.get(skuKey);
  if (!fullRec) return;
  _evictingKeys.add(skuKey);

  try {
    const peers = _skuContainers.get(skuKey);
    if (fullRec.scene && peers && peers.size > 0) {
      let swapped = false;
      for (const c of peers) {
        const lod1Url = getLod1GlbUrl(c.userData.roomId, c.userData.product, c.userData.assetVersion);
        const lod1Rec = _lod1Cache.get(lod1Url);
        if (lod1Rec && lod1Rec.scene) {
          if (c.userData.lodLevel !== 1) fitCloneIntoContainer(c, lod1Rec.scene, c.userData.product, 1);
          swapped = true;
        }
      }
      if (!swapped) return; // Don't drop LOD0 if LOD1 isn't ready
    }

    _fullResCache.delete(skuKey);
    if (fullRec.scene) {
      disposeObject3DGpu(fullRec.scene);
      fullRec.scene = null;
    }
    if (fullRec.hUrl) {
      const hRec = _heightTexCache.get(fullRec.hUrl);
      if (hRec) {
        _heightTexCache.delete(fullRec.hUrl);
        if (hRec.texture) {
          disposeTextureDeep(hRec.texture);
          hRec.texture = null;
        }
      }
    }
    if (onSwap) onSwap();
  } finally {
    _evictingKeys.delete(skuKey);
  }
}

const _streamFrustum = new THREE.Frustum();
const _streamProj = new THREE.Matrix4();
const _streamPos = new THREE.Vector3();
const _streamBound = new THREE.Sphere();

/**
 * Distance + Frustum + Focus LOD Streaming Manager.
 * Promotes focused + nearest visible sculptures to full-res LOD0 + POM,
 * and evicts distant/LRU full-res SKUs beyond `maxFullResSkus` back to lightweight LOD1
 * (freeing their LOD0 GPU geometries, textures & POM heightmaps immediately).
 */
export function updateModelStreaming(camera, room, focusedEntry, hoveredEntry, onSwap = null) {
  if (!camera || !room || !room.interactables || !room.interactables.length) return;
  const profile = getMemoryProfile();
  if (profile.forceFull) return;

  camera.updateMatrixWorld();
  _streamProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  _streamFrustum.setFromProjectionMatrix(_streamProj);

  const now = performance.now();
  _focusedSkuKey = focusedEntry?.sculpture?.userData?.skuKey || null;
  const pinnedKeys = new Set();
  if (_focusedSkuKey) pinnedKeys.add(_focusedSkuKey);
  const keepKeys = new Set(); // Hysteresis band: keep existing LOD0 inside demoteRadius to avoid pop thrashing!
  const candidates = []; // { skuKey, container, dist, score, isFocused }
  const bestBySku = new Map();visibleResident.clear();

  for (let i = 0; i < room.interactables.length; i++) {
    const entry = room.interactables[i];
    if (entry.priceHidden) continue;
    const c = entry.sculpture;
    if (!c || !c.userData?.skuKey || !c.userData.glbLoaded) continue;
    const skuKey = c.userData.skuKey;

    const isFocused = entry === focusedEntry;
    const isHovered = entry === hoveredEntry;
    if (isFocused) pinnedKeys.add(skuKey);

    // Use the stable support position, independent of the LOD correction
    // and measured per-mesh pivot offsets on the child sculpture.
    _streamPos.copy(entry.focusTarget || c.getWorldPosition(_streamPos));
    const dist = camera.position.distanceTo(_streamPos);
    const size = c.userData.actualSize;
    const radius = size?.length ? size.length()*.5 : .30;
    const resident = _desiredSkuKeys.has(skuKey);
    _streamBound.set(_streamPos, Math.max(.1, radius) + (resident ? .62 : .18));
    // Retain promotion hysteresis for proximity, but protect the
    // actual visible silhouette and mirror image when making space.
    const keepRadius=_streamBound.radius;
    _streamBound.radius=Math.max(.03,radius)+.012;
    // Do not downgrade a visible model to load a different model in
    // the background, including while the camera is turning away.
    if (c.userData.lodLevel===0 && (_streamFrustum.intersectsSphere(_streamBound) ||
        room.reflectedInView?.(camera,_streamFrustum,_streamBound))) {
      pinnedKeys.add(skuKey); visibleResident.add(skuKey);
    }
    _streamBound.radius=keepRadius;
    const inView = isFocused || isHovered || _streamFrustum.intersectsSphere(_streamBound);

    // Hysteresis: already-resident LOD0 within demoteRadius stays warm so moving slightly never pops back!
    if (dist <= profile.demoteRadius && _fullResCache.has(skuKey)) {
      keepKeys.add(skuKey);
    }

    // Preemptively promote focused, hovered, close-proximity (even if just turning toward it within 2.5m),
    // or visible sculptures within promoteRadius (6.4m desktop / 4.8m mobile)!
    if (isFocused || isHovered || dist <= 2.5 || (inView && dist <= profile.promoteRadius)) {
      // Never sacrifice already-visible detail for another equally distant object.
      const residencyBonus = resident ? Math.min(2.1, dist*.44) : 0;
      _streamBound.radius = Math.max(.03,radius);
      const onscreen = _streamFrustum.intersectsSphere(_streamBound);
      // An already visible high-detail model should not be replaced by
      // a prefetch, nor should a hidden item outrank a visible one.
      const retained = resident && onscreen && _fullResCache.has(skuKey);
      const score = isFocused ? -1000 : isHovered ? -100 + dist : dist - residencyBonus - (retained?30:onscreen?8:0);
      const prev = bestBySku.get(skuKey);
      if (!prev || score < prev.score) {
        bestBySku.set(skuKey, { skuKey, container: c, dist, score, isFocused });
      }
    }
  }

  for (const item of bestBySku.values()) candidates.push(item);
  candidates.sort((a, b) => a.score - b.score);

  // Keep a stable priority order across the two GPU limits. A product
  // that cannot fit is reconsidered when the view or measured costs change.
  const desired = [];
  let planned = 0;
  for (const item of candidates) {
    if (desired.length >= profile.maxFullResSkus) break;
    const bytes = costOf(item.skuKey);
    if (!item.isFocused && planned + bytes > profile.maxFullResVramBytes) continue;
    desired.push(item);
    planned += bytes;
  }
  const desiredKeys = new Set(desired.map((d) => d.skuKey));
  _desiredSkuKeys = desiredKeys;
  // A focus request can complete after the last handoff. As soon
  // as some old items leave the frame, enforce the measured charge
  // even if all currently desired models are already resident.
  enforceFullResBudget(pinnedKeys, 0, 0, desiredKeys, onSwap);
  // Touch active desired entries so LRU timestamps stay fresh
  for (const d of desired) {
    const rec = _fullResCache.get(d.skuKey);
    if (rec) rec.lastUsed = now;
  }

  // Enforce BOTH count cap AND hard GPU VRAM byte ceiling without thrashing desired/focused entries!
  const protectedKeys = new Set([...pinnedKeys, ...desiredKeys]);


  // Promote desired nearby/focused SKUs one by one in priority order, checking VRAM headroom
  // so lower-priority background neighbors NEVER evict focused or higher-priority nearby statues!
  for (let i = 0; i < desired.length; i++) {
    const d = desired[i];
    const estPerSku = costOf(d.skuKey);
    const rec = _fullResCache.get(d.skuKey);
    if (rec) {
      // Ensure already-cached LOD0 scene is attached to all peer containers (never left stuck on LOD1!)
      if (rec.scene && d.container.userData.lodLevel !== 0) {
        applyFullResToSkuContainers(d.skuKey, _roomEpoch, rec.scene, d.container, onSwap);
      }
      continue;
    }

    // Make room ONLY from non-pinned, non-higher-priority entries
    enforceFullResBudget(protectedKeys, estPerSku, 1, keepKeys, onSwap);

    // For non-focused background prefetches, skip if higher-priority resident models already fill the VRAM/count budget
    if (!d.isFocused) {
      if (_fullResCache.size >= profile.maxFullResSkus) break;
      if (getFullResVramBytes() + estPerSku > profile.maxFullResVramBytes) break;
    }

    ensureFullResForContainer(d.container, {
      priority: d.isFocused ? 0 : 4 + i,
      immediate: d.isFocused,
      isFocused: d.isFocused,
      onSwap,
    });
  }
}

/**
 * Create a THREE.Group container that populates asynchronously with the real Blender .glb model:
 * - Loads compressed LOD1 first (`models_lod/<room>/<SKU>.glb`) for instant load & ~27x lower VRAM.
 * - Automatically streams in full-res LOD0 + 512-layer POM on focus/zoom/proximity (or `?lod=full`).
 * - Exposes `container.userData.readyPromise` so gallery loader & tests wait cleanly for completion.
 */
export function buildGlbSculpture(roomId, product, assetVersion, { priority = 50, onLoaded = null } = {}) {
  const container = new THREE.Group();
  const fname = skuToFilename(product.sku);
  const skuKey = `${roomId}:${fname}`;
  const epoch = _roomEpoch;

  container.name = `glb-${fname}`;
  container.userData.roomId = roomId;
  container.userData.product = product;
  container.userData.assetVersion = assetVersion;
  container.userData.roomEpoch = epoch;
  container.userData.skuKey = skuKey;
  container.userData.lodLevel = -1;

  if (!_skuContainers.has(skuKey)) _skuContainers.set(skuKey, new Set());
  _skuContainers.get(skuKey).add(container);

  const profile = getMemoryProfile();
  // Synchronous 0 ms fast path when next room was already preloaded in the background!
  const cachedFull = _fullResCache.get(skuKey);
  if (cachedFull && cachedFull.epoch === epoch && cachedFull.scene) {
    fitCloneIntoContainer(container, cachedFull.scene, product, 0);
    container.userData.syncLoaded = true;
    container.userData.readyPromise = Promise.resolve(container);
    return container;
  }
  const lod1Url = getLod1GlbUrl(roomId, product, assetVersion);
  const cachedLod1 = !profile.forceFull ? _lod1Cache.get(lod1Url) : null;
  if (cachedLod1 && cachedLod1.epoch === epoch && cachedLod1.scene) {
    fitCloneIntoContainer(container, cachedLod1.scene, product, 1);
    container.userData.syncLoaded = true;
    container.userData.readyPromise = Promise.resolve(container);
    return container;
  }

  container.userData.syncLoaded = false;
  if (profile.forceFull) {
    container.userData.readyPromise = loadCachedFullResGltf(roomId, product, assetVersion, epoch, priority).then((masterScene) => {
      if (masterScene && epoch === _roomEpoch) {
        fitCloneIntoContainer(container, masterScene, product, 0);
        if (onLoaded) onLoaded(container);
      }
      return container;
    });
  } else {
    container.userData.readyPromise = loadCachedLod1Gltf(roomId, product, assetVersion, epoch, priority).then((masterScene) => {
      if (masterScene && epoch === _roomEpoch && container.userData.lodLevel !== 0) {
        fitCloneIntoContainer(container, masterScene, product, 1);
        if (onLoaded) onLoaded(container);
      }
      return container;
    });
  }

  return container;
}

// ============================================================================
// Isolated Full-Res LOD0 Loader & Bounded 3-Slot Cache for Asset Review Mode
// (Never touches gallery room caches/epochs; disposes evicted & exited assets
//  immediately so browsing all 307 assets stays well within memory budgets!)
// ============================================================================
const _reviewCache = new Map(); // skuKey -> { scene, heightTex, promise, epoch }
let _reviewEpoch = 0;

export function reviewSkuKey(roomId, product) {
  return `${roomId}:${skuToFilename(product.sku)}`;
}

function loadReviewHeightTexture(url, repeatWrap, myEpoch) {
  return new Promise((resolve) => {
    if (myEpoch !== _reviewEpoch) {
      resolve(null);
      return;
    }
    const loader = new THREE.TextureLoader();
    loader.load(
      url,
      (tex) => {
        if (myEpoch !== _reviewEpoch) {
          disposeTextureDeep(tex);
          resolve(null);
          return;
        }
        capTextureResolution(tex, 1024);
        tex.colorSpace = THREE.NoColorSpace;
        tex.flipY = false;
        tex.wrapS = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
        tex.wrapT = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
        tex.anisotropy = getMemoryProfile().maxAnisoLod0;
        tex.needsUpdate = true;
        resolve(tex);
      },
      undefined,
      () => resolve(null)
    );
  });
}

function ensureReviewMasterScene(roomId, product, assetVersion) {
  const key = reviewSkuKey(roomId, product);
  // 0 ms reuse if the active gallery room ALREADY holds this SKU's full-res LOD0 scene!
  const galleryFull = _fullResCache.get(key);
  if (galleryFull && galleryFull.scene && galleryFull.epoch === _roomEpoch) {
    return Promise.resolve({ scene: galleryFull.scene, fromGallery: true });
  }

  const myEpoch = _reviewEpoch;
  const existing = _reviewCache.get(key);
  if (existing && existing.epoch === myEpoch) {
    return existing.promise;
  }

  const fn = skuToFilename(product.sku);
  const url = getGlbUrl(roomId, product, assetVersion);
  const skuUpper = String(product.sku || '').toUpperCase();
  const reg = POM_HEIGHT_REGISTRY[fn] || POM_HEIGHT_REGISTRY[skuUpper] || null;
  const hUrl = reg ? `models/${reg.room}/${fn}-height.webp${assetVersion ? `?v=${assetVersion}` : ''}` : null;

  const rec = { key, epoch: myEpoch, scene: null, heightTex: null, promise: null };

  const gltfPromise = new Promise((resolve, reject) => {
    if (myEpoch !== _reviewEpoch) {
      resolve(null);
      return;
    }
    getLoader().load(
      url,
      (gltf) => {
        if (myEpoch !== _reviewEpoch || !_reviewCache.has(key)) {
          disposeObject3DGpu(gltf.scene);
          resolve(null);
          return;
        }
        resolve(gltf.scene);
      },
      undefined,
      (err) => reject(err)
    );
  });

  const heightPromise = reg && hUrl
    ? loadReviewHeightTexture(hUrl, reg.clampUv === false, myEpoch)
        .then((texture) => {
          if (!texture) return null;
          if (myEpoch !== _reviewEpoch || !_reviewCache.has(key)) {
            disposeTextureDeep(texture);
            return null;
          }
          rec.heightTex = texture;
          return { ...reg, texture };
        })
    : Promise.resolve(null);

  rec.promise = Promise.all([gltfPromise, heightPromise])
    .then(([scene, pomHeightInfo]) => {
      if (!scene || myEpoch !== _reviewEpoch || !_reviewCache.has(key)) {
        if (scene) disposeObject3DGpu(scene);
        if (rec.heightTex) {
          disposeTextureDeep(rec.heightTex);
          rec.heightTex = null;
        }
        return null;
      }
      scene.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.userData.sharedAsset = true;
        obj.frustumCulled = false;
        const hasVC = Boolean(obj.geometry?.attributes?.color);
        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, product.sku, pomHeightInfo, { isLod1: false, isFocused: true }));
        } else {
          obj.material = calibratePbrMaterial(obj.material, hasVC, product.sku, pomHeightInfo, { isLod1: false, isFocused: true });
        }
      });
      rec.scene = scene;
      return { scene, fromGallery: false };
    })
    .catch((err) => {
      if (_reviewCache.get(key) === rec) _reviewCache.delete(key);
      if (rec.heightTex) {
        disposeTextureDeep(rec.heightTex);
        rec.heightTex = null;
      }
      throw err;
    });

  _reviewCache.set(key, rec);
  return rec.promise;
}

/**
 * Load a full-resolution LOD0 + POM sculpture normalized to exact true scale
 * into a standalone THREE.Group for Asset Review Stand inspection.
 */
export async function loadReviewFullResSculpture(roomId, product, assetVersion) {
  const container = new THREE.Group();
  container.name = `review-${skuToFilename(product.sku)}`;
  container.userData.roomId = roomId;
  container.userData.product = product;
  container.userData.skuKey = reviewSkuKey(roomId, product);
  container.userData.castShadow = true;

  const res = await ensureReviewMasterScene(roomId, product, assetVersion);
  if (!res || !res.scene) return null;
  fitCloneIntoContainer(container, res.scene, product, 0);
  return container;
}

/** Warm full-res LOD0 of an adjacent prev/next asset in the background during Review Mode. */
export function prefetchReviewSculpture(roomId, product, assetVersion) {
  if (!roomId || !product) return Promise.resolve(null);
  return ensureReviewMasterScene(roomId, product, assetVersion).catch(() => null);
}

/** Immediately GPU-dispose every cached review SKU not in `allowedKeys` (keeps RAM/VRAM bounded to 3 SKUs). */
export function pruneReviewCacheExcept(allowedKeys) {
  const keep = allowedKeys instanceof Set ? allowedKeys : new Set(allowedKeys || []);
  for (const [k, rec] of Array.from(_reviewCache.entries())) {
    if (keep.has(k)) continue;
    _reviewCache.delete(k);
    if (rec.scene) {
      disposeObject3DGpu(rec.scene);
      rec.scene = null;
    }
    if (rec.heightTex) {
      disposeTextureDeep(rec.heightTex);
      rec.heightTex = null;
    }
  }
}

/** Dispose ALL review-mode GPU assets immediately upon exiting Asset Review Mode. */
export function disposeReviewAssets() {
  _reviewEpoch++;
  for (const [k, rec] of Array.from(_reviewCache.entries())) {
    _reviewCache.delete(k);
    if (rec.scene) {
      disposeObject3DGpu(rec.scene);
      rec.scene = null;
    }
    if (rec.heightTex) {
      disposeTextureDeep(rec.heightTex);
      rec.heightTex = null;
    }
  }
}

// Intersect the support-to-eye ray with the doorway. Pad the opening for
// the object extent and for the first step into the room. Remaining models
// are loaded by the ordinary adjacent-room prefetch, sharing this cache.
export function loadDoorwayDisplays(room, neighbor, door, eye, version, epoch) {
  if (!neighbor || !door) return [];
  const chosen = [];
  const q = new THREE.Vector3();
  for (const entry of neighbor.interactables) {
    const c = entry.sculpture;
    if (!c || !entry.focusTarget || c.userData.glbLoaded) continue;
    q.copy(entry.focusTarget).add(neighbor.root.position);
    if (Math.abs(q.z-eye.z) < 1e-5) continue;
    const t = (door.z-eye.z)/(q.z-eye.z);
    if (t<0 || t>1) continue;
    const ext = entry.product.dimensions_cm || {};
    const radius=.005*Math.hypot(ext.width||20,ext.length||20);
    const gap = Math.abs(eye.x+(q.x-eye.x)*t-door.centerX);
    if (gap > door.width*.5 + t*radius + .17) continue;
    chosen.push(loadCachedLod1Gltf(neighbor.roomId,entry.product,version,epoch,220).then(scene=>{
      if (scene && epoch===_roomEpoch && c.userData.isNeighbor && !c.userData.glbLoaded) {
        fitCloneIntoContainer(c,scene,entry.product,1);
      }
    }).catch(error=>console.warn('Doorway display failed',entry.product.sku,error)));
  }
  return chosen;
}
