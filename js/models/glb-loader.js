/**
 * Three.js Blender GLB Model Loader with Draco Decompression, PBR Calibration & Shared Caching.
 *
 * Loads real Blender-built .glb sculptures exported per SKU, guarantees exact
 * true-scale placement resting flush at y = 0, preserves revolving globe pivots,
 * enforces 100% PBR materials with anisotropic filtering on all micro-detail maps,
 * and caches parsed glTF assets across English/Russian catalog entries.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { applyParallaxOcclusionMapping } from '../pom-shader.js?v=20261208-78';

const DRACO_DECODER_PATH = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/';

let _loader = null;
const _glbCache = new Map();
const _heightTexCache = new Map();

/**
 * Calibrated POM heightmap presets per sculpture surface class.
 * All heightMap materials share a single compiled WebGL program (`pom_v2_s0`).
 */
export const POM_PRESETS = {
  sphere: { matRegex: /_PhotoSphere$/i, scale: 0.0105, maxOffset: 0.018, shadowStrength: 0.38, clampUv: false, fadeStart: 3.5, fadeEnd: 9.0 },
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
  // Group A: Planar wall-art reliefs with pixel-registered Nano Banana 3 height + OpenGL normal maps
  'WA-001': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.018, maxOffset: 0.028, shadowStrength: 0.38, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-002': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.017, maxOffset: 0.026, shadowStrength: 0.36, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-003': { room: 'jerusalem', matRegex: /^FM_WA/i, scale: 0.020, maxOffset: 0.030, shadowStrength: 0.42, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-006': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.012, maxOffset: 0.020, shadowStrength: 0.28, clampUv: true, fadeStart: 4.5, fadeEnd: 11.0 },
  'WA-007': { room: 'modern', matRegex: /^FM_WA/i, scale: 0.014, maxOffset: 0.022, shadowStrength: 0.30, clampUv: true, fadeStart: 4.0, fadeEnd: 10.0 },
  // Group B: High-relief plaques & carved Jerusalem sphere with UV-projected Nano Banana 3 heightmaps
  'L020': { room: 'jerusalem', matRegex: /^FM_PBR_/i, scale: 0.0085, maxOffset: 0.014, shadowStrength: 0.34, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'L120': { room: 'jerusalem', matRegex: /^FM_PBR_/i, scale: 0.0080, maxOffset: 0.013, shadowStrength: 0.32, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'L130': { room: 'jewish-artifact', matRegex: /^FM_PBR_/i, scale: 0.0085, maxOffset: 0.014, shadowStrength: 0.34, clampUv: true, fadeStart: 3.2, fadeEnd: 8.0 },
  'K020': { room: 'jerusalem', matRegex: /_PhotoSphere$/i, scale: 0.0105, maxOffset: 0.018, shadowStrength: 0.38, clampUv: false, fadeStart: 3.5, fadeEnd: 9.0 },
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

function loadCachedHeightMap(url, repeatWrap = false) {
  if (!_heightTexCache.has(url)) {
    const p = new Promise((resolve) => {
      const loader = new THREE.TextureLoader();
      loader.load(
        url,
        (tex) => {
          tex.colorSpace = THREE.NoColorSpace;
          tex.flipY = false; // Match glTF TEXCOORD_0 orientation verbatim
          tex.wrapS = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
          tex.wrapT = repeatWrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
          tex.anisotropy = 8;
          tex.needsUpdate = true;
          resolve(tex);
        },
        undefined,
        () => resolve(null)
      );
    });
    _heightTexCache.set(url, p);
  }
  return _heightTexCache.get(url);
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

const HIGH_RELIEF_PLAQUE_SKUS = new Set([
  'L020', 'L120', 'L130', 'L180', 'Z', 'SP01', 'SP89', 'SP-COLUM',
]);

function calibratePbrMaterial(m, hasVertexColor, sku = '', pomHeightInfo = null) {
  if (!m) return m;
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

  // Crisp anisotropic filtering on all foundry micro-detail maps so textures stay sharp up close
  for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap']) {
    const tex = mat[key];
    if (tex && tex.isTexture) {
      tex.anisotropy = 8;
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

  // Ray-marched Parallax Occlusion Mapping (POM) enriches surface micro-relief inside
  // existing UV faces without ever altering real Hunyuan/Blender product silhouettes.
  // Priority 1: Dedicated registered Nano Banana 3 heightmap (models/<room>/<SKU>-height.webp)
  // Priority 2: Baked ORM aoMap relief on Jerusalem spheres & engraved FM_PBR_* sculptures
  // Note: Photographed planar wall prints (FM_WA*) intentionally skip luminance-proxy POM
  // and receive POM strictly via Priority 1 once registered Nano Banana 3 maps are verified.
  const matName = String(mat.name || '');
  const skuUpper = String(sku || '').toUpperCase();
  if (!isGlass && mat.map) {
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
      // Jerusalem carved cityscape spheres (seamless equirectangular UV relief)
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
      // Sculpted plaques & engraved metallic foundry pieces (ORM occlusion red channel)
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

function loadCachedGltf(url, sku = '', assetVersion = '') {
  if (!_glbCache.has(url)) {
    const fn = skuToFilename(sku);
    const skuUpper = String(sku || '').toUpperCase();
    const reg = POM_HEIGHT_REGISTRY[fn] || POM_HEIGHT_REGISTRY[skuUpper] || null;
    const heightPromise = reg
      ? loadCachedHeightMap(
          `models/${reg.room}/${fn}-height.webp${assetVersion ? `?v=${assetVersion}` : ''}`,
          reg.clampUv === false
        ).then((texture) => (texture ? { ...reg, texture } : null))
      : Promise.resolve(null);

    const p = new Promise((resolve, reject) => {
      getLoader().load(
        url,
        (gltf) => {
          heightPromise.then((pomHeightInfo) => {
            gltf.scene.traverse((obj) => {
              if (!obj.isMesh) return;
              obj.userData.sharedAsset = true;
              const hasVC = Boolean(obj.geometry?.attributes?.color);
              if (Array.isArray(obj.material)) {
                obj.material = obj.material.map((m) => calibratePbrMaterial(m, hasVC, sku, pomHeightInfo));
              } else {
                obj.material = calibratePbrMaterial(obj.material, hasVC, sku, pomHeightInfo);
              }
            });
            resolve(gltf.scene);
          });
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

  container.userData.readyPromise = loadCachedGltf(url, product.sku, assetVersion).then((masterScene) => {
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

    clone.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(clone);
    if (!box.isEmpty()) {
      const size = new THREE.Vector3();
      box.getSize(size);
      const tgtH = (product.dimensions_cm?.height || 0) / 100;
      const tgtW = (product.dimensions_cm?.width || 0) / 100;
      const tgtL = (product.dimensions_cm?.length || 0) / 100;
      // Draped necklace chains (e.g. C521-1, C522-1-1: 58 cm length x 1.0-1.2 cm cross-section)
      // preserve Blender's true 1:1 V-draped display scale rather than squashing height to 1.2 cm.
      const isDrapedChain = tgtL >= 0.35 && tgtH <= 0.025;
      if (!isDrapedChain && tgtH > 0.01 && size.y > 0.001) {
        let ratio = tgtH / size.y;
        // Preserve Blender's horizontal scale guard on low trays/sculptures where catalog height includes candles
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

    container.add(clone);
    if (revolveTarget) {
      container.userData.revolveTarget = revolveTarget;
    }
    container.userData.glbLoaded = true;
    return container;
  });

  return container;
}
