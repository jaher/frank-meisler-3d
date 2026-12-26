# Current product inventory and PBR audit

596 catalogue rows resolve to 307 unique products in 18 rooms. All 614 GLBs loaded in Chromium. 289 duplicate listings are retained as row IDs in the [inventory](current-inventory.csv). The mission specified 599 rows. The local catalogue differs by 3.

**93 FAIL · 214 UNVERIFIED · 0 visual passes awarded by this audit.** FAIL means at least one measurement requires investigation. UNVERIFIED still requires independent review against official photos, gallery screenshots, scale, lighting and sign visibility. Automated checks cannot establish fidelity.

## Findings

- The catalogue lists page dimensions for 275 products. 32 use estimates.
- The largest measured dimension ratios are UAE-2 4.52×, G160 3.79×, D300 3.78×, B370 3.20×, A150 2.93×.
- Flags can overlap. size discrepancy (93).
- 950 material uses at full resolution. 920 with albedo, 801 with metalness, 801 with roughness, 805 with normal, 251 with occlusion maps.
- Registered height maps without a height assignment on any material are C005, C100, X210, X200, DA100-BL.
- Local file sizes are 282,209,968 bytes for LOD0, 36,265,340 bytes for LOD1, 19,415,508 bytes for registered height maps.

## Room and product class

A, M, R, N and O count material uses with albedo, metalness, roughness, normal and occlusion maps respectively at LOD0. Subtract each from Uses for the missing count. A scalar can be appropriate for a uniform surface. POM counts products using a height texture. A class fails if any member fails.

| Room | Class | SKUs | Uses | A | M | R | N | O | POM | Failed SKUs | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| jerusalem | Relief | 1 | 4 | 4 | 3 | 3 | 3 | 1 | 1 | 1 | FAIL |
| jerusalem | Sculpture | 4 | 18 | 18 | 16 | 16 | 16 | 4 | 4 | 2 | FAIL |
| jerusalem | Sphere | 6 | 24 | 24 | 19 | 19 | 19 | 6 | 6 | 0 | UNVERIFIED |
| jerusalem | Wall art | 2 | 3 | 3 | 3 | 3 | 3 | 1 | 2 | 1 | FAIL |
| mezuzahs | Mezuzah | 16 | 17 | 17 | 17 | 17 | 17 | 15 | 16 | 12 | FAIL |
| mezuzahs | Scroll | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | UNVERIFIED |
| jewish-figures | Bronze edition | 4 | 12 | 12 | 12 | 12 | 12 | 4 | 4 | 2 | FAIL |
| jewish-figures | Miniature | 1 | 3 | 3 | 2 | 2 | 2 | 1 | 1 | 0 | UNVERIFIED |
| jewish-figures | Relief | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | UNVERIFIED |
| jewish-figures | Sculpture | 16 | 50 | 50 | 42 | 42 | 42 | 16 | 16 | 5 | FAIL |
| jewish-artifact | Miniature | 1 | 3 | 3 | 3 | 3 | 3 | 1 | 1 | 1 | FAIL |
| jewish-artifact | Relief | 2 | 6 | 6 | 4 | 4 | 4 | 2 | 2 | 1 | FAIL |
| jewish-artifact | Sculpture | 16 | 49 | 49 | 41 | 41 | 41 | 16 | 16 | 6 | FAIL |
| candlesticks | Candlestick | 8 | 31 | 26 | 25 | 25 | 25 | 7 | 8 | 1 | FAIL |
| candlesticks | Menorah | 4 | 13 | 12 | 12 | 12 | 11 | 3 | 4 | 0 | UNVERIFIED |
| klezmers | Bronze edition | 1 | 3 | 3 | 2 | 2 | 2 | 1 | 1 | 1 | FAIL |
| klezmers | Sculpture | 22 | 64 | 63 | 49 | 49 | 50 | 22 | 22 | 9 | FAIL |
| animals-safari | Bronze edition | 3 | 7 | 7 | 5 | 5 | 5 | 3 | 3 | 1 | FAIL |
| animals-safari | Colour finish | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | FAIL |
| animals-safari | Miniature | 4 | 12 | 12 | 8 | 8 | 8 | 4 | 4 | 0 | UNVERIFIED |
| animals-safari | Sculpture | 9 | 24 | 24 | 18 | 18 | 18 | 9 | 9 | 4 | FAIL |
| animals-equestrian | Bronze edition | 2 | 6 | 6 | 5 | 5 | 5 | 2 | 2 | 0 | UNVERIFIED |
| animals-equestrian | Sculpture | 12 | 27 | 27 | 22 | 22 | 22 | 12 | 12 | 0 | UNVERIFIED |
| animals-companions | Miniature | 4 | 12 | 12 | 8 | 8 | 8 | 4 | 4 | 1 | FAIL |
| animals-companions | Sculpture | 14 | 38 | 38 | 28 | 28 | 28 | 14 | 14 | 4 | FAIL |
| animals-birds | Miniature | 5 | 22 | 20 | 15 | 15 | 16 | 4 | 5 | 1 | FAIL |
| animals-birds | Sculpture | 8 | 25 | 24 | 18 | 18 | 20 | 8 | 8 | 4 | FAIL |
| animals-birds | Wall art | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | UNVERIFIED |
| animals-marine | Bronze edition | 2 | 3 | 3 | 3 | 3 | 3 | 2 | 2 | 0 | UNVERIFIED |
| animals-marine | Miniature | 3 | 10 | 10 | 7 | 7 | 7 | 3 | 3 | 1 | FAIL |
| animals-marine | Sculpture | 7 | 18 | 18 | 15 | 15 | 15 | 7 | 7 | 4 | FAIL |
| professions | Sculpture | 23 | 71 | 71 | 55 | 55 | 55 | 23 | 23 | 9 | FAIL |
| universal-sculptures | Bronze edition | 1 | 3 | 3 | 2 | 2 | 2 | 1 | 1 | 1 | FAIL |
| universal-sculptures | Miniature | 1 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 0 | UNVERIFIED |
| universal-sculptures | Relief | 2 | 4 | 4 | 4 | 4 | 4 | 2 | 2 | 1 | FAIL |
| universal-sculptures | Sculpture | 19 | 56 | 56 | 49 | 49 | 50 | 18 | 19 | 8 | FAIL |
| universal-sculptures | Sphere | 3 | 16 | 11 | 11 | 11 | 11 | 3 | 3 | 0 | UNVERIFIED |
| jewellery | Chain | 2 | 2 | 2 | 2 | 2 | 2 | 0 | 2 | 0 | UNVERIFIED |
| jewellery | Key holder | 24 | 109 | 107 | 107 | 107 | 107 | 3 | 24 | 4 | FAIL |
| jewellery | Matte black | 3 | 9 | 8 | 8 | 8 | 8 | 0 | 3 | 0 | UNVERIFIED |
| jewellery | Pendant | 25 | 111 | 105 | 105 | 105 | 105 | 3 | 23 | 1 | FAIL |
| jewellery | Zodiac gem | 2 | 7 | 5 | 5 | 5 | 5 | 5 | 0 | 0 | UNVERIFIED |
| modern | Colour finish | 3 | 4 | 4 | 4 | 4 | 4 | 2 | 2 | 1 | FAIL |
| modern | Concrete | 3 | 7 | 7 | 7 | 7 | 7 | 3 | 3 | 1 | FAIL |
| modern | Sculpture | 1 | 4 | 4 | 4 | 4 | 4 | 1 | 1 | 0 | UNVERIFIED |
| modern | Wall art | 4 | 9 | 8 | 8 | 8 | 8 | 0 | 2 | 1 | FAIL |
| gulf | Sculpture | 1 | 5 | 5 | 4 | 4 | 4 | 1 | 1 | 1 | FAIL |
| gulf | Sphere | 1 | 4 | 4 | 3 | 3 | 3 | 1 | 1 | 0 | UNVERIFIED |
| color | Colour finish | 5 | 7 | 7 | 6 | 6 | 6 | 5 | 5 | 1 | FAIL |
| special | Bronze edition | 1 | 3 | 3 | 3 | 3 | 3 | 1 | 1 | 0 | UNVERIFIED |
| special | Sculpture | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | FAIL |
| special | Sphere | 1 | 8 | 5 | 5 | 5 | 5 | 1 | 1 | 0 | UNVERIFIED |

