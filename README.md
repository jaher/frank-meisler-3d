# Frank Meisler 3D Store

An interactive 3D store of Frank Meisler fine art metal sculptures, rendered in
three.js at true scale. Every product from [frank-meisler.com](https://frank-meisler.com/)
appears in the gallery with its real dimensions, name and price, and a link back
to the product page.

Live site: https://jaher.github.io/frank-meisler-3d/

![Jerusalem room, looking through the stone archway into the Mezuzahs room](docs/screenshots/jerusalem-room.jpg)

## Screenshots

The gallery is modeled on the real Frank Meisler store in Old Jaffa: small
vaulted rooms with whitewashed plaster, kurkar stone archways, arched niches,
pedestals and drawer counters. The 310 unique models are spread across 18
topic rooms, connected by real adjoining archways you walk through — the next
room is preloaded, so there is no loading wait at the threshold. Windows on
the left look out on Old Jaffa; the panels on the right are accurate mirrors.

![Through the archway into the next room](docs/screenshots/archway-next-room.jpg)

*Walking through the doorless stone archway into the next room.*

![Sculptures on pedestals at true scale](docs/screenshots/pedestal-closeup.jpg)

*Models at true scale on pedestals, with plaques. Single tap zooms,
double tap opens the specs; a max-price slider at the top hides models
above the chosen price.*

<img src="docs/screenshots/mobile.jpg" alt="Mobile view" width="360">

*Mobile view, with touch controls.*

## Data

`data/catalog.json` — the full product catalog (599 catalog rows, 310 unique
models after de-duplicating the Russian-language listings) pulled from the
site's WooCommerce Store API: name, price, categories, images and product URL.
`dimensions_cm` is filled in by scraping each product page for its published
"H x W x L cm" line.

## Build

Pure static site (three.js via CDN import map). No build step. Pushing to `main`
deploys to GitHub Pages via `.github/workflows/pages.yml`.
