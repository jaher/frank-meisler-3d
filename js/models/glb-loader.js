/**
 * Three.js Blender GLB Model Loader with Draco Decompression & Shared Scene Caching.
 *
 * Loads real Blender-built .glb sculptures exported per SKU, guarantees exact
 * true-scale placement resting flush at y = 0, preserves revolving globe pivots,
 * and caches parsed glTF assets across English/Russian catalog entries.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

const DRACO_DECODER_PATH = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/';

let _loader = null;
const _glbCache = new Map();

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
 * Updated room-by-room as each room passes full visual & browser verification.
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
]);

/**
 * Sanitize a product SKU into its deterministic .glb filename.
 */
export function skuToFilename(sku) {
  return String(sku || 'unknown').trim().replace(/[^A-Za-z0-9._-]+/g, '_');
}

/**
 * Resolve the local .glb URL for a product in a Blender-rebuilt room.
 */
export function getGlbUrl(roomId, product, assetVersion) {
  const fname = skuToFilename(product.sku);
  const ver = assetVersion ? `?v=${assetVersion}` : '';
  return `models/${roomId}/${fname}.glb${ver}`;
}

function loadCachedGltf(url) {
  if (!_glbCache.has(url)) {
    const p = new Promise((resolve, reject) => {
      getLoader().load(
        url,
        (gltf) => {
          // Optimize materials once on the cached master scene
          gltf.scene.traverse((obj) => {
            if (!obj.isMesh) return;
            obj.userData.sharedAsset = true;
            const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
            for (const m of mats) {
              if (!m) continue;
              if (typeof m.metalness === 'number' && m.metalness >= 0.7) {
                const lum = m.color ? (0.299 * m.color.r + 0.587 * m.color.g + 0.114 * m.color.b) : 0.5;
                // Keep dark patinated bronzes deep & rich without blowing out under museum PMREM!
                m.envMapIntensity = lum < 0.22 ? 0.72 : lum < 0.45 ? 0.92 : 1.05;
              } else if (typeof m.roughness === 'number' && m.roughness <= 0.25) {
                m.envMapIntensity = 0.95;
              } else {
                m.envMapIntensity = 0.78;
              }
              m.needsUpdate = true;
            }
          });
          resolve(gltf.scene);
        },
        undefined,
        (err) => {
          _glbCache.delete(url);
          reject(err);
        }
      );
    });
    _glbCache.set(url, p);
  }
  return _glbCache.get(url);
}

/**
 * Create a THREE.Group container that populates asynchronously with the real Blender .glb model.
 * Exposes `container.userData.readyPromise` so the gallery loader & tests wait cleanly for completion.
 */
export function buildGlbSculpture(roomId, product, assetVersion) {
  const container = new THREE.Group();
  container.name = `glb-${skuToFilename(product.sku)}`;

  const url = getGlbUrl(roomId, product, assetVersion);

  container.userData.readyPromise = loadCachedGltf(url).then((masterScene) => {
    const clone = masterScene.clone(true);
    let revolveTarget = null;
    const allowShadow = container.userData.castShadow !== false;

    clone.traverse((obj) => {
      if (obj.name === 'RevolveGlobe') {
        revolveTarget = obj;
      }
      if (obj.isMesh) {
        obj.userData.sharedAsset = true;
        obj.castShadow = allowShadow;
        obj.receiveShadow = true;
      }
    });

    // Ensure bottom rests cleanly at local y = 0 (preserve Blender exact true scale!)
    clone.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(clone);
    if (!box.isEmpty()) {
      const size = new THREE.Vector3();
      box.getSize(size);
      const tgtH = (product.dimensions_cm?.height || 0) / 100;
      if (tgtH > 0.01 && size.y > 0.001) {
        const ratio = tgtH / size.y;
        // Only rescale if catalog entry differs noticeably (>3%) from canonical SKU height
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

    container.add(clone);
    if (revolveTarget) {
      container.userData.revolveTarget = revolveTarget;
    }
    container.userData.glbLoaded = true;
    return container;
  });

  return container;
}
