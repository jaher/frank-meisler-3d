"""Compare stand assignments in Firefox and Chromium using real catalog data.

Run with Playwright's Firefox and Chromium installed. Pass --three /path/to/three
to serve the pinned Three.js package offline.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://localhost"
SCENE = """
async () => {
  const {loadCatalog} = await import('./js/catalog.js');
  const {computeBoutiqueLayout} = await import('./js/gallery.js');
  const {byRoom} = await loadCatalog('layout');
  const results = {};
  for (const [room, products] of byRoom) {
    const {displayPlacements, wallPlacements} = computeBoutiqueLayout(room, products);
    const positions = {};
    for (const item of [...displayPlacements, ...wallPlacements]) {
      const {x, y, z, yaw, product, kind, fixtureKey} = item;
      if (positions[product.sku]) throw Error('Duplicate ' + product.sku);
      positions[product.sku] = [kind || 'wall', fixtureKey, ...[x,y,z,yaw].map(
        value => +value.toFixed(6))];
    }
    if (Object.keys(positions).length !== products.length) throw Error(room);
    results[room] = positions;
  }
  return results;
}
"""


def measure(browser, three):
    page = browser.new_page()
    html = (ROOT / "index.html").read_text()
    imports = re.search(r'<script type="importmap">.*?</script>', html, re.S)[0]

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/":
            route.fulfill(body=imports, content_type="text/html")
        elif path == "/js/gallery.js":
            # Expose the pure layout function only inside this test.
            code = (ROOT / "js/gallery.js").read_text()
            route.fulfill(body=code + "\nexport {computeBoutiqueLayout}",
                          content_type="text/javascript")
        else:
            file = (ROOT / path.lstrip("/")).resolve()
            if not file.is_relative_to(ROOT) or not file.is_file():
                route.abort()
            else:
                route.fulfill(path=file)

    page.route(ORIGIN + "/**", serve)
    if three:
        page.route("https://cdn.jsdelivr.net/npm/three@0.170.0/**", lambda r:
                   r.fulfill(path=three / r.request.url.split("0.170.0/")[1],
                             headers={"Access-Control-Allow-Origin": "*"}))
    page.goto(ORIGIN)
    return page.evaluate(SCENE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--three", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = {}
    with sync_playwright() as p:
        for engine in (p.firefox, p.chromium):
            options = {}
            if engine.name == "chromium" and shutil.which("chromium"):
                options["executable_path"] = shutil.which("chromium")
            browser = engine.launch(**options)
            data[engine.name] = measure(browser, args.three)
            browser.close()
    if args.output:
        args.output.write_text(json.dumps(data, indent=2))
    ff, chrome = data["firefox"], data["chromium"]
    mismatches = [(room, sku) for room in ff for sku in ff[room]
                  if ff[room][sku] != chrome[room].get(sku)]
    count = sum(map(len, ff.values()))
    print(f"{len(ff)} rooms, {count} products, {len(mismatches)} layout mismatches")
    if not count or ff != chrome:
        raise SystemExit(str(mismatches))


if __name__ == "__main__":
    main()
