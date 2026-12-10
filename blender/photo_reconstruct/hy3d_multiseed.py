#!/usr/bin/env python3
"""
Multi-Seed High-Resolution Hunyuan3D-2 Rebuild Engine (Pass 2 Deep Likeness).

Loads Hunyuan3D-2 (shape DiT + VAE + 4-view Paint) ONCE per batch and upgrades
the lowest-IoU / weakest-likeness sculptures:
  1. Generates N distinct shape candidates (default 3 seeds != 42) at higher
     resolution (octree_res=368, steps=12) from the cleanest authoritative photo.
  2. Fast-scores every candidate mesh's perspective silhouette IoU against the
     authoritative photo BEFORE running UV unwrap or Paint (~1s per seed!).
  3. Picks the highest-IoU candidate, unwraps cleanly in Blender at high tri
     budget (28,000 tris), bakes seamless 360° 4-view HunyuanPaint base texture,
     and invokes upgrade_likeness.upgrade_single_sku() to project the crisp photo
     + NB3 heightmap + calibrated PBR + POM + side-by-side BEFORE_vs_AFTER render!

Usage:
  $AI3D_PY /workspace/blender/photo_reconstruct/hy3d_multiseed.py \
    --targets special/B100:nb3:marble_base_metal candlesticks/B035:nb3 candlesticks/H170:nb3 \
    --seeds 137 2025 777 --steps 12 --octree-res 368 --threads 18
"""

import argparse
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, "/workspace")

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS2_ROOT = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass2_hy3d"
ALL_NB3_DIR = "/workspace/meisler-nanobanana/all"
BLENDER_BIN = "/blender/blender-5.2.2-linux-arm64/blender"
UV_PREP_SCRIPT = "/workspace/blender/photo_reconstruct/blender_uv_prep.py"

sys.path.insert(0, os.path.join(ORIG_SCRATCH, "cpu_shims"))
sys.path.insert(0, os.path.join(ORIG_SCRATCH, "Hunyuan3D-2"))

from blender.photo_reconstruct.catalog_index import get_room_tasks


def _normalize_trimesh_unit(mesh):
    """Center & scale raw Hunyuan3D trimesh into [-0.5, 0.5] cube for fast IoU probe."""
    m = mesh.copy()
    v = np.asarray(m.vertices, dtype=np.float32)
    lo, hi = v.min(axis=0), v.max(axis=0)
    ctr = 0.5 * (lo + hi)
    ext = max(float(np.max(hi - lo)), 1e-5)
    m.vertices = (v - ctr) / ext
    return m


