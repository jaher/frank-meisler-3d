/**
 * Frank Meisler 3D Fine Art Gallery — Main Interactive Application
 *
 * - First-person museum walkthrough (WASD / Arrows + pointer-lock mouse look +
 *   drag-to-look + mobile virtual joystick + solid wall & plinth collisions)
 * - Starts at the gallery entrance looking down the main hall
 * - Room-jump quick-travel menu + clickable adjoining-room doorways
 * - Click any product to walk right up to it and open its detail window
 * - All 599 products from data/catalog.json across all 14 rooms & 4 wings
 */

import * as THREE from 'three';
import { buildGalleryEnvironment } from './shaders.js?v=20261208-03';
import {
  WINGS,
  ROOM_META_MAP,
  loadCatalog,
  formatPrice,
  formatDims,
} from './catalog.js?v=20261208-03';
import { buildGalleryRoom } from './gallery.js?v=20261208-03';
import { buildSculptureForProduct } from './models/index.js?v=20261208-03';
import { FirstPersonWalkthrough } from './walkthrough.js?v=20261208-03';

export const ASSET_VERSION = '20261208-03';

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

    this.roomJumpBtn = document.getElementById('btn-room-jump');
    this.roomJumpMenu = document.getElementById('room-jump-menu');
    this.pointerLockBtn = document.getElementById('btn-pointer-lock');
    this.fpReticle = document.getElementById('fp-reticle');
    this.reticleLabel = document.getElementById('reticle-label');
    this.joystickBase = document.getElementById('joystick-base');
    this.joystickKnob = document.getElementById('joystick-knob');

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
    this.walkthrough = null;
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
    this.centerNdc = new THREE.Vector2(0, 0);
    this.pointerDownPos = { x: 0, y: 0 };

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

      this.setProgress(75, `Opening the ${initialMeta.label} Gallery…`, `${this.catalog.byRoom.get(initialRoom).length} pieces at true scale`);
      this.loadRoom(initialRoom);
      this.renderNavigation();
      this.renderRoomJumpMenu();

      this.bindEvents();
      this.bindMobileJoystick();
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

    this.camera = new THREE.PerspectiveCamera(54, window.innerWidth / window.innerHeight, 0.04, 75);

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
        if (this.selectedEntry && !this.detailPanel.classList.contains('hidden')) {
          this.closeDetail(false);
        }
      },
    });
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
        this.loadRoom(wing.rooms[0].id);
        this.renderNavigation();
        this.renderRoomJumpMenu();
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
        this.loadRoom(room.id);
        this.renderNavigation();
        this.renderRoomJumpMenu();
      });
      this.roomPills.appendChild(pill);
    }
  }

  renderRoomJumpMenu() {
    this.roomJumpMenu.innerHTML = '';
    for (const wing of WINGS) {
      const hdr = document.createElement('div');
      hdr.className = 'jump-wing-label';
      hdr.textContent = wing.label;
      this.roomJumpMenu.appendChild(hdr);

      for (const room of wing.rooms) {
        const count = this.catalog.byRoom.get(room.id)?.length || 0;
        const item = document.createElement('button');
        item.type = 'button';
        item.role = 'menuitem';
        item.className = `jump-room-item${room.id === this.activeRoomId ? ' active' : ''}`;
        item.dataset.room = room.id;
        item.innerHTML = `<span>${room.label}</span><span class="jump-room-count">${count}</span>`;
        item.addEventListener('click', () => {
          this.closeRoomJumpMenu();
          this.loadRoom(room.id);
          this.renderNavigation();
          this.renderRoomJumpMenu();
        });
        this.roomJumpMenu.appendChild(item);
      }
    }
  }

  toggleRoomJumpMenu() {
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

  loadRoom(roomId) {
    const roomMeta = ROOM_META_MAP.get(roomId);
    if (!roomMeta) return;

    this.closeDetail(false);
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

    // Spawn visitor at the room entrance looking down the main hall!
    this.walkthrough.setRoom(this.currentRoom);

    this.footerWing.textContent = roomMeta.wingLabel;
    this.footerRoom.textContent = roomMeta.label.toUpperCase();
    this.roomCounter.textContent = `${products.length} PIECES IN ROOM · ${this.catalog.items.length} TOTAL CATALOG`;
    this.drawerSubtitle.textContent = `${this.catalog.items.length} pieces across ${ORDERED_ROOM_IDS.length} rooms`;
  }

  /**
   * Clicking a product smoothly walks the visitor up to frame the piece,
   * then opens its product window upon arrival.
   */
  selectEntry(entry, { instant = false } = {}) {
    if (!entry) return;
    if (this.walkthrough.isPointerLocked) {
      this.walkthrough.exitPointerLock();
    }
    if (!this.selectedEntry) {
      this.walkthrough.saveCurrentView();
    }
    this.selectedEntry = entry;
    this.hideTooltip();

    if (instant) {
      this.walkthrough.teleportTo(entry.focusPos, entry.focusTarget);
      this.openDetail(entry.product);
      return;
    }

    const dist = this.walkthrough.pos.distanceTo(entry.focusPos);
    const duration = Math.max(0.45, Math.min(1.05, 0.42 + dist * 0.11));
    this.walkthrough.walkTo(entry.focusPos, entry.focusTarget, duration, () => {
      if (this.selectedEntry === entry) {
        this.openDetail(entry.product);
      }
    });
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

  closeDetail(restoreView = false) {
    this.selectedEntry = null;
    this.detailPanel.classList.add('hidden');
    this.detailPanel.setAttribute('aria-hidden', 'true');
    if (restoreView && this.walkthrough) {
      this.walkthrough.restoreSavedView(0.55);
    }
  }

  stepDetail(delta) {
    if (!this.currentRoom || !this.currentRoom.interactables.length) return;
    const list = this.currentRoom.interactables;
    const idx = this.selectedEntry ? list.indexOf(this.selectedEntry) : -1;
    const nextIdx = (idx + delta + list.length) % list.length;
    this.selectEntry(list[nextIdx]);
  }

  openCatalogDrawer() {
    this.closeRoomJumpMenu();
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
    this.walkthrough.enabled = true;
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
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });

    // Close Room-Jump menu on outside click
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
      if (this.walkthrough.isPointerLocked) return;
      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      const hit = this.pickTarget(this.pointerNdc);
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
      if (this.walkthrough.isPointerLocked) {
        // Click while pointer-locked inspects whatever is centered under the reticle!
        const hit = this.pickTarget(this.centerNdc);
        if (hit && hit.type === 'sculpture') {
          this.selectEntry(hit.entry);
        } else if (hit && hit.type === 'door') {
          this.loadRoom(hit.roomMeta.id);
          this.renderNavigation();
          this.renderRoomJumpMenu();
        }
        return;
      }

      const dx = e.clientX - this.pointerDownPos.x;
      const dy = e.clientY - this.pointerDownPos.y;
      if (Math.hypot(dx, dy) > 6) return; // drag-look, not a click

      const rect = this.canvas.getBoundingClientRect();
      this.pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      const hit = this.pickTarget(this.pointerNdc);
      if (hit && hit.type === 'sculpture') {
        this.selectEntry(hit.entry);
      } else if (hit && hit.type === 'door') {
        this.loadRoom(hit.roomMeta.id);
        this.renderNavigation();
        this.renderRoomJumpMenu();
      }
    });

    this.roomJumpBtn.addEventListener('click', () => this.toggleRoomJumpMenu());

    this.pointerLockBtn.addEventListener('click', () => {
      if (this.walkthrough.isPointerLocked) this.walkthrough.exitPointerLock();
      else {
        this.closeDetail(false);
        this.closeCatalogDrawer();
        this.closeRoomJumpMenu();
        this.walkthrough.requestPointerLock();
      }
    });

    document.getElementById('btn-reset-view').addEventListener('click', () => {
      this.closeDetail(false);
      if (this.currentRoom) {
        this.walkthrough.walkTo(this.currentRoom.entranceSpawn.pos, this.currentRoom.entranceSpawn.target, 0.8);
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

    document.getElementById('detail-close').addEventListener('click', () => this.closeDetail(false));
    document.getElementById('detail-prev').addEventListener('click', () => this.stepDetail(-1));
    document.getElementById('detail-next').addEventListener('click', () => this.stepDetail(1));

    window.addEventListener('keydown', (e) => {
      if (document.activeElement === this.catalogSearch) {
        if (e.key === 'Escape') this.closeCatalogDrawer();
        return;
      }
      if (e.key === 'Escape') {
        this.closeDetail(false);
        this.closeCatalogDrawer();
        this.closeRoomJumpMenu();
      } else if (e.key === '/' || e.key === 'k') {
        e.preventDefault();
        this.openCatalogDrawer();
      } else if (e.key === 'j' || e.key === 'J') {
        this.toggleRoomJumpMenu();
      } else if (e.key === 'r' || e.key === 'R') {
        this.closeDetail(false);
        if (this.currentRoom) {
          this.walkthrough.walkTo(this.currentRoom.entranceSpawn.pos, this.currentRoom.entranceSpawn.target, 0.8);
        }
      }
    });
  }

  pickTarget(ndc) {
    if (!this.currentRoom) return null;
    this.raycaster.setFromCamera(ndc, this.camera);
    const meshes = this.currentRoom.interactables.map((e) => e.hitMesh);
    if (this.currentRoom.doorPortalMesh) meshes.push(this.currentRoom.doorPortalMesh);
    const hits = this.raycaster.intersectObjects(meshes, false);
    if (!hits.length) return null;
    const obj = hits[0].object;
    if (obj.userData.interactable) return { type: 'sculpture', entry: obj.userData.interactable };
    if (obj.userData.doorTargetRoom) return { type: 'door', roomMeta: obj.userData.doorTargetRoom };
    return null;
  }

  animate() {
    requestAnimationFrame(() => this.animate());
    const dt = Math.min(this.clock.getDelta(), 0.05);
    const elapsed = this.clock.getElapsedTime();

    this.walkthrough.update(dt);

    // Update center-reticle target label when pointer-locked
    if (this.walkthrough.isPointerLocked && this.currentRoom) {
      const hit = this.pickTarget(this.centerNdc);
      if (hit && hit.type === 'sculpture') {
        this.hoveredEntry = hit.entry;
        this.reticleLabel.textContent = `${hit.entry.product.name} · CLICK TO INSPECT`;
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
