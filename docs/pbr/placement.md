# Placement and scale

[Per-SKU measurements](placement.csv) compare the gallery at `bf345d7` with version `20261226-01`. All 307 products loaded from both model directories in Chromium with Three.js r170. The placement tests cover 18 rooms. They do not certify materials, topology, photo fidelity or true scale.

## Measured placement

A depth-tested ID render at 640 × 400 with plaques is compared to an identical view with plaques hidden. Count a failure for each product–plaque pair where any previously visible product pixel becomes covered. Views include each room's entrance, two mezzanine poses, and all focus positions using both the 54° walking lens and the app's zoom setting. That gives 668 views per LOD. These are independent room tests with opaque fixtures. Mirrors, transparent glass, views through adjacent rooms, mobile aspect ratios and arbitrary walking paths remain outside this check.

| Room | Products | Baseline LOD0 occlusions | LOD0 occlusions | LOD1 occlusions | Baseline centers >5 mm off | Current centers >5 mm off | Horizontal size alerts |
|---|---:|---:|---:|---:|---:|---:|---:|
| jerusalem | 13 | 2 | 0 | 0 | 0 | 0 | 7 |
| mezuzahs | 17 | 0 | 0 | 0 | 8 | 0 | 17 |
| jewish-figures | 22 | 4 | 0 | 0 | 1 | 0 | 16 |
| jewish-artifact | 19 | 5 | 0 | 0 | 0 | 0 | 16 |
| candlesticks | 12 | 0 | 0 | 0 | 0 | 0 | 10 |
| klezmers | 23 | 1 | 0 | 0 | 1 | 0 | 18 |
| animals-safari | 17 | 6 | 0 | 0 | 3 | 0 | 14 |
| animals-equestrian | 14 | 4 | 0 | 0 | 5 | 0 | 9 |
| animals-companions | 18 | 1 | 0 | 0 | 1 | 0 | 14 |
| animals-birds | 14 | 4 | 0 | 0 | 3 | 0 | 9 |
| animals-marine | 12 | 0 | 0 | 0 | 1 | 0 | 9 |
| professions | 23 | 6 | 0 | 0 | 0 | 0 | 22 |
| universal-sculptures | 26 | 1 | 0 | 0 | 2 | 0 | 22 |
| jewellery | 56 | 0 | 0 | 0 | 0 | 0 | 48 |
| modern | 11 | 1 | 0 | 0 | 4 | 0 | 6 |
| gulf | 2 | 0 | 0 | 0 | 0 | 0 | 1 |
| color | 5 | 0 | 0 | 0 | 3 | 0 | 3 |
| special | 3 | 0 | 0 | 0 | 1 | 0 | 3 |

Across the baseline, plaques covered parts of 14 products in 35 LOD0 view–product pairs and 35 LOD1 pairs. For example, S04A lost all 742 visible pixels at the S14A walking pose. Current counts are 0 and 0. Where conservative projected bounds intersect, the gallery suppresses the whole plaque and its pick targets. This can temporarily hide extra plaques, including A015 and P720 in the zoom test.

A second run with collision handling enabled uses direct navigation and the endpoint of the camera glide. The 307 focus targets are visible at both endpoints in both LODs, with a minimum of 724 product pixels. No signs cover a product in this run. Every target plaque is enabled, though a plaque can be outside the viewport at close range. The last four CSV columns record the LOD0 navigation results.

The 300 freestanding pieces use the bounding center of vertices within the lowest 5% of model height. The seven wall pieces use the horizontal center of the mounted object. The XL Owl (D350) is a wall-mounted composition per its catalog description. Its bracket now aligns with the wall. The worst measured offsets are 0.01 mm at LOD0 and 3.31 mm at LOD1. Both LODs use one full-resolution pivot to avoid visible jumps. The lower slice approximates the physical footprint and can include overhangs.

## Scale remains open

Catalog measurements include 32 estimated products and 23 SKUs with differing English and Russian dimensions. Where the loader separates the article from chains, candle tapers or a stone mount, the size checks use the article alone. The complete display height is recorded separately. C521-1 and C522-1-1 are draped chains, so their displayed bounds cannot verify the 58 cm unwound length. G160 measures 6.33 cm high against 24 cm listed. Its product photograph shows a low horizontal pair of cups. The discrepancy needs source confirmation.

The Toledo case (F080) measures 12.56 cm on a 16 cm stone mount. The Shalom case (F100) measures 14.3 cm above its backplate, with an open width of 9.619 cm compared with 9.595 cm for the matching silver case. Both open-door scans exceed the listed 4 cm width. The alternate closed photos show a different pose. F130 includes a granite mount, with conflicting listed heights of 25 and 15.5 cm. G010 and G140 now measure 20 cm up to the drip pans and around 29.3 cm including the candles.

The horizontal size alert marks 244 LOD0 products where either horizontal dimension differs by over 10% even after matching the longest model axis to the longest listed one. Height alerts start above 3%. Pose, a rotated base or accessories can affect these comparisons. Stretching a model to match those bounds can distort the reference silhouette. Treat these alerts as a review queue.

As a second check, the audit rotates each full-resolution model's horizontal convex hull in half-degree steps and records the smallest maximum relative error in its width and depth. This test excludes estimated dimensions and products measured separately from accessories. Of 247 comparable products, 132 still differ by over 10% at the best sampled angle. The largest discrepancies are A150, F100-Silver, F130, D070, B360, C023.

## Reproduce on the current checkout

Install Chromium, Python with DracoPy and Node.js. The bundled test serves files via Playwright request interception and loads Three.js from the temporary npm directory.

```sh
npm install --prefix /tmp/placement playwright-core three@0.170.0
python scripts/audit_base_centering.py --check
NODE_PATH=/tmp/placement/node_modules node scripts/audit_placement.cjs --check > /tmp/placement.json
NODE_PATH=/tmp/placement/node_modules node scripts/audit_placement.cjs --check --navigation > /tmp/navigation.json
```

Regenerate offsets with `python scripts/audit_base_centering.py` after geometry changes. The browser check fails on missing models, gaps from the support above 0.1 mm, support offsets above 0.1 mm at LOD0 or 5 mm at LOD1, plaque contact or occlusion, and empty focus renders. It also checks separate article heights for F080, F100, G010 and G140 within 3% of their listed heights. Remaining dimensions are reported separately.
