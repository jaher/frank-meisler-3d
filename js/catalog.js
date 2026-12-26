/**
 * Catalog Loader & frank-meisler.com Wing / Room Taxonomy (18 Curated Rooms across 5 Wings)
 *
 * Deduplicates the 599 raw bilingual (English + Russian) entries in data/catalog.json
 * down to strictly 1 canonical display per unique SKU (307 unique Frank Meisler sculptures,
 * 1-to-1 with the 307 Blender .glb models — zero duplicate models anywhere in the store):
 *   JUDAICA (6): Jerusalem, Mezuzahs, Jewish Figures, Jewish Artifact, Candlesticks, Klezmers
 *   ANIMALS (5): Big Cats & Safari, Horses/Bulls & Desert, Dogs/Cats & Primates, Birds & Winged, Marine/Frogs & Mythic
 *   UNIVERSAL (3): Professions & Hobbies, Universal Sculptures, Jewellery
 *   NEW COLLECTIONS (3): Modern, Gulf, Meisler in Color
 *   SPECIAL PROJECTS (1): Special Commissions & Editions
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
    id: 'animals',
    label: 'ANIMALS',
    rooms: [
      { id: 'animals-safari', label: 'Big Cats & Safari', subtitle: 'Lions, Tigers, Elephants, Rhinos & Savanna Wildlife' },
      { id: 'animals-equestrian', label: 'Horses, Bulls & Desert', subtitle: 'Stallions, Bulls, Camels, Rams & Pastoral Herd' },
      { id: 'animals-companions', label: 'Dogs, Cats & Primates', subtitle: 'Dogs, Cats, Rabbit & Wise Monkeys' },
      { id: 'animals-birds', label: 'Birds & Winged', subtitle: 'Owls, Eagles, Falcons, Swans & Butterflies' },
      { id: 'animals-marine', label: 'Marine, Frogs & Mythic', subtitle: 'Dolphins, Oysters, Crabs, Royal Frogs & Dragon' },
    ],
  },
  {
    id: 'universal',
    label: 'UNIVERSAL',
    rooms: [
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

const ROOM_ALIASES = {
  animals: 'animals-safari',
};

export function resolveRoomAlias(roomId) {
  if (!roomId) return null;
  const mapped = ROOM_ALIASES[roomId] || roomId;
  return ROOM_META_MAP.has(mapped) ? mapped : null;
}

// Explicit deterministic SKU taxonomy partitioning all 75 animal SKUs (150 displays) into 5 balanced topic rooms
const ANIMAL_TOPIC_BY_SKU = {
  // 1. Big Cats & Safari (17 unique SKUs / 34 displays)
  D330: 'animals-safari', D331: 'animals-safari', D521: 'animals-safari', D522: 'animals-safari',
  P050: 'animals-safari', P050A: 'animals-safari', P050B: 'animals-safari', P050C: 'animals-safari',
  D480: 'animals-safari', D490: 'animals-safari', B540: 'animals-safari',
  D200: 'animals-safari', D437: 'animals-safari', 'D437-1': 'animals-safari',
  D100: 'animals-safari', 'D100-W': 'animals-safari', D435: 'animals-safari',
  // 2. Horses, Bulls & Desert (14 unique SKUs / 28 displays)
  D310: 'animals-equestrian', D315: 'animals-equestrian', D320: 'animals-equestrian',
  D450: 'animals-equestrian', D510: 'animals-equestrian', D511: 'animals-equestrian',
  D302: 'animals-equestrian', D303: 'animals-equestrian', D305: 'animals-equestrian',
  D270: 'animals-equestrian', 'D270-1': 'animals-equestrian',
  D280: 'animals-equestrian', D290: 'animals-equestrian', 'D290-G': 'animals-equestrian',
  // 3. Dogs, Cats & Primates (18 unique SKUs / 36 displays)
  D160: 'animals-companions', D210: 'animals-companions', D220: 'animals-companions', D470: 'animals-companions',
  P060: 'animals-companions', P060A: 'animals-companions', P060B: 'animals-companions', P060C: 'animals-companions',
  D400: 'animals-companions', D460: 'animals-companions', P200: 'animals-companions', D150: 'animals-companions',
  D430: 'animals-companions', D431: 'animals-companions', D432: 'animals-companions',
  D433: 'animals-companions', D434: 'animals-companions', D436: 'animals-companions',
  // 4. Birds & Winged (14 unique SKUs / 28 displays)
  D070: 'animals-birds', D080: 'animals-birds', D090: 'animals-birds',
  D140: 'animals-birds', D340: 'animals-birds', D350: 'animals-birds', P190: 'animals-birds',
  D410: 'animals-birds', D420: 'animals-birds', P070: 'animals-birds', P720: 'animals-birds',
  P010: 'animals-birds', P710: 'animals-birds', P730: 'animals-birds',
  // 5. Marine, Frogs & Mythic (12 unique SKUs / 24 displays)
  D300: 'animals-marine', D301: 'animals-marine', N060: 'animals-marine', N070: 'animals-marine',
  P020: 'animals-marine', P025: 'animals-marine',
  N240: 'animals-marine', N250: 'animals-marine', P680: 'animals-marine', P700: 'animals-marine',
  D500: 'animals-marine', D530: 'animals-marine',
};

export function classifyAnimalSubroom(product) {
  const cleanSku = sanitizeLookalikeCyrillic(product.sku || '').trim().toUpperCase();
  if (ANIMAL_TOPIC_BY_SKU[cleanSku]) return ANIMAL_TOPIC_BY_SKU[cleanSku];
  const nm = (product.name || '').toLowerCase();
  if (/owl|eagle|falcon|pelican|ostrich|swan|dove|butterfly|fly|сова|орел|сокол|пеликан|страус|лебедь|голуб|бабочк|мух/.test(nm)) return 'animals-birds';
  if (/dolphin|crab|oyster|frog|scorpion|dragon|дельфин|краб|устриц|лягуш|скорпион|дракон/.test(nm)) return 'animals-marine';
  if (/horse|bull|camel|goat|ram|лошад|конь|бык|верблюд|козел|баран/.test(nm)) return 'animals-equestrian';
  if (/dog|poodle|bulldog|cat|rabbit|monkey|chimp|evil|motherhood|собак|пудель|бульдог|кот|кошк|кролик|обезьян|шимпанз/.test(nm)) return 'animals-companions';
  return 'animals-safari';
}

export const ROOM_META_MAP = new Map();
for (const wing of WINGS) {
  for (const room of wing.rooms) {
    ROOM_META_MAP.set(room.id, { ...room, wingId: wing.id, wingLabel: wing.label });
  }
}

/**
 * Deterministic room assignment covering all unique catalog products with zero drops.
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
  if (hasCat('animals', 'животные')) return classifyAnimalSubroom(product);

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
  if (/\bwall[- ]mounted composition\b/i.test(product.description || '')) return true;
  if (name.includes('wall panel') || name.includes('принт') || name.includes('print')) return true;
  if (name.includes('иерусалимская стена')) return true;
  if (d && d.length <= 4.5 && d.height >= 20 && d.width >= 20) return true;
  return false;
}

export function parsePriceUsd(priceUsd) {
  if (priceUsd === null || priceUsd === undefined || priceUsd === '') return null;
  const cleaned = typeof priceUsd === 'string' ? priceUsd.replace(/[,$\s]/g, '') : priceUsd;
  const n = Number(cleaned);
  return Number.isFinite(n) && n > 0 ? n : null;
}

export function isProductWithinMaxPrice(product, maxPrice) {
  if (maxPrice === null || maxPrice === undefined || !Number.isFinite(maxPrice)) return true;
  const p = product && product._priceNum !== undefined ? product._priceNum : parsePriceUsd(product?.price_usd);
  if (p === null) return false;
  return p <= maxPrice;
}

export function formatPrice(priceUsd) {
  const n = parsePriceUsd(priceUsd);
  if (n === null) return 'Price Upon Request';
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
  const rawItems = await resp.json();

  // Classify every raw entry first, then normalize Russian-only titles/descriptions to English
  // so no unique SKU loses its metadata when deduplicating bilingual EN+RU entries.
  for (const item of rawItems) {
    const roomId = classifyProductRoom(item);
    item._roomId = roomId;
    item._wingId = ROOM_META_MAP.get(roomId)?.wingId || 'special-projects';
    item._isWall = isWallMountedProduct(item);
    item._isRussian = (item.url || '').includes('/ru/');
    item._priceNum = parsePriceUsd(item.price_usd);
    item._canonicalSku = sanitizeLookalikeCyrillic(item.sku || '').trim().toUpperCase() || `ID:${item.id}`;
  }

  normalizeCatalogToEnglish(rawItems);

  // Strictly deduplicate: 1 model of each unique SKU across the entire store!
  // Prefer the canonical English listing (falling back to normalized Russian only for RU-only unique SKUs).
  const bySku = new Map();
  for (const item of rawItems) {
    const key = item._canonicalSku;
    if (!bySku.has(key)) bySku.set(key, []);
    bySku.get(key).push(item);
  }

  const items = [];
  const byRoom = new Map();
  for (const roomId of ROOM_META_MAP.keys()) {
    byRoom.set(roomId, []);
  }

  let maxCatalogPrice = 0;
  for (const group of bySku.values()) {
    group.sort((a, b) => {
      if (a._isRussian !== b._isRussian) return a._isRussian ? 1 : -1;
      const aPriced = a._priceNum !== null && a._priceNum > 0 ? 0 : 1;
      const bPriced = b._priceNum !== null && b._priceNum > 0 ? 0 : 1;
      if (aPriced !== bPriced) return aPriced - bPriced;
      const aImgs = Array.isArray(a.images) ? a.images.length : 0;
      const bImgs = Array.isArray(b.images) ? b.images.length : 0;
      if (aImgs !== bImgs) return bImgs - aImgs;
      return (a.id || 0) - (b.id || 0);
    });
    const best = group[0];
    if (best._priceNum !== null && best._priceNum > maxCatalogPrice) {
      maxCatalogPrice = best._priceNum;
    }
    items.push(best);
    byRoom.get(best._roomId).push(best);
  }

  // Curated ordering inside each room: sorted by sculptural presence (height * width descending)
  for (const list of byRoom.values()) {
    list.sort((a, b) => {
      const areaA = (a.dimensions_cm?.height || 10) * (a.dimensions_cm?.width || 10);
      const areaB = (b.dimensions_cm?.height || 10) * (b.dimensions_cm?.width || 10);
      return areaB - areaA;
    });
  }

  return {
    items,
    byRoom,
    maxCatalogPrice,
    rawCatalogCount: rawItems.length,
    duplicatesRemoved: rawItems.length - items.length,
  };
}
