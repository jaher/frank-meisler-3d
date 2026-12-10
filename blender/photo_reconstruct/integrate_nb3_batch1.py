#!/usr/bin/env python3
"""
Master Batch 1 Nano Banana 3 Integration Orchestrator (Groups A, B, and C).

Designed to drop straight in the moment Muse copies the generated files into
/workspace/meisler-nanobanana/:
  - --mode qc      : Validate all present files (including test-* proof set), check pixel
                     registration, normal polarity (+X/+Y), and print readiness summary.
  - --mode group_a : Rebuild planar wall-art GLBs (WA-001, WA-002, WA-003, WA-006, WA-007)
                     with registered albedo + OpenGL normal + companion -height.webp for 64-step POM.
  - --mode group_b : Project registered front-view NB3 height/albedo/depth onto 3D UV space for
                     hero plaques (L020, L120, L130) & equirectangular sphere (K020), evaluate
                     image-to-3D depth perception faithfulness, export -height.webp + rebuild GLBs.
  - --mode group_c : Run Hunyuan3D + v3_sculpt rebuilds from NB3 enhanced_photo for lowest-res
                     SKUs (S13A, S09A, S16A, P050, F080-S) and render 3-panel BEFORE/AFTER/REF
                     contact sheets for strict keep-or-revert review.
  - --mode revert  : Instantly restore any SKU's backed-up BEFORE GLB and remove its -height.webp.

Run with ai3d_venv python for group_b / group_c (or system python3 for qc / group_a / revert):
  /home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/ai3d_venv/bin/python \
    /workspace/blender/photo_reconstruct/integrate_nb3_batch1.py --mode qc
"""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/workspace")

import numpy as np
from PIL import Image, ImageDraw

from blender.photo_reconstruct.nb3_qc import inspect_and_normalize_nb3_set

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
NB3_DIR = "/workspace/meisler-nanobanana"
BACKUP_DIR = os.path.join(SCRATCH, "nb3_backups")
CMP_DIR = os.path.join(SCRATCH, "nb3_compare")
BLENDER_BIN = "/blender/blender-5.2.2-linux-arm64/blender"
EXPORT_PBR_SCRIPT = "/workspace/blender/photo_reconstruct/blender_export_pbr.py"
GROUP_A_BLENDER = "/workspace/blender/rooms/modern/build_wall_art_nb3.py"

