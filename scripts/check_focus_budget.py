"""Exercise mobile budget admission on actual Universal room models.

Run on an unchanged local tree. The harness attaches observers in the browser
response only. It drives renderer calls and advances the phase clock explicitly.
Numbers describe rendered sequence order, not display timing or OS memory.
"""

import argparse
import base64
import hashlib
import itertools
import json
import os
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urlsplit

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def check(d, case):
    rows = d["rows"]
    u = d["upload"]
    profile = d["profile"]
    if len(rows) != 41 or not profile["lowMem"]:
        raise ValueError("incomplete or desktop case")
    if case in ("cold", "warm") and bool(d["known"]) != (case == "warm"):
        raise ValueError("unexpected charged or uncharged initial state")
    if not u or u["alreadyBound"] or not u["buffers"] or not u["tex"]:
        raise ValueError("missing clean decode")
    if not rows[2]["active"] or len(rows[2]["active"]) < 3:
        raise ValueError("did not load an initial group")
    limit = profile["maxFullResVramBytes"]
    peak = max(r["vram"] for r in rows)
    if peak > limit:
        raise ValueError(f"peak {peak:,} B exceeds {limit:,} B by {peak - limit:,} B")
    for i, r in enumerate(rows):
        if r["gl"] or r["size"] > profile["maxFullResSkus"]:
            raise ValueError(f"GL or count limit failure at {i}")
        if set(r["pin"]) != set(r["active"]) or not set(r["active"]).issubset(
            r["keys"]
        ):
            raise ValueError(f"unprotected or dropped active mesh at {i}")
    first = rows[2]["active"]
    end = next(i for i in range(3, len(rows)) if rows[i]["active"] != first)
    if (
        rows[end - 1]["phase"] < 0.932999
        or rows[end]["phase"] != 1
        or rows[end]["active"]
    ):
        raise ValueError("dropped a member of the first group")
    start = end + 1
    if start != 19:
        raise ValueError("unexpected first group duration")
    target = rows[-1]["chosen"]
    if d["focus"] != ("B070" if case == "fit" else "SP34") or target != (
        "B070" if case in ("fit", "rapid") else "SP34"
    ):
        raise ValueError("wrong focus")
    if target not in rows[start]["active"] or rows[start]["phase"] != 0:
        raise ValueError("late focus or missing first frame")
    stop = next(
        i for i in range(start + 1, len(rows)) if target not in rows[i]["active"]
    )
    if (
        stop != 34
        or rows[stop - 1]["phase"] < 0.932999
        or rows[stop]["phase"] != 1
        or rows[-1]["chosenlevel"] != 0
        or rows[-1]["waiting"]
    ):
        raise ValueError("incomplete second group")
    for prev, row in itertools.pairwise(rows):
        if prev["active"] and (
            row["active"]
            and prev["active"] != row["active"]
            or not 0 <= row["phase"] - prev["phase"] <= 0.067001
        ):
            raise ValueError("skipped phase or member")
    for code, trace in d["uploads"].items():
        if trace["alreadyBound"]:
            raise ValueError(f"{code} already uploaded")
        if trace["decodedAt"] >= start:
            raise ValueError(f"{code} decode late")
        for key, count in (("bufferTransfers", "buffers"), ("textureTransfers", "tex")):
            expected = [start] * trace[count] if code == target else []
            if not trace[count] or trace[key] != expected:
                raise ValueError(f"early, missing or stale {key} for {code}")
    if not {d["focus"], target}.issubset(d["uploads"]):
        raise ValueError("missing upload observer")
    if rows[-1].get("pending") or rows[-1]["active"] or rows[-1]["pin"]:
        raise ValueError("unsettled admission")
    if case == "rapid":
        if d["second"] != {"v": True, "i": 6} or d["resolved"]["v"]:
            raise ValueError("second selection failed or stale selection won")
    elif case == "fit":
        if d["resolved"] != {"v": True, "i": 4} or rows[4]["level"]:
            raise ValueError("unnecessary focus hold")
    elif not d["resolved"]["v"] or max((r.get("pending") or 0) for r in rows) <= 0:
        raise ValueError("did not exercise estimated vs measured bytes")
    return {
        "case": case,
        "target": target,
        "first_group": first,
        "initial_bytes": rows[2]["vram"],
        "budget": profile["maxFullResVramBytes"],
        "pending_upload": max((r.get("pending") or 0) for r in rows),
        "known": d["known"],
        "peak": max(r["vram"] for r in rows),
        "start": start,
        "end": stop,
        "version": d["version"],
        "uploads": d["uploads"],
    }


