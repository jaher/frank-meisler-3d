/**
 * Idle, Memory-Capped Product Photograph Prefetcher for the Asset/Folio Window
 *
 * frank-meisler.com serves product photos with `cache-control: no-store`, so relying on
 * HTTP disk cache or `<link rel="prefetch">` alone still incurs 400ms-6000ms network waits
 * when opening a product folio.
 *
 * Instead, this module:
 * - Prefetches exact folio image URLs off the critical path (requestIdleCallback + low
 *   fetchPriority + async decode()) with bounded concurrency so room entry and 3D rendering
 *   are never blocked.
 * - Holds decoded HTMLImageElement instances in a room-scoped, LRU-bounded in-memory cache
 *   so clicking a sculpture mounts the already-decoded bitmap directly into `#folio-img` in
 *   < 5 ms with zero network round-trip or decode stall.
 * - Strictly caps cache size (desktop vs mobile/low-memory) and immediately evicts & releases
 *   decoded bitmaps (`img.src = ''`) for rooms left behind to prevent mobile OOMs.
 */

const _cache = new Map(); // url -> { url, img, status, rooms: Set<string>, tier: number, lastUsed: number, decodeMs: number, width: number, height: number, promise: Promise|null }
const _queue = []; // pending { url, roomId, tier, priority, order }
const _queuedUrls = new Set();

let _inFlight = 0;
let _idleHandle = null;
let _idleIsRaf = false;
let _mountedUrl = null;
let _activeRoomId = null;
let _allowedRooms = new Set();
let _maxCached = 96;
let _maxConcurrency = 3;
let _isLowMem = false;
let _sessionGen = 0;
let _orderCounter = 0;
const FETCH_TIMEOUT_MS = 15000;

const _stats = {
  hits: 0,
  misses: 0,
  prefetched: 0,
  evicted: 0,
  errors: 0,
};

function scheduleIdlePump() {
  if (_idleHandle !== null) return;
  if (_queue.length === 0 || _inFlight >= _maxConcurrency) return;
  const run = () => {
    _idleHandle = null;
    _idleIsRaf = false;
    pumpQueue();
  };
  if (typeof window !== 'undefined' && typeof window.requestIdleCallback === 'function') {
    _idleIsRaf = true;
    _idleHandle = window.requestIdleCallback(run, { timeout: 600 });
  } else {
    _idleIsRaf = false;
    _idleHandle = setTimeout(run, 80);
  }
}

function cancelIdlePump() {
  if (_idleHandle === null) return;
  if (_idleIsRaf && typeof window !== 'undefined' && typeof window.cancelIdleCallback === 'function') {
    window.cancelIdleCallback(_idleHandle);
  } else {
    clearTimeout(_idleHandle);
  }
  _idleHandle = null;
  _idleIsRaf = false;
}

function releaseEntryBitmap(entry) {
  if (!entry || !entry.img) return;
  if (entry.img.parentNode) return; // Never wipe an image currently mounted in the DOM
  try {
    entry.img.onload = null;
    entry.img.onerror = null;
    entry.img.src = '';
    entry.img.removeAttribute('src');
  } catch { /* ignore */ }
  entry.img = null;
}

function evictOneLru(incomingTier) {
  let victimKey = null;
  let victimScore = Infinity;

  for (const [url, entry] of _cache.entries()) {
    if (url === _mountedUrl) continue;
    if (entry.status === 'loading') continue;
    const inActive = _activeRoomId && entry.rooms.has(_activeRoomId);
    // Never evict an active-room hero image (tier <= 1) to make room for a lower-priority adjacent/secondary image
    if (inActive && entry.tier <= 1 && incomingTier > 1) continue;
    // Prefer evicting non-active-room entries first, then higher tier numbers, then oldest lastUsed
    const activePenalty = inActive ? 1e13 : 0;
    const tierPenalty = (10 - Math.min(9, entry.tier)) * 1e11;
    const score = activePenalty + tierPenalty + entry.lastUsed;
    if (score < victimScore) {
      victimScore = score;
      victimKey = url;
    }
  }

  if (victimKey === null) return false;
  const victim = _cache.get(victimKey);
  _cache.delete(victimKey);
  releaseEntryBitmap(victim);
  _stats.evicted++;
  return true;
}

