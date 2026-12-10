#!/usr/bin/env python3
"""
Overnight Master Nano Banana 3 Integration Engine for All Remaining 293 Unique SKUs (14 Rooms).

Handles all 4 reconstruction classes cleanly and resumably into an isolated staging directory
so /workspace stays clean between per-room visual QC, Chromium verification, and git commits:
  1. sphere             : 5 remaining Jerusalem photo-spheres (K010, K020-2, K150, K200, K200-2)
  2. jewellery_openwork : 48 openwork jewellery medallions/pendants/key-holders
  3. sculpt_project     : ~187 high-IoU (>= 0.88) v3_sculpt 3D sculptures (NB3 photo + height UV projection)
  4. sculpt_hy3d        : ~53 lower-IoU (< 0.88) or low-res (< 700px) SKUs (Hunyuan3D rebuild from
                          enhanced_photo + automatic IoU gate + NB3 height UV projection)

Usage (run with ai3d_venv python):
  $AI3D_PY /workspace/blender/photo_reconstruct/integrate_nb3_all.py --mode status
  $AI3D_PY /workspace/blender/photo_reconstruct/integrate_nb3_all.py --mode process-fast --workers 4
  $AI3D_PY /workspace/blender/photo_reconstruct/integrate_nb3_all.py --mode process-hy3d --workers 2 --threads 8
  $AI3D_PY /workspace/blender/photo_reconstruct/integrate_nb3_all.py --mode contact-sheet --room gulf
  $AI3D_PY /workspace/blender/photo_reconstruct/integrate_nb3_all.py --mode apply-room --room gulf --next-ver 20261208-53
"""

import argparse
import concurrent.futures
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import types

sys.path.insert(0, "/workspace")

import numpy as np
from PIL import Image, ImageDraw

from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.photo_reconstruct.nb3_qc import inspect_and_normalize_nb3_set

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
RUN_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all"
ALL_NB3_DIR = "/workspace/meisler-nanobanana/all"
STAGED_DIR = os.path.join(RUN_SCRATCH, "staged")
CMP_DIR = os.path.join(RUN_SCRATCH, "compare")
WORK_DIR = os.path.join(RUN_SCRATCH, "work")
BACKUP_DIR = os.path.join(RUN_SCRATCH, "backups")
LEDGER_DIR = os.path.join(RUN_SCRATCH, "ledger_items")

BLENDER_BIN = "/blender/blender-5.2.2-linux-arm64/blender"
EXPORT_PBR_SCRIPT = "/workspace/blender/photo_reconstruct/blender_export_pbr.py"
JEWEL_NB3_SCRIPT = "/workspace/blender/rooms/jewellery/build_jewellery_nb3.py"

ALL_ROOMS = [
    "gulf",
    "special",
    "color",
    "modern",
    "jerusalem",
    "candlesticks",
    "mezuzahs",
    "jewish-artifact",
    "klezmers",
    "jewish-figures",
    "professions",
    "universal-sculptures",
    "jewellery",
    "animals",
]

BATCH1_DONE = {
    "WA-001", "WA-002", "WA-003", "WA-006", "WA-007",
    "L020", "L120", "L130", "K020",
    "S13A", "S09A", "S16A", "P050", "F080-S",
}
NO_PHOTO_SKIP = {"Z", "G1", "B495-2"}
SPHERE_SKUS = {"K010", "K020", "K020-2", "K150", "K200", "K200-2"}
PLAQUE_SKUS = {"L020", "L050", "L120", "L130", "L180", "SP01", "SP89", "SP-COLUM", "SP-KS", "B370", "Z"}

HY3D_IOU_THRESHOLD = 0.88
LOW_RES_MIN_DIM = 700
LOW_RES_MAX_DIM = 760


def ledger_path(room, fname):
    return os.path.join(LEDGER_DIR, room, f"{fname}.json")


def save_ledger(room, fname, data):
    p = ledger_path(room, fname)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + f".tmp.{os.getpid()}"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, p)


def load_ledger(room, fname):
    p = ledger_path(room, fname)
    if not os.path.isfile(p):
        return None
    try:
        return json.load(open(p))
    except Exception:
        return None


def find_complete_nb3_prefix(task):
    """
    Return the exact file prefix in ALL_NB3_DIR (checking fname and sku) if all 4
    expected Nano Banana 3 PNGs have fully landed (non-empty, >= 3s stable, PIL-readable).
    """
    candidates = [task["fname"]]
    if task["sku"] != task["fname"]:
        candidates.append(task["sku"])

    now = time.time()
    for pref in candidates:
        ok = True
        paths = {}
        for k in ("enhanced_photo", "height", "normal"):
            p = os.path.join(ALL_NB3_DIR, f"{pref}-{k}.png")
            if not os.path.isfile(p):
                ok = False
                break
            st = os.stat(p)
            if st.st_size < 1024 or (now - st.st_mtime) < 3.0:
                ok = False
                break
            paths[k] = p
        if not ok:
            continue
        # Verify PIL can decode every image cleanly (no half-written rsync truncation)
        try:
            for p in paths.values():
                with Image.open(p) as im:
                    im.load()
            return pref
        except Exception:
            continue
    return None


def classify_task(task):
    """Determine pipeline class & existing baseline metrics for a remaining SKU."""
    sku = task["sku"]
    room = task["room"]
    wd = task["work_dir"]
    if sku in SPHERE_SKUS:
        return "sphere", 0.96, (763, 703)
    if room == "jewellery" and not os.path.isfile(os.path.join(wd, "uv_mesh.obj")):
        return "jewellery_openwork", 0.95, (763, 703)

    done_p = os.path.join(wd, "DONE.json")
    orig_iou = 0.90
    if os.path.isfile(done_p):
        try:
            orig_iou = float(json.load(open(done_p)).get("iou", 0.90))
        except Exception:
            pass
    w, h = (763, 703)
    if task["ref_photo"] and os.path.isfile(task["ref_photo"]):
        try:
            with Image.open(task["ref_photo"]) as im:
                w, h = im.size
        except Exception:
            pass

    needs_hy3d = (orig_iou < HY3D_IOU_THRESHOLD) or (min(w, h) < LOW_RES_MIN_DIM) or (max(w, h) < LOW_RES_MAX_DIM)
    return ("sculpt_hy3d" if needs_hy3d else "sculpt_project"), orig_iou, (w, h)


def get_pom_preset(task, kind):
    if kind == "sphere":
        return "sphere"
    if kind == "jewellery_openwork":
        return "jewel"
    prof = task["profile"]
    if prof in ("lacquer_gloss", "ceramic_white"):
        return "gloss"
    if prof in ("concrete", "concrete_metal_mix"):
        return "concrete"
    if task["room"] == "mezuzahs" or task["sku"] in PLAQUE_SKUS:
        return "plaque"
    return "sculpt"


def compute_photo_fidelity(orig_path, enh_path):
    """
    Quantitative likeness guard: compare NB3 enhanced_photo against original catalog photo.
    Detects silhouette drift, pose alteration, or hallucinated features automatically.
    """
    if not orig_path or not os.path.isfile(orig_path):
        return {"edge_corr": 1.0, "fg_iou": 1.0, "needs_review": False}
    try:
        im_o = Image.open(orig_path)
        if getattr(im_o, "is_animated", False):
            im_o.seek(0)
        if im_o.mode in ("RGBA", "P"):
            rgba = im_o.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, (0, 0), rgba)
            im_o = bg
        else:
            im_o = im_o.convert("RGB")
        im_e = Image.open(enh_path).convert("RGB")

        sz = (256, 256)
        ao = np.asarray(im_o.resize(sz, Image.LANCZOS), dtype=np.float32)
        ae = np.asarray(im_e.resize(sz, Image.LANCZOS), dtype=np.float32)

        go = (0.299 * ao[:, :, 0] + 0.587 * ao[:, :, 1] + 0.114 * ao[:, :, 2]) / 255.0
        ge = (0.299 * ae[:, :, 0] + 0.587 * ae[:, :, 1] + 0.114 * ae[:, :, 2]) / 255.0

        eo = np.hypot(go[1:-1, 2:] - go[1:-1, :-2], go[2:, 1:-1] - go[:-2, 1:-1]).ravel()
        ee = np.hypot(ge[1:-1, 2:] - ge[1:-1, :-2], ge[2:, 1:-1] - ge[:-2, 1:-1]).ravel()
        edge_corr = float(np.corrcoef(eo, ee)[0, 1]) if (eo.std() > 1e-5 and ee.std() > 1e-5) else 0.0

        # Foreground silhouette IoU (relative to white studio corner backdrop)
        fg_o = np.max(255.0 - ao, axis=-1) > 28.0
        fg_e = np.max(255.0 - ae, axis=-1) > 28.0
        inter = float((fg_o & fg_e).sum())
        union = float((fg_o | fg_e).sum()) + 1e-6
        fg_iou = inter / union

        needs_review = (edge_corr < 0.50) or (fg_iou < 0.84)
        return {
            "edge_corr": round(edge_corr, 4),
            "fg_iou": round(fg_iou, 4),
            "needs_review": bool(needs_review),
        }
    except Exception as e:
        return {"edge_corr": 0.0, "fg_iou": 0.0, "needs_review": True, "err": str(e)}


