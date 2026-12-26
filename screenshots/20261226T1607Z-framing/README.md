# Focus checks on 26 December 2026

The comparison uses build 20261226-11 and the framing candidate 20261226-12. The 48 gallery pairs and 12 pairs with the controls visible compare the same SKU, pose, display, magnification and resolution. Dates are UTC. Negative and positive angles measure a 0.16 radian turn about the focus target on either side of the collision-resolved view. The camera keeps one lens setting across all three poses. The final projection optimization reproduced the measured poses, field of view and extents with at most 2.23 × 10⁻¹⁶ change in lens offsets. Control gaps refer to the height of the entire control strip, including beside its buttons.

* A080 showed a clipped fingertip on a 390 × 844 screen. The new lens offset lets the hand clear the edge by seven pixels.
* SP-COLUM previously reached 10.10 pixels into the desktop control strip at +0.16 rad. It now clears the strip by 10.82 pixels in the audit. The landscape phone view still has a tight 0.88 pixel margin at that angle.
* WA-001 has a larger margin below its plaque on the oblique views.

## Scope and open findings

The coverage CSV contains 307 items × two detail levels × three aspect ratios. Each row covers six projections, from the tap and glide endpoints at three angles. The six-point comparison found no new label crops, no clipped products, no control-strip overlaps and no change in subject span. Center views have no partial cards. Across the oblique projections the partial-card counts fell from 424 to 218 for portrait, 192 to 2 for landscape and 186 to 4 for desktop. Counts refer to projections, so one product may contribute several. The lens keeps the centered fit if no acceptable common offset exists. CK02 and several phone views still exhibit cropped price cards. D500 has a distracting reflection and A080 overlaps another figure in projection. These issues remain open.

The independent depth checks compared the visible product pixels with and without signs at the standard room and focus views. Run `node scripts/audit_placement.cjs --navigation --check` and repeat with `--portrait` and `--landscape`. See that script for dependencies. Additional angled measurements use the same projection of each vertex after rotating the camera arm about world Y, keeping the focus target fixed. Angled measurements are geometric. They do not establish depth visibility at every intermediate pose.

## Motion capture

The orbit-start pair separately illustrates a test-camera correction. SP-COLUM formerly started at 54° despite needing an 84.93° vertical field of view. The test now starts at 91.72° and zooms toward the fitted lens. This comparison intentionally changes the starting magnification. The motion CSV covers the decoded local clips for three displays at the recorded resolutions. All final three frame differences had zero peak. This is a stationary check. It cannot certify motion stability or a photographic match.

The first A080 portrait walk on the candidate reached the former limit of 150 frames after 2.93 seconds with six pending loads. A repeat settled in 70 frames over 3.62 seconds. A controlled four-second startup stall reproduced six pending loads at frame 150 and settled in 255 frames after 6.01 seconds. The recorder now allows extra frames on fast runs with limits on time and frame count. Every valid take must still finish with a fresh streaming update and four quiet frames. The separately rejected trials, clips and original frames remain local.
