/**
 * Illuminated Fine Art Product Folio (modeled on hanukkah-3d's Book of the Maccabees folio)
 *
 * Centered luxury black-and-gold open monograph spread:
 * - Dimmed blurred backdrop + smooth scale-in obsidian-and-gold folio binding
 * - Left page: product photograph in a double gold-framed museum art frame (+ thumbnails)
 * - Center: open-book spine gutter
 * - Right page: category badge + catalog number, Oranienbaum serif title, ✦ ornament divider,
 *   price, exact dimensions in cm & inches, description, and gold "View on frank-meisler.com" CTA
 * - Esc, ✕, or backdrop click closes cleanly and returns to the room
 */

import { ROOM_META_MAP, formatPrice } from './catalog.js?v=20261210-46';

export function formatDimsCmAndInches(d) {
  if (!d) return { cm: '—', inches: '' };
  const fCm = (v) => (Number.isInteger(v) ? String(v) : Number(v).toFixed(1));
  const fIn = (v) => (Number(v) / 2.54).toFixed(1).replace(/\.0$/, '');
  return {
    cm: `H ${fCm(d.height)} × W ${fCm(d.width)} × L ${fCm(d.length)} cm`,
    inches: `${fIn(d.height)}″ × ${fIn(d.width)}″ × ${fIn(d.length)}″`,
  };
}

export class ProductFolioModal {
  constructor({ onClose, onStep } = {}) {
    this.onClose = onClose || (() => {});
    this.onStep = onStep || (() => {});

    this.modal = document.getElementById('product-folio-modal');
    this.folio = document.getElementById('product-folio');
    this.spread = document.getElementById('folio-spread');
    this.pageRight = document.getElementById('folio-page-right');

    this.brandRoom = document.getElementById('folio-brand-room');
    this.pieceCounter = document.getElementById('folio-piece-counter');
    this.img = document.getElementById('folio-img');
    this.noImg = document.getElementById('folio-no-img');
    this.thumbs = document.getElementById('folio-thumbs');

    this.categoryBadge = document.getElementById('folio-category');
    this.skuEl = document.getElementById('folio-sku');
    this.nameEl = document.getElementById('folio-name');
    this.priceEl = document.getElementById('folio-price');
    this.stockEl = document.getElementById('folio-stock');
    this.dimsEl = document.getElementById('folio-dims');
    this.dimsInEl = document.getElementById('folio-dims-in');
    this.dimsSourceEl = document.getElementById('folio-dims-source');
    this.descEl = document.getElementById('folio-desc');
    this.buyLink = document.getElementById('folio-buy-link');

    this.btnClose = document.getElementById('folio-close');
    this.btnPrev = document.getElementById('folio-prev');
    this.btnNext = document.getElementById('folio-next');
    this.footerNote = document.getElementById('folio-footer-note');

    this.isOpen = false;
    this._closeTimer = null;
    this._swapTimer = null;

    this._bindEvents();
  }

  _bindEvents() {
    this.btnClose?.addEventListener('click', () => this.close());
    this.btnPrev?.addEventListener('click', () => this.onStep(-1));
    this.btnNext?.addEventListener('click', () => this.onStep(1));

    // Clicking the dimmed backdrop outside the folio closes it cleanly
    this.modal?.addEventListener('click', (e) => {
      if (e.target === this.modal) {
        this.close();
      }
    });
  }

