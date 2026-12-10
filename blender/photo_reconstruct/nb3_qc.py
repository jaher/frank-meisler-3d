"""
Nano Banana 3 Map Quality Control, Registration Check & Normal Polarity Normalizer.

Validates pixel registration between Nano Banana 3 outputs (enhanced_photo, albedo,
height, depth, normal) and enforces OpenGL tangent-space normal polarity (+X right,
+Y up, +Z out) verified directly against the registered heightmap gradients.
"""

import os
import numpy as np
from PIL import Image


def _load_rgb(path, crop_box=None, target_size=None):
    im = Image.open(path).convert("RGB")
    if crop_box is not None:
        W, H = im.size
        im = im.crop((
            int(round(W * crop_box[0])),
            int(round(H * crop_box[1])),
            int(round(W * crop_box[2])),
            int(round(H * crop_box[3])),
        ))
    if target_size is not None and im.size != target_size:
        im = im.resize(target_size, Image.LANCZOS)
    return im


def _load_gray(path, crop_box=None, target_size=None):
    im = Image.open(path).convert("L")
    if crop_box is not None:
        W, H = im.size
        im = im.crop((
            int(round(W * crop_box[0])),
            int(round(H * crop_box[1])),
            int(round(W * crop_box[2])),
            int(round(H * crop_box[3])),
        ))
    if target_size is not None and im.size != target_size:
        im = im.resize(target_size, Image.LANCZOS)
    return im


def measure_edge_alignment(ref_gray_f, map_gray_f, max_shift=4):
    """Find best integer pixel shift (dx, dy) maximizing Sobel edge correlation."""
    ea = np.hypot(ref_gray_f[1:-1, 2:] - ref_gray_f[1:-1, :-2], ref_gray_f[2:, 1:-1] - ref_gray_f[:-2, 1:-1])
    eb = np.hypot(map_gray_f[1:-1, 2:] - map_gray_f[1:-1, :-2], map_gray_f[2:, 1:-1] - map_gray_f[:-2, 1:-1])
    pad = max_shift + 2
    ea_c = ea[pad:-pad, pad:-pad].ravel()
    ea_std = float(ea_c.std())
    if ea_std < 1e-6:
        return 0.0, 0, 0
    best = (-2.0, 0, 0)
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            eb_s = np.roll(np.roll(eb, dy, axis=0), dx, axis=1)[pad:-pad, pad:-pad].ravel()
            if float(eb_s.std()) < 1e-6:
                continue
            c = float(np.corrcoef(ea_c, eb_s)[0, 1])
            if c > best[0]:
                best = (c, dx, dy)
    return best


