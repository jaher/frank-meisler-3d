"""Capture each rendered gallery frame during a short walk, then an orbit.

The camera is scripted, but asset streaming and detail changes remain live.
PNG extraction slows wall time. These sequences test render order and
visible changes, not real-time performance. Use a new local output directory.
"""

import argparse
import base64
import json
import re
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
from check_detail_transition import open_gallery
from PIL import Image

RECORD = """async ({sku, steps, kind}) => {
  const app = galleryApp, cam = app.camera;
  const items = app.currentRoom.interactables;
  const entry = items.find(i => i.product._canonicalSku === sku);
  const tag = c => items.find(i => i.sculpture === c).product._canonicalSku;
  const list = group => Array.from(group.keys(), tag);
  const detail = app.detailTransition;
  if (!entry || !detail) throw Error('Missing subject or transition controller');
  app.walkthrough.enabled = false;
  app.walkthrough.glide = null;
  const eye = cam.position.clone(), rot = cam.quaternion.clone();
  const look = cam.getWorldDirection(eye.clone());
  let fov, arm;
  if (kind === 'orbit') {
    app.focusedEntry = entry;
    await app.ensureFullResForEntry(entry);
    if (entry.sculpture.userData.lodLevel !== 0) throw Error('Missing full mesh');
    fov = app.getZoomFovForEntry(entry);
    arm = app.walkthrough.resolveEndPosition(entry.focusPos,false).clone().sub(entry.focusTarget);
  }
  const up = eye.clone().set(0,1,0);
  const frames = window.motionFrames = [];
  const original = app.renderFrame;
  // Include every visible hand-off. Ignore background preloads for other
  // rooms, which are unrelated to the active room's detail transitions.
  let quiet = 0, lastBusyTick;
  const started = performance.now();
  await new Promise((resolve, reject) => {
    app.renderFrame = function(...args) {
      try {
        const t = Math.max(0, Math.min(1, (frames.length-3)/(steps-1)));
        if (kind === 'walk') {
          cam.position.copy(eye).addScaledVector(look, .68*t);
          cam.quaternion.copy(rot);
          cam.rotateY(.38*(.5-t));
          cam.fov = 54-2*t;
        } else {
          cam.position.copy(arm).applyAxisAngle(up,(t-.5)*.32).add(entry.focusTarget);
          cam.lookAt(entry.focusTarget);
          // The gallery walking lens is already too tight for some displays.
          // Start at least 8% wider than the measured focus lens.
          const start = Math.max(54, 1.08*fov);
          cam.fov = fov+(start-fov)*(1-t)**2;
          app.updateFocusOffset();
        }
        app.targetFov = cam.fov;
        app.walkthrough.pos.copy(cam.position);
        app.walkthrough.yaw = cam.rotation.y;
        app.walkthrough.pitch = cam.rotation.x;
        cam.updateProjectionMatrix();
        cam.updateMatrixWorld(true);
        app.renderer.shadowMap.needsUpdate = true;
        const before = list(detail.active);
        original.apply(this,args);
        const active = list(detail.active);
        const budget = app.getMemoryStats();
        const pending = budget.pendingFullRes;
        const waiting = list(detail.waiting);
        // The streamer runs before this hook. Its first tick after the
        // endpoint is the earliest one that can observe our final pose.
        const streamTick = app._lastStreamAt;
        if (t < 1 || !frames.length || frames[frames.length-1].t < 1 ||
            before.length || active.length || waiting.length || pending !== 0) {
          lastBusyTick = streamTick;
        }
        quiet = streamTick > lastBusyTick ? quiet + 1 : 0;
        frames.push({
          index:frames.length, t, before, active, waiting, pending, streamTick,
          pomSteps:app.getPomStatus().maxSteps,
          phase:active.length ? detail.phase : 1,
          elapsed:performance.now()-started,
          camera:[...cam.matrixWorld.elements,...cam.projectionMatrix.elements],
          levels:items.map(i=>i.sculpture.userData.lodLevel).join(''),
          data:app.canvas.toDataURL('image/png').split(',')[1]
        });
        // A fast phone viewport can use up 102 extra frames before
        // the first decode returns. Allow up to eight seconds on those
        // runs, still bounding the PNG buffer and requiring a quiet tail.
        const expired = frames.length >= steps + 102 &&
          (frames.length >= steps + 350 || performance.now() - started >= 8000);
        if (quiet === 4 || expired) {
          app.renderFrame = original;
          resolve();
        } else app.requestRender();
      } catch (e) {app.renderFrame = original; reject(e);}
    };
    app.requestRender();
  });
  return frames.map(({data,...row}) => row);
}"""


