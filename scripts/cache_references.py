#!/usr/bin/env python3
"""Cache public catalog images for local comparisons only. Requires Node 22, requests and Pillow."""
import argparse
import hashlib
import json
import re
import subprocess
import time
import urllib.robotparser
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'https://frank-meisler.com'
AGENT = 'LocalGalleryReview/1.0'


def canonical_catalog():
    """Run the actual SKU normalizer, bilingual de-duplicator and room assignment."""
    source = """
    import {loadCatalog} from './js/catalog.js'
    import {readFileSync} from 'node:fs'
    const data = readFileSync('./data/catalog.json', 'utf8')
    global.fetch = async () => new Response(data)
    console.log(JSON.stringify((await loadCatalog('review')).items))
    """
    return json.loads(subprocess.check_output(
        ['node', '--input-type=module', '-e', source], cwd=ROOT))


def reconcile(session, robots, cache, products):
    """Record live differences without editing the production catalog."""
    local = json.loads((ROOT / 'data/catalog.json').read_text())
    local_ids = {p['id'] for p in local}
    live = {}
    page = 1
    while True:
        url = f'{ORIGIN}/wp-json/wc/store/v1/products?per_page=100&page={page}'
        if not robots.can_fetch(AGENT, url):
            raise RuntimeError('Store API disallowed by robots.txt')
        time.sleep(max(1, robots.crawl_delay(AGENT) or 0))
        response = session.get(url, timeout=45, allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200:
            raise RuntimeError('Unexpected Store API redirect')
        for item in response.json():
            live[item['id']] = dict(sku=item['sku'], images=[i['src'] for i in item['images']])
        if page >= int(response.headers['X-WP-TotalPages']):
            break
        page += 1
    if len(live) != int(response.headers['X-WP-Total']):
        raise RuntimeError('Store pagination changed during reconciliation')
    report = {
        'total': len(live),
        'missing_ids': sorted(local_ids - live.keys()),
        'additional_rows': {i: dict(sku=live[i]['sku'], views=len(live[i]['images']))
                            for i in sorted(live.keys() - local_ids)},
        'changed_images': {p['id']: live[p['id']]['images'] for p in local
                           if p['id'] in live and p['images'] != live[p['id']]['images']},
    }
    (cache / 'reconciliation.json').write_text(json.dumps(report, indent=2))
    for product in products:
        remote = live.get(product['id'])
        if remote and remote['sku'] == product['sku']:
            # Never replace or reorder the catalog references.
            product['images'].extend(url for url in remote['images'] if url not in product['images'])


def metadata(path):
    with Image.open(path) as image:
        image.load()
        return dict(width=image.width, height=image.height, format=image.format,
                    frames=getattr(image, 'n_frames', 1), bytes=path.stat().st_size,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=Path('/tmp/meisler-refs'))
    parser.add_argument('--fetch', action='store_true', help='Download missing public images')
    parser.add_argument('--all-views', action='store_true', help='Include supplementary images')
    parser.add_argument('--reconcile', action='store_true',
                        help='Check all live IDs and include additional views of existing SKUs')
    args = parser.parse_args()
    if args.reconcile and not (args.fetch and args.all_views):
        parser.error('--reconcile requires --fetch --all-views')
    cache = args.cache.resolve()
    if cache == ROOT or ROOT in cache.parents:
        parser.error('Keep official photo references outside the repository')
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    products = canonical_catalog()
    (cache / 'canonical.json').write_text(json.dumps(products))
    session = requests.Session()
    session.headers['User-Agent'] = AGENT
    robots = urllib.robotparser.RobotFileParser()
    if args.fetch:
        response = session.get(ORIGIN + '/robots.txt', timeout=15, allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200:
            raise RuntimeError('Cannot check robots.txt')
        robots.parse(response.text.splitlines())
    if args.reconcile:
        reconcile(session, robots, cache, products)
    views = sorted((index, p['_canonicalSku'], p['id'], url) for p in products
                   for index, url in enumerate(p['images']) if args.all_views or index == 0)
    by_url = {}
    manifest = []
    for index, sku, product_id, url in views:
        if not re.fullmatch('[A-Z0-9-]+', sku) or not re.fullmatch(
                re.escape(ORIGIN) + r'/wp-content/uploads/[0-9]{4}/[0-9]{2}/[^/?#]+\.(jpg|png|gif|webp)', url):
            raise ValueError((sku, url))
        path = cache / f'{sku}-{index:02}{Path(url).suffix}'
        entry = dict(id=product_id, sku=sku, view=index, url=url, path=path.name)
        manifest.append(entry)
        try:
            if not path.exists() and url in by_url:
                path.hardlink_to(by_url[url])
            if not path.exists() and args.fetch and robots.can_fetch(AGENT, url):
                time.sleep(max(0.25, robots.crawl_delay(AGENT) or 0))
                response = session.get(url, timeout=35, allow_redirects=False)
                if response.status_code in (401, 403, 429):
                    raise RuntimeError(f'Server denied request ({response.status_code}), stopping')
                response.raise_for_status()
                if response.status_code != 200 or not response.headers.get('Content-Type', '').startswith('image/'):
                    raise ValueError(f'Unexpected content at {url}')
                tmp = path.with_suffix('.part')
                tmp.write_bytes(response.content)
                entry.update(metadata(tmp))
                tmp.replace(path)
            else:
                entry.update(metadata(path))
            by_url[url] = path
        except (OSError, ValueError) as error:
            entry['error'] = str(error)
            print(f'{sku} view {index}: {error}', flush=True)
        if len(manifest) % 25 == 0 or len(manifest) == len(views):
            print(f'{len(manifest)}/{len(views)}, {len(by_url)} unique images available', flush=True)
            tmp = cache / 'manifest.tmp'
            tmp.write_text(json.dumps(manifest, indent=2))
            tmp.replace(cache / 'manifest.json')
    if any('error' in row for row in manifest):
        raise SystemExit('Incomplete photo coverage. Check manifest.json.')


if __name__ == '__main__':
    main()