function startFetch(task) {
  const { url, roomId, tier, highPriority } = task;
  const existing = _cache.get(url);
  if (existing) {
    if (roomId) existing.rooms.add(roomId);
    existing.tier = Math.min(existing.tier, tier);
    existing.lastUsed = performance.now();
    return existing.promise;
  }

  // Enforce strict cache ceiling before allocating a new decoded bitmap
  while (_cache.size >= _maxCached) {
    if (!evictOneLru(tier)) {
      return null; // Cache is full of higher-priority active-room images; skip lower-priority item
    }
  }

  const gen = _sessionGen;
  const t0 = performance.now();
  const img = new Image();
  img.decoding = 'async';
  img.referrerPolicy = 'no-referrer-when-downgrade';
  try {
    img.fetchPriority = highPriority ? 'high' : 'low';
  } catch { /* ignore older browsers */ }

  const entry = {
    url,
    img,
    status: 'loading',
    rooms: new Set(roomId ? [roomId] : []),
    tier,
    lastUsed: t0,
    decodeMs: 0,
    width: 0,
    height: 0,
    promise: null,
  };
  _cache.set(url, entry);
  _inFlight++;

  let settled = false;
  let timeoutId = null;
  const finish = (ok) => {
    if (settled) return;
    settled = true;
    if (timeoutId !== null) {
      clearTimeout(timeoutId);
      timeoutId = null;
    }
    _inFlight = Math.max(0, _inFlight - 1);
    // If evicted or session changed to exclude this room while in-flight, immediately drop bitmap!
    const stillTracked = _cache.get(url) === entry;
    const roomStillAllowed = entry.rooms.size === 0 || Array.from(entry.rooms).some((r) => _allowedRooms.has(r));
    if (!stillTracked || (!highPriority && gen !== _sessionGen && !roomStillAllowed && url !== _mountedUrl)) {
      if (stillTracked) _cache.delete(url);
      releaseEntryBitmap(entry);
      if (stillTracked) _stats.evicted++;
    } else if (ok && img.naturalWidth > 0) {
      entry.status = 'ready';
      entry.decodeMs = +(performance.now() - t0).toFixed(1);
      entry.width = img.naturalWidth;
      entry.height = img.naturalHeight;
      entry.lastUsed = performance.now();
      _stats.prefetched++;
    } else {
      entry.status = 'error';
      _cache.delete(url);
      releaseEntryBitmap(entry);
      _stats.errors++;
    }
    if (_queue.length > 0) {
      scheduleIdlePump();
    }
  };

  entry.promise = new Promise((resolve) => {
    const onLoaded = () => {
      img.onload = null;
      img.onerror = null;
      if (typeof img.decode === 'function') {
        img.decode()
          .then(() => { finish(true); resolve(entry); })
          .catch(() => { finish(img.complete && img.naturalWidth > 0); resolve(entry); });
      } else {
        finish(true);
        resolve(entry);
      }
    };
    const onError = () => {
      img.onload = null;
      img.onerror = null;
      finish(false);
      resolve(null);
    };
    timeoutId = setTimeout(() => {
      if (!settled) {
        onError();
      }
    }, FETCH_TIMEOUT_MS);
    img.onload = onLoaded;
    img.onerror = onError;
    img.src = url;
    // Handle synchronous browser memory-cache hit
    if (img.complete && img.naturalWidth > 0) {
      onLoaded();
    }
  });

  return entry.promise;
}

function pumpQueue() {
  if (_queue.length === 0) return;
  // Sort by tier ascending, then priority ascending, then insertion order
  _queue.sort((a, b) => (a.tier - b.tier) || (a.priority - b.priority) || (a.order - b.order));

  while (_inFlight < _maxConcurrency && _queue.length > 0) {
    const task = _queue.shift();
    _queuedUrls.delete(task.url);
    if (!task.highPriority && task.roomId && !_allowedRooms.has(task.roomId)) {
      continue;
    }
    if (_cache.has(task.url)) {
      const ex = _cache.get(task.url);
      if (task.roomId) ex.rooms.add(task.roomId);
      ex.tier = Math.min(ex.tier, task.tier);
      continue;
    }
    if (_cache.size >= _maxCached && task.tier > 1) {
      // Cache is at capacity with active-room heroes; skip lower-priority adjacent/secondary items cleanly
      continue;
    }
    startFetch(task);
  }

  if (_queue.length > 0 && _inFlight < _maxConcurrency) {
    scheduleIdlePump();
  }
}

