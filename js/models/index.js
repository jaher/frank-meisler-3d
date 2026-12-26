/**
 * Unified Sculpture Dispatcher — Loads real Blender-built .glb models for ALL 18 rooms
 * (307 unique SKUs / 1 model of each type — ZERO procedural geometry anywhere in the gallery).
 */

import {
  buildGlbSculpture,
  buildNeighborGlbSculpture,
  hydrateNeighborRoomSculptures,
  demoteActiveRoomToNeighbor,
  promoteNeighborRoomToActive,
  beginRoomSession,
  disposeRoomGlbAssets,
  disposeAllExceptRoom,
  disposeNonAdjacentRooms,
  disposePreloadedRoom,
  preloadRoomAssets,
  preloadAdjacentRooms,
  warmRoomHttpCache,
  getPreloadedLod1Clone,
  getPreloadStats,
  ensureFullResForContainer,
  setFocusedContainer,
  flushPendingLodSwaps,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
  setModelAnisotropy,
  reviewSkuKey,
  loadReviewFullResSculpture,
  prefetchReviewSculpture,
  pruneReviewCacheExcept,
  disposeReviewAssets,
} from './glb-loader.js?v=20261226-05';

export {
  buildNeighborGlbSculpture,
  hydrateNeighborRoomSculptures,
  demoteActiveRoomToNeighbor,
  promoteNeighborRoomToActive,
  beginRoomSession,
  disposeRoomGlbAssets,
  disposeAllExceptRoom,
  disposeNonAdjacentRooms,
  disposePreloadedRoom,
  preloadRoomAssets,
  preloadAdjacentRooms,
  warmRoomHttpCache,
  getPreloadedLod1Clone,
  getPreloadStats,
  ensureFullResForContainer,
  setFocusedContainer,
  flushPendingLodSwaps,
  updateModelStreaming,
  getGlbMemoryStats,
  getMemoryProfile,
  setModelAnisotropy,
  reviewSkuKey,
  loadReviewFullResSculpture,
  prefetchReviewSculpture,
  pruneReviewCacheExcept,
  disposeReviewAssets,
};

export function buildSculptureForProduct(roomId, product, assetVersion, opts) {
  return buildGlbSculpture(roomId, product, assetVersion, opts);
}

export function buildNeighborSculptureForProduct(roomId, product, assetVersion) {
  return buildNeighborGlbSculpture(roomId, product, assetVersion);
}
