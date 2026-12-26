/**
 * Physically Based Museum Studio PMREM Environment Map for the Frank Meisler 3D Gallery
 *
 * Generates an HDR PMREM radiance cubemap matching the double-height Old Jaffa
 * exhibition hall & cantilevered mezzanine: warm limestone walls, dark Nero Marquina
 * marble floor bounce, smoked-oak mezzanine timber warmth, crisp museum track-light
 * softboxes, and subtle cool skylight fill so cast bronze, sterling silver, 24K gold,
 * granite, marble, and tempered glass render with lifelike reflections.
 *
 * All live gallery room materials are 100% PBR (MeshStandardMaterial / MeshPhysicalMaterial);
 * the offscreen envScene below is disposed immediately after baking the PMREM cubemap.
 */

import * as THREE from 'three';

import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';

// Keep the HDR source in linear space. PMREM filters the measured radiance
// for each roughness level and retains the small highlights on polished metal.
export async function buildGalleryEnvironment(renderer, version) {
  const url = new URL('../assets/lighting/studio_small_08_1k.hdr', import.meta.url);
  url.searchParams.set('v', version);
  const pmrem = new THREE.PMREMGenerator(renderer);
  let hdr;
  try {
    hdr = await new RGBELoader().loadAsync(url.href);
    // The photographed studio has black flags behind the camera. Add
    // indirect bounce from the gallery's white walls in linear radiance,
    // preserving the direction and dynamic range of the softboxes.
    const pixels = hdr.image.data;
    for (let i = 0; i < pixels.length; i += 4) {
      for (let c = i; c < i + 3; c++) {
        pixels[c] = THREE.DataUtils.toHalfFloat(THREE.DataUtils.fromHalfFloat(pixels[c]) + 0.17);
      }
    }
    return pmrem.fromEquirectangular(hdr).texture;
  } catch (error) {
    console.warn('HDR illumination unavailable. Using local gallery lights.', error);
    return buildFallbackEnvironment(renderer);
  } finally {
    hdr?.dispose();
    pmrem.dispose();
  }
}

