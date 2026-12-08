/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for rebuilt rooms
 * (zero procedural geometry for rebuilt rooms), transitioning room-by-room across all 14 rooms.
 */

import { BLENDER_ROOMS, buildGlbSculpture } from './glb-loader.js?v=20261208-16';
import { buildAnimalModel } from './animals.js?v=20261208-16';
import { buildJewelleryModel } from './jewellery.js?v=20261208-16';

export function buildSculptureForProduct(roomId, product, assetVersion) {
  if (BLENDER_ROOMS.has(roomId)) {
    return buildGlbSculpture(roomId, product, assetVersion);
  }
  switch (roomId) {
    case 'animals':
      return buildAnimalModel(product);
    case 'jewellery':
    default:
      return buildJewelleryModel(product);
  }
}
