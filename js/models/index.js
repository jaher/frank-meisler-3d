/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for rebuilt rooms
 * (zero procedural geometry for rebuilt rooms), transitioning room-by-room across all 14 rooms.
 */

import { BLENDER_ROOMS, buildGlbSculpture } from './glb-loader.js?v=20261208-05';
import {
  buildMezuzahModel,
  buildCandlestickModel,
  buildJewishArtifactModel,
  buildJewishFigureModel,
  buildKlezmerModel,
} from './judaica.js?v=20261208-05';
import { buildAnimalModel } from './animals.js?v=20261208-05';
import { buildProfessionModel, buildUniversalOrSpecialModel } from './universal.js?v=20261208-05';
import { buildJewelleryModel } from './jewellery.js?v=20261208-05';

export function buildSculptureForProduct(roomId, product, assetVersion) {
  if (BLENDER_ROOMS.has(roomId)) {
    return buildGlbSculpture(roomId, product, assetVersion);
  }
  switch (roomId) {
    case 'mezuzahs':
      return buildMezuzahModel(product);
    case 'candlesticks':
      return buildCandlestickModel(product);
    case 'jewish-artifact':
      return buildJewishArtifactModel(product);
    case 'jewish-figures':
      return buildJewishFigureModel(product);
    case 'klezmers':
      return buildKlezmerModel(product);
    case 'animals':
      return buildAnimalModel(product);
    case 'jewellery':
      return buildJewelleryModel(product);
    case 'professions':
      return buildProfessionModel(product);
    case 'color':
    case 'modern':
    case 'gulf':
    case 'universal-sculptures':
    case 'special':
    default:
      return buildUniversalOrSpecialModel(product);
  }
}
