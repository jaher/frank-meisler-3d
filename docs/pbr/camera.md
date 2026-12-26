# Gallery camera review, 26 December 2026

The [ten full-page comparisons](../../screenshots/20261226T0643Z-camera/) show the same models on `64aba20` and `20261226-02`. Each sheet pairs 390 × 844 portrait and 844 × 390 landscape views. The gallery controls are visible. The release keeps the catalog, geometry, textures and lighting unchanged.

## Framing and controls

The lens uses the projected vertices of the installed piece, including its mount. It fits both the instant and gliding endpoints after collisions with the furniture. It recalculates when the full model loads, the window changes size or the visitor leaves Model Stand. A narrow shelf or a minimum stand height no longer determines the vertical center of a miniature.

In a close-up, **Gallery** restores navigation, the price filter and the joystick. **Details** opens the product folio. **Model stand** opens the inspection view. The lens reserves space below these controls and aims to fill at least half of one screen axis. It prioritizes an unobstructed view when these goals conflict.

The first west plinth moved 12 cm away from the north drawer. The viewing angle changes when the plinth crosses the sightline to the drawer. This clears the feet of [B070](../../screenshots/20261226T0643Z-camera/20261226T064340Z-B070.jpg). The camera can also rise over an intervening sculpture during a glide. Lifted glides take at least one second. A gentler acceleration curve halves the peak speed for a given duration.

## Measurements

Chromium 156 on the NVIDIA GB10 loaded 307 products in 18 rooms at both detail levels. The placement test projects every visible mesh vertex from the settled camera. It also compares opaque depth renders with and without plaques, and checks that hidden plaques leave the picking list.

| Viewport | Direct and glide views | Clipped products | Plaque overlaps | Minimum gap below controls | Smallest projected span |
|---|---:|---:|---:|---:|---:|
| 1280 × 800 desktop | 1,228 | 0 | 0 | 8 px | 50% |
| 844 × 390 landscape | 1,228 | 0 | 0 | 8 px | 41.4% |
| 390 × 844 portrait | 1,228 | 0 | 0 | 8 px | 50% |

The desktop depth target is 640 × 400. Mobile depth targets use the viewport size. The span is the greater of occupied width divided by viewport width and occupied height divided by viewport height. Only CK02 and C005 in the instant landscape pose fall below 50%. The shared lens keeps their glide poses clear of the controls. The separate walking tests cover the planned viewpoints, the 54° walking lens, room entrances and two elevated positions.

As a negative control, the portrait projection test on the previous camera rejected six Modern products including WA-001 and WA-002. The full-page check also exposed a separate UI problem. On the earlier landscape layout the 161 px header covered the upper part of the artwork even when WebGL framed it correctly. The new layout clears [WA-001](../../screenshots/20261226T0643Z-camera/20261226T064259Z-WA-001.jpg) by about 14 px and [B470](../../screenshots/20261226T0643Z-camera/20261226T064331Z-B470.jpg) by about 16 px in the captured landscape glides.

A separate mobile check compared the isolated product silhouette against the complete room. It found no other product or sign blocking the subject. At most one pixel per view differed along the point where a base meets the shelf. Rays through those pixel centers found either the sculpture in front or only the shelf at the edge. A separate spin check sampled eight Jerusalem globes at 10° intervals, using the narrowest sampled lens for each piece. Both mobile orientations kept all eight within the frame.

## Independent checks

- The inventory reviewer challenged the compact controls, the printed panel, the lion and the near pass in Universal Sculptures. The reference reviewer checked SP-COLUM and B470 in both orientations and caught a rapid approach to a foreground sculpture in the first motion test. The follow-up review found a continuous pass over that sculpture. Frame repetition remained visible under heavy GPU load.
- Live Chromium checks rotated ten focused products to portrait and back. They exercised the three focus buttons, rotation in Model Stand, restoration of the joystick, the price reset, the room menu shortcut and the open archway from Jewellery to Modern and back. The motion checks covered the WA-001 and B470 walk-ins, including the change to full detail. Rotation resets the lens immediately to match the new screen shape.
- Firefox 162 in the local container checked the loader, gallery entrance, price filter, C100A zoom and X210 Model Stand. All 614 GLB response sizes matched the checkout, totaling 318,475,308 bytes. The catalog and HDR sizes also matched.

## Limits

These measurements apply to the tested views. An object can begin outside the screen during a walk-in. Foreground furniture, moving the camera manually, other aspect ratios and reflections can change visibility. A reflection of G160 approaches the cups in landscape. B470’s outstretched arm still blends with the background at some angles. Some plaques extend beyond the frame. These tests leave material fidelity, catalog dimensions and photo matching to separate reviews.

## Reproduce the placement checks

Install Chromium, Node.js and the dependencies listed in [the placement report](placement.md). Run each command once with `--navigation` as shown and once without that option to include the walking views.

```sh
node scripts/audit_placement.cjs --check --navigation > desktop.json
node scripts/audit_placement.cjs --check --navigation --landscape > landscape.json
node scripts/audit_placement.cjs --check --navigation --portrait > portrait.json
```
