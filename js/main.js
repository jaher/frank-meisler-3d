import { loadDoorwayDisplays } from './models/glb-loader.js?v=20261226-14';
/**
 * Frank Meisler 3D Fine Art Gallery — Main Interactive Application (100% PBR + Mezzanine)
 *
 * - First-person museum walkthrough across ground hall, floating staircase & Mezzanine Overlook
 * - 100% Physically Based Rendering across every architectural surface, glass balustrade,
 *   lighting fixture, 3D Folio Lectern, and Blender-built sculpture
 * - Room-jump quick-travel menu + Mezzanine overlook shortcut (M) + clickable doorways & lecterns
 * - Clicking any product glides the camera to frame the sculpture, then opens the Illuminated Folio
 * - All 307 unique models (1 per SKU) from data/catalog.json across all 18 rooms & 5 wings
 */

import * as THREE from 'three';
import { DetailTransition } from './detail-transition.js?v=20261226-14';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { areaResolve, colorOnlyTarget, edgeLimits, edgePlan, resizeEdges } from './stable-edges.js?v=20261226-14';
import { buildGalleryEnvironment } from './shaders.js?v=20261226-14';
import {
  WINGS,
  ROOM_META_MAP,
  resolveRoomAlias,
  loadCatalog,
  isProductWithinMaxPrice,
  formatPrice,
  formatDims,
} from './catalog.js?v=20261226-14';
import { setTextureAnisotropy } from './pbr-textures.js?v=20261226-14';
import {
  buildGalleryRoom,
  WALL_THICK,
  prewarmRoomLabelMaterials,
  disposeLabelMaterialsExcept,
  areArchPbrTexturesLoaded,
} from './gallery.js?v=20261226-14';
import {
  buildSculptureForProduct,
  buildNeighborSculptureForProduct,
  hydrateNeighborRoomSculptures,
  demoteActiveRoomToNeighbor,
  promoteNeighborRoomToActive,
  beginRoomSession,
  disposeRoomGlbAssets,
  disposeAllExceptRoom,
  disposeNonAdjacentRooms,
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
} from './models/index.js?v=20261226-14';
import { FirstPersonWalkthrough, PLAYER_EYE_HEIGHT } from './walkthrough.js?v=20261226-14';
import { ProductFolioModal } from './product-folio.js?v=20261226-14';
import { initPomSystem, getPomStatus, setPomMode } from './pom-shader.js?v=20261226-14';
import {
  configureProductImagePrefetch,
  prefetchRoomProductImages,
  prefetchProductImmediate,
  evictProductImagesExcept,
  getProductImagePrefetchStats,
} from './product-image-prefetch.js?v=20261226-14';
import { AssetReviewController } from './asset-review.js?v=20261226-14';

export const ASSET_VERSION = '20261226-14';

const ORDERED_ROOM_IDS = Array.from(ROOM_META_MAP.keys());

// Piecewise-linear price-slider curve covering $0..$95,000 + ALL smoothly across 0..1000
const PRICE_SLIDER_MAX = 1000;
const PRICE_ALL_THRESHOLD = 986;
const PRICE_ANCHORS = [
  { pos: 0, price: 0, step: 10 },
  { pos: 40, price: 100, step: 25 },
  { pos: 140, price: 500, step: 50 },
  { pos: 240, price: 1000, step: 100 },
  { pos: 440, price: 3000, step: 100 },
  { pos: 620, price: 6000, step: 250 },
  { pos: 740, price: 10000, step: 500 },
  { pos: 880, price: 30000, step: 1000 },
  { pos: 985, price: 95000, step: 1000 },
];

function sliderPosToMaxPrice(rawPos) {
  const pos = Math.max(0, Math.min(PRICE_SLIDER_MAX, Number(rawPos) || 0));
  if (pos >= PRICE_ALL_THRESHOLD) return Infinity;
  if (pos <= 0) return 0;
  for (let i = 0; i < PRICE_ANCHORS.length - 1; i++) {
    const a = PRICE_ANCHORS[i];
    const b = PRICE_ANCHORS[i + 1];
    if (pos <= b.pos) {
      const t = (pos - a.pos) / (b.pos - a.pos);
      const raw = a.price + t * (b.price - a.price);
      const snapped = Math.round(raw / a.step) * a.step;
      return Math.max(a.price, Math.min(b.price, snapped));
    }
  }
  return 95000;
}

function maxPriceToSliderPos(maxPrice) {
  if (maxPrice === null || maxPrice === undefined || !Number.isFinite(maxPrice)) {
    return PRICE_SLIDER_MAX;
  }
  const p = Math.max(0, Number(maxPrice));
  if (p <= 0) return 0;
  for (let i = 0; i < PRICE_ANCHORS.length - 1; i++) {
    const a = PRICE_ANCHORS[i];
    const b = PRICE_ANCHORS[i + 1];
    if (p <= b.price) {
      const t = (p - a.price) / (b.price - a.price);
      return Math.round(a.pos + t * (b.pos - a.pos));
    }
  }
  return 985;
}

class FrankMeislerGalleryApp {
  constructor() {
    this.canvas = document.getElementById('gallery-canvas');
    this.overlay = document.getElementById('loading-overlay');
    this.hud = document.getElementById('hud');
    this.focusActions = document.getElementById('focus-actions');
    this.progressFill = document.getElementById('progress-fill');
    this.progressTrack = document.getElementById('progress-track');
    this.loadingStatus = document.getElementById('loading-status');
    this.loadingDetail = document.getElementById('loading-detail');
    this.loadingPct = document.getElementById('loading-pct');

    // HUD & Navigation
    this.wingNav = document.getElementById('wing-nav');
    this.roomPills = document.getElementById('room-pills');
    this.roomCounter = document.getElementById('room-counter');
    this.footerWing = document.getElementById('footer-wing');
    this.footerRoom = document.getElementById('footer-room');
    this.hoverTooltip = document.getElementById('hover-tooltip');
    this.hoverTitle = document.getElementById('hover-title');
    this.hoverMeta = document.getElementById('hover-meta');

    this.roomJumpBtn = document.getElementById('btn-room-jump');
    this.roomJumpMenu = document.getElementById('room-jump-menu');
    this.reviewModeBtn = document.getElementById('btn-review-mode');
    this.pointerLockBtn = document.getElementById('btn-pointer-lock');
    this.mezzanineBtn = document.getElementById('btn-mezzanine');
    this.fpReticle = document.getElementById('fp-reticle');
    this.reticleLabel = document.getElementById('reticle-label');
    this.joystickBase = document.getElementById('joystick-base');
    this.joystickKnob = document.getElementById('joystick-knob');

    this.catalogDrawer = document.getElementById('catalog-drawer');
    this.catalogSearch = document.getElementById('catalog-search');
    this.catalogList = document.getElementById('catalog-list');
    this.drawerSubtitle = document.getElementById('drawer-subtitle');

    // Top Price Range Filter Bar
    this.priceFilterBar = document.getElementById('price-filter-bar');
    this.priceSlider = document.getElementById('price-range-slider');
    this.priceValueEl = document.getElementById('price-range-value');
    this.priceCountEl = document.getElementById('price-range-count');
    this.priceResetBtn = document.getElementById('price-range-reset');
    this.priceEmptyNotice = document.getElementById('price-empty-notice');
    this.priceEmptyText = document.getElementById('price-empty-text');
    this.priceEmptyResetBtn = document.getElementById('price-empty-reset');
    this.maxPrice = Infinity;

    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.walkthrough = null;
    this.folio = null;
    this.reviewMode = null;
    this.clock = new THREE.Clock();

    this.catalog = null;
    this.activeWingId = 'judaica';
    this.activeRoomId = 'jewish-artifact';
    this.currentRoom = null;
    this.nextNeighborRoom = null;
    this.prevNeighborRoom = null;
    this.lightRig = null;
    this.transitionVeil = document.getElementById('room-transition-veil');
    this._veilTimer = null;
    this.selectedEntry = null;
    this.focusedEntry = null;
    this.hoveredEntry = null;
    this.defaultFov = 54;
    this.targetFov = 54;
    this.lastTapEntry = null;
    this.lastTapTime = 0;
    this.isLoaded = false;
    this._needsRender = true;
    this._lastActivityAt = performance.now();
    this._lastStreamAt = 0;
    this._lastCamSig = '';
    this._roomEnteredAt = 0;
    this._preloadTimer = null;
    this.lastRoomSwitchStats = null;

    this.raycaster = new THREE.Raycaster();
    this.pointerNdc = new THREE.Vector2(-99, -99);
    this.centerNdc = new THREE.Vector2(0, 0);
    this.pointerDownPos = { x: 0, y: 0 };

    this.init();
  }

  get focusedEntry() {
    return this._focusedEntry;
  }

  set focusedEntry(entry) {
    this._focusedEntry = entry;
    if (!entry) this.focusPan = this.focusRise = 0;
    this.hud.classList.toggle('is-focused', Boolean(entry));
  }

  setProgress(pct, status, detail) {
    const p = Math.max(0, Math.min(100, Math.round(pct)));
    if (this.progressFill) this.progressFill.style.width = `${p}%`;
    if (this.progressTrack) this.progressTrack.setAttribute('aria-valuenow', String(p));
    if (this.loadingPct) this.loadingPct.textContent = `${p}%`;
    if (status && this.loadingStatus) this.loadingStatus.textContent = status;
    if (detail && this.loadingDetail) this.loadingDetail.textContent = detail;
  }

  async init() {
    try {
      this.setProgress(15, 'Loading Frank Meisler catalog…', '307 unique fine art sculptures');
      this.catalog = await loadCatalog(ASSET_VERSION);

      const params = new URLSearchParams(window.location.search);
      const urlRoom = resolveRoomAlias(params.get('room'));
      const urlView = params.get('view');
      const debugParam = params.get('debug');
      const urlAutoReview =
        urlView === 'review' ||
        (params.has('debug') && debugParam !== '0' && debugParam !== 'false' && urlView !== 'gallery');
      const urlMaxPrice = params.get('maxPrice');
      if (urlMaxPrice !== null && urlMaxPrice !== '' && Number.isFinite(Number(urlMaxPrice)) && Number(urlMaxPrice) >= 0) {
        this.maxPrice = Number(urlMaxPrice);
      }
      const initialRoom = urlRoom || 'jewish-artifact';
      const initialMeta = ROOM_META_MAP.get(initialRoom);

      this.setProgress(45, 'Initializing WebGL PBR renderer & studio lighting…', 'HDR PMREM environment & PBR materials');
      await this.setupThree();
      configureProductImagePrefetch(getMemoryProfile());

      this.folio = new ProductFolioModal({
        onClose: () => {
          if (this.reviewMode?.active) return;
          this.selectedEntry = null;
          this.focusedEntry = null;
          this.targetFov = this.defaultFov;
          this.walkthrough.enabled = true;
        },
        onStep: (delta) => this.stepFolio(delta),
      });
      this.reviewMode = new AssetReviewController(this);
      this.syncReviewToggleButton(false);

      this.setProgress(75, `Opening the ${initialMeta.label} Gallery…`, `${this.catalog.byRoom.get(initialRoom).length} pieces at true scale`);
      this.loadRoom(initialRoom);
      if (urlView === 'mezzanine' && this.currentRoom?.mezzanineSpawn) {
        this.walkthrough.teleportTo(this.currentRoom.mezzanineSpawn.pos, this.currentRoom.mezzanineSpawn.target);
      }
      this.renderNavigation();
      this.renderRoomJumpMenu();

      if (this.currentRoom?.readyPromise) {
        this.setProgress(88, 'Loading Blender 3D sculptures…', `${initialMeta.label} room`);
        await this.currentRoom.readyPromise;
      }

      this.bindEvents();
      this.bindMobileJoystick();
      if (urlAutoReview) {
        this.enterReviewMode({
          scopeRoomId: urlRoom || 'all',
          startSku: params.get('sku') || null,
        });
      }
      this.setProgress(100, 'Welcome to the Frank Meisler Gallery', 'Ready');

      this.renderFrame();
      this.isLoaded = true;
      this.canvas.classList.add('ready');
      this.hud.classList.remove('hidden');
      this.scrollActiveRoomPill();
      this.overlay.classList.add('dismissed');

      window.galleryApp = this;
      this.animate();
    } catch (err) {
      console.error('Gallery init failed:', err);
      this.setProgress(100, `Unable to initialize gallery: ${err.message}`, 'Please reload');
    }
  }

  requestRender({ updateShadows = false } = {}) {
    this._needsRender = true;
    this._lastActivityAt = performance.now();
    if (updateShadows && this.renderer) {
      this.renderer.shadowMap.needsUpdate = true;
    }
  }

  getMemoryStats() {
    return {
      ...getGlbMemoryStats(),
      renderer: this.renderer ? {
        geometries: this.renderer.info.memory.geometries,
        textures: this.renderer.info.memory.textures,
        calls: this.renderer.info.render.calls,
        triangles: this.renderer.info.render.triangles,
        dpr: this.renderer.getPixelRatio(),
      } : null,
    };
  }

