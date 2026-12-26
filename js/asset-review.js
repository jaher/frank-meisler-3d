/**
 * Frank Meisler 3D Fine Art Gallery — Asset Review Stand Mode
 *
 * Dedicated single-asset inspection stage built for side-by-side quality review:
 * - Presents ONE sculpture at a time at full-res LOD0 + POM on a classical Old Jaffa
 *   museum pedestal stand inside a distraction-free sunlit lime-plaster cyclorama bay
 * - Smooth lateral slide switching (Prev / Next buttons, ← / → or A / D keys, touch swipe)
 * - Auto-framed 46° close-up lens + smooth 360° orbit drag, scroll/pinch zoom & turntable spin
 * - Dedicated 3-point museum studio lighting (uses existing constant-count lightRig -> 0 recompiles)
 * - Quick "Needs Work" feedback flagger (F key, localStorage persistence, 1-click Copy List)
 * - Instant real-photo comparison via existing Product Folio modal (I / Enter)
 * - Bounded 3-SKU review cache ({prev, current, next}) with full GPU disposal on exit
 */

import * as THREE from 'three';
import {
  ROOM_META_MAP,
  formatPrice,
  formatDims,
} from './catalog.js?v=20261226-10';
import {
  getArchMaterials,
  createClassicalRoundColumnGeos,
  createBeveledBoxGeometry,
} from './gallery.js?v=20261226-10';
import {
  reviewSkuKey,
  loadReviewFullResSculpture,
  prefetchReviewSculpture,
  pruneReviewCacheExcept,
  disposeReviewAssets,
} from './models/index.js?v=20261226-10';
import { prefetchProductImmediate } from './product-image-prefetch.js?v=20261226-10';

const STAND_Y = 0.92;
const DEFAULT_AZIMUTH = 0.24;
const DEFAULT_POLAR = 1.44;
const REVIEW_FOV = 46;
const FLAGS_STORAGE_KEY = 'meisler_review_flags_v1';

function easeOutCubic(t) {
  const u = 1 - Math.max(0, Math.min(1, t));
  return 1 - u * u * u;
}

export class AssetReviewController {
  constructor(app) {
    this.app = app;
    this.active = false;

    // 3D Stage objects
    this.root = null;
    this.stageGeos = [];
    this.stageMats = [];
    this.standGroup = null;
    this.standScalable = null;
    this.topShadowMesh = null;
    this.wallEaselGroup = null;
    this.carouselGroup = null;

    // Active & outgoing lateral slide slots
    this.activeSlot = null;     // { group, sculpture, startX, targetX, t, product }
    this.outgoingSlot = null;   // { group, startX, targetX, t }
    this._loadSeq = 0;

    // Scope & list state
    this.scopeId = 'all';       // 'all' | roomId
    this.onlyFlagged = false;
    this.items = [];
    this.currentIndex = 0;
    this.isLoadingAsset = false;

    // Feedback flags persisted in localStorage: Map<sku, { sku, name, roomId, roomLabel }>
    this.flags = this._loadFlags();

    // Camera orbit state (spherical around (0, targetY, 0))
    this.azimuth = DEFAULT_AZIMUTH;
    this.targetAzimuth = DEFAULT_AZIMUTH;
    this.polar = DEFAULT_POLAR;
    this.targetPolar = DEFAULT_POLAR;
    this.zoom = 1.0;
    this.targetZoom = 1.0;
    this.baseDist = 1.25;
    this.targetBaseDist = 1.25;
    this.focusY = STAND_Y + 0.16;
    this.targetFocusY = STAND_Y + 0.16;
    this.spinEnabled = false;
    this.spinAngle = 0;

    // Pointer / touch orbit & pinch state
    this._pointers = new Map();
    this._dragging = false;
    this._lastDragX = 0;
    this._lastDragY = 0;
    this._pinchDist0 = 0;
    this._pinchZoom0 = 1.0;
    this._swipeStart = null;
    this._savedCamState = null;

    // DOM elements
    this.hud = document.getElementById('review-hud');
    this.scopeSelect = document.getElementById('review-scope');
    this.counterEl = document.getElementById('review-counter');
    this.lodBadgeEl = document.getElementById('review-lod-badge');
    this.prevBtn = document.getElementById('review-prev');
    this.nextBtn = document.getElementById('review-next');
    this.prevPreviewEl = document.getElementById('review-prev-label');
    this.nextPreviewEl = document.getElementById('review-next-label');
    this.spinBtn = document.getElementById('review-spin');
    this.resetBtn = document.getElementById('review-reset');
    this.photoBtn = document.getElementById('review-photo');
    this.flagBtn = document.getElementById('review-flag');
    this.flaggedFilterBtn = document.getElementById('review-flagged-filter');
    this.copyFlagsBtn = document.getElementById('review-copy-flags');
    this.exitBtn = document.getElementById('review-exit');
    this.titleEl = document.getElementById('review-title');
    this.skuEl = document.getElementById('review-sku');
    this.roomBadgeEl = document.getElementById('review-room-badge');
    this.priceEl = document.getElementById('review-price');
    this.dimsEl = document.getElementById('review-dims');
    this.captionEl = document.getElementById('review-caption');
    this.toastEl = document.getElementById('review-toast');
    this.emptyNoticeEl = document.getElementById('review-empty');
    this._toastTimer = null;

    this._boundEvents = false;
    this._bindDomEvents();
  }