def verify_and_fix_normal_polarity(normal_rgb_u8, height_f01):
    """
    Compare tangent-space normal map (R, G) against heightmap gradients (-dh/dx, +dh/dy_down)
    and automatically correct inverted X (-X) or DirectX Y (-Y) channels to strict OpenGL
    tangent space (+X right, +Y up, +Z out).
    """
    n = normal_rgb_u8.astype(np.float32) / 255.0 * 2.0 - 1.0
    dh_dx = (height_f01[1:-1, 2:] - height_f01[1:-1, :-2]) * 0.5
    dh_dy_down = (height_f01[2:, 1:-1] - height_f01[:-2, 1:-1]) * 0.5
    nx = n[1:-1, 1:-1, 0]
    ny = n[1:-1, 1:-1, 1]

    # Mask to pixels with meaningful gradient so flat background noise does not dilute correlation
    gmag = np.hypot(dh_dx, dh_dy_down)
    mask = gmag > np.percentile(gmag, 65)
    if mask.sum() < 100:
        mask = np.ones_like(gmag, dtype=bool)

    corr_x = float(np.corrcoef(nx[mask], (-dh_dx)[mask])[0, 1])
    corr_y = float(np.corrcoef(ny[mask], (+dh_dy_down)[mask])[0, 1])

    flip_x = corr_x < -0.05
    flip_y = corr_y < -0.05

    out = n.copy()
    if flip_x:
        out[..., 0] = -out[..., 0]
    if flip_y:
        out[..., 1] = -out[..., 1]
    # Re-normalize unit length with positive Z hemisphere
    out[..., 2] = np.clip(out[..., 2], 0.05, 1.0)
    norm_len = np.sqrt(np.sum(out * out, axis=-1, keepdims=True)) + 1e-8
    out = out / norm_len
    out_u8 = np.clip((out * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    return out_u8, {
        "raw_corr_x": round(corr_x, 4),
        "raw_corr_y": round(corr_y, 4),
        "flipped_x": bool(flip_x),
        "flipped_y": bool(flip_y),
    }


def normalize_height_01(height_u8, p_low=1.5, p_high=99.2):
    """Percentile-stretch grayscale heightmap cleanly into [0, 1] without clipping relief domes."""
    hf = height_u8.astype(np.float32) / 255.0
    lo = float(np.percentile(hf, p_low))
    hi = float(np.percentile(hf, p_high))
    if hi - lo < 0.05:
        return hf
    return np.clip((hf - lo) / (hi - lo), 0.0, 1.0)


def find_sku_maps(nb3_dir, sku):
    """Locate available Nano Banana 3 output files for a SKU (or 'test' proof prefix)."""
    out = {}
    keys = ["enhanced_photo", "albedo", "height", "normal", "depth"]
    for k in keys:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            p = os.path.join(nb3_dir, f"{sku}-{k}{ext}")
            if os.path.isfile(p):
                out[k] = p
                break
    return out


def inspect_and_normalize_nb3_set(nb3_dir, sku, out_dir=None, crop_box=None, max_sz=1024):
    """
    Validate all available Nano Banana 3 maps for `sku`, fix normal polarity to OpenGL (+X, +Y, +Z),
    check pixel alignment, and optionally write normalized maps into `out_dir`.
    """
    paths = find_sku_maps(nb3_dir, sku)
    report = {
        "sku": sku,
        "found": sorted(paths.keys()),
        "paths": paths,
        "ok": False,
        "warnings": [],
    }
    if not paths:
        return report

    # Determine canonical target size from albedo or enhanced_photo or height
    anchor_key = next((k for k in ("albedo", "enhanced_photo", "height", "normal") if k in paths), None)
    anchor_im = _load_rgb(paths[anchor_key], crop_box=crop_box)
    W, H = anchor_im.size
    if max(W, H) > max_sz:
        scale = max_sz / float(max(W, H))
        W, H = max(64, int(round(W * scale))), max(64, int(round(H * scale)))
    target_size = (W, H)
    report["size"] = [W, H]

    loaded = {}
    for k in ("enhanced_photo", "albedo"):
        if k in paths:
            loaded[k] = _load_rgb(paths[k], crop_box=crop_box, target_size=target_size)
    for k in ("height", "depth"):
        if k in paths:
            loaded[k] = _load_gray(paths[k], crop_box=crop_box, target_size=target_size)
    if "normal" in paths:
        loaded["normal"] = _load_rgb(paths["normal"], crop_box=crop_box, target_size=target_size)

    ref_gray = None
    if "albedo" in loaded:
        ref_gray = np.asarray(loaded["albedo"].convert("L"), dtype=np.float32) / 255.0
    elif "enhanced_photo" in loaded:
        ref_gray = np.asarray(loaded["enhanced_photo"].convert("L"), dtype=np.float32) / 255.0

    # Check registration of height & depth against albedo/photo
    height_f = None
    if "height" in loaded:
        h_u8 = np.asarray(loaded["height"], dtype=np.uint8)
        height_f = normalize_height_01(h_u8)
        report["height_stats"] = {
            "raw_p2": round(float(np.percentile(h_u8, 2)), 1),
            "raw_p50": round(float(np.percentile(h_u8, 50)), 1),
            "raw_p98": round(float(np.percentile(h_u8, 98)), 1),
        }
        if ref_gray is not None:
            corr, dx, dy = measure_edge_alignment(ref_gray, height_f)
            report["height_alignment"] = {"corr": round(corr, 4), "dx": dx, "dy": dy}
            if abs(dx) > 2 or abs(dy) > 2:
                report["warnings"].append(f"Height map shifted by ({dx}, {dy}) px vs reference!")

    if "depth" in loaded:
        d_u8 = np.asarray(loaded["depth"], dtype=np.uint8)
        d_f = normalize_height_01(d_u8)
        if height_f is not None:
            hd_corr = float(np.corrcoef(height_f.ravel(), d_f.ravel())[0, 1])
            report["height_vs_depth_corr"] = round(hd_corr, 4)
            if hd_corr < 0.0:
                report["warnings"].append(f"Height and depth have negative correlation ({hd_corr:.3f}) — check polarity!")

    normal_fixed_im = None
    if "normal" in loaded:
        n_u8 = np.asarray(loaded["normal"], dtype=np.uint8)
        if height_f is not None:
            fixed_u8, pol = verify_and_fix_normal_polarity(n_u8, height_f)
            report["normal_polarity"] = pol
            normal_fixed_im = Image.fromarray(fixed_u8, "RGB")
        else:
            normal_fixed_im = loaded["normal"]

    if out_dir is not None:
        os.makedirs(out_dir, exist_ok=True)
        if "enhanced_photo" in loaded:
            loaded["enhanced_photo"].save(os.path.join(out_dir, "enhanced_photo.png"))
        if "albedo" in loaded:
            loaded["albedo"].save(os.path.join(out_dir, "albedo.png"))
        if height_f is not None:
            h_norm_u8 = np.clip(height_f * 255.0, 0, 255).astype(np.uint8)
            Image.fromarray(h_norm_u8, "L").save(os.path.join(out_dir, "height.png"))
        if "depth" in loaded:
            loaded["depth"].save(os.path.join(out_dir, "depth.png"))
        if normal_fixed_im is not None:
            normal_fixed_im.save(os.path.join(out_dir, "normal_gl.png"))

    report["ok"] = True
    return report
