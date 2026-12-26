# Mobile focus check for Universal Sculptures

The 720 × 450 test starts a group with B470, B320, B140 and B350, then turns the camera and requests a full mesh while the first group is fading. The sheets show the first group, requested selection, last partial frame, first frame of the second blend, intermediate state and full detail. For each case the renderer uses a fresh page, an explicit clock and a fixed 22° test lens. The lens isolates the sculpture and can crop the B070 label. This experiment measures the transition only. Gallery framing is assessed separately.

[Results by browser](cases.csv) report estimated bytes in the full-detail cache, pending upload cost and observed image differences. The pending cost covers decoded geometry and textures waiting to be admitted. It can overlap a cache reservation. These counters do not measure total browser or graphics memory.

- Cold requests SP34 without a known cost.
- Warm repeats with the measured SP34 cost available before the request.
- Fit requests B070, which fits immediately.
- Rapid switches from SP34 to B070 on the next render.

In the earlier 20261226-09 build, the SP34 cases exceeded the configured limit by 11,173,315 bytes. In this build, the earlier group retains its meshes and the focus begins blending on frame 19. The checks cover phase continuity, the central image before and after handoff, midpoint error, and observed texture and buffer transfers. An offscreen fade can delay admission. An explicit selection with every prior mesh still visible can still exceed the target if they cannot all fit. The gallery preserves visible detail in that case.

## Repeat locally

Install Pillow, NumPy, Playwright and the two browsers. Supply Three.js 0.170.0 locally. Use fresh output directories and an unchanged checkout. The harness adds counters in memory to the browser response for the loader. It saves six PNGs and a labelled sheet per case. The recorded frame numbers describe render order. They cannot establish frame rate.

```sh
node --test scripts/test_focus_lifecycle.cjs
python scripts/test_focus_budget.py
python scripts/check_focus_budget.py /tmp/cold-chromium --three /path/to/node_modules/three
python scripts/check_focus_budget.py /tmp/cold-firefox --three /path/to/node_modules/three --firefox
```
