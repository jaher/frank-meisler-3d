"""
Persistent Multi-SKU Photo-to-3D + 360-Degree PBR Reconstruction Worker.

For every assigned Frank Meisler SKU:
  1. Smart studio-white + RemBG foreground extraction (zero clipped black granite plinths or thin props)
  2. Hunyuan3D-2mini-turbo + FlashVDM 3D shape reconstruction (zero procedural geometry!)
  3. Blender floater removal, smooth decimation (~22k-26k tris), and Smart UV unwrap
  4. Hunyuan3D-Paint-v2-0-turbo 6-view coherent 360-degree texture synthesis (pure ARM64 CPU + Numba rasterizer)
  5. Exact silhouette-aligned high-resolution real front photo blending onto view 0 + cosine-weighted 1024x1024 UV bake
  6. Per-texel physically calibrated PBR map synthesis (Albedo, glTF ORM [AO/Roughness/Metallic], Normal Map)
  7. Blender Cycles side-by-side comparison render + exact catalog-scale Draco/WebP GLB export
"""

import argparse
import json
import os
import subprocess
import sys
import time

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
sys.path.insert(0, "/workspace")
sys.path.insert(0, os.path.join(SCRATCH, "cpu_shims"))
sys.path.insert(0, os.path.join(SCRATCH, "Hunyuan3D-2"))

import torch
import torch.nn.functional as F

# CRITICAL ARM64 SPEEDUP (30x): force contiguous Q/K/V before CPU FlashAttention
_ORIG_SDPA = F.scaled_dot_product_attention


def _fast_sdpa(q, k, v, attn_mask=None, dropout_p=0.0, is_causal=False, scale=None, **kwargs):
    return _ORIG_SDPA(
        q.contiguous(), k.contiguous(), v.contiguous(),
        attn_mask=attn_mask, dropout_p=dropout_p, is_causal=is_causal, scale=scale, **kwargs
    )


F.scaled_dot_product_attention = _fast_sdpa

import cv2
import numpy as np
import trimesh
import huggingface_hub
from PIL import Image
from scipy.ndimage import sobel, gaussian_filter, label
from diffusers import DiffusionPipeline, LCMScheduler

from hy3dgen.rembg import BackgroundRemover
from hy3dgen.shapegen.pipelines import Hunyuan3DDiTFlowMatchingPipeline
from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
from blender.photo_reconstruct.catalog_index import get_room_tasks

BLENDER_BIN = "/blender/blender-5.2.2-linux-arm64/blender"
UV_PREP_SCRIPT = "/workspace/blender/photo_reconstruct/blender_uv_prep.py"
EXPORT_PBR_SCRIPT = "/workspace/blender/photo_reconstruct/blender_export_pbr.py"


def smart_extract_foreground(img_path, profile, rembg_fn):
    """
    Studio-accurate foreground segmentation:
    - Uses connected border flood-fill on clean white studio backdrops so dark granite bases,
      thin bows, books, and horns are NEVER eaten by neural saliency models!
    - Automatically falls back to rembg for lifestyle/colored backdrops or white-on-white ceramic.
    """
    raw = Image.open(img_path)
    # Handle animated GIFs (e.g. X210) cleanly by grabbing frame 0
    if getattr(raw, "is_animated", False):
        raw.seek(0)
    raw = raw.convert("RGBA")
    arr = np.array(raw)
    H, W = arr.shape[:2]

    # If image ALREADY carries real transparency (e.g. PNG cutouts with alpha < 250 on border)
    border_a = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    if np.mean(border_a < 20) > 0.60:
        rgba = raw
    else:
        rgb = arr[:, :, :3].astype(np.float32)
        border_rgb = np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0)
        dist_white_border = np.max(255.0 - border_rgb, axis=-1)
        is_white_studio = (np.median(dist_white_border) < 22.0) and (np.mean(dist_white_border < 34.0) > 0.80)

        if is_white_studio and profile not in ("ceramic_white",):
            # Strict white flood-fill from image border (never bites into dark bases or silver!)
            thresh = 18.0 if profile in ("lacquer_gloss", "book_matte") else 24.0
            near_white = (np.max(255.0 - rgb, axis=-1) < thresh)
            # Connected components of near-white pixels; remove components touching any border edge
            lbl, _ = label(near_white)
            border_ids = set(np.unique(np.concatenate([lbl[0, :], lbl[-1, :], lbl[:, 0], lbl[:, -1]])))
            border_ids.discard(0)
            bg = np.isin(lbl, list(border_ids))

            # Also clear enclosed bright studio-white holes (between candlestick branches / legs / arches)
            pure_white_holes = (np.min(rgb, axis=-1) > 246.0) & (~bg)
            if pure_white_holes.any():
                hlbl, n_h = label(pure_white_holes)
                counts = np.bincount(hlbl.ravel())
                big_holes = np.where(counts >= 32)[0]
                big_holes = big_holes[big_holes > 0]
                if len(big_holes) > 0:
                    bg = bg | np.isin(hlbl, big_holes)

            fg = ~bg
            fg_ratio = float(fg.mean())
            if 0.03 < fg_ratio < 0.94:
                # Subtle anti-aliased alpha ramp on 1px silhouette edge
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

    # Crop tight around foreground alpha > 24 and pad cleanly into a square canvas with 8% margin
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
    return sq_rgba, cropped