function buildFallbackEnvironment(renderer) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileCubemapShader();

  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x141316);

  // Warm museum interior enclosure (offscreen HDR light-stage only — never added to live scene)
  const envMats = [];
  const envGeos = [];

  const track = (geo, mat) => {
    envGeos.push(geo);
    envMats.push(mat);
    return new THREE.Mesh(geo, mat);
  };

  const box = track(
    new THREE.BoxGeometry(16, 8.5, 16),
    new THREE.MeshBasicMaterial({ color: 0x544d45, side: THREE.BackSide })
  );
  envScene.add(box);

  const addPanel = (w, h, color, pos, rot = [0, 0, 0]) => {
    const mesh = track(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide })
    );
    mesh.position.set(pos[0], pos[1], pos[2]);
    mesh.rotation.set(rot[0], rot[1], rot[2]);
    envScene.add(mesh);
  };

  // Warm daytime whitewashed Old Jaffa boutique plaster walls (luminous Mediterranean alabaster plaster so glossy
  // floor tiles, Carrara marble, Nero Assoluto granite & metallic sculptures reflect crisp daytime gallery light!)
  addPanel(14.5, 6.8, new THREE.Color(1.16, 1.10, 1.00), [0, 0.8, -7.6], [0, 0, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.06, 1.00, 0.90), [0, 0.8, 7.6], [0, Math.PI, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.12, 1.06, 0.96), [-7.6, 0.8, 0], [0, Math.PI / 2, 0]);
  addPanel(14.5, 6.8, new THREE.Color(1.10, 1.04, 0.94), [7.6, 0.8, 0], [0, -Math.PI / 2, 0]);

  // Sunlit Old Jaffa West storefront arched window daylight panels (-X wall -> crisp directional sunlight glints
  // across glazed floor tiles, polished Carrara/granite slabs, brushed chrome & sculptures!)
  addPanel(2.6, 3.2, new THREE.Color(3.7, 3.45, 3.05), [-7.42, 1.05, -2.5], [0, Math.PI / 2, 0]);
  addPanel(2.6, 3.2, new THREE.Color(3.5, 3.35, 3.00), [-7.42, 1.05, 2.5], [0, Math.PI / 2, 0]);
  addPanel(2.4, 1.2, new THREE.Color(2.25, 2.75, 3.40), [-7.40, 2.45, -2.5], [0, Math.PI / 2, 0]);
  addPanel(2.4, 1.2, new THREE.Color(2.25, 2.75, 3.40), [-7.40, 2.45, 2.5], [0, Math.PI / 2, 0]);

  // Luminous lower-perimeter lit cream-pedestal & honed travertine tile bounce ring (lifts front faces of metallic sculptures!)
  addPanel(13.5, 2.2, new THREE.Color(0.92, 0.85, 0.74), [0, -2.9, -7.4], [0, 0, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.86, 0.79, 0.69), [0, -2.9, 7.4], [0, Math.PI, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.90, 0.83, 0.72), [-7.4, -2.9, 0], [0, Math.PI / 2, 0]);
  addPanel(13.5, 2.2, new THREE.Color(0.88, 0.81, 0.71), [7.4, -2.9, 0], [0, -Math.PI / 2, 0]);

  // Warm honey-sandstone arch & upper vaulted plaster bounce band
  addPanel(12.8, 1.2, new THREE.Color(1.26, 1.09, 0.85), [0, 2.7, 7.45], [0, Math.PI, 0]);
  addPanel(12.8, 1.2, new THREE.Color(1.24, 1.07, 0.83), [-7.45, 2.7, 0], [0, Math.PI / 2, 0]);
  addPanel(12.8, 1.2, new THREE.Color(1.20, 1.04, 0.80), [7.45, 2.7, 0], [0, -Math.PI / 2, 0]);

  // Overhead warm 3100K gallery track-light softbox strips (crisp reflections across glazed tiles, marble, granite & metals)
  addPanel(10.0, 0.48, new THREE.Color(3.8, 3.10, 2.10), [0, 4.05, -3.2], [Math.PI / 2, 0, 0]);
  addPanel(10.0, 0.48, new THREE.Color(3.8, 3.10, 2.10), [0, 4.05, 3.2], [Math.PI / 2, 0, 0]);
  addPanel(0.48, 10.0, new THREE.Color(3.5, 2.85, 1.92), [-3.6, 4.05, 0], [Math.PI / 2, 0, 0]);
  addPanel(0.48, 10.0, new THREE.Color(3.5, 2.85, 1.92), [3.6, 4.05, 0], [Math.PI / 2, 0, 0]);

  // Individual museum spotlight hot-discs for crisp jewelry glints on sculptures, marble & granite counters
  const spotCoords = [
    [-2.4, -2.0], [0, -2.0], [2.4, -2.0],
    [-2.4, 0.4], [0, 0.4], [2.4, 0.4],
    [-2.4, 2.6], [0, 2.6], [2.4, 2.6],
  ];
  for (const [sx, sz] of spotCoords) {
    addPanel(0.40, 0.40, new THREE.Color(7.0, 5.8, 3.9), [sx, 3.98, sz], [Math.PI / 2, 0, 0]);
  }

  // Crisp vertical corner light-blades for noble rim highlights on bronze, silver & gold contours
  addPanel(0.32, 4.2, new THREE.Color(5.2, 4.4, 3.1), [-5.4, 2.0, -5.4], [0, Math.PI / 4, 0]);
  addPanel(0.32, 4.2, new THREE.Color(5.2, 4.4, 3.1), [5.4, 2.0, -5.4], [0, -Math.PI / 4, 0]);
  addPanel(0.28, 4.2, new THREE.Color(4.3, 3.8, 3.2), [5.4, 2.0, 5.4], [0, -3 * Math.PI / 4, 0]);
  addPanel(0.28, 4.2, new THREE.Color(4.3, 3.8, 3.2), [-5.4, 2.0, 5.4], [0, 3 * Math.PI / 4, 0]);

  // Crisp cool-daylight Mediterranean skylight center fill so sterling silver & alabaster plaster read crisp & true
  addPanel(4.0, 4.0, new THREE.Color(1.45, 1.58, 1.82), [0, 4.12, 0], [Math.PI / 2, 0, 0]);

  // Balanced warm honed cream travertine tile floor bounce in lower hemisphere
  addPanel(15.5, 15.5, new THREE.Color(0.66, 0.59, 0.50), [0, -4.1, 0], [-Math.PI / 2, 0, 0]);
  addPanel(5.2, 5.2, new THREE.Color(0.76, 0.69, 0.59), [0, -4.02, 0], [-Math.PI / 2, 0, 0]);

  const rt = pmrem.fromScene(envScene, 0.025);
  pmrem.dispose();
  for (const g of envGeos) g.dispose();
  for (const m of envMats) m.dispose();
  return rt.texture;
}
