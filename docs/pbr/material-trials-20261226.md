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

## Polished silver trial for S02A

The [official saxophonist photo](https://frank-meisler.com/product/orch-saxophonist/) shows polished silver beside the warmer instrument and vest. This private trial isolated the silver with the existing metal, brightness and chroma masks. A text-only Higgsfield request produced one 1024² PNG using nano_banana_3. The source hash is `63a7fb784e9c51228b09eb2ef6f21d0024fc4f99d4c531457b88719457e3e7d2` and its median sRGB values are 192, 187 and 179.

> Photographic PBR texture scan of a single continuous 100 mm square of polished silver plating over cast sculpture metal, orthographic perpendicular unlit diffuse albedo. Bright slightly warm silver grey, a few scattered shallow pinprick casting pores, extremely fine non-directional burnishing scuffs and little irregular minute soft grey tarnish. Large quiet uniform areas. Lost wax casting cleaned and hand finished to a lustrous polish. Restrained granular variation only visible up close. Neutral sRGB 197 194 187 under cross polarized even studio lights. Seamless repeat to all four edges. No dramatic shading, no large scratch or mottled clouds, no deep pits, no visible reflections, light bands, shadows, highlights, bevels, seams, rivets, silhouettes, lettering, jewellery, sculpture or objects.

The sample spans an assumed 100 mm. Positions, normals and tangents came from the decoded GLB. A triplanar projection blended the three grain fields by the fourth power of each normal component. A high-pass signal changed the albedo and roughness. The normal map uses central differences of an estimated height field bounded to ±0.0024 mm, projected onto the tangent and bitangent. Those values are trial settings only. The source photo cannot establish the metal's microscopic height profile.

| Iteration | Finish | Full and reduced bytes | Full and reduced mean ΔE76 |
| --- | --- | --- | --- |
| 47 | Control | 2,670,048 / 1,051,232 | 11.59 / 11.51 |
| 48 | Silver grain | 2,836,564 / 1,057,556 | 11.58 / 11.51 |
| 49 | Control finish with revised lapel and cuff | 2,670,172 / 1,051,172 | 11.48 / 11.39 |

The added grain cost 166,516 bytes in the full asset. At reduced detail the rounded mean colour error was unchanged. Both reviewers rejected the result. The garment and face remain in rework.

## Firefox reflection diagnostics

The [entrances](../../screenshots/20261226T1214Z-review/overview-entrances.jpg) and [corner mirrors](../../screenshots/20261226T1214Z-review/overview-mirrors.jpg) come from an uninterrupted Firefox replay of version 05 at commit `75956ad`. The [frame manifest](../../screenshots/20261226T1214Z-review/frames.csv) lists all 36 captures, UTC timestamps, product counts and file sizes. All 108 faces passed in this replay. This is a technical check of reflection coverage. Store lighting, product fidelity and moving edges require separate visual review.

Other runs intermittently reported transparent texels on the first rows of some faces. One Equestrian check reported 35 empty samples. Twelve single-pixel reads from the unchanged attachment returned opaque colours at all twelve flagged locations. Waiting for GPU completion alone also produced a failure during repeated room changes. The underlying cause is unresolved.

The verifier reads four rows per call, covering the entire face in 32 KiB transfers. Each texel is checked on its first transfer. A buffer of prefilled NaNs identifies unwritten values. The verifier now writes screenshots and failure evidence before returning an error. It records named faces, framebuffer status, invalid and empty texels, bounds, representative RGBA values and diagnostic rereads. A successful reread cannot override the first result. The interruption test checks the original render target, viewport, cube face, mip level, shadows and framebuffer bindings. The stress test repeats an ordered sequence without restarting the browser.

```sh
python3 scripts/check_corner_mirror.py /tmp/mirror-repeat --url http://127.0.0.1:8000/ --firefox --repeat 5 --rooms animals-safari animals-equestrian klezmers
```

The four-row control covered 90 ordinary faces and 18 faces under forced glass transmission in Firefox. It also rejected the deliberately broken renderer with 262,144 transparent samples on one face. These tests improve readback reliability. They leave the runtime unchanged, and they cannot establish that all reflections or products match the store photos.

## Cream cabinet paint

Trial 44 used Higgsfield nano_banana_3 with one 1024 × 1024 sample. The job f5555a76-f4e8-4057-8b78-cff8a425eda1 cost 0 credits under the unlimited plan. Its SHA-256 was `77c4f8cae4cc6affc1dc9c99ec35fda49a758761b6a45a264ab01e8df62308bc`. The source averaged 228.48, 219.87 and 200.98 in sRGB. No photographs were supplied to the generator.

> A small photographic materials library scan, diffuse albedo only. Square full-bleed 700 millimetre panel of old painted cabinet wood with an opaque warm ivory satin enamel finish. Almost solid uniform pale cream sRGB 229 222 205. Extremely fine low contrast irregular vertical timber pores barely perceptible through enamel, subtle orange-peel lacquer at microscopic scale. Broad quiet fields. Orthographic front-facing cross polarised, perfectly even flat illumination, seamless tillable to all edges. No unpainted streaks, wood knots, cracks, boards, joins, gaps, grunge, stains, highlights, gradients, shadows, cast shadows, furniture, trim, text, objects, sculpture or scenery.

The study removed the broad light gradient and corrected opposite texture edges. A 700 mm repeat anchored the height derivatives, with displacement limited to 0.08 mm in either direction. The shader uses tangent normals, local occlusion, dielectric paint and a separate clearcoat lobe. The three lossless WebPs weighed 362,312, 780,252 and 518,034 bytes respectively for colour, normals and packed occlusion, roughness and metalness.

Qwen and Glimmer both preferred trial 44 to trial 41 in Klezmers and Equestrian against `meisler-store-refs/ref1.jpg`. Both rejected the finish. They disagreed about gloss and the distance made it difficult to distinguish wood grain from the edges of the turned columns. The study also incorporated the previously released convex mirror repair. Compare only the visible painted surfaces.

Trials 45 and 46 replaced the three framed fronts with four flush fronts and one top fitting, curved the feet and varied the lacquer, drawer gap and floor shadow. The initial Klezmers close view returned to the entrance between setting the camera and capturing the frame. Reviewers reassessed the three finishes with both operations inside a single synchronous draw. Both preferred the four-front profile in the locked views. The final gloss comparison split, and neither room received an exact-match verdict. The public gallery retains its previous cabinets.

## Drawer hardware

Trial 47 used a single Higgsfield nano_banana_3 source for the brass pull and its mounting rings. Job 624b5a3d-0314-4ef1-bee1-078ab1827ee9 used the unlimited plan at 0 credits. The shared balance before and after was 982.33. The SHA-256 of the local image is `851446b08a0988d27d2b62c4e89f9d1d0777c60027bea58e3cd405e8e24fae06`.

> Archival material scan, 100 millimetre square of muted aged champagne brass for a small circular cabinet drawer handle. Straight fine hammered and polished brass, delicate horizontal hairline wear scratches broken up across the surface. Very quiet neutral, low contrast. Dull gold pale ochre color. Full bleed ortho front view. Texture-only material sample of the raw metal, uniform soft even cross-polarized lighting seamless to all edges without highlights, gradients, vignetting, cast shadows, dark spots, grunge, trim, nails, borders, furniture, objects, logos, text or sculpture.

The study treats 100 mm as a trial sample width. It corrects opposite edges, removes broad lighting gradients, bounds inferred relief to 9 micrometres and filters the tangent normals before normalization. The 256 × 256 albedo, normal and packed occlusion, roughness and metalness maps total 128,102 bytes. Both reviewers found the change inconclusive against the rear cabinet in `meisler-store-refs/ref1.jpg`. The pull was too bright and large. The cabinet proportions and lacquer response also remain in review. This material stays in local tests.

## Smooth limewash

Trial 53 used a single 1024 × 1024 Higgsfield nano_banana_3 source from job 32cbf14b-8aa6-414a-8570-74bdc20238b4. The generation receipt showed unlimited usage and zero credits. The shared balance was 981.33 credits before and after. The private PNG has SHA-256 `64113035a419e5eab9b482dcc4d38043d6875dee11cc40f461bfa67dace7541f`.

> Seamless square material sample. A real photographic cross-polarized flat diffuse albedo scan, 1.7 metres by 1.7 metres of chalky warm ivory limewash over very smooth hand-trowelled plaster, traditional restored historic vaulted interior in Jaffa. Warm white nearly uniform off-white RGB 225 215 195, pale cloud-like very low contrast broad irregular hand-buffed patches barely visible under the paint, subtle variation of hand-smoothed lime, extremely sparse tiny pinholes. Full bleed troweled finish, low contrast. No sand, rubble, grain, concrete, lumps, spray texture, patterns, vignetting, repeating strokes, brushes, stains, cracks, lighting, shading, corners, furniture, architecture, objects or text. Perfectly front-on flat even scan covering all edges.

The 1.7 m patch is a trial scale. A periodic edge correction precedes albedo centring and a band-pass estimate of relief bounded at ±0.38 mm. The derived tangent normals, ambient occlusion and roughness are estimates. The metal channel is zero. Trial 54 blends in 29% of the preceding coarse albedo and 32% of its normals and packed channels. It renormalizes the normals. Trials use the same camera positions in the jewellery and universal sculpture rooms. Both rooms remain under review. No generated image replaces a store reference.

## Honed floor tile

Trial 58 used one Higgsfield nano_banana_3 image from job c626f99a-aba9-4f66-988d-21e0727049a0. The unlimited generation consumed 0 credits. The shared balance before and after was 979.33. The source was a 1024 × 1024 PNG with SHA-256 `fdbbc1b90c5df195da812b354728fcc1c76e259de2632b936b7ef45d29a338ae`. Median sRGB was 213, 195, 171. No store photo was uploaded.

> Cross-polarized material scan for PBR. Edge-to-edge homogeneous surface of a single warm cream, light honey beige honed travertine ceramic gallery floor tile. Orthographic nadir macro, 620 mm square, perfectly flat even lighting. Fine diffuse powdery calcite variation, occasional very small filled pores, faint traces of foot polishing. Soft satin finish, very restrained ivory mottling with median sRGB 209 190 163 and no pronounced veining. Photographic mineral grain only. Entire image is tile interior. No bevels, edges, grout, joints, object, cracks, rectangles, lettering, shadows, highlights, glare or perspective. Seamlessly repeatable.

The trial preserved the original grout and used the existing 1.24 m repeat with four tile orientations. Each face blended 73% sample colour with 27% original albedo. Band-pass estimates supplied a relief bounded at ±0.22 mm and a median roughness of 0.43. The surfaces remained dielectric. Lossless trial files occupied 1,114,046 bytes for colour, 710,616 for normals and 675,458 for packed channels.

The test used the same entrance and product cameras as trial 57. The floor remains under visual review. The published gallery retains its prior maps.
