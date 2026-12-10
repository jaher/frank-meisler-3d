/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for ALL 14 rooms
 * (599 catalog entries / 310 unique SKUs — ZERO procedural geometry anywhere in the gallery).
 */

import { buildGlbSculpture } from './glb-loader.js?v=20261208-95';

export function buildSculptureForProduct(roomId, product, assetVersion) {
  return buildGlbSculpture(roomId, product, assetVersion);
}