EXPOSE = """
globalThis.pinTestLoader = {
 ensureFullResForContainer, setFocusedContainer, getMemoryProfile, enforceFullResBudget,
 updateModelStreaming, visibleResident, _fullResCache, getFullResVramBytes, known:key=>_measuredBytes.get(key)||0, count:()=>_inFlight
};
"""
SETUP = """async()=>{
 const a=galleryApp;
 a.walkthrough.enabled=false;
 a.walkthrough.glide=null;
 a._lastStreamAt=Infinity;
 await a.currentRoom.readyPromise;
 // Stop the automatic lens and turntable while keeping browser RAF active.
 a.animate=()=>{};
 window.paint=a.renderFrame.bind(a);
 a.renderFrame=()=>{};
 a.detailTransition.reset(null);
}"""


def check_images(output, case, rows):
    """Compare the fixed center of the displayed object across the handoff."""
    if any(r["camera"] != rows[17]["camera"] for r in rows[17:]):
        raise ValueError("camera moved during endpoint measurement")

    # Test the subject independently from background mirrors and peripheral props.
    def rgb(i):
        with Image.open(output / f"{case}-{i:02}.png") as im:
            return np.asarray(
                im.convert("RGB").crop((252, 100, 468, 372)), dtype=np.float32
            )

    before, low, mid, high = (rgb(i) for i in (17, 19, 26, 34))
    previous = float(np.max(abs(before - low)))
    changed = int(np.count_nonzero(np.max(abs(high - low), axis=2) > 10))
    phase = rows[26]["phase"]
    alpha = phase * phase * (3.0 - 2.0 * phase)
    error = float(np.max(abs(mid - ((1 - alpha) * low + alpha * high))))
    if previous > 1:
        raise ValueError("jump on first focus frame")
    if changed == 0:
        raise ValueError("no visible endpoint change")
    if error > 2:
        raise ValueError("midpoint outside the expected blend")
    return {
        "first_delta": previous,
        "pixels_over_10": changed,
        "mid_error": round(error, 4),
    }


