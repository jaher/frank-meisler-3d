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

import { ROOM_META_MAP, formatPrice } from './catalog.js?v=20261226-06';
import {
  acquirePrefetchedImage,
  releaseMountedProductImage,
  prefetchProductImmediate,
} from './product-image-prefetch.js?v=20261226-06';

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
    this.artFrame = this.img?.parentElement || null;
    this._fallbackImg = this.img;
    this._activeCachedUrl = null;
    this.lastOpenMetrics = null;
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

  /** Restore the reusable fallback <img> slot so cached HTMLImageElement nodes return cleanly to RAM cache. */
  _detachCachedArtImage() {
    if (this._activeCachedUrl) {
      releaseMountedProductImage(this._activeCachedUrl);
      this._activeCachedUrl = null;
    }
    if (this.img && this.img !== this._fallbackImg && this.artFrame && this._fallbackImg) {
      const prev = this.img;
      prev.removeAttribute('id');
      this._fallbackImg.id = 'folio-img';
      this._fallbackImg.className = 'folio-art-img';
      if (prev.parentElement === this.artFrame) {
        this.artFrame.replaceChild(this._fallbackImg, prev);
      }
      this.img = this._fallbackImg;
    }
  }

  /**
   * Mount the product photograph into `.folio-art-frame`, swapping in the pre-decoded
   * HTMLImageElement directly when prefetched (zero network wait / decode stall even under no-store).
   */
  _mountArtImage(url, altText, product) {
    const t0 = performance.now();
    if (!url) {
      this._detachCachedArtImage();
      this.img.classList.add('hidden');
      this.img.removeAttribute('src');
      this.noImg.classList.remove('hidden');
      this.lastOpenMetrics = { sku: product?.sku || '', url: null, cacheHit: false, syncComplete: false, mountMs: 0 };
      return;
    }

    this.noImg.classList.add('hidden');
    const { img: cachedImg, hit } = acquirePrefetchedImage(url, product?._roomId);

    if (hit && cachedImg && this.artFrame) {
      if (this._activeCachedUrl && this._activeCachedUrl !== url) {
        releaseMountedProductImage(this._activeCachedUrl);
      }
      cachedImg.id = 'folio-img';
      cachedImg.className = 'folio-art-img';
      cachedImg.alt = altText || '';
      if (cachedImg !== this.img) {
        const prev = this.img;
        if (prev) prev.removeAttribute('id');
        if (prev && prev.parentElement === this.artFrame) {
          this.artFrame.replaceChild(cachedImg, prev);
        } else {
          this.artFrame.insertBefore(cachedImg, this.noImg || this.artFrame.firstChild);
        }
        this.img = cachedImg;
      }
      this._activeCachedUrl = url;
      this.lastOpenMetrics = {
        sku: product?.sku || '',
        url,
        cacheHit: true,
        syncComplete: Boolean(cachedImg.complete && cachedImg.naturalWidth > 0),
        mountMs: +(performance.now() - t0).toFixed(2),
      };
      return;
    }

    // Cache miss fallback: restore fallback <img> and fetch at high priority
    this._detachCachedArtImage();
    this.img.classList.remove('hidden');
    try { this.img.fetchPriority = 'high'; } catch { /* ignore */ }
    this.img.decoding = 'async';
    this.img.src = url;
    this.img.alt = altText || '';
    this.lastOpenMetrics = {
      sku: product?.sku || '',
      url,
      cacheHit: false,
      syncComplete: Boolean(this.img.complete && this.img.naturalWidth > 0),
      mountMs: +(performance.now() - t0).toFixed(2),
    };
  }

  /** Populate all folio fields for a product, using prefetched decoded photos when available. */
  renderProduct(product, { index = 0, total = 1, direction = 0 } = {}) {
    if (!product) return;
    // Immediately promote secondary views for the opened product in our bounded cache
    prefetchProductImmediate(product, { maxImages: 7 });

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

      // Mount prefetched product photograph & thumbnail gallery into left gold-framed art frame
      const imgs = product.images || [];
      this.thumbs.innerHTML = '';
      if (imgs.length > 0) {
        this._mountArtImage(imgs[0], product.name || '', product);

        if (imgs.length > 1) {
          imgs.slice(0, 7).forEach((url, idx) => {
            const thumb = document.createElement('img');
            thumb.src = url;
            thumb.alt = `${product.name} view ${idx + 1}`;
            if (idx >= 4) thumb.loading = 'lazy';
            thumb.decoding = 'async';
            thumb.className = `folio-thumb${idx === 0 ? ' active' : ''}`;
            thumb.addEventListener('click', () => {
              this._mountArtImage(url, product.name || '', product);
              this.thumbs.querySelectorAll('.folio-thumb').forEach((el) => el.classList.remove('active'));
              thumb.classList.add('active');
            });
            this.thumbs.appendChild(thumb);
          });
        }
      } else {
        this._mountArtImage(null, '', product);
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
    if (silent) {
      this._detachCachedArtImage();
      this.modal.classList.add('hidden');
    } else {
      this._closeTimer = setTimeout(() => {
        if (!this.isOpen) {
          this._detachCachedArtImage();
          this.modal.classList.add('hidden');
        }
      }, 320);
    }

    if (!silent) {
      this.onClose();
    }
  }
}
