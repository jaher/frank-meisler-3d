"""Capture a fixed camera during each actual detail blend in one live gallery room.

Provide a fresh output directory. Gallery rendering is synchronous between
endpoint samples. The animation loop must not reorient the camera, advance a
turntable or load a different product while a sequence is being recorded.
"""

import argparse
import base64
import itertools
import json
import os
import re
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image


def measure(frames, alpha, phases):
    """Check independent image witnesses, including one held final frame."""
    if len(frames) != len(alpha) or len(phases) != len(frames) or len(frames) < 5:
        raise ValueError("incomplete sequence")
    if not all(np.isfinite(alpha)) or alpha[0] != 0 or alpha[-2:] != [1, 1]:
        raise ValueError("both endpoints and a final hold are required")
    if any(b < a for a, b in itertools.pairwise(alpha)):
        raise ValueError("blend ran backwards")
    if not any(0 < weight < 1 for weight in alpha):
        raise ValueError("missing intermediate blend")
    # Include the low endpoint and repeated initial frame before the ramp,
    # then a held high endpoint. Check the actual renderer phase as well as
    # its easing curve, so a skip with perfectly interpolated pixels fails.
    if phases[:2] != [0, 0] or phases[-2:] != [1, 1] or not all(np.isfinite(phases)):
        raise ValueError("invalid phase endpoints")
    if any(not 0 <= b - a <= 0.067001 for a, b in itertools.pairwise(phases)):
        raise ValueError("skipped or reversed phase")
    if any(b - a > 0.10036 for a, b in itertools.pairwise(alpha)):
        raise ValueError("excessive blend step")
    for weight, phase in zip(alpha, phases, strict=True):
        if abs(weight - phase * phase * (3 - 2 * phase)) > 1e-6:
            raise ValueError("unexpected blend weight")
    if any(
        img.shape != frames[0].shape or img.ndim != 3 or img.shape[-1] != 3
        for img in frames
    ):
        raise ValueError("inconsistent RGB frames")
    if any(img.reshape(-1, 3).T.copy().std(axis=1).max() < 8 for img in frames):
        raise ValueError("blank or low contrast frame")
    start = frames[0].astype(np.int16)
    end = frames[-1].astype(np.int16)
    lo, hi = np.minimum(start, end), np.maximum(start, end)
    peaks, outside, error = [], 0, 0.0
    for i, img in enumerate(frames):
        if i:
            peaks.append(int(np.abs(img.astype(np.int16) - frames[i - 1]).max()))
        outside = max(outside, int((img - hi).max()), int((lo - img).max()))
        predicted = start + np.float32(alpha[i]) * (end - start)
        error = max(error, float(np.abs(img - predicted).max()))
    return {
        "steps": peaks,
        "overshoot": outside,
        "blend_error": error,
        "endpoint": int(np.abs(end - start).max()),
        "hold": peaks[-1],
    }


def failures(record):
    issues = []
    if not record["endpoint"]:
        issues.append("no visible endpoint change")
    if record["overshoot"] > 1:
        issues.append("out of endpoint range")
    if record["hold"] > 1:
        issues.append("unstable high detail")
    if record["blend_error"] > 2:
        issues.append("pixels depart from recorded blend")
    return issues


CAPTURE = """async sku => {
  const app = galleryApp, room = app.currentRoom, camera = app.camera;
  app.walkthrough.glide = null;
  app.walkthrough.enabled = false;
  const entry = room.interactables.find(e => e.product._canonicalSku === sku);
  if (!entry) throw Error('Absent product ' + sku);
  const sculpt = entry.sculpture, data = sculpt.userData;
  const version = app.getAssetVersion();
  const loader = await import('./js/models/glb-loader.js?v=' + version);
  app.focusedEntry = entry;
  await app.ensureFullResForEntry(entry);
  const low = loader.getPreloadedLod1Clone(app.activeRoomId, entry.product, version);
  if (!low || data.lodLevel !== 0) throw Error('Missing detail level for ' + sku);
  const rotation = data.revolveTarget, lowRotation = low.userData.revolveTarget;
  if (rotation && lowRotation) lowRotation.rotation.copy(rotation.rotation);

  const high = sculpt.children[0], coarse = low.children[0], blend = app.detailTransition;
  camera.position.copy(app.walkthrough.resolveEndPosition(entry.focusPos, false));
  camera.lookAt(entry.focusTarget);
  camera.fov = app.getZoomFovForEntry(entry);
  app.updateFocusOffset();
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);

  const out = [];
  function draw() {
    app.renderer.shadowMap.needsUpdate = true;
    app.renderFrame();
    out.push({
      alpha: out.length ? blend.mix.uniforms.alpha.value : 0,
      size: blend.active.size,
      phase: out.length ? blend.phase : 0,
      image: app.canvas.toDataURL().split(',')[1]
    });
  }

  // Draw a fresh low endpoint with the current lighting and pose. The
  // gallery detects the subsequent replacement and runs its normal pass.
  blend.reset(room);
  sculpt.remove(high);
  sculpt.add(coarse);
  data.lodLevel = 1;
  data.revolveTarget = lowRotation;
  try {
    draw();
  } finally {
    sculpt.remove(coarse);
    sculpt.add(high);
    data.lodLevel = 0;
    data.revolveTarget = rotation;
  }
  for (let k = 0; k < 64; k++) {
    draw();
    if (k === 0 && !blend.active.has(sculpt)) throw Error('No transition for ' + sku);
    if (!blend.active.size) break;
  }
  if (blend.active.size || blend.waiting.size) throw Error('Incomplete blend for ' + sku);
  draw();
  out[0].rig = {
    position: camera.position.toArray(), target: entry.focusTarget.toArray(), fov: camera.fov
  };
  return out;
}"""


