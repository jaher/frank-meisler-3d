# Gallery detail transitions

The 307 [individual comparisons and pixel measurements](results.csv) cover both detail levels on release `1acd86ac7159181ced23130c479922dd2402b5f9` in Chromium on NVIDIA GB10. Each JPEG shows the low endpoint, the frame closest to a half blend, and the held high endpoint. Each room link opens its overview. The browser rendered 1440 × 900 pixels at a 960 × 600 viewport. Comparison panels show the entire field of view at 960 × 600. The full-resolution plates and lossless sequences remain in the local motion archive. The gallery files and models are unchanged in the next version except for cache keys.

The capture used the gallery focus target, its collision adjustment, the actual low-detail room cache and a fully loaded model. The test swapped meshes synchronously to exercise the production blend at a fixed pose. It sampled 5,526 original PNG frames (12,052,111,971 bytes). JPEG comparisons are for inspection. Measurements use every decoded source PNG.

For each colour channel at each pixel, the test interpolates the two endpoints using the weight recorded by the gallery. Across all rooms the largest absolute deviation was 1.117 levels out of 255. The largest excursion beyond either endpoint was 1 level and the final repeated frame changed by at most 1 level. These are fixed-camera checks. An adjacent frame can still change substantially, especially at a bright metal highlight. Camera motion, streaming speed, photo fidelity and the accuracy of the meshes require separate review.

| Room | Products | Largest adjacent step | Largest blend error |
| --- | ---: | ---: | ---: |
| [animals-birds](animals-birds/overview.jpg) | 14 | 23 | 1.095 |
| [animals-companions](animals-companions/overview.jpg) | 18 | 25 | 1.106 |
| [animals-equestrian](animals-equestrian/overview.jpg) | 14 | 24 | 1.109 |
| [animals-marine](animals-marine/overview.jpg) | 12 | 25 | 1.109 |
| [animals-safari](animals-safari/overview.jpg) | 17 | 25 | 1.106 |
| [candlesticks](candlesticks/overview.jpg) | 12 | 23 | 1.106 |
| [color](color/overview.jpg) | 5 | 24 | 1.083 |
| [gulf](gulf/overview.jpg) | 2 | 24 | 1.099 |
| [jerusalem](jerusalem/overview.jpg) | 13 | 22 | 1.109 |
| [jewellery](jewellery/overview.jpg) | 56 | 25 | 1.117 |
| [jewish-artifact](jewish-artifact/overview.jpg) | 19 | 23 | 1.106 |
| [jewish-figures](jewish-figures/overview.jpg) | 22 | 24 | 1.106 |
| [klezmers](klezmers/overview.jpg) | 23 | 24 | 1.117 |
| [mezuzahs](mezuzahs/overview.jpg) | 17 | 25 | 1.109 |
| [modern](modern/overview.jpg) | 11 | 24 | 1.109 |
| [professions](professions/overview.jpg) | 23 | 24 | 1.109 |
| [special](special/overview.jpg) | 3 | 23 | 1.109 |
| [universal-sculptures](universal-sculptures/overview.jpg) | 26 | 25 | 1.109 |

## Repeat the check

Use Python 3.11 or newer with Pillow, NumPy, Playwright and Chromium. Serve the checkout locally and pass a fresh output folder. A room without the SKU filter records every product. The optional Three.js directory is a local installation of 0.170.0. The Firefox option requires the Playwright Firefox browser and hardware WebGL support.

```sh
python scripts/test_detail_transition.py
python scripts/check_detail_transition.py animals-safari screenshots/motion/safari-check --sku B540 --url http://127.0.0.1:8765/
python scripts/check_detail_transition.py jewellery screenshots/motion/taurus-check --firefox --sku C005A --url http://127.0.0.1:8765/
```

The capture rejects a skipped, reversed or incomplete blend, blank image, unchanged endpoints, over one level of overshoot or held change, and interpolation errors above two levels. It checks the curve and the maximum phase increment of 0.067 independently. The original capture logged the previous dormant phase in the first low frame. Replay used zero there after verifying the blend was inactive and its displayed weight was zero. The committed capture explicitly records zero for this endpoint. The tolerances allow for the separate colour conversion and quantization of the final presentation frame. The 18-room run used a development capture harness and an independent replay of its PNGs with the committed measurement routine. The updated browser harness uses canonical codes so that the Cyrillic initial in the leopard product resolves to B540.

## Remaining visual defects

Independent visual review of the P050 sequence found temporary doubling at the paw tips, signature, bevel and tail near the midpoint. D450 keeps the selected horse in frame, but the price plaque is clipped at the lower edge. The transition test does not classify text clipping as a blend error. A separate projection check identified 84 desktop products with a partially visible label face at a settled direct or glide position in each detail level. That count includes boundary intersections of the label rectangle whether or not the text itself touches the boundary. The room placement test found no sign covering the products at the tested views.

Neither model has an exact-match verdict. The still comparisons and the numerical checks document the current release and include rejected views. The private trials, supplier photographs and video footage are excluded.