def check_image(rgb):
    # Variation across colour channels alone does not imply any detail.
    if max(rgb[:, :, k].std() for k in range(3)) < 2:
        raise ValueError("blank render")


def check_sequence(rows, steps, count):
    """Check the camera sweep and the full tail of visible detail transitions."""

    if not steps + 7 <= len(rows) <= steps + 350:
        raise ValueError("incomplete capture")
    last_busy_tick = None
    for index, row in enumerate(rows):
        t = max(0, min(1, (index - 3) / (steps - 1)))
        if (
            not np.isfinite(row["t"])
            or not np.isfinite(row["elapsed"])
            or row["elapsed"] < 0
        ):
            raise ValueError("invalid frame time")
        if row["index"] != index or abs(row["t"] - t) > 1e-8:
            raise ValueError("incorrect camera step")
        if len(row["levels"]) != count or set(row["levels"]) - set("01"):
            raise ValueError("missing detail state")
        if len(row["camera"]) != 32 or not np.all(np.isfinite(row["camera"])):
            raise ValueError("invalid camera")
        if not 0 <= row["phase"] <= 1:
            raise ValueError("invalid blend phase")
        if index:
            prior = rows[index - 1]
            if prior["t"] == t and not np.allclose(
                prior["camera"], row["camera"], rtol=0, atol=1e-8
            ):
                raise ValueError("camera drift on hold")
            if row["elapsed"] <= prior["elapsed"]:
                raise ValueError("non-increasing frame time")
            if prior["t"] != t and (
                np.allclose(prior["camera"], row["camera"], rtol=0, atol=1e-8)
                or row["peak"] == 0
            ):
                raise ValueError("frozen moving frame")
            if row["before"] != prior["active"]:
                raise ValueError("missed render or transition reset")
            shared = set(row["active"]) & set(prior["active"])
            if shared:
                if row["active"] != prior["active"]:
                    raise ValueError("unexpected group change")
                if not 0 <= row["phase"] - prior["phase"] <= 0.067001:
                    raise ValueError("skipped transition phase")
            elif prior["active"] and prior["phase"] < 1 - 0.067001:
                raise ValueError("interrupted blend")
        steps_now = row.get("pomSteps")
        if (
            type(steps_now) is not int
            or steps_now not in (0, 16, 32, 64)
            or steps_now != rows[0]["pomSteps"]
        ):
            raise ValueError("unstable parallax budget")
        tick = row.get("streamTick")
        if (
            type(tick) not in (int, float)
            or not np.isfinite(tick)
            or tick < 0
            or index
            and tick < rows[index - 1]["streamTick"]
        ):
            raise ValueError("invalid stream tick")
        pending = row.get("pending")
        if type(pending) is not int or pending < 0:
            raise ValueError("invalid pending full-detail count")
        if (
            index <= steps + 2
            or row["before"]
            or row["active"]
            or row["waiting"]
            or pending
        ):
            last_busy_tick = tick
        if not row["active"] and row["phase"] != 1:
            raise ValueError("missing active blend")
        if row["active"] and row["active"] != row["before"] and row["phase"] != 0:
            raise ValueError("missing initial blend phase")
    for row in rows[-4:]:
        if row["before"] or row["active"] or row["waiting"] or row["pending"]:
            raise ValueError("detail transition still pending on final hold")
        if row["levels"] != rows[-1]["levels"]:
            raise ValueError("detail levels changed on final hold")
    if rows[-4]["streamTick"] <= last_busy_tick:
        raise ValueError("no stream tick before final hold")
    return {
        "pom_steps": rows[0]["pomSteps"],
        "extra_frames": len(rows) - steps - 6,
        "final_hold_peaks": [row["peak"] for row in rows[-3:]],
        "initial_active": rows[0]["before"],
        "final_active": rows[-1]["active"],
        "final_queue": rows[-1]["waiting"],
    }