## Reading the measurements

- Full and low dimensions include the entire display. The product columns record dimensions excluding display accessories. Exclusions include optional chains, external jump rings on flat pendants, wax and wicks on G010 and G140, and the F080 and F100 mounts. Size ratios use these measurements when available, otherwise the loader’s actual size at LOD0. All columns use width, height and depth in centimetres.
- [Material audit](current-material-audit.csv) lists every primitive in both tiers. Class labels group material names and product descriptions for triage. They do not certify the physical substance. A dash in AMRNO means an absent runtime map. Explicit factors list GLB properties before loading. Runtime factors include glTF defaults and loader adjustments.
- Chromium used the production catalogue, distant room loader and full review loader. Bounds are measured from decoded vertices after fitting, before any gallery placement. Foot coordinates are the lower 5% bounds centre. A support shift above 0.5 cm in either tier or a bottom more than 0.1 cm from zero triggers investigation. Body and wall offsets are advisory.
- Size ratio is the largest axis ratio in either direction, using the better of the two horizontal orientations. Ratios above 1.25× trigger review. Verify chain length, object orientation and the original listing before changing geometry. Estimates and draped chains are excluded.
- Each material uses 4,096 deterministic surface-area samples on Draco-decoded triangles. Texture statistics use nearest WebP texels at transformed UVs. RGB is median encoded colour, M and R are the 5th, 50th and 95th percentiles including runtime factors. Normal variation combines the two tangent components after normal scale. These statistics exclude illumination, mipmapping, alpha tests, vertex colours and shader effects.
- Non-PBR shaders, missing normals or required UVs, uniform metalness and roughness both at 1, or median gem metalness above 0.2 trigger review. These thresholds are screening choices. The environment multiplier is the material property before rendering.
- Tiny faces have area at most 1e-14 square metres. Manifold3D tests each material primitive after trimesh merges shared vertices. Open seams between material regions and decals are expected. These topology diagnostics alone do not fail a displayed product.

## Reproduce

```sh
python -m pip install playwright Pillow numpy DracoPy trimesh manifold3d
npm install --prefix /tmp/pbr-audit three@0.170.0
python scripts/audit_pbr.py --three /tmp/pbr-audit/node_modules/three --label current
```

Use Chromium on PATH or install it with Playwright. The audit serves the repository on loopback and uses the local three.js package for the CDN imports. Use `--json /tmp/inventory.json` to retain all raw measurements for independent review.
