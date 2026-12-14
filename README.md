# Frank Meisler 3D Store

An interactive 3D store of Frank Meisler fine art metal sculptures, rendered in
three.js at true scale. Every product from [frank-meisler.com](https://frank-meisler.com/)
appears in the gallery with its real dimensions, name and price, and a link back
to the product page.

Live site: https://jaher.github.io/frank-meisler-3d/

![Royal Lion sculpture on its pedestal](docs/screenshots/royal-lion.jpg)

## Screenshots

The gallery is modeled on the real Frank Meisler store in Old Jaffa: small
vaulted rooms with whitewashed plaster, kurkar stone archways, arched niches,
pedestals and drawer counters. The 310 unique models are spread across 18
topic rooms, connected by real adjoining archways you walk through — the next
room is preloaded, so there is no loading wait at the threshold. Windows on
the left look out on Old Jaffa; the panels on the right are accurate mirrors.

![Jerusalem spheres](docs/screenshots/jerusalem-spheres.jpg)

*Jerusalem spheres in the Jerusalem room. Single tap zooms to a piece,
double tap opens its specs; a max-price slider at the top hides models
above the chosen price.*

![Standing Camel sculpture](docs/screenshots/standing-camel.jpg)

*Standing Camel, in the Horses, Bulls & Desert room.*

![Motherhood sculpture](docs/screenshots/motherhood.jpg)

*Motherhood, in the Dogs, Cats & Primates room.*

![Lions of Judah candlesticks by the window](docs/screenshots/lions-of-judah.jpg)

*Lions of Judah candlesticks, with Old Jaffa outside the window.*

<img src="docs/screenshots/mobile.jpg" alt="Large Jerusalem Sphere on mobile" width="360">

*Mobile view: the Large Jerusalem Sphere, zoomed in.*

## Data

`data/catalog.json` — the full product catalog (599 catalog rows, 310 unique
models after de-duplicating the Russian-language listings) pulled from the
site's WooCommerce Store API: name, price, categories, images and product URL.
`dimensions_cm` is filled in by scraping each product page for its published
"H x W x L cm" line.

## Build

Pure static site (three.js via CDN import map). No build step. Pushing to `main`
deploys to GitHub Pages via `.github/workflows/pages.yml`.