def extract_fg_and_bbox(img_path, profile, rembg_fn):
    """
    Exact wrapper mirroring worker.smart_extract_foreground that returns
    (sq_rgba, tight_rgba, (x0, y0, x1, y1)) from the EXACT SAME foreground alpha mask
    so heightmap and photo share 100.0% pixel-exact crop alignment.
    """
    import cv2
    from scipy.ndimage import label

    raw = Image.open(img_path)
    if getattr(raw, "is_animated", False):
        raw.seek(0)
    raw = raw.convert("RGBA")
    arr = np.array(raw)

    border_a = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    use_existing_alpha = False
    if np.mean(border_a < 20) > 0.60:
        op_mask = arr[:, :, 3] > 24
        dil_tr = cv2.dilate((~op_mask).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        rim = op_mask & dil_tr
        if rim.any():
            rim_rgb = arr[:, :, :3][rim].astype(np.float32)
            white_rim_frac = float((np.min(rim_rgb, axis=-1) > 238.0).mean())
            use_existing_alpha = white_rim_frac < 0.35
        else:
            use_existing_alpha = True
        if not use_existing_alpha:
            comp = Image.new("RGB", raw.size, (255, 255, 255))
            comp.paste(raw, (0, 0), raw)
            raw = comp.convert("RGBA")
            arr = np.array(raw)

    if use_existing_alpha:
        rgba = raw
    else:
        rgb = arr[:, :, :3].astype(np.float32)
        border_rgb = np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0)
        dist_white_border = np.max(255.0 - border_rgb, axis=-1)
        is_white_studio = (np.median(dist_white_border) < 22.0) and (np.mean(dist_white_border < 34.0) > 0.80)

        if is_white_studio and profile not in ("ceramic_white", "clear_glass"):
            thresh = 18.0 if profile in ("lacquer_gloss", "book_matte") else 24.0
            near_white = (np.max(255.0 - rgb, axis=-1) < thresh)
            lbl, _ = label(near_white)
            border_ids = set(np.unique(np.concatenate([lbl[0, :], lbl[-1, :], lbl[:, 0], lbl[:, -1]])))
            border_ids.discard(0)
            bg = np.isin(lbl, list(border_ids))

            chroma = np.max(rgb, axis=-1) - np.min(rgb, axis=-1)
            pale_shadow_cand = (np.min(rgb, axis=-1) > 135.0) & (chroma < 18.0) & (~bg)
            rembg_alpha = None
            if pale_shadow_cand.any():
                rembg_alpha = np.array(rembg_fn(raw))[:, :, 3]
                shadow_bg = bg | (pale_shadow_cand & (rembg_alpha < 80))
                slbl, _ = label(shadow_bg)
                s_border = set(np.unique(np.concatenate([slbl[0, :], slbl[-1, :], slbl[:, 0], slbl[:, -1]])))
                s_border.discard(0)
                bg = np.isin(slbl, list(s_border))

            pure_white_holes = (np.min(rgb, axis=-1) > 246.0) & (~bg)
            if rembg_alpha is not None:
                pure_white_holes = pure_white_holes & (rembg_alpha < 120)
            if pure_white_holes.any():
                hlbl, _ = label(pure_white_holes)
                counts = np.bincount(hlbl.ravel())
                big_holes = np.where(counts >= 64)[0]
                big_holes = big_holes[big_holes > 0]
                if len(big_holes) > 0:
                    bg = bg | np.isin(hlbl, big_holes)

            fg = ~bg
            fg_ratio = float(fg.mean())
            if 0.03 < fg_ratio < 0.94:
                alpha = (fg.astype(np.uint8)) * 255
                alpha_f = cv2.GaussianBlur(alpha.astype(np.float32), (3, 3), 0.65)
                alpha_u8 = np.where(fg, np.clip(alpha_f, 180, 255), np.clip(alpha_f, 0, 60)).astype(np.uint8)
                out_arr = arr.copy()
                out_arr[:, :, 3] = alpha_u8
                rgba = Image.fromarray(out_arr, "RGBA")
            else:
                rgba = rembg_fn(raw)
        else:
            rgba = rembg_fn(raw)

    ra = np.array(rgba)
    ys, xs = np.where(ra[:, :, 3] > 24)
    if len(ys) < 20:
        rgba = rembg_fn(raw)
        ra = np.array(rgba)
        ys, xs = np.where(ra[:, :, 3] > 24)

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    cropped = rgba.crop((x0, y0, x1, y1))

    cw, ch = cropped.size
    side = int(max(cw, ch) * 1.16)
    sq_rgba = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq_rgba.paste(cropped, ((side - cw) // 2, (side - ch) // 2))
    return sq_rgba, cropped, (x0, y0, x1, y1)


def _save_before_vs_after(room, fname, after_cmp, label_note=""):
    before_cmp = os.path.join(ORIG_SCRATCH, "compare_v2", room, f"{fname}.png")
    if not os.path.isfile(before_cmp):
        before_cmp = os.path.join(ORIG_SCRATCH, "compare", room, f"{fname}.png")
    if not os.path.isfile(before_cmp) or not os.path.isfile(after_cmp):
        return None
    im_b = Image.open(before_cmp).convert("RGB")
    im_a = Image.open(after_cmp).convert("RGB").resize(im_b.size, Image.LANCZOS)
    w, h = im_b.size
    sheet = Image.new("RGB", (w, h * 2 + 56), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 8), f"{room}/{fname} — BEFORE", fill=(230, 200, 150))
    sheet.paste(im_b, (0, 28))
    draw.text((12, h + 34), f"{room}/{fname} — AFTER NB3 {label_note}", fill=(150, 235, 180))
    sheet.paste(im_a, (0, h + 56))
    out_p = os.path.join(CMP_DIR, room, f"{fname}_BEFORE_vs_AFTER.png")
    os.makedirs(os.path.dirname(out_p), exist_ok=True)
    sheet.save(out_p, "PNG")
    return out_p


def process_sphere(task, nb3_prefix):
    """Rebuild one Jerusalem photo-sphere with NB3 enhanced_photo + unwrapped equirectangular heightmap."""
    import cv2
    from scipy.ndimage import gaussian_filter, label
    import blender.rooms.jerusalem.build_spheres_photo as bsp

    room, sku, fn = task["room"], task["sku"], task["fname"]
    t0 = time.time()
    work_nb3 = os.path.join(WORK_DIR, room, fn, "nb3")
    qc = inspect_and_normalize_nb3_set(ALL_NB3_DIR, nb3_prefix, out_dir=work_nb3, max_sz=1536)
    fid = compute_photo_fidelity(task["ref_photo"], os.path.join(work_nb3, "enhanced_photo.png"))

    enh_path = os.path.join(work_nb3, "enhanced_photo.png")
    h_full = np.array(Image.open(os.path.join(work_nb3, "height.png")).convert("L"), dtype=np.float32) / 255.0

    # Extract foreground crop bbox identically for enhanced_photo and heightmap
    raw = Image.open(enh_path).convert("RGB")
    rgb = np.array(raw, dtype=np.float32)
    near_white = np.max(255.0 - rgb, axis=-1) < 26.0
    lbl, _ = label(near_white)
    b_ids = set(np.unique(np.concatenate([lbl[0, :], lbl[-1, :], lbl[:, 0], lbl[:, -1]])))
    b_ids.discard(0)
    bg = np.isin(lbl, list(b_ids))
    chroma = np.max(rgb, axis=-1) - np.min(rgb, axis=-1)
    pale_grey = (np.min(rgb, axis=-1) > 175.0) & (chroma < 14.0)
    lbl2, _ = label(bg | pale_grey)
    b_ids2 = set(np.unique(np.concatenate([lbl2[0, :], lbl2[-1, :], lbl2[:, 0], lbl2[:, -1]])))
    b_ids2.discard(0)
    bg = np.isin(lbl2, list(b_ids2))
    fg = ~bg
    ys, xs = np.where(fg)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    rgb_c = rgb[y0:y1, x0:x1].astype(np.uint8)
    fg_c = fg[y0:y1, x0:x1]
    h_c = cv2.resize(h_full[y0:y1, x0:x1], (rgb_c.shape[1], rgb_c.shape[0]), interpolation=cv2.INTER_LINEAR)

    info = bsp.analyze_sphere_photo(rgb_c, fg_c)

    tex_w, tex_h = 2048, 1024
    y_col = info["y_collar"]
    cx = info["sph_cx"]
    r_prof = np.array(info["r_prof"], dtype=np.float32)
    n_p = len(r_prof)
    ang_half = math.radians(56.0)
    panel_w = int(round(tex_w * (2.0 * ang_half) / (2.0 * math.pi)))
    ys_grid = np.linspace(0.0, float(y_col - 1), tex_h, dtype=np.float32)
    v_grid = 1.0 - (ys_grid / max(float(y_col - 1), 1.0))
    r_safe = np.maximum(np.interp(v_grid * (n_p - 1), np.arange(n_p), r_prof) * 0.945, 2.0).astype(np.float32)
    phis = np.linspace(-ang_half, ang_half, panel_w, dtype=np.float32)
    map_x = np.clip(cx + r_safe[:, None] * np.sin(phis)[None, :], 0, rgb_c.shape[1] - 1)
    map_y = np.clip(np.broadcast_to(ys_grid[:, None], (tex_h, panel_w)).astype(np.float32), 0, rgb_c.shape[0] - 1)

    front_h = cv2.remap(h_c.astype(np.float32), map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    front_h[:10, :] = np.median(front_h[10:22, :], axis=0, keepdims=True)
    front_h[-6:, :] = np.median(front_h[-16:-6, :], axis=0, keepdims=True)

    pano_h = np.zeros((tex_h, tex_w), dtype=np.float32)
    w_acc = np.zeros((tex_h, tex_w), dtype=np.float32)
    t_x = np.linspace(-1.0, 1.0, panel_w, dtype=np.float32)
    win = np.maximum(0.5 - 0.5 * np.cos(np.clip((1.0 - np.abs(t_x)) / 0.28, 0.0, 1.0) * math.pi), 1e-4)[None, :]
    for center_deg in (0.0, 90.0, 180.0, 270.0):
        c_col = int(round(((center_deg % 360.0) / 360.0) * tex_w))
        cols = (c_col - panel_w // 2 + np.arange(panel_w)) % tex_w
        panel = front_h if center_deg in (0.0, 180.0) else front_h[:, ::-1]
        pano_h[:, cols] += panel * win
        w_acc[:, cols] += win
    pano_h = np.clip(pano_h / np.maximum(w_acc, 1e-4), 0.0, 1.0)

    out_dir = os.path.join(STAGED_DIR, room)
    os.makedirs(out_dir, exist_ok=True)
    staged_glb = os.path.join(out_dir, f"{fn}.glb")
    staged_h = os.path.join(out_dir, f"{fn}-height.webp")
    Image.fromarray(np.clip(pano_h * 255.0, 0, 255).astype(np.uint8), "L").resize((1024, 512), Image.LANCZOS).save(
        staged_h, "WEBP", quality=95, method=6
    )

    # Run build_spheres_photo stage 1 into an isolated sphere work dir so parallel workers never collide
    orig_ref = bsp.SPHERE_SPECS[sku]["ref"]
    orig_work = bsp.WORK_ROOT
    try:
        bsp.SPHERE_SPECS[sku]["ref"] = enh_path
        bsp.WORK_ROOT = os.path.join(WORK_DIR, room, fn, "sphere_stage1")
        cfg_p = bsp.prepare_stage1_assets(sku)
        cfg = json.load(open(cfg_p))

        h_s = gaussian_filter(pano_h, sigma=0.8, mode=("nearest", "wrap"))
        gx = (np.roll(h_s, -1, axis=1) - np.roll(h_s, 1, axis=1)) * 0.5 * 5.8
        gy = np.zeros_like(h_s)
        gy[1:-1, :] = (h_s[2:, :] - h_s[:-2, :]) * 0.5 * 5.8
        nz = np.ones_like(h_s)
        nl = np.sqrt(gx * gx + gy * gy + nz * nz) + 1e-8
        nb3_nrm = np.stack([(-gx / nl) * 0.5 + 0.5, (gy / nl) * 0.5 + 0.5, (nz / nl) * 0.5 + 0.5], axis=-1)
        orig_nrm = np.array(Image.open(cfg["sphere_nrm"]).convert("RGB"), dtype=np.float32) / 255.0
        blended_nrm = np.clip(0.65 * nb3_nrm + 0.35 * orig_nrm, 0.0, 1.0)
        Image.fromarray((blended_nrm * 255.0).astype(np.uint8), "RGB").save(cfg["sphere_nrm"])

        cmp_after = os.path.join(CMP_DIR, room, f"{fn}_after.png")
        os.makedirs(os.path.dirname(cmp_after), exist_ok=True)
        cfg["cmp_png"] = cmp_after
        cfg["out_glb"] = staged_glb
        cfg["ref_path"] = task["ref_photo"]
        with open(cfg_p, "w") as f_cfg:
            json.dump(cfg, f_cfg, indent=2)

        subprocess.run(
            [BLENDER_BIN, "--background", "--python", bsp.__file__, "--", "--stage-blender", cfg_p],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
    finally:
        bsp.SPHERE_SPECS[sku]["ref"] = orig_ref
        bsp.WORK_ROOT = orig_work

    sheet = _save_before_vs_after(room, fn, cmp_after, "[SPHERE]")
    rec = {
        "status": "staged",
        "room": room,
        "sku": sku,
        "fname": fn,
        "kind": "sphere",
        "pom_preset": "sphere",
        "staged_glb": staged_glb,
        "staged_height": staged_h,
        "cmp_after": cmp_after,
        "cmp_sheet": sheet,
        "fidelity": fid,
        "qc": {k: qc.get(k) for k in ("size", "height_alignment", "normal_polarity", "warnings")},
        "elapsed_s": round(time.time() - t0, 1),
    }
    save_ledger(room, fn, rec)
    print(f"[{room}/{fn}] SPHERE OK in {rec['elapsed_s']}s | fid={fid['edge_corr']:.2f}/{fid['fg_iou']:.2f}", flush=True)
    return rec


def process_jewellery_openwork(task, nb3_prefix):
    """Rebuild one openwork jewellery medallion using build_jewellery_nb3.py."""
    room, sku, fn = task["room"], task["sku"], task["fname"]
    t0 = time.time()
    work_nb3 = os.path.join(WORK_DIR, room, fn, "nb3")
    qc = inspect_and_normalize_nb3_set(ALL_NB3_DIR, nb3_prefix, out_dir=work_nb3, max_sz=1024)
    fid = compute_photo_fidelity(task["ref_photo"], os.path.join(work_nb3, "enhanced_photo.png"))

    out_dir = os.path.join(STAGED_DIR, room)
    os.makedirs(out_dir, exist_ok=True)
    staged_glb = os.path.join(out_dir, f"{fn}.glb")
    staged_h = os.path.join(out_dir, f"{fn}-height.webp")
    cmp_after = os.path.join(CMP_DIR, room, f"{fn}_after.png")
    os.makedirs(os.path.dirname(cmp_after), exist_ok=True)

    subprocess.run(
        [
            BLENDER_BIN, "--background", "--python", JEWEL_NB3_SCRIPT, "--",
            "--sku", sku,
            "--nb3-work", work_nb3,
            "--out-glb", staged_glb,
            "--out-height", staged_h,
            "--out-cmp", cmp_after,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    sheet = _save_before_vs_after(room, fn, cmp_after, "[JEWEL_NB3]")
    rec = {
        "status": "staged",
        "room": room,
        "sku": sku,
        "fname": fn,
        "kind": "jewellery_openwork",
        "pom_preset": "jewel",
        "staged_glb": staged_glb,
        "staged_height": staged_h,
        "cmp_after": cmp_after,
        "cmp_sheet": sheet,
        "fidelity": fid,
        "qc": {k: qc.get(k) for k in ("size", "height_alignment", "normal_polarity", "warnings")},
        "elapsed_s": round(time.time() - t0, 1),
    }
    save_ledger(room, fn, rec)
    print(f"[{room}/{fn}] JEWEL_NB3 OK in {rec['elapsed_s']}s | fid={fid['edge_corr']:.2f}/{fid['fg_iou']:.2f}", flush=True)
    return rec


def _project_nb3_onto_uv_mesh(task, nb3_prefix, src_uv_obj, src_tex_mv, src_mask, rembg_fn, kind_tag="sculpt_project", orig_iou=0.90, used_hy3d=False, hy3d_iou=None):
    """
    Core Group B projection engine generalized cleanly for ANY v3_sculpt 3D mesh:
    - Projects NB3 enhanced_photo + registered heightmap through calibrated perspective camera onto UV atlas
    - Preserves 100% authentic Frank Meisler base signatures, Hebrew inscriptions, & metallic sheen
    - Synthesizes calibrated PBR maps + blends UV-tangent NB3 height normals (zero rotated UV island seams!)
    - Exports 512x512 companion <fname>-height.webp for 512-layer POM + sculpted PBR GLB into STAGED_DIR
    """
    sys.path.insert(0, os.path.join(ORIG_SCRATCH, "cpu_shims"))
    sys.path.insert(0, os.path.join(ORIG_SCRATCH, "Hunyuan3D-2"))
    import cv2
    import torch
    import trimesh
    from scipy.ndimage import sobel, gaussian_filter
    from hy3dgen.texgen.differentiable_renderer.camera_utils import get_mv_matrix, transform_pos
    from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
    from blender.photo_reconstruct.worker import synthesize_pbr_maps
    from blender.photo_reconstruct.align_sculpt import (
        find_best_perspective_camera,
        snap_mesh_to_photo_silhouette,
        color_match_lab,
    )

    room, sku, fn = task["room"], task["sku"], task["fname"]
    t0 = time.time()
    wd = os.path.join(WORK_DIR, room, fn)
    work_nb3 = os.path.join(wd, "nb3")
    os.makedirs(wd, exist_ok=True)

    qc = inspect_and_normalize_nb3_set(ALL_NB3_DIR, nb3_prefix, out_dir=work_nb3, max_sz=1536)
    enh_path = os.path.join(work_nb3, "enhanced_photo.png")
    fid = compute_photo_fidelity(task["ref_photo"], enh_path)

    tex_mv = np.array(Image.open(src_tex_mv).convert("RGB"))
    mask_np = np.array(Image.open(src_mask).convert("L"))
    tex_sz = tex_mv.shape[0]

    h_full = np.array(Image.open(os.path.join(work_nb3, "height.png")).convert("L"), dtype=np.float32) / 255.0
    alb_full = np.array(Image.open(enh_path).convert("RGB"))

    # Exact pixel-locked foreground extraction & bbox shared by tight_rgba, height, and albedo!
    _, tight_rgba, (x0, y0, x1, y1) = extract_fg_and_bbox(enh_path, task["profile"], rembg_fn)
    crop_h = h_full[y0:y1, x0:x1]
    crop_alb = alb_full[y0:y1, x0:x1]

    tri_mesh = trimesh.load(src_uv_obj, force="mesh", process=False)
    align_info = find_best_perspective_camera(tri_mesh, tight_rgba, tex_mv, tex_sz=tex_sz)
    tri_mesh, n_snapped = snap_mesh_to_photo_silhouette(tri_mesh, align_info)
    snapped_obj = os.path.join(wd, "uv_mesh_snapped.obj")
    tri_mesh.export(snapped_obj)
    if n_snapped > 0:
        align_info["renderer"].load_mesh(tri_mesh)

    canvas = align_info["canvas_rgba"]
    H_img, W_img = canvas.size[1], canvas.size[0]
    arr_c = np.array(canvas)
    c_ys, c_xs = np.where(arr_c[:, :, 3] > 24)
    cy0, cy1 = int(c_ys.min()), int(c_ys.max()) + 1
    cx0, cx1 = int(c_xs.min()), int(c_xs.max()) + 1
    cw, ch = cx1 - cx0, cy1 - cy0

    h_canvas = np.zeros((H_img, W_img), dtype=np.float32)
    h_canvas[cy0:cy1, cx0:cx1] = cv2.resize(crop_h, (cw, ch), interpolation=cv2.INTER_LINEAR)
    alb_canvas = np.zeros((H_img, W_img, 3), dtype=np.uint8)
    alb_canvas[cy0:cy1, cx0:cx1] = cv2.resize(crop_alb, (cw, ch), interpolation=cv2.INTER_LINEAR)

    r = align_info["renderer"]
    r_mv = get_mv_matrix(elev=align_info["elev"], azim=align_info["azim"], camera_distance=align_info["dist"])
    proj = r.camera_proj_mat
    pos_cam_v = transform_pos(r_mv, r.vtx_pos, keepdim=True)
    pos_clip_v = transform_pos(proj, pos_cam_v)
    pos_cam3 = pos_cam_v[:, :3] / pos_cam_v[:, 3:4]
    z_v = pos_cam3[:, 2:3].contiguous()
    rast_cam, _ = r.raster_rasterize(pos_clip_v, r.pos_idx, resolution=[H_img, W_img])
    z_cam_img, _ = r.raster_interpolate(z_v[None, ...], rast_cam, r.pos_idx)
    z_buf = z_cam_img[0, :, :, 0].cpu().numpy()
    cam_vis = (rast_cam[0, ..., -1] > 0).cpu().numpy()

    v0 = pos_cam3[r.pos_idx[:, 0], :]
    v1 = pos_cam3[r.pos_idx[:, 1], :]
    v2 = pos_cam3[r.pos_idx[:, 2], :]
    fn_cam = torch.nn.functional.normalize(torch.cross(v1 - v0, v2 - v0, dim=-1), dim=-1)
    vn_cam = trimesh.geometry.mean_vertex_normals(vertex_count=r.vtx_pos.shape[0], faces=r.pos_idx.cpu(), face_normals=fn_cam.cpu())
    uv_pos_3d = r.uv_feature_map(r.vtx_pos).cpu().numpy()
    uv_nrm_cam = r.uv_feature_map(torch.from_numpy(vn_cam).float().contiguous()).cpu().numpy()
    TH, TW = uv_pos_3d.shape[:2]

    pts_flat = torch.from_numpy(uv_pos_3d.reshape(-1, 3)).float()
    pts_cam = transform_pos(r_mv, pts_flat, keepdim=True).reshape(-1, 4)
    pts_clip = transform_pos(proj, pts_cam).reshape(-1, 4)
    pts_cam3 = (pts_cam[:, :3] / pts_cam[:, 3:4]).numpy().reshape(TH, TW, 3)
    pts_ndc = (pts_clip[:, :3] / pts_clip[:, 3:4]).numpy().reshape(TH, TW, 3)

    map_x = ((pts_ndc[:, :, 0] * 0.5 + 0.5) * (W_img - 1)).astype(np.float32)
    map_ya = ((pts_ndc[:, :, 1] * 0.5 + 0.5) * (H_img - 1)).astype(np.float32)
    map_yb = ((0.5 - pts_ndc[:, :, 1] * 0.5) * (H_img - 1)).astype(np.float32)
    valid_uv = mask_np > 0
    ixa = np.clip(np.round(map_x).astype(np.int32), 0, W_img - 1)
    iya = np.clip(np.round(map_ya).astype(np.int32), 0, H_img - 1)
    iyb = np.clip(np.round(map_yb).astype(np.int32), 0, H_img - 1)
    err_a = np.abs(pts_cam3[:, :, 2][valid_uv] - z_buf[iya[valid_uv], ixa[valid_uv]]).mean()
    err_b = np.abs(pts_cam3[:, :, 2][valid_uv] - z_buf[iyb[valid_uv], ixa[valid_uv]]).mean()
    map_y = map_ya if err_a <= err_b else map_yb

    alpha_er = cv2.erode((arr_c[:, :, 3] > 50).astype(np.uint8) * 255, np.ones((5, 5), np.uint8), iterations=1)
    alpha_soft = cv2.GaussianBlur(alpha_er.astype(np.float32) / 255.0, (5, 5), 1.0)
    z_s = cv2.remap(z_buf.astype(np.float32), map_x, map_y, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=-1e6)
    vis_s = cv2.remap(cam_vis.astype(np.float32), map_x, map_y, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    p_alb = cv2.remap(alb_canvas, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    p_h = cv2.remap(h_canvas, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    p_a = cv2.remap(alpha_soft, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)

    in_front = (vis_s > 0.5) & (np.abs(pts_cam3[:, :, 2] - z_s) < 0.028)
    n_unit = uv_nrm_cam / (np.sqrt(np.sum(uv_nrm_cam ** 2, axis=-1, keepdims=True)) + 1e-8)
    v_dir = -pts_cam3 / (np.sqrt(np.sum(pts_cam3 ** 2, axis=-1, keepdims=True)) + 1e-8)
    cos_raw = np.sum(n_unit * v_dir, axis=-1)
    if (valid_uv & in_front).any() and float(cos_raw[valid_uv & in_front].mean()) < 0:
        cos_raw = -cos_raw
    w = np.power(np.clip((np.clip(cos_raw, 0, 1) - 0.30) / 0.38, 0, 1), 1.5) * p_a * in_front.astype(np.float32)
    w = cv2.GaussianBlur(w.astype(np.float32), (5, 5), 1.1) * valid_uv.astype(np.float32)

    base_matched = color_match_lab(tex_mv, p_alb, (w > 0.65) & valid_uv)
    tex_merged = np.clip(
        p_alb.astype(np.float32) * w[:, :, None] + base_matched.astype(np.float32) * (1.0 - w[:, :, None]),
        0, 255,
    ).astype(np.uint8)

    uv_r = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
    uv_r.load_mesh(tri_mesh)
    uv_pos = uv_r.render_uvpos(return_type="np")
    pbr_cfg = synthesize_pbr_maps(tex_merged, mask_np, uv_pos, task["profile"], wd)

    orm_arr = np.array(Image.open(pbr_cfg["orm_png"]).convert("RGB"))
    orm_h = np.clip((orm_arr[:, :, 0].astype(np.float32) / 255.0 - 0.72) / 0.28, 0.0, 1.0)
    pom_h = (p_h * w + orm_h * (1.0 - w)).astype(np.float32)

    cur_m = mask_np.copy()
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(8):
        if not (cur_m == 0).any():
            break
        dil_h = cv2.dilate(pom_h, k3)
        dil_t = cv2.dilate(tex_merged, k3)
        md = cv2.dilate(cur_m, k3)
        ring = (md > 0) & (cur_m == 0)
        pom_h[ring] = dil_h[ring]
        tex_merged[ring] = dil_t[ring]
        cur_m = md

    # Export clean 512x512 WebP companion heightmap (compact on disk & mobile-safe VRAM!)
    out_dir = os.path.join(STAGED_DIR, room)
    os.makedirs(out_dir, exist_ok=True)
    staged_glb = os.path.join(out_dir, f"{fn}.glb")
    staged_h = os.path.join(out_dir, f"{fn}-height.webp")
    pom_h_u8 = np.clip(pom_h * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(pom_h_u8, "L").resize((512, 512), Image.LANCZOS).save(staged_h, "WEBP", quality=94, method=6)

    # Derive UV-tangent normal map directly from projected UV-space NB3 height (immune to rotated UV islands!)
    pom_h_s = gaussian_filter(pom_h, sigma=0.8)
    n_gain = 1.6 if task["profile"] in ("lacquer_gloss", "ceramic_white") else 3.6
    gx = sobel(pom_h_s, axis=1) * n_gain
    gy = sobel(pom_h_s, axis=0) * n_gain
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_uv = np.stack([(-gx * inv_l) * 0.5 + 0.5, (gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    n_orig = np.array(Image.open(pbr_cfg["normal_png"]).convert("RGB"), dtype=np.float32) / 255.0
    n_w = 0.45 if task["profile"] in ("lacquer_gloss", "ceramic_white") else 0.70
    n_blend = np.clip(n_uv * (n_w * w[:, :, None]) + n_orig * (1.0 - n_w * w[:, :, None]), 0.0, 1.0)
    Image.fromarray((n_blend * 255.0).astype(np.uint8), "RGB").save(pbr_cfg["normal_png"])
    # Re-save albedo with dilated gutter pixels so mipmaps stay clean
    alb_orig = np.array(Image.open(pbr_cfg["albedo_png"]).convert("RGB"))
    # Keep synthesize_pbr_maps highlight lift on valid UV and dilate gutters
    cur_m2 = mask_np.copy()
    for _ in range(4):
        if not (cur_m2 == 0).any():
            break
        dil_a = cv2.dilate(alb_orig, k3)
        md = cv2.dilate(cur_m2, k3)
        ring = (md > 0) & (cur_m2 == 0)
        alb_orig[ring] = dil_a[ring]
        cur_m2 = md
    Image.fromarray(alb_orig, "RGB").save(pbr_cfg["albedo_png"])

    sculpt_h_path = os.path.join(wd, "sculpt_height.png")
    cv2.imwrite(sculpt_h_path, np.clip(pom_h * 65535.0, 0, 65535).astype(np.uint16))

    preset = get_pom_preset(task, kind_tag)
    if task["profile"] in ("lacquer_gloss", "ceramic_white"):
        sculpt_frac = 0.0
    elif preset in ("plaque", "concrete"):
        sculpt_frac = 0.0075
    else:
        sculpt_frac = 0.0055

    cmp_after = os.path.join(CMP_DIR, room, f"{fn}_after.png")
    os.makedirs(os.path.dirname(cmp_after), exist_ok=True)
    export_cfg = {
        "sku": sku,
        "fname": fn,
        "uv_obj": snapped_obj,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": room == "mezuzahs" or task["profile"] in ("book_matte", "gold_plaque"),
        "sculpt_height_png": sculpt_h_path if sculpt_frac > 0.0 else None,
        "sculpt_strength_frac": sculpt_frac,
        "target_sculpt_tris": 34000 if room in ("jerusalem", "special", "jewish-artifact", "gulf") else 28000,
        "compare_png": cmp_after,
        "out_glb": staged_glb,
        "front_elev_deg": 7.0,
        **pbr_cfg,
    }
    cfg_path = os.path.join(wd, "export_cfg_nb3.json")
    with open(cfg_path, "w") as f:
        json.dump(export_cfg, f, indent=2)
    subprocess.run(
        [BLENDER_BIN, "--background", "--python", EXPORT_PBR_SCRIPT, "--", cfg_path],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    # Free heavy intermediate PNGs in wd to keep disk lean (keep nb3/ and compare sheets!)
    for tmp_f in ("sculpt_height.png", "albedo.png", "orm.png", "normal.png", "uv_mesh_snapped.obj"):
        tp = os.path.join(wd, tmp_f)
        if os.path.isfile(tp):
            os.remove(tp)

    proj_iou = round(float(align_info["iou"]), 3)
    tag = "[HY3D+NB3]" if used_hy3d else "[NB3_PROJ]"
    sheet = _save_before_vs_after(room, fn, cmp_after, f"{tag} IoU={proj_iou:.3f} (was {orig_iou:.3f})")
    rec = {
        "status": "staged",
        "room": room,
        "sku": sku,
        "fname": fn,
        "kind": kind_tag,
        "pom_preset": preset,
        "orig_iou": round(orig_iou, 3),
        "proj_iou": proj_iou,
        "used_hy3d": bool(used_hy3d),
        "hy3d_iou": hy3d_iou,
        "staged_glb": staged_glb,
        "staged_height": staged_h,
        "cmp_after": cmp_after,
        "cmp_sheet": sheet,
        "fidelity": fid,
        "qc": {k: qc.get(k) for k in ("size", "height_alignment", "normal_polarity", "warnings")},
        "elapsed_s": round(time.time() - t0, 1),
    }
    save_ledger(room, fn, rec)
    print(f"[{room}/{fn}] {tag} OK in {rec['elapsed_s']}s | IoU={proj_iou:.3f} (orig={orig_iou:.3f}) fid={fid['edge_corr']:.2f}/{fid['fg_iou']:.2f}", flush=True)
    return rec


def process_fast_one(item):
    """Worker entrypoint for fast pipelines (sphere / jewellery_openwork / sculpt_project)."""
    task, nb3_prefix, kind, orig_iou = item
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    try:
        if kind == "sphere":
            return process_sphere(task, nb3_prefix)
        if kind == "jewellery_openwork":
            return process_jewellery_openwork(task, nb3_prefix)

        sys.path.insert(0, os.path.join(ORIG_SCRATCH, "cpu_shims"))
        sys.path.insert(0, os.path.join(ORIG_SCRATCH, "Hunyuan3D-2"))
        import torch
        torch.set_num_threads(4)
        from hy3dgen.rembg import BackgroundRemover
        rembg_fn = BackgroundRemover()

        wd = task["work_dir"]
        orig_uv_obj = os.path.join(wd, "uv_mesh_v2_orig.obj")
        uv_obj = os.path.join(wd, "uv_mesh.obj")
        src_uv = orig_uv_obj if os.path.isfile(orig_uv_obj) else uv_obj
        src_mv = os.path.join(wd, "tex_mv_base.png")
        src_mask = os.path.join(wd, "mask_baked.png")
        return _project_nb3_onto_uv_mesh(
            task, nb3_prefix, src_uv, src_mv, src_mask, rembg_fn,
            kind_tag="sculpt_project", orig_iou=orig_iou, used_hy3d=False,
        )
    except Exception as e:
        err_rec = {
            "status": "failed",
            "room": task["room"],
            "sku": task["sku"],
            "fname": task["fname"],
            "kind": kind,
            "error": str(e),
        }
        save_ledger(task["room"], task["fname"], err_rec)
        print(f"[{task['room']}/{task['fname']}] FAILED ({kind}): {e}", flush=True)
        return err_rec


def _hy3d_worker_loop(worker_id, items, threads):
    """Persistent Hunyuan3D-2 + Paint worker: loads models once, rebuilds assigned low-IoU SKUs."""
    os.environ["OMP_NUM_THREADS"] = str(threads)
    os.environ["MKL_NUM_THREADS"] = str(threads)
    sys.path.insert(0, os.path.join(ORIG_SCRATCH, "cpu_shims"))
    sys.path.insert(0, os.path.join(ORIG_SCRATCH, "Hunyuan3D-2"))
    import torch
    import torch.nn.functional as F
    import huggingface_hub
    from diffusers import DiffusionPipeline, LCMScheduler
    from hy3dgen.rembg import BackgroundRemover
    from hy3dgen.shapegen.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.models.autoencoders import ShapeVAE
    from blender.photo_reconstruct.worker import reconstruct_single_sku

    torch.set_num_threads(threads)
    t_load = time.time()
    print(f"[hy3d-w{worker_id}] Loading Hunyuan3D-2 + Paint ({threads} threads) for {len(items)} SKUs...", flush=True)

    shape_repo = huggingface_hub.snapshot_download(
        "tencent/Hunyuan3D-2",
        allow_patterns=[
            "hunyuan3d-dit-v2-0-turbo/config.yaml",
            "hunyuan3d-dit-v2-0-turbo/model.fp16.safetensors",
            "hunyuan3d-vae-v2-0-turbo/config.yaml",
            "hunyuan3d-vae-v2-0-turbo/model.fp16.safetensors",
        ],
        local_files_only=True,
    )
    shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        shape_repo, subfolder="hunyuan3d-dit-v2-0-turbo", use_safetensors=True, device="cpu", dtype=torch.bfloat16
    )
    shape_pipe.vae = ShapeVAE.from_pretrained(
        shape_repo, subfolder="hunyuan3d-vae-v2-0-turbo", use_safetensors=True, device="cpu"
    )
    shape_pipe.enable_flashvdm(mc_algo="mc", replace_vae=False)
    shape_pipe.to("cpu", torch.bfloat16)

    mv_path = os.path.join(
        huggingface_hub.snapshot_download("tencent/Hunyuan3D-2", allow_patterns=["hunyuan3d-paint-v2-0-turbo/*"]),
        "hunyuan3d-paint-v2-0-turbo",
    )
    paint_pipe = DiffusionPipeline.from_pretrained(
        mv_path,
        custom_pipeline=os.path.join(ORIG_SCRATCH, "Hunyuan3D-2/hy3dgen/texgen/hunyuanpaint"),
        torch_dtype=torch.bfloat16,
    )
    paint_pipe.scheduler = LCMScheduler.from_config(paint_pipe.scheduler.config, timestep_spacing="trailing")
    paint_pipe.set_turbo(True)
    paint_pipe.to("cpu", dtype=torch.bfloat16)
    rembg_fn = BackgroundRemover()
    print(f"[hy3d-w{worker_id}] Models ready in {time.time() - t_load:.1f}s!", flush=True)

    wargs = types.SimpleNamespace(
        shape_model="v2", shape_steps=8, octree_res=320, paint_views=4, tex_size=1536, threads=threads, skip_existing=False
    )

    out = []
    for task, nb3_prefix, orig_iou in items:
        room, sku, fn = task["room"], task["sku"], task["fname"]
        existing = load_ledger(room, fn)
        if existing and existing.get("status") in ("staged", "applied", "reverted"):
            print(f"[hy3d-w{worker_id}] [{room}/{fn}] Already {existing.get('status')} — skipping.", flush=True)
            continue
        try:
            hy_dir = os.path.join(WORK_DIR, room, fn, "hy3d")
            os.makedirs(hy_dir, exist_ok=True)
            enh_p = os.path.join(ALL_NB3_DIR, f"{nb3_prefix}-enhanced_photo.png")

            hy_task = dict(task)
            hy_task["ref_photo"] = enh_p
            hy_task["work_dir"] = hy_dir
            hy_task["out_glb"] = os.path.join(hy_dir, f"{fn}_hy3d_raw_out.glb")
            hy_task["compare_png"] = os.path.join(hy_dir, f"{fn}_hy3d_cmp.png")

            reconstruct_single_sku(hy_task, shape_pipe, paint_pipe, rembg_fn, wargs)
            done_j = json.load(open(os.path.join(hy_dir, "DONE.json")))
            hy_iou = float(done_j.get("iou", 0.0))

            # Clean up huge intermediate raw_shape.glb & temp GLB immediately to protect disk space
            for big_f in ("raw_shape.glb", f"{fn}_hy3d_raw_out.glb"):
                bp = os.path.join(hy_dir, big_f)
                if os.path.isfile(bp):
                    os.remove(bp)

            # Automatic IoU gate: use rebuilt Hunyuan3D geometry when it beats (or matches within 0.015) original
            use_hy3d = hy_iou >= (orig_iou - 0.015)
            if use_hy3d:
                src_uv = os.path.join(hy_dir, "uv_mesh.obj")
                src_mv = os.path.join(hy_dir, "tex_mv_base.png")
                src_mask = os.path.join(hy_dir, "mask_baked.png")
            else:
                orig_wd = task["work_dir"]
                orig_uv = os.path.join(orig_wd, "uv_mesh_v2_orig.obj")
                src_uv = orig_uv if os.path.isfile(orig_uv) else os.path.join(orig_wd, "uv_mesh.obj")
                src_mv = os.path.join(orig_wd, "tex_mv_base.png")
                src_mask = os.path.join(orig_wd, "mask_baked.png")
                print(f"[hy3d-w{worker_id}] [{room}/{fn}] HY3D IoU={hy_iou:.3f} < orig={orig_iou:.3f} -> keeping orig mesh + NB3 projection", flush=True)

            rec = _project_nb3_onto_uv_mesh(
                task, nb3_prefix, src_uv, src_mv, src_mask, rembg_fn,
                kind_tag="sculpt_hy3d", orig_iou=orig_iou, used_hy3d=use_hy3d, hy3d_iou=round(hy_iou, 3),
            )
            out.append(rec)
        except Exception as e:
            err_rec = {
                "status": "failed",
                "room": room,
                "sku": sku,
                "fname": fn,
                "kind": "sculpt_hy3d",
                "error": str(e),
            }
            save_ledger(room, fn, err_rec)
            print(f"[hy3d-w{worker_id}] [{room}/{fn}] FAILED: {e}", flush=True)
            out.append(err_rec)
    return out


def collect_room_state(rooms=None):
    target_rooms = rooms or ALL_ROOMS
    summary = {}
    for rm in target_rooms:
        tasks = [t for t in get_room_tasks(rm) if t["sku"] not in BATCH1_DONE and t["sku"] not in NO_PHOTO_SKIP]
        arrived, staged, applied, reverted, failed, pending_fast, pending_hy3d = [], [], [], [], [], [], []
        for t in tasks:
            kind, orig_iou, _ = classify_task(t)
            rec = load_ledger(rm, t["fname"])
            st = rec.get("status") if rec else None
            pref = find_complete_nb3_prefix(t)
            if pref:
                arrived.append(t["fname"])
            if st == "applied":
                applied.append(t["fname"])
            elif st == "reverted":
                reverted.append(t["fname"])
            elif st == "staged":
                staged.append(t["fname"])
            elif st == "failed":
                failed.append(t["fname"])
            elif pref:
                if kind == "sculpt_hy3d":
                    pending_hy3d.append((t, pref, orig_iou))
                else:
                    pending_fast.append((t, pref, kind, orig_iou))
        summary[rm] = {
            "total_rem": len(tasks),
            "arrived": len(arrived),
            "staged": len(staged),
            "applied": len(applied),
            "reverted": len(reverted),
            "failed": len(failed),
            "pending_fast": pending_fast,
            "pending_hy3d": pending_hy3d,
            "ready_to_review": (len(staged) + len(applied) + len(reverted) == len(tasks)) and (len(staged) > 0),
            "done": (len(applied) + len(reverted) == len(tasks)) and len(tasks) > 0,
        }
    return summary


def cmd_status(rooms=None):
    st = collect_room_state(rooms)
    tot_rem = tot_arr = tot_stg = tot_app = tot_rev = tot_fail = tot_pf = tot_ph = 0
    print(f"{'ROOM':22s} | {'REM':>3s} | {'ARR':>3s} | {'STG':>3s} | {'APP':>3s} | {'REV':>3s} | {'ERR':>3s} | {'Q_FAST':>6s} | {'Q_HY3D':>6s} | STATE")
    print("-" * 92)
    for rm, d in st.items():
        tot_rem += d["total_rem"]; tot_arr += d["arrived"]; tot_stg += d["staged"]
        tot_app += d["applied"]; tot_rev += d["reverted"]; tot_fail += d["failed"]
        tot_pf += len(d["pending_fast"]); tot_ph += len(d["pending_hy3d"])
        flag = "COMMITTED" if d["done"] else ("READY_FOR_REVIEW" if d["ready_to_review"] else "IN_PROGRESS")
        print(f"{rm:22s} | {d['total_rem']:3d} | {d['arrived']:3d} | {d['staged']:3d} | {d['applied']:3d} | {d['reverted']:3d} | {d['failed']:3d} | {len(d['pending_fast']):6d} | {len(d['pending_hy3d']):6d} | {flag}")
    print("-" * 92)
    print(f"{'TOTAL':22s} | {tot_rem:3d} | {tot_arr:3d} | {tot_stg:3d} | {tot_app:3d} | {tot_rev:3d} | {tot_fail:3d} | {tot_pf:6d} | {tot_ph:6d} |")


def cmd_process_fast(workers=4, rooms=None, retry_failed=False):
    st = collect_room_state(rooms)
    queue = []
    for rm, d in st.items():
        queue.extend(d["pending_fast"])
        if retry_failed:
            for t in get_room_tasks(rm):
                if t["sku"] in BATCH1_DONE or t["sku"] in NO_PHOTO_SKIP:
                    continue
                rec = load_ledger(rm, t["fname"])
                if rec and rec.get("status") == "failed":
                    kind, orig_iou, _ = classify_task(t)
                    pref = find_complete_nb3_prefix(t)
                    if pref and kind != "sculpt_hy3d":
                        queue.append((t, pref, kind, orig_iou))
    if not queue:
        print("[process-fast] Queue empty.")
        return 0
    print(f"[process-fast] Processing {len(queue)} fast SKUs across {workers} workers...", flush=True)
    if workers <= 1:
        for item in queue:
            process_fast_one(item)
    else:
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
            list(ex.map(process_fast_one, queue))
    return len(queue)


def cmd_process_hy3d(workers=2, threads=8, rooms=None, retry_failed=False, skus=None):
    st = collect_room_state(rooms)
    sku_filter = set(skus) if skus else None
    queue = []
    for rm, d in st.items():
        queue.extend(d["pending_hy3d"])
        if retry_failed:
            for t in get_room_tasks(rm):
                if t["sku"] in BATCH1_DONE or t["sku"] in NO_PHOTO_SKIP:
                    continue
                rec = load_ledger(rm, t["fname"])
                if rec and rec.get("status") == "failed":
                    kind, orig_iou, _ = classify_task(t)
                    pref = find_complete_nb3_prefix(t)
                    if pref and kind == "sculpt_hy3d":
                        queue.append((t, pref, orig_iou))
    if sku_filter is not None:
        queue = [item for item in queue if item[0]["sku"] in sku_filter or item[0]["fname"] in sku_filter]
    if not queue:
        print("[process-hy3d] Queue empty.")
        return 0
    eff_w = min(workers, len(queue))
    print(f"[process-hy3d] Processing {len(queue)} Hunyuan3D SKUs across {eff_w} workers ({threads} threads each)...", flush=True)
    if eff_w == 1:
        _hy3d_worker_loop(0, queue, threads)
    else:
        shards = [queue[i::eff_w] for i in range(eff_w)]
        with concurrent.futures.ProcessPoolExecutor(max_workers=eff_w) as ex:
            futs = [ex.submit(_hy3d_worker_loop, wid, shard, threads) for wid, shard in enumerate(shards)]
            for f in futs:
                f.result()
    return len(queue)


def cmd_contact_sheet(room, per_page=6):
    """Build clean multi-row visual review sheets (ORIG | BEFORE | AFTER_FRONT | AFTER_ALT | NB3_HEIGHT) for a room."""
    tasks = [t for t in get_room_tasks(room) if t["sku"] not in BATCH1_DONE and t["sku"] not in NO_PHOTO_SKIP]
    rows = []
    for t in tasks:
        rec = load_ledger(room, t["fname"])
        if not rec or rec.get("status") not in ("staged", "applied", "reverted"):
            continue
        rows.append((t, rec))

    if not rows:
        print(f"[contact-sheet] No staged SKUs for {room}")
        return []

    out_paths = []
    cell = 220
    header_h = 26
    row_h = cell + header_h
    cols = 4  # REF | BEFORE_FRONT | AFTER_FRONT+ALT | HEIGHT
    sheet_w = cell * cols + 160

    for page_i in range(0, len(rows), per_page):
        chunk = rows[page_i:page_i + per_page]
        sheet = Image.new("RGB", (sheet_w, row_h * len(chunk) + 28), (18, 18, 22))
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 6), f"ROOM: {room} (page {page_i // per_page + 1}/{(len(rows) + per_page - 1) // per_page}) | COLS: REF | BEFORE | AFTER | NB3_HEIGHT", fill=(235, 205, 145))

        for r_idx, (t, rec) in enumerate(chunk):
            y0 = 28 + r_idx * row_h
            fn = t["fname"]
            fid = rec.get("fidelity") or {}
            warn = " !!REVIEW!!" if fid.get("needs_review") or (rec.get("proj_iou") and rec["proj_iou"] < 0.84) else ""
            tag = "HY3D" if rec.get("used_hy3d") else rec.get("kind", "nb3")
            iou_s = f"IoU={rec.get('proj_iou', '-')}/{rec.get('orig_iou', '-')}" if "proj_iou" in rec else ""
            hdr = f"{fn} ({t['sku']}) | {tag} | {iou_s} | fid={fid.get('edge_corr', '-')}/{fid.get('fg_iou', '-')}{warn}"
            color = (255, 110, 110) if warn else (170, 235, 180)
            draw.text((10, y0 + 5), hdr, fill=color)

            # Extract BEFORE front and AFTER front+alt from comparison strips
            before_p = os.path.join(ORIG_SCRATCH, "compare_v2", room, f"{fn}.png")
            if not os.path.isfile(before_p):
                before_p = os.path.join(ORIG_SCRATCH, "compare", room, f"{fn}.png")
            after_p = rec.get("cmp_after")
            h_p = rec.get("staged_height")

            def _fit(im_in, tw, th):
                im_c = im_in.convert("RGB")
                im_c.thumbnail((tw, th), Image.LANCZOS)
                bg = Image.new("RGB", (tw, th), (28, 28, 32))
                bg.paste(im_c, ((tw - im_c.width) // 2, (th - im_c.height) // 2))
                return bg

            # Col 0: Orig Ref photo
            if t["ref_photo"] and os.path.isfile(t["ref_photo"]):
                im_r = Image.open(t["ref_photo"])
                if getattr(im_r, "is_animated", False):
                    im_r.seek(0)
                sheet.paste(_fit(im_r, cell, cell), (0, y0 + header_h))
            # Col 1: BEFORE front panel (middle third of 3-panel compare)
            if os.path.isfile(before_p):
                im_b = Image.open(before_p)
                bw, bh = im_b.size
                sheet.paste(_fit(im_b.crop((bw // 3, 24, (bw * 2) // 3, bh)), cell, cell), (cell, y0 + header_h))
            # Col 2: AFTER front + alt (right two thirds of 3-panel compare)
            if after_p and os.path.isfile(after_p):
                im_a = Image.open(after_p)
                aw, ah = im_a.size
                sheet.paste(_fit(im_a.crop((aw // 3, 24, aw, ah)), cell + 160, cell), (cell * 2, y0 + header_h))
            # Col 3: Staged POM heightmap
            if h_p and os.path.isfile(h_p):
                sheet.paste(_fit(Image.open(h_p), cell, cell), (cell * 3 + 160, y0 + header_h))

        out_p = os.path.join(CMP_DIR, room, f"review_sheet_{page_i // per_page + 1:02d}.png")
        os.makedirs(os.path.dirname(out_p), exist_ok=True)
        sheet.save(out_p, "PNG")
        out_paths.append(out_p)
        print(f"Saved review sheet: {out_p}")
    return out_paths


def bump_asset_version(new_ver):
    """Bump ASSET_VERSION and all ?v=20261208-XX cache busters across all site files."""
    files = [
        "/workspace/index.html",
        "/workspace/js/main.js",
        "/workspace/js/gallery.js",
        "/workspace/js/product-folio.js",
        "/workspace/js/models/index.js",
        "/workspace/js/models/glb-loader.js",
    ]
    for fp in files:
        txt = open(fp, encoding="utf-8").read()
        txt2 = re.sub(r"\?v=20261208-\d{2,3}", f"?v={new_ver}", txt)
        txt2 = re.sub(r"ASSET_VERSION\s*=\s*['\"]20261208-\d{2,3}['\"]", f"ASSET_VERSION = '{new_ver}'", txt2)
        if txt2 != txt:
            with open(fp, "w", encoding="utf-8") as f:
                f.write(txt2)
    print(f"Bumped ASSET_VERSION -> {new_ver} across all site files.")


def register_room_in_glb_loader(room, kept_entries):
    """Idempotently add kept SKUs for `room` into POM_HEIGHT_REGISTRY in js/models/glb-loader.js."""
    glb_js_p = "/workspace/js/models/glb-loader.js"
    src = open(glb_js_p, encoding="utf-8").read()

    # Check which keys are already registered
    m = re.search(r"(export const POM_HEIGHT_REGISTRY\s*=\s*\{)(.*?)(\n\};)", src, re.S)
    if not m:
        raise RuntimeError("Could not locate POM_HEIGHT_REGISTRY in js/models/glb-loader.js")
    body = m.group(2)
    existing = set(re.findall(r"['\"]([A-Za-z0-9._-]+)['\"]\s*:", body))

    new_lines = []
    for fn, preset in kept_entries:
        if fn in existing or fn.upper() in existing:
            continue
        new_lines.append(f"  '{fn}': {{ room: '{room}', ...POM_PRESETS.{preset} }},")

    if not new_lines:
        print(f"[{room}] All {len(kept_entries)} entries already registered in POM_HEIGHT_REGISTRY.")
        return

    block = f"\n  // Room: {room} (Nano Banana 3 registered POM heightmaps)\n" + "\n".join(new_lines)
    updated = src[:m.end(2)] + block + src[m.start(3):]
    with open(glb_js_p, "w", encoding="utf-8") as f:
        f.write(updated)
    print(f"[{room}] Registered {len(new_lines)} new POM heightmaps in js/models/glb-loader.js.")


def cmd_apply_room(room, revert_skus=None, next_ver=None):
    """Copy kept staged models + heightmaps for `room` into /workspace/models/<room>/, register POM, bump version."""
    revert_set = set(revert_skus or [])
    tasks = [t for t in get_room_tasks(room) if t["sku"] not in BATCH1_DONE and t["sku"] not in NO_PHOTO_SKIP]
    os.makedirs(BACKUP_DIR, exist_ok=True)

    kept_entries = []
    reverted_list = []
    skipped_missing = []
    for t in tasks:
        fn = t["fname"]
        sku = t["sku"]
        rec = load_ledger(room, fn)
        if not rec:
            if sku in revert_set or fn in revert_set:
                skipped_missing.append(fn)
                save_ledger(room, fn, {"status": "reverted", "room": room, "sku": sku, "fname": fn, "reason": "no_nb3_maps"})
                continue
            raise RuntimeError(f"Missing ledger for {room}/{fn} — cannot apply incomplete room!")
        if sku in revert_set or fn in revert_set:
            rec["status"] = "reverted"
            save_ledger(room, fn, rec)
            reverted_list.append(fn)
            # Ensure original GLB untouched & no stray heightmap
            h_dst = f"/workspace/models/{room}/{fn}-height.webp"
            if os.path.isfile(h_dst):
                os.remove(h_dst)
            continue

        if rec.get("status") not in ("staged", "applied"):
            raise RuntimeError(f"SKU {room}/{fn} has status={rec.get('status')} — pass --revert {fn} or fix first!")

        glb_dst = f"/workspace/models/{room}/{fn}.glb"
        h_dst = f"/workspace/models/{room}/{fn}-height.webp"
        bak = os.path.join(BACKUP_DIR, f"{room}_{fn}_BEFORE.glb")
        if os.path.isfile(glb_dst) and not os.path.isfile(bak):
            shutil.copy2(glb_dst, bak)

        shutil.copy2(rec["staged_glb"], glb_dst)
        shutil.copy2(rec["staged_height"], h_dst)
        rec["status"] = "applied"
        save_ledger(room, fn, rec)
        kept_entries.append((fn, rec["pom_preset"]))

    register_room_in_glb_loader(room, kept_entries)
    if next_ver:
        bump_asset_version(next_ver)
    print(f"[{room}] APPLIED {len(kept_entries)} kept SKUs, REVERTED {len(reverted_list)} ({reverted_list}).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["status", "process-fast", "process-hy3d", "contact-sheet", "apply-room"], required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--rooms", nargs="*", default=None)
    parser.add_argument("--skus", nargs="*", default=None)
    parser.add_argument("--room", default=None)
    parser.add_argument("--revert", nargs="*", default=None)
    parser.add_argument("--next-ver", default=None)
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()

    if args.mode == "status":
        cmd_status(args.rooms)
    elif args.mode == "process-fast":
        cmd_process_fast(workers=args.workers, rooms=args.rooms, retry_failed=args.retry_failed)
    elif args.mode == "process-hy3d":
        cmd_process_hy3d(workers=args.workers, threads=args.threads, rooms=args.rooms, retry_failed=args.retry_failed, skus=args.skus)
    elif args.mode == "contact-sheet":
        if not args.room:
            raise SystemExit("--room required for contact-sheet")
        cmd_contact_sheet(args.room)
    elif args.mode == "apply-room":
        if not args.room:
            raise SystemExit("--room required for apply-room")
        cmd_apply_room(args.room, revert_skus=args.revert, next_ver=args.next_ver)


if __name__ == "__main__":
    main()
