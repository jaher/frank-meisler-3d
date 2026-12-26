# Camera framing and review stand

The gallery test uses the 307 installed products at both detail levels on a 1280 × 800 desktop, a 390 × 844 portrait phone and an 844 × 390 landscape phone. Each projection is checked after both an instant move and a glide. The test uses the actual mesh vertices and the collision-resolved camera, including the measured height of the top controls.

[Framing measurements](framing.csv) cover all 1,842 product, detail and viewport combinations. The original columns measure the printed face. The new ones include the brass bezel and backing. A card can fit entirely in the picture or lie beyond it. The product takes priority. The label test also compares depth with and without the plaque assemblies to detect occlusion. A zero clipping count here describes the tested poses.

[Room overviews](overview) summarize the Firefox comparisons. The [image manifest](images.csv) lists byte counts and SHA-256 values, including the individual frames. The 248 gallery pairs cover every previously cropped high-detail label in these views plus both Gulf products as unchanged controls. The additional [Jerusalem stand pair](stand/jerusalem) shows the toolbar problem and its correction. Names use UTC capture times. The original and revised camera have the same gallery models. These comparisons measure composition and visibility. Product resemblance and room lighting remain under separate visual review.

The [stand measurements](stand.csv) cover the default view of all 307 products at 21 screen sizes. Each row records projected clearances and the total number of intersections with the four control areas. In the Firefox Jerusalem comparison at 844 × 390 the top of M03B moves from 16.3 pixels under the toolbar to 14.7 pixels clear of it.

The new proof images live in Git. Pages staging omits the new framing directories and checks both deployed model trees against the checkout. Earlier screenshot links remain available. No private reference photographs or motion files are part of the release.

## Reproduce the gallery checks

Install the matching Three.js package and Playwright Core outside the checkout. Provide their node_modules path in NODE_PATH. Use a WebGL-capable Chromium browser.

```sh
for mode in wide portrait landscape
do
  node scripts/audit_placement.cjs --navigation --check --"$mode" > "/tmp/placement-$mode.json" || exit 1
done
```
