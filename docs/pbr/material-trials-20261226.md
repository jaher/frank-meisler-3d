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