def check_zoom(rows):
    """Check effective zoom from the vertical projection scale."""
    scales = np.asarray([row["camera"][21] for row in rows])
    if not np.all(np.isfinite(scales)) or np.any(scales <= 0):
        raise ValueError("invalid projection scale")
    if scales[-1] <= scales[0] or np.min(np.diff(scales)) < -1e-8:
        raise ValueError("orbit must approach the fitted lens without overzoom")


def record(page, args, sku, kind, count):
    dest = args.output / kind
    dest.mkdir()
    rows = page.evaluate(RECORD, {"sku": sku, "steps": args.steps, "kind": kind})
    previous = None
    for i, row in enumerate(rows):
        raw = base64.b64decode(
            page.evaluate("(i)=>motionFrames[i].data", i), validate=True
        )
        (dest / f"{i:03d}.png").write_bytes(raw)
        row["bytes"] = len(raw)
        with Image.open(BytesIO(raw)) as im:
            rgb = np.asarray(im.convert("RGB"))
            check_image(rgb)
        if previous is not None:
            delta = np.abs(rgb.astype(np.int16) - previous)
            row.update(
                mean_abs=round(float(delta.mean()), 6),
                peak=int(delta.max()),
                pixels_over_10=int((delta.max(axis=2) > 10).sum()),
            )
        previous = rgb
    page.evaluate("delete window.motionFrames")
    (dest / "frames.json").write_text(json.dumps(rows, indent=2))
    boundary = check_sequence(rows, args.steps, count)
    if kind == "orbit":
        check_zoom(rows)
    (dest / "boundary.json").write_text(json.dumps(boundary, indent=2))
    print(args.room, sku, kind, len(rows), sum(r["bytes"] for r in rows), flush=True)


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room")
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8765/")
    parser.add_argument("--three", type=Path)
    parser.add_argument("--sku")
    parser.add_argument("--steps", type=int, default=48)
    parser.add_argument("--firefox", action="store_true")
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    args = parser.parse_args()
    if not re.fullmatch("[a-z-]+", args.room) or not 8 <= args.steps <= 120:
        parser.error("invalid room or steps outside 8 to 120")
    args.output.mkdir(parents=True)
    with sync_playwright() as p:
        browser, page, errors = open_gallery(args, p)
        setup = page.evaluate("""async()=>{
          const a=galleryApp;
          await a.currentRoom.readyPromise;
          const subjects=a.currentRoom.interactables;
          if(subjects.some(e=>!e.sculpture?.userData.glbLoaded))throw Error('missing gallery model');
          return {room:a.activeRoomId,codes:subjects.map(e=>e.product._canonicalSku),
             version:a.getAssetVersion(),samples:a._msaaSamples,smaa:!!a.smaaPass,
             anisotropy:a._maxAnisotropy,dpr:a.renderer.getPixelRatio()};
        }""")
        codes = setup["codes"]
        if setup["room"] != args.room or not codes or len(codes) != len(set(codes)):
            raise ValueError("room mismatch or duplicate models")
        sku = args.sku or codes[0]
        if sku not in codes:
            raise ValueError("model missing from room")
        setup.update(
            steps=args.steps,
            sku=sku,
            utc=datetime.now(UTC).isoformat(),
            browser=browser.version,
        )
        (args.output / "setup.json").write_text(json.dumps(setup, indent=2))
        for kind in ("walk", "orbit"):
            record(page, args, sku, kind, len(codes))
        browser.close()
        if errors:
            raise RuntimeError(errors)


if __name__ == "__main__":
    main()
