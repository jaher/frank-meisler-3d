/**
 * Frank Meisler 3D Fine Art Gallery — Main Interactive Application
 *
 * - All 599 products from data/catalog.json across all 14 rooms & 4 wings
 *   mirroring frank-meisler.com (JUDAICA, UNIVERSAL, NEW COLLECTIONS, SPECIAL PROJECTS)
 * - ACESFilmic WebGLRenderer + PCFSoftShadowMap + custom museum PMREM IBL
 * - Custom GLSL brushed anisotropic metal + patina, reflective obsidian floor,
 *   warm spotlight pools, volumetric light cones & faint gold air shimmer
 * - Smooth OrbitControls + WASD walking + clickable adjoining-room doorways
 * - Raycast hover tooltips & click-to-inspect detail panel with lazy-loaded photos
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildGalleryEnvironment } from './shaders.js?v=20261208-02';
import {
  WINGS,
  ROOM_META_MAP,
  loadCatalog,
  formatPrice,
  formatDims,
} from './catalog.js?v=20261208-02';
import { buildGalleryRoom } from './gallery.js?v=20261208-02';
import { buildSculptureForProduct } from './models/index.js?v=20261208-02';

export const ASSET_VERSION = '20261208-02';

const ORDERED_ROOM_IDS = Array.from(ROOM_META_MAP.keys());

class FrankMeislerGalleryApp {
  constructor() {
    this.canvas = document.getElementById('gallery-canvas');
    this.overlay = document.getElementById('loading-overlay');
    this.hud = document.getElementById('hud');
    this.progressFill = document.getElementById('progress-fill');
    this.progressTrack = document.getElementById('progress-track');
    this.loadingStatus = document.getElementById('loading-status');
    this.loadingDetail = document.getElementById('loading-detail');
    this.loadingPct = document.getElementById('loading-pct');

    // HUD & Panels
    this.wingNav = document.getElementById('wing-nav');
    this.roomPills = document.getElementById('room-pills');
    this.roomCounter = document.getElementById('room-counter');
    this.footerWing = document.getElementById('footer-wing');
    this.footerRoom = document.getElementById('footer-room');
    this.hoverTooltip = document.getElementById('hover-tooltip');
    this.hoverTitle = document.getElementById('hover-title');
    this.hoverMeta = document.getElementById('hover-meta');

    this.detailPanel = document.getElementById('detail-panel');
    this.detailCategory = document.getElementById('detail-category');
    this.detailImg = document.getElementById('detail-img');
    this.detailNoImg = document.getElementById('detail-no-img');
    this.detailThumbs = document.getElementById('detail-thumbs');
    this.detailSku = document.getElementById('detail-sku');
    this.detailStock = document.getElementById('detail-stock');
    this.detailName = document.getElementById('detail-name');
    this.detailPrice = document.getElementById('detail-price');
    this.detailDims = document.getElementById('detail-dims');
    this.detailDimsSource = document.getElementById('detail-dims-source');
    this.detailDimsRaw = document.getElementById('detail-dims-raw');
    this.detailRawRow = document.getElementById('detail-raw-row');
    this.detailDesc = document.getElementById('detail-desc');
    this.detailBuyLink = document.getElementById('detail-buy-link');

    this.catalogDrawer = document.getElementById('catalog-drawer');
    this.catalogSearch = document.getElementById('catalog-search');
    this.catalogList = document.getElementById('catalog-list');
    this.drawerSubtitle = document.getElementById('drawer-subtitle');

    this.scene = null;
    this.camera = null;
    this.renderer = null;
    this.controls = null;
    this.clock = new THREE.Clock();

    this.catalog = null;
    this.activeWingId = 'judaica';
    this.activeRoomId = 'jerusalem';
    this.currentRoom = null;
    this.selectedEntry = null;
    this.hoveredEntry = null;
    this.scaleVisible = true;
    this.isLoaded = false;

    this.raycaster = new THREE.Raycaster();
    this.pointerNdc = new THREE.Vector2(-99, -99);
    this.pointerDownPos = { x: 0, y: 0 };
    this.keysHeld = new Set();
    this.camLerp = null;

    this.init();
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
      this.setProgress(15, 'Loading Frank Meisler catalog…', '599 fine art sculptures');
      this.catalog = await loadCatalog(ASSET_VERSION);

      const urlRoom = new URLSearchParams(window.location.search).get('room');
      const initialRoom = urlRoom && ROOM_META_MAP.has(urlRoom) ? urlRoom : 'jerusalem';
      const initialMeta = ROOM_META_MAP.get(initialRoom);

      this.setProgress(45, 'Initializing WebGL renderer & studio lighting…', 'PMREM environment & GLSL shaders');
      this.setupThree();

      this.setProgress(75, `Sculpting the ${initialMeta.label} Gallery…`, `${this.catalog.byRoom.get(initialRoom).length} pieces at true scale`);
      this.loadRoom(initialRoom, false);
      this.renderNavigation();

      this.bindEvents();
      this.setProgress(100, 'Welcome to the Frank Meisler Gallery', 'Ready');

      this.renderer.render(this.scene, this.camera);
      this.isLoaded = true;
      this.canvas.classList.add('ready');
      this.hud.classList.remove('hidden');
      this.overlay.classList.add('dismissed');

      window.galleryApp = this;
      this.animate();
    } catch (err) {
      console.error('Gallery init failed:', err);
      this.setProgress(100, `Unable to initialize gallery: ${err.message}`, 'Please reload');
    }
  }

  setupThree() {
    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.10;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b0b0d);
    this.scene.fog = new THREE.FogExp2(0x111012, 0.015);
    this.scene.environment = buildGalleryEnvironment(this.renderer);
    this.scene.environmentIntensity = 1.12;

    this.camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.04, 75);

    this.controls = new OrbitControls(this.camera, this.canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.065;
    this.controls.rotateSpeed = 0.65;
    this.controls.zoomSpeed = 0.9;
    this.controls.panSpeed = 0.75;
    this.controls.minDistance = 0.22;
    this.controls.maxDistance = 24.0;
    this.controls.maxPolarAngle = Math.PI * 0.495;
    this.controls.minPolarAngle = 0.14;
  }

  renderNavigation() {
    this.wingNav.innerHTML = '';
    for (const wing of WINGS) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `wing-btn${wing.id === this.activeWingId ? ' active' : ''}`;
      btn.textContent = wing.label;
      btn.dataset.wing = wing.id;
      const wingTotal = wing.rooms.reduce((acc, r) => acc + (this.catalog.byRoom.get(r.id)?.length || 0), 0);
      btn.title = `${wing.label} (${wingTotal} pieces)`;
      btn.addEventListener('click', () => {
        this.activeWingId = wing.id;
        this.loadRoom(wing.rooms[0].id, false);
        this.renderNavigation();
      });
      this.wingNav.appendChild(btn);
    }

    this.roomPills.innerHTML = '';
    const activeWing = WINGS.find((w) => w.id === this.activeWingId) || WINGS[0];
    for (const room of activeWing.rooms) {
      const count = this.catalog.byRoom.get(room.id)?.length || 0;
      const pill = document.createElement('button');
      pill.type = 'button';
      pill.role = 'tab';
      pill.className = `room-pill${room.id === this.activeRoomId ? ' active' : ''}`;
      pill.dataset.room = room.id;
      pill.innerHTML = `${room.label}<span class="pill-count">${count}</span>`;
      pill.title = `${room.label} — ${room.subtitle} (${count} pieces)`;
      pill.addEventListener('click', () => {
        this.loadRoom(room.id, false);
        this.renderNavigation();
      });
      this.roomPills.appendChild(pill);
    }
  }

  getNextRoomMeta(roomId) {
    const idx = ORDERED_ROOM_IDS.indexOf(roomId);
    const nextId = ORDERED_ROOM_IDS[(idx + 1) % ORDERED_ROOM_IDS.length];
    return ROOM_META_MAP.get(nextId);
  }

  loadRoom(roomId, animateCamera = false) {
    const roomMeta = ROOM_META_MAP.get(roomId);
    if (!roomMeta) return;

    this.closeDetail();
    this.hoveredEntry = null;
    this.hideTooltip();

    if (this.currentRoom) {
      this.scene.remove(this.currentRoom.root);
      this.currentRoom.dispose();
    }

    this.activeRoomId = roomId;
    this.activeWingId = roomMeta.wingId;
    const products = this.catalog.byRoom.get(roomId) || [];
    const nextRoomMeta = this.getNextRoomMeta(roomId);

    this.currentRoom = buildGalleryRoom({
      roomMeta,
      nextRoomMeta,
      products,
      buildModelFn: (p) => buildSculptureForProduct(roomId, p),
    });
    this.currentRoom.scaleGroup.visible = this.scaleVisible;
    this.scene.add(this.currentRoom.root);

    // Position camera cleanly at room overview
    const { pos, target } = this.currentRoom.overviewCam;
    if (animateCamera) {
      this.flyTo(pos, target, 0.9);
    } else {
      this.camLerp = null;
      this.camera.position.copy(pos);
      this.controls.target.copy(target);
      this.controls.update();
    }

    // Sync HUD labels
    this.footerWing.textContent = roomMeta.wingLabel;
    this.footerRoom.textContent = roomMeta.label.toUpperCase();
    this.roomCounter.textContent = `${products.length} PIECES IN ROOM · ${this.catalog.items.length} TOTAL CATALOG`;
    this.drawerSubtitle.textContent = `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;
  }

  flyTo(endPos, endTarget, duration = 0.85) {
    this.camLerp = {
      startPos: this.camera.position.clone(),
      endPos: endPos.clone(),
      startTarget: this.controls.target.clone(),
      endTarget: endTarget.clone(),
      t: 0,
      duration,
    };
  }

  selectEntry(entry) {
    if (!entry) return;
    this.selectedEntry = entry;
    this.flyTo(entry.focusPos, entry.focusTarget, 0.85);
    this.openDetail(entry.product);
  }

  openDetail(product) {
    const meta = ROOM_META_MAP.get(product._roomId);
    this.detailCategory.textContent = `${meta ? meta.wingLabel : 'GALLERY'} · ${meta ? meta.label.toUpperCase() : ''}`;
    this.detailSku.textContent = product.sku ? `CATALOG # ${product.sku}` : `ID # ${product.id}`;
    this.detailStock.textContent = product.in_stock ? 'AVAILABLE' : 'BY INQUIRY';
    this.detailName.textContent = product.name || '';
    this.detailPrice.textContent = formatPrice(product.price_usd);
    this.detailDims.textContent = formatDims(product.dimensions_cm);
    this.detailDimsSource.textContent =
      product.dimensions_source === 'page'
        ? 'Published on frank-meisler.com'
        : 'Estimated from gallery photograph';

    if (product.dimensions_raw && product.dimensions_raw.length > 2) {
      this.detailRawRow.classList.remove('hidden');
      this.detailDimsRaw.textContent = product.dimensions_raw;
    } else {
      this.detailRawRow.classList.add('hidden');
    }

    this.detailDesc.textContent =
      product.description ||
      'Handmade Frank Meisler fine art metal sculpture crafted in Old Jaffa, Israel. Accompanied by an official Frank Meisler Gallery certificate of authenticity.';

    this.detailBuyLink.href = product.url || 'https://frank-meisler.com/';

    // Lazy-load product photos only on demand
    const imgs = product.images || [];
    this.detailThumbs.innerHTML = '';
    if (imgs.length > 0) {
      this.detailImg.classList.remove('hidden');
      this.detailNoImg.classList.add('hidden');
      this.detailImg.src = imgs[0];
      this.detailImg.alt = product.name || '';

      if (imgs.length > 1) {
        imgs.slice(0, 8).forEach((url, idx) => {
          const thumb = document.createElement('img');
          thumb.src = url;
          thumb.alt = `${product.name} view ${idx + 1}`;
          thumb.loading = 'lazy';
          thumb.decoding = 'async';
          thumb.className = `detail-thumb${idx === 0 ? ' active' : ''}`;
          thumb.addEventListener('click', () => {
            this.detailImg.src = url;
            this.detailThumbs.querySelectorAll('.detail-thumb').forEach((el) => el.classList.remove('active'));
            thumb.classList.add('active');
          });
          this.detailThumbs.appendChild(thumb);
        });
      }
    } else {
      this.detailImg.classList.add('hidden');
      this.detailImg.removeAttribute('src');
      this.detailNoImg.classList.remove('hidden');
    }

    this.detailPanel.classList.remove('hidden');
    this.detailPanel.setAttribute('aria-hidden', 'false');
  }

  closeDetail() {
    this.selectedEntry = null;
    this.detailPanel.classList.add('hidden');
    this.detailPanel.setAttribute('aria-hidden', 'true');
  }

  stepDetail(delta) {
    if (!this.currentRoom || !this.currentRoom.interactables.length) return;
    const list = this.currentRoom.interactables;
    const idx = this.selectedEntry ? list.indexOf(this.selectedEntry) : -1;
    const nextIdx = (idx + delta + list.length) % list.length;
    this.selectEntry(list[nextIdx]);
  }

  openCatalogDrawer() {
    this.catalogDrawer.classList.remove('hidden');
    this.catalogDrawer.setAttribute('aria-hidden', 'false');
    this.renderCatalogList(this.catalogSearch.value);
    this.catalogSearch.focus();
  }

  closeCatalogDrawer() {
    this.catalogDrawer.classList.add('hidden');
    this.catalogDrawer.setAttribute('aria-hidden', 'true');
  }

  renderCatalogList(query = '') {
    const q = query.trim().toLowerCase();
    const matches = this.catalog.items.filter((p) => {
      if (!q) return true;
      const roomLabel = ROOM_META_MAP.get(p._roomId)?.label || '';
      const wingLabel = ROOM_META_MAP.get(p._roomId)?.wingLabel || '';
      return (
        (p.name || '').toLowerCase().includes(q) ||
        (p.sku || '').toLowerCase().includes(q) ||
        roomLabel.toLowerCase().includes(q) ||
        wingLabel.toLowerCase().includes(q)
      );
    });

    this.drawerSubtitle.textContent = q
      ? `${matches.length} matching pieces of ${this.catalog.items.length}`
      : `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;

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
        if (p._roomId !== this.activeRoomId) {
          this.loadRoom(p._roomId, false);
          this.renderNavigation();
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

  bindEvents() {
    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });

    this.canvas.addEventListener('pointerdown', (e) => {
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
      this.camLerp = null;
    });

    this.canvas.addEventListener('pointermove', (e) => {
      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      const hit = this.pickTarget();
      if (hit && hit.type === 'sculpture') {
        this.hoveredEntry = hit.entry;
        this.canvas.classList.add('pointer');
        this.hoverTitle.textContent = hit.entry.product.name;
        this.hoverMeta.textContent = `${formatPrice(hit.entry.product.price_usd)} · ${formatDims(hit.entry.product.dimensions_cm)}`;
        this.hoverTooltip.style.left = `${Math.min(e.clientX, window.innerWidth - 310)}px`;
        this.hoverTooltip.style.top = `${Math.max(84, e.clientY)}px`;
        this.hoverTooltip.classList.remove('hidden');
      } else if (hit && hit.type === 'door') {
        this.hoveredEntry = null;
        this.canvas.classList.add('pointer');
        this.hoverTitle.textContent = `ENTER ${hit.roomMeta.label.toUpperCase()}`;
        this.hoverMeta.textContent = `${hit.roomMeta.wingLabel} · CLICK DOORWAY TO WALK IN`;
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
      const dx = e.clientX - this.pointerDownPos.x;
      const dy = e.clientY - this.pointerDownPos.y;
      if (Math.hypot(dx, dy) > 6) return;

      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      const hit = this.pickTarget();
      if (hit && hit.type === 'sculpture') {
        this.selectEntry(hit.entry);
      } else if (hit && hit.type === 'door') {
        this.loadRoom(hit.roomMeta.id, false);
        this.renderNavigation();
      }
    });

    document.getElementById('btn-reset-view').addEventListener('click', () => {
      this.closeDetail();
      if (this.currentRoom) {
        this.flyTo(this.currentRoom.overviewCam.pos, this.currentRoom.overviewCam.target, 0.85);
      }
    });

    const btnScale = document.getElementById('btn-scale-guide');
    btnScale.addEventListener('click', () => {
      this.scaleVisible = !this.scaleVisible;
      btnScale.classList.toggle('active', this.scaleVisible);
      btnScale.setAttribute('aria-pressed', String(this.scaleVisible));
      if (this.currentRoom) {
        this.currentRoom.scaleGroup.visible = this.scaleVisible;
      }
    });

    document.getElementById('btn-catalog').addEventListener('click', () => this.openCatalogDrawer());
    document.getElementById('drawer-close').addEventListener('click', () => this.closeCatalogDrawer());
    this.catalogSearch.addEventListener('input', () => this.renderCatalogList(this.catalogSearch.value));

    document.getElementById('detail-close').addEventListener('click', () => this.closeDetail());
    document.getElementById('detail-prev').addEventListener('click', () => this.stepDetail(-1));
    document.getElementById('detail-next').addEventListener('click', () => this.stepDetail(1));

    window.addEventListener('keydown', (e) => {
      if (document.activeElement === this.catalogSearch) {
        if (e.key === 'Escape') this.closeCatalogDrawer();
        return;
      }
      if (e.key === 'Escape') {
        this.closeDetail();
        this.closeCatalogDrawer();
      } else if (e.key === '/' || e.key === 'k') {
        e.preventDefault();
        this.openCatalogDrawer();
      } else if (e.key === 'r' || e.key === 'R') {
        this.closeDetail();
        if (this.currentRoom) {
          this.flyTo(this.currentRoom.overviewCam.pos, this.currentRoom.overviewCam.target, 0.85);
        }
      } else if (e.key === 'ArrowRight' && this.selectedEntry) {
        this.stepDetail(1);
      } else if (e.key === 'ArrowLeft' && this.selectedEntry) {
        this.stepDetail(-1);
      } else {
        this.keysHeld.add(e.key.toLowerCase());
      }
    });

    window.addEventListener('keyup', (e) => {
      this.keysHeld.delete(e.key.toLowerCase());
    });
  }

  pickTarget() {
    if (!this.currentRoom) return null;
    this.raycaster.setFromCamera(this.pointerNdc, this.camera);
    const meshes = this.currentRoom.interactables.map((e) => e.hitMesh);
    if (this.currentRoom.doorPortalMesh) meshes.push(this.currentRoom.doorPortalMesh);
    const hits = this.raycaster.intersectObjects(meshes, false);
    if (!hits.length) return null;
    const obj = hits[0].object;
    if (obj.userData.interactable) return { type: 'sculpture', entry: obj.userData.interactable };
    if (obj.userData.doorTargetRoom) return { type: 'door', roomMeta: obj.userData.doorTargetRoom };
    return null;
  }

  updateWalkControls(dt) {
    if (!this.keysHeld.size || !this.currentRoom) return;
    const speed = 2.8 * dt;
    const forward = new THREE.Vector3();
    this.camera.getWorldDirection(forward);
    forward.y = 0;
    if (forward.lengthSq() > 1e-6) forward.normalize();
    const right = new THREE.Vector3(-forward.z, 0, forward.x);

    const delta = new THREE.Vector3();
    if (this.keysHeld.has('w') || this.keysHeld.has('arrowup')) delta.addScaledVector(forward, speed);
    if (this.keysHeld.has('s') || this.keysHeld.has('arrowdown')) delta.addScaledVector(forward, -speed);
    if (this.keysHeld.has('d')) delta.addScaledVector(right, speed);
    if (this.keysHeld.has('a')) delta.addScaledVector(right, -speed);

    if (delta.lengthSq() > 0) {
      this.camLerp = null;
      this.camera.position.add(delta);
      this.controls.target.add(delta);
    }
  }

  clampCameraToRoom() {
    if (!this.currentRoom) return;
    const b = this.currentRoom.bounds;
    this.camera.position.x = Math.max(b.minX, Math.min(b.maxX, this.camera.position.x));
    this.camera.position.y = Math.max(b.minY, Math.min(b.maxY, this.camera.position.y));
    this.camera.position.z = Math.max(b.minZ, Math.min(b.maxZ, this.camera.position.z));

    this.controls.target.x = Math.max(b.minX + 0.2, Math.min(b.maxX - 0.2, this.controls.target.x));
    this.controls.target.y = Math.max(0.2, Math.min(3.5, this.controls.target.y));
    this.controls.target.z = Math.max(b.minZ + 0.2, Math.min(b.maxZ - 0.2, this.controls.target.z));
  }

  animate() {
    requestAnimationFrame(() => this.animate());
    const dt = Math.min(this.clock.getDelta(), 0.05);
    const elapsed = this.clock.getElapsedTime();

    if (this.camLerp) {
      this.camLerp.t += dt / this.camLerp.duration;
      const raw = Math.min(1, this.camLerp.t);
      const ease = raw < 0.5 ? 4 * raw * raw * raw : 1 - Math.pow(-2 * raw + 2, 3) / 2;
      this.camera.position.lerpVectors(this.camLerp.startPos, this.camLerp.endPos, ease);
      this.controls.target.lerpVectors(this.camLerp.startTarget, this.camLerp.endTarget, ease);
      if (raw >= 1) this.camLerp = null;
    }

    this.updateWalkControls(dt);
    this.controls.update();
    this.clampCameraToRoom();

    if (this.currentRoom) {
      this.currentRoom.goldDust.material.uniforms.uTime.value = elapsed;
      this.currentRoom.floorMat.uniforms.uTime.value = elapsed;
      this.currentRoom.lightConeMat.uniforms.uTime.value = elapsed;

      for (const entry of this.currentRoom.interactables) {
        if (entry.revolveTarget) {
          const active = entry === this.selectedEntry || entry === this.hoveredEntry;
          entry.revolveTarget.rotation.y += dt * (active ? 0.55 : 0.10);
        }
      }
    }

    this.renderer.render(this.scene, this.camera);
  }
}

new FrankMeislerGalleryApp();
