"""
Fast v3_sculpt Upgrade Runner for already-reconstructed v2_hd rooms:
Reuses the saved flagship Hunyuan3D-2 v2 mesh & 1536px 360-deg texture, and applies:
  1. Exact perspective studio camera alignment (azim in [-36,+36], elev in [-4,+26], fov in [28,44])
  2. Silhouette-contour vertex snapping (removes outer spikes/skirts cleanly)
  3. Z-buffered perspective real-photo back-projection + Lab color-matching
  4. 16-bit bilateral sculptural heightmap + Blender 3D geometric relief sculpting (Displace + adaptive Decimate)
Takes ~12s per SKU instead of 300s!
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
sys.path.insert(0, "/workspace")
sys.path.insert(0, os.path.join(SCRATCH, "cpu_shims"))
sys.path.insert(0, os.path.join(SCRATCH, "Hunyuan3D-2"))

import cv2
import numpy as np
import trimesh
from PIL import Image

from hy3dgen.rembg import BackgroundRemover
from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.photo_reconstruct.worker import (
    smart_extract_foreground,
    synthesize_pbr_maps,
    BLENDER_BIN,
    EXPORT_PBR_SCRIPT,
)
from blender.photo_reconstruct.align_sculpt import (
    find_best_perspective_camera,
    snap_mesh_to_photo_silhouette,
    project_perspective_photo_onto_uv,
    synthesize_sculpt_height_map,
)


def upgrade_sku(task, rembg_fn, save_before=False):
    fn = task["fname"]
    wd = task["work_dir"]
    uv_obj = os.path.join(wd, "uv_mesh.obj")
    orig_uv_obj = os.path.join(wd, "uv_mesh_v2_orig.obj")
    tex_mv_path = os.path.join(wd, "tex_mv_base.png")
    tex_baked_path = os.path.join(wd, "tex_baked.png")
    mask_path = os.path.join(wd, "mask_baked.png")

    if not (os.path.exists(uv_obj) and os.path.exists(tex_baked_path) and os.path.exists(mask_path)):
        print(f"[{fn}] Missing v2_hd artifacts in {wd} — skipping fast upgrade")
        return False

    t0 = time.time()
    if save_before and os.path.exists(task["compare_png"]):
        shutil.copy2(task["compare_png"], task["compare_png"].replace(".png", "_BEFORE_V3.png"))

    # Preserve pristine pre-snap UV mesh so re-tuning is 100% idempotent!
    if not os.path.exists(orig_uv_obj):
        shutil.copy2(uv_obj, orig_uv_obj)
    if not os.path.exists(tex_mv_path):
        shutil.copy2(tex_baked_path, tex_mv_path)

    tex_mv = np.array(Image.open(tex_mv_path).convert("RGB"))
    mask_np = np.array(Image.open(mask_path).convert("L"))
    tex_sz = tex_mv.shape[0]

    _, tight_rgba = smart_extract_foreground(task["ref_photo"], task["profile"], rembg_fn)
    tri_mesh = trimesh.load(orig_uv_obj, force="mesh", process=False)

    # 1. Perspective studio camera alignment (Silhouette IoU + RGB appearance lock!)
    align_info = find_best_perspective_camera(tri_mesh, tight_rgba, tex_mv, tex_sz=tex_sz)

    # 2. Gentle silhouette contour snapping (removes outer spikes / skirts cleanly!)
    tri_mesh, n_snapped = snap_mesh_to_photo_silhouette(tri_mesh, align_info)
    tri_mesh.export(uv_obj)
    if n_snapped > 0:
        align_info["renderer"].load_mesh(tri_mesh)

    # 3. Z-buffered perspective real-photo back-projection onto 360-deg UV
    tex_merged, used_real = project_perspective_photo_onto_uv(tex_mv, mask_np, align_info)
    if used_real:
        k3 = np.ones((3, 3), np.uint8)
        cur_m = mask_np.copy()
        for _ in range(3):
            if not (cur_m == 0).any():
                break
            dil = cv2.dilate(tex_merged, k3)
            md = cv2.dilate(cur_m, k3)
            ring = (md > 0) & (cur_m == 0)
            tex_merged[ring] = dil[ring]
            cur_m = md
    Image.fromarray(tex_merged, "RGB").save(tex_baked_path)

    # 4. Synthesize crisp zero-noise PBR maps + 16-bit 3D sculptural relief heightmap
    uv_r = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
    uv_r.load_mesh(tri_mesh)
    uv_pos = uv_r.render_uvpos(return_type="np")
    pbr_cfg = synthesize_pbr_maps(tex_merged, mask_np, uv_pos, task["profile"], wd)
    sculpt_h_path = os.path.join(wd, "sculpt_height.png")
    sculpt_frac = synthesize_sculpt_height_map(tex_merged, mask_np, uv_pos, task["profile"], sculpt_h_path)

    # 5. Blender 3D relief sculpting (Displace + adaptive Decimate) + Cycles render + GLB export
    export_cfg = {
        "sku": task["sku"],
        "fname": fn,
        "uv_obj": uv_obj,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": task["room"] == "mezuzahs" or task["profile"] == "book_matte",
        "sculpt_height_png": sculpt_h_path if sculpt_frac > 0.0 else None,
        "sculpt_strength_frac": sculpt_frac,
        "target_sculpt_tris": 34000 if task["room"] in ("jerusalem", "special", "jewish-artifact", "gulf") else 28000,
        "compare_png": task["compare_png"],
        "out_glb": task["out_glb"],
        "front_elev_deg": 7.0,
        **pbr_cfg,
    }
    cfg_path = os.path.join(wd, "export_cfg.json")
    with open(cfg_path, "w") as f:
        json.dump(export_cfg, f, indent=2)
    subprocess.run([BLENDER_BIN, "--background", "--python", EXPORT_PBR_SCRIPT, "--", cfg_path], check=True)

    done_marker = os.path.join(wd, "DONE.json")
    prev = {}
    if os.path.exists(done_marker):
        try:
            prev = json.load(open(done_marker))
        except Exception:
            pass
    prev.update({
        "pipeline": "v3_sculpt",
        "azim": round(align_info["azim"], 1),
        "elev": round(align_info["elev"], 1),
        "fov": round(align_info["fov"], 1),
        "iou": round(align_info["iou"], 3),
        "snapped_verts": n_snapped,
        "used_real_proj": used_real,
        "sculpt_frac": sculpt_frac,
    })
    json.dump(prev, open(done_marker, "w"))
    print(
        f"[{fn}] v3_sculpt OK in {time.time()-t0:.1f}s | azim={align_info['azim']:+.1f} elev={align_info['elev']:+.1f} "
        f"fov={align_info['fov']:.0f} IoU={align_info['iou']:.3f} snapped={n_snapped} real_proj={used_real}",
        flush=True,
    )
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("room")
    parser.add_argument("--skus", nargs="*", default=None)
    parser.add_argument("--exclude", nargs="*", default=None)
    parser.add_argument("--save-before", action="store_true")
    args = parser.parse_args()

    tasks = get_room_tasks(args.room)
    if args.skus:
        wanted = set(args.skus)
        tasks = [t for t in tasks if t["fname"] in wanted or t["sku"] in wanted]
    if args.exclude:
        excl = set(args.exclude)
        tasks = [t for t in tasks if t["fname"] not in excl and t["sku"] not in excl]

    rembg_fn = BackgroundRemover()
    for t in tasks:
        if not t["ref_photo"] or t["is_wall"]:
            continue
        upgrade_sku(t, rembg_fn, save_before=args.save_before)


if __name__ == "__main__":
    main()