def save_frames(a, case, d, frames):
    """Archive exact RGB witnesses and a readable progress strip."""
    browser = "Firefox" if a.firefox else "Chromium"
    names = {
        2: "Initial group",
        5: "First focus",
        17: "Before release",
        19: "Blend starts",
        26: "Mid-blend",
        34: "Full detail",
    }
    if set(map(int, frames)) != set(names):
        raise ValueError("missing image")
    sheet = Image.new("RGB", (1440, 1554), "#171921")
    caption = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 19)
    except OSError:
        font = ImageFont.load_default(size=18)
    caption.text(
        (13, 9),
        f"{browser}    {d['version']}    720 × 450    {case.upper()}    Universal Sculptures    |    Displayed phase follows the current group",
        fill="#f1e3bf",
        font=font,
    )
    for j, (i, label) in enumerate(names.items()):
        raw = base64.b64decode(frames[str(i)], validate=True)
        image = Image.open(BytesIO(raw)).convert("RGB")
        lo, hi = image.convert("L").getextrema()
        if image.size != (720, 450) or hi - lo < 20:
            raise ValueError("invalid or blank witness")
        (a.output / f"{case}-{i:02}.png").write_bytes(raw)
        x, y = 720 * (j % 2), 46 + 502 * (j // 2)
        r = d["rows"][i]
        caption.text(
            (x + 13, y + 9),
            f"{i:02}   {label}   |   {r['chosen'] if i > 2 else 'room'}   |   phase {r['phase']:.3f}   |   {r['vram'] / 1048576:.1f} MiB",
            fill="white",
            font=font,
        )
        sheet.paste(image, (x, y + 45))
    sheet.save(a.output / f"{case}.jpg", quality=96, subsampling=0)


def main():
    from playwright.sync_api import sync_playwright

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--three", type=Path, required=True)
    ap.add_argument("--firefox", action="store_true")
    ap.add_argument("--chromium", default="/usr/bin/chromium")
    a = ap.parse_args()
    a.output.mkdir(parents=True)
    hashes = {}
    errors = []
    failures = []
    summary = []

    def serve(route):
        u = urlsplit(route.request.url)
        name = unquote(u.path).lstrip("/") or "index.html"
        if ".." in Path(name).parts:
            return route.abort()
        if u.netloc == "cdn.jsdelivr.net" and name.startswith("npm/three@0.170.0/"):
            return route.fulfill(
                path=a.three / name.removeprefix("npm/three@0.170.0/"),
                headers={"Access-Control-Allow-Origin": "*"},
            )
        if u.netloc != "probe.local":
            return route.fulfill(status=204)
        f = a.root / name
        if not f.is_file():
            errors.append(f"Missing resource {name}")
            return route.fulfill(status=404)
        if name.endswith(".js") or f.name in ("SP34.glb", "B070.glb"):
            raw = f.read_bytes()
            hashes[name] = [len(raw), hashlib.sha256(raw).hexdigest()]
        if name == "js/models/glb-loader.js":
            s = raw.decode()
            start = s.index("function loadCachedFullResGltf(")
            at = s.index("scene.traverse(", start)
            s = (
                s[:at]
                + "globalThis.testUpload?.(skuKey,scene,pomHeightInfo);\n      "
                + s[at:]
                + EXPOSE
            )
            return route.fulfill(body=s, content_type="application/javascript")
        return route.fulfill(path=f)

    with sync_playwright() as pw:
        flags = ["--ignore-gpu-blocklist", "--enable-gpu", "--disable-dev-shm-usage"]
        if os.getenv("VK_ICD_FILENAMES"):
            flags += [
                "--use-gl=angle",
                "--use-angle=vulkan",
                "--enable-features=Vulkan",
                "--disable-vulkan-surface",
            ]
        else:
            flags += ["--enable-unsafe-swiftshader"]
        b = (
            pw.firefox.launch(
                headless=not bool(os.getenv("DISPLAY")),
                firefox_user_prefs={"webgl.force-enabled": True},
            )
            if a.firefox
            else pw.chromium.launch(executable_path=a.chromium, args=flags)
        )
        page = b.new_page(viewport={"width": 720, "height": 450})
        page.set_default_timeout(150000)
        page.route("**/*", serve)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        try:
            # Each case starts a fresh module graph and the same room stream.
            # A prior run must not prime costs or priorities for another.
            for case in ["cold", "fit", "warm", "rapid"]:
                page.goto(
                    "https://probe.local/?room=universal-sculptures",
                    wait_until="domcontentloaded",
                )
                page.wait_for_function(
                    "window.galleryApp?.isLoaded && galleryApp.scene.environment!=null"
                )
                page.evaluate(SETUP)
                page.wait_for_function("window.pinTestLoader.count()===0")
                data = page.evaluate(
                    Path(__file__)
                    .with_name("focus_budget.js")
                    .read_text()
                    .strip()
                    .rstrip(";"),
                    case,
                )
                frames = data.pop("frames")
                save_frames(a, case, data, frames)
                (a.output / f"{case}.json").write_text(json.dumps(data, indent=2))
                try:
                    result = check(data, case)
                    result["image"] = check_images(a.output, case, data["rows"])
                    summary.append(result)
                    print(
                        case,
                        summary[-1]["peak"],
                        summary[-1]["start"],
                        summary[-1]["end"],
                        flush=True,
                    )
                except (ValueError, StopIteration, TypeError, KeyError) as e:
                    failures.append([case, str(e)])
                    print(case, "FAIL", e, flush=True)
        finally:
            (a.output / "proof.json").write_text(
                json.dumps(
                    {
                        "hashes": hashes,
                        "summary": summary,
                        "errors": errors,
                        "failures": failures,
                    },
                    indent=2,
                )
            )
            b.close()
    if errors or failures:
        raise SystemExit("Focus budget check failed")


if __name__ == "__main__":
    main()
