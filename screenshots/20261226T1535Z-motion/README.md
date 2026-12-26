# Stable parallax during detail changes

![Birds D080 motion diagnostic](animals-birds-difference.png)

In the Birds orbit, a fixed camera saw 30 pixels change by more than 10 on an 8-bit channel. The largest change was 39. Switching between 32 and 16 parallax steps at the same pose reproduced those counts on every toggle. The previous timer counted slow frames, including the time spent saving screenshots. It could change the material response mid-shot.

The renderer now keeps the initial hardware selection throughout a visit. The default is 64 steps on desktop hardware and 32 on mobile, narrow screens and recognized software renderers. The existing explicit URL and runtime overrides still work. Keeping the initial quality can cost GPU time on a slow device. A single shared GPU check of 40 draws per setting in the D080 view measured median draw and readback times of 23.9 ms at 64 steps, 23.0 ms at 32 and 21.7 ms at 16. These include contention and a synchronous pixel read. They do not predict interactive frame rate.

## Comparing the captures

Each room has a six-frame overview, a wide walk pair and a close orbit pair. The pairs use matching final camera matrices. BEFORE uses the timer-driven shader with the new capture instrumentation. CURRENT uses the stable shader. The test builds share the candidate cache tag. Both runs use the published sculptures and room layout. No private models, store studies, reference photographs or video files are in this directory.

[Pairs](pairs.csv) records the UTC times, full-frame PNG digests and the peak absolute RGB change for each of the last three frame differences. Counts come from the lossless captures. JPEG previews can hide changes of a few pixels. The difference image shows a crop and reports full-frame counts. The black lower right panel means zero change.

[Takes](takes.csv) lists the current capture size, frame timing boundaries, image checksums, active blends, maximum changes and parallax budget. Every walk and orbit includes 48 camera steps. The camera stays put while the loader finishes active-room requests, including focus requests whose upload sizes are still unknown. The recorder waits for a fresh streaming update after the final pose and last pending work, then requires four quiet frames. Neighbor preloads do not block the test. A timeout, unfinished fade, missing render, unstable ray budget or changing final detail level fails capture.

The Jerusalem walk includes rotating globes. A control run paused their rotation, retained the same camera sweep and ended with zero change across all three final frame comparisons. The interactive room keeps the animation.

## Scope of review

These checks target automatic parallax changes, interrupted transitions and incomplete recordings. A stationary hold can miss aliasing during movement. Moving-frame differences include object and camera motion. The visual verdict remains open for shimmer, occlusion, gallery fidelity and exact product matches. This review does not certify a room or model.

Run `node --test scripts/test_pom_budget.cjs scripts/test_focus_lifecycle.cjs` and `python scripts/test_motion.py` for offline checks. Use `python scripts/check_motion.py --help` to capture a room from a local server. Keep raw frames and video outside the public tree. Use `scripts/summarize_motion.py` on a directory of completed captures to recompute frame differences and regenerate overviews.
