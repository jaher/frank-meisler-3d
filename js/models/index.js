/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for ALL 18 rooms
 * (599 catalog entries / 310 unique SKUs — ZERO procedural geometry anywhere in the gallery).
 */

import {
  buildGlbSculpture,
  beginRoomSession,
  disposeRoomGlbAssets,
  ensureFullResForContainer,
  setFocusedContainer,
  flushPendingLodSwaps,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
  setModelAnisotropy,
} from './glb-loader.js?v=20261211-49';

export {
  beginRoomSession,
  disposeRoomGlbAssets,
  ensureFullResForContainer,
  setFocusedContainer,
  flushPendingLodSwaps,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
  setModelAnisotropy,
};

export function buildSculptureForProduct(roomId, product, assetVersion, opts) {
  return buildGlbSculpture(roomId, product, assetVersion, opts);
}
