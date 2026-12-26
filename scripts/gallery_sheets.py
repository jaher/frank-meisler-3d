"""Label and validate gallery frames and make a separate contact sheet for each room."""

import argparse
import csv
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("source", type=Path)
cli.add_argument("output", type=Path)
cli.add_argument("state", choices=["before", "after", "current"])
cli.add_argument("note")
args = cli.parse_args()
font = ImageFont.truetype("DejaVuSans.ttf", 19)
small = ImageFont.truetype("DejaVuSans.ttf", 16)
title = ImageFont.truetype("DejaVuSerif.ttf", 26)
catalog = {
    p["sku"]: p["name"] for p in json.loads(Path("data/catalog.json").read_text())
}
classes = {
    r["sku"]: r["product_class"]
    for r in csv.DictReader(open("docs/pbr/current-inventory.csv"))
}
changes = {
    "A400": "open net and gold hoop",
    "A255": "rejoined line",
    "C100A": "lapis, satin eye and black nickel",
    "C100B": "lapis, satin eye and black nickel",
    "C005A": "onyx and black nickel",
    "D450": "rejoined support and scale",
    "D304": "hoof and lacquer",
    "X200": "openwork and ruby settings",
    "X210": "openwork and sapphire settings",
    "F080": "case scale",
    "F100": "case scale",
    "G010": "scale excluding candles",
    "G140": "scale excluding candles",
}
ink = "#19242e"
for manifest in sorted(args.source.glob("*/skus.json")):
    room = manifest.parent.name
    dest = args.output / room
    if (dest / "frames.json").exists():
        continue
    dest.mkdir(parents=True, exist_ok=True)
    label = room.replace("-", " ").title()
    products = [None] + json.loads(manifest.read_text())
    cols = min(4, math.ceil(math.sqrt(len(products))))
    sheet = Image.new(
        "RGB", (cols * 400, 86 + math.ceil(len(products) / cols) * 286), ink
    )
    draw = ImageDraw.Draw(sheet)
    draw.text((16, 10), label + "   /   " + args.state.upper(), font=title)
    draw.text((16, 49), args.note, font=font, fill="#efd299")
    rows = []
    for n, sku in enumerate(products):
        key = re.sub("[^a-zA-Z0-9_.-]", "_", sku) if sku else "_entrance"
        src = manifest.parent / (key + ".jpg")
        stamp = datetime.fromtimestamp(src.stat().st_mtime, UTC).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        name = "Gallery entrance" if not sku else sku + "   /   " + catalog[sku].title()
        im = Image.open(src).convert("RGB")
        dev = ImageStat.Stat(im.convert("L")).stddev[0]
        if dev < 3 or src.stat().st_size < 8000:
            raise RuntimeError(f"Check blank or truncated image {src}")
        frame = Image.new("RGB", (1440, 990), ink)
        d = ImageDraw.Draw(frame)
        d.text((24, 12), f"{label}   /   {name}", font=title)
        detail = classes.get(sku, "Wide view") + "   /   " + args.note
        if args.state != "before" and sku in changes:
            detail += "   /   " + changes[sku]
        d.text((24, 52), detail, font=font, fill="#efd299")
        d.text((1416, 15), args.state.upper(), anchor="ra", font=font, fill="#efd299")
        d.text((1416, 53), stamp, anchor="ra", font=small)
        frame.paste(im.resize((1440, 900), Image.Resampling.LANCZOS), (0, 90))
        path = dest / f"{stamp}-{args.state}-{key}.jpg"
        frame.save(path, quality=93, optimize=True)
        with Image.open(path) as check:
            check.load()
            assert check.size == frame.size and path.stat().st_size > 8000
        rows.append(
            dict(
                file=path.name,
                sku=sku,
                bytes=path.stat().st_size,
                scene_stddev=round(dev, 2),
            )
        )
        x, y = (n % cols) * 400, 86 + (n // cols) * 286
        sheet.paste(im.resize((396, 248), Image.Resampling.LANCZOS), (x + 2, y))
        draw.text((x + 10, y + 254), name[:38], font=small)
    sheet.save(dest / "overview.jpg", quality=90, optimize=True)
    (dest / "frames.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(room, len(rows), sum(i["bytes"] for i in rows), flush=True)