function enqueueUrl(url, { roomId = null, tier = 1, priority = 0, highPriority = false } = {}) {
  if (!url || typeof url !== 'string') return;
  const existing = _cache.get(url);
  if (existing) {
    if (roomId) existing.rooms.add(roomId);
    existing.tier = Math.min(existing.tier, tier);
    existing.lastUsed = performance.now();
    return;
  }
  if (highPriority) {
    // Remove from idle queue if already pending and launch immediately
    if (_queuedUrls.has(url)) {
      _queuedUrls.delete(url);
      const idx = _queue.findIndex((q) => q.url === url);
      if (idx >= 0) _queue.splice(idx, 1);
    }
    startFetch({ url, roomId, tier: 0, priority: 0, highPriority: true });
    return;
  }
  if (_queuedUrls.has(url)) {
    const existingTask = _queue.find((q) => q.url === url);
    if (existingTask) {
      existingTask.tier = Math.min(existingTask.tier, tier);
      existingTask.priority = Math.min(existingTask.priority, priority);
      if (roomId && existingTask.tier === tier) existingTask.roomId = roomId;
    }
    return;
  }
  _queuedUrls.add(url);
  _queue.push({ url, roomId, tier, priority, highPriority: false, order: ++_orderCounter });
}

/** Configure mobile/low-memory vs desktop caps once renderer profile is known. */
export function configureProductImagePrefetch({ isMobile = false, lowMem = false } = {}) {
  _isLowMem = Boolean(isMobile || lowMem);
  _maxCached = _isLowMem ? 36 : 96;
  _maxConcurrency = _isLowMem ? 2 : 3;
}

/**
 * Evict cached product images that belong ONLY to rooms outside `allowedRoomIds`
 * and purge any queued tasks for left-behind rooms.
 */
export function evictProductImagesExcept(allowedRoomIds, activeRoomId = null) {
  _sessionGen++;
  _activeRoomId = activeRoomId || _activeRoomId;
  _allowedRooms = new Set(allowedRoomIds || []);

  // Purge stale queued tasks for rooms left behind
  for (let i = _queue.length - 1; i >= 0; i--) {
    const t = _queue[i];
    if (t.roomId && !_allowedRooms.has(t.roomId)) {
      _queuedUrls.delete(t.url);
      _queue.splice(i, 1);
    }
  }
  if (_queue.length === 0) {
    cancelIdlePump();
  }

  for (const [url, entry] of _cache.entries()) {
    if (url === _mountedUrl) continue;
    for (const r of Array.from(entry.rooms)) {
      if (!_allowedRooms.has(r)) entry.rooms.delete(r);
    }
    if (entry.rooms.size === 0) {
      _cache.delete(url);
      releaseEntryBitmap(entry);
      _stats.evicted++;
    }
  }
}

/**
 * Queue idle, low-priority prefetch of product detail photos for the active room
 * (Tier 1: hero photo of every displayed product) and optionally adjacent rooms
 * (Tier 2: hero photo of preloaded next/prev room products).
 */
