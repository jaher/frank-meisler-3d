/**
 * Catalog Loader & frank-meisler.com Wing / Room Taxonomy
 *
 * Maps every one of the 599 products in data/catalog.json into the exact
 * category structure of frank-meisler.com:
 *   JUDAICA: Jerusalem, Mezuzahs, Jewish Figures, Jewish Artifact, Candlesticks, Klezmers
 *   UNIVERSAL: Animals, Professions & Hobbies, Universal Sculptures, Jewellery
 *   NEW COLLECTIONS: Modern, Gulf, Meisler in Color
 *   SPECIAL PROJECTS: Special Commissions & Editions
 */

export const WINGS = [
  {
    id: 'judaica',
    label: 'JUDAICA',
    rooms: [
      { id: 'jerusalem', label: 'Jerusalem', subtitle: 'The Eternal City in Bronze, Silver & Gold' },
      { id: 'mezuzahs', label: 'Mezuzahs', subtitle: 'Architectural Doorpost Cases' },
      { id: 'jewish-figures', label: 'Jewish Figures', subtitle: 'Archetypes & Heritage' },
      { id: 'jewish-artifact', label: 'Jewish Artifact', subtitle: 'Ritual Vessels & Plaques' },
      { id: 'candlesticks', label: 'Candlesticks', subtitle: 'Shabbat & Hanukkah Lights' },
      { id: 'klezmers', label: 'Klezmers', subtitle: 'The Traveling Orchestra' },
    ],
  },
  {
    id: 'universal',
    label: 'UNIVERSAL',
    rooms: [
      { id: 'animals', label: 'Animals', subtitle: 'The Animal Kingdom in Metal' },
      { id: 'professions', label: 'Professions & Hobbies', subtitle: 'Human Pursuits & Character' },
      { id: 'universal-sculptures', label: 'Universal Sculptures', subtitle: 'Artists, Thinkers & Icons' },
      { id: 'jewellery', label: 'Jewellery', subtitle: 'Sculptural Miniatures to Wear' },
    ],
  },
  {
    id: 'new-collections',
    label: 'NEW COLLECTIONS',
    rooms: [
      { id: 'modern', label: 'Modern', subtitle: 'Meisler Modern, Frankie & Wall Art' },
      { id: 'gulf', label: 'Gulf', subtitle: 'The Gulf & Emirates Collection' },
      { id: 'color', label: 'Meisler in Color', subtitle: 'Polychrome Sculptural Editions' },
    ],
  },
  {
    id: 'special-projects',
    label: 'SPECIAL PROJECTS',
    rooms: [
      { id: 'special', label: 'Special Projects', subtitle: 'Monuments, City Spheres & Commissions' },
    ],
  },
];

export const ROOM_META_MAP = new Map();
for (const wing of WINGS) {
  for (const room of wing.rooms) {
    ROOM_META_MAP.set(room.id, { ...room, wingId: wing.id, wingLabel: wing.label });
  }
}

/**
 * Deterministic room assignment covering all 599 products with zero drops.
 */
