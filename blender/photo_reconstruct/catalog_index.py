"""
Catalog Metadata, Reference Photo Discovery, and Material Profile Classification
for all 310 unique Frank Meisler products across all 14 gallery rooms.
"""

import glob
import json
import os
import re

CATALOG_PATH = "/workspace/data/catalog.json"
MODELS_ROOT = "/workspace/models"
SCRATCH_ROOT = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
REFS_ROOT = os.path.join(SCRATCH_ROOT, "refs")
COMPARE_V2_ROOT = os.path.join(SCRATCH_ROOT, "compare_v2")
WORK_ROOT = os.path.join(SCRATCH_ROOT, "reconstruct_work")


def sku_to_filename(sku):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(sku).strip())


def classify_material_profile(room, sku, name, desc):
    """Return physical PBR calibration profile based on authentic product materials."""
    s = str(sku).upper()
    text = f"{name} {desc}".lower()

    if s == "G1":
        return "clear_glass"
    if s == "Z":
        return "gold_plaque"
    if s.startswith("WA-"):
        return "wall_relief"
    if s in ("C230", "Q") or ("book" in text and "vistula" in text):
        return "book_matte"
    if s in ("MM-001", "MM-003") or ("concrete" in text and s != "MM-004"):
        return "concrete"
    if s == "MM-004":
        return "concrete_metal_mix"
    if s == "D332":
        return "lacquer_matte_black"
    if s in ("D100-W", "DA150-W", "D333") or "ceramic" in text or "porcelain" in text:
        return "ceramic_white"
    if s in ("D304", "D512-O", "DA100-BL", "DA130-G") or room == "color":
        return "lacquer_gloss"
    if s in ("M03A", "M03B"):
        return "tall_stone_pedestal_metal"
    if s in ("B040", "G010", "G070", "G110", "G120", "G140"):
        return "candlesticks_wax_metal"
    if s in ("P050B", "P060B", "P050A", "P060A", "C005A", "C100A", "C100B"):
        return "dark_metal"
    if s in (
        "B420", "G100", "G090", "A090", "A095", "A100", "B080", "B120", "A280", "A430",
        "D435", "D490", "B100", "S16A", "P045", "A220", "A380", "P010", "B140", "B470",
        "B300", "B035", "B320", "A070", "A060", "D530", "N070", "D436", "D090", "A130",
        "A260", "A255", "A400", "A250", "B280", "A310", "B280-1", "A110", "E150", "A035", "B130",
        "P190", "A270", "A080", "A080-1",
        # Pass 3 granite/marble plinth upgrades across rooms
        "SP-KS", "UAE-1", "UAE-2", "G150", "G160", "L020", "L050", "L120", "B370",
    ):
        return "marble_base_metal"
    if s in ("SP89", "SP01"):
        return "stone_plaque_metal"
    if room == "mezuzahs":
        return "stone_wood_metal"
    return "metal_classic"


def get_room_tasks(room):
    """Return ordered list of reconstruction task dicts for every GLB in `room`."""
    cat = json.load(open(CATALOG_PATH))
    by_fn = {}
    for p in cat:
        sku = str(p.get("sku", "")).strip()
        if not sku:
            continue
        fn = sku_to_filename(sku)
        if fn not in by_fn or len(p.get("images") or []) > len(by_fn[fn].get("images") or []):
            by_fn[fn] = p

    rdir = os.path.join(MODELS_ROOT, room)
    glbs = sorted(f[:-4] for f in os.listdir(rdir) if f.endswith(".glb"))
    tasks = []
    for fn in glbs:
        p = by_fn.get(fn)
        sku = str(p["sku"]).strip() if p else fn
        name = p.get("name", sku) if p else sku
        desc = p.get("description", "") if p else ""
        dims = (p.get("dimensions_cm") or {}) if p else {}
        dims_cm = {
            "height": float(dims.get("height") or 20.0),
            "width": float(dims.get("width") or 15.0),
            "length": float(dims.get("length") or 12.0),
        }

        # Find downloaded primary reference photo
        hits = sorted(glob.glob(os.path.join(REFS_ROOT, room, sku, "00.*")))
        if not hits:
            hits = sorted(glob.glob(os.path.join(REFS_ROOT, "*", sku, "00.*")))
        ref_photo = hits[0] if hits else None

        profile = classify_material_profile(room, sku, name, desc)
        tasks.append({
            "room": room,
            "sku": sku,
            "fname": fn,
            "name": name,
            "dims_cm": dims_cm,
            "ref_photo": ref_photo,
            "profile": profile,
            "is_wall": profile == "wall_relief",
            "out_glb": os.path.join(rdir, f"{fn}.glb"),
            "compare_png": os.path.join(COMPARE_V2_ROOT, room, f"{fn}.png"),
            "work_dir": os.path.join(WORK_ROOT, room, fn),
        })
    return tasks