  _loadFlags() {
    const map = new Map();
    try {
      const raw = window.localStorage?.getItem(FLAGS_STORAGE_KEY);
      if (!raw) return map;
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) {
        for (const rec of arr) {
          if (rec && rec.sku) map.set(String(rec.sku), rec);
        }
      }
    } catch (_) {}
    return map;
  }

  _saveFlags() {
    try {
      window.localStorage?.setItem(FLAGS_STORAGE_KEY, JSON.stringify(Array.from(this.flags.values())));
    } catch (_) {}
  }

  _showToast(msg) {
    if (!this.toastEl) return;
    this.toastEl.textContent = msg;
    this.toastEl.classList.remove('hidden');
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => {
      this.toastEl?.classList.add('hidden');
    }, 2200);
  }

  _bindDomEvents() {
    if (this._boundEvents) return;
    this._boundEvents = true;

    // Prevent clicks on review HUD controls from initiating canvas orbit drag
    if (this.hud) {
      this.hud.addEventListener('pointerdown', (e) => {
        if (e.target.closest('button, select, input, .review-topbar, .review-caption-card, .review-arrow-btn')) {
          e.stopPropagation();
        }
      });
    }

    this.prevBtn?.addEventListener('click', () => this.step(-1));
    this.nextBtn?.addEventListener('click', () => this.step(1));
    this.exitBtn?.addEventListener('click', () => this.app.exitReviewMode());
    this.resetBtn?.addEventListener('click', () => this.resetView());
    this.spinBtn?.addEventListener('click', () => this.toggleSpin());
    this.photoBtn?.addEventListener('click', () => this.openCurrentPhoto());
    this.flagBtn?.addEventListener('click', () => this.toggleFlagCurrent());
    this.flaggedFilterBtn?.addEventListener('click', () => this.toggleFlaggedFilter());
    this.copyFlagsBtn?.addEventListener('click', () => this.copyFlaggedReport());

    this.scopeSelect?.addEventListener('change', () => {
      this.onlyFlagged = false;
      this.setScope(this.scopeSelect.value);
    });

    // Canvas orbit / zoom / swipe listeners (only active when this.active === true!)
    const canvas = this.app.canvas;
    if (!canvas) return;

    canvas.addEventListener('pointerdown', (e) => {
      if (!this.active || this.app.folio?.isOpen) return;
      if (e.button !== undefined && e.button !== 0 && e.pointerType === 'mouse') return;
      this._pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this._pointers.size === 1) {
        this._dragging = true;
        this._lastDragX = e.clientX;
        this._lastDragY = e.clientY;
        this._swipeStart = { x: e.clientX, y: e.clientY, t: performance.now() };
      } else if (this._pointers.size === 2) {
        this._dragging = false;
        const pts = Array.from(this._pointers.values());
        this._pinchDist0 = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y) || 1;
        this._pinchZoom0 = this.targetZoom;
      }
    });

    window.addEventListener('pointermove', (e) => {
      if (!this.active || !this._pointers.has(e.pointerId)) return;
      this._pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (this._pointers.size === 1 && this._dragging) {
        const dx = e.clientX - this._lastDragX;
        const dy = e.clientY - this._lastDragY;
        this._lastDragX = e.clientX;
        this._lastDragY = e.clientY;
        this.targetAzimuth -= dx * 0.0085;
        this.targetPolar = Math.max(0.32, Math.min(1.62, this.targetPolar - dy * 0.0068));
        this.app.requestRender();
      } else if (this._pointers.size === 2) {
        const pts = Array.from(this._pointers.values());
        const d = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y) || 1;
        this.targetZoom = Math.max(0.45, Math.min(2.15, this._pinchZoom0 * (this._pinchDist0 / d)));
        this.app.requestRender();
      }
    });

    const releasePointer = (e) => {
      if (!this._pointers.has(e.pointerId)) return;
      this._pointers.delete(e.pointerId);
      if (this._pointers.size === 0) {
        this._dragging = false;
        this._swipeStart = null;
      } else if (this._pointers.size === 1) {
        const rem = Array.from(this._pointers.values())[0];
        this._dragging = true;
        this._lastDragX = rem.x;
        this._lastDragY = rem.y;
      }
    };
    window.addEventListener('pointerup', releasePointer);
    window.addEventListener('pointercancel', releasePointer);

    canvas.addEventListener('wheel', (e) => {
      if (!this.active || this.app.folio?.isOpen) return;
      e.preventDefault();
      e.stopPropagation();
      const factor = Math.exp(e.deltaY * 0.0012);
      this.targetZoom = Math.max(0.45, Math.min(2.15, this.targetZoom * factor));
      this.app.requestRender();
    }, { passive: false, capture: true });

    canvas.addEventListener('dblclick', () => {
      if (!this.active || this.app.folio?.isOpen) return;
      this.resetView();
    });
  }

  _populateScopeSelect() {
    if (!this.scopeSelect || !this.app.catalog) return;
    const prevVal = this.scopeId;
    this.scopeSelect.innerHTML = '';

    const allOpt = document.createElement('option');
    allOpt.value = 'all';
    allOpt.textContent = `ALL GALLERY ASSETS (${this.app.catalog.items.length})`;
    this.scopeSelect.appendChild(allOpt);

    for (const [roomId, meta] of ROOM_META_MAP.entries()) {
      const list = this.app.catalog.byRoom.get(roomId) || [];
      if (!list.length) continue;
      const opt = document.createElement('option');
      opt.value = roomId;
      opt.textContent = `${meta.label.toUpperCase()} (${list.length})`;
      this.scopeSelect.appendChild(opt);
    }
    this.scopeSelect.value = prevVal;
  }

  _buildStage() {
    if (this.root) return;
    const mats = getArchMaterials(this.app.getAssetVersion(), () => this.app.requestRender());

    const root = new THREE.Group();
    root.name = 'asset-review-stage';
    this.stageGeos = [];
    this.stageMats = [];

    const trackGeo = (g) => {
      this.stageGeos.push(g);
      return g;
    };

    // 1. Sunlit Old Jaffa Whitewashed Lime-Plaster 360° Studio Cyclorama Enclosure
    const wallR = 4.9;
    const wallH = 4.6;
    const wallGeo = trackGeo(new THREE.CylinderGeometry(wallR, wallR, wallH, 48, 1, true));
    // Invert normals cleanly by scaling X by -1? Better: BackSide material on a dedicated clone of jaffaPlaster!
    const wallUv = wallGeo.attributes.uv;
    const wallCircumf = Math.PI * 2 * wallR;
    for (let i = 0; i < wallUv.count; i++) {
      wallUv.setXY(i, wallUv.getX(i) * (wallCircumf / 1.85), wallUv.getY(i) * (wallH / 1.85));
    }
    wallUv.needsUpdate = true;
    const cycloMat = mats.jaffaPlaster.clone();
    cycloMat.side = THREE.BackSide;
    this.stageMats.push(cycloMat);
    const cycloWall = new THREE.Mesh(wallGeo, cycloMat);
    cycloWall.position.y = wallH * 0.5;
    cycloWall.receiveShadow = true;
    cycloWall.name = 'review-cyclorama-wall';
    root.add(cycloWall);

    // Closed whitewashed plaster studio dome ceiling
    const ceilGeo = trackGeo(new THREE.CircleGeometry(wallR + 0.05, 48));
    ceilGeo.rotateX(Math.PI / 2);
    const ceilMesh = new THREE.Mesh(ceilGeo, mats.jaffaPlaster);
    ceilMesh.position.y = wallH;
    root.add(ceilMesh);

    // Subtle molded cream baseboard ring anchoring the studio bay
    const baseRingGeo = trackGeo(new THREE.CylinderGeometry(wallR - 0.02, wallR - 0.02, 0.12, 48, 1, true));
    const baseRingMat = mats.creamMolding.clone();
    baseRingMat.side = THREE.BackSide;
    this.stageMats.push(baseRingMat);
    const baseRing = new THREE.Mesh(baseRingGeo, baseRingMat);
    baseRing.position.y = 0.06;
    root.add(baseRing);

    // 2. Honed Cream Travertine Tile Studio Floor (exact photographic PBR!)
    const floorGeo = trackGeo(new THREE.CircleGeometry(wallR + 0.05, 48));
    floorGeo.rotateX(-Math.PI / 2);
    const fUv = floorGeo.attributes.uv;
    for (let i = 0; i < fUv.count; i++) {
      fUv.setXY(i, (fUv.getX(i) - 0.5) * (wallR * 2 / 1.24), (fUv.getY(i) - 0.5) * (wallR * 2 / 1.24));
    }
    fUv.needsUpdate = true;
    const floorMesh = new THREE.Mesh(floorGeo, mats.floorTile);
    floorMesh.receiveShadow = true;
    floorMesh.name = 'review-travertine-floor';
    root.add(floorMesh);

    // Overhead brushed-brass museum studio lighting ring accent
    const haloGeo = trackGeo(new THREE.TorusGeometry(1.55, 0.016, 12, 48));
    haloGeo.rotateX(Math.PI / 2);
    const haloMesh = new THREE.Mesh(haloGeo, mats.antiqueGoldTrim);
    haloMesh.position.y = 3.25;
    root.add(haloMesh);

    // 3. Classical Museum Inspection Pedestal / Stand at (0, 0, 0) (exact top surface at y = STAND_Y!)
    const standGroup = new THREE.Group();
    standGroup.name = 'review-museum-pedestal';
    const standScalable = new THREE.Group();
    standGroup.add(standScalable);

    const rc = createClassicalRoundColumnGeos();
    for (const g of [rc.baseGeo, rc.shaftGeo, rc.capGeo, rc.brassCollarGeo, rc.topGeo, rc.shadowGeo]) {
      this.stageGeos.push(g);
    }

    const baseW = 0.54;
    const baseH = 0.098;
    const topH = 0.032;
    const brassH = 0.010;
    const capH = 0.082;
    const shaftH = STAND_Y - baseH - capH - brassH - topH;

    const floorShadow = new THREE.Mesh(rc.shadowGeo, mats.contactShadowCircle);
    floorShadow.scale.set(baseW + 0.24, 1, baseW + 0.24);
    floorShadow.position.y = 0.0025;
    standScalable.add(floorShadow);

    const baseMesh = new THREE.Mesh(rc.baseGeo, mats.creamMolding);
    baseMesh.scale.set(baseW + 0.055, baseH, baseW + 0.055);
    baseMesh.position.y = baseH * 0.5;
    baseMesh.castShadow = true;
    baseMesh.receiveShadow = true;
    standScalable.add(baseMesh);

    const shaftMesh = new THREE.Mesh(rc.shaftGeo, mats.creamLacquer);
    shaftMesh.scale.set(baseW - 0.10, shaftH, baseW - 0.10);
    shaftMesh.position.y = baseH + shaftH * 0.5;
    shaftMesh.castShadow = true;
    shaftMesh.receiveShadow = true;
    standScalable.add(shaftMesh);

    const capMesh = new THREE.Mesh(rc.capGeo, mats.creamMolding);
    capMesh.scale.set(baseW + 0.036, capH, baseW + 0.036);
    capMesh.position.y = STAND_Y - topH - brassH - capH * 0.5;
    capMesh.castShadow = true;
    capMesh.receiveShadow = true;
    standScalable.add(capMesh);

    const brassCollar = new THREE.Mesh(rc.brassCollarGeo, mats.antiqueGoldTrim);
    brassCollar.scale.set(baseW - 0.004, brassH, baseW - 0.004);
    brassCollar.position.y = STAND_Y - topH - brassH * 0.5;
    standScalable.add(brassCollar);

    const topSlab = new THREE.Mesh(rc.topGeo, mats.blackGraniteTop);
    topSlab.scale.set(baseW + 0.060, topH, baseW + 0.060);
    topSlab.position.y = STAND_Y - topH * 0.5;
    topSlab.castShadow = true;
    topSlab.receiveShadow = true;
    topSlab.name = 'review-pedestal-top';
    standScalable.add(topSlab);

    // Soft circular contact shadow directly under the reviewed sculpture on the granite tabletop
    const topShadowGeo = trackGeo(new THREE.PlaneGeometry(1, 1));
    topShadowGeo.rotateX(-Math.PI / 2);
    const topShadowMesh = new THREE.Mesh(topShadowGeo, mats.contactShadowCircle);
    topShadowMesh.position.y = STAND_Y + 0.0012;
    topShadowMesh.scale.set(0.24, 1, 0.24);
    standGroup.add(topShadowMesh);
    this.topShadowMesh = topShadowMesh;

    // Slim brushed-brass museum easel support tucked behind thin wall-mounted reliefs when inspected on the stand
    const wallEasel = new THREE.Group();
    const easelBaseGeo = trackGeo(createBeveledBoxGeometry(0.18, 0.010, 0.11, 0.002, 1, 2.5));
    const easelBase = new THREE.Mesh(easelBaseGeo, mats.antiqueGoldTrim);
    easelBase.position.set(0, 0.005, -0.065);
    wallEasel.add(easelBase);
    const easelStrutGeo = trackGeo(new THREE.CylinderGeometry(0.005, 0.006, 0.26, 12));
    for (const ex of [-0.055, 0.055]) {
      const strut = new THREE.Mesh(easelStrutGeo, mats.brushedBrass);
      strut.position.set(ex, 0.125, -0.068);
      strut.rotation.x = -0.22;
      wallEasel.add(strut);
    }
    wallEasel.position.set(0, STAND_Y, 0);
    wallEasel.visible = false;
    standGroup.add(wallEasel);
    this.wallEaselGroup = wallEasel;

    root.add(standGroup);
    this.standGroup = standGroup;
    this.standScalable = standScalable;

    // 5. Lateral Carousel Container holding incoming / outgoing sculpture slots
    const carouselGroup = new THREE.Group();
    carouselGroup.name = 'review-asset-carousel';
    root.add(carouselGroup);
    this.carouselGroup = carouselGroup;

    this.root = root;
  }

  /** Studio 3-point lighting descriptor consumed by app.lightRig (0 new lights, 0 shader recompiles!). */
  getStudioLightLayout() {
    return {
      keyPos: [-1.55, 3.15, 1.85],
      fillPos: [2.10, 2.35, 1.25],
      shSpan: 1.45,
      spotDefs: [
        // Crisp warm front-3/4 museum key spotlight sculpting reliefs, bronze & gold
        [-1.30, 2.70, 1.80, 0, STAND_Y + 0.24, 0, 10.0, 0.68],
        // Clean rear-right rim accent separating silhouette & catching specular metal edges
        [1.65, 2.45, -1.65, 0, STAND_Y + 0.26, 0, 9.0, 0.72],
      ],
      washPoints: [
        // Balanced studio cyclorama & front fill points
        [0.0, 2.35, -2.55, 0xfff1df, 3.0],
        [0.0, 2.45, 2.35, 0xfff8f0, 2.5],
      ],
    };
  }

  _applyStudioLights() {
    const rig = this.app.lightRig;
    if (!rig) return;
    const ll = this.getStudioLightLayout();

    rig.keyLight.position.set(ll.keyPos[0], ll.keyPos[1], ll.keyPos[2]);
    rig.keyLight.target.position.set(0, STAND_Y + 0.15, 0);
    rig.keyLight.target.updateMatrixWorld();
    rig.keyLight.shadow.camera.left = -ll.shSpan;
    rig.keyLight.shadow.camera.right = ll.shSpan;
    rig.keyLight.shadow.camera.top = ll.shSpan;
    rig.keyLight.shadow.camera.bottom = -ll.shSpan;
    rig.keyLight.shadow.camera.updateProjectionMatrix();

    if (rig.fillLight) {
      rig.fillLight.position.set(ll.fillPos[0], ll.fillPos[1], ll.fillPos[2]);
      rig.fillLight.target.position.set(0, STAND_Y + 0.15, 0);
      rig.fillLight.target.updateMatrixWorld();
    }

    for (let i = 0; i < 2; i++) {
      const sDef = ll.spotDefs[i];
      const sp = rig.activeSpots[i];
      if (sDef && sp) {
        sp.position.set(sDef[0], sDef[1], sDef[2]);
        sp.target.position.set(sDef[3], sDef[4], sDef[5]);
        sp.target.updateMatrixWorld();
        sp.intensity = sDef[6];
        sp.angle = sDef[7];
      }
      const wDef = ll.washPoints[i];
      const pt = rig.activeWashes[i];
      if (wDef && pt) {
        pt.position.set(wDef[0], wDef[1], wDef[2]);
        pt.color.setHex(wDef[3]);
        pt.intensity = wDef[4];
      }
    }

    // Silence neighbor-room lights while inside the standalone studio bay
    if (rig.nextSpot) rig.nextSpot.intensity = 0;
    if (rig.prevSpot) rig.prevSpot.intensity = 0;
    for (const pt of [...(rig.nextWashes || []), ...(rig.prevWashes || [])]) {
      pt.intensity = 0;
    }
  }

  enter({ scopeRoomId = null, startSku = null } = {}) {
    if (this.active) {
      if (scopeRoomId) this.setScope(scopeRoomId, startSku);
      return;
    }

    this._buildStage();
    this._populateScopeSelect();

    // Save current walkthrough camera pose so Exit returns seamlessly to exact gallery spot
    this._savedCamState = {
      pos: this.app.camera.position.clone(),
      width: window.innerWidth,
      height: window.innerHeight,
      view: this.app.camera.view?.enabled ? { ...this.app.camera.view } : null,
      fov: this.app.camera.fov,
      targetFov: this.app.targetFov,
      yaw: this.app.walkthrough.yaw,
      pitch: this.app.walkthrough.pitch,
    };

    // Close overlapping panels & pause gallery walkthrough BEFORE hiding rooms
    this.app.walkthrough.exitPointerLock();
    this.app.hideTooltip();
    this.app.closeCatalogDrawer();
    this.app.closeRoomJumpMenu();
    if (this.app.folio?.isOpen) this.app.folio.close(true);
    this.app.walkthrough.enabled = false;

    if (this.app.currentRoom?.root) this.app.currentRoom.root.visible = false;
    if (this.app.nextNeighborRoom?.root) this.app.nextNeighborRoom.root.visible = false;
    if (this.app.prevNeighborRoom?.root) this.app.prevNeighborRoom.root.visible = false;

    this.app.scene.add(this.root);
    this.active = true;
    this._applyStudioLights();

    this.app.camera.clearViewOffset();
    this.app.camera.fov = REVIEW_FOV;
    this.app.camera.updateProjectionMatrix();
    this.app.targetFov = REVIEW_FOV;

    // Toggle HUD classes cleanly
    document.body.classList.add('review-mode-active');
    this.hud?.classList.remove('hidden');
    this.hud?.setAttribute('aria-hidden', 'false');

    const initialScope = scopeRoomId || 'all';
    const roomFirstSku = !scopeRoomId ? (this.app.currentRoom?.interactables?.[0]?.product?.sku || null) : null;
    const initialSku = startSku || this.app.focusedEntry?.product?.sku || roomFirstSku;
    this.onlyFlagged = false;
    this.setScope(initialScope, initialSku);
    this.app.requestRender({ updateShadows: true });
  }

  exit() {
    if (!this.active) return;
    this.active = false;
    this._loadSeq++;
    this._pointers.clear();
    this._dragging = false;

    if (this.app.folio?.isOpen) {
      this.app.folio.close(true);
    }

    // Clear lateral carousel slots cleanly
    if (this.activeSlot?.group && this.carouselGroup) {
      this.carouselGroup.remove(this.activeSlot.group);
    }
    if (this.outgoingSlot?.group && this.carouselGroup) {
      this.carouselGroup.remove(this.outgoingSlot.group);
    }
    this.activeSlot = null;
    this.outgoingSlot = null;

    // Remove & dispose review stage geometries/materials + bounded review GLB cache -> exact +0 leak!
    if (this.root) {
      this.app.scene.remove(this.root);
      for (const g of this.stageGeos) {
        try { g.dispose(); } catch (_) {}
      }
      for (const m of this.stageMats) {
        try { m.dispose(); } catch (_) {}
      }
      this.stageGeos = [];
      this.stageMats = [];
      this.root = null;
      this.standGroup = null;
      this.standScalable = null;
      this.topShadowMesh = null;
      this.wallEaselGroup = null;
      this.carouselGroup = null;
    }
    disposeReviewAssets();
    if (this.app.renderer?.renderLists) {
      this.app.renderer.renderLists.dispose();
    }

    // Restore untouched gallery rooms, lights, HUD & walkthrough camera
    if (this.app.currentRoom?.root) this.app.currentRoom.root.visible = true;
    this.app.syncLightRig();

    if (this._savedCamState) {
      // The device may have rotated in the studio.
      const entry = this.app.focusedEntry;
      const focusedFov = entry && this.app.getZoomFovForEntry(entry);
      const { width, height, view, fov } = this._savedCamState;
      if (width === window.innerWidth && height === window.innerHeight) {
        // A glide may still be in progress. Resume at the actual lens
        // position, then continue towards the newly calculated target.
        this.app.camera.fov = fov;
        if (view) {
          this.app.camera.setViewOffset(
            view.fullWidth, view.fullHeight, view.offsetX, view.offsetY, view.width, view.height
          );
        } else {
          this.app.camera.clearViewOffset();
        }
      } else {
        this.app.updateFocusOffset();
        this.app.camera.fov = focusedFov || fov || this.app.defaultFov;
      }
      this.app.camera.updateProjectionMatrix();
      this.app.targetFov = focusedFov || this._savedCamState.targetFov || this.app.defaultFov;
      this.app.walkthrough.pos.copy(this._savedCamState.pos);
      this.app.walkthrough.yaw = this._savedCamState.yaw;
      this.app.walkthrough.pitch = this._savedCamState.pitch;
      this.app.walkthrough.syncCamera();
    }
    this.app.walkthrough.enabled = true;

    document.body.classList.remove('review-mode-active');
    this.hud?.classList.add('hidden');
    this.hud?.setAttribute('aria-hidden', 'true');

    if (this.app.currentRoom?.updatePortals) {
      this.app.currentRoom.updatePortals(this.app.camera);
    }
    this.app.requestRender({ updateShadows: true });
  }

  _rebuildItemList() {
    const cat = this.app.catalog;
    if (!cat) {
      this.items = [];
      return;
    }
    let base = [];
    if (this.scopeId === 'all') {
      // Ordered cleanly by gallery room progression across all 18 rooms
      for (const roomId of ROOM_META_MAP.keys()) {
        const roomProds = cat.byRoom.get(roomId) || [];
        base.push(...roomProds);
      }
    } else {
      base = [...(cat.byRoom.get(this.scopeId) || [])];
    }

    if (this.onlyFlagged) {
      base = base.filter((p) => this.flags.has(String(p.sku)));
    }
    this.items = base;
  }

  setScope(scopeId, startSku = null) {
    this.scopeId = scopeId === 'all' || ROOM_META_MAP.has(scopeId) ? scopeId : 'all';
    if (this.scopeSelect) this.scopeSelect.value = this.scopeId;
    this._rebuildItemList();

    if (!this.items.length) {
      this._renderEmptyState();
      return;
    }
    this.emptyNoticeEl?.classList.add('hidden');

    let startIdx = 0;
    if (startSku) {
      const upper = String(startSku).toUpperCase();
      const found = this.items.findIndex((p) => String(p.sku).toUpperCase() === upper);
      if (found >= 0) startIdx = found;
    }
    this.goToIndex(startIdx, 0);
  }

  _renderEmptyState() {
    if (this.activeSlot?.group && this.carouselGroup) {
      this.carouselGroup.remove(this.activeSlot.group);
    }
    this.activeSlot = null;
    this.emptyNoticeEl?.classList.remove('hidden');
    if (this.counterEl) this.counterEl.textContent = '0 / 0';
    if (this.titleEl) this.titleEl.textContent = 'No Flagged Assets in Scope';
    if (this.skuEl) this.skuEl.textContent = '—';
    this._updateFlagUi();
    this.app.requestRender();
  }

  getCurrentProduct() {
    if (!this.items.length) return null;
    return this.items[this.currentIndex] || null;
  }

  step(delta) {
    if (!this.active || !this.items.length) return;
    const n = this.items.length;
    const nextIdx = (this.currentIndex + delta + n) % n;
    this.goToIndex(nextIdx, delta >= 0 ? 1 : -1);
  }

  goToIndex(index, direction = 0) {
    if (!this.active || !this.items.length) return;
    const n = this.items.length;
    this.currentIndex = ((index % n) + n) % n;
    const product = this.items[this.currentIndex];
    const roomId = product._roomId;
    const mySeq = ++this._loadSeq;

    // Reset spin angle gently when moving to a fresh asset (keep camera orbit angle intuitive or ease cleanly)
    this.spinAngle = 0;
    this.targetAzimuth = DEFAULT_AZIMUTH;
    this.targetPolar = DEFAULT_POLAR;
    this.targetZoom = 1.0;

    // Kick off smooth lateral exit of previous asset immediately if switching laterally
    const slideDist = Math.max(0.75, Math.min(1.45, this.baseDist * 0.85));
    if (this.outgoingSlot?.group && this.carouselGroup) {
      this.carouselGroup.remove(this.outgoingSlot.group);
      this.outgoingSlot = null;
    }
    if (this.activeSlot?.group) {
      if (direction !== 0) {
        this.outgoingSlot = {
          group: this.activeSlot.group,
          startX: this.activeSlot.group.position.x,
          targetX: -direction * slideDist,
          t: 0,
        };
      } else if (this.carouselGroup) {
        this.carouselGroup.remove(this.activeSlot.group);
      }
      this.activeSlot = null;
    }

    // Update HUD labels and neighbor hints immediately
    this._updateHudForProduct(product);
    this._setLoadingBadge(true);

    // Subtle lateral nameplate transition animation
    if (this.captionEl && direction !== 0) {
      this.captionEl.classList.remove('slide-from-right', 'slide-from-left');
      void this.captionEl.offsetWidth;
      this.captionEl.classList.add(direction > 0 ? 'slide-from-right' : 'slide-from-left');
    }

    // Prefetch real catalog photo for instant side-by-side comparison
    prefetchProductImmediate(product, { maxImages: 4 });

    // Load full-res LOD0 + POM model for the stand
    this.isLoadingAsset = true;
    loadReviewFullResSculpture(roomId, product, this.app.getAssetVersion())
      .then((sculpture) => {
        if (!this.active || mySeq !== this._loadSeq || !sculpture || !this.carouselGroup) return;
        this.isLoadingAsset = false;
        this._setLoadingBadge(false);

        const slotGroup = new THREE.Group();
        slotGroup.position.set(direction !== 0 ? direction * slideDist : 0, STAND_Y, 0);
        sculpture.position.set(0, 0, 0);
        slotGroup.add(sculpture);
        this.carouselGroup.add(slotGroup);

        this.activeSlot = {
          group: slotGroup,
          sculpture,
          product,
          startX: slotGroup.position.x,
          targetX: 0,
          t: direction !== 0 ? 0 : 1,
        };

        this._fitStandAndCameraToProduct(product, sculpture.userData?.actualSize);
        this._prefetchAdjacentAndPrune();

        // Keep open Folio synced if user stepped laterally with Folio open
        if (this.app.folio?.isOpen) {
          this.app.folio.renderProduct(product, {
            index: this.currentIndex,
            total: this.items.length,
            direction,
          });
        }

        this.app.requestRender({ updateShadows: true });
      })
      .catch((err) => {
        if (mySeq !== this._loadSeq) return;
        this.isLoadingAsset = false;
        this._setLoadingBadge(false, 'LOAD ERROR');
        console.error('Review asset load failed:', product?.sku, err);
      });

    this.app.requestRender();
  }

  _prefetchAdjacentAndPrune() {
    if (!this.items.length) return;
    const n = this.items.length;
    const cur = this.items[this.currentIndex];
    const next = this.items[(this.currentIndex + 1) % n];
    const prev = this.items[(this.currentIndex - 1 + n) % n];

    const keepKeys = new Set([reviewSkuKey(cur._roomId, cur)]);
    if (next && next !== cur) keepKeys.add(reviewSkuKey(next._roomId, next));
    if (prev && prev !== cur) keepKeys.add(reviewSkuKey(prev._roomId, prev));

    pruneReviewCacheExcept(keepKeys);

    // Warm next first, then prev, in idle background so lateral stepping feels instant!
    const av = this.app.getAssetVersion();
    if (next && next !== cur) {
      prefetchReviewSculpture(next._roomId, next, av);
      prefetchProductImmediate(next, { maxImages: 2 });
    }
    if (prev && prev !== cur && prev !== next) {
      prefetchReviewSculpture(prev._roomId, prev, av);
      prefetchProductImmediate(prev, { maxImages: 2 });
    }
  }

  _fitReviewControls() {
    const slot = this.activeSlot;
    if (!slot?.sculpture || !this.hud) return;
    // Use the actual controls after the caption wraps or the device rotates.
    // In landscape the available stage can start a third down the screen.
    const top = this.hud.querySelector('.review-topbar').getBoundingClientRect().bottom;
    const bottom = this.captionEl.getBoundingClientRect().top;
    const left = this.prevBtn.getBoundingClientRect().right;
    const right = this.nextBtn.getBoundingClientRect().left;
    const { innerWidth: w, innerHeight: h } = window;
    const tan = Math.tan(THREE.MathUtils.degToRad(REVIEW_FOV / 2));
    const up = tan * Math.max(0.08, 1 - 2 * (top + 9) / h);
    const down = tan * Math.max(0.08, 2 * (bottom - 9) / h - 1);
    const side = tan * Math.max(0.1, (w - 2 * (Math.max(left, w - right) + 9)) / h);

    // For a point at height y and radius r, camera depth towards the eye
    // is y*cos(polar) + z*sin(polar). Maximize each frustum constraint
    // over the circle x² + z² = r². The resulting distance bounds are
    // linear in focus height and remain valid throughout a full spin.
    const sin = Math.sin(DEFAULT_POLAR), cos = Math.cos(DEFAULT_POLAR);
    const upperSlope = cos + sin / up, lowerSlope = cos - sin / down;
    const upperRadius = Math.abs(sin - cos / up);
    const lowerRadius = sin + cos / down;
    const sideRadius = Math.hypot(sin, 1 / side);
    let upper = -Infinity, lower = -Infinity, horizontal = -Infinity;
    slot.group.updateWorldMatrix(true, true);
    const inv = slot.group.matrixWorld.clone().invert();
    const transform = new THREE.Matrix4();
    const point = new THREE.Vector3();
    slot.sculpture.traverseVisible(mesh => {
      if (!mesh.isMesh) return;
      const positions = mesh.geometry.attributes.position;
      transform.multiplyMatrices(inv, mesh.matrixWorld);
      for (let i = 0; i < positions.count; i++) {
        point.fromBufferAttribute(positions, i).applyMatrix4(transform);
        const radius = Math.hypot(point.x, point.z);
        upper = Math.max(upper, upperSlope * point.y + upperRadius * radius);
        lower = Math.max(lower, lowerSlope * point.y + lowerRadius * radius);
        horizontal = Math.max(horizontal, cos * point.y + sideRadius * radius);
      }
    });
    if (!Number.isFinite(upper)) return;
    // Keep the current composition when it fits. Otherwise raise the
    // aim just enough to clear the toolbar, allowing for the caption.
    const minimum = (upper * -lowerSlope + lower * upperSlope) / (upperSlope - lowerSlope);
    const distance = Math.max(this.targetBaseDist, minimum);
    const aim = THREE.MathUtils.clamp(
      this.targetFocusY - STAND_Y, (upper - distance) / upperSlope, (lower - distance) / lowerSlope
    );
    this.targetFocusY = STAND_Y + aim;
    this.targetBaseDist = Math.max(distance, horizontal - cos * aim);
  }

  _fitStandAndCameraToProduct(product, actualSize) {
    const h = Math.max(actualSize?.y || ((product.dimensions_cm?.height || 18) / 100), 0.035);
    const w = Math.max(actualSize?.x || ((product.dimensions_cm?.width || 14) / 100), 0.035);
    const l = Math.max(actualSize?.z || ((product.dimensions_cm?.length || 12) / 100), 0.025);

    // Scale pedestal top gracefully wider ONLY when an extra-wide sculpture exceeds the standard 0.54 m top!
    const footprint = Math.max(w, l);
    const neededScale = Math.max(1.0, Math.min(1.75, (footprint + 0.14) / 0.56));
    if (this.standScalable) {
      this.standScalable.scale.set(neededScale, 1.0, neededScale);
    }
    if (this.topShadowMesh) {
      const shW = Math.min(0.54 * neededScale, Math.max(0.08, w * 1.28));
      const shD = Math.min(0.54 * neededScale, Math.max(0.08, l * 1.28));
      this.topShadowMesh.scale.set(shW, 1, shD);
    }
    if (this.wallEaselGroup) {
      const showEasel = Boolean(product._isWall && l < 0.10);
      this.wallEaselGroup.visible = showEasel;
      if (showEasel) {
        this.wallEaselGroup.position.z = -l * 0.5 - 0.008;
      }
    }

    // Frame the sculpture cleanly at crisp close-up fill (~54% viewport height, showing pedestal top & capital cleanly!)
    const fovV = THREE.MathUtils.degToRad(REVIEW_FOV);
    const aspect = Math.max(0.45, this.app.camera.aspect || 1.6);
    const fovH = 2 * Math.atan(Math.tan(fovV * 0.5) * aspect);

    // Include the beveled black granite top & brushed brass collar beneath the piece so stand context always reads cleanly!
    const framedH = Math.max(h * 1.32, 0.12);
    const framedW = Math.max(Math.hypot(w, l) * 1.08, 0.12);
    const distV = (framedH * 0.5) / Math.tan(fovV * 0.5) / 0.54;
    const distH = (framedW * 0.5) / Math.tan(fovH * 0.5) / 0.62;
    const dist = Math.max(0.26, Math.min(2.75, Math.max(distV, distH) + l * 0.42));

    this.targetBaseDist = dist;
    this.targetFocusY = STAND_Y + Math.max(h * 0.41, 0.018);

    this._fitReviewControls();

    // Snap immediately on first load in Review Mode (no dizzy zoom-in from old room)
    if (this.activeSlot?.t >= 1) {
      this.baseDist = this.targetBaseDist;
      this.focusY = this.targetFocusY;
      this.azimuth = this.targetAzimuth;
      this.polar = this.targetPolar;
      this.zoom = this.targetZoom;
      this._syncCameraNow();
    }
  }

  _setLoadingBadge(loading, errorText = null) {
    if (!this.lodBadgeEl) return;
    if (errorText) {
      this.lodBadgeEl.textContent = errorText;
      this.lodBadgeEl.classList.remove('loading');
      this.lodBadgeEl.classList.add('error');
    } else if (loading) {
      this.lodBadgeEl.textContent = 'LOADING FULL-RES…';
      this.lodBadgeEl.classList.add('loading');
      this.lodBadgeEl.classList.remove('error');
    } else {
      this.lodBadgeEl.textContent = 'FULL-RES LOD0';
      this.lodBadgeEl.classList.remove('loading', 'error');
    }
  }

  _updateHudForProduct(product) {
    if (!product) return;
    const n = this.items.length;
    const meta = ROOM_META_MAP.get(product._roomId);
    const roomLabel = meta ? `${meta.wingLabel} · ${meta.label.toUpperCase()}` : (product._roomId || '').toUpperCase();

    if (this.counterEl) this.counterEl.textContent = `${this.currentIndex + 1} / ${n}`;
    if (this.titleEl) this.titleEl.textContent = product.name || product.sku;
    if (this.skuEl) this.skuEl.textContent = `SKU ${product.sku}`;
    if (this.roomBadgeEl) this.roomBadgeEl.textContent = roomLabel;
    if (this.priceEl) this.priceEl.textContent = formatPrice(product.price_usd);
    if (this.dimsEl) this.dimsEl.textContent = formatDims(product.dimensions_cm);

    const prevProd = this.items[(this.currentIndex - 1 + n) % n];
    const nextProd = this.items[(this.currentIndex + 1) % n];
    if (this.prevPreviewEl && prevProd) {
      this.prevPreviewEl.textContent = `${prevProd.sku} · ${prevProd.name}`;
    }
    if (this.nextPreviewEl && nextProd) {
      this.nextPreviewEl.textContent = `${nextProd.sku} · ${nextProd.name}`;
    }

    this._updateFlagUi();
  }

  _updateFlagUi() {
    const product = this.getCurrentProduct();
    const isFlagged = Boolean(product && this.flags.has(String(product.sku)));
    if (this.flagBtn) {
      this.flagBtn.classList.toggle('flagged', isFlagged);
      this.flagBtn.setAttribute('aria-pressed', isFlagged ? 'true' : 'false');
      this.flagBtn.innerHTML = isFlagged
        ? '<span aria-hidden="true">⚑</span> FLAGGED: NEEDS WORK'
        : '<span aria-hidden="true">⚐</span> FLAG NEEDS WORK';
    }
    const count = this.flags.size;
    if (this.flaggedFilterBtn) {
      this.flaggedFilterBtn.textContent = this.onlyFlagged ? `SHOWING FLAGGED (${count})` : `FLAGGED (${count})`;
      this.flaggedFilterBtn.classList.toggle('active', this.onlyFlagged);
      this.flaggedFilterBtn.disabled = count === 0 && !this.onlyFlagged;
    }
    if (this.copyFlagsBtn) {
      this.copyFlagsBtn.disabled = count === 0;
    }
    if (this.spinBtn) {
      this.spinBtn.classList.toggle('active', this.spinEnabled);
      this.spinBtn.setAttribute('aria-pressed', this.spinEnabled ? 'true' : 'false');
    }
  }

  toggleFlagCurrent() {
    const product = this.getCurrentProduct();
    if (!product) return;
    const sku = String(product.sku);
    if (this.flags.has(sku)) {
      this.flags.delete(sku);
      this._saveFlags();
      this._showToast(`UNFLAGGED ${sku}`);
      if (this.onlyFlagged) {
        this._rebuildItemList();
        if (!this.items.length) {
          this._renderEmptyState();
          return;
        }
        this.goToIndex(Math.min(this.currentIndex, this.items.length - 1), 0);
        return;
      }
    } else {
      const meta = ROOM_META_MAP.get(product._roomId);
      this.flags.set(sku, {
        sku,
        name: product.name,
        roomId: product._roomId,
        roomLabel: meta ? meta.label : product._roomId,
      });
      this._saveFlags();
      this._showToast(`FLAGGED ${sku} — NEEDS WORK`);
    }
    this._updateFlagUi();
  }

  toggleFlaggedFilter() {
    if (!this.onlyFlagged && this.flags.size === 0) return;
    this.onlyFlagged = !this.onlyFlagged;
    this._rebuildItemList();
    if (!this.items.length) {
      this._renderEmptyState();
      return;
    }
    this.emptyNoticeEl?.classList.add('hidden');
    this.goToIndex(0, 0);
  }

  async copyFlaggedReport() {
    if (!this.flags.size) return;
    const lines = Array.from(this.flags.values()).map(
      (f) => `${f.sku} | ${f.name} | ${f.roomLabel}`
    );
    const text = `Frank Meisler Assets Flagged for Review (${lines.length}):\n${lines.join('\n')}`;
    try {
      await navigator.clipboard.writeText(text);
      this._showToast(`COPIED ${lines.length} FLAGGED ASSET${lines.length === 1 ? '' : 'S'}`);
    } catch (_) {
      window.prompt('Copy flagged assets list:', text);
    }
  }

  toggleSpin() {
    this.spinEnabled = !this.spinEnabled;
    this._updateFlagUi();
    this.app.requestRender();
  }

  resetView() {
    this.targetAzimuth = DEFAULT_AZIMUTH;
    this.targetPolar = DEFAULT_POLAR;
    this.targetZoom = 1.0;
    this.spinAngle = 0;
    if (this.activeSlot?.sculpture) {
      this.activeSlot.sculpture.rotation.y = 0;
    }
    this.app.requestRender();
  }

  openCurrentPhoto() {
    const product = this.getCurrentProduct();
    if (!product || !this.app.folio) return;
    this.app.folio.open(product, {
      index: this.currentIndex,
      total: this.items.length,
      direction: 0,
    });
  }

  handleKeyDown(e) {
    if (!this.active) return false;
    if (e.key === 'Escape') {
      if (this.app.folio?.isOpen) {
        this.app.folio.close();
      } else {
        this.app.exitReviewMode();
      }
      return true;
    }
    if (e.key === 'ArrowRight' || (!this.app.folio?.isOpen && (e.key === 'd' || e.key === 'D'))) {
      e.preventDefault();
      this.step(1);
      return true;
    }
    if (e.key === 'ArrowLeft' || (!this.app.folio?.isOpen && (e.key === 'a' || e.key === 'A'))) {
      e.preventDefault();
      this.step(-1);
      return true;
    }
    if (this.app.folio?.isOpen) return true;

    if (e.key === ' ' || e.code === 'Space') {
      e.preventDefault();
      this.toggleSpin();
      return true;
    }
    if (e.key === 'r' || e.key === 'R') {
      e.preventDefault();
      this.resetView();
      return true;
    }
    if (e.key === 'f' || e.key === 'F') {
      e.preventDefault();
      this.toggleFlagCurrent();
      return true;
    }
    if (e.key === 'i' || e.key === 'I' || e.key === 'Enter') {
      e.preventDefault();
      this.openCurrentPhoto();
      return true;
    }
    if (e.key === 'v' || e.key === 'V') {
      e.preventDefault();
      this.app.exitReviewMode();
      return true;
    }
    return false;
  }

  _syncCameraNow() {
    const cam = this.app.camera;
    if (!cam) return;
    const dist = this.baseDist * this.zoom;
    const sinP = Math.sin(this.polar);
    const cosP = Math.cos(this.polar);
    const cx = Math.sin(this.azimuth) * sinP * dist;
    const cy = Math.max(0.28, this.focusY + cosP * dist);
    const cz = Math.cos(this.azimuth) * sinP * dist;
    cam.position.set(cx, cy, cz);
    cam.lookAt(0, this.focusY, 0);
  }

  onResize() {
    if (!this.active) return;
    const p = this.getCurrentProduct();
    if (p) {
      this._fitStandAndCameraToProduct(p, this.activeSlot?.sculpture?.userData?.actualSize);
      this.app.requestRender();
    }
  }

  /** Advance lateral slide transitions, damped orbit camera & optional turntable spin. Returns true if rendering needed. */
  update(dt) {
    if (!this.active) return false;
    let moving = false;
    let shadowDirty = false;

    // 1. Smooth lateral slide transition (260 ms ease-out cubic)
    const slideSpeed = 1 / 0.26;
    if (this.outgoingSlot) {
      this.outgoingSlot.t += dt * slideSpeed;
      const e = easeOutCubic(this.outgoingSlot.t);
      this.outgoingSlot.group.position.x = this.outgoingSlot.startX + (this.outgoingSlot.targetX - this.outgoingSlot.startX) * e;
      moving = true;
      shadowDirty = true;
      if (this.outgoingSlot.t >= 1) {
        if (this.carouselGroup) this.carouselGroup.remove(this.outgoingSlot.group);
        this.outgoingSlot = null;
      }
    }
    if (this.activeSlot && this.activeSlot.t < 1) {
      this.activeSlot.t = Math.min(1, this.activeSlot.t + dt * slideSpeed);
      const e = easeOutCubic(this.activeSlot.t);
      this.activeSlot.group.position.x = this.activeSlot.startX + (this.activeSlot.targetX - this.activeSlot.startX) * e;
      moving = true;
      shadowDirty = true;
    }

    // 2. Smooth turntable rotation when SPIN is enabled (paused cleanly while user drags)
    if (this.spinEnabled && !this._dragging && this.activeSlot?.sculpture) {
      this.spinAngle += dt * 0.48;
      this.activeSlot.sculpture.rotation.y = this.spinAngle;
      moving = true;
      shadowDirty = true;
    }

    // Also allow revolving globe parts to turn gently when inspecting a globe sculpture
    const rev = this.activeSlot?.sculpture?.userData?.revolveTarget;
    if (rev && !this._dragging) {
      rev.rotation.y += dt * 0.25;
      moving = true;
    }

    if (shadowDirty && this.app.renderer) {
      this.app.renderer.shadowMap.needsUpdate = true;
    }

    // 3. Smooth spherical orbit & close-up auto-framing damping
    const damp = 1 - Math.exp(-dt * 11.5);
    const dAz = this.targetAzimuth - this.azimuth;
    const dPo = this.targetPolar - this.polar;
    const dZm = this.targetZoom - this.zoom;
    const dBd = this.targetBaseDist - this.baseDist;
    const dFy = this.targetFocusY - this.focusY;

    if (
      Math.abs(dAz) > 1e-4 ||
      Math.abs(dPo) > 1e-4 ||
      Math.abs(dZm) > 1e-4 ||
      Math.abs(dBd) > 1e-4 ||
      Math.abs(dFy) > 1e-4
    ) {
      this.azimuth += dAz * damp;
      this.polar += dPo * damp;
      this.zoom += dZm * damp;
      this.baseDist += dBd * damp;
      this.focusY += dFy * damp;
      moving = true;
    }

    this._syncCameraNow();
    return moving;
  }

  getStatus() {
    const p = this.getCurrentProduct();
    return {
      active: this.active,
      scopeId: this.scopeId,
      onlyFlagged: this.onlyFlagged,
      index: this.currentIndex,
      total: this.items.length,
      isLoading: this.isLoadingAsset,
      spinEnabled: this.spinEnabled,
      flaggedCount: this.flags.size,
      sku: p?.sku || null,
      name: p?.name || null,
      roomId: p?._roomId || null,
      lodLevel: this.activeSlot?.sculpture?.userData?.lodLevel ?? -1,
      actualSize: this.activeSlot?.sculpture?.userData?.actualSize
        ? {
            x: +this.activeSlot.sculpture.userData.actualSize.x.toFixed(3),
            y: +this.activeSlot.sculpture.userData.actualSize.y.toFixed(3),
            z: +this.activeSlot.sculpture.userData.actualSize.z.toFixed(3),
          }
        : null,
    };
  }
}
