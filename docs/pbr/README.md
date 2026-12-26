# Gallery review, 26 December 2026

[Review decoded geometry and contact counts](mesh-contacts.md) for all 614 model files.

[Compare all 18 rooms and 307 products](../../screenshots/index.html) on the gallery web server. Select a room, then a SKU. Open either frame for full size. The first release compares `bf345d7` with `20261226-01`. Each room has two contact sheets. The 650 gallery frames include 36 entrance views. Their JSON manifests record byte counts and luminance variation in the original scene before labels were added.

## First repair batch

[Baseline findings](baseline-audit.md) · [Current findings](current-audit.md) · [Dimensions and placement](placement.md) · [Photographic references](reference-notes.md) · [Current photo measurements](reference-current.csv)

The room and product class tables flag 124 products before the repairs and 93 afterwards. The remaining automated failures include contradictory dimensions, unknown orientations and cases where only part of an assembly is measured. An unflagged model still needs independent visual review. The median absolute difference in foreground brightness from the official primary photos fell from 52 to 16 gray levels out of 255. This measurement depends on camera angle, segmentation and lighting. It cannot establish shape or material fidelity.

- Gallery and Model Stand use filtered studio HDR lighting, revised exposure and material calibration. The gallery adjusts sign visibility and picking, positions products using support footprints and frames pendants independently of chain length.
- C005A and C100A/B received black nickel and stone repairs. X200 and X210 received openwork and stone settings. The reverse of a piece with only a front photograph remains uncertain.
- D450 received a reconnected support. D304 received a hoof and lacquer repair. Fine underside detail remains open. A255 received a rejoined fishing line and A400 received an open net and connected hoop.
- G010 and G140 now size the metal piece independently of the candles. F080 and F100 use the case for measurement. F100 still has a width and mounting discrepancy.

## Verification

Chromium loaded both levels of all 307 models. Depth-tested plaque overlap dropped from 35 affected view and product pairs to zero per detail level in the tested views. The placement report lists camera limits. The 18 changed GLBs had zero glTF validator errors. Normal-mapped primitives without explicit tangents still produce generated tangent space warnings.

[Firefox frames](../../screenshots/20261226T0612Z-firefox) cover a local DGX Spark container run, including the entrance, C100A zoom and X210 Model Stand. Firefox loaded 307 products, showed 56 in Jewellery, applied and cleared the price filter, and matched all 18 changed model byte counts, the catalog and the HDR file. [Cycles renders](../../screenshots/20261226T0612Z-cycles) independently check 23 full resolution models with embedded materials. Cycles does not apply browser shader adjustments.

Official photos and side-by-side photo comparisons remain in a local cache. Only rendered gallery and model frames are published. Qwen and Glimmer review the photos alongside model renders and room views. DeepSeek reviews measurements and material parameters. Reviewers can misread units, materials and whether measurements are estimates. Their votes are leads for investigation. No SKU has received final sign-off in this batch.
