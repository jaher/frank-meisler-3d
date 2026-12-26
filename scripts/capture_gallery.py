"""Capture all in-gallery focus views and entrances. Run against a local static server."""

import argparse
import base64
import json
import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("--url", default="http://127.0.0.1:8765/")
parser.add_argument("--rooms", nargs="+")
parser.add_argument(
    "--three", type=Path, help="local three@0.170.0 installation for offline capture"
)
parser.add_argument("--firefox", action="store_true")
parser.add_argument("--resume", action="store_true")
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
errors = []


def capture(page, target, sku=None):
    result = page.evaluate(
        """async sku=>{
      const app=window.galleryApp;
      if(sku){
        const e=app.currentRoom.interactables.find(e=>e.product.sku===sku);
        app.focusedEntry=e;
        await app.ensureFullResForEntry(e);
        if(e.sculpture.userData.lodLevel!==0) throw Error('No full model: '+sku);
        app.walkthrough.teleportTo(e.focusPos,e.focusTarget);
        app.camera.fov=app.targetFov=app.getZoomFovForEntry(e);
        app.updateFocusOffset();
        app.camera.updateProjectionMatrix();
      }
      app.renderer.shadowMap.needsUpdate=true;
      app.renderFrame();
      return app.canvas.toDataURL('image/jpeg',0.96).split(',')[1];
    }""",
        sku,
    )
    target.write_bytes(base64.b64decode(result))


with sync_playwright() as p:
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
        browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=flags)
    page = browser.new_page(viewport=dict(width=1280, height=800))
    page.set_default_timeout(150000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "console",
        lambda m: (
            print(m.type, m.text[:350], flush=True) if m.type == "error" else None
        ),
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
        args.url + "?room=" + (args.rooms or ["jewellery"])[0],
        wait_until="domcontentloaded",
    )
    page.wait_for_function("window.galleryApp?.isLoaded")
    print(
        browser.version,
        page.evaluate("""()=>{
        const g=galleryApp.renderer.getContext();
        return g.getParameter(g.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)
    }"""),
        flush=True,
    )
    for room in args.rooms or page.evaluate("[...galleryApp.catalog.byRoom.keys()]"):
        root = args.output / room
        root.mkdir(exist_ok=True)
        skus = page.evaluate(
            """async room=>{
          const a=galleryApp;
          if(a.activeRoomId!==room) a.loadRoom(room);
          await a.currentRoom.readyPromise;
          return a.currentRoom.interactables.map(e=>{
            if(!e.sculpture.userData.glbLoaded)throw Error('Missing '+e.product.sku);
            return e.product.sku;
          })
        }""",
            room,
        )
        page.wait_for_timeout(600)
        print(room, len(skus), flush=True)
        capture(page, root / "_entrance.jpg")
        for sku in skus:
            target = root / (re.sub("[^a-zA-Z0-9_.-]", "_", sku) + ".jpg")
            if not (args.resume and target.exists()):
                capture(page, target, sku)
        (root / "skus.json").write_text(json.dumps(skus))
    browser.close()
    if errors:
        raise RuntimeError(errors)
