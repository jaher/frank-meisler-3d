/**
 * Unified Procedural Sculpture Dispatcher — Covers All 599 Products Across All 14 Rooms
 */

import { buildJerusalemModel } from './jerusalem.js?v=20261208-04';
import {
  buildMezuzahModel,
  buildCandlestickModel,
  buildJewishArtifactModel,
  buildJewishFigureModel,
  buildKlezmerModel,
} from './judaica.js?v=20261208-04';
import { buildAnimalModel } from './animals.js?v=20261208-04';
import { buildProfessionModel, buildUniversalOrSpecialModel } from './universal.js?v=20261208-04';
import { buildJewelleryModel } from './jewellery.js?v=20261208-04';

export function buildSculptureForProduct(roomId, product) {
  switch (roomId) {
    case 'jerusalem':
      return buildJerusalemModel(product);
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
