# Black nickel on C005A

The [Frank Meisler product photograph](https://frank-meisler.com/product/taurus-pendant-pin-matt-black/) is the comparison target. The image generated on 26 December was a homogeneous finish sample. It supplied no product outlines, fittings or hidden views. Both trials failed review. The public gallery keeps its existing models and textures.

## Source record

Higgsfield selected nano_banana_3 for one square 1024 × 1024 PNG. No reference photos were submitted. The source SHA-256 is `be363810de1c5acdf92c58a1bbebd987795a1c6566315d78d1bc00d9db0c5408`. The measured median sRGB values were 64, 59 and 52.

### Prompt

> Photographic PBR material scan. Single seamless repeatable square of satin black nickel plated sterling silver from cast jewellery. Entire frame is a 12 mm square of metal. True orthographic macro, perpendicular, perfectly flat uniform cross polarized light. Dark warm charcoal nearly neutral, subdued brownish black nickel, diffuse median sRGB 64 60 54. Restrained fine random microgranularity of a matte, slightly burnished lost wax silver casting, subtle isolated dark shallow micropores 0.04 mm, very faint hairline polishing marks, extremely low contrast, clean uniform across frame. Raw homogeneous unlit surface colour for texture mapping. Exclude edges, highlights, reflections, shadows, vignette, raised motifs, relief, cracks, rust, deliberate patination patterns, letters, objects or background.

## Method and results

The trial mapped a nominal 12 mm square to the existing 39.16 × 50 mm casting UV extent, resampled at each detail level before deriving slopes. A difference of Gaussian filters removed broad illumination. The resulting small variations modulated colour, roughness and tangent-space normals on the casting. Relief height was estimated from local luminance and limited to ±0.003 mm. The stone, geometric cavity shadows and dimensions remained fixed. This study does not measure the physical height or reflectance of the original.

| Iteration | Finish | Full GLB bytes | Reduced GLB bytes | Full mean ΔE76 | Reduced mean ΔE76 |
| --- | --- | ---: | ---: | ---: | ---: |
| 82 | Control | 6,659,228 | 2,621,312 | 5.77 | 5.72 |
| 83 | Full grain | 8,743,324 | 2,917,316 | 5.88 | 5.79 |
| 84 | Reduced grain | 7,762,240 | 2,770,332 | 5.78 | 5.72 |

The first trial increased visible grain. Reducing the signal brought the error close to the control while increasing file size. Neither trial resolved the mismatch in the stone reflection and fine engraving. These values compare matched front views under one studio light setup. They cannot establish the finish at other angles.

## Release checks

Run `python3 scripts/test_release_guards.py` and `python3 scripts/verify_imports.py` before publishing. The Pages job also runs these checks before uploading the site. The repository ignores local comparison folders and motion clips. The checks reject indexed files in those folders and common video formats anywhere in the checkout.

For a complete network check, run `python3 scripts/check_firefox.py /tmp/meisler-check --all-models --url https://jaher.github.io/frank-meisler-3d/` on a WebGL-capable Firefox host with Playwright. The command checks the version, loader, filter, product zoom and review stand, saves three screenshots, then records status, byte count and SHA-256 for both model trees, the lighting map and catalog in `downloads.json`. Use HTTPS or localhost for browser hashing.

## Black stone and plaster follow-up

These are texture experiments only. The comparison targets remain the original C005A photograph and the official Jaffa interior photographs. No images were uploaded. Higgsfield selected nano_banana_3 for each text prompt. The generated PNGs and product comparisons stay in the local study archive. None of these experimental maps is used by the public viewer.

| Source | PNG size | Median sRGB | SHA-256 |
| --- | --- | --- | --- |
| Cabochon | 1024² | 27, 28, 28 | `1d79f26a378038f4448857f19f6bf3f4d2bf7117ae3ea5a8bd7745f95634081f` |
| Plaster | 2048² | 220, 210, 194 | `dc7ca38612f19c12c07568aaead3246ef6dd336aeb6a2cd51e74dad141e5e44e` |
| Limewash | 1024² | 227, 221, 209 | `8199ecff0c6fa6cf2a96de46719b4a243d2c3af3bc21d88ff8cd58faf1ee1051` |

### Cabochon prompt

> Photographic PBR texture sample of the material inside a black jeweller's cabochon, magnified 6 mm field of view. A square seamless orthographic scan of only the fully opaque near-black stone surface, completely filling frame. Tight extremely fine subdued black and very dark charcoal mineral cloudy flecks, a neutral cool black, almost uniform sRGB 19 19 19. Clean extremely smooth cut stone, restrained subtle unevenness under magnification. Even cross-polarized neutral indirect laboratory illumination with all reflections removed, albedo only. Exclude edges, white veins or lines, glitter, large flecks, visible facets, scratches, cast shadows, light gradients, highlights, lens blur, embossing, lettering, framing, objects, silhouettes, background.

The original face UVs turn back across the crown. The trial maps the front across 6 mm with the opposite projection hidden inside the seat. It reduces the sample to 320 or 160 pixels and removes the mean tone using the median. The stone is dielectric. Its fine variation affects albedo while roughness remains uniform across the polished surface. No height was inferred from the mineral colour.

| Iteration | Change | Full and reduced bytes | Full and reduced mean ΔE76 |
| --- | --- | --- | --- |
| 85 | Stone colour and roughness 0.214 | 7,838,036 / 2,788,224 | 5.79 / 5.73 |
| 86 | Calibrate five nickel regions and darken stone, roughness 0.188 | 7,824,900 / 2,785,652 | 5.70 / 5.63 |
| 87 | Change light cards and camera flag only | 7,824,900 / 2,785,652 | 5.64 / 5.58 |
| 88 | Subdivide stone and smooth metal seat | 7,832,520 / 2,793,256 | 5.64 / 5.58 |

The darker stone and the revised studio reduced average colour error. The highlight was still misplaced. The finer mesh made no measurable difference to the rounded mean error. The single available product view leaves the reverse unverified.

### Plaster prompt

> Seamless repeatable photographic PBR texture scan, square orthographic cross-polarized diffuse capture perpendicular to an old hand-plastered interior wall. A single full-bleed 1.6 metre square patch of chalky cream white limestone limewash on hand-troweled plaster in a restored Old Jaffa vaulted gallery. Subtle very low contrast warm ivory variations, sRGB 217 207 188 average under neutral lighting. Smooth worn mineral finish with sparse pinprick pores, skim coat, tiny irregular shallow ridges from the trowel, hints of much older layers softened under several coats of mineral wash. Even uniform ambient lighting to all four edges. Unlit albedo only. Exclude fixtures, objects, architecture outlines, text, hard edges, bricks, dramatic relief, chipped areas, concrete cracks, stains, grime, heavy plaster swirls, directional shadows, light cones, glare, borders, vignetting, and gradients.

### Limewash prompt

> Seamless repeatable square diffuse albedo scan of one 1.6 meter patch of aged warm white lime plaster, like a hand whitewashed ancient stone gallery in Old Jaffa. Asymmetrical mineral patches and shallow unevenly pitted cloudy texture, here and there traces of a trowel ridge under limewash. Smooth creamy off-white raised areas, warmer pale grey beige recesses. Mostly very gentle variation across 10 to 35 cm areas, scarce small 3 mm air pits in clusters. Chalky diffuse surface. Perfect orthographic view under neutral unshadowed uniform flat light, no edges, no gradients, no vignette, no cracks, no visible brickwork, no damage, no mildew, no chipped paint, no objects or lettering. No brush swirls, no repeated patterns, no dramatic contrast.

For the wall studies, each sample covers an assumed 1.6 m square. Opposite edges were matched before estimating surface height from two spatial bands of luminance. The height derivative sets tangent-space normals. Local depressions modulate ambient occlusion. The packed map stores occlusion, roughness and zero metallic in R, G and B. These are inferred material parameters.

At 2048² the three plaster maps totalled 17,524,078 bytes. A filtered 1024² variant totalled 4,480,554 bytes. The previous maps required 913,946 bytes. Trial 38 applied different normal strengths on the walls and vaults. Trial 39 switched to the limewash sample. Both independent reviewers rejected the finish in the equestrian and Klezmers rooms. The relief was too coarse around the pools of light, and the overall colour still diverged from the shop photo.

## Corner reflection check

The [entrance](../../screenshots/20261226T1152Z-mirror/klezmers-entrance-comparison.jpg) and [mirror close-up](../../screenshots/20261226T1152Z-mirror/klezmers-mirror-comparison.jpg) compare the previous environment reflection with the room capture using unmodified release models. The fixture shape and mount follow the first store interior photo. Its dimensions are estimated. The reflection uses a 512-pixel cube face per direction. It refreshes on room and filter changes, with the full view retained on eligible desktops while the filter is active. The reflected viewpoint follows the camera across the dome. Moving products can differ from their position at capture time.

Each new capture requires six scene renders. On the test machine the first Firefox capture including shader setup took 2.4 seconds in the pilot and 5.6 seconds under concurrent load. Later captures cost a median of 78 ms in the four-room Firefox pilot. This is a measured loading cost. A static camera hold and the number of captures during movement are checked separately.

With the gallery served locally, run the commands below from the repository root. Keep their output outside the publishable tree. The first command saves a 33-frame motion sequence per room. The second tests error recovery, transmission and filtering on the Klezmers mirror.

```sh
python3 scripts/check_corner_mirror.py /tmp/mirror-motion --url http://127.0.0.1:8000/ --motion
python3 scripts/check_corner_mirror.py /tmp/mirror-filter --url http://127.0.0.1:8000/ --firefox --rooms klezmers --exercise
```
