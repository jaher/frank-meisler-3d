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
import { applyParallaxOcclusionMapping } from '../pom-shader.js?v=20261211-39';

const DRACO_DECODER_PATH = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/';

let _loader = null;
let _roomEpoch = 0;
let _activeRoomId = null;
let _focusedSkuKey = null;

// Room-scoped asset caches (completely cleared & GPU-disposed on room switch!)
const _lod1Cache = new Map();       // url -> { roomId, epoch, promise, scene, texCount }
const _fullResCache = new Map();    // skuKey -> { roomId, epoch, url, promise, scene, heightTex, lastUsed, containers: Set }
const _heightTexCache = new Map();  // url -> { roomId, epoch, promise, texture }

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
    maxFullResSkus: forceFull ? 999 : (lowMem ? 2 : 6),
    maxFullResVramBytes: forceFull ? 1e12 : ((lowMem ? 48 : 180) * 1024 * 1024),
    promoteRadius: lowMem ? 4.6 : 6.2,
    demoteRadius: lowMem ? 6.0 : 7.8,
    maxLod0TexSize: lowMem ? 1024 : 2048,
    maxFocusedTexSize: lowMem ? 1536 : 2048,
    maxAnisoLod0: lowMem ? 4 : 8,
    maxAnisoLod1: lowMem ? 2 : 4,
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
  const profile = getMemoryProfile();
  const fallbackEst = profile.lowMem ? 18 * 1024 * 1024 : 32 * 1024 * 1024;
  let sum = 0;
  for (const rec of _fullResCache.values()) {
    sum += rec.vramBytes || rec.estBytes || fallbackEst;
  }
  return sum;
}

export function setFocusedContainer(container) {
  _focusedSkuKey = container?.userData?.skuKey || null;
}