export function classifyProductRoom(product) {
  const cats = (product.categories || []).map((c) => c.toLowerCase());
  const hasCat = (...needles) => cats.some((c) => needles.some((n) => c.includes(n)));
  const name = (product.name || '').toLowerCase();
  const sku = (product.sku || '').toUpperCase();
  const desc = (product.description || '').toLowerCase();

  // 1. Specific JUDAICA rooms
  if (hasCat('jerusalem', 'иерусалим')) return 'jerusalem';
  if (hasCat('mezuzah', 'мезуз')) return 'mezuzahs';
  if (hasCat('candlestick', 'подсвечник')) return 'candlesticks';
  if (hasCat('klezmer', 'клезмер')) return 'klezmers';
  if (hasCat('jewish artifact', 'артeфакт', 'артефакт')) return 'jewish-artifact';
  if (hasCat('jewish figures', 'еврейские фигуры')) return 'jewish-figures';

  // 2. Specific NEW COLLECTIONS rooms
  if (sku.startsWith('UAE') || name.includes('emirates') || name.includes('эмират') || name.includes('sheikh') || name.includes('шейх') || name.includes('gulf') || name.includes('burj') || name.includes('falcon')) {
    if (sku.startsWith('UAE') || name.includes('emirates') || name.includes('эмират') || name.includes('sheikh') || name.includes('шейх')) {
      return 'gulf';
    }
  }
  if (hasCat('meisler in color', 'в цвете')) return 'color';
  if (hasCat('meisler modern', 'майслер модерн', 'wall art', 'настенные', 'frankie')) return 'modern';

  // 3. Specific UNIVERSAL rooms
  if (hasCat('jewelry', 'украшения')) return 'jewellery';
  if (hasCat('professions', 'профессии')) return 'professions';
  if (hasCat('universal sculptures', 'универсальные скульптуры')) return 'universal-sculptures';
  if (hasCat('animals', 'животные')) return 'animals';

  // 4. Broad NEW COLLECTIONS / JUDAICA / UNIVERSAL fallbacks + uncategorized items
  if (hasCat('new collections', 'новые коллекции')) return 'modern';

  // Uncategorized / special items — classify by product nature
  if (name.includes('candlestick') || name.includes('menorah') || name.includes('менора') || name.includes('ханукальн') || name.includes('insert for')) {
    return 'candlesticks';
  }
  if (name.includes('kiddush') || name.includes('hamsa') || name.includes('хамса') || name.includes('klaf') || name.includes('свиток')) {
    return 'jewish-artifact';
  }
  if (name.includes('flautist') || name.includes('флейтист') || name.includes('philharmonic') || name.includes('филармони')) {
    return 'klezmers';
  }
  if (name.includes('chain') || name.includes('pendant')) {
    return 'jewellery';
  }
  if (name.includes('sphere') || name.includes('шар') || name.includes('colombus') || name.includes('колумб') || name.includes('ben gurion') || name.includes('бен-гурион') || name.includes('plaque') || name.includes('executive') || name.includes('fiddler') || name.includes('скрипач') || name.includes('ark') || name.includes('ковчег')) {
    return 'special';
  }
  if (hasCat('judaica', 'иудаика')) return 'jewish-artifact';
  if (hasCat('universal', 'универсальное')) return 'universal-sculptures';

  return 'special';
}

/**
 * Determine whether a sculpture is wall-mounted (flat relief / print / mezuzah) vs plinth-mounted.
 */
export function isWallMountedProduct(product) {
  const name = (product.name || '').toLowerCase();
  const cats = (product.categories || []).map((c) => c.toLowerCase());
  const d = product.dimensions_cm;
  if (cats.some((c) => c.includes('wall art') || c.includes('настенные'))) return true;
  if (name.includes('wall panel') || name.includes('принт') || name.includes('print')) return true;
  if (name.includes('иерусалимская стена')) return true;
  if (d && d.length <= 4.5 && d.height >= 20 && d.width >= 20) return true;
  return false;
}

export function formatPrice(priceUsd) {
  const n = Number(priceUsd);
  if (!Number.isFinite(n) || n <= 0) return 'Price Upon Request';
  return `$${n.toLocaleString('en-US')}`;
}

export function formatDims(d) {
  if (!d) return '—';
  const fmt = (v) => (Number.isInteger(v) ? String(v) : Number(v).toFixed(1));
  return `H ${fmt(d.height)} × W ${fmt(d.width)} × L ${fmt(d.length)} cm`;
}

const CYRILLIC_RE = /[\u0400-\u04FF]/;

const ENGLISH_FALLBACKS = {
  G160: {
    name: 'SMALL TEXTURED CANDLESTICKS',
    description:
      'These candlesticks are adorned with an intricate decorative foundry texture. Handmade. Official Frank Meisler Gallery exclusive certificate of authenticity. Metal alloys with gold-plated elements. Marble base.',
  },
  B250: {
    name: "LARGE NOAH'S ARK",
    description:
      "The biblical ark is sculpted as a Phoenician vessel with a dove-shaped prow, filled with pairs of animals and Noah. Opening doors reveal the interior of the ark and additional animals. Handmade. Limited Edition. Official Frank Meisler Gallery exclusive certificate of authenticity. Metal alloys with gold- and silver-plated elements. Marble base.",
  },
  B040: {
    name: 'LARGE LIONS HANUKKAH MENORAH',
    description:
      'The Large Lions Hanukkah Menorah is conceived as two proud lions facing one another while supporting the candelabrum, traditionally symbolizing the unity of the Jewish people. The black granite base bears the inscription "These lights are sacred." Handmade. Official Frank Meisler Gallery exclusive certificate of authenticity. Metal alloys with gold- and silver-plated elements. Marble base.',
  },
  B035: {
    name: 'LIONS MENORAH',
    description:
      'The Lions Hanukkah Menorah is conceived as two proud lions facing one another while supporting the candelabrum, traditionally symbolizing the unity of the Jewish people. The black granite base bears the inscription "These lights are sacred." Handmade. Official Frank Meisler Gallery exclusive certificate of authenticity. Metal alloys with gold- and silver-plated elements. Marble base.',
  },
};