def synthesize_pbr_maps(tex_rgb, mask_u8, uv_pos, profile, out_dir):
    """
    Generate paired 1024x1024 glTF 2.0 PBR textures from baked 360-degree photo texture:
      - albedo.png (sRGB, calibrated metallic reflectance lift)
      - orm.png    (R=AO, G=Roughness, B=Metallic)
      - normal.png (tangent-space multi-scale Sobel engraving & cast micro-grain)
    """
    H, W = tex_rgb.shape[:2]
    rgb_f = tex_rgb.astype(np.float32) / 255.0
    lum = 0.299 * rgb_f[:, :, 0] + 0.587 * rgb_f[:, :, 1] + 0.114 * rgb_f[:, :, 2]
    hsv = cv2.cvtColor(tex_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    hue = hsv[:, :, 0] * 2.0  # 0..360
    sat = hsv[:, :, 1] / 255.0

    # Normalized vertical height from UV-space 3D position (Y is up in MeshRender)
    uv_y = uv_pos[:, :, 1]
    valid = mask_u8 > 0
    if valid.any():
        y_min, y_max = float(uv_y[valid].min()), float(uv_y[valid].max())
    else:
        y_min, y_max = 0.0, 1.0
    h_norm = np.clip((uv_y - y_min) / max(y_max - y_min, 1e-4), 0.0, 1.0)

    # Local tonal micro-occlusion (subtle crevice AO derived from high-pass darkness)
    lum_broad = gaussian_filter(lum, sigma=18.0)
    crevice_ao = np.clip(0.86 + 0.34 * (lum - lum_broad) + 0.14 * lum, 0.52, 1.0)

    rng = np.random.default_rng(771)
    micro = gaussian_filter(rng.normal(0.0, 1.0, (H, W)).astype(np.float32), sigma=0.8)

    is_gold = ((hue >= 16) & (hue <= 64) & (sat > 0.18) & (lum > 0.20)).astype(np.float32)

    # Chroma-preserving metallic luminance lift (never washes out warm gold / antique bronze!)
    lum_safe = np.maximum(lum, 1e-4)
    lift_scale = np.clip((np.power(lum_safe, 0.85) / lum_safe) * 1.04, 1.0, 1.40)
    rgb_metal_lifted = np.clip(rgb_f * lift_scale[:, :, None], 0.0, 1.0)
    base_damp_override = None

    if profile == "concrete":
        metallic = np.full((H, W), 0.03, dtype=np.float32)
        roughness = np.clip(0.84 - 0.14 * lum + micro * 0.055, 0.68, 0.96)
        n_amp = 4.2
        micro_n = 0.085
        alb_out = rgb_f
        coat, coat_r, n_str = 0.0, 0.5, 0.72
    elif profile == "concrete_metal_mix":
        # MM-004: porous concrete face + dark patinated bronze backing frame
        is_conc = ((lum > 0.42) & (sat < 0.22)).astype(np.float32)
        is_conc = gaussian_filter(is_conc, sigma=2.5)
        metallic = 0.84 * (1.0 - is_conc) + 0.04 * is_conc
        roughness = np.clip((0.46 - 0.24 * lum) * (1.0 - is_conc) + (0.85 - 0.12 * lum) * is_conc + micro * 0.04, 0.18, 0.95)
        n_amp = 3.4
        micro_n = 0.06
        alb_out = rgb_f * is_conc[:, :, None] + rgb_metal_lifted * (1.0 - is_conc[:, :, None])
        coat, coat_r, n_str = 0.08, 0.25, 0.62
    elif profile == "lacquer_gloss":
        # Smooth high-gloss painted / lacquered Meisler in Color & Dripping Animals
        # Keep dark granite base if present, gloss clearcoat across colored body
        metallic = np.where(is_gold > 0.5, 0.86, 0.06).astype(np.float32)
        roughness = np.clip(0.11 + 0.08 * (1.0 - lum) + micro * 0.012, 0.08, 0.26)
        n_amp = 1.1
        micro_n = 0.012
        alb_out = rgb_f
        coat, coat_r, n_str = 0.88, 0.06, 0.24
    elif profile == "ceramic_white":
        metallic = np.where(is_gold > 0.5, 0.90, 0.04).astype(np.float32)
        roughness = np.clip(0.12 + 0.10 * (1.0 - lum) + micro * 0.012, 0.08, 0.28)
        n_amp = 1.2
        micro_n = 0.014
        alb_out = rgb_f
        coat, coat_r, n_str = 0.85, 0.06, 0.26
    elif profile == "book_matte":
        metallic = np.full((H, W), 0.02, dtype=np.float32)
        roughness = np.clip(0.62 - 0.10 * lum + micro * 0.025, 0.45, 0.78)
        n_amp = 1.4
        micro_n = 0.02
        alb_out = rgb_f
        coat, coat_r, n_str = 0.05, 0.35, 0.30
    elif profile == "tall_stone_pedestal_metal":
        # M03A / M03B: Tall polished granite / pink Jerusalem marble pedestal (h < 0.56) + silver/gold globe above
        is_pedestal = (h_norm < 0.555).astype(np.float32)
        is_pedestal = gaussian_filter(is_pedestal, sigma=2.5)
        # Beveled brass JERUSALEM plaque (yellow/gold) and brass feet at very bottom stay metallic
        is_plaque_gold = (h_norm < 0.18) & (hue >= 34) & (hue <= 66) & (sat > 0.18) & (lum > 0.32)
        is_feet = (h_norm < 0.045) & (lum < 0.55)
        brass_accent = (is_plaque_gold | is_feet).astype(np.float32)
        brass_accent = gaussian_filter(brass_accent, sigma=1.2)
        stone_mask = np.clip(is_pedestal * (1.0 - brass_accent), 0.0, 1.0)

        metal_val = np.clip(0.68 + 0.27 * lum + 0.06 * is_gold, 0.55, 0.96)
        metallic = metal_val * (1.0 - stone_mask) + 0.03 * stone_mask
        metallic = np.where(brass_accent > 0.35, 0.92, metallic)

        metal_rough = np.clip(0.50 - 0.34 * lum, 0.14, 0.56)
        stone_rough = np.clip(0.18 + 0.10 * (1.0 - lum), 0.15, 0.30)
        roughness = metal_rough * (1.0 - stone_mask) + stone_rough * stone_mask
        roughness = np.where(brass_accent > 0.35, 0.22, roughness)
        roughness = np.clip(roughness + micro * 0.018, 0.12, 0.72)

        n_amp = 2.5
        micro_n = 0.026
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.22, 0.14, 0.42
        base_damp_override = stone_mask
    elif profile == "candlesticks_wax_metal":
        # Candlesticks / Menorahs photographed with tall creamy-white wax taper candles + metal body + marble/granite base
        is_wax = (
            ((h_norm > 0.50) & (lum > 0.56) & (sat < 0.22))
            | ((h_norm > 0.62) & (lum > 0.45) & (sat < 0.24))
        ).astype(np.float32)
        is_wax = gaussian_filter(is_wax, sigma=2.2)

        is_base_stone = (
            (h_norm < 0.26) & (
                ((lum < 0.34) & (sat < 0.40))
                | ((hue >= 85) & (hue <= 175) & (sat > 0.14))
                | (((hue <= 52) | (hue >= 338)) & (sat > 0.10) & (sat < 0.58) & (lum > 0.34))
            )
        ).astype(np.float32)
        is_base_stone = gaussian_filter(is_base_stone, sigma=2.2)
        plaque_gold = (h_norm < 0.14) & (is_gold > 0.5)

        non_metal = np.clip(np.maximum(is_wax, is_base_stone), 0.0, 1.0)
        metal_val = np.clip(0.68 + 0.27 * lum + 0.06 * is_gold, 0.55, 0.96)
        metallic = metal_val * (1.0 - non_metal) + 0.02 * is_wax + 0.04 * is_base_stone * (1.0 - is_wax)
        metallic = np.where(plaque_gold, 0.94, metallic)

        metal_rough = np.clip(0.52 - 0.36 * lum, 0.14, 0.58)
        stone_rough = np.clip(0.16 + 0.10 * (1.0 - lum), 0.14, 0.28)
        wax_rough = np.clip(0.46 + 0.08 * (1.0 - lum), 0.38, 0.58)
        roughness = (
            metal_rough * (1.0 - non_metal)
            + wax_rough * is_wax
            + stone_rough * is_base_stone * (1.0 - is_wax)
        )
        roughness = np.where(plaque_gold, 0.22, roughness)
        roughness = np.clip(roughness + micro * 0.018, 0.10, 0.72)

        n_amp = 2.5
        micro_n = 0.026
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        # Keep wax pure clean ivory (no grey/metallic tint!)
        wax_ivory = np.clip(rgb_f * 1.06 + 0.05, 0.0, 0.96)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        alb_out = alb_out * (1.0 - is_wax[:, :, None]) + wax_ivory * is_wax[:, :, None]
        coat, coat_r, n_str = 0.14, 0.16, 0.42
        base_damp_override = np.clip(np.maximum(is_base_stone, is_wax * 0.95), 0.0, 1.0)
    elif profile == "dark_metal":
        # Burnished gunmetal/pewter dark sculptures on black granite
        is_base = ((h_norm < 0.24) & (lum < 0.26) & (sat < 0.28)).astype(np.float32)
        is_base = gaussian_filter(is_base, sigma=2.0)
        plaque_gold = (h_norm < 0.15) & (is_gold > 0.5)
        metallic = np.clip(0.62 + 0.26 * lum, 0.50, 0.90) * (1.0 - is_base) + 0.05 * is_base
        metallic = np.where(plaque_gold, 0.94, metallic)
        roughness = np.clip(0.56 - 0.34 * lum, 0.18, 0.62) * (1.0 - is_base) + 0.15 * is_base
        roughness = np.clip(roughness + micro * 0.025, 0.12, 0.72)
        n_amp = 2.6
        micro_n = 0.035
        alb_out = rgb_f * is_base[:, :, None] + rgb_metal_lifted * (1.0 - is_base[:, :, None])
        coat, coat_r, n_str = 0.16, 0.16, 0.48
    elif profile == "stone_wood_metal":
        # Mezuzahs: warm stone / marble / wood / glass + silver & gold metal accents
        is_stone_wood = (
            (((hue <= 50) | (hue >= 338)) & (sat > 0.12) & (sat < 0.58) & (lum > 0.32))  # beige/pink marble, parchment
            | ((hue >= 85) & (hue <= 170) & (sat > 0.15))  # green marble
            | ((hue >= 180) & (hue <= 260) & (sat > 0.20))  # blue lapis/glass
            | ((lum < 0.22) & (sat < 0.30))  # black granite
        ).astype(np.float32)
        is_stone_wood = gaussian_filter(is_stone_wood, sigma=2.0)
        is_metal = np.clip(1.0 - is_stone_wood + is_gold * 0.85, 0.0, 1.0)
        metallic = np.clip(0.88 * is_metal + 0.05 * (1.0 - is_metal), 0.04, 0.95)
        roughness = np.clip((0.46 - 0.28 * lum) * is_metal + (0.22 + 0.18 * (1.0 - lum)) * (1.0 - is_metal) + micro * 0.022, 0.12, 0.65)
        n_amp = 1.7
        micro_n = 0.020
        alb_out = rgb_f * (1.0 - is_metal[:, :, None] * 0.75) + rgb_metal_lifted * (is_metal[:, :, None] * 0.75)
        coat, coat_r, n_str = 0.18, 0.14, 0.35
    else:
        # Classic Frank Meisler sculpture: Silver / Gold / Bronze on Granite / Marble / Walnut base
        is_base_stone = (
            (h_norm < 0.28) & (
                ((lum < 0.34) & (sat < 0.40))  # black granite / dark green marble / dark walnut
                | ((hue >= 85) & (hue <= 175) & (sat > 0.14))  # emerald marble
                | (((hue <= 48) | (hue >= 338)) & (sat > 0.12) & (sat < 0.56) & (lum > 0.36))  # beige/pink/rose marble
            )
        ).astype(np.float32)
        is_base_stone = gaussian_filter(is_base_stone, sigma=2.2)
        plaque_gold = (h_norm < 0.14) & (is_gold > 0.5)

        metal_val = np.clip(0.68 + 0.27 * lum + 0.06 * is_gold, 0.55, 0.96)
        metallic = metal_val * (1.0 - is_base_stone) + 0.04 * is_base_stone
        metallic = np.where(plaque_gold, 0.94, metallic)

        metal_rough = np.clip(0.54 - 0.38 * lum, 0.14, 0.60)
        stone_rough = np.clip(0.14 + 0.12 * (1.0 - lum), 0.12, 0.28)
        roughness = metal_rough * (1.0 - is_base_stone) + stone_rough * is_base_stone
        roughness = np.where(plaque_gold, 0.22, roughness)
        roughness = np.clip(roughness + micro * 0.022, 0.10, 0.75)

        n_amp = 2.6
        micro_n = 0.030
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.14, 0.14, 0.44

    # Smooth base normal dampening so granite/marble bases stay sleek & polished
    if base_damp_override is not None:
        base_damp = base_damp_override
    else:
        base_damp = np.clip((1.0 - metallic) * (h_norm < 0.28).astype(np.float32), 0.0, 1.0)
    h_fine = lum - gaussian_filter(lum, sigma=5.0)
    h_med = gaussian_filter(lum, sigma=1.2) - gaussian_filter(lum, sigma=13.0)
    h_field = (h_fine * 1.35 + h_med * 0.75) * (1.0 - 0.86 * base_damp) + micro * (micro_n * (1.0 - 0.70 * base_damp))
    gx = sobel(h_field, axis=1) * n_amp
    gy = sobel(h_field, axis=0) * n_amp
    nz = np.ones_like(gx)
    nlen = np.sqrt(gx * gx + gy * gy + nz * nz) + 1e-8
    normal_rgb = np.stack([(-gx / nlen) * 0.5 + 0.5, (gy / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

    albedo_path = os.path.join(out_dir, "albedo.png")
    orm_path = os.path.join(out_dir, "orm.png")
    normal_path = os.path.join(out_dir, "normal.png")

    Image.fromarray((np.clip(alb_out, 0.0, 1.0) * 255).astype(np.uint8), "RGB").save(albedo_path)
    orm_rgb = np.stack([crevice_ao, roughness, metallic], axis=-1)
    Image.fromarray((np.clip(orm_rgb, 0.0, 1.0) * 255).astype(np.uint8), "RGB").save(orm_path)
    Image.fromarray((np.clip(normal_rgb, 0.0, 1.0) * 255).astype(np.uint8), "RGB").save(normal_path)

    return {
        "albedo_png": albedo_path,
        "orm_png": orm_path,
        "normal_png": normal_path,
        "coat": coat,
        "coat_roughness": coat_r,
        "normal_strength": n_str,
    }


def reconstruct_single_sku(task, shape_pipe, paint_pipe, rembg_fn, args):
    sku = task["sku"]
    fn = task["fname"]
    work_dir = task["work_dir"]
    os.makedirs(work_dir, exist_ok=True)
    done_marker = os.path.join(work_dir, "DONE.json")

    if args.skip_existing and os.path.exists(done_marker) and os.path.exists(task["out_glb"]):
        print(f"[{fn}] Skipping (already reconstructed)")
        return True

    if not task["ref_photo"]:
        print(f"[{fn}] NO REFERENCE PHOTO in catalog — skipping AI reconstruction")
        return False

    if task["is_wall"]:
        print(f"[{fn}] Wall-relief photo panel (already photo-heightfield relief) — keeping photo relief")
        return True

    t_start = time.time()
    print(f"[{fn}] === START ({task['room']} / {task['profile']}) ref={os.path.basename(task['ref_photo'])} ===", flush=True)

    # 1. Foreground extraction
    sq_rgba, tight_rgba = smart_extract_foreground(task["ref_photo"], task["profile"], rembg_fn)
    cutout_path = os.path.join(work_dir, "cutout.png")
    sq_rgba.save(cutout_path)

    # 2. Hunyuan3D-2mini-turbo 3D shape reconstruction
    t1 = time.time()
    with torch.inference_mode():
        mesh = shape_pipe(
            image=sq_rgba,
            num_inference_steps=args.shape_steps,
            octree_resolution=args.octree_res,
            num_chunks=20000,
            generator=torch.manual_seed(42),
            output_type="trimesh",
        )[0]
    raw_glb = os.path.join(work_dir, "raw_shape.glb")
    mesh.export(raw_glb)
    t_shape = time.time() - t1

    # 3. Blender floater cleanup + decimation + Smart UV unwrap -> OBJ
    uv_obj = os.path.join(work_dir, "uv_mesh.obj")
    target_tris = 20000 if task["room"] in ("jerusalem", "special", "jewish-artifact", "gulf") else 16000
    subprocess.run(
        [BLENDER_BIN, "--background", "--python", UV_PREP_SCRIPT, "--", raw_glb, uv_obj, str(target_tris)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    # 4. Numba CPU rasterization + Hunyuan3D-Paint-v2-0-turbo 360-degree synthesis
    t2 = time.time()
    tri_mesh = trimesh.load(uv_obj, force="mesh", process=False)
    renderer = MeshRender(default_resolution=512, texture_size=1024, device="cpu", raster_mode="cr")
    renderer.load_mesh(tri_mesh)

    if args.paint_views == 4:
        azims = [0, 90, 180, 270]
        elevs = [0, 12, 12, 12]
        cam_ids = [[0, 1, 2, 3]]
        bake_weights = [1.6, 0.45, 0.65, 0.45]
    else:
        azims = [0, 90, 180, 270, 0, 180]
        elevs = [0, 0, 0, 0, 90, -90]
        cam_ids = [[0, 1, 2, 3, 4, 5]]
        bake_weights = [1.5, 0.35, 0.55, 0.35, 0.25, 0.15]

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
    t_paint = time.time() - t2

    # 5. Exact Silhouette-Aligned High-Res Real Front Photo Override + 1024x1024 UV Bake
    norm0 = np.array(renderer.render_normal(0, 0, resolution=1024, return_type="pl"))
    sil_mask = ~((norm0[:, :, 0] == 255) & (norm0[:, :, 1] == 255) & (norm0[:, :, 2] == 255))
    ys, xs = np.where(sil_mask)
    v0_up = np.array(views[0].resize((1024, 1024), Image.LANCZOS), dtype=np.float32)

    if len(ys) > 50:
        my0, my1, mx0, mx1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
        mw, mh = max(1, mx1 - mx0 + 1), max(1, my1 - my0 + 1)
        canvas_real = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        canvas_real.paste(tight_rgba.resize((mw, mh), Image.LANCZOS), (mx0, my0))
        real_np = np.array(canvas_real)
        real_a = (real_np[:, :, 3] > 40)
        inter = float(np.logical_and(sil_mask, real_a).sum())
        union = float(np.logical_or(sil_mask, real_a).sum())
        sil_iou = inter / max(union, 1.0)
        if sil_iou >= 0.83:
            eroded = cv2.erode(real_a.astype(np.uint8) * 255, np.ones((5, 5), np.uint8), iterations=1).astype(np.float32) / 255.0
            eroded = cv2.GaussianBlur(eroded, (5, 5), 1.0)
            real_front_rgb = (
                real_np[:, :, :3].astype(np.float32) * eroded[:, :, None] + v0_up * (1.0 - eroded[:, :, None])
            ).clip(0, 255).astype(np.uint8)
        else:
            print(f"[{fn}] Oblique ref photo detected (front silhouette IoU={sil_iou:.2f} < 0.83) — keeping 3D-aligned multiview front!", flush=True)
            real_front_rgb = v0_up.clip(0, 255).astype(np.uint8)
    else:
        real_front_rgb = v0_up.clip(0, 255).astype(np.uint8)

    views_hi = [Image.fromarray(real_front_rgb)] + [v.resize((1024, 1024), Image.LANCZOS) for v in views[1:]]
    tex, mask = renderer.bake_texture(views_hi, elevs, azims, exp=4, weights=bake_weights)
    tex_np = (tex.cpu().numpy() * 255).clip(0, 255).astype(np.uint8)
    mask_np = (mask.squeeze(-1).cpu().numpy().astype(np.uint8)) * 255

    # Clean seam inpaint + 4-pass mipmap gutter dilation
    tex_inpaint = cv2.inpaint(tex_np, 255 - mask_np, 7, cv2.INPAINT_TELEA)
    cur_m = mask_np.copy()
    k3 = np.ones((3, 3), np.uint8)
    for _ in range(4):
        if not (cur_m == 0).any():
            break
        dil = cv2.dilate(tex_inpaint, k3)
        md = cv2.dilate(cur_m, k3)
        ring = (md > 0) & (cur_m == 0)
        tex_inpaint[ring] = dil[ring]
        cur_m = md

    # Save raw baked texture & mask so future PBR retunes take 3s without re-running Hunyuan3D!
    Image.fromarray(tex_inpaint, "RGB").save(os.path.join(work_dir, "tex_baked.png"))
    Image.fromarray(mask_np, "L").save(os.path.join(work_dir, "mask_baked.png"))

    # 6. Paired Multi-Map PBR Texture Synthesis
    uv_pos = renderer.render_uvpos(return_type="np")
    pbr_cfg = synthesize_pbr_maps(tex_inpaint, mask_np, uv_pos, task["profile"], work_dir)

    # 7. Final Blender Multi-Map PBR Assembly, Cycles Comparison Render & Draco/WebP GLB Export
    export_cfg = {
        "sku": sku,
        "fname": fn,
        "uv_obj": uv_obj,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": task["room"] == "mezuzahs" or task["profile"] == "book_matte",
        "compare_png": task["compare_png"],
        "out_glb": task["out_glb"],
        "front_elev_deg": 7.0,
        **pbr_cfg,
    }
    cfg_path = os.path.join(work_dir, "export_cfg.json")
    with open(cfg_path, "w") as f:
        json.dump(export_cfg, f, indent=2)

    subprocess.run(
        [BLENDER_BIN, "--background", "--python", EXPORT_PBR_SCRIPT, "--", cfg_path],
        check=True,
    )

    dt = time.time() - t_start
    with open(done_marker, "w") as f:
        json.dump({"sku": sku, "fname": fn, "elapsed_s": round(dt, 1), "shape_s": round(t_shape, 1), "paint_s": round(t_paint, 1)}, f)
    print(f"[{fn}] === DONE in {dt:.1f}s (shape={t_shape:.1f}s, paint={t_paint:.1f}s) -> {task['out_glb']} ===", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--room", required=True)
    parser.add_argument("--skus", nargs="*", default=None, help="Explicit list of fnames/SKUs to process")
    parser.add_argument("--threads", type=int, default=5)
    parser.add_argument("--shape-steps", type=int, default=5)
    parser.add_argument("--octree-res", type=int, default=256)
    parser.add_argument("--paint-views", type=int, choices=[4, 6], default=4)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    torch.set_num_threads(args.threads)
    tasks = get_room_tasks(args.room)
    if args.skus:
        wanted = set(args.skus)
        tasks = [t for t in tasks if t["fname"] in wanted or t["sku"] in wanted]

    # Filter out already-done / wall / zero-image before loading heavy models if nothing left
    pending = []
    for t in tasks:
        if not t["ref_photo"] or t["is_wall"]:
            continue
        if args.skip_existing and os.path.exists(os.path.join(t["work_dir"], "DONE.json")) and os.path.exists(t["out_glb"]):
            continue
        pending.append(t)

    if not pending:
        print(f"[worker] Nothing pending for room={args.room}!")
        return

    print(f"[worker] Loading models (threads={args.threads}) for {len(pending)} SKUs: {[t['fname'] for t in pending]}", flush=True)
    t0 = time.time()
    shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        "tencent/Hunyuan3D-2mini",
        subfolder="hunyuan3d-dit-v2-mini-turbo",
        use_safetensors=True,
        device="cpu",
        dtype=torch.bfloat16,
    )
    shape_pipe.enable_flashvdm(mc_algo="mc")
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
    print(f"[worker] Both models ready in {time.time()-t0:.1f}s!", flush=True)

    for task in pending:
        reconstruct_single_sku(task, shape_pipe, paint_pipe, rembg_fn, args)


if __name__ == "__main__":
    main()
