"""Recheck PNG sequences and write two rows per room plus a visual overview."""

import argparse
import csv
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
from check_motion import check_image, check_sequence
from PIL import Image, ImageDraw, ImageFont


def read(path):
    return json.loads(path.read_text())


def inspect_take(path, setup, sheet, y):
    rows = read(path / "frames.json")
    boundary = check_sequence(rows, setup["steps"], len(setup["codes"]))
    if boundary != read(path / "boundary.json"):
        raise ValueError(f"{path} boundary mismatch")
    digest = sha256()
    previous = None
    still = []
    moving = []
    indices = [0, 3 + (setup["steps"] - 1) // 2, len(rows) - 1]
    if len(list(path.glob("*.png"))) != len(rows):
        raise ValueError(f"{path} wrong frame count")
    for i, row in enumerate(rows):
        f = path / f"{i:03d}.png"
        if f.stat().st_size != row["bytes"]:
            raise ValueError(f"{f} byte count")
        digest.update(f.read_bytes())
        with Image.open(f) as image:
            rgb = image.convert("RGB")
            frame = np.asarray(rgb)
            check_image(frame)
            if i in indices:
                x = 16 + indices.index(i) * 696
                label(
                    sheet,
                    x,
                    y,
                    f"{path.name.upper()}    /    {i:02d}    /    {len(row['active'])} blending",
                )
                rgb.thumbnail((680, 425), Image.Resampling.LANCZOS)
                sheet.paste(rgb, (x, y + 37))
        if previous is not None:
            delta = np.abs(frame.astype(np.int16) - previous)
            peak = int(delta.max())
            pixels = int((delta.max(axis=2) > 10).sum())
            mean = round(float(delta.mean()), 6)
            if (peak, pixels, mean) != (
                row["peak"],
                row["pixels_over_10"],
                row["mean_abs"],
            ):
                raise ValueError(f"{f} frame difference mismatch")
            (still if row["t"] == rows[i - 1]["t"] else moving).append(
                (peak, pixels, mean)
            )
        previous = frame
    return dict(
        room=setup["room"],
        subject=setup["sku"],
        take=path.name,
        utc=setup["utc"],
        version=setup["version"],
        browser=setup["browser"],
        msaa=setup["samples"],
        smaa=setup["smaa"],
        anisotropy=setup["anisotropy"],
        dpr=setup["dpr"],
        frames=len(rows),
        width=frame.shape[1],
        height=frame.shape[0],
        png_bytes=sum(r["bytes"] for r in rows),
        png_stream_sha256=digest.hexdigest(),
        blend_frames=sum(bool(r["active"]) for r in rows),
        hold_peak=max(v[0] for v in still),
        hold_max_pixels_over_10=max(v[1] for v in still),
        moving_max_mean_abs=max(v[2] for v in moving),
        **{
            k: " ".join(map(str, v)) if isinstance(v, list) else v
            for k, v in boundary.items()
        },
        visual_review="OPEN",
    )


def label(sheet, x, y, text, size=20):
    ImageDraw.Draw(sheet).text(
        (x, y), text, font=ImageFont.truetype("DejaVuSans.ttf", size), fill="#e7edec"
    )


def summarize(folder, output):
    meta = read(folder / "setup.json")
    if meta["room"] != folder.name or meta["sku"] not in meta["codes"]:
        raise ValueError(f"{folder} metadata mismatch")
    sheet = Image.new("RGB", (2104, 1050), "#14212a")
    label(
        sheet,
        16,
        12,
        f"{folder.name.replace('-', ' ').title()}    /    {meta['sku']}    /    current    /    {meta['utc'][:19]} UTC    /    {meta['version']}",
        30,
    )
    rows = [
        inspect_take(folder / kind, meta, sheet, 70 + 480 * i)
        for i, kind in enumerate(("walk", "orbit"))
    ]
    if rows[0]["pom_steps"] != rows[1]["pom_steps"]:
        raise ValueError("parallax budget changed between takes")
    file = output / f"{folder.name}.jpg"
    sheet.save(file, quality=92, subsampling=0)
    with Image.open(file) as image:
        check_image(np.asarray(image))
    for row in rows:
        row.update(overview=file.name, overview_bytes=file.stat().st_size)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for folder in sorted(args.source.iterdir()):
        if folder.is_dir():
            rows.extend(summarize(folder, args.output))
            print(folder.name, flush=True)
    if not rows or len({r["version"] for r in rows}) != 1:
        raise ValueError("empty or mixed releases")
    with (args.output / "takes.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