def open_gallery(args, p):
    errors = []
    flags = ["--ignore-gpu-blocklist", "--enable-gpu", "--disable-dev-shm-usage"]
    if os.environ.get("VK_ICD_FILENAMES"):
        flags += [
            "--use-gl=angle",
            "--use-angle=vulkan",
            "--enable-features=Vulkan",
            "--disable-vulkan-surface",
        ]
    else:
        flags += ["--enable-unsafe-swiftshader"]
    if args.firefox:
        browser = p.firefox.launch(
            headless=not bool(os.getenv("DISPLAY")),
            firefox_user_prefs={"webgl.force-enabled": True},
        )
    else:
        browser = p.chromium.launch(executable_path=args.chromium, args=flags)
    page = browser.new_page(
        viewport={"width": 960, "height": 600}, device_scale_factor=1
    )
    page.set_default_timeout(150000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: errors.append(m.text[:350]) if m.type == "error" else None,
    )
    page.on(
        "response",
        lambda r: (
            errors.append(r.url)
            if r.status >= 400 and r.url.startswith(args.url)
            else None
        ),
    )
    if args.three:
        page.route(
            "https://cdn.jsdelivr.net/npm/three@0.170.0/**",
            lambda r: r.fulfill(
                path=args.three / r.request.url.split("0.170.0/")[1].split("?")[0],
                headers={"access-control-allow-origin": "*"},
            ),
        )
    # Capture only the WebGL scene. Suppress background folio prefetching.
    page.route("https://frank-meisler.com/**", lambda r: r.fulfill(status=204))
    page.goto(
        args.url + "?room=" + args.room,
        wait_until="domcontentloaded",
    )
    page.wait_for_function("window.galleryApp?.isLoaded")

    return browser, page, errors


def run(args, p):
    browser, page, errors = open_gallery(args, p)
    info = page.evaluate("""async()=>{
        const a=galleryApp;
        await a.currentRoom.readyPromise;
        return {room:a.activeRoomId,version:a.getAssetVersion(),
          items:a.currentRoom.interactables.map(e=>e.product._canonicalSku)};
    }""")
    codes = info["items"]
    if info["room"] != args.room or not codes or len(codes) != len(set(codes)):
        raise RuntimeError(info)
    if args.sku and args.sku not in codes:
        raise ValueError("SKU not in room")
    if args.sku:
        codes = [args.sku]
    info["browser"] = browser.version
    info["measured"] = codes
    info["utc"] = datetime.now(UTC).isoformat()
    (args.output / "setup.json").write_text(json.dumps(info, indent=2))
    for sku in codes:
        if not re.fullmatch(r"[\w][\w. -]*", sku):
            raise ValueError(f"invalid output name {sku!r}")
        dest = args.output / sku
        dest.mkdir()
        rows = page.evaluate(CAPTURE, sku)
        images = []
        for i, row in enumerate(rows):
            raw = base64.b64decode(row.pop("image"), validate=True)
            row["bytes"] = len(raw)
            (dest / f"{i:02d}.png").write_bytes(raw)
            with Image.open(BytesIO(raw)) as im:
                images.append(np.asarray(im.convert("RGB")))
        (dest / "frames.json").write_text(json.dumps(rows, indent=2))
        stats = measure(images, [r["alpha"] for r in rows], [r["phase"] for r in rows])
        issues = failures(stats)
        stats.update(sku=sku, issues=issues)
        (dest / "metrics.json").write_text(json.dumps(stats, indent=2))
        print(stats, flush=True)
        errors.extend(f"{sku} {issue}" for issue in issues)
    browser.close()
    if errors:
        raise RuntimeError(errors)


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room")
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8765/")
    parser.add_argument("--three", type=Path, help="Local three@0.170.0 installation")
    parser.add_argument("--sku", help="Optional single canonical catalog code")
    parser.add_argument("--firefox", action="store_true")
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    args = parser.parse_args()
    if not re.fullmatch("[a-z-]+", args.room):
        parser.error("invalid room ID")
    args.output.mkdir(parents=True)
    with sync_playwright() as playwright:
        run(args, playwright)


if __name__ == "__main__":
    main()
