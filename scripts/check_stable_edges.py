"""Compare production edge stabilization with stock SMAA and a 3x control.

Run on the local gallery server with Playwright, NumPy, Pillow and OpenCV.
This isolates sampling at one detail level. Also run check_motion.py for
actual walkthroughs, level changes and held-frame checks.
"""

import argparse
import base64
import json
from pathlib import Path

import cv2
import numpy as np
from check_detail_transition import open_gallery

SETUP = """async sku=>{
    const a=galleryApp,entry=a.currentRoom.interactables.find(i=>i.product._canonicalSku===sku);
    if(!entry||!a.composer)throw Error('missing setup');
    a.walkthrough.enabled=false;
    a.focusedEntry=entry;await a.ensureFullResForEntry(entry);
    for(let i=0;i<350 && (a.detailTransition.active.size||a.detailTransition.waiting.size||i<30);++i)
       await new Promise(r=>requestAnimationFrame(r));
    if(a.detailTransition.active.size||a.detailTransition.waiting.size)throw Error('pending fades');
    const cam=a.camera, eye=cam.position.clone(),rot=cam.quaternion.clone(), res=a.renderer.getPixelRatio();
    const arm=a.walkthrough.resolveEndPosition(entry.focusPos,false).clone().sub(entry.focusTarget);
    const up=eye.clone().set(0,1,0);
    const lens=a.getZoomFovForEntry(entry);
    const status=a.getAntialiasStatus();
    if(!status.areaResolveActive || status.sceneScale!==2 || status.msaaSamples!==2)throw Error(JSON.stringify({...status,...a.edgeLimits}));
    const {resizeEdges}=await import(new URL('js/stable-edges.js?v='+a.getAssetVersion(),document.baseURI).href);
    const options={before:[1,8],current:[status.sceneScale,status.msaaSamples],dense:[1,4]};
    a.renderFrame=()=>{};
    window.edgeSample=(i)=>{
      const out={};
      if(entry.sculpture.userData.lodLevel!==0)throw Error("invalid LOD "+i);
      a.walkthrough.glide=null;
      a.focusedEntry=entry;
      if(i<0){cam.position.copy(eye);cam.quaternion.copy(rot);cam.fov=54;cam.clearViewOffset();}
      else{
        cam.position.copy(arm).applyAxisAngle(up,(i-5)*.003).add(entry.focusTarget);
        cam.lookAt(entry.focusTarget);cam.fov=lens; a.updateFocusOffset();
      }
      cam.updateProjectionMatrix();cam.updateMatrixWorld(true);
      a.currentRoom.updatePortals(cam);
      // Recompute the fixed-resolution reflection once at each pose.
      a.currentRoom.renderMirrors(a.renderer,a.scene,cam);
      const mirror = a.currentRoom.getMirrorStats();
      if(mirror && mirror.msaaSamples!==4)throw Error('mirror sample regression');
      for(const [v,[scale,samples]] of Object.entries(options)){
        a.renderer.setPixelRatio(v==='dense'?res*3:res);
        resizeEdges(a.composer,a.areaPass,{scale,samples},a.canvas.width,a.canvas.height);
        a.composer.render();
        if(a.renderer.getContext().getError()!==0)throw Error('WebGL '+v+' '+i+' lost '+a.renderer.getContext().isContextLost());
        out[v]=a.canvas.toDataURL().split(',')[1];
        if(v==='dense')a.renderer.setPixelRatio(res);
      }
      return out;
    };
    return {res,lens,sku,mirror:a.currentRoom.getMirrorStats(),areaResolve:status.areaResolveActive,status,version:a.getAssetVersion(),lod:entry.sculpture.userData.lodLevel};
  }"""


def residuals(images, reference):
    if images.shape != reference.shape or images.ndim != 3 or len(images) < 3:
        raise ValueError(
            "expected matching grayscale sequences with at least three frames"
        )
    error = images.astype(np.float32) - reference.astype(np.float32)
    acc = np.abs(np.diff(error, n=2, axis=0))
    return {
        "rmse": float(np.mean(error**2) ** 0.5),
        "error_d2_rms": float(np.mean(acc**2) ** 0.5),
        "over95": int(np.count_nonzero(acc > 95)),
        "peak": int(acc.max()),
        "tail999": float(np.percentile(acc, 99.9)),
    }


def compare(directory):
    batches = {}
    for key in ("before", "current", "dense"):
        frames = []
        for i in range(12):
            path = directory / f"{key}-{i:02}.png"
            image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if image is None or image.std() <= 6 or path.stat().st_size <= 20_000:
                raise ValueError(f"missing or blank frame {path}")
            if i == 0:
                shape = image.shape
                if key == "before":
                    height, width = shape
                    if shape != (900, 1440):
                        raise ValueError("unexpected canvas resolution")
                scale = 3 if key == "dense" else 1
                if shape != (height * scale, width * scale):
                    raise ValueError("unexpected control resolution")
            if image.shape != shape:
                raise ValueError("image size changed during sweep")
            # Frame zero is the entrance, outside the continuous orbit.
            if i:
                if key == "dense":
                    image = cv2.resize(
                        image, (width, height), interpolation=cv2.INTER_AREA
                    )
                frames.append(image)
        batches[key] = np.stack(frames)
    if np.array_equal(batches["before"], batches["current"]):
        raise ValueError("no effect from stabilization")
    if np.array_equal(batches["dense"][0], batches["dense"][-1]):
        raise ValueError("static control")
    result = {}
    for name, (x, y, w, h) in {
        "center": (448, 155, 545, 537),
        "frame": (0, 0, 1440, 900),
        "lower": (405, 734, 630, 160),
    }.items():
        crop = np.s_[
            :,
            round(y * height / 900) : round((y + h) * height / 900),
            round(x * width / 1440) : round((x + w) * width / 1440),
        ]
        result[name] = {
            key: residuals(batches[key][crop], batches["dense"][crop])
            for key in ("before", "current")
        }
    return result


def run(args, playwright):
    browser, page, errors = open_gallery(args, playwright)
    try:
        info = page.evaluate(SETUP, args.sku)
        if info["lod"] != 0 or not info["areaResolve"]:
            raise ValueError(f"incorrect setup {info}")
        args.output.mkdir(parents=True)
        for i in range(-1, 11):
            images = page.evaluate("(i)=>edgeSample(i)", i)
            for key in ("before", "current", "dense"):
                (args.output / f"{key}-{i + 1:02}.png").write_bytes(
                    base64.b64decode(images[key], validate=True)
                )
        if errors:
            raise RuntimeError(errors)
    finally:
        browser.close()
    report = {"setup": info, "room": args.room, "measurements": compare(args.output)}
    (args.output / "results.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room")
    parser.add_argument("sku")
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8765/")
    parser.add_argument("--three", type=Path)
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    parser.add_argument("--firefox", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("use a new output directory")
    args.url = args.url.rstrip("/") + "/"
    with sync_playwright() as playwright:
        run(args, playwright)


if __name__ == "__main__":
    main()