function sanitizeLookalikeCyrillic(str) {
  return String(str || '')
    .replace(/\u0410/g, 'A')
    .replace(/\u0412/g, 'B')
    .replace(/\u0421/g, 'C')
    .replace(/\u0415/g, 'E')
    .replace(/\u041D/g, 'H')
    .replace(/\u041A/g, 'K')
    .replace(/\u041C/g, 'M')
    .replace(/\u041E/g, 'O')
    .replace(/\u0420/g, 'P')
    .replace(/\u0422/g, 'T')
    .replace(/\u0425/g, 'X')
    .replace(/\u0430/g, 'a')
    .replace(/\u0435/g, 'e')
    .replace(/\u043E/g, 'o')
    .replace(/\u0440/g, 'p')
    .replace(/\u0441/g, 'c')
    .replace(/\u0443/g, 'y')
    .replace(/\u0445/g, 'x');
}

function normalizeCatalogToEnglish(items) {
  const englishNameBySku = new Map();
  const englishDescBySku = new Map();

  for (const item of items) {
    const skuKey = sanitizeLookalikeCyrillic(item.sku || '').trim().toUpperCase();
    if (!skuKey) continue;
    if (item.name && !CYRILLIC_RE.test(item.name) && !englishNameBySku.has(skuKey)) {
      englishNameBySku.set(skuKey, item.name);
    }
    if (item.description) {
      const cleaned = sanitizeLookalikeCyrillic(item.description);
      if (!CYRILLIC_RE.test(cleaned) && !englishDescBySku.has(skuKey)) {
        englishDescBySku.set(skuKey, cleaned);
      }
    }
  }

  for (const item of items) {
    const skuKey = sanitizeLookalikeCyrillic(item.sku || '').trim().toUpperCase();
    const fb = ENGLISH_FALLBACKS[skuKey];
    item._originalName = item.name || '';
    item._displaySku = sanitizeLookalikeCyrillic(item.sku || '').trim();

    if (CYRILLIC_RE.test(item.name || '')) {
      item.name = englishNameBySku.get(skuKey) || fb?.name || sanitizeLookalikeCyrillic(item.name);
    }

    if (item.description && CYRILLIC_RE.test(item.description)) {
      const cleaned = sanitizeLookalikeCyrillic(item.description);
      if (!CYRILLIC_RE.test(cleaned)) {
        item.description = cleaned;
      } else {
        item.description = englishDescBySku.get(skuKey) || fb?.description || '';
      }
    }
  }
}

export async function loadCatalog(assetVersion) {
  const resp = await fetch(`data/catalog.json?v=${assetVersion}`);
  if (!resp.ok) throw new Error(`Failed to load data/catalog.json (${resp.status})`);
  const items = await resp.json();

  const byRoom = new Map();
  for (const roomId of ROOM_META_MAP.keys()) {
    byRoom.set(roomId, []);
  }

  for (const item of items) {
    const roomId = classifyProductRoom(item);
    item._roomId = roomId;
    item._wingId = ROOM_META_MAP.get(roomId)?.wingId || 'special-projects';
    item._isWall = isWallMountedProduct(item);
    item._isRussian = (item.url || '').includes('/ru/');
    byRoom.get(roomId).push(item);
  }

  // Convert all Russian-edition plinth plaques, titles, descriptions, and display SKUs to English
  // after room classification so all 599 products and 14 room placements remain invariant.
  normalizeCatalogToEnglish(items);

  // Curated ordering inside each room: English primary pieces first, then Russian editions,
  // sorted by sculptural presence (height * width descending so centerpieces shine!)
  for (const [roomId, list] of byRoom.entries()) {
    list.sort((a, b) => {
      if (a._isRussian !== b._isRussian) return a._isRussian ? 1 : -1;
      const areaA = (a.dimensions_cm?.height || 10) * (a.dimensions_cm?.width || 10);
      const areaB = (b.dimensions_cm?.height || 10) * (b.dimensions_cm?.width || 10);
      return areaB - areaA;
    });
  }

  return { items, byRoom };
}
