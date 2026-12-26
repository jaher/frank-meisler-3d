# Rendered walks and product orbits

This run covers 18 galleries on 20261226-09. Each overview shows frames 0, 26 and 53 from a walk and a close orbit. The orbit starts after a separate focus request. The two takes do not form a continuous recording. Full PNG sequences and clips stay outside Git.

The previous loader could evict an active full mesh under count or byte pressure while partway through a fade. A pilot lost B140 and SP01 on frames 34 and 41. The new loader retains each active mesh until the blend finishes or the display is removed. Queued meshes still show their reduced version and remain evictable.

## Reading the results

Each row of [takes.csv](takes.csv) represents 54 successive render calls. There are 48 camera positions and three extra holds at either end. Readback and encoding slow the camera and affect loading times. These measurements describe render order only. They cannot establish real-time playback speed.

The byte total and SHA-256 cover the original PNG files concatenated in order. The hold peak is the largest absolute channel change between adjacent renders at a fixed camera. The adjacent column counts the maximum number of pixels changing by more than ten code values in any channel during a hold. The moving column is the maximum frame-wide mean absolute RGB change between camera positions. Streaming, reflections and motion can all affect these values. Check the original frames to diagnose a change.

Active and queued model codes identify transitions crossing the boundaries of a take. Empty fields mean no entries at that boundary. Changes outside the recording are unobserved. Visual review remains open for all rooms, including lighting, reflections and aliasing.

## Reproducing a capture

Serve this revision locally. Install Playwright, Pillow, NumPy and DejaVu Sans. Select the room and subject from the table and supply a local Three.js 0.170.0 installation. Each take needs a fresh directory. Add `--firefox` to use Playwright Firefox.

```sh
python scripts/check_motion.py jewellery /tmp/captures/jewellery --sku C005A --three /path/to/node_modules/three --url http://127.0.0.1:8765/
python scripts/summarize_motion.py /tmp/captures /tmp/overviews
python scripts/test_motion.py
```