export function prefetchRoomProductImages({
  activeRoomId,
  activeProducts = [],
  adjacentRooms = [], // [{ roomId, products }]
  includeSecondaryOnDesktop = true,
} = {}) {
  if (!activeRoomId) return;
  _activeRoomId = activeRoomId;
  _allowedRooms.add(activeRoomId);
  for (const adj of adjacentRooms) {
    if (adj?.roomId) _allowedRooms.add(adj.roomId);
  }

  // Tier 1: Hero detail image (imgs[0]) for every product displayed in the active room
  const activeLimit = _isLowMem ? _maxCached : activeProducts.length;
  for (let i = 0; i < Math.min(activeProducts.length, activeLimit); i++) {
    const p = activeProducts[i];
    const imgs = p?.images;
    if (imgs && imgs.length > 0 && imgs[0]) {
      enqueueUrl(imgs[0], { roomId: activeRoomId, tier: 1, priority: i });
    }
  }

  // Tier 2: Hero detail image for adjacent preloaded room(s), respecting mobile headroom
  let adjBudget = Math.max(0, _maxCached - Math.min(activeProducts.length, activeLimit));
  for (let a = 0; a < adjacentRooms.length && adjBudget > 0; a++) {
    const adj = adjacentRooms[a];
    if (!adj?.roomId || !adj.products?.length) continue;
    const take = Math.min(adj.products.length, adjBudget);
    for (let i = 0; i < take; i++) {
      const imgs = adj.products[i]?.images;
      if (imgs && imgs.length > 0 && imgs[0]) {
        enqueueUrl(imgs[0], { roomId: adj.roomId, tier: 2 + a, priority: i });
      }
    }
    adjBudget -= take;
  }

  // Tier 3 (desktop only, when generous cache headroom remains): warm 2nd view for active room pieces
  if (!_isLowMem && includeSecondaryOnDesktop && activeProducts.length <= 30) {
    const secondaryHeadroom = Math.max(0, Math.floor(_maxCached * 0.75) - activeProducts.length);
    let added = 0;
    for (let i = 0; i < activeProducts.length && added < secondaryHeadroom; i++) {
      const imgs = activeProducts[i]?.images;
      if (imgs && imgs.length > 1 && imgs[1]) {
        enqueueUrl(imgs[1], { roomId: activeRoomId, tier: 4, priority: i });
        added++;
      }
    }
  }

  scheduleIdlePump();
}

/**
 * High-priority prefetch for a single product when the user hovers, taps/zooms,
 * or opens its asset window (warms hero + secondary gallery thumbnails immediately).
 */
export function prefetchProductImmediate(product, { maxImages = 4 } = {}) {
  const imgs = product?.images;
  if (!imgs || imgs.length === 0) return null;
  const roomId = product._roomId || _activeRoomId;
  const count = Math.min(imgs.length, _isLowMem ? Math.min(3, maxImages) : maxImages);
  // Hero image gets immediate high-priority fetch
  enqueueUrl(imgs[0], { roomId, tier: 0, priority: 0, highPriority: true });
  // Additional thumbnails queued right behind it at tier 0
  for (let i = 1; i < count; i++) {
    if (imgs[i]) {
      enqueueUrl(imgs[i], { roomId, tier: 0, priority: i, highPriority: false });
    }
  }
  scheduleIdlePump();
  return _cache.get(imgs[0])?.promise || null;
}

/**
 * Acquire a cached pre-decoded HTMLImageElement for direct zero-copy mounting into `#folio-img`.
 * Returns `{ img, hit, entry }` if a decoded image is ready, or `{ img: null, hit: false, entry }` otherwise.
 */
export function acquirePrefetchedImage(url, roomId = null) {
  if (!url) return { img: null, hit: false, entry: null };
  const entry = _cache.get(url);
  if (entry && entry.status === 'ready' && entry.img && entry.img.complete && entry.img.naturalWidth > 0) {
    entry.lastUsed = performance.now();
    if (roomId) entry.rooms.add(roomId);
    _mountedUrl = url;
    _stats.hits++;
    return { img: entry.img, hit: true, entry };
  }
  _stats.misses++;
  // Start/promote fetch in cache so subsequent opens/thumbnails of this URL hit cache
  enqueueUrl(url, { roomId: roomId || _activeRoomId, tier: 0, priority: 0, highPriority: true });
  return { img: null, hit: false, entry: _cache.get(url) || null };
}

/** Mark that no prefetched image is currently pinned in the open folio DOM. */
export function releaseMountedProductImage(url = null) {
  if (!url || _mountedUrl === url) {
    _mountedUrl = null;
  }
}

/** Inspect live cache & prefetch queue metrics (used for QA & telemetry). */
export function getProductImagePrefetchStats() {
  let ready = 0;
  let loading = 0;
  const byRoom = {};
  for (const entry of _cache.values()) {
    if (entry.status === 'ready') ready++;
    else if (entry.status === 'loading') loading++;
    for (const r of entry.rooms) {
      byRoom[r] = (byRoom[r] || 0) + 1;
    }
  }
  return {
    cachedTotal: _cache.size,
    ready,
    loading,
    queued: _queue.length,
    inFlight: _inFlight,
    maxCached: _maxCached,
    maxConcurrency: _maxConcurrency,
    isLowMem: _isLowMem,
    activeRoomId: _activeRoomId,
    byRoom,
    ..._stats,
  };
}
