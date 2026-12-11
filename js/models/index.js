/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for ALL 14 rooms
 * (599 catalog entries / 310 unique SKUs — ZERO procedural geometry anywhere in the gallery).
 */

import {
  buildGlbSculpture,
  beginRoomSession,
  disposeRoomGlbAssets,
  ensureFullResForContainer,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
} from './glb-loader.js?v=20261210-61';

export {
  beginRoomSession,
  disposeRoomGlbAssets,
  ensureFullResForContainer,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
};

export function buildSculptureForProduct(roomId, product, assetVersion, opts) {
  return buildGlbSculpture(roomId, product, assetVersion, opts);
}
