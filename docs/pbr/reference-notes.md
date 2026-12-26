# Photographic reference review

## Catalog reconciliation on 26 December 2026

The [local catalog](../../data/catalog.json) has 596 bilingual rows. The app selects 307 distinct display products in 18 rooms. The 599-row snapshot in `b8e3f1b` preceded removal of three products with no reference photo in `74aeea6`.

The [official WooCommerce Store API](https://frank-meisler.com/wp-json/wc/store/v1/products) returned 600 distinct IDs in six pages. Every local ID was present. These four additional rows account for the difference.

| ID | SKU | Reason for exclusion |
|---:|---|---|
| 177112 | Z | Dedication plaque, no images |
| 172224 | G1 | Glass insert set, no images |
| 4483 | B495-2 | Executive lady duplicate listing, no images |
| 165712 | TEST SKU | Test listing, excluded from production review |

The local catalog supplied 1,061 image slots across the 307 products, representing 1,045 distinct URLs. The only changed image lists were both language versions of [B320](https://frank-meisler.com/product/vladimir-vysotsky/). The live listing added [view 4](https://frank-meisler.com/wp-content/uploads/2020/01/D3-3.jpg), [view 5](https://frank-meisler.com/wp-content/uploads/2020/01/D1-4.jpg) and [view 6](https://frank-meisler.com/wp-content/uploads/2020/01/D2-3.jpg). The local review cache includes all 1,048 distinct URLs. All 307 primary files have different SHA-256 digests. Some secondary images show related pieces, other finishes, historical context or alternate editions. A reviewer must identify the variant before using an image as a modeling reference.

The [gallery terms](https://frank-meisler.com/legal-policy-and-general-conditions-of-use-2/) identify the rights holder. Originals and composites containing reference photographs stay outside this repository. The four local store references inform the room review. `ref1.jpg` shows spotlit white plaster, warm spill and dark bases. `ref2.jpg` shows cooler window reflections, a stone arch and lit metalwork. The remaining two images show the exterior alley and climbers. Enhanced maps and generated previews do not establish product identity.

## Baseline evidence

The [per-product CSV](reference-baseline.csv) links each display SKU and page ID to its primary image URL, digest, dimensions in pixels and comparison metrics. Each row was rendered with the full-resolution model, gallery material calibration, inspection lights, HDR environment and postprocessing from `bf345d7` (asset version `20261219-01`). The local triptychs show the primary photo, a front view and a 65° oblique view. The camera fits the model to the same screen area in both views. These isolated captures do not test sign placement or absolute scale. See the [placement checks](placement.md) for those measurements.

In 295 of 307 comparisons, the median foreground gray value in the front view exceeded the photo. The median difference across SKUs was +52 on an 8-bit scale. The table lists the baseline screening observations, including issues addressed later in the repair scripts. Every room still requires independent verification. No score in this table constitutes a pass.

| Room | SKUs | Catalog views | Estimated sizes | Median gray change | Examples to challenge |
|---|---:|---:|---:|---:|---|
| animals-birds | 14 | 60 | 1 | +54.5 | D080 spread and feather silhouette, P010 foreshortened wing detail, D420 dark patina. |
| animals-companions | 18 | 37 | 1 | +50.5 | D220 face and collar, D460 dark fur and green stone, D431–433 finger definition. |
| animals-equestrian | 14 | 57 | 1 | +46 | D450 broken post, D270 flattened eyes, D510 segmentation and engraved mane. |
| animals-marine | 12 | 35 | 0 | +41.5 | D500 bronze-to-gold balance and leg spacing, N070 claws, P025 oyster rim. |
| animals-safari | 17 | 76 | 0 | +43 | D100-W loss of white detail, P050A/B loss of dark finish, D437 and D437-1 horn color. |
| candlesticks | 12 | 35 | 5 | +59 | G160 apparent proportions, G150 side profile, G090 peach base, B035 dark plate. |
| color | 5 | 26 | 0 | +39 | D333 white mane, D304 foreleg, A060-R saturated red instrument and mount. |
| gulf | 2 | 15 | 0 | +52 | UAE-1 base and rotating shell, UAE-2 facial contrast and thin supports. |
| jerusalem | 13 | 65 | 0 | +47 | K200-2 bronze relief and black granite, K020 roofline, M03A/B trophy engraving. |
| jewellery | 56 | 92 | 4 | +54.5 | X200/X210 cutouts, gem settings and materials, C100A/B black finish, C/CK chain visibility. |
| jewish-artifact | 19 | 59 | 5 | +47 | E140 Hebrew panel, G040 cup depth, B400 door relief and central figure. |
| jewish-figures | 22 | 67 | 3 | +55 | A100 tracks and figures, B450 seat details, A035 robes, B410 faces. |
| klezmers | 23 | 53 | 3 | +62 | S03A slide and coat contrast, S07A violin placement, S15A drum inscription. |
| mezuzahs | 17 | 58 | 1 | +49 | F100-SILVER hinge and text contrast, F080-S filigree, Q parchment finish. |
| modern | 11 | 49 | 0 | +53 | DA150-W eyes, MM-007 cropped reference and plinth, WA-001 and WA-002 print contrast. |
| professions | 23 | 112 | 2 | +60 | A400 detached board and fused metal net, A255 displaced line, A280 pose and ski poles. |
| special | 3 | 7 | 2 | +38 | B100 dark patina and chair, B250 openings and figure relief, SP-KS lettering. |
| universal-sculptures | 26 | 158 | 4 | +54.5 | SP-COLUM suspension, A220 umbrella handle, C230 cover color, B320 additional views. |

### Reading the metrics

- `front_iou` and `side_iou` are silhouette intersection over union against the primary photo. The larger is `best_iou`. Each mask is centered and fitted uniformly into 240 × 240 pixels. Pose, foreshortening, shadows and cropping affect the result. Treat large `border_fraction` values as evidence of a full-bleed image or uncertain background segmentation.
- `gray` is the median of foreground pixels after averaging the three encoded RGB channels. `spread` spans the 10th through 90th percentiles. `near_white` measures the fraction with every channel at least 245. These values include differences in studio lighting and exposure.
- All 32 product pages marked estimated were checked. None supplied a complete set of three dimensions. The chain listings specify 58 cm length only. A100 gives width and length, and A380 gives height. The scroll offers multiple sizes. The estimates remain unresolved.

## Targeted geometry work

- [X200](https://frank-meisler.com/product/zodiac-gem-collection/) and [X210](https://frank-meisler.com/product/zodiac-gem-triple/) represent the Aries/ruby and Scorpio/sapphire primary variants. The reconstruction traces their distinct openwork, pierced suspension, pointer and settings. Each has 12 flush rim stones and three pointer stones with dielectric metalness zero. The triple-layer version adds a gold-colored plate and distinct silver reverse. Absolute height remains estimated, and the single-angle traces cannot establish every rear detail.
- [A400](https://frank-meisler.com/product/in-the-net-basketball-players/) showed a detached frame and a solid-looking basket. The repair uses the rear photo for the frame and target proportions and the side photo for the rim, bracket, ball and open lattice. The scanned figures retain pre-existing open seams below their feet.
- [A255](https://frank-meisler.com/product/fisherman-2/) showed a fish floating separately when viewed obliquely. The repair seats the wire on the rod tip and retains the scanned fish. The single official image constrains the visible silhouette. Its depth was aligned from the measured rod tip.

## Reproduction

Run from the checkout root with Node 22, Chromium, DejaVu fonts and Python with Playwright, Pillow, NumPy, OpenCV and requests. Rendering needs a local copy of Three.js 0.170.0. The default private cache is `/tmp/meisler-refs`. The optional `--reconcile` flag checks currently published IDs and appends new views of known products to the local cache. The script records a manifest and a reconciliation report there. Server contents may change.

```sh
npm install --prefix /tmp/meisler three@0.170.0
python scripts/cache_references.py --fetch --all-views --reconcile
python scripts/compare_references.py current --three /tmp/meisler/node_modules/three
python scripts/measure_references.py /tmp/meisler-refs/current /tmp/current-references.csv
```

Append `--vulkan` to the render command when Chromium has a working Vulkan driver. Use `--sku X200 X210` for a partial render. The CSV measurement command expects the full set. To reproduce the baseline, run these scripts against the app and model files from `bf345d7`.

The two repair scripts require NumPy, DracoPy, trimesh, Shapely 2.1 or later, Pillow and OpenCV. The professions repair uses existing P730 plating maps from the same checkout. Use a clean original directory and separate output. The zodiac script can also rebuild from the updated GLBs using their already calibrated maps.

```sh
git worktree add --detach /tmp/meisler-original bf345d7
python blender/rooms/jewellery/refine_zodiac.py --source /tmp/meisler-original --output /tmp/meisler-rebuilt
python scripts/repair_professions.py --source /tmp/meisler-original --output /tmp/meisler-rebuilt
```
