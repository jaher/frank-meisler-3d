# Frank Meisler 3D Store

An interactive 3D store of Frank Meisler fine art metal sculptures, rendered in
three.js at true scale. Every product from [frank-meisler.com](https://frank-meisler.com/)
appears in the gallery with its real dimensions, name and price, and a link back
to the product page.

Live site: https://jaher.github.io/frank-meisler-3d/

## Data

`data/catalog.json` — the full product catalog (599 products) pulled from the
site's WooCommerce Store API: name, price, categories, images and product URL.
`dimensions_cm` is filled in by scraping each product page for its published
"H x W x L cm" line.

## Build

Pure static site (three.js via CDN import map). No build step. Pushing to `main`
deploys to GitHub Pages via `.github/workflows/pages.yml`.
