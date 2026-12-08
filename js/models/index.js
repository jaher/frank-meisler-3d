/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for rebuilt rooms
 * (zero procedural geometry for rebuilt rooms), transitioning room-by-room across all 14 rooms.
 */

import { BLENDER_ROOMS, buildGlbSculpture } from './glb-loader.js?v=20261208-13';
import { buildKlezmerModel } from './judaica.js?v=20261208-13';
import { buildAnimalModel } from './animals.js?v=20261208-13';
import { buildProfessionModel, buildUniversalOrSpecialModel } from './universal.js?v=20261208-13';
import { buildJewelleryModel } from './jewellery.js?v=20261208-13';

export function buildSculptureForProduct(roomId, product, assetVersion) {
  if (BLENDER_ROOMS.has(roomId)) {
    return buildGlbSculpture(roomId, product, assetVersion);
  }
  switch (roomId) {
    case 'klezmers':
      return buildKlezmerModel(product);
    case 'animals':
      return buildAnimalModel(product);
    case 'jewellery':
      return buildJewelleryModel(product);
    case 'professions':
      return buildProfessionModel(product);
    case 'universal-sculptures':
    default:
      return buildUniversalOrSpecialModel(product);
  }
}