  ensureFullResForEntry(entry) {
    if (entry?.product) {
      prefetchProductImmediate(entry.product, { maxImages: 5 });
    }
    if (!entry?.sculpture) return Promise.resolve(false);
    return ensureFullResForContainer(entry.sculpture, {
      priority: 0,
      immediate: true,
      isFocused: true,
      onSwap: () => {
        if (this.focusedEntry === entry && !this.reviewMode?.active) {
          this.targetFov = this.getZoomFovForEntry(entry);
        }
        this.requestRender({ updateShadows: true });
      },
    });
  }

  prefetchFullResForEntry(entry) {
    if (entry?.product) {
      prefetchProductImmediate(entry.product, { maxImages: 4 });
    }
    if (!entry?.sculpture || entry.sculpture.userData?.lodLevel === 0) return;
    ensureFullResForContainer(entry.sculpture, {
      priority: 2,
      immediate: false,
      isFocused: false,
      onSwap: () => this.requestRender({ updateShadows: true }),
    });
  }

  getEffectivePixelRatio() {
    const profile = getMemoryProfile();
    const nativeDpr = Math.min(window.devicePixelRatio || 1, 2);
    // Preserve native device DPR (up to 2x) on Retina desktop & mobile;
    // apply crisp 1.5x supersampling on 1x non-Retina desktop monitors for clean gold trim, edges & plaques!
    return profile.isMobile ? nativeDpr : Math.max(1.5, nativeDpr);
  }

  getAntialiasStatus() {
    return {
      mode: this.composer ? 'WebGL2-MSAA+SMAA' : 'WebGL-MSAA',
      msaaSamples: this._msaaSamples || 0,
      smaaActive: Boolean(this.smaaPass && this.smaaPass.enabled),
      areaResolveActive: Boolean(this.composer && this.areaPass?.enabled),
      sceneScale: this.composer && this.areaPass?.enabled ? 2 : 1,
      dpr: this.renderer ? this.renderer.getPixelRatio() : 1,
      maxAnisotropy: this._maxAnisotropy || 8,
    };
  }

  getPortalStats() {
    return this.currentRoom?.getPortalStats ? this.currentRoom.getPortalStats() : null;
  }

  getMirrorStats() {
    return this.currentRoom?.getMirrorStats ? this.currentRoom.getMirrorStats() : null;
  }

  getPreloadStatus() {
    return getPreloadStats();
  }

  getProductImagePrefetchStats() {
    return getProductImagePrefetchStats();
  }

  areArchPbrLoaded() {
    return areArchPbrTexturesLoaded();
  }

  getAssetVersion() {
    return ASSET_VERSION;
  }

  syncReviewToggleButton(isActive) {
    if (!this.reviewModeBtn) return;
    this.reviewModeBtn.classList.toggle('active', Boolean(isActive));
    this.reviewModeBtn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
    this.reviewModeBtn.title = isActive
      ? 'Return to 3D Store Gallery (V or Esc)'
      : 'Switch to Lateral Model Review Stand (V)';
    const fullEl = this.reviewModeBtn.querySelector('.hdr-label-full');
    const shortEl = this.reviewModeBtn.querySelector('.hdr-label-short');
    if (fullEl) fullEl.textContent = isActive ? 'STORE VIEW' : 'MODEL STAND';
    if (shortEl) shortEl.textContent = isActive ? 'STORE' : 'STAND';
  }

  enterReviewMode(opts = {}) {
    if (!this.reviewMode) return;
    this.reviewMode.enter(opts);
    this.syncReviewToggleButton(true);
  }

  exitReviewMode() {
    if (!this.reviewMode?.active) return;
    this.reviewMode.exit();
    this.syncReviewToggleButton(false);
  }

  getReviewModeStatus() {
    return this.reviewMode ? this.reviewMode.getStatus() : null;
  }

  renderFrame() {
    if (!this.renderer || !this.scene || !this.camera) return;
    if (!this.reviewMode?.active) {
      if (!this.composer && this.currentRoom?.renderMirrors) {
        this.currentRoom.renderMirrors(this.renderer, this.scene, this.camera);
      }
      if (this.currentRoom?.updatePortals) {
        this.currentRoom.updatePortals(this.camera);
      }
    }
    if (this.composer) {
      this.detailTransition.draw(this);
    } else {
      this.renderer.render(this.scene, this.camera);
    }
  }

