#!/usr/bin/env python3
"""Create a triage CSV from a comparison run. Metrics cannot certify fidelity."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from cache_references import canonical_catalog


def foreground(path, tolerance):
    with Image.open(path) as raw:
        image = ImageOps.exif_transpose(raw).convert('RGBA')
    image.thumbnail((500, 500))
    white = Image.new('RGB', image.size, 'white')
    white.paste(image, (0, 0), image)
    rgb = np.asarray(white).astype(np.float32)
    h, w = rgb.shape[:2]
    sides = [rgb[:4], rgb[-4:], rgb[:, :4], rgb[:, -4:]]
    background = np.median(np.vstack([s.reshape(-1, 3) for s in sides]), axis=0)
    mask = (np.abs(rgb - background).max(-1) > tolerance).astype('uint8')
    border = np.mean([mask[:4].mean(), mask[-4:].mean(), mask[:, :4].mean(), mask[:, -4:].mean()])
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = stats[:, cv2.CC_STAT_AREA] > .0005 * w * h
    keep[0] = False
    mask = keep[labels].astype('uint8')
    y, x = np.where(mask)
    if not len(y):
        raise ValueError(f'No foreground detected for {path}')
    color = rgb[y, x]
    gray = color.mean(axis=-1)
    crop = mask[y.min():y.max() + 1, x.min():x.max() + 1]
    canvas = np.zeros((240, 240), dtype='uint8')
    scale = 240 / max(crop.shape)
    width, height = [max(1, round(n * scale)) for n in reversed(crop.shape)]
    dx, dy = (240 - width) // 2, (240 - height) // 2
    canvas[dy:dy + height, dx:dx + width] = cv2.resize(crop, (width, height))
    return dict(mask=canvas, border=border, gray=round(float(np.median(gray))),
                near_white=round((color.min(axis=-1) >= 245).mean(), 3),
                spread=round(np.quantile(gray, .90) - np.quantile(gray, .10)))


def measure(run, product):
    sku = product['_canonicalSku']
    path = run.parent / f'{sku}-00{Path(product["images"][0]).suffix}'
    reference = foreground(path, 34)
    views = [foreground(run / 'renders' / f'{sku}-{v}.png', 10) for v in ('front', 'side')]
    overlap = []
    for view in views:
        a, b = view['mask'], reference['mask']
        overlap.append(round((a & b).sum() / (a | b).sum(), 3))
    with Image.open(path) as image:
        width, height = image.size
    data = json.loads((run / 'renders' / f'{sku}.json').read_text())
    return dict(room=product['_roomId'], sku=sku, id=product['id'], version=data['version'],
                dimensions_source=product['dimensions_source'], catalog_views=len(product['images']),
                photo_pixels=f'{width}x{height}', photo_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                border_fraction=round(reference['border'], 3), front_iou=overlap[0], side_iou=overlap[1],
                best_iou=max(overlap), photo_gray=reference['gray'], front_gray=views[0]['gray'],
                delta_gray=views[0]['gray'] - reference['gray'], photo_spread=reference['spread'],
                front_spread=views[0]['spread'], photo_near_white=reference['near_white'],
                front_near_white=views[0]['near_white'], photo_url=product['images'][0], page=product['url'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    rows = [measure(args.run, p) for p in canonical_catalog()]
    rows.sort(key=lambda row: (row['room'], row['sku']))
    with args.output.open('w', newline='') as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