def _fast_silhouette_iou(mesh, tight_rgba, MeshRender_cls=None, get_mv_matrix=None, transform_pos=None):
    """
    Ultra-fast (~0.10s!) pure-NumPy perspective silhouette IoU scorer on raw Hunyuan3D trimesh.
    Projects subsampled vertices through perspective camera + 3px closing to match mesh silhouette
    2000x faster than CPU MeshRender on a 250k-face mesh!
    """
    a0 = np.asarray(tight_rgba)[:, :, 3] > 80
    ys0, xs0 = np.where(a0)
    if len(ys0) < 50:
        return 0.0, (0.0, 6.0, 36.0)

    R = 160
    crop_a = Image.fromarray((a0[ys0.min():ys0.max() + 1, xs0.min():xs0.max() + 1] * 255).astype(np.uint8))
    cw, ch = crop_a.size
    sc = (R * 0.84) / max(cw, ch)
    nw, nh = max(8, int(round(cw * sc))), max(8, int(round(ch * sc)))
    resized = crop_a.resize((nw, nh), Image.BILINEAR)
    tgt_canvas = Image.new("L", (R, R), 0)
    tgt_canvas.paste(resized, ((R - nw) // 2, (R - nh) // 2))
    tgt_m = np.asarray(tgt_canvas) > 127

    m_u = _normalize_trimesh_unit(mesh)
    verts = np.asarray(m_u.vertices, dtype=np.float32)
    # Uniformly subsample to ~24k points (covers silhouette densely with zero holes after 3px close)
    step = max(1, len(verts) // 24000)
    pts = verts[::step]  # (N, 3) in Y-up or Z-up trimesh space (Hunyuan3D raw mesh is Y-up!)
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

    def _eval_view(az_deg, el_deg, fov_deg=36.0):
        az = np.radians(az_deg)
        el = np.radians(el_deg)
        ca, sa = np.cos(az), np.sin(az)
        ce, se = np.cos(el), np.sin(el)
        # Rotate around vertical Y axis by az, then pitch around X by el
        x1 = pts[:, 0] * ca + pts[:, 2] * sa
        y1 = pts[:, 1]
        z1 = -pts[:, 0] * sa + pts[:, 2] * ca
        y2 = y1 * ce - z1 * se
        z2 = y1 * se + z1 * ce
        # Perspective divide at dist=2.0
        denom = np.clip(2.0 - z2, 0.4, 6.0)
        u = x1 / denom
        v = -y2 / denom
        u0, u1 = float(u.min()), float(u.max())
        v0, v1 = float(v.min()), float(v.max())
        span = max(u1 - u0, v1 - v0, 1e-5)
        scale_p = (R * 0.84) / span
        pu = np.clip(((u - 0.5 * (u0 + u1)) * scale_p + R * 0.5).astype(np.int32), 0, R - 1)
        pv = np.clip(((v - 0.5 * (v0 + v1)) * scale_p + R * 0.5).astype(np.int32), 0, R - 1)
        grid = np.zeros((R, R), dtype=np.uint8)
        grid[pv, pu] = 255
        grid = cv2.morphologyEx(grid, cv2.MORPH_CLOSE, k5)
        pm = grid > 127
        inter = np.logical_and(pm, tgt_m).sum()
        union = np.logical_or(pm, tgt_m).sum()
        return float(inter / max(union, 1))

    best_iou = 0.0
    best_pose = (0.0, 6.0, 36.0)
    for az in (-90, -45, -24, -12, 0, 12, 24, 45, 90, 180):
        for el in (-4, 6, 16):
            v = _eval_view(az, el, 36.0)
            if v > best_iou:
                best_iou = v
                best_pose = (float(az), float(el), 36.0)
    az0, el0, _ = best_pose
    for daz in (-9, -4.5, 0, 4.5, 9):
        for delv in (-5, 0, 5):
            v = _eval_view(az0 + daz, el0 + delv, 36.0)
            if v > best_iou:
                best_iou = v
                best_pose = (az0 + daz, el0 + delv, 36.0)
    return round(best_iou, 4), best_pose


def parse_target_spec(spec):
    """Parse 'room/sku[:photo_source[:profile[:height_source]]]'."""
    parts = spec.split(":")
    room, sku = parts[0].split("/", 1)
    photo_src = parts[1] if len(parts) > 1 and parts[1] else "nb3"
    profile = parts[2] if len(parts) > 2 and parts[2] else None
    height_src = parts[3] if len(parts) > 3 and parts[3] else ("nb3" if photo_src == "nb3" else "photo")
    return {
        "room": room,
        "sku": sku,
        "photo_source": photo_src,
        "profile": profile,
        "height_source": height_src,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--targets", nargs="+", required=True, help="room/sku[:photo_source[:profile[:height_source]]]")
    p.add_argument("--seeds", nargs="+", type=int, default=[137, 2025, 777])
    p.add_argument("--steps", type=int, default=12)
    p.add_argument("--octree-res", type=int, default=368)
    p.add_argument("--target-tris", type=int, default=28000)
    p.add_argument("--tex-size", type=int, default=1536)
    p.add_argument("--threads", type=int, default=18)
    p.add_argument("--sculpt-frac", type=float, default=None)
    p.add_argument("--normal-gain", type=float, default=None)
    p.add_argument("--force-paint", action="store_true", help="Always paint & render best seed even if coarse IoU is close")
    args = p.parse_args()

    os.environ["OMP_NUM_THREADS"] = str(args.threads)
    os.environ["MKL_NUM_THREADS"] = str(args.threads)

    import torch
    import trimesh
    import huggingface_hub
    from diffusers import DiffusionPipeline, LCMScheduler
    from hy3dgen.rembg import BackgroundRemover
    from hy3dgen.shapegen.pipelines import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.shapegen.models.autoencoders import ShapeVAE
    from hy3dgen.texgen.differentiable_renderer.camera_utils import get_mv_matrix, transform_pos
    from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
    from blender.photo_reconstruct.worker import smart_extract_foreground
    from blender.photo_reconstruct.upgrade_likeness import upgrade_single_sku

    torch.set_num_threads(args.threads)
    t_load = time.time()
    print(f"[hy3d_multiseed] Loading Hunyuan3D-2 Shape + Paint ({args.threads} threads)...", flush=True)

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
        huggingface_hub.snapshot_download(
            "tencent/Hunyuan3D-2",
            allow_patterns=["hunyuan3d-paint-v2-0-turbo/*"],
            local_files_only=True,
        ),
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
    print(f"[hy3d_multiseed] Models ready in {time.time() - t_load:.1f}s!", flush=True)

    results = []
    for raw_spec in args.targets:
        spec = parse_target_spec(raw_spec)
        room, sku = spec["room"], spec["sku"]
        tasks = {t["fname"]: t for t in get_room_tasks(room)}
        task = tasks.get(sku) or next((t for t in tasks.values() if t["sku"] == sku), None)
        if not task:
            print(f"[{room}/{sku}] NOT FOUND — skipping!", flush=True)
            continue
        fn = task["fname"]
        prof = spec["profile"] or task["profile"]

        # Authoritative photo for shape generation
        enh_p = os.path.join(ALL_NB3_DIR, f"{fn}-enhanced_photo.png")
        if spec["photo_source"] == "nb3" and os.path.isfile(enh_p):
            shape_photo = enh_p
        else:
            shape_photo = task["ref_photo"]
        print(f"\n=== [{room}/{fn}] START multi-seed HY3D (photo={os.path.basename(shape_photo)}, prof={prof}, seeds={args.seeds}) ===", flush=True)

        work_dir = os.path.join(PASS2_ROOT, room, fn)
        os.makedirs(work_dir, exist_ok=True)
        sq_rgba, tight_rgba = smart_extract_foreground(shape_photo, prof, rembg_fn)
        sq_rgba.save(os.path.join(work_dir, "cutout.png"))

        # Multi-seed shape search!
        best_seed = None
        best_iou = -1.0
        best_mesh = None
        seed_scores = {}

        for seed in args.seeds:
            ts = time.time()
            with torch.inference_mode():
                cand_mesh = shape_pipe(
                    image=sq_rgba,
                    num_inference_steps=args.steps,
                    octree_resolution=args.octree_res,
                    num_chunks=20000,
                    generator=torch.manual_seed(seed),
                    output_type="trimesh",
                )[0]
            ciou, cpose = _fast_silhouette_iou(cand_mesh, tight_rgba, MeshRender, get_mv_matrix, transform_pos)
            seed_scores[seed] = ciou
            print(f"  [{room}/{fn}] seed={seed:4d} | coarse_IoU={ciou:.4f} pose=({cpose[0]:+.0f},{cpose[1]:+.0f}) | {time.time()-ts:.1f}s", flush=True)
            if ciou > best_iou:
                best_iou = ciou
                best_seed = seed
                best_mesh = cand_mesh

        print(f"  [{room}/{fn}] WINNER seed={best_seed} (coarse_IoU={best_iou:.4f}) | all={seed_scores}", flush=True)
        raw_glb = os.path.join(work_dir, "raw_shape.glb")
        best_mesh.export(raw_glb)

        # Blender UV prep + floater cleanup + edge-preserving fairing
        uv_obj = os.path.join(work_dir, "uv_mesh.obj")
        subprocess.run(
            [BLENDER_BIN, "--background", "--python", UV_PREP_SCRIPT, "--", raw_glb, uv_obj, str(args.target_tris)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        # Clean up large raw_shape.glb immediately
        if os.path.isfile(raw_glb):
            os.remove(raw_glb)

        # 4-view Hunyuan3D-Paint seamless 360-deg multiview base texture
        t_p = time.time()
        tri_mesh = trimesh.load(uv_obj, force="mesh", process=False)
        tex_sz = int(args.tex_size)
        renderer = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
        renderer.load_mesh(tri_mesh)

        azims = [0, 90, 180, 270]
        elevs = [0, 12, 12, 12]
        cam_ids = [[0, 1, 2, 3]]
        normals = [renderer.render_normal(e, a, use_abs_coor=True, return_type="pl") for e, a in zip(elevs, azims)]
        positions = [renderer.render_position(e, a, return_type="pl") for e, a in zip(elevs, azims)]

        bg_w = Image.new("RGBA", sq_rgba.size, (255, 255, 255, 255))
        bg_w.alpha_composite(sq_rgba)
        ref_512 = bg_w.convert("RGB").resize((512, 512), Image.LANCZOS)

        with torch.inference_mode():
            views = paint_pipe(
                [ref_512],
                num_inference_steps=15,
                generator=torch.Generator(device="cpu").manual_seed(0),
                width=512, height=512,
                num_in_batch=len(azims),
                camera_info_gen=cam_ids,
                camera_info_ref=[[0]],
                normal_imgs=[normals],
                position_imgs=[positions],
            ).images

        def _crisp_side_view(pil_v):
            arr = np.array(pil_v.resize((tex_sz, tex_sz), Image.LANCZOS))
            clean = cv2.bilateralFilter(arr, d=5, sigmaColor=22, sigmaSpace=5)
            blur = cv2.GaussianBlur(clean, (0, 0), 1.4)
            sharp = cv2.addWeighted(clean, 1.32, blur, -0.32, 0)
            return Image.fromarray(sharp)

        views_hi = [_crisp_side_view(v) for v in views]
        tex, mask = renderer.bake_texture(views_hi, elevs, azims, exp=6, weights=[1.5, 0.7, 0.9, 0.7])
        tex_np = (tex.cpu().numpy() * 255).clip(0, 255).astype(np.uint8)
        mask_np = (mask.squeeze(-1).cpu().numpy().astype(np.uint8)) * 255

        tex_mv = cv2.inpaint(tex_np, 255 - mask_np, 7, cv2.INPAINT_TELEA)
        cur_m = mask_np.copy()
        k3 = np.ones((3, 3), np.uint8)
        for _ in range(4):
            if not (cur_m == 0).any():
                break
            dil = cv2.dilate(tex_mv, k3)
            md = cv2.dilate(cur_m, k3)
            ring = (md > 0) & (cur_m == 0)
            tex_mv[ring] = dil[ring]
            cur_m = md

        Image.fromarray(tex_mv, "RGB").save(os.path.join(work_dir, "tex_mv_base.png"))
        Image.fromarray(mask_np, "L").save(os.path.join(work_dir, "mask_baked.png"))
        print(f"  [{room}/{fn}] Paint 360 baked in {time.time()-t_p:.1f}s -> running authoritative projection & Cycles render...", flush=True)

        # Authoritative photo + NB3 heightmap UV projection + fixed PBR + Cycles BEFORE_vs_AFTER!
        info = upgrade_single_sku(
            room=room,
            sku=fn,
            photo_source=spec["photo_source"],
            height_source=spec["height_source"],
            profile_override=prof,
            custom_work_dir=work_dir,
            sculpt_frac_override=args.sculpt_frac,
            normal_gain_override=args.normal_gain,
            apply_live=False,
        )
        info["seed"] = best_seed
        info["seed_scores"] = seed_scores
        results.append(info)
        with open(os.path.join(work_dir, "PASS2_DONE.json"), "w") as f:
            json.dump(info, f, indent=2)

    print("\n=== MULTI-SEED BATCH SUMMARY ===")
    for r in results:
        print(f"  {r.get('room','')}/{r.get('sku','')}: seed={r.get('seed')} final_IoU={r.get('iou',0):.3f} sheet={r.get('sheet','')}")


if __name__ == "__main__":
    main()
