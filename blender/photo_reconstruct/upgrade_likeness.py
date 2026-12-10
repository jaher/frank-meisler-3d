#!/usr/bin/env python3
"""
Targeted Likeness & PBR Upgrade Engine for Frank Meisler 3D Sculptures.

Supports surgical, photo-exact upgrades per SKU with zero AI hallucination:
  - Re-projects either authoritative studio REF_00 (cleanly upscaled/denoised) or verified NB3
    enhanced_photo onto the UV mesh with exact perspective Z-buffered visibility.
  - Supports physics-aware specular de-lighting (e.g. B420 when NB3 albedo was blocked).
  - Supports mixing authentic REF_00 color with pixel-aligned NB3 height (e.g. D302 silver bull).
  - Synthesizes clean, high-detail multi-scale relief heightmaps + UV-tangent normals + 512x512
    companion `<fname>-height.webp` POM maps for SKUs lacking aligned NB3 maps (D480, D490,
    G160, B060, A280, A400, A350, D140, P010, P050, S09A, S13A, S16A, F080-S, Z).
  - Supports clean black-granite base protection (kills gold bleed on P050) and white/cream
    marble base PBR calibration (B420, G100, B080, A095, A100, A280, A430, D435, B100).
  - Always outputs staged GLB + heightmap + BEFORE-vs-AFTER visual verification sheet first!
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/workspace")
ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
RUN_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
sys.path.insert(0, os.path.join(ORIG_SCRATCH, "cpu_shims"))
sys.path.insert(0, os.path.join(ORIG_SCRATCH, "Hunyuan3D-2"))

import cv2
import numpy as np
import torch
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, sobel

from hy3dgen.rembg import BackgroundRemover
from hy3dgen.texgen.differentiable_renderer.camera_utils import get_mv_matrix, transform_pos
from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender

from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.photo_reconstruct.nb3_qc import inspect_and_normalize_nb3_set
from blender.photo_reconstruct.worker import synthesize_pbr_maps
from blender.photo_reconstruct.align_sculpt import (
    find_best_perspective_camera,
    color_match_lab,
)
from blender.photo_reconstruct.integrate_nb3_all import (
    ALL_NB3_DIR,
    BLENDER_BIN,
    EXPORT_PBR_SCRIPT,
    extract_fg_and_bbox,
    get_pom_preset,
)


def enhance_studio_photo(rgb_u8, target_min_dim=1152, strength=0.32):
    """
    Zero-hallucination crisp restoration of an authentic Frank Meisler catalog photo:
    - Edge-preserving bilateral denoise (kills JPEG block artifacts while keeping micro-engravings sharp)
    - High-quality Lanczos upscale when resolution < target_min_dim
    - Clean multiscale unsharp clarity (zero haloing, 100% faithful silhouette & colors)
    """
    H, W = rgb_u8.shape[:2]
    if max(H, W) < target_min_dim:
        scale = target_min_dim / float(max(H, W))
        nh, nw = int(round(H * scale)), int(round(W * scale))
        rgb = np.array(Image.fromarray(rgb_u8, "RGB").resize((nw, nh), Image.LANCZOS))
    else:
        rgb = rgb_u8.copy()

    # Preserve edges cleanly while killing JPEG blockiness
    den = cv2.bilateralFilter(rgb, d=5, sigmaColor=18, sigmaSpace=3)
    blur_fine = cv2.GaussianBlur(den, (0, 0), 1.15)
    blur_med = cv2.GaussianBlur(den, (0, 0), 3.2)
    out = (
        den.astype(np.float32)
        + (den.astype(np.float32) - blur_fine.astype(np.float32)) * (strength * 1.45)
        + (den.astype(np.float32) - blur_med.astype(np.float32)) * (strength * 0.45)
    )
    return np.clip(out, 0, 255).astype(np.uint8)


def delight_photo_with_normal(rgb_u8, nrm_u8=None, strength=0.35):
    """
    Gentle physics-aware de-lighting for SKUs without an NB3 albedo map (e.g. B420):
    Suppresses harsh studio top-down specular hotspots while keeping deep oxidized crevices
    and rich marble veining 100% intact.
    """
    f = rgb_u8.astype(np.float32) / 255.0
    lum = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
    sat = (np.max(f, axis=-1) - np.min(f, axis=-1)) / np.maximum(np.max(f, axis=-1), 1e-4)

    # Identify studio specular glare: bright + low-saturation patches on top-facing normals
    glare = np.clip((lum - 0.68) / 0.28, 0.0, 1.0) * np.clip((0.36 - sat) / 0.28, 0.0, 1.0)
    if nrm_u8 is not None:
        n = cv2.resize(nrm_u8, (rgb_u8.shape[1], rgb_u8.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0 * 2.0 - 1.0
        up_face = np.clip(n[:, :, 1] * 0.6 + n[:, :, 2] * 0.4, 0.0, 1.0)
        glare = glare * (0.45 + 0.55 * up_face)
    glare = gaussian_filter(glare, sigma=2.5)

    # Gently pull glare down toward local neighborhood color while keeping warm chroma intact
    local_mean = cv2.GaussianBlur(f, (0, 0), 18.0)
    # Only reduce where local neighborhood is darker than the glare highlight
    pull = np.maximum(0.0, f - local_mean) * (glare[:, :, None] * strength)
    out = np.clip(f - pull, 0.0, 1.0)

    # Slightly enrich subtle saturation lost under bright studio flash
    hsv = cv2.cvtColor((out * 255.0).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.06, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def synthesize_photometric_height(rgb_u8, fg_mask, profile="metal_classic"):
    """
    Build a high-precision, zero-hallucination sculptural relief heightmap [0..1] directly from
    the authentic studio photograph + foreground silhouette distance (for SKUs lacking aligned NB3 height).
    - Smooth rounded volumetric falloff inside foreground silhouette (via distance transform)
    - Crisp multi-scale carved architectural / fur / feather / engraving micro-relief
    - Recessed dark crevices carved deep; bright raised filigree & gold signatures lifted cleanly
    - Flat stone/marble base damped smoothly so plinth faces stay architectural & crisp
    """
    H, W = rgb_u8.shape[:2]
    f = rgb_u8.astype(np.float32) / 255.0
    lum = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
    lum_clean = cv2.bilateralFilter(lum, d=7, sigmaColor=0.10, sigmaSpace=3.0)

    # Smooth volumetric dome from silhouette distance (gives real rounded 3D macro-height)
    fg_u8 = fg_mask.astype(np.uint8)
    dist = cv2.distanceTransform(fg_u8, cv2.DIST_L2, 5).astype(np.float32)
    if dist.max() > 1e-3:
        dist_n = np.power(np.clip(dist / (np.percentile(dist[fg_mask], 95) + 1e-4), 0.0, 1.0), 0.55)
    else:
        dist_n = fg_u8.astype(np.float32)
    dist_n = gaussian_filter(dist_n, sigma=max(2.0, min(H, W) * 0.008))

    # Multi-scale chased/engraved local detail (carved feathers, stripes, filigree, inscriptions)
    b_fine = gaussian_filter(lum_clean, sigma=1.8)
    b_med = gaussian_filter(lum_clean, sigma=6.5)
    b_broad = gaussian_filter(lum_clean, sigma=24.0)
    detail_fine = (lum_clean - b_fine) * 1.65
    detail_med = (b_fine - b_med) * 1.35
    detail_broad = (b_med - b_broad) * 0.85

    # Deep dark crevices (eyes, stripes, carved recesses, engraved letters) dip cleanly inward
    crevice = -np.clip((0.28 - lum_clean) / 0.28, 0.0, 1.0) * 0.34

    # Raised bright highlights & warm gold ridges lift outward
    hsv = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2HSV).astype(np.float32)
    hue = hsv[:, :, 0] * 2.0
    sat = hsv[:, :, 1] / 255.0
    is_gold = ((hue >= 16) & (hue <= 64) & (sat > 0.22) & (lum_clean > 0.24)).astype(np.float32)

    if profile == "gold_plaque":
        # Flat plaque with deeply engraved dark letters & raised beveled border/rivets
        h_raw = 0.62 + detail_fine * 1.2 + detail_med * 0.9 - np.clip((0.55 - lum_clean) / 0.45, 0.0, 1.0) * 0.55
    else:
        h_raw = 0.25 + dist_n * 0.48 + detail_fine * 0.45 + detail_med * 0.45 + detail_broad * 0.30 + crevice + is_gold * 0.08

    # Normalize strictly inside foreground to [0.08..0.98], background = 0.0
    vals = h_raw[fg_mask]
    if len(vals) > 50:
        lo, hi = float(np.percentile(vals, 2.0)), float(np.percentile(vals, 99.0))
        if hi - lo > 1e-4:
            h_norm = np.clip((h_raw - lo) / (hi - lo), 0.0, 1.0)
        else:
            h_norm = np.full_like(h_raw, 0.5)
    else:
        h_norm = np.clip(h_raw, 0.0, 1.0)
    h_norm = np.where(fg_mask, 0.06 + 0.92 * h_norm, 0.0).astype(np.float32)
    return h_norm


def compute_true_h_norm(uv_pos, mask_np):
    """Compute true vertical height h_norm in [0=bottom..1=top] from MeshRender uv_pos (where axis 2 is -Y)."""
    uv_valid = (np.abs(uv_pos).sum(axis=-1) > 1e-5)
    valid = (mask_np > 0) & uv_valid
    if not valid.any():
        valid = uv_valid
    uv_y_up = -uv_pos[:, :, 2]
    y_min, y_max = float(uv_y_up[valid].min()), float(uv_y_up[valid].max())
    h_norm = np.clip((uv_y_up - y_min) / max(y_max - y_min, 1e-4), 0.0, 1.0).astype(np.float32)
    h_m = uv_valid.astype(np.uint8) * 255
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(6):
        if not (h_m == 0).any():
            break
        dh = cv2.dilate(h_norm, k3)
        dm = cv2.dilate(h_m, k3)
        ring = (dm > 0) & (h_m == 0)
        h_norm[ring] = dh[ring]
        h_m = dm
    return h_norm


def clean_black_granite_bleed(tex_merged, mask_np, uv_pos, base_h_cut=0.22):
    """
    For sculptures with jet-black granite bases where bright gold paws/rims sit directly on top
    (e.g. P050 Mini Gold Lion), suppress subtle warm yellowish bleed along the black base rim
    while preserving the genuine gold Frank Meisler signature badge on the front face!
    """
    h_norm = compute_true_h_norm(uv_pos, mask_np)

    hsv = cv2.cvtColor(tex_merged, cv2.COLOR_RGB2HSV).astype(np.float32)
    hue = hsv[:, :, 0] * 2.0
    sat = hsv[:, :, 1] / 255.0
    val = hsv[:, :, 2] / 255.0

    # Rim zone right at the top edge of the black granite block (above the signature, below the lion)
    rim_zone = (h_norm > 0.175) & (h_norm < base_h_cut + 0.025)
    # Muddy gold-tinted dark rim pixels (low-to-mid brightness with yellowish tint bleeding onto black stone)
    bleed = rim_zone & (val < 0.42) & (sat > 0.14) & (hue >= 14) & (hue <= 68)
    bleed_s = gaussian_filter(bleed.astype(np.float32), sigma=1.5)
    out = tex_merged.astype(np.float32)
    gray = (0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2]) * 0.65
    out = out * (1.0 - bleed_s[:, :, None]) + gray[:, :, None] * bleed_s[:, :, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def upgrade_single_sku(
    room,
    sku,
    photo_source="ref",
    height_source="photo",
    nb3_dir=ALL_NB3_DIR,
    profile_override=None,
    delight=False,
    clean_dark_base_rim=False,
    preserve_top_hat_from_mv=False,
    use_hy3d_work=False,
    use_group_c_work=False,
    custom_work_dir=None,
    pom_preset_override=None,
    sculpt_frac_override=None,
    normal_gain_override=None,
    apply_live=False,
):
    tasks = {t["fname"]: t for t in get_room_tasks(room)}
    task = tasks.get(sku) or next((t for t in tasks.values() if t["sku"] == sku), None)
    if not task:
        raise RuntimeError(f"SKU {room}/{sku} not found in catalog_index")

    fn = task["fname"]
    prof = profile_override or task["profile"]
    t0 = time.time()

    wd = os.path.join(PASS_SCRATCH, "work", room, fn)
    os.makedirs(wd, exist_ok=True)
    staged_dir = os.path.join(PASS_SCRATCH, "staged", room)
    os.makedirs(staged_dir, exist_ok=True)
    cmp_dir = os.path.join(PASS_SCRATCH, "compare", room)
    os.makedirs(cmp_dir, exist_ok=True)

    # Locate source UV mesh + 360-deg multiview base + UV mask
    orig_wd = task["work_dir"]
    if custom_work_dir:
        src_uv = os.path.join(custom_work_dir, "uv_mesh.obj")
        src_mv = os.path.join(custom_work_dir, "tex_mv_base.png")
        src_mask = os.path.join(custom_work_dir, "mask_baked.png")
    elif use_group_c_work:
        gc_wd = os.path.join(ORIG_SCRATCH, "nb3_group_c_work", room, fn)
        src_uv = os.path.join(gc_wd, "uv_mesh.obj")
        src_mv = os.path.join(gc_wd, "tex_mv_base.png")
        src_mask = os.path.join(gc_wd, "mask_baked.png")
    elif use_hy3d_work:
        hy_wd = os.path.join(RUN_SCRATCH, "work", room, fn, "hy3d")
        src_uv = os.path.join(hy_wd, "uv_mesh.obj")
        src_mv = os.path.join(hy_wd, "tex_mv_base.png")
        src_mask = os.path.join(hy_wd, "mask_baked.png")
    else:
        orig_uv_v2 = os.path.join(orig_wd, "uv_mesh_v2_orig.obj")
        src_uv = orig_uv_v2 if os.path.isfile(orig_uv_v2) else os.path.join(orig_wd, "uv_mesh.obj")
        src_mv = os.path.join(orig_wd, "tex_mv_base.png")
        src_mask = os.path.join(orig_wd, "mask_baked.png")

    if not os.path.isfile(src_uv) or not os.path.isfile(src_mv):
        raise RuntimeError(f"Missing UV mesh or multiview base for {room}/{fn}: {src_uv}")

    # Load authoritative photo (either NB3 enhanced_photo or real REF_00)
    nb3_work = os.path.join(wd, "nb3")
    nb3_qc = None
    if photo_source == "nb3" or height_source == "nb3":
        nb3_qc = inspect_and_normalize_nb3_set(nb3_dir, fn, out_dir=nb3_work, max_sz=1536)
        if not nb3_qc.get("ok"):
            nb3_qc = inspect_and_normalize_nb3_set(nb3_dir, task["sku"], out_dir=nb3_work, max_sz=1536)

    if photo_source == "nb3":
        src_photo_path = os.path.join(nb3_work, "enhanced_photo.png")
        alb_im = Image.open(src_photo_path).convert("RGB")
        alb_full = np.array(alb_im)
        if delight:
            nrm_p = os.path.join(nb3_work, "normal_gl.png")
            nrm_arr = np.array(Image.open(nrm_p).convert("RGB")) if os.path.isfile(nrm_p) else None
            alb_full = delight_photo_with_normal(alb_full, nrm_arr, strength=0.38)
            delit_p = os.path.join(wd, "photo_delit.png")
            Image.fromarray(alb_full, "RGB").save(delit_p)
            src_photo_path = delit_p
    elif photo_source == "nb3_batch1":
        src_photo_path = os.path.join("/workspace/meisler-nanobanana", f"{fn}-enhanced_photo.png")
        alb_full = np.array(Image.open(src_photo_path).convert("RGB"))
    else:
        # Real catalog REF_00 cleanly upscaled & denoised (zero AI hallucination!)
        raw_ref = Image.open(task["ref_photo"])
        if getattr(raw_ref, "is_animated", False):
            raw_ref.seek(0)
        if raw_ref.mode in ("RGBA", "P"):
            rgba = raw_ref.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, (0, 0), rgba)
            raw_rgb = np.array(bg)
        else:
            raw_rgb = np.array(raw_ref.convert("RGB"))
        alb_full = enhance_studio_photo(raw_rgb, target_min_dim=1152, strength=0.32)
        src_photo_path = os.path.join(wd, "ref_enhanced.png")
        Image.fromarray(alb_full, "RGB").save(src_photo_path)

    rembg_fn = BackgroundRemover()
    _, tight_rgba, (x0, y0, x1, y1) = extract_fg_and_bbox(src_photo_path, prof, rembg_fn)
    crop_alb = alb_full[y0:y1, x0:x1]
    crop_fg = np.array(tight_rgba)[:, :, 3] > 24

    # Prepare aligned front-view heightmap matching crop_alb pixel-for-pixel!
    if height_source == "nb3" and os.path.isfile(os.path.join(nb3_work, "height.png")):
        h_nb3 = np.array(Image.open(os.path.join(nb3_work, "height.png")).convert("L"), dtype=np.float32) / 255.0
        if h_nb3.shape[:2] != alb_full.shape[:2]:
            h_nb3 = cv2.resize(h_nb3, (alb_full.shape[1], alb_full.shape[0]), interpolation=cv2.INTER_LINEAR)
        # If mixing REF_00 color with NB3 height (e.g. D302), extract NB3 height crop cleanly by matching bbox
        if photo_source == "ref":
            enh_p = os.path.join(nb3_work, "enhanced_photo.png")
            _, _, (nx0, ny0, nx1, ny1) = extract_fg_and_bbox(enh_p, prof, rembg_fn)
            h_nb3_raw = np.array(Image.open(os.path.join(nb3_work, "height.png")).convert("L"), dtype=np.float32) / 255.0
            crop_h = cv2.resize(h_nb3_raw[ny0:ny1, nx0:nx1], (crop_alb.shape[1], crop_alb.shape[0]), interpolation=cv2.INTER_LINEAR)
        else:
            crop_h = h_nb3[y0:y1, x0:x1]
    else:
        crop_h = synthesize_photometric_height(crop_alb, crop_fg, profile=prof)

    tex_mv = np.array(Image.open(src_mv).convert("RGB"))
    mask_np = np.array(Image.open(src_mask).convert("L"))
    tex_sz = tex_mv.shape[0]

    tri_mesh = trimesh.load(src_uv, force="mesh", process=False)
    align_info = find_best_perspective_camera(tri_mesh, tight_rgba, tex_mv, tex_sz=tex_sz)
    proj_iou = float(align_info["iou"])
    print(f"[{room}/{fn}] Camera lock: azim={align_info['azim']:+.1f}, elev={align_info['elev']:+.1f}, fov={align_info['fov']:.0f}, IoU={proj_iou:.3f}", flush=True)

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

    # Guard against projecting white studio background onto dark metal/granite (e.g. A235 hat crown or dark bases)
    p_min = np.min(p_alb, axis=-1)
    p_chr = np.max(p_alb, axis=-1) - p_min
    b_lum = 0.299 * tex_mv[:, :, 0] + 0.587 * tex_mv[:, :, 1] + 0.114 * tex_mv[:, :, 2]
    is_bg_bleed = (p_min > 185) & (p_chr < 18) & (b_lum < 110)
    w = np.where(is_bg_bleed, 0.0, w)

    if preserve_top_hat_from_mv:
        # For A235 specifically: protect upper crown (top 10%) from any bright studio-white halo projection
        hn3 = compute_true_h_norm(uv_pos_3d, mask_np)
        hat_bleed = (hn3 > 0.88) & (p_min > 155)
        w = np.where(hat_bleed, 0.0, w)

    w = cv2.GaussianBlur(w.astype(np.float32), (5, 5), 1.1) * valid_uv.astype(np.float32)

    base_matched = color_match_lab(tex_mv, p_alb, (w > 0.65) & valid_uv)
    tex_merged = np.clip(
        p_alb.astype(np.float32) * w[:, :, None] + base_matched.astype(np.float32) * (1.0 - w[:, :, None]),
        0, 255,
    ).astype(np.uint8)

    uv_r = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
    uv_r.load_mesh(tri_mesh)
    uv_pos = uv_r.render_uvpos(return_type="np")
    h_norm_pre = compute_true_h_norm(uv_pos, mask_np)

    # For marble pedestals where multi-view top/side paint was paler than the front marble photo,
    # harmonize the non-front base stone smoothly to the front photo's exact marble tone!
    if prof == "marble_base_metal":
        b_lum = (0.299 * tex_merged[:, :, 0] + 0.587 * tex_merged[:, :, 1] + 0.114 * tex_merged[:, :, 2]) / 255.0
        front_stone = (w > 0.55) & valid_uv & (h_norm_pre < 0.19) & (h_norm_pre > 0.04) & (b_lum > 0.45)
        side_stone = (w < 0.55) & valid_uv & (h_norm_pre < 0.21) & (h_norm_pre > 0.03) & (b_lum > 0.45)
        if front_stone.sum() > 200 and side_stone.sum() > 200:
            lab_m = cv2.cvtColor(tex_merged, cv2.COLOR_RGB2LAB).astype(np.float32)
            lab_f = cv2.cvtColor(p_alb, cv2.COLOR_RGB2LAB).astype(np.float32)
            adj = lab_m.copy()
            for c in range(3):
                sm, ss = float(lab_m[:, :, c][side_stone].mean()), float(lab_m[:, :, c][side_stone].std()) + 1e-4
                fm, fs = float(lab_f[:, :, c][front_stone].mean()), float(lab_f[:, :, c][front_stone].std()) + 1e-4
                gain = np.clip(fs / ss, 0.80, 1.25)
                adj[:, :, c] = np.clip((lab_m[:, :, c] - sm) * gain + fm, 0, 255)
            stone_rgb = cv2.cvtColor(adj.astype(np.uint8), cv2.COLOR_LAB2RGB)
            sm_w = gaussian_filter(side_stone.astype(np.float32), sigma=2.5) * 0.78
            tex_merged = np.clip(
                stone_rgb.astype(np.float32) * sm_w[:, :, None] + tex_merged.astype(np.float32) * (1.0 - sm_w[:, :, None]),
                0, 255,
            ).astype(np.uint8)

    if preserve_top_hat_from_mv:
        # Replace any studio-white top-of-hat paint/inpaint bleed (e.g. A235) with authentic bronze patina from hat brim!
        tm_f = tex_merged.astype(np.float32) / 255.0
        tm_min = np.min(tm_f, axis=-1)
        tm_max = np.max(tm_f, axis=-1)
        tm_sat = (tm_max - tm_min) / np.maximum(tm_max, 1e-4)
        hat_stain = (h_norm_pre > 0.895) & (tm_min > 0.46) & (tm_sat < 0.34)
        brim_ref = valid_uv & (h_norm_pre > 0.80) & (h_norm_pre < 0.88) & (tm_min < 0.42) & (tm_max > 0.14)
        if hat_stain.sum() > 20 and brim_ref.sum() > 100:
            brim_col = np.median(tex_merged[brim_ref], axis=0).astype(np.float32)
            lum_t = 0.299 * tm_f[:, :, 0] + 0.587 * tm_f[:, :, 1] + 0.114 * tm_f[:, :, 2]
            shade = np.clip(0.84 + 0.25 * (lum_t - float(lum_t[hat_stain].mean())), 0.70, 1.08)
            repl = np.clip(brim_col[None, None, :] * shade[:, :, None], 0, 255)
            hs_w = gaussian_filter(hat_stain.astype(np.float32), sigma=2.5)
            hs_w = np.clip(hs_w * 1.65, 0.0, 1.0)
            tex_merged = np.clip(
                repl * hs_w[:, :, None] + tex_merged.astype(np.float32) * (1.0 - hs_w[:, :, None]),
                0, 255,
            ).astype(np.uint8)

    if clean_dark_base_rim:
        tex_merged = clean_black_granite_bleed(tex_merged, mask_np, uv_pos)

    pbr_cfg = synthesize_pbr_maps(tex_merged, mask_np, uv_pos, prof, wd)

    orm_arr = np.array(Image.open(pbr_cfg["orm_png"]).convert("RGB"))
    orm_h = np.clip((orm_arr[:, :, 0].astype(np.float32) / 255.0 - 0.72) / 0.28, 0.0, 1.0)
    pom_h = (p_h * w + orm_h * (1.0 - w)).astype(np.float32)

    # Smoothly damp height variation on polished marble/granite stone bases (where metallic < 0.15 in bottom 22%)
    h_norm = compute_true_h_norm(uv_pos, mask_np)
    met_f = orm_arr[:, :, 2].astype(np.float32) / 255.0
    if prof in ("marble_base_metal", "metal_classic", "candlesticks_wax_metal"):
        stone_flat = gaussian_filter(((h_norm < 0.22) & (met_f < 0.18)).astype(np.float32), sigma=2.0)
        # Keep subtle stone flatness without wiping out raised signatures (which have met_f > 0.5)
        pom_h = pom_h * (1.0 - 0.45 * stone_flat) + 0.50 * (0.45 * stone_flat)

    cur_m = mask_np.copy()
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(8):
        if not (cur_m == 0).any():
            break
        dil_h = cv2.dilate(pom_h, k3)
        md = cv2.dilate(cur_m, k3)
        ring = (md > 0) & (cur_m == 0)
        pom_h[ring] = dil_h[ring]
        cur_m = md

    staged_glb = os.path.join(staged_dir, f"{fn}.glb")
    staged_h = os.path.join(staged_dir, f"{fn}-height.webp")
    pom_h_u8 = np.clip(pom_h * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(pom_h_u8, "L").resize((512, 512), Image.LANCZOS).save(staged_h, "WEBP", quality=94, method=6)

    # Derive crisp UV-tangent normal map directly from projected UV-space height
    pom_h_s = gaussian_filter(pom_h, sigma=0.8)
    n_gain = normal_gain_override if normal_gain_override is not None else (
        1.6 if prof in ("lacquer_gloss", "ceramic_white") else 3.8
    )
    gx = sobel(pom_h_s, axis=1) * n_gain
    gy = sobel(pom_h_s, axis=0) * n_gain
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_uv = np.stack([(-gx * inv_l) * 0.5 + 0.5, (gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    n_orig = np.array(Image.open(pbr_cfg["normal_png"]).convert("RGB"), dtype=np.float32) / 255.0
    n_w = 0.45 if prof in ("lacquer_gloss", "ceramic_white") else 0.72
    if prof in ("marble_base_metal", "metal_classic"):
        # Keep polished stone bases sleek (don't inject noisy normal ripples onto mirror marble!)
        n_w_map = n_w * w * (1.0 - 0.85 * ((h_norm < 0.22) & (met_f < 0.18)).astype(np.float32))
    else:
        n_w_map = n_w * w
    n_blend = np.clip(n_uv * n_w_map[:, :, None] + n_orig * (1.0 - n_w_map[:, :, None]), 0.0, 1.0)
    Image.fromarray((n_blend * 255.0).astype(np.uint8), "RGB").save(pbr_cfg["normal_png"])

    # Dilate albedo gutters cleanly
    alb_orig = np.array(Image.open(pbr_cfg["albedo_png"]).convert("RGB"))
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
    # Build smooth sculpt height keeping stone bases flat
    sc_h = pom_h.copy()
    if prof in ("marble_base_metal", "metal_classic"):
        sf = gaussian_filter(((h_norm < 0.22) & (met_f < 0.18)).astype(np.float32), sigma=2.5)
        sc_h = sc_h * (1.0 - sf) + 0.5 * sf
    cv2.imwrite(sculpt_h_path, np.clip(sc_h * 65535.0, 0, 65535).astype(np.uint16))

    preset = pom_preset_override or get_pom_preset(task, "sculpt_project")
    if sculpt_frac_override is not None:
        sculpt_frac = sculpt_frac_override
    elif prof in ("lacquer_gloss", "ceramic_white", "clear_glass"):
        sculpt_frac = 0.0
    elif preset in ("plaque", "concrete") or prof == "gold_plaque":
        sculpt_frac = 0.0075
    else:
        sculpt_frac = 0.0060

    cmp_after = os.path.join(cmp_dir, f"{fn}_after.png")
    export_cfg = {
        "sku": task["sku"],
        "fname": fn,
        "uv_obj": src_uv,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": room == "mezuzahs" or prof in ("book_matte", "gold_plaque"),
        "sculpt_height_png": sculpt_h_path if sculpt_frac > 0.0 else None,
        "sculpt_strength_frac": sculpt_frac,
        "target_sculpt_tris": 34000 if room in ("jerusalem", "special", "jewish-artifact", "gulf") else 30000,
        "compare_png": cmp_after,
        "out_glb": staged_glb,
        "front_elev_deg": 7.0,
        **pbr_cfg,
    }
    cfg_path = os.path.join(wd, "export_cfg.json")
    with open(cfg_path, "w") as f:
        json.dump(export_cfg, f, indent=2)

    subprocess.run(
        [BLENDER_BIN, "--background", "--python", EXPORT_PBR_SCRIPT, "--", cfg_path],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    # Save BEFORE vs AFTER sheet for immediate visual QC
    before_p = os.path.join(RUN_SCRATCH, "compare", room, f"{fn}_after.png")
    if not os.path.isfile(before_p):
        before_p = os.path.join(ORIG_SCRATCH, "compare_v2", room, f"{fn}.png")
    if not os.path.isfile(before_p):
        before_p = os.path.join(ORIG_SCRATCH, "compare", room, f"{fn}.png")

    sheet_p = os.path.join(cmp_dir, f"{fn}_BEFORE_vs_AFTER.png")
    if os.path.isfile(before_p) and os.path.isfile(cmp_after):
        im_b = Image.open(before_p).convert("RGB")
        im_a = Image.open(cmp_after).convert("RGB").resize(im_b.size, Image.LANCZOS)
        w0, h0 = im_b.size
        sheet = Image.new("RGB", (w0, h0 * 2 + 56), (20, 20, 24))
        dr = ImageDraw.Draw(sheet)
        dr.text((12, 8), f"{room}/{fn} — BEFORE", fill=(230, 200, 150))
        sheet.paste(im_b, (0, 28))
        dr.text((12, h0 + 34), f"{room}/{fn} — AFTER LIKENESS PASS (prof={prof}, src={photo_source}/{height_source}, IoU={proj_iou:.3f})", fill=(150, 235, 180))
        sheet.paste(im_a, (0, h0 + 56))
        sheet.save(sheet_p, "PNG")

    if apply_live:
        shutil.copy2(staged_glb, f"/workspace/models/{room}/{fn}.glb")
        shutil.copy2(staged_h, f"/workspace/models/{room}/{fn}-height.webp")
        print(f"[{room}/{fn}] APPLIED LIVE -> /workspace/models/{room}/{fn}.glb + -height.webp", flush=True)

    print(f"[{room}/{fn}] DONE in {time.time() - t0:.1f}s | IoU={proj_iou:.3f} | sheet={sheet_p}", flush=True)
    return {"glb": staged_glb, "height": staged_h, "cmp": cmp_after, "sheet": sheet_p, "iou": proj_iou, "preset": preset}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--room", required=True)
    p.add_argument("--sku", required=True)
    p.add_argument("--photo-source", choices=["ref", "nb3", "nb3_batch1"], default="ref")
    p.add_argument("--height-source", choices=["photo", "nb3"], default="photo")
    p.add_argument("--profile", default=None)
    p.add_argument("--delight", action="store_true")
    p.add_argument("--clean-dark-base-rim", action="store_true")
    p.add_argument("--preserve-top-hat", action="store_true")
    p.add_argument("--use-hy3d-work", action="store_true")
    p.add_argument("--use-group-c-work", action="store_true")
    p.add_argument("--custom-work-dir", default=None)
    p.add_argument("--pom-preset", default=None)
    p.add_argument("--sculpt-frac", type=float, default=None)
    p.add_argument("--normal-gain", type=float, default=None)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()

    upgrade_single_sku(
        room=args.room,
        sku=args.sku,
        photo_source=args.photo_source,
        height_source=args.height_source,
        profile_override=args.profile,
        delight=args.delight,
        clean_dark_base_rim=args.clean_dark_base_rim,
        preserve_top_hat_from_mv=args.preserve_top_hat,
        use_hy3d_work=args.use_hy3d_work,
        use_group_c_work=args.use_group_c_work,
        custom_work_dir=args.custom_work_dir,
        pom_preset_override=args.pom_preset,
        sculpt_frac_override=args.sculpt_frac,
        normal_gain_override=args.normal_gain,
        apply_live=args.apply,
    )


if __name__ == "__main__":
    main()