BATCH_1 = {
    "group_a": [
        ("modern", "WA-001", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("modern", "WA-002", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("jerusalem", "WA-003", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("modern", "WA-006", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("modern", "WA-007", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
    ],
    "group_b": [
        ("jerusalem", "L020", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("jerusalem", "L120", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("jewish-artifact", "L130", ["enhanced_photo", "albedo", "height", "normal", "depth"]),
        ("jerusalem", "K020", ["enhanced_photo", "height", "normal", "depth"]),
    ],
    "group_c": [
        ("klezmers", "S13A", ["enhanced_photo"]),
        ("klezmers", "S09A", ["enhanced_photo"]),
        ("klezmers", "S16A", ["enhanced_photo"]),
        ("animals", "P050", ["enhanced_photo"]),
        ("mezuzahs", "F080-S", ["enhanced_photo"]),
    ],
}


def backup_sku_glb(room, sku):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    src = f"/workspace/models/{room}/{sku}.glb"
    dst = os.path.join(BACKUP_DIR, f"{room}_{sku}_BEFORE.glb")
    if os.path.isfile(src) and not os.path.isfile(dst):
        shutil.copy2(src, dst)
    cmp_src = os.path.join(SCRATCH, "compare_v2", room, f"{sku}.png")
    cmp_dst = os.path.join(BACKUP_DIR, f"{room}_{sku}_BEFORE_cmp.png")
    if os.path.isfile(cmp_src) and not os.path.isfile(cmp_dst):
        shutil.copy2(cmp_src, cmp_dst)
    return dst


def run_qc():
    print(f"=== Nano Banana 3 QC Audit ({NB3_DIR}) ===")
    report = {"proof_test": inspect_and_normalize_nb3_set(NB3_DIR, "test"), "groups": {}}
    print(f"  [test] found={report['proof_test']['found']} align={report['proof_test'].get('height_alignment')} polarity={report['proof_test'].get('normal_polarity')}")

    total_expected, total_found = 0, 0
    for grp, items in BATCH_1.items():
        report["groups"][grp] = {}
        print(f"\n--- {grp.upper()} ---")
        for room, sku, expected in items:
            total_expected += len(expected)
            qc = inspect_and_normalize_nb3_set(NB3_DIR, sku)
            found = set(qc.get("found", []))
            total_found += len(found.intersection(expected))
            missing = [k for k in expected if k not in found]
            qc["expected"] = expected
            qc["missing"] = missing
            qc["ready"] = len(missing) == 0
            report["groups"][grp][sku] = qc
            status = "READY" if qc["ready"] else f"WAIT (missing {missing})"
            print(f"  {room:16s} {sku:8s} -> {status} | align={qc.get('height_alignment')} pol={qc.get('normal_polarity')}")

    report["progress"] = {"found": total_found, "expected": total_expected}
    out_p = os.path.join(NB3_DIR, "qc_report.json")
    with open(out_p, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nBatch 1 files ready: {total_found}/{total_expected} -> saved {out_p}")
    return report


def run_group_a(skus=None):
    target_skus = skus or [sku for _, sku, _ in BATCH_1["group_a"]]
    cmd = [BLENDER_BIN, "--background", "--python", GROUP_A_BLENDER, "--", "--skus", *target_skus]
    print("Running Group A Blender builder:", " ".join(cmd))
    subprocess.run(cmd, check=True)


GROUP_B_ALBEDO_MODE = {
    "L020": "enhanced_photo",  # Preserves crisp Hebrew arch inscription, Star of David, and gold contrast
    "L120": "albedo",          # Clean de-lit silver/gold hamsa with intact signature & cabochon
    "L130": "enhanced_photo",  # Preserves authentic gold Frank Meisler base signature (erased in NB3 albedo)
}


def _project_group_b_plaque(room, sku):
    """
    Project Muse's front-view Nano Banana 3 albedo/height/depth through align_sculpt's
    calibrated perspective camera onto the 3D plaque UV atlas, measure depth perception
    faithfulness vs real mesh Z-buffer, export models/<room>/<SKU>-height.webp, and
    re-export the sculpted PBR GLB cleanly.
    """
    sys.path.insert(0, os.path.join(SCRATCH, "cpu_shims"))
    sys.path.insert(0, os.path.join(SCRATCH, "Hunyuan3D-2"))
    import cv2
    import torch
    import trimesh
    from scipy.ndimage import sobel, gaussian_filter
    from hy3dgen.rembg import BackgroundRemover
    from hy3dgen.texgen.differentiable_renderer.camera_utils import get_mv_matrix, transform_pos
    from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
    from blender.photo_reconstruct.catalog_index import get_room_tasks
    from blender.photo_reconstruct.worker import smart_extract_foreground, synthesize_pbr_maps
    from blender.photo_reconstruct.align_sculpt import (
        find_best_perspective_camera,
        snap_mesh_to_photo_silhouette,
        color_match_lab,
    )

    work_nb3 = os.path.join(SCRATCH, "nb3_group_b_work", sku)
    qc = inspect_and_normalize_nb3_set(NB3_DIR, sku, out_dir=work_nb3, max_sz=1536)
    if not {"enhanced_photo", "height"}.issubset(set(qc.get("found", []))):
        print(f"[{sku}] SKIP Group B: missing maps (found={qc.get('found')})")
        return qc

    tasks = {t["sku"]: t for t in get_room_tasks(room)}
    task = tasks.get(sku)
    if not task:
        raise RuntimeError(f"Task not found for {room}/{sku}")

    backup_sku_glb(room, sku)
    wd = task["work_dir"]
    orig_uv_obj = os.path.join(wd, "uv_mesh_v2_orig.obj")
    uv_obj = os.path.join(wd, "uv_mesh.obj")
    if not os.path.isfile(orig_uv_obj):
        shutil.copy2(uv_obj, orig_uv_obj)
    tex_mv_path = os.path.join(wd, "tex_mv_base.png")
    mask_path = os.path.join(wd, "mask_baked.png")

    tex_mv = np.array(Image.open(tex_mv_path).convert("RGB"))
    mask_np = np.array(Image.open(mask_path).convert("L"))
    tex_sz = tex_mv.shape[0]

    enh_path = os.path.join(work_nb3, "enhanced_photo.png")
    h_full = np.array(Image.open(os.path.join(work_nb3, "height.png")).convert("L"), dtype=np.float32) / 255.0
    alb_mode = GROUP_B_ALBEDO_MODE.get(sku, "albedo")
    if alb_mode == "enhanced_photo" or "albedo" not in qc["found"]:
        alb_full = np.array(Image.open(enh_path).convert("RGB"))
    else:
        alb_full = np.array(Image.open(os.path.join(work_nb3, "albedo.png")).convert("RGB"))
    depth_full = np.array(Image.open(os.path.join(work_nb3, "depth.png")).convert("L"), dtype=np.float32) / 255.0 if "depth" in qc["found"] else None

    # Extract tight foreground bbox on enhanced_photo so we crop height/albedo/depth identically!
    rembg_fn = BackgroundRemover()
    _, tight_rgba = smart_extract_foreground(enh_path, task["profile"], rembg_fn)
    # Re-locate exact tight bbox on enhanced_photo via normalized cross-check
    raw_enh = np.array(Image.open(enh_path).convert("RGB"))
    ra_full = np.array(rembg_fn(Image.open(enh_path).convert("RGBA")))
    ys, xs = np.where(ra_full[:, :, 3] > 24)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop_h = h_full[y0:y1, x0:x1]
    crop_alb = alb_full[y0:y1, x0:x1]
    crop_depth = depth_full[y0:y1, x0:x1] if depth_full is not None else None

    tri_mesh = trimesh.load(orig_uv_obj, force="mesh", process=False)
    align_info = find_best_perspective_camera(tri_mesh, tight_rgba, tex_mv, tex_sz=tex_sz)
    tri_mesh, n_snapped = snap_mesh_to_photo_silhouette(tri_mesh, align_info)
    tri_mesh.export(uv_obj)
    if n_snapped > 0:
        align_info["renderer"].load_mesh(tri_mesh)

    # Place height/albedo/depth onto exact same canvas_rgba frame produced by find_best_perspective_camera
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
    d_canvas = None
    if crop_depth is not None:
        d_canvas = np.zeros((H_img, W_img), dtype=np.float32)
        d_canvas[cy0:cy1, cx0:cx1] = cv2.resize(crop_depth, (cw, ch), interpolation=cv2.INTER_LINEAR)

    # Compute exact UV -> Camera inverse perspective mapping (identical to align_sculpt.py)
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

    # Quantitative Image-to-3D Perception Faithfulness Check (NB3 depth vs real 3D mesh Z-buffer!)
    fg_vis = cam_vis & (arr_c[:, :, 3] > 120)
    if d_canvas is not None and fg_vis.sum() > 200:
        # In camera space, larger (less negative) z_buf = closer to camera (matches white = near depth!)
        z_fg = z_buf[fg_vis]
        d_fg = d_canvas[fg_vis]
        qc["depth_vs_mesh_z_corr"] = round(float(np.corrcoef(z_fg, d_fg)[0, 1]), 4)
    if fg_vis.sum() > 200:
        qc["height_vs_mesh_z_corr"] = round(float(np.corrcoef(z_buf[fg_vis], h_canvas[fg_vis])[0, 1]), 4)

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

    # Blend NB3 albedo on front with Lab-matched 360-deg back/sides
    base_matched = color_match_lab(tex_mv, p_alb, (w > 0.65) & valid_uv)
    tex_merged = np.clip(p_alb.astype(np.float32) * w[:, :, None] + base_matched.astype(np.float32) * (1.0 - w[:, :, None]), 0, 255).astype(np.uint8)

    # Synthesize UV-space POM heightmap: NB3 projected height on front, smooth neutral/ORM relief on sides/back
    uv_r = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
    uv_r.load_mesh(tri_mesh)
    uv_pos = uv_r.render_uvpos(return_type="np")
    pbr_cfg = synthesize_pbr_maps(tex_merged, mask_np, uv_pos, task["profile"], wd)

    orm_arr = np.array(Image.open(pbr_cfg["orm_png"]).convert("RGB"))
    orm_h = np.clip((orm_arr[:, :, 0].astype(np.float32) / 255.0 - 0.72) / 0.28, 0.0, 1.0)
    pom_h = (p_h * w + orm_h * (1.0 - w)).astype(np.float32)
    # Dilate across UV gutters so ZERO UV-seam trenches appear in POM or Blender Displace!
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

    # Export clean 1024x1024 WebP companion heightmap for Three.js 64-step POM!
    out_h_webp = f"/workspace/models/{room}/{sku}-height.webp"
    pom_h_u8 = np.clip(pom_h * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(pom_h_u8, "L").resize((1024, 1024), Image.LANCZOS).save(out_h_webp, "WEBP", quality=95, method=6)

    # Derive UV-tangent normal map directly from projected UV-space NB3 height (100% immune to rotated UV island seams!)
    pom_h_s = gaussian_filter(pom_h, sigma=0.8)
    gx = sobel(pom_h_s, axis=1) * 3.8
    gy = sobel(pom_h_s, axis=0) * 3.8
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_uv = np.stack([(-gx * inv_l) * 0.5 + 0.5, (gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    n_orig = np.array(Image.open(pbr_cfg["normal_png"]).convert("RGB"), dtype=np.float32) / 255.0
    n_blend = np.clip(n_uv * (0.75 * w[:, :, None]) + n_orig * (1.0 - 0.75 * w[:, :, None]), 0.0, 1.0)
    Image.fromarray((n_blend * 255.0).astype(np.uint8), "RGB").save(pbr_cfg["normal_png"])
    Image.fromarray(tex_merged, "RGB").save(pbr_cfg["albedo_png"])

    sculpt_h_path = os.path.join(wd, "sculpt_height.png")
    cv2.imwrite(sculpt_h_path, np.clip(pom_h * 65535.0, 0, 65535).astype(np.uint16))

    os.makedirs(CMP_DIR, exist_ok=True)
    cmp_after = os.path.join(CMP_DIR, f"group_b_{sku}_after.png")
    export_cfg = {
        "sku": sku,
        "fname": task["fname"],
        "uv_obj": uv_obj,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": False,
        "sculpt_height_png": sculpt_h_path,
        "sculpt_strength_frac": 0.008,  # subtle macro relief; POM handles deep inner parallax!
        "target_sculpt_tris": 34000,
        "compare_png": cmp_after,
        "out_glb": task["out_glb"],
        "front_elev_deg": 7.0,
        **pbr_cfg,
    }
    cfg_path = os.path.join(wd, "export_cfg_nb3.json")
    with open(cfg_path, "w") as f:
        json.dump(export_cfg, f, indent=2)
    subprocess.run([BLENDER_BIN, "--background", "--python", EXPORT_PBR_SCRIPT, "--", cfg_path], check=True)
    qc["exported_glb"] = task["out_glb"]
    qc["exported_height_webp"] = out_h_webp
    qc["iou"] = round(align_info["iou"], 3)
    print(f"[{sku}] GROUP B PLAQUE OK | IoU={qc['iou']} depth_corr={qc.get('depth_vs_mesh_z_corr')} -> {out_h_webp}")
    return qc


def _project_group_b_k020():
    """Unwrap Muse's K020 enhanced_photo + registered heightmap onto 2048x1024 equirectangular sphere UV."""
    import cv2
    from scipy.ndimage import gaussian_filter
    import blender.rooms.jerusalem.build_spheres_photo as bsp

    sku = "K020"
    work_nb3 = os.path.join(SCRATCH, "nb3_group_b_work", sku)
    qc = inspect_and_normalize_nb3_set(NB3_DIR, sku, out_dir=work_nb3, max_sz=1536)
    if not {"enhanced_photo", "height"}.issubset(set(qc.get("found", []))):
        print(f"[{sku}] SKIP Group B K020: missing maps (found={qc.get('found')})")
        return qc

    backup_sku_glb("jerusalem", sku)
    enh_path = os.path.join(work_nb3, "enhanced_photo.png")
    h_full = np.array(Image.open(os.path.join(work_nb3, "height.png")).convert("L"), dtype=np.float32) / 255.0

    # Extract exact foreground crop box identically for enhanced_photo and heightmap
    rgb_c, fg_c = bsp.extract_clean_studio_rgba(enh_path)
    info = bsp.analyze_sphere_photo(rgb_c, fg_c)
    raw = np.array(Image.open(enh_path).convert("RGB"))
    near_w = np.max(255.0 - raw.astype(np.float32), axis=-1) < 26.0
    ys, xs = np.where(~near_w)
    h_c = cv2.resize(h_full[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (rgb_c.shape[1], rgb_c.shape[0]), interpolation=cv2.INTER_LINEAR)

    # Inverse spherical unwrap matching build_spheres_photo.py (2048x1024 seamless 360-deg panorama)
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

    # Seamless 4-panel wrap matching build_360_photo_panorama's cosine feathering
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

    out_h_webp = "/workspace/models/jerusalem/K020-height.webp"
    Image.fromarray(np.clip(pano_h * 255.0, 0, 255).astype(np.uint8), "L").resize((1024, 512), Image.LANCZOS).save(
        out_h_webp, "WEBP", quality=95, method=6
    )

    # Rebuild K020 Stage 1 from enhanced_photo.png, blend NB3 height normals cleanly, then run Blender Stage 2!
    orig_ref = bsp.SPHERE_SPECS["K020"]["ref"]
    try:
        bsp.SPHERE_SPECS["K020"]["ref"] = enh_path
        cfg_p = bsp.prepare_stage1_assets("K020")
        cfg = json.load(open(cfg_p))
        # Enhance sphere normal map with unwrapped NB3 height gradients (wrap-safe along X!)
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
        os.makedirs(CMP_DIR, exist_ok=True)
        cfg["cmp_png"] = os.path.join(CMP_DIR, "group_b_K020_after.png")
        with open(cfg_p, "w") as f_cfg:
            json.dump(cfg, f_cfg, indent=2)
        subprocess.run([BLENDER_BIN, "--background", "--python", bsp.__file__, "--", "--stage-blender", cfg_p], check=True)
    finally:
        bsp.SPHERE_SPECS["K020"]["ref"] = orig_ref

    qc["exported_glb"] = "/workspace/models/jerusalem/K020.glb"
    qc["exported_height_webp"] = out_h_webp
    print(f"[K020] GROUP B SPHERE OK -> {out_h_webp}")
    return qc


def run_group_b(skus=None):
    results = {}
    targets = [(r, s) for r, s, _ in BATCH_1["group_b"] if not skus or s in skus]
    for room, sku in targets:
        if sku == "K020":
            results[sku] = _project_group_b_k020()
        else:
            results[sku] = _project_group_b_plaque(room, sku)
    out_p = os.path.join(SCRATCH, "nb3_group_b_work", "group_b_report.json")
    os.makedirs(os.path.dirname(out_p), exist_ok=True)
    with open(out_p, "w") as f:
        json.dump(results, f, indent=2)
    return results


def run_group_c(skus=None):
    """
    Rebuild lowest-resolution Group C SKUs using Muse's Nano Banana 3 enhanced_photo
    through Hunyuan3D + v3_sculpt, and assemble BEFORE vs AFTER comparison contact sheets
    for strict visual keep-or-revert decision.
    """
    import types
    sys.path.insert(0, os.path.join(SCRATCH, "cpu_shims"))
    sys.path.insert(0, os.path.join(SCRATCH, "Hunyuan3D-2"))
    import torch
    import huggingface_hub
    from diffusers import DiffusionPipeline, LCMScheduler
    from hy3dgen.rembg import BackgroundRemover
    from hy3dgen.shapegen.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.models.autoencoders import ShapeVAE
    from blender.photo_reconstruct.worker import reconstruct_single_sku
    from blender.photo_reconstruct.catalog_index import get_room_tasks

    targets = [(r, s) for r, s, _ in BATCH_1["group_c"] if not skus or s in skus]
    ready_tasks = []
    for room, sku in targets:
        enh_p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
        if not os.path.isfile(enh_p):
            print(f"[{sku}] SKIP Group C: {enh_p} not present yet")
            continue
        backup_sku_glb(room, sku)
        t = next((x for x in get_room_tasks(room) if x["sku"] == sku), None)
        if not t:
            continue
        t = dict(t)
        t["orig_ref_photo"] = t["ref_photo"]
        t["ref_photo"] = enh_p
        t["work_dir"] = os.path.join(SCRATCH, "nb3_group_c_work", room, sku)
        t["compare_png"] = os.path.join(CMP_DIR, f"group_c_{sku}_after_cmp.png")
        os.makedirs(t["work_dir"], exist_ok=True)
        os.makedirs(CMP_DIR, exist_ok=True)
        ready_tasks.append((room, sku, t))

    if not ready_tasks:
        print("No Group C enhanced_photo files ready yet.")
        return {}

    torch.set_num_threads(6)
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
        custom_pipeline=os.path.join(SCRATCH, "Hunyuan3D-2/hy3dgen/texgen/hunyuanpaint"),
        torch_dtype=torch.bfloat16,
    )
    paint_pipe.scheduler = LCMScheduler.from_config(paint_pipe.scheduler.config, timestep_spacing="trailing")
    paint_pipe.set_turbo(True)
    paint_pipe.to("cpu", dtype=torch.bfloat16)
    rembg_fn = BackgroundRemover()

    wargs = types.SimpleNamespace(
        shape_model="v2", shape_steps=8, octree_res=320, paint_views=4, tex_size=1536, threads=6, skip_existing=False
    )

    results = {}
    for room, sku, task in ready_tasks:
        t0 = time.time()
        reconstruct_single_sku(task, shape_pipe, paint_pipe, rembg_fn, wargs)
        results[sku] = {"ok": os.path.isfile(task["out_glb"]), "elapsed_s": round(time.time() - t0, 1)}
        # Build side-by-side BEFORE vs AFTER comparison strip
        before_cmp = os.path.join(BACKUP_DIR, f"{room}_{sku}_BEFORE_cmp.png")
        after_cmp = task["compare_png"]
        if os.path.isfile(before_cmp) and os.path.isfile(after_cmp):
            im_b = Image.open(before_cmp).convert("RGB")
            im_a = Image.open(after_cmp).convert("RGB").resize(im_b.size, Image.LANCZOS)
            w, h = im_b.size
            sheet = Image.new("RGB", (w, h * 2 + 64), (20, 20, 24))
            draw = ImageDraw.Draw(sheet)
            draw.text((14, 10), f"{room}/{sku} — BEFORE (original low-res photo)", fill=(230, 200, 150))
            sheet.paste(im_b, (0, 32))
            draw.text((14, h + 42), f"{room}/{sku} — AFTER (Nano Banana 3 enhanced_photo rebuild)", fill=(150, 230, 180))
            sheet.paste(im_a, (0, h + 64))
            sheet_p = os.path.join(CMP_DIR, f"group_c_{sku}_BEFORE_vs_AFTER.png")
            sheet.save(sheet_p, "PNG")
            results[sku]["sheet"] = sheet_p
            print(f"[{sku}] Saved BEFORE vs AFTER sheet: {sheet_p}")
    return results


def revert_skus(skus):
    sku_to_room = {sku: room for grp in BATCH_1.values() for room, sku, _ in grp}
    for sku in skus:
        room = sku_to_room.get(sku)
        if not room:
            print(f"Unknown SKU: {sku}")
            continue
        bak = os.path.join(BACKUP_DIR, f"{room}_{sku}_BEFORE.glb")
        dst = f"/workspace/models/{room}/{sku}.glb"
        h_webp = f"/workspace/models/{room}/{sku}-height.webp"
        if os.path.isfile(bak):
            shutil.copy2(bak, dst)
            print(f"REVERTED {dst} from {bak}")
        if os.path.isfile(h_webp):
            os.remove(h_webp)
            print(f"REMOVED {h_webp}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["qc", "group_a", "group_b", "group_c", "revert"], default="qc")
    parser.add_argument("--skus", nargs="*", default=None)
    args = parser.parse_args()

    if args.mode == "qc":
        run_qc()
    elif args.mode == "group_a":
        run_group_a(args.skus)
    elif args.mode == "group_b":
        run_group_b(args.skus)
    elif args.mode == "group_c":
        run_group_c(args.skus)
    elif args.mode == "revert":
        if not args.skus:
            raise SystemExit("Pass --skus SKU1 SKU2 ... to revert")
        revert_skus(args.skus)


if __name__ == "__main__":
    main()