  async setupThree() {
    const profile = getMemoryProfile();
    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      powerPreference: 'high-performance',
    });
    const dpr = this.getEffectivePixelRatio();
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.85;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.needsUpdate = true;

    // Enable hardware max anisotropic filtering (up to 16x) across ALL architecture, plaques & sculpture maps
    const maxAniso = Math.min(16, Math.max(8, this.renderer.capabilities.getMaxAnisotropy() || 8));
    this._maxAnisotropy = maxAniso;
    setTextureAnisotropy(maxAniso);
    setModelAnisotropy(maxAniso);

    initPomSystem(this.renderer);
    this.getPomStatus = getPomStatus;
    this.setPomMode = (mode) => {
      const res = setPomMode(mode);
      this.requestRender();
      return res;
    };

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x1b1814);
    this.scene.fog = new THREE.FogExp2(0xefe6d6, 0.0045);
    this.scene.environment = await buildGalleryEnvironment(this.renderer, ASSET_VERSION);
    this.scene.environmentIntensity = 0.88;
    this.setupLightRig();

    this.camera = new THREE.PerspectiveCamera(54, window.innerWidth / window.innerHeight, 0.04, 80);

    // Multi-stage anti-aliasing pipeline:
    //  1) WebGL2 HalfFloatType MSAA render target (up to 8x desktop / 4x mobile) resolves geometric edges in linear HDR
    //  2) OutputPass applies exact ACESFilmic tone mapping + sRGB conversion
    //  3) SMAA, detail transition, then optional 2x area resolve
    this.composer = null;
    this.smaaPass = null;
    this._msaaSamples = 0;
    try {
      const isWebGL2 = Boolean(this.renderer.capabilities.isWebGL2);
      this.edgeLimits = edgeLimits(this.renderer.getContext(), this.renderer.capabilities);
      const {width, height} = this.canvas;
      const {samples, scale} = edgePlan(width, height, profile, this.edgeLimits);
      this._msaaSamples = samples;
      const rtW = width * scale;
      const rtH = height * scale;
      const rt = new THREE.WebGLRenderTarget(rtW, rtH, {
        type: isWebGL2 ? THREE.HalfFloatType : THREE.UnsignedByteType,
        samples,
      });
      const composer = new EffectComposer(this.renderer, rt);
      composer.setPixelRatio(1);
      colorOnlyTarget(composer);
      composer.addPass(new RenderPass(this.scene, this.camera));
      composer.addPass(new OutputPass());
      const smaaPass = new SMAAPass(rtW, rtH);
      composer.addPass(smaaPass);
      this.detailTransition = new DetailTransition(composer);
      // DetailTransition captures the old surface at full internal
      // resolution. Apply the same resolve once, after both surfaces mix.
      this.areaPass = new ShaderPass(areaResolve);
      this.areaPass.material.depthTest = this.areaPass.material.depthWrite = false;
      this.areaPass.enabled = scale === 2;
      composer.addPass(this.areaPass);
      this.composer = composer;
      this.smaaPass = smaaPass;
    } catch (err) {
      console.warn('EffectComposer MSAA+SMAA fallback to direct WebGL MSAA:', err);
      this.composer = null;
      this.smaaPass = null;
    }

    this.walkthrough = new FirstPersonWalkthrough(this.camera, this.canvas, {
      onPointerLockChange: (locked) => {
        this.pointerLockBtn.classList.toggle('active', locked);
        this.pointerLockBtn.innerHTML = locked ? '<span>LOCKED (ESC)</span>' : '<span>MOUSE LOOK</span>';
        this.fpReticle.classList.toggle('hidden', !locked);
        if (locked) {
          this.hideTooltip();
          this.closeRoomJumpMenu();
        }
      },
      onManualMove: () => {
        if (this.folio && this.folio.isOpen) {
          this.folio.close();
        }
        if (this.focusedEntry || Math.abs(this.targetFov - this.defaultFov) > 0.1) {
          this.clearZoom();
        }
      },
      canDblClickLock: (e) => {
        if (!e || this.folio?.isOpen) return false;
        const rect = this.canvas.getBoundingClientRect();
        this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
        return !this.pickTarget(this.pointerNdc);
      },
    });
  }

  /**
   * Constant-count scene-level PBR lighting rig (created ONCE at startup -> ZERO GLSL shader recompiles
   * during portal culling or seamless room-to-room walk-through, with matched photometry across doorways!).
   */
  setupLightRig() {
    const hemi = new THREE.HemisphereLight(0xfff5e4, 0xb29e82, 0.48);
    this.scene.add(hemi);

    const keyLight = new THREE.DirectionalLight(0xfff5e9, 0.75);
    keyLight.position.set(-2.5, 5.75, 1.5);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(2048, 2048);
    keyLight.shadow.camera.near = 0.4;
    keyLight.shadow.camera.far = 18;
    keyLight.shadow.bias = -0.00025;
    keyLight.shadow.normalBias = 0.016;
    keyLight.shadow.radius = 2.6;
    this.scene.add(keyLight);
    this.scene.add(keyLight.target);

    // Gentle shadowless opposite-side daylight bounce fill (keeps 4:1 directional key shadows crisp while lifting West/South walls & bronze silhouettes!)
    const fillLight = new THREE.DirectionalLight(0xfff4e0, 0.22);
    fillLight.position.set(2.8, 4.2, -1.8);
    this.scene.add(fillLight);
    this.scene.add(fillLight.target);

    const makeSpot = (intensity = 0) => {
      const sp = new THREE.SpotLight(0xfff4e5, intensity, 12.0, 0.78, 0.86, 1.45);
      this.scene.add(sp);
      this.scene.add(sp.target);
      return sp;
    };
    const makeWash = (hex = 0xffe2b0, intensity = 0) => {
      const pt = new THREE.PointLight(hex, intensity, 7.6, 1.72);
      this.scene.add(pt);
      return pt;
    };

    this.lightRig = {
      hemi,
      keyLight,
      fillLight,
      activeSpots: [makeSpot(24), makeSpot(26)],
      activeWashes: [makeWash(0xffe2b0, 10.5), makeWash(0xffe6bc, 10.5)],
      nextSpot: makeSpot(0),
      nextWashes: [makeWash(0xffe2b0, 0), makeWash(0xffe6bc, 0)],
      prevSpot: makeSpot(0),
      prevWashes: [makeWash(0xffe2b0, 0), makeWash(0xffe6bc, 0)],
    };
  }

  /** Reposition the constant-count light rig to illuminate active + mounted real adjoining rooms seamlessly. */
  syncLightRig() {
    const rig = this.lightRig;
    const cur = this.currentRoom;
    if (!rig || !cur?.lightLayout) return;

    const ll = cur.lightLayout;
    rig.keyLight.position.set(ll.keyPos[0], ll.keyPos[1], ll.keyPos[2]);
    rig.keyLight.target.position.set(0, 0, 0);
    rig.keyLight.target.updateMatrixWorld();
    if (rig.fillLight) {
      rig.fillLight.position.set(-ll.keyPos[0] * 0.95, ll.keyPos[1] - 0.9, -ll.keyPos[2] * 1.15);
      rig.fillLight.target.position.set(0, 1.1, 0);
      rig.fillLight.target.updateMatrixWorld();
    }
    const s = ll.shSpan;
    rig.keyLight.shadow.camera.left = -s;
    rig.keyLight.shadow.camera.right = s;
    rig.keyLight.shadow.camera.top = s;
    rig.keyLight.shadow.camera.bottom = -s;
    rig.keyLight.shadow.camera.updateProjectionMatrix();

    for (let i = 0; i < 2; i++) {
      const def = ll.spotDefs[i];
      const sp = rig.activeSpots[i];
      if (def) {
        sp.position.set(def[0], def[1], def[2]);
        sp.target.position.set(def[3], def[4], def[5]);
        sp.target.updateMatrixWorld();
        sp.intensity = def[6];
        sp.angle = def[7];
      } else {
        sp.intensity = 0;
      }
      const wDef = ll.washPoints[i];
      const pt = rig.activeWashes[i];
      if (wDef) {
        pt.position.set(wDef[0], wDef[1], wDef[2]);
        pt.color.setHex(wDef[3]);
        pt.intensity = wDef[4];
      } else {
        pt.intensity = 0;
      }
    }

    const syncNeighborLights = (neighbor, spot, washes) => {
      if (!neighbor?.lightLayout) {
        spot.intensity = 0;
        washes[0].intensity = 0;
        washes[1].intensity = 0;
        return;
      }
      const ox = neighbor.root.position.x;
      const oz = neighbor.root.position.z;
      const nll = neighbor.lightLayout;
      const sDef = nll.spotDefs[1] || nll.spotDefs[0];
      if (sDef) {
        spot.position.set(sDef[0] + ox, sDef[1], sDef[2] + oz);
        spot.target.position.set(sDef[3] + ox, sDef[4], sDef[5] + oz);
        spot.target.updateMatrixWorld();
        spot.intensity = sDef[6];
        spot.angle = sDef[7];
      } else {
        spot.intensity = 0;
      }
      for (let i = 0; i < 2; i++) {
        const wDef = nll.washPoints[i];
        if (wDef) {
          washes[i].position.set(wDef[0] + ox, wDef[1], wDef[2] + oz);
          washes[i].color.setHex(wDef[3]);
          washes[i].intensity = wDef[4];
        } else {
          washes[i].intensity = 0;
        }
      }
    };

    syncNeighborLights(this.nextNeighborRoom, rig.nextSpot, rig.nextWashes);
    syncNeighborLights(this.prevNeighborRoom, rig.prevSpot, rig.prevWashes);
  }

  goToMezzanine(instant = false) {
    if (!this.currentRoom?.mezzanineSpawn) return;
    if (this.folio?.isOpen) this.folio.close();
    this.clearZoom();
    this.closeRoomJumpMenu();
    const { pos, target } = this.currentRoom.mezzanineSpawn;
    if (instant) {
      this.walkthrough.teleportTo(pos, target);
    } else {
      this.walkthrough.walkTo(pos, target, 0.95);
    }
  }

  getRoomFilteredCount(roomId) {
    const list = this.catalog?.byRoom?.get(roomId) || [];
    if (!Number.isFinite(this.maxPrice)) return list.length;
    let count = 0;
    for (let i = 0; i < list.length; i++) {
      if (isProductWithinMaxPrice(list[i], this.maxPrice)) count++;
    }
    return count;
  }

  getCatalogFilteredCount() {
    const items = this.catalog?.items || [];
    if (!Number.isFinite(this.maxPrice)) return items.length;
    let count = 0;
    for (let i = 0; i < items.length; i++) {
      if (isProductWithinMaxPrice(items[i], this.maxPrice)) count++;
    }
    return count;
  }

  getVisibleRoomEntries() {
    const list = this.currentRoom?.interactables || [];
    if (!Number.isFinite(this.maxPrice)) return list;
    return list.filter((e) => !e.priceHidden);
  }

  getPriceFilterStatus() {
    const totalRoom = this.currentRoom?.interactables?.length || 0;
    const visRoom = this.getVisibleRoomEntries().length;
    const totalCat = this.catalog?.items?.length || 0;
    const visCat = this.getCatalogFilteredCount();
    return {
      maxPrice: Number.isFinite(this.maxPrice) ? this.maxPrice : null,
      isFiltered: Number.isFinite(this.maxPrice),
      roomVisible: visRoom,
      roomTotal: totalRoom,
      catalogVisible: visCat,
      catalogTotal: totalCat,
    };
  }

  syncPriceBarUI(roomVisible, roomTotal) {
    const isFiltered = Number.isFinite(this.maxPrice);
    const sliderPos = this.priceSlider ? Number(this.priceSlider.value) : PRICE_SLIDER_MAX;
    const fillPct = `${Math.max(0, Math.min(100, (sliderPos / PRICE_SLIDER_MAX) * 100)).toFixed(1)}%`;

    const maxCatPrice = this.catalog?.maxCatalogPrice || 95000;
    const maxCatStr = `$${maxCatPrice.toLocaleString('en-US')}`;

    if (this.priceSlider) {
      this.priceSlider.style.setProperty('--fill-pct', fillPct);
      const valText = isFiltered
        ? (this.maxPrice === 0 ? '$0' : `Up to $${this.maxPrice.toLocaleString('en-US')}`)
        : `All prices (up to ${maxCatStr})`;
      this.priceSlider.setAttribute('aria-valuetext', valText);
    }

    if (this.priceValueEl) {
      this.priceValueEl.textContent = isFiltered
        ? (this.maxPrice === 0 ? '$0' : `UP TO $${this.maxPrice.toLocaleString('en-US')}`)
        : `ALL · ${maxCatStr}`;
      this.priceValueEl.classList.toggle('filtered', isFiltered);
    }

    if (this.priceResetBtn) {
      this.priceResetBtn.classList.toggle('hidden', !isFiltered);
    }

    const catTotal = this.catalog?.items?.length || 0;
    const catVisible = this.getCatalogFilteredCount();

    if (this.priceCountEl) {
      this.priceCountEl.textContent = isFiltered
        ? `${roomVisible}/${roomTotal} IN ROOM · ${catVisible}/${catTotal} TOTAL`
        : '';
    }

    if (this.roomCounter) {
      this.roomCounter.textContent = isFiltered
        ? `${roomVisible} OF ${roomTotal} IN ROOM · ${catVisible} OF ${catTotal} CATALOG`
        : `${roomTotal} PIECES IN ROOM · ${catTotal} TOTAL CATALOG`;
    }

    if (this.priceEmptyNotice && this.priceEmptyText) {
      const showEmpty = isFiltered && roomTotal > 0 && roomVisible === 0;
      this.priceEmptyNotice.classList.toggle('hidden', !showEmpty);
      if (showEmpty) {
        const roomLabel = ROOM_META_MAP.get(this.activeRoomId)?.label || 'this room';
        const capStr = this.maxPrice === 0 ? '$0' : `$${this.maxPrice.toLocaleString('en-US')}`;
        this.priceEmptyText.textContent = `No sculptures in ${roomLabel} up to ${capStr}. Raise the price range or visit another room.`;
      }
    }
  }

  applyPriceFilter({ updateNav = true, triggerStream = true } = {}) {
    let visibleCount = 0;
    let totalCount = 0;
    if (this.currentRoom && typeof this.currentRoom.applyPriceVisibility === 'function') {
      const res = this.currentRoom.applyPriceVisibility((p) => isProductWithinMaxPrice(p, this.maxPrice));
      visibleCount = res.visibleCount;
      totalCount = res.totalCount;
    } else {
      totalCount = this.catalog?.byRoom?.get(this.activeRoomId)?.length || 0;
      visibleCount = this.getRoomFilteredCount(this.activeRoomId);
    }
    // Keep mounted real adjoining rooms synchronized with active price filter so zero items pop on crossing!
    if (this.nextNeighborRoom?.applyPriceVisibility) {
      this.nextNeighborRoom.applyPriceVisibility((p) => isProductWithinMaxPrice(p, this.maxPrice));
    }
    if (this.prevNeighborRoom?.applyPriceVisibility) {
      this.prevNeighborRoom.applyPriceVisibility((p) => isProductWithinMaxPrice(p, this.maxPrice));
    }

    // Dismiss tooltip / zoom / folio if the active piece was just filtered out
    if (this.hoveredEntry?.priceHidden) {
      this.hoveredEntry = null;
      this.canvas?.classList.remove('pointer');
      this.hideTooltip();
    }
    if (this.folio?.isOpen && this.selectedEntry?.priceHidden) {
      this.folio.close(true);
      this.selectedEntry = null;
      this.focusedEntry = null;
      this.targetFov = this.defaultFov;
      if (this.walkthrough) this.walkthrough.enabled = true;
    } else if (this.focusedEntry?.priceHidden) {
      this.clearZoom();
    }

    // If stands reappeared where the visitor walked while hidden, gently nudge clear
    if (this.walkthrough && typeof this.walkthrough.resolveCurrentCollisions === 'function') {
      this.walkthrough.resolveCurrentCollisions();
    }

    this.syncPriceBarUI(visibleCount, totalCount);

    if (updateNav) {
      if (this.wingNav) this.renderNavigation();
      if (this.roomJumpMenu) this.renderRoomJumpMenu();
    }

    if (this.catalogDrawer && !this.catalogDrawer.classList.contains('hidden')) {
      this.renderCatalogList(this.catalogSearch.value);
    }

    this.requestRender({ updateShadows: true });

    if (triggerStream && this.currentRoom?.modelsLoaded && this.camera) {
      updateModelStreaming(
        this.camera,
        this.currentRoom,
        this.focusedEntry,
        this.hoveredEntry,
        () => this.requestRender({ updateShadows: true })
      );
      this.scheduleRoomProductImagePrefetch(
        this.currentRoom.roomEpoch,
        this.activeRoomId,
        this.getNextRoomMeta(this.activeRoomId),
        this.getPrevRoomMeta(this.activeRoomId),
        180
      );
    }
  }

  setMaxPrice(maxPrice, { fromSlider = false } = {}) {
    const nextMax = (maxPrice === null || maxPrice === undefined || !Number.isFinite(Number(maxPrice)))
      ? Infinity
      : Math.max(0, Number(maxPrice));
    this.maxPrice = nextMax;
    if (!fromSlider && this.priceSlider) {
      this.priceSlider.value = String(maxPriceToSliderPos(nextMax));
    }
    this.applyPriceFilter({ updateNav: true, triggerStream: true });
  }

  renderNavigation() {
    this.wingNav.innerHTML = '';
    const isFiltered = Number.isFinite(this.maxPrice);
    for (const wing of WINGS) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `wing-btn${wing.id === this.activeWingId ? ' active' : ''}`;
      btn.textContent = wing.label;
      btn.dataset.wing = wing.id;
      const wingTotal = wing.rooms.reduce((acc, r) => acc + (this.catalog.byRoom.get(r.id)?.length || 0), 0);
      const wingVis = wing.rooms.reduce((acc, r) => acc + this.getRoomFilteredCount(r.id), 0);
      btn.title = isFiltered
        ? `${wing.label} (${wingVis} of ${wingTotal} pieces in range)`
        : `${wing.label} (${wingTotal} pieces)`;
      btn.addEventListener('click', () => {
        this.activeWingId = wing.id;
        this.navigateToRoomUI(wing.rooms[0].id);
      });
      this.wingNav.appendChild(btn);
    }

    this.roomPills.innerHTML = '';
    const activeWing = WINGS.find((w) => w.id === this.activeWingId) || WINGS[0];
    for (const room of activeWing.rooms) {
      const total = this.catalog.byRoom.get(room.id)?.length || 0;
      const vis = this.getRoomFilteredCount(room.id);
      const pill = document.createElement('button');
      pill.type = 'button';
      pill.role = 'tab';
      pill.className = `room-pill${room.id === this.activeRoomId ? ' active' : ''}${isFiltered && vis === 0 ? ' empty-filtered' : ''}`;
      pill.dataset.room = room.id;
      const countText = isFiltered ? `${vis}/${total}` : `${total}`;
      pill.innerHTML = `${room.label}<span class="pill-count">${countText}</span>`;
      pill.title = isFiltered
        ? `${room.label} — ${vis} of ${total} pieces within price range`
        : `${room.label} — ${room.subtitle} (${total} pieces)`;
      pill.addEventListener('pointerenter', () => {
        warmRoomHttpCache(room.id, this.catalog.byRoom.get(room.id), ASSET_VERSION);
      });
      pill.addEventListener('click', () => {
        this.navigateToRoomUI(room.id);
      });
      this.roomPills.appendChild(pill);
    }
    this.scrollActiveRoomPill();
  }

  scrollActiveRoomPill() {
    const bar = this.roomPills;
    const activePill = bar?.querySelector('.room-pill.active');
    if (!bar || !activePill || !bar.clientWidth) return;
    const barRect = bar.getBoundingClientRect();
    const pillRect = activePill.getBoundingClientRect();
    const relLeft = (pillRect.left - barRect.left) + bar.scrollLeft;
    if (pillRect.width >= barRect.width) {
      bar.scrollLeft = Math.max(0, Math.round(relLeft));
    } else {
      bar.scrollLeft = Math.max(0, Math.round(relLeft - (barRect.width - pillRect.width) / 2));
    }
  }

  renderRoomJumpMenu() {
    this.roomJumpMenu.innerHTML = '';
    const isFiltered = Number.isFinite(this.maxPrice);
    for (const wing of WINGS) {
      const hdr = document.createElement('div');
      hdr.className = 'jump-wing-label';
      hdr.textContent = wing.label;
      this.roomJumpMenu.appendChild(hdr);

      for (const room of wing.rooms) {
        const total = this.catalog.byRoom.get(room.id)?.length || 0;
        const vis = this.getRoomFilteredCount(room.id);
        const item = document.createElement('button');
        item.type = 'button';
        item.role = 'menuitem';
        item.className = `jump-room-item${room.id === this.activeRoomId ? ' active' : ''}${isFiltered && vis === 0 ? ' empty-filtered' : ''}`;
        item.dataset.room = room.id;
        const countText = isFiltered ? `${vis}/${total}` : `${total}`;
        item.innerHTML = `<span>${room.label}</span><span class="jump-room-count">${countText}</span>`;
        item.addEventListener('pointerenter', () => {
          warmRoomHttpCache(room.id, this.catalog.byRoom.get(room.id), ASSET_VERSION);
        });
        item.addEventListener('click', () => {
          this.closeRoomJumpMenu();
          this.navigateToRoomUI(room.id);
        });
        this.roomJumpMenu.appendChild(item);
      }
    }
  }

  toggleRoomJumpMenu() {
    if (this.focusedEntry && !this.reviewMode?.active) this.clearZoom();
    const open = this.roomJumpMenu.classList.toggle('hidden') === false;
    this.roomJumpBtn.setAttribute('aria-expanded', String(open));
    this.roomJumpBtn.classList.toggle('active', open);
  }

  closeRoomJumpMenu() {
    this.roomJumpMenu.classList.add('hidden');
    this.roomJumpBtn.setAttribute('aria-expanded', 'false');
    this.roomJumpBtn.classList.remove('active');
  }

  getNextRoomMeta(roomId) {
    const idx = ORDERED_ROOM_IDS.indexOf(roomId);
    const nextId = ORDERED_ROOM_IDS[(idx + 1) % ORDERED_ROOM_IDS.length];
    return ROOM_META_MAP.get(nextId);
  }

  getPrevRoomMeta(roomId) {
    const idx = ORDERED_ROOM_IDS.indexOf(roomId);
    const prevId = ORDERED_ROOM_IDS[(idx - 1 + ORDERED_ROOM_IDS.length) % ORDERED_ROOM_IDS.length];
    return ROOM_META_MAP.get(prevId);
  }

  /**
   * Build and align a real adjoining gallery room flush behind `currentRoom`'s North or South stone archway
   * (zero fake diorama box, 0 extra architectural texture VRAM, 0 extra planar mirror FBOs!).
   */
  mountNeighborRoom(side, targetMeta) {
    if (!this.currentRoom || !targetMeta || targetMeta.id === this.activeRoomId) return null;
    const products = this.catalog?.byRoom?.get(targetMeta.id) || [];
    const memProfile = getMemoryProfile();
    const isWebGL2 = Boolean(this.renderer?.capabilities?.isWebGL2);

    const nNextMeta = this.getNextRoomMeta(targetMeta.id);
    const nPrevMeta = this.getPrevRoomMeta(targetMeta.id);
    const neighbor = buildGalleryRoom({
      roomMeta: targetMeta,
      nextRoomMeta: nNextMeta,
      prevRoomMeta: nPrevMeta,
      products,
      assetVersion: ASSET_VERSION,
      isMobile: Boolean(memProfile?.isMobile),
      isWebGL2,
      // Mirror resolution is fixed and independent of the drawing buffer.
      msaaSamples: Math.min(this.edgeLimits?.maxSamples || 4, 4),
      isNeighbor: true,
      onTextureReady: () => this.requestRender(),
      buildModelFn: (p) => buildNeighborSculptureForProduct(targetMeta.id, p, ASSET_VERSION),
    });

    if (side === 'north' && this.currentRoom.doorInfo?.north && neighbor.doorInfo?.south) {
      const ox = this.currentRoom.doorInfo.north.centerX - neighbor.doorInfo.south.centerX;
      const oz = -(this.currentRoom.depth * 0.5 + WALL_THICK + neighbor.depth * 0.5);
      neighbor.root.position.set(ox, 0, oz);
      neighbor.setDoorwaySharedMounted('south', true);
      neighbor.setDoorwaySharedMounted('north', false);
      this.nextNeighborRoom = neighbor;
      this.currentRoom.attachNeighborPortal('north', neighbor);
    } else if (side === 'south' && this.currentRoom.doorInfo?.south && neighbor.doorInfo?.north) {
      const ox = this.currentRoom.doorInfo.south.centerX - neighbor.doorInfo.north.centerX;
      const oz = +(this.currentRoom.depth * 0.5 + WALL_THICK + neighbor.depth * 0.5);
      neighbor.root.position.set(ox, 0, oz);
      neighbor.setDoorwaySharedMounted('north', true);
      neighbor.setDoorwaySharedMounted('south', false);
      this.prevNeighborRoom = neighbor;
      this.currentRoom.attachNeighborPortal('south', neighbor);
    } else {
      neighbor.dispose();
      return null;
    }

    if (neighbor.applyPriceVisibility) {
      neighbor.applyPriceVisibility((p) => isProductWithinMaxPrice(p, this.maxPrice));
    }
    this.scene.add(neighbor.root);
    return neighbor;
  }

  clearNeighborRooms() {
    if (this.nextNeighborRoom) {
      this.scene.remove(this.nextNeighborRoom.root);
      this.nextNeighborRoom.dispose();
      this.nextNeighborRoom = null;
    }
    if (this.prevNeighborRoom) {
      this.scene.remove(this.prevNeighborRoom.root);
      this.prevNeighborRoom.dispose();
      this.prevNeighborRoom = null;
    }
  }

  /**
   * Smoothly walk the visitor right through the open North or South stone archway into the real
   * adjoining room visible on the other side (Catmull-Rom curve through archway center, zero teleport!).
   */
  enterPortalArchway(side) {
    if (!this.currentRoom || (side !== 'north' && side !== 'south')) return false;
    const neighbor = side === 'north' ? this.nextNeighborRoom : this.prevNeighborRoom;
    const door = this.currentRoom.doorInfo?.[side];
    if (!neighbor || !door) return false;

    if (this.folio?.isOpen) this.folio.close(true);
    this.clearZoom();
    this.closeRoomJumpMenu();
    this.hideTooltip();
    this.walkthrough.enabled = true;

    const inwardSign = side === 'north' ? 1 : -1;
    const approachPos = new THREE.Vector3(door.centerX, PLAYER_EYE_HEIGHT, door.z + inwardSign * 1.05);
    const thresholdPos = new THREE.Vector3(door.centerX, PLAYER_EYE_HEIGHT, door.z - inwardSign * (WALL_THICK * 0.5));
    const endPos = new THREE.Vector3(door.centerX, PLAYER_EYE_HEIGHT, door.z - inwardSign * (WALL_THICK + 1.48));

    // Gently turn toward the heart of the adjoining room as the visitor steps across the marble threshold
    const nPos = neighbor.root.position;
    const lookTarget = new THREE.Vector3(
      nPos.x,
      1.34,
      nPos.z - inwardSign * (neighbor.depth * 0.14)
    );

    const dist = this.walkthrough.pos.distanceTo(thresholdPos) + 1.48;
    const duration = Math.max(0.72, Math.min(1.32, 0.52 + dist * 0.14));
    this.walkthrough.walkThroughPortal(approachPos, thresholdPos, endPos, lookTarget, duration);
    this.requestRender();
    return true;
  }

  /**
   * Handle room selection from HUD tabs/pills/dropdown:
   * - Adjacent room -> walk smoothly through the real open stone archway!
   * - Distant non-adjacent room -> crisp 160 ms warm gallery crossfade veil around loadRoom().
   */
  navigateToRoomUI(roomId) {
    const resolvedId = resolveRoomAlias(roomId) || roomId;
    if (!ROOM_META_MAP.has(resolvedId)) return;

    if (this.reviewMode?.active) {
      this.exitReviewMode();
    }

    if (resolvedId === this.activeRoomId) {
      if (this.folio?.isOpen) this.folio.close();
      this.clearZoom();
      if (this.currentRoom?.entranceSpawn) {
        this.walkthrough.walkTo(this.currentRoom.entranceSpawn.pos, this.currentRoom.entranceSpawn.target, 0.75);
      }
      return;
    }

    // If user clicked an adjacent room visible through our open North/South archway, walk smoothly right through!
    if (!this.walkthrough?.glide?.isPortalGlide) {
      if (this.nextNeighborRoom?.roomId === resolvedId && this.enterPortalArchway('north')) {
        return;
      }
      if (this.prevNeighborRoom?.roomId === resolvedId && this.enterPortalArchway('south')) {
        return;
      }
    }

    // Non-adjacent jump across wings: crisp warm parchment crossfade veil instead of a harsh cut
    if (this.transitionVeil) {
      if (this._veilTimer) clearTimeout(this._veilTimer);
      this.transitionVeil.classList.add('active');
      this._veilTimer = setTimeout(() => {
        this._veilTimer = null;
        this.loadRoom(resolvedId);
        requestAnimationFrame(() => {
          this.transitionVeil?.classList.remove('active');
        });
      }, 150);
    } else {
      this.loadRoom(resolvedId);
    }
  }

  /**
   * Seamless 0.000 m coordinate re-centering handoff triggered the exact instant the visitor crosses
   * the stone archway centerline from `currentRoom` into the already-mounted real `next`/`prev` room!
   */
  handoffToNeighborRoom(side) {
    const enteringRoom = side === 'north' ? this.nextNeighborRoom : this.prevNeighborRoom;
    const leavingRoom = this.currentRoom;
    const droppingRoom = side === 'north' ? this.prevNeighborRoom : this.nextNeighborRoom;
    if (!enteringRoom || !leavingRoom) return false;

    const handoffT0 = performance.now();
    if (this._preloadTimer) {
      clearTimeout(this._preloadTimer);
      this._preloadTimer = null;
    }
    if (this._imgPrefetchTimer) {
      clearTimeout(this._imgPrefetchTimer);
      this._imgPrefetchTimer = null;
    }

    if (this.folio?.isOpen) this.folio.close(true);
    this.selectedEntry = null;
    this.focusedEntry = null;
    setFocusedContainer(null);
    this.targetFov = this.defaultFov;
    this.lastTapEntry = null;
    this.lastTapTime = 0;
    this.hoveredEntry = null;
    this.hideTooltip();

    const offset = enteringRoom.root.position.clone();

    // 1. Dispose the dropped 2-hop-away neighbor room first
    if (droppingRoom) {
      this.scene.remove(droppingRoom.root);
      droppingRoom.dispose();
    }

    // 2. Safely demote leavingRoom BEFORE freeing excess LOD0 GPU memory (0 dangling GPU refs!)
    leavingRoom.setActiveMode(false);
    demoteActiveRoomToNeighbor(leavingRoom, ASSET_VERSION);

    // 3. Dispose GPU caches for any room outside the new [prev, active, next] window
    const newRoomId = enteringRoom.roomId;
    const newRoomMeta = enteringRoom.roomMeta;
    const newNextMeta = this.getNextRoomMeta(newRoomId);
    const newPrevMeta = this.getPrevRoomMeta(newRoomId);
    const allowedRooms = new Set([newRoomId, newNextMeta?.id, newPrevMeta?.id].filter(Boolean));

    disposeNonAdjacentRooms(allowedRooms, newRoomId);
    disposeLabelMaterialsExcept(allowedRooms);
    evictProductImagesExcept(allowedRooms, newRoomId);
    if (this.renderer?.renderLists) {
      this.renderer.renderLists.dispose();
    }

    // 4. Begin new room epoch & re-center world coordinates invisibly (0.000 m visual jump!)
    const epoch = beginRoomSession(newRoomId);
    this.activeRoomId = newRoomId;
    this.activeWingId = newRoomMeta.wingId;

    enteringRoom.root.position.set(0, 0, 0);
    enteringRoom.root.visible = true;
    leavingRoom.root.position.set(-offset.x, 0, -offset.z);
    leavingRoom.root.visible = true;
    this.walkthrough.shiftOrigin(offset.x, offset.y, offset.z);

    // 5. Promote enteringRoom in-place to currentRoom & re-attach leavingRoom behind the opposite archway!
    this.currentRoom = enteringRoom;
    this.currentRoom.roomEpoch = epoch;
    this._roomEnteredAt = performance.now();
    enteringRoom.setActiveMode(true);

    const promo = promoteNeighborRoomToActive(enteringRoom, newRoomId, ASSET_VERSION, epoch, {
      onLoaded: () => this.requestRender({ updateShadows: true }),
    });

    this.nextNeighborRoom = null;
    this.prevNeighborRoom = null;
    if (side === 'north') {
      this.prevNeighborRoom = leavingRoom;
      enteringRoom.attachNeighborPortal('south', leavingRoom);
      leavingRoom.setDoorwaySharedMounted('north', true);
      leavingRoom.setDoorwaySharedMounted('south', false);
      // Mount the new far North neighbor room behind enteringRoom's North archway!
      if (newNextMeta && newNextMeta.id !== newRoomId) {
        this.mountNeighborRoom('north', newNextMeta);
      }
    } else {
      this.nextNeighborRoom = leavingRoom;
      enteringRoom.attachNeighborPortal('north', leavingRoom);
      leavingRoom.setDoorwaySharedMounted('south', true);
      leavingRoom.setDoorwaySharedMounted('north', false);
      // Mount the new far South neighbor room behind enteringRoom's South archway!
      if (newPrevMeta && newPrevMeta.id !== newRoomId) {
        this.mountNeighborRoom('south', newPrevMeta);
      }
    }

    const buildMs = +(performance.now() - handoffT0).toFixed(1);
    const allSyncReady = promo.total > 0 && promo.syncLoaded === promo.total;
    enteringRoom.modelsLoaded = allSyncReady;
    this.lastRoomSwitchStats = {
      roomId: newRoomId,
      total: promo.total,
      syncLoaded: promo.syncLoaded,
      syncLod0: promo.syncLod0,
      buildMs,
      readyMs: allSyncReady ? buildMs : null,
      handoff: true,
    };

    enteringRoom.readyPromise.then(() => {
      if (this.currentRoom && this.currentRoom.roomEpoch === epoch) {
        this.currentRoom.modelsLoaded = true;
        if (this.lastRoomSwitchStats && this.lastRoomSwitchStats.roomId === newRoomId && this.lastRoomSwitchStats.readyMs === null) {
          this.lastRoomSwitchStats.readyMs = +(performance.now() - handoffT0).toFixed(1);
        }
        this.requestRender({ updateShadows: true });
        updateModelStreaming(
          this.camera,
          this.currentRoom,
          this.focusedEntry,
          this.hoveredEntry,
          () => this.requestRender({ updateShadows: true })
        );
        this.scheduleNextRoomPreload(epoch, newNextMeta, newPrevMeta);
      }
    }).catch((err) => {
      console.error(`Failed completing promoted room ${newRoomId}:`, err);
    });

    // Preserve exact camera pose & active Catmull-Rom portal glide across the handoff!
    this.walkthrough.setRoom(enteringRoom, { preservePose: true });
    this.syncLightRig();
    this.applyPriceFilter({ updateNav: false, triggerStream: false });
    if (enteringRoom.updatePortals) {
      enteringRoom.updatePortals(this.camera);
    }
    if (allSyncReady) {
      updateModelStreaming(
        this.camera,
        this.currentRoom,
        this.focusedEntry,
        this.hoveredEntry,
        () => this.requestRender({ updateShadows: true })
      );
      this.scheduleNextRoomPreload(epoch, newNextMeta, newPrevMeta);
    }

    this.footerWing.textContent = newRoomMeta.wingLabel;
    this.footerRoom.textContent = newRoomMeta.label.toUpperCase();
    this.drawerSubtitle.textContent = `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;
    if (this.wingNav) this.renderNavigation();
    if (this.roomJumpMenu) this.renderRoomJumpMenu();
    this.requestRender({ updateShadows: true });
    return true;
  }

  scheduleNextRoomPreload(epoch, nextRoomMeta, prevRoomMeta = null) {
    if (this._preloadTimer) {
      clearTimeout(this._preloadTimer);
      this._preloadTimer = null;
    }
    if (this._imgPrefetchTimer) {
      clearTimeout(this._imgPrefetchTimer);
      this._imgPrefetchTimer = null;
    }
    if (!this.catalog) return;

    const targets = [];
    if (nextRoomMeta && nextRoomMeta.id !== this.activeRoomId) {
      const nextProducts = this.catalog.byRoom.get(nextRoomMeta.id) || [];
      if (nextProducts.length) {
        targets.push({
          roomId: nextRoomMeta.id,
          products: nextProducts,
          onLod1Ready: (preloadedId) => {
            if (!this.currentRoom || this.currentRoom.roomEpoch !== epoch) return;
            if (this.nextNeighborRoom?.roomId === preloadedId) {
              const count = hydrateNeighborRoomSculptures(this.nextNeighborRoom, preloadedId, ASSET_VERSION);
              if (count > 0) this.requestRender();
            }
          },
        });
      }
    }
    if (prevRoomMeta && prevRoomMeta.id !== this.activeRoomId && prevRoomMeta.id !== nextRoomMeta?.id) {
      const prevProducts = this.catalog.byRoom.get(prevRoomMeta.id) || [];
      if (prevProducts.length) {
        targets.push({
          roomId: prevRoomMeta.id,
          products: prevProducts,
          onLod1Ready: (preloadedId) => {
            if (!this.currentRoom || this.currentRoom.roomEpoch !== epoch) return;
            if (this.prevNeighborRoom?.roomId === preloadedId) {
              const count = hydrateNeighborRoomSculptures(this.prevNeighborRoom, preloadedId, ASSET_VERSION);
              if (count > 0) this.requestRender();
            }
          },
        });
      }
    }
    if (!targets.length) return;

    this._preloadTimer = setTimeout(() => {
      this._preloadTimer = null;
      if (!this.currentRoom || this.currentRoom.roomEpoch !== epoch) return;
      const prewarmPlaques = async () => {
        for (const t of targets) {
          if (!this.currentRoom || this.currentRoom.roomEpoch !== epoch) return;
          await prewarmRoomLabelMaterials(t.roomId, t.products);
        }
      };
      prewarmPlaques();
      preloadAdjacentRooms(targets, ASSET_VERSION);
      this.scheduleRoomProductImagePrefetch(epoch, this.activeRoomId, nextRoomMeta, prevRoomMeta, 240);
    }, 120);
  }

  scheduleRoomProductImagePrefetch(epoch, activeRoomId, nextRoomMeta = null, prevRoomMeta = null, delayMs = 240) {
    if (this._imgPrefetchTimer) {
      clearTimeout(this._imgPrefetchTimer);
      this._imgPrefetchTimer = null;
    }
    if (!this.catalog || !activeRoomId) return;

    this._imgPrefetchTimer = setTimeout(() => {
      this._imgPrefetchTimer = null;
      if (!this.currentRoom || this.currentRoom.roomEpoch !== epoch || this.activeRoomId !== activeRoomId) return;

      // Sort visible active-room products closest to the visitor first so nearby pieces warm earliest
      const pos = this.walkthrough?.pos;
      const visibleEntries = (this.currentRoom.interactables || []).filter((e) => !e.priceHidden && e.product);
      if (pos) {
        visibleEntries.sort((a, b) => {
          const da = a.plinthGroup ? pos.distanceToSquared(a.plinthGroup.position) : 0;
          const db = b.plinthGroup ? pos.distanceToSquared(b.plinthGroup.position) : 0;
          return da - db;
        });
      }
      const activeProducts = visibleEntries.length > 0
        ? visibleEntries.map((e) => e.product)
        : (this.catalog.byRoom.get(activeRoomId) || []).filter((p) => isProductWithinMaxPrice(p, this.maxPrice));

      const adjacentRooms = [];
      if (nextRoomMeta && nextRoomMeta.id !== activeRoomId) {
        const nextProds = (this.catalog.byRoom.get(nextRoomMeta.id) || []).filter((p) => isProductWithinMaxPrice(p, this.maxPrice));
        if (nextProds.length) adjacentRooms.push({ roomId: nextRoomMeta.id, products: nextProds });
      }
      if (prevRoomMeta && prevRoomMeta.id !== activeRoomId && prevRoomMeta.id !== nextRoomMeta?.id) {
        const prevProds = (this.catalog.byRoom.get(prevRoomMeta.id) || []).filter((p) => isProductWithinMaxPrice(p, this.maxPrice));
        if (prevProds.length) adjacentRooms.push({ roomId: prevRoomMeta.id, products: prevProds });
      }

      prefetchRoomProductImages({
        activeRoomId,
        activeProducts,
        adjacentRooms,
      });
    }, delayMs);
  }

  loadRoom(roomId) {
    const resolvedId = resolveRoomAlias(roomId) || roomId;
    const roomMeta = ROOM_META_MAP.get(resolvedId);
    if (!roomMeta) return;
    roomId = resolvedId;

    if (this.reviewMode?.active) {
      this.exitReviewMode();
    }

    const switchT0 = performance.now();
    if (this._preloadTimer) {
      clearTimeout(this._preloadTimer);
      this._preloadTimer = null;
    }
    if (this._imgPrefetchTimer) {
      clearTimeout(this._imgPrefetchTimer);
      this._imgPrefetchTimer = null;
    }

    if (this.folio) this.folio.close(true);
    this.selectedEntry = null;
    this.clearZoom({ instant: true });
    this.lastTapEntry = null;
    this.lastTapTime = 0;
    this.walkthrough.enabled = true;
    this.hoveredEntry = null;
    this.hideTooltip();

    this.clearNeighborRooms();
    if (this.currentRoom) {
      this.scene.remove(this.currentRoom.root);
      this.currentRoom.dispose();
      this.currentRoom = null;
    }

    const nextRoomMeta = this.getNextRoomMeta(roomId);
    const prevRoomMeta = this.getPrevRoomMeta(roomId);
    const allowedRooms = new Set([roomId, nextRoomMeta?.id, prevRoomMeta?.id].filter(Boolean));

    // Dispose EVERY cached GLB geometry, material, texture, heightmap, plaque & product photo for rooms NO LONGER active/adjacent!
    disposeNonAdjacentRooms(allowedRooms, roomId);
    disposeLabelMaterialsExcept(allowedRooms);
    evictProductImagesExcept(allowedRooms, roomId);
    if (this.renderer?.renderLists) {
      this.renderer.renderLists.dispose();
    }

    const epoch = beginRoomSession(roomId);
    this.activeRoomId = roomId;
    this.activeWingId = roomMeta.wingId;
    const products = this.catalog.byRoom.get(roomId) || [];

    const memProfile = getMemoryProfile();
    const isWebGL2 = Boolean(this.renderer?.capabilities?.isWebGL2);
    this.currentRoom = buildGalleryRoom({
      roomMeta,
      nextRoomMeta,
      prevRoomMeta,
      products,
      assetVersion: ASSET_VERSION,
      isMobile: Boolean(memProfile?.isMobile),
      isWebGL2,
      // Mirror resolution is fixed and independent of the drawing buffer.
      msaaSamples: Math.min(this.edgeLimits?.maxSamples || 4, 4),
      isNeighbor: false,
      onTextureReady: () => this.requestRender(),
      buildModelFn: (p, opts = {}) => buildSculptureForProduct(roomId, p, ASSET_VERSION, {
        ...opts,
        onLoaded: () => this.requestRender({ updateShadows: true }),
      }),
    });
    this._roomEnteredAt = performance.now();
    this.currentRoom.roomEpoch = epoch;

    // Immediately mount BOTH real adjoining rooms behind the open North & South stone archways!
    if (nextRoomMeta && nextRoomMeta.id !== roomId) {
      this.mountNeighborRoom('north', nextRoomMeta);
    }
    if (prevRoomMeta && prevRoomMeta.id !== roomId && prevRoomMeta.id !== nextRoomMeta?.id) {
      this.mountNeighborRoom('south', prevRoomMeta);
    }

    const opening = this.currentRoom;
    const ready = opening.readyPromise;
    opening.readyPromise = Promise.resolve().then(() => {
      if(this.currentRoom!==opening) return ready;
      const eye=this.walkthrough.pos;
      const north=loadDoorwayDisplays(opening,this.nextNeighborRoom,opening.doorInfo.north,eye,ASSET_VERSION,epoch);
      const south=loadDoorwayDisplays(opening,this.prevNeighborRoom,opening.doorInfo.south,eye,ASSET_VERSION,epoch);
      return Promise.all([ready,...north,...south]).then(([items])=>items);
    });
    const totalItems = this.currentRoom.interactables.length;
    const syncLoaded = this.currentRoom.interactables.filter((e) => e.sculpture?.userData?.syncLoaded).length;
    const syncLod0 = this.currentRoom.interactables.filter((e) => e.sculpture?.userData?.syncLoaded && e.sculpture?.userData?.lodLevel === 0).length;
    const buildMs = +(performance.now() - switchT0).toFixed(1);
    const allSyncReady = totalItems > 0 && syncLoaded === totalItems;
    this.currentRoom.modelsLoaded = allSyncReady;
    this.lastRoomSwitchStats = {
      roomId,
      total: totalItems,
      syncLoaded,
      syncLod0,
      buildMs,
      readyMs: allSyncReady ? buildMs : null,
    };

    this.currentRoom.readyPromise.then(() => {
      if (this.currentRoom && this.currentRoom.roomEpoch === epoch) {
        this.currentRoom.modelsLoaded = true;
        if (this.lastRoomSwitchStats && this.lastRoomSwitchStats.roomId === roomId && this.lastRoomSwitchStats.readyMs === null) {
          this.lastRoomSwitchStats.readyMs = +(performance.now() - switchT0).toFixed(1);
        }
        this.requestRender({ updateShadows: true });
        updateModelStreaming(
          this.camera,
          this.currentRoom,
          this.focusedEntry,
          this.hoveredEntry,
          () => this.requestRender({ updateShadows: true })
        );
        this.scheduleNextRoomPreload(epoch, nextRoomMeta, prevRoomMeta);
      }
    }).catch((err) => {
      console.error(`Failed loading GLB models for room ${roomId}:`, err);
    });

    if (this.priceSlider) {
      this.priceSlider.value = String(maxPriceToSliderPos(this.maxPrice));
    }
    this.applyPriceFilter({ updateNav: false, triggerStream: false });
    this.scene.add(this.currentRoom.root);
    this.syncLightRig();

    this.walkthrough.setRoom(this.currentRoom);
    if (this.currentRoom.updatePortals) {
      this.currentRoom.updatePortals(this.camera);
    }
    if (allSyncReady) {
      updateModelStreaming(
        this.camera,
        this.currentRoom,
        this.focusedEntry,
        this.hoveredEntry,
        () => this.requestRender({ updateShadows: true })
      );
    }
    this.requestRender({ updateShadows: true });

    this.footerWing.textContent = roomMeta.wingLabel;
    this.footerRoom.textContent = roomMeta.label.toUpperCase();
    this.drawerSubtitle.textContent = `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;
    if (this.wingNav) this.renderNavigation();
    if (this.roomJumpMenu) this.renderRoomJumpMenu();
  }

  // Offset the optical centre while preserving the collision-corrected
  // eye and the walk target. A difference between the two camera poses
  // must not make the label jump as a second tap opens the product sheet.
  updateFocusOffset(fraction = 1) {
    const camera = this.camera;
    const view = camera.view;
    const pan = view?.enabled ? (-2 * view.offsetX) / view.fullWidth : 0;
    const rise = view?.enabled ? (2 * view.offsetY) / view.fullHeight : 0;
    const endX = this.focusPan || 0;
    const endY = this.focusRise || 0;
    if (Math.abs(pan - endX) < 1e-12 && Math.abs(rise - endY) < 1e-12) return false;
    const approach = (now, end) =>
      Math.abs(end - now) < 0.00001 || fraction >= 1 ? end : now + fraction * (end - now);
    const x = approach(pan, endX),
      y = approach(rise, endY);
    if (x || y) {
      const aspect = camera.aspect;
      camera.setViewOffset(aspect, 1, (-x * aspect) / 2, y / 2, aspect, 1);
    } else {
      camera.clearViewOffset();
    }
    return true;
  }

  getZoomFovForEntry(entry) {
    this.focusRise = this.focusPan = 0;
    const d = entry?.product?.dimensions_cm || {};
    const maxDim = Math.max(Number(d.height) || 0, Number(d.width) || 0, Number(d.length) || 0);
    let fov = 44;
    if (maxDim > 0 && maxDim <= 14) fov = 26;
    else if (maxDim > 0 && maxDim <= 24) fov = 32;
    else if (maxDim > 0 && maxDim <= 38) fov = 38;
    // Use optical zoom for miniatures. Frame the chain and the
    // pendant together, accounting for tilt and portrait screens.
    if (entry?.product?._roomId === 'jewellery' && entry.sculpture?.userData.actualSize) {
      const size = entry.sculpture.userData.actualSize;
      const distance = entry.focusPos.distanceTo(entry.focusTarget);
      const extent = Math.max(size.y + 0.35 * size.z, (size.x + 0.15 * size.z) / this.camera.aspect);
      fov = THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(2 * Math.atan(extent / (1.24 * distance))), 4, 44);
    }
    // At focus and resize, fit the silhouette from the planned viewpoint.
    // A support-centred pivot can leave an extended limb far off-axis.
    const sculpture = entry?.sculpture;
    if (!sculpture?.userData.actualSize) return fov;
    // Plinth collisions move both the tap and instant endpoints, by
    // slightly different amounts. Fit both without changing the view
    // when a second tap opens the product sheet.
    // Reserve the measured control strip plus an 8 px gap. Its height
    // includes the device safe area, including after an orientation change.
    const topPx = this.focusActions.getBoundingClientRect().bottom + 8;
    const topLimit = THREE.MathUtils.clamp(1 - (2 * topPx) / window.innerHeight, 0.2, 0.9);
    const eyes = [];
    if (this.walkthrough) {
      for (const glide of [false, true]) {
        const eye = this.walkthrough.resolveEndPosition(entry.focusPos, glide);
        if (!eyes.some(p => p.equals(eye))) eyes.push(eye);
      }
    } else {
      eyes.push(entry.focusPos);
    }
    const point = new THREE.Vector3();
    const localToView = new THREE.Matrix4();
    const aspect = this.camera.aspect;
    let tangent = 0;
    let minSpan = Infinity;
    let minX = Infinity,
      maxX = -Infinity,
      minY = Infinity,
      maxY = -Infinity,
      reach = 0;
    const plaque = entry.labelMesh?.parent;
    const ends = [];
    const centered = eyes.length;
    // A short side view can put a hand outside the viewport, or a
    // head under the controls. Fit the same inspection arc as check_motion.
    for (let i = 0; i < centered; i++) {
      for (const angle of [-0.16, 0.16]) {
        eyes.push(
          eyes[i].clone().sub(entry.focusTarget).applyAxisAngle(THREE.Object3D.DEFAULT_UP, angle).add(entry.focusTarget)
        );
      }
    }
    const cards = [];
    const sweep = { left: Infinity, right: -Infinity, bottom: Infinity, top: -Infinity };
    plaque?.updateWorldMatrix(true, true);
    sculpture.updateWorldMatrix(true, true);
    for (const [index, eye] of eyes.entries()) {
      const view = new THREE.Matrix4()
        .lookAt(eye, entry.focusTarget, THREE.Object3D.DEFAULT_UP)
        .setPosition(eye)
        .invert();
      let left = Infinity,
        right = -Infinity,
        bottom = Infinity,
        top = -Infinity;
      sculpture.traverseVisible(mesh => {
        if (!mesh.isMesh) return;
        localToView.multiplyMatrices(view, mesh.matrixWorld);
        const positions = mesh.geometry.attributes.position;
        // Affine model-to-view transform, then perspective divide. Read
        // through BufferAttribute for both normalized and interleaved data.
        const a = localToView.elements;
        for (let i = 0; i < positions.count; i++) {
          const u = positions.getX(i),
            v = positions.getY(i),
            w = positions.getZ(i);
          const depth = -(a[2] * u + a[6] * v + a[10] * w + a[14]);
          if (depth <= 0) continue;
          const x = (a[0] * u + a[4] * v + a[8] * w + a[12]) / (depth * aspect);
          const y = (a[1] * u + a[5] * v + a[9] * w + a[13]) / depth;
          left = Math.min(left, x);
          right = Math.max(right, x);
          bottom = Math.min(bottom, y);
          top = Math.max(top, y);
        }
      });
      if (plaque) {
        // Include the projecting brass bezel and backing, even when
        // only a thin strip of metal would otherwise enter the frame.
        let front = Infinity, back = -Infinity, leftX = Infinity, rightX = -Infinity;
        for (const mesh of plaque.children) {
          if (!mesh.isMesh) continue;
          localToView.multiplyMatrices(view, mesh.matrixWorld);
          const coords = mesh.geometry.attributes.position;
          for (let i = 0; i < coords.count; i++) {
            point.fromBufferAttribute(coords, i).applyMatrix4(localToView);
            if (point.z >= 0) continue;
            const y = point.y / point.z;
            const x = point.x / (-point.z * aspect);
            leftX = Math.min(leftX, x);
            rightX = Math.max(rightX, x);
            front = Math.min(front, y);
            back = Math.max(back, y);
          }
        }
        if (Number.isFinite(front) && front > 0 && back > 0) {
          cards.push({ leftX, rightX, front, back });
          if (index < centered)
            ends.push({
              front,
              leftX,
              rightX,
              x: Math.max(rightX, -leftX),
              inner: Math.max(leftX, -rightX),
              back,
            });
        }
      }
      if (index >= centered) {
        sweep.left = Math.min(sweep.left, left);
        sweep.right = Math.max(sweep.right, right);
        sweep.bottom = Math.min(sweep.bottom, bottom);
        sweep.top = Math.max(sweep.top, top);
        continue;
      }
      if (right > left || top > bottom) {
        minX = Math.min(minX, left);
        maxX = Math.max(maxX, right);
        minY = Math.min(minY, bottom);
        maxY = Math.max(maxY, top);
        reach = Math.max(reach, -left, right);
        tangent = Math.max(tangent, Math.max(-left, right, -bottom) / 0.9, top / topLimit);
        minSpan = Math.min(minSpan, Math.max(right - left, top - bottom));
      }
    }
    // Aim for at least half the width or height, while keeping a 5%
    // margin at every edge. Safety takes precedence for asymmetric poses.
    const toDegrees = t => THREE.MathUtils.radToDeg(2 * Math.atan(t));
    const focusFill =
      entry.product.sku === 'C021' ? 0.77 : ['C100A', 'C100B', 'F140'].includes(entry.product.sku) ? 0.78 : 1;
    const original = Math.max(3, toDegrees(tangent), Math.min(fov * focusFill, toDegrees(minSpan * focusFill)));
    // Preserve optical magnification. Each projected edge bounds a
    // feasible lens shift. Meet all of them with the smallest displacement
    // while keeping the focused card either entirely in or entirely below.
    const inspect = fov => {
      if (cards.length !== eyes.length) return fov;
      const t = Math.tan(THREE.MathUtils.degToRad(fov / 2));
      const x0 = Math.max(-0.18, -0.9 - minX / t, -0.965 - sweep.left / t);
      const x1 = Math.min(0.18, 0.9 - maxX / t, 0.965 - sweep.right / t);
      const y0 = Math.max(-0.28, -0.9 - minY / t, -0.965 - sweep.bottom / t);
      const y1 = Math.min(0.28, topLimit - Math.max(maxY, sweep.top) / t);
      const include = ends.some(e => e.front / t - this.focusRise < 1 && e.inner < t);
      const left = include ? Math.max(x0, -0.982 - Math.min(...cards.map(c => c.leftX)) / t) : x0;
      const right = include ? Math.min(x1, 0.982 - Math.max(...cards.map(c => c.rightX)) / t) : x1;
      const low = include ? Math.max(y0, Math.max(...cards.map(c => c.back)) / t - 0.982) : y0;
      const high = include ? y1 : Math.min(y1, Math.min(...cards.map(c => c.front)) / t - 1.009);
      if (left <= right + 1e-8 && low <= high + 1e-8) {
        this.focusPan = THREE.MathUtils.clamp(this.focusPan, left, right);
        this.focusRise = THREE.MathUtils.clamp(this.focusRise, low, high);
      }
      return fov;
    };
    const current = Math.tan(THREE.MathUtils.degToRad(original / 2));
    if (!ends.some(e => Math.max(e.front, e.inner) < current && Math.max(e.back, e.x) > current))
      return inspect(original);
    // Try the least change to the lens that fits the product above its label.
    // For a given shift the product edges give a lower bound on tan(fov/2).
    let best = Infinity,
      fit = current;
    const cardLeft = Math.min(...ends.map(e => e.leftX));
    const cardRight = Math.max(...ends.map(e => e.rightX));
    // Normalized device coordinates. A label should clear the viewport
    // by at least 0.9% of its width on either side. Allow a horizontal
    // lens shift up to 8% of the frame. Bound both collision endpoints.
    const inset = 0.982,
      panLimit = 0.16,
      productLimit = 0.9;
    const fullWidth = Math.max(
      (cardRight - cardLeft) / (2 * inset),
      (cardRight - minX) / (inset + productLimit),
      (maxX - cardLeft) / (inset + productLimit),
      Math.max(-cardLeft, cardRight) / (inset + panLimit)
    );
    const widest = Math.max(current, minSpan) + 1e-9;
    // Test the breakpoints of the vertical fit. Smaller pieces can
    // require a much tighter crop than the physical card allows.
    // In those cases keep the entire card beyond the lower edge.
    for (let step = -28; step <= 28; step++) {
      const shift = step / 100;
      if (shift >= topLimit) continue;
      const lower = Math.max(reach / 0.9, maxY / (topLimit - shift), -minY / (0.9 + shift), Math.tan(Math.PI / 120));
      if (lower > widest) continue;
      const bounds = ends.map(e => ({
        near: Math.max(e.front / (1.009 + shift), e.inner / 1.009),
        far: Math.max(e.back / (inset + shift), fullWidth),
      }));
      const candidates = [current, lower, fullWidth, ...bounds.flatMap(e => [e.near, e.far])];
      for (const value of candidates) {
        if (value < lower || value > widest) continue;
        if (!bounds.every(e => value <= e.near || value >= e.far)) continue;
        const hide = bounds.some(e => value <= e.near);
        if (hide && bounds.some((e, i) => value > e.near && ends[i].x > value * inset)) continue;
        const pan = hide ? 0 : Math.max(0, -inset - cardLeft / value) + Math.min(0, inset - cardRight / value);
        if (minX / value + pan < -0.900001 || maxX / value + pan > 0.900001) continue;
        // Prefer the original magnification, with a small bias towards
        // including the label when the two compositions are close.
        const score =
          Math.abs(Math.log(value / current)) + Math.abs(shift) * 1.3 + (hide ? 0.118 : 0) + Math.abs(pan) * 0.85;
        if (score < best) {
          best = score;
          fit = value;
          this.focusRise = shift;
          this.focusPan = pan;
        }
      }
    }
    return inspect(toDegrees(fit));
  }

  zoomToEntry(entry) {
    if (!entry || entry.priceHidden) return;
    this.closeRoomJumpMenu();
    this.hideTooltip();
    this.selectedEntry = null;
    if (!this.focusedEntry) {
      this.walkthrough.saveCurrentView();
    }
    this.focusedEntry = entry;
    this.targetFov = this.getZoomFovForEntry(entry);
    // Immediately stream full-resolution LOD0 + 512-layer POM for the zoomed sculpture!
    this.ensureFullResForEntry(entry);
    this.requestRender();

    const dist = this.walkthrough.pos.distanceTo(entry.focusPos);
    const duration = Math.max(0.38, Math.min(0.88, 0.36 + dist * 0.10));
    this.walkthrough.walkTo(entry.focusPos, entry.focusTarget, duration);
  }

  clearZoom({ restoreView = false, instant = false } = {}) {
    this.selectedEntry = null;
    this.focusedEntry = null;
    setFocusedContainer(null);
    this.targetFov = this.defaultFov;
    if (instant && this.camera) {
      this.updateFocusOffset();
      this.camera.fov = this.defaultFov;
      this.camera.updateProjectionMatrix();
    }
    if (restoreView && this.walkthrough?.savedView) {
      this.walkthrough.restoreSavedView(0.65);
    }
  }

  handleSculptureTap(entry) {
    if (!entry || entry.priceHidden) return;
    const now = performance.now();
    const isDoubleTap =
      (this.lastTapEntry === entry && (now - this.lastTapTime) < 500) ||
      this.focusedEntry === entry;

    this.lastTapEntry = entry;
    this.lastTapTime = now;

    if (isDoubleTap) {
      this.lastTapEntry = null;
      this.lastTapTime = 0;
      const dist = this.walkthrough.pos.distanceTo(entry.focusPos);
      // If already zoomed in front of the piece (allowing plinth-collision offset), open specs immediately; otherwise glide & open!
      this.selectEntry(entry, { instant: dist < 0.85 });
    } else {
      this.zoomToEntry(entry);
    }
  }

  selectEntry(entry, { instant = false, direction = 0 } = {}) {
    if (!entry || entry.priceHidden) return;
    if (this.walkthrough.isPointerLocked) {
      this.walkthrough.exitPointerLock();
    }
    this.closeRoomJumpMenu();
    this.selectedEntry = entry;
    this.focusedEntry = entry;
    this.targetFov = this.getZoomFovForEntry(entry);
    this.ensureFullResForEntry(entry);
    this.requestRender();
    this.hideTooltip();

    const list = this.getVisibleRoomEntries();
    const idx = Math.max(0, list.indexOf(entry));
    const total = Math.max(1, list.length);

    if (instant) {
      this.walkthrough.teleportTo(entry.focusPos, entry.focusTarget);
      this.walkthrough.enabled = false;
      this.folio.open(entry.product, { index: idx, total, direction });
      return;
    }

    if (this.folio.isOpen) {
      this.folio.renderProduct(entry.product, { index: idx, total, direction });
      this.walkthrough.walkTo(entry.focusPos, entry.focusTarget, 0.72);
      return;
    }

    const dist = this.walkthrough.pos.distanceTo(entry.focusPos);
    const duration = Math.max(0.45, Math.min(0.95, 0.42 + dist * 0.10));
    this.walkthrough.walkTo(entry.focusPos, entry.focusTarget, duration, () => {
      if (this.selectedEntry === entry) {
        this.walkthrough.enabled = false;
        this.folio.open(entry.product, { index: idx, total });
      }
    });
  }

  stepFolio(delta) {
    if (this.reviewMode?.active) {
      this.reviewMode.step(delta);
      return;
    }
    const list = this.getVisibleRoomEntries();
    if (!list.length) return;
    const idx = this.selectedEntry ? list.indexOf(this.selectedEntry) : -1;
    const nextIdx = (idx + delta + list.length) % list.length;
    this.selectEntry(list[nextIdx], { direction: delta });
  }

  openCatalogDrawer() {
    this.closeRoomJumpMenu();
    if (this.folio.isOpen) this.folio.close(true);
    this.walkthrough.exitPointerLock();
    this.walkthrough.enabled = false;
    this.catalogDrawer.classList.remove('hidden');
    this.catalogDrawer.setAttribute('aria-hidden', 'false');
    this.renderCatalogList(this.catalogSearch.value);
    this.catalogSearch.focus();
  }

  closeCatalogDrawer() {
    this.catalogDrawer.classList.add('hidden');
    this.catalogDrawer.setAttribute('aria-hidden', 'true');
    if (!this.folio.isOpen && !this.reviewMode?.active) {
      this.walkthrough.enabled = true;
    }
  }

  renderCatalogList(query = '') {
    const q = query.trim().toLowerCase();
    const isFiltered = Number.isFinite(this.maxPrice);
    const matches = this.catalog.items.filter((p) => {
      if (isFiltered && !isProductWithinMaxPrice(p, this.maxPrice)) return false;
      if (!q) return true;
      const roomLabel = ROOM_META_MAP.get(p._roomId)?.label || '';
      const wingLabel = ROOM_META_MAP.get(p._roomId)?.wingLabel || '';
      return (
        (p.name || '').toLowerCase().includes(q) ||
        (p._displaySku || p.sku || '').toLowerCase().includes(q) ||
        (p.sku || '').toLowerCase().includes(q) ||
        roomLabel.toLowerCase().includes(q) ||
        wingLabel.toLowerCase().includes(q)
      );
    });

    if (isFiltered) {
      const capStr = this.maxPrice === 0 ? '$0' : `$${this.maxPrice.toLocaleString('en-US')}`;
      this.drawerSubtitle.textContent = `${matches.length} pieces up to ${capStr} (of ${this.catalog.items.length})`;
    } else {
      this.drawerSubtitle.textContent = q
        ? `${matches.length} matching pieces of ${this.catalog.items.length}`
        : `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;
    }

    this.catalogList.innerHTML = '';
    for (const p of matches.slice(0, 180)) {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'catalog-row';
      const roomLabel = ROOM_META_MAP.get(p._roomId)?.label || '';
      row.innerHTML = `
        <div>
          <div class="catalog-row-title">${p.name}</div>
          <div class="catalog-row-sub">${roomLabel} · ${formatDims(p.dimensions_cm)}</div>
        </div>
        <div class="catalog-row-price">${formatPrice(p.price_usd)}</div>
      `;
      row.addEventListener('click', () => {
        this.closeCatalogDrawer();
        if (this.reviewMode?.active) {
          this.reviewMode.onlyFlagged = false;
          this.reviewMode.setScope(this.reviewMode.scopeId === 'all' ? 'all' : p._roomId, p.sku);
          return;
        }
        if (p._roomId !== this.activeRoomId) {
          this.loadRoom(p._roomId);
          this.renderNavigation();
          this.renderRoomJumpMenu();
        }
        const entry = this.currentRoom?.interactables.find((e) => e.product.id === p.id);
        if (entry) this.selectEntry(entry);
      });
      this.catalogList.appendChild(row);
    }
  }

  hideTooltip() {
    this.hoverTooltip.classList.add('hidden');
  }

  bindMobileJoystick() {
    if (!this.joystickBase || !this.joystickKnob) return;
    let activePid = null;
    const maxR = 34;

    const updateStick = (clientX, clientY) => {
      const rect = this.joystickBase.getBoundingClientRect();
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.5;
      let dx = clientX - cx;
      let dy = clientY - cy;
      const dist = Math.hypot(dx, dy);
      if (dist > maxR) {
        dx = (dx / dist) * maxR;
        dy = (dy / dist) * maxR;
      }
      this.joystickKnob.style.transform = `translate(calc(-50% + ${dx.toFixed(1)}px), calc(-50% + ${dy.toFixed(1)}px))`;
      this.walkthrough.setJoystick(dx / maxR, dy / maxR);
    };

    const resetStick = () => {
      activePid = null;
      this.joystickKnob.style.transform = 'translate(-50%, -50%)';
      this.walkthrough.setJoystick(0, 0);
    };

    this.joystickBase.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      activePid = e.pointerId;
      this.joystickBase.setPointerCapture(e.pointerId);
      updateStick(e.clientX, e.clientY);
    });

    this.joystickBase.addEventListener('pointermove', (e) => {
      if (e.pointerId !== activePid) return;
      e.stopPropagation();
      updateStick(e.clientX, e.clientY);
    });

    this.joystickBase.addEventListener('pointerup', (e) => {
      if (e.pointerId === activePid) resetStick();
    });
    this.joystickBase.addEventListener('pointercancel', resetStick);
  }

  bindEvents() {
    window.addEventListener('resize', () => {
      const dpr = this.getEffectivePixelRatio();
      this.renderer.setPixelRatio(dpr);
      this.camera.aspect = window.innerWidth / window.innerHeight;
      if (this.focusedEntry && !this.reviewMode?.active) {
        this.targetFov = this.getZoomFovForEntry(this.focusedEntry);
        this.updateFocusOffset();
        this.camera.fov = this.targetFov;
      }
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
      if (this.composer) {
        const {width, height} = this.canvas;
        const plan = edgePlan(width, height, getMemoryProfile(), this.edgeLimits);
        resizeEdges(this.composer, this.areaPass, plan, width, height);
        // The previous surface lives outside the composer. Release its
        // old allocation on resize even while detail transitions are idle.
        const scene = this.composer.readBuffer;
        this.detailTransition?.target?.setSize(scene.width, scene.height);
        this._msaaSamples = plan.samples;
      }
      this.reviewMode?.onResize();
      this.requestRender();
    });

    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) {
        this.clock.getDelta(); // Reset clock delta so resuming from background never spikes dt
        this.requestRender();
      }
    });

    for (const ev of ['pointerdown', 'pointermove', 'pointerup', 'wheel', 'keydown']) {
      window.addEventListener(ev, () => {
        this._lastActivityAt = performance.now();
      }, { passive: true });
    }

    document.addEventListener('pointerdown', (e) => {
      if (!this.roomJumpMenu.classList.contains('hidden')) {
        if (!this.roomJumpMenu.contains(e.target) && !this.roomJumpBtn.contains(e.target)) {
          this.closeRoomJumpMenu();
        }
      }
    });

    this.canvas.addEventListener('pointerdown', (e) => {
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    this.canvas.addEventListener('pointermove', (e) => {
      if (this.reviewMode?.active || this.walkthrough.isPointerLocked || this.folio.isOpen) return;
      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      const hit = this.pickTarget(this.pointerNdc);
      if (hit && hit.type === 'sculpture') {
        if (this.hoveredEntry !== hit.entry) {
          this.prefetchFullResForEntry(hit.entry);
        }
        this.hoveredEntry = hit.entry;
        this.canvas.classList.add('pointer');
        this.hoverTitle.textContent = hit.entry.product.name;
        const actionHint = hit.entry === this.focusedEntry
          ? 'TAP AGAIN FOR SPECS'
          : 'TAP TO ZOOM · 2× FOR SPECS';
        this.hoverMeta.textContent = `${formatPrice(hit.entry.product.price_usd)} · ${formatDims(hit.entry.product.dimensions_cm)} · ${actionHint}`;
        this.hoverTooltip.style.left = `${Math.min(e.clientX, window.innerWidth - 310)}px`;
        this.hoverTooltip.style.top = `${Math.max(84, e.clientY)}px`;
        this.hoverTooltip.classList.remove('hidden');
      } else if (hit && hit.type === 'door') {
        this.hoveredEntry = null;
        this.canvas.classList.add('pointer');
        const ps = getPreloadStats();
        const isReady = Boolean(ps.rooms?.[hit.roomMeta.id]?.ready);
        this.hoverTitle.textContent = `ENTER ${hit.roomMeta.label.toUpperCase()}`;
        this.hoverMeta.textContent = isReady
          ? `${hit.roomMeta.wingLabel} · PRELOADED & READY — CLICK TO ENTER INSTANTLY`
          : `${hit.roomMeta.wingLabel} · CLICK DOORWAY TO WALK IN`;
        this.hoverTooltip.style.left = `${Math.min(e.clientX, window.innerWidth - 310)}px`;
        this.hoverTooltip.style.top = `${Math.max(84, e.clientY)}px`;
        this.hoverTooltip.classList.remove('hidden');
      } else {
        this.hoveredEntry = null;
        this.canvas.classList.remove('pointer');
        this.hideTooltip();
      }
    });

    this.canvas.addEventListener('pointerup', (e) => {
      if (this.reviewMode?.active || this.folio.isOpen) return;
      if (this.walkthrough.isPointerLocked) {
        const hit = this.pickTarget(this.centerNdc);
        if (hit && hit.type === 'sculpture') {
          this.handleSculptureTap(hit.entry);
        } else if (hit && hit.type === 'door') {
          if (!this.enterPortalArchway(hit.side)) {
            this.loadRoom(hit.roomMeta.id);
          }
        }
        return;
      }

      const dx = e.clientX - this.pointerDownPos.x;
      const dy = e.clientY - this.pointerDownPos.y;
      const tapSlop = e.pointerType === 'touch' ? 12 : 6;
      if (Math.hypot(dx, dy) > tapSlop) return;

      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      const hit = this.pickTarget(this.pointerNdc);
      if (hit && hit.type === 'sculpture') {
        this.handleSculptureTap(hit.entry);
      } else if (hit && hit.type === 'door') {
        if (!this.enterPortalArchway(hit.side)) {
          this.loadRoom(hit.roomMeta.id);
        }
      } else if (this.focusedEntry) {
        this.clearZoom();
      }
    });

    document.getElementById('btn-back-gallery').addEventListener('click', () => {
      this.clearZoom({ restoreView: true });
    });
    document.getElementById('btn-focus-details').addEventListener('click', () => {
      if (this.focusedEntry) this.selectEntry(this.focusedEntry, { instant: true });
    });
    document.getElementById('btn-focus-stand').addEventListener('click', () => {
      this.enterReviewMode({ startSku: this.focusedEntry?.product.sku });
    });
    this.roomJumpBtn.addEventListener('click', () => this.toggleRoomJumpMenu());

    if (this.reviewModeBtn) {
      this.reviewModeBtn.addEventListener('click', () => {
        if (this.reviewMode?.active) this.exitReviewMode();
        else this.enterReviewMode();
      });
    }

    this.pointerLockBtn.addEventListener('click', () => {
      if (this.walkthrough.isPointerLocked) this.walkthrough.exitPointerLock();
      else {
        if (this.folio.isOpen) this.folio.close();
        this.closeCatalogDrawer();
        this.closeRoomJumpMenu();
        this.walkthrough.requestPointerLock();
      }
    });

    if (this.mezzanineBtn) {
      this.mezzanineBtn.addEventListener('click', () => this.goToMezzanine(false));
    }

    document.getElementById('btn-reset-view').addEventListener('click', () => {
      if (this.folio.isOpen) this.folio.close();
      this.clearZoom();
      if (this.currentRoom) {
        this.walkthrough.walkTo(this.currentRoom.entranceSpawn.pos, this.currentRoom.entranceSpawn.target, 0.8);
      }
    });

    document.getElementById('btn-catalog').addEventListener('click', () => this.openCatalogDrawer());
    document.getElementById('drawer-close').addEventListener('click', () => this.closeCatalogDrawer());
    this.catalogSearch.addEventListener('input', () => this.renderCatalogList(this.catalogSearch.value));

    if (this.priceFilterBar) {
      this.priceFilterBar.addEventListener('pointerdown', (e) => e.stopPropagation());
    }
    if (this.priceSlider) {
      this.priceSlider.addEventListener('input', () => {
        const cap = sliderPosToMaxPrice(Number(this.priceSlider.value));
        this.setMaxPrice(cap, { fromSlider: true });
      });
    }
    if (this.priceResetBtn) {
      this.priceResetBtn.addEventListener('click', () => this.setMaxPrice(Infinity));
    }
    if (this.priceEmptyResetBtn) {
      this.priceEmptyResetBtn.addEventListener('click', () => this.setMaxPrice(Infinity));
    }

    window.addEventListener('keydown', (e) => {
      if (document.activeElement === this.catalogSearch) {
        if (e.key === 'Escape') this.closeCatalogDrawer();
        return;
      }
      if (!this.catalogDrawer.classList.contains('hidden') && e.key === 'Escape') {
        this.closeCatalogDrawer();
        return;
      }
      if (this.reviewMode?.active) {
        if (e.key === '/' || e.key === 'k') {
          e.preventDefault();
          this.openCatalogDrawer();
          return;
        }
        if (this.reviewMode.handleKeyDown(e)) return;
      }
      if (e.key === 'Escape') {
        if (this.folio.isOpen) {
          this.folio.close();
        } else if (this.focusedEntry) {
          this.clearZoom({ restoreView: true });
        } else {
          this.closeCatalogDrawer();
          this.closeRoomJumpMenu();
        }
      } else if (this.folio.isOpen) {
        if (e.key === 'ArrowRight') {
          e.preventDefault();
          this.stepFolio(1);
        } else if (e.key === 'ArrowLeft') {
          e.preventDefault();
          this.stepFolio(-1);
        }
      } else if (e.key === '/' || e.key === 'k') {
        e.preventDefault();
        this.openCatalogDrawer();
      } else if (e.key === 'v' || e.key === 'V') {
        this.enterReviewMode();
      } else if (e.key === 'j' || e.key === 'J') {
        this.toggleRoomJumpMenu();
      } else if (e.key === 'm' || e.key === 'M') {
        this.goToMezzanine(false);
      } else if (e.key === 'r' || e.key === 'R') {
        this.clearZoom();
        if (this.currentRoom) {
          this.walkthrough.walkTo(this.currentRoom.entranceSpawn.pos, this.currentRoom.entranceSpawn.target, 0.8);
        }
      }
    });
  }

  getEntryBroadphaseBounds(entry) {
    const glbLoaded = Boolean(entry.sculpture?.userData?.glbLoaded);
    if (entry._broadBounds && entry._broadBoundsLoaded === glbLoaded) {
      return entry._broadBounds;
    }
    const targetObj = entry.plinthGroup || entry.sculpture || entry.hitMesh;
    if (!targetObj) return null;
    targetObj.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(targetObj);
    if (box.isEmpty()) return null;
    if (entry.revolveTarget || entry.sculpture?.userData?.revolveTarget) {
      const size = new THREE.Vector3();
      const center = new THREE.Vector3();
      box.getSize(size);
      box.getCenter(center);
      const r = Math.hypot(size.x, size.z) * 0.55;
      box.min.x = Math.min(box.min.x, center.x - r);
      box.max.x = Math.max(box.max.x, center.x + r);
      box.min.z = Math.min(box.min.z, center.z - r);
      box.max.z = Math.max(box.max.z, center.z + r);
    }
    box.expandByScalar(0.02);
    entry._broadBounds = box;
    entry._broadBoundsLoaded = glbLoaded;
    return box;
  }

  pickTarget(ndc) {
    if (!this.currentRoom) return null;
    this.camera.updateMatrixWorld();
    this.raycaster.setFromCamera(ndc, this.camera);
    const ray = this.raycaster.ray;
    const interactables = this.currentRoom.interactables || [];
    const focused = this.focusedEntry;

    let bestExact = null; // { distance, type, entry?, roomMeta? }
    const broadHits = [];

    for (let i = 0; i < interactables.length; i++) {
      const entry = interactables[i];
      if (entry.priceHidden) continue;
      const bounds = this.getEntryBroadphaseBounds(entry);
      if (!bounds || !ray.intersectsBox(bounds)) continue;

      const isFocused = entry === focused;
      const glbLoaded = Boolean(entry.sculpture?.userData?.glbLoaded);

      // 1. Exact 3D triangle raycast against the loaded sculpture geometry
      if (entry.sculpture && glbLoaded) {
        const meshHits = this.raycaster.intersectObject(entry.sculpture, true);
        for (let j = 0; j < meshHits.length; j++) {
          const h = meshHits[j];
          if (h.distance < 0.05) continue;
          if (!bestExact || h.distance < bestExact.distance) {
            bestExact = { distance: h.distance, type: 'sculpture', entry };
          }
          break;
        }
      }

      // 2. Exact intersection against the visible pedestal / plaque meshes
      if (entry.plinthPickMeshes && entry.plinthPickMeshes.length) {
        const plinthHits = this.raycaster.intersectObjects(entry.plinthPickMeshes, false);
        for (let j = 0; j < plinthHits.length; j++) {
          const h = plinthHits[j];
          if (h.distance < 0.05) continue;
          if (!bestExact || h.distance < bestExact.distance) {
            // For non-focused entries, clicking any part of their pedestal switches to them.
            // For the focused entry, clicking its title plaque opens specs, while its blank
            // pedestal shaft acts strictly as an opaque occluder (never falsely opens specs).
            const isTargetable = !isFocused || h.object === entry.labelMesh;
            bestExact = isTargetable
              ? { distance: h.distance, type: 'sculpture', entry }
              : { distance: h.distance, type: 'occluder' };
          }
          break;
        }
      }

      // 3. Collect forgiving hitbox fallback ONLY for non-focused entries (or unloaded GLBs),
      // so the focused model's empty-air hitbox padding NEVER hijacks clicks meant for another model!
      if (!isFocused || !glbLoaded) {
        broadHits.push(entry.hitMesh);
      }
    }

    // Also test open doorway portals (next & prev rooms) against exact depth
    const staticTargets = [];
    if (this.currentRoom.doorPortalMeshes?.length) {
      staticTargets.push(...this.currentRoom.doorPortalMeshes);
    } else if (this.currentRoom.doorPortalMesh) {
      staticTargets.push(this.currentRoom.doorPortalMesh);
    }
    if (staticTargets.length) {
      const staticHits = this.raycaster.intersectObjects(staticTargets, false);
      for (let j = 0; j < staticHits.length; j++) {
        const h = staticHits[j];
        if (h.distance < 0.05) continue;
        if (!bestExact || h.distance < bestExact.distance) {
          const obj = h.object;
          if (obj.userData.doorTargetRoom) {
            bestExact = {
              distance: h.distance,
              type: 'door',
              roomMeta: obj.userData.doorTargetRoom,
              side: obj.userData.doorSide || null,
            };
          }
        }
        break;
      }
    }

    if (bestExact) {
      if (bestExact.type === 'sculpture') return { type: 'sculpture', entry: bestExact.entry };
      if (bestExact.type === 'door') return { type: 'door', roomMeta: bestExact.roomMeta, side: bestExact.side };
      return null; // Occluded by focused pedestal shaft
    }

    // Pass 2: Forgiving bounding-box fallback for slender/distant non-focused sculptures
    if (broadHits.length) {
      const fbHits = this.raycaster.intersectObjects(broadHits, false);
      if (fbHits.length && fbHits[0].object.userData.interactable) {
        return { type: 'sculpture', entry: fbHits[0].object.userData.interactable };
      }
    }

    return null;
  }

  animate() {
    requestAnimationFrame(() => this.animate());

    // Pause all WebGL rendering when browser tab is hidden (0% GPU/CPU background burn)
    if (document.hidden) return;

    const dt = Math.min(this.clock.getDelta(), 0.05);
    const now = performance.now();

    if (this.reviewMode?.active) {
      const reviewMoving = this.reviewMode.update(dt);
      const isActive =
        this._needsRender ||
        reviewMoving ||
        (now - this._lastActivityAt) < 450;
      if (!isActive) return;
      this._needsRender = false;
      this.renderFrame();
      return;
    }

    this.walkthrough.update(dt);

    // Retain peripheral vision through the initial turn. Tight optical
    // zoom while facing the side wall magnifies motion and fine texture.
    const glide = this.focusedEntry && this.walkthrough.glide;
    const progress = glide ? THREE.MathUtils.smoothstep(glide.t, 0.28, 0.86) : 1;
    const lensStep = 1 - Math.exp(-9 * dt * progress);
    let fovMoving = this.updateFocusOffset(lensStep);
    if (this.camera.fov !== this.targetFov) {
      const delta = this.targetFov - this.camera.fov;
      this.camera.fov = Math.abs(delta) < 0.0001
        ? this.targetFov : this.camera.fov + delta * lensStep;
      this.camera.updateProjectionMatrix();
      fovMoving = true;
    }

    if (this.walkthrough.isPointerLocked && this.currentRoom) {
      const hit = this.pickTarget(this.centerNdc);
      if (hit && hit.type === 'sculpture') {
        this.hoveredEntry = hit.entry;
        const hint = hit.entry === this.focusedEntry ? 'CLICK AGAIN FOR SPECS' : 'CLICK TO ZOOM · 2× FOR SPECS';
        this.reticleLabel.textContent = `${hit.entry.product.name} · ${hint}`;
        this.reticleLabel.classList.remove('hidden');
      } else if (hit && hit.type === 'door') {
        this.hoveredEntry = null;
        this.reticleLabel.textContent = `ENTER ${hit.roomMeta.label.toUpperCase()} · CLICK`;
        this.reticleLabel.classList.remove('hidden');
      } else {
        this.hoveredEntry = null;
        this.reticleLabel.classList.add('hidden');
      }
    }

    let hasRevolving = false;
    if (this.currentRoom) {
      for (const entry of this.currentRoom.interactables) {
        if (entry.priceHidden) continue;
        const rev = entry.revolveTarget || entry.sculpture?.userData?.revolveTarget;
        if (rev) {
          const active = entry === this.selectedEntry || entry === this.focusedEntry || entry === this.hoveredEntry;
          rev.rotation.y += dt * (active ? 0.55 : 0.10);
          hasRevolving = true;
        }
      }

      // Flush up to 4 deferred background LOD0 swaps per frame so all visible foreground/midground statues promote swiftly
      if (flushPendingLodSwaps(4)) {
        this.requestRender({ updateShadows: true });
      }

      // Periodically run distance/frustum/focus LOD0 streaming & LRU eviction (every 100ms)
      if (now - this._lastStreamAt >= 100) {
        this._lastStreamAt = now;
        updateModelStreaming(
          this.camera,
          this.currentRoom,
          this.focusedEntry,
          this.hoveredEntry,
          () => this.requestRender({ updateShadows: true })
        );
      }
    }

    // Detect camera motion/rotation or active interaction so static rooms pause GPU rendering when idle!
    const camSig = `${this.camera.position.x.toFixed(4)},${this.camera.position.y.toFixed(4)},${this.camera.position.z.toFixed(4)},${this.camera.rotation.y.toFixed(4)},${this.camera.rotation.x.toFixed(4)},${this.camera.fov.toFixed(2)}`;
    const camChanged = camSig !== this._lastCamSig;
    if (camChanged) {
      this._lastCamSig = camSig;
      if (this.currentRoom?.updatePortals) {
        this.currentRoom.updatePortals(this.camera);
      }
    }

    // Seamless real-space threshold crossing handoff: triggers transparently the exact instant the
    // visitor walks (WASD/joystick/scroll) OR smoothly glides (clicked archway) across the stone threshold!
    if (this.currentRoom?.doorInfo && this.walkthrough.enabled && !this.folio?.isOpen) {
      const pos = this.walkthrough.pos;
      const northDoor = this.currentRoom.doorInfo.north;
      const southDoor = this.currentRoom.doorInfo.south;
      const halfThick = WALL_THICK * 0.5;
      const crossMargin = 0.04; // 4 cm hysteresis past stone mid-plane prevents any threshold ping-pong
      if (
        northDoor &&
        this.nextNeighborRoom &&
        pos.z < northDoor.z - halfThick - crossMargin &&
        Math.abs(pos.x - northDoor.centerX) <= northDoor.width * 0.55
      ) {
        this.handoffToNeighborRoom('north');
      } else if (
        southDoor &&
        this.prevNeighborRoom &&
        pos.z > southDoor.z + halfThick + crossMargin &&
        Math.abs(pos.x - southDoor.centerX) <= southDoor.width * 0.55
      ) {
        this.handoffToNeighborRoom('south');
      }
    }

    const isActive =
      this._needsRender ||
      camChanged ||
      fovMoving ||
      hasRevolving ||
      Boolean(this.walkthrough.glide) ||
      this.walkthrough.isDraggingLook ||
      this.walkthrough.keys.size > 0 ||
      (now - this._lastActivityAt) < 450;

    if (!isActive) return;

    this._needsRender = false;
    this.renderFrame();
  }
}

new FrankMeislerGalleryApp();