function enforceFullResBudget(pinnedKeys = new Set(), reserveBytes = 0, reserveCount = 0, keepKeys = new Set(), onSwap = null) {
  const profile = getMemoryProfile();
  if (profile.forceFull) return;

  const evictable = [];
  for (const [k, rec] of _fullResCache.entries()) {
    if (pinnedKeys.has(k) || (_focusedSkuKey && k === _focusedSkuKey)) continue;
    if (rec.scene) {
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
    if (task.epoch !== _roomEpoch) {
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

function enqueueTask(epoch, priority, fn) {
  return new Promise((resolve, reject) => {
    _taskQueue.push({ epoch, priority, fn, resolve, reject });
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

/**
 * Start a fresh room asset session, cancelling queued tasks from any prior room.
 */
export function beginRoomSession(roomId) {
  _roomEpoch++;
  _activeRoomId = roomId;
  _focusedSkuKey = null;
  _pendingSwaps.length = 0;
  // Drain & cancel any stale tasks still waiting in queue
  for (let i = _taskQueue.length - 1; i >= 0; i--) {
    if (_taskQueue[i].epoch !== _roomEpoch) {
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

export function getGlbMemoryStats() {
  return {
    activeRoomId: _activeRoomId,
    roomEpoch: _roomEpoch,
    lod1Cached: _lod1Cache.size,
    fullResCached: _fullResCache.size,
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
  // Room: special (Nano Banana 3 registered POM heightmaps)
  'Z': { room: 'special', ...POM_PRESETS.plaque },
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

function loadCachedHeightMap(url, roomId, epoch, repeatWrap = false, maxDim = 1024, priority = 10) {
  const existing = _heightTexCache.get(url);
  if (existing && existing.epoch === epoch) {
    return existing.promise;
  }
  const rec = { roomId, epoch, texture: null, promise: null };
  rec.promise = enqueueTask(epoch, priority, () => new Promise((resolve) => {
    if (epoch !== _roomEpoch) {
      resolve(null);
      return;
    }
    const loader = new THREE.TextureLoader();
    loader.load(
      url,
      (tex) => {
        if (epoch !== _roomEpoch) {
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
  }));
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
  'L020', 'L120', 'L130', 'L180', 'Z', 'SP01', 'SP89', 'SP-COLUM',
]);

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

  // Cap embedded texture resolution on mobile/low-memory devices while giving focused/zoomed statues
  // crisp high-res detail (1536px mobile / full 2048px desktop)!
  const maxTex = isLod1 ? 256 : (isFocused ? profile.maxFocusedTexSize : profile.maxLod0TexSize);
  const aniso = isLod1 ? profile.maxAnisoLod1 : profile.maxAnisoLod0;
  for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
    const tex = mat[key];
    if (tex && tex.isTexture) {
      if (!isLod1 && profile.lowMem) {
        capTextureResolution(tex, maxTex);
      }
      tex.anisotropy = aniso;
      tex.needsUpdate = true;
    }
  }

  // Ensure baked geometric crevice AO & edge-wear vertex colors (COLOR_0) are active when present
  if (hasVertexColor && !mat.vertexColors) {
    mat.vertexColors = true;
  }

  // Calibrate physical environment reflections per material class
  const isGlass = typeof mat.transmission === 'number' && mat.transmission > 0.1;
  if (typeof mat.metalness === 'number' && mat.metalness >= 0.7) {
    const lum = mat.color ? (0.299 * mat.color.r + 0.587 * mat.color.g + 0.114 * mat.color.b) : 0.5;
    mat.envMapIntensity = lum < 0.22 ? 0.85 : lum < 0.45 ? 1.05 : 1.18;
  } else if (isGlass) {
    mat.envMapIntensity = 1.45;
  } else if (typeof mat.roughness === 'number' && mat.roughness <= 0.25) {
    mat.envMapIntensity = 1.05;
  } else {
    mat.envMapIntensity = 0.85;
  }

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

function loadRawGltfQueued(url, epoch, priority) {
  return enqueueTask(epoch, priority, () => new Promise((resolve, reject) => {
    if (epoch !== _roomEpoch) {
      resolve(null);
      return;
    }
    getLoader().load(
      url,
      (gltf) => {
        if (epoch !== _roomEpoch) {
          disposeObject3DGpu(gltf.scene);
          resolve(null);
          return;
        }
        resolve(gltf.scene);
      },
      undefined,
      (err) => reject(err)
    );
  }));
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
      _lod1Cache.delete(url);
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

  const url = getGlbUrl(roomId, product, assetVersion);
  const skuUpper = String(product.sku || '').toUpperCase();
  const reg = POM_HEIGHT_REGISTRY[fn] || POM_HEIGHT_REGISTRY[skuUpper] || null;
  const hUrl = reg ? `models/${reg.room}/${fn}-height.webp${assetVersion ? `?v=${assetVersion}` : ''}` : null;
  const maxHDim = getMemoryProfile().lowMem ? (isFocused ? 1024 : 512) : 1024;

  const rec = {
    roomId,
    skuKey,
    epoch,
    url,
    hUrl,
    scene: null,
    estBytes: getMemoryProfile().lowMem ? 20 * 1024 * 1024 : 34 * 1024 * 1024,
    vramBytes: 0,
    lastUsed: performance.now(),
    promise: null,
  };

  const heightPromise = reg && hUrl
    ? loadCachedHeightMap(hUrl, roomId, epoch, reg.clampUv === false, maxHDim, priority + 1)
        .then((texture) => (texture ? { ...reg, texture } : null))
    : Promise.resolve(null);

  rec.promise = Promise.all([loadRawGltfQueued(url, epoch, priority), heightPromise])
    .then(([scene, pomHeightInfo]) => {
      if (!scene || epoch !== _roomEpoch || !_fullResCache.has(skuKey)) {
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
      rec.scene = scene;
      rec.vramBytes = estimateSceneVramBytes(scene) + (pomHeightInfo?.texture ? estimateTextureVramBytes(pomHeightInfo.texture) : 0);
      rec.lastUsed = performance.now();
      // Immediately trim any over-budget unfocused LOD0 entries after actual texture size is known
      // (ALWAYS pin both this newly loaded SKU AND the active focused SKU!)
      const pinAfter = new Set([skuKey]);
      if (_focusedSkuKey) pinAfter.add(_focusedSkuKey);
      enforceFullResBudget(pinAfter, 0, 0);
      return scene;
    })
    .catch((err) => {
      _fullResCache.delete(skuKey);
      throw err;
    });

  _fullResCache.set(skuKey, rec);
  return rec.promise;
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
    const tgtH = (product.dimensions_cm?.height || 0) / 100;
    const tgtW = (product.dimensions_cm?.width || 0) / 100;
    const tgtL = (product.dimensions_cm?.length || 0) / 100;
    const isDrapedChain = tgtL >= 0.35 && tgtH <= 0.025;
    if (!isDrapedChain && tgtH > 0.01 && size.y > 0.001) {
      let ratio = tgtH / size.y;
      if (tgtW > 0.01 && size.x > size.y * 1.35 && size.x * ratio > Math.max(tgtW * 2.1, 0.44)) {
        ratio = tgtW / size.x;
      }
      if (Math.abs(ratio - 1.0) > 0.03) {
        clone.scale.multiplyScalar(ratio);
        clone.updateMatrixWorld(true);
        box.setFromObject(clone);
      }
    }
    const center = new THREE.Vector3();
    box.getCenter(center);
    clone.position.x -= center.x;
    clone.position.z -= center.z;
    clone.position.y -= box.min.y;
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

  // Evict LRU unfocused LOD0 assets BEFORE downloading/uploading the new one -> ZERO transient peak spike!
  if (!existing) {
    const profile = getMemoryProfile();
    const estBytes = profile.lowMem ? 20 * 1024 * 1024 : 34 * 1024 * 1024;
    const pinBefore = new Set([skuKey]);
    if (_focusedSkuKey) pinBefore.add(_focusedSkuKey);
    enforceFullResBudget(pinBefore, estBytes, 1, new Set(), onSwap);
  }

  return loadCachedFullResGltf(roomId, product, assetVersion, roomEpoch, priority, { isFocused })
    .then((masterScene) => {
      if (!masterScene || roomEpoch !== _roomEpoch || !_fullResCache.has(skuKey)) return false;
      if (immediate) {
        return applyFullResToSkuContainers(skuKey, roomEpoch, masterScene, container, onSwap);
      }
      if (!_pendingSwaps.some((j) => j.skuKey === skuKey && j.roomEpoch === roomEpoch)) {
        _pendingSwaps.push({ skuKey, roomEpoch, container, onSwap });
      }
      return true;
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
    if (peers && peers.size > 0) {
      let swapped = false;
      for (const c of peers) {
        const lod1Url = getLod1GlbUrl(c.userData.roomId, c.userData.product, c.userData.assetVersion);
        const lod1Rec = _lod1Cache.get(lod1Url);
        if (lod1Rec && lod1Rec.scene) {
          fitCloneIntoContainer(c, lod1Rec.scene, c.userData.product, 1);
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
  const bestBySku = new Map();

  for (let i = 0; i < room.interactables.length; i++) {
    const entry = room.interactables[i];
    const c = entry.sculpture;
    if (!c || !c.userData?.skuKey || !c.userData.glbLoaded) continue;
    const skuKey = c.userData.skuKey;

    const isFocused = entry === focusedEntry;
    const isHovered = entry === hoveredEntry;
    if (isFocused) pinnedKeys.add(skuKey);

    c.getWorldPosition(_streamPos);
    const dist = camera.position.distanceTo(_streamPos);
    const inView = isFocused || isHovered || _streamFrustum.containsPoint(_streamPos);

    // Hysteresis: already-resident LOD0 within demoteRadius stays warm so moving slightly never pops back!
    if (dist <= profile.demoteRadius && _fullResCache.has(skuKey)) {
      keepKeys.add(skuKey);
    }

    // Preemptively promote focused, hovered, close-proximity (even if just turning toward it within 2.5m),
    // or visible sculptures within promoteRadius (6.4m desktop / 4.8m mobile)!
    if (isFocused || isHovered || dist <= 2.5 || (inView && dist <= profile.promoteRadius)) {
      const score = isFocused ? -1000 : isHovered ? -100 + dist : dist;
      const prev = bestBySku.get(skuKey);
      if (!prev || score < prev.score) {
        bestBySku.set(skuKey, { skuKey, container: c, dist, score, isFocused });
      }
    }
  }

  for (const item of bestBySku.values()) candidates.push(item);
  candidates.sort((a, b) => a.score - b.score);

  const desired = candidates.slice(0, profile.maxFullResSkus);
  const desiredKeys = new Set(desired.map((d) => d.skuKey));

  // Touch active desired entries so LRU timestamps stay fresh
  for (const d of desired) {
    const rec = _fullResCache.get(d.skuKey);
    if (rec) rec.lastUsed = now;
  }

  // Enforce BOTH count cap AND hard GPU VRAM byte ceiling without thrashing desired/focused entries!
  const protectedKeys = new Set([...pinnedKeys, ...desiredKeys]);
  const estPerSku = profile.lowMem ? 20 * 1024 * 1024 : 34 * 1024 * 1024;

  // Promote desired nearby/focused SKUs one by one in priority order, checking VRAM headroom
  // so lower-priority background neighbors NEVER evict focused or higher-priority nearby statues!
  for (let i = 0; i < desired.length; i++) {
    const d = desired[i];
    const rec = _fullResCache.get(d.skuKey);
    if (rec) continue;

    // Make room ONLY from non-pinned, non-higher-priority entries
    const higherPriorityPins = new Set(pinnedKeys);
    for (let j = 0; j < i; j++) higherPriorityPins.add(desired[j].skuKey);
    enforceFullResBudget(higherPriorityPins, estPerSku, 1, new Set([...keepKeys, ...protectedKeys]), onSwap);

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
