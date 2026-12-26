"""Exercise the live Firefox WebGL gallery and verify actual download sizes against this checkout.
Run from the project root with a local server on port 8765 or set --url.
"""

import argparse
import hashlib
import json
import re
from playwright.sync_api import sync_playwright

from PIL import Image, ImageStat
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
parser.add_argument("--url", default="http://127.0.0.1:8765/")
group = parser.add_mutually_exclusive_group()
group.add_argument("--models", nargs="*", type=Path)
group.add_argument("--all-models", action="store_true",
                   help="Check both complete model trees and hash each response (HTTPS or localhost).")
args = parser.parse_args()
out = args.out
out.mkdir(parents=True, exist_ok=True)
base = args.url.rstrip("/") + "/"
models = args.models or [
    Path(folder) / file
    for folder in ["models", "models_lod"]
    for file in ["jewellery/C100A.glb", "jewellery/X210.glb"]
]
if args.all_models:
    full, reduced = [
        {p.relative_to(folder) for p in Path(folder).rglob("*.glb")}
        for folder in ("models", "models_lod")
    ]
    if full != reduced or not full:
        raise ValueError(f"Missing models or unmatched levels: {full ^ reduced}")
    models = [Path(folder) / name for folder in ("models", "models_lod") for name in sorted(full)]
assets = [f.as_posix() for f in models] + [
    "assets/lighting/studio_small_08_1k.hdr",
    "data/catalog.json",
]
version = re.search(r"ASSET_VERSION = '([^']+)'", Path("js/main.js").read_text()).group(
    1
)
with sync_playwright() as pw:
    b = pw.firefox.launch(
        headless=False,
        firefox_user_prefs={"webgl.force-enabled": True, "webgl.disabled": False},
    )
    t = b.new_page(viewport={"width": 1056, "height": 716})
    errors = []

    def log(m):
        if m.type == "error" or "HDR illumination" in m.text or "fallback" in m.text:
            print(m.type, m.text[:600], flush=True)
            if m.type == "error" or "HDR illumination" in m.text:
                errors.append(m.text)

    t.on("console", log)
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.on(
        "response",
        lambda r: (
            errors.append(r.url) if r.status >= 400 and r.url.startswith(base) else None
        ),
    )
    t.set_default_timeout(300000)
    t.goto(base + "?room=jewellery", wait_until="domcontentloaded")
    t.wait_for_function("window.galleryApp?.isLoaded")
    facts = t.evaluate(
        """()=>{const a=galleryApp,g=a.renderer.getContext();return [a.getAssetVersion(),navigator.userAgent,g.getParameter(g.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? g.RENDERER),a.catalog.items.length,a.currentRoom.interactables.length,!!a.scene.environment]}"""
    )
    print("loaded", facts, flush=True)
    assert facts[0] == version and facts[3:] == [307, 56, True]

    def snap(n):
        path = out / (n + ".png")
        t.screenshot(path=path, timeout=180000)
        dev = ImageStat.Stat(
            Image.open(path).convert("L").crop((50, 110, 1000, 595))
        ).stddev[0]
        print(n, path.stat().st_size, dev, flush=True)
        assert dev > 4 and path.stat().st_size > 10000

    t.wait_for_timeout(1700)
    snap("entrance")
    t.evaluate(
        """()=>{const a=galleryApp;a.setMaxPrice(1);if(!a.currentRoom.interactables.some(e=>e.priceHidden))throw Error('filter');a.setMaxPrice(Infinity);a.zoomToEntry(a.currentRoom.interactables.find(e=>e.product.sku==='C100A'));}"""
    )
    t.wait_for_function(
        "!galleryApp.walkthrough.glide && galleryApp.focusedEntry?.sculpture.userData.lodLevel===0 && Math.abs(galleryApp.camera.fov-galleryApp.targetFov)<0.11"
    )
    snap("nickel")
    t.evaluate("galleryApp.enterReviewMode({scopeRoomId:'jewellery',startSku:'X210'})")
    t.wait_for_function(
        "galleryApp.reviewMode.active && galleryApp.reviewMode.getStatus().lodLevel===0"
    )
    t.wait_for_timeout(1600)
    print(t.evaluate("galleryApp.reviewMode.getStatus()"))
    snap("stand")
    t.evaluate("galleryApp.exitReviewMode()")
    if args.all_models:
        assert len(models) == 2 * facts[3], "Both tiers required for every catalog model"
    files = t.evaluate(
        """async ({names, hash}) => {
            const rows = [];
            // Limit simultaneous downloads and release each buffer after hashing.
            let next = 0;
            async function fetchNext() {
                while (next < names.length) {
                    const index = next++, path = names[index];
                    const response = await fetch(path + '?v=' + galleryApp.getAssetVersion());
                    const data = await response.arrayBuffer();
                    let digest = null;
                    if (hash) {
                        const bytes = await crypto.subtle.digest('SHA-256', data);
                        digest = Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2,'0')).join('');
                    }
                    rows[index] = {path, status:response.status, bytes:data.byteLength, digest};
                }
            }
            await Promise.all(Array.from({length:6}, fetchNext));
            return rows;
        }""",
        {"names": assets, "hash": args.all_models},
    )
    failures = []
    for row in files:
        path = Path(row["path"])
        if row["status"] != 200 or path.stat().st_size != row["bytes"]:
            failures.append(row["path"])
        elif args.all_models and hashlib.sha256(path.read_bytes()).hexdigest() != row["digest"]:
            failures.append(row["path"])
    report = dict(version=version, base=base, browser=facts[1], files=files,
                  errors=errors, mismatches=failures)
    (out / "downloads.json").write_text(json.dumps(report, indent=2) + "\n")
    print("responses", len(files), "bytes", sum(r["bytes"] for r in files),
          "mismatches", failures, "browser errors", errors, flush=True)
    if len(files) != len(assets) or failures:
        raise RuntimeError("Download verification failed. Inspect downloads.json.")
    assert not errors
    b.close()