  /** Populate all folio fields for a product (lazy-loading photos only on open). */
  renderProduct(product, { index = 0, total = 1, direction = 0 } = {}) {
    if (!product) return;

    const applyContent = () => {
      const meta = ROOM_META_MAP.get(product._roomId);
      const wingLabel = meta ? meta.wingLabel : 'GALLERY';
      const roomLabel = meta ? meta.label : '';

      this.brandRoom.textContent = roomLabel ? `${wingLabel} · ${roomLabel.toUpperCase()}` : wingLabel;
      this.pieceCounter.textContent = `Folio ${index + 1} of ${total}`;
      this.categoryBadge.textContent = roomLabel ? `${wingLabel} · ${roomLabel}` : wingLabel;
      const displaySku = product._displaySku || product.sku;
      this.skuEl.textContent = displaySku ? `Catalog # ${displaySku}` : `ID # ${product.id}`;
      this.nameEl.textContent = product.name || '';
      this.priceEl.textContent = formatPrice(product.price_usd);
      this.stockEl.textContent = product.in_stock ? 'Available' : 'Upon Inquiry';

      const { cm, inches } = formatDimsCmAndInches(product.dimensions_cm);
      this.dimsEl.textContent = cm;
      this.dimsInEl.textContent = `(${inches})`;
      this.dimsSourceEl.textContent =
        product.dimensions_source === 'page'
          ? 'Verified from frank-meisler.com'
          : 'Estimated from gallery photograph';

      this.descEl.textContent =
        product.description ||
        'Handmade Frank Meisler fine art metal sculpture crafted in Old Jaffa, Israel. Accompanied by an official Frank Meisler Gallery certificate of authenticity.';

      this.buyLink.href = product.url || 'https://frank-meisler.com/';
      if (this.footerNote) {
        this.footerNote.textContent = product.dimensions_raw
          ? product.dimensions_raw
          : `${cm} (${inches})`;
      }

      // Lazy-load product photograph & thumbnail gallery into left gold-framed art frame
      const imgs = product.images || [];
      this.thumbs.innerHTML = '';
      if (imgs.length > 0) {
        this.img.classList.remove('hidden');
        this.noImg.classList.add('hidden');
        this.img.src = imgs[0];
        this.img.alt = product.name || '';

        if (imgs.length > 1) {
          imgs.slice(0, 7).forEach((url, idx) => {
            const thumb = document.createElement('img');
            thumb.src = url;
            thumb.alt = `${product.name} view ${idx + 1}`;
            thumb.loading = 'lazy';
            thumb.decoding = 'async';
            thumb.className = `folio-thumb${idx === 0 ? ' active' : ''}`;
            thumb.addEventListener('click', () => {
              this.img.src = url;
              this.thumbs.querySelectorAll('.folio-thumb').forEach((el) => el.classList.remove('active'));
              thumb.classList.add('active');
            });
            this.thumbs.appendChild(thumb);
          });
        }
      } else {
        this.img.classList.add('hidden');
        this.img.removeAttribute('src');
        this.noImg.classList.remove('hidden');
      }

      if (this.spread) this.spread.scrollTop = 0;
    };

    // Inner-content-only page transition when stepping Next/Prev while folio is already open
    if (this.isOpen && direction !== 0) {
      clearTimeout(this._swapTimer);
      const cls = direction > 0 ? 'content-swapping-next' : 'content-swapping-prev';
      this.img.classList.add('content-swapping');
      this.pageRight.classList.add(cls);
      this._swapTimer = setTimeout(() => {
        applyContent();
        this.img.classList.remove('content-swapping');
        this.pageRight.classList.remove(cls);
      }, 140);
    } else {
      applyContent();
    }
  }

  open(product, meta = {}) {
    clearTimeout(this._closeTimer);
    this.renderProduct(product, meta);

    this.modal.classList.remove('hidden');
    this.modal.setAttribute('aria-hidden', 'false');
    // Force reflow so the smooth scale-in + backdrop fade transition plays cleanly
    void this.modal.offsetWidth;
    this.modal.classList.add('open');
    this.isOpen = true;
  }

  close(silent = false) {
    if (!this.isOpen && this.modal.classList.contains('hidden')) return;
    this.isOpen = false;
    this.modal.classList.remove('open');
    this.modal.setAttribute('aria-hidden', 'true');

    clearTimeout(this._closeTimer);
    this._closeTimer = setTimeout(() => {
      if (!this.isOpen) {
        this.modal.classList.add('hidden');
      }
    }, 320);

    if (!silent) {
      this.onClose();
    }
  }
}
