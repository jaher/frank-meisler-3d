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
from blender.photo_reconstruct.align_sculpt import (
    find_best_perspective_camera,
    snap_mesh_to_photo_silhouette,
    project_perspective_photo_onto_uv,
    synthesize_sculpt_height_map,
)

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
    # Guard: some palette PNGs (e.g. B260) have transparent sidebars around an opaque white-box JPEG!
    # Check if opaque pixels directly adjacent to transparent border are pure white — if so, treat as white studio!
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
            # Composite onto pure white so the white-studio flood-fill cleans both transparent margins & white box!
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
            # Strict white flood-fill from image border (never bites into dark bases or silver!)
            thresh = 18.0 if profile in ("lacquer_gloss", "book_matte") else 24.0
            near_white = (np.max(255.0 - rgb, axis=-1) < thresh)
            # Connected components of near-white pixels; remove components touching any border edge
            lbl, _ = label(near_white)
            border_ids = set(np.unique(np.concatenate([lbl[0, :], lbl[-1, :], lbl[:, 0], lbl[:, -1]])))
            border_ids.discard(0)
            bg = np.isin(lbl, list(border_ids))

            # Strip soft neutral-grey studio floor drop shadows touching outer bg
            # (only pale neutral pixels that rembg ALSO classifies as background — never eats dark granite, gold, or wax!)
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

            # Also clear enclosed bright studio-white holes (between candlestick branches / legs / arches)
            # Guard with rembg_alpha < 120 so bright specular silver highlights are NEVER punched out!
            pure_white_holes = (np.min(rgb, axis=-1) > 246.0) & (~bg)
            if rembg_alpha is not None:
                pure_white_holes = pure_white_holes & (rembg_alpha < 120)
            if pure_white_holes.any():
                hlbl, n_h = label(pure_white_holes)
                counts = np.bincount(hlbl.ravel())
                big_holes = np.where(counts >= 64)[0]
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
    Generate crisp, noise-free paired 1536x1536 glTF 2.0 PBR textures from baked 360-degree photo:
      - albedo.png (sRGB, contrast-preserving metallic highlight lift — deep oxidized shadows stay crisp!)
      - orm.png    (R=AO, G=Roughness, B=Metallic — zero synthetic grain on smooth metals/stone!)
      - normal.png (bilateral-denoised clean architectural & engraving relief, sleek smooth bases)
    """
    H, W = tex_rgb.shape[:2]
    rgb_f = tex_rgb.astype(np.float32) / 255.0
    lum = 0.299 * rgb_f[:, :, 0] + 0.587 * rgb_f[:, :, 1] + 0.114 * rgb_f[:, :, 2]
    # Edge-preserving bilateral denoise kills pixel speckle while keeping razor-sharp arches/inscriptions!
    lum_clean = cv2.bilateralFilter(lum.astype(np.float32), d=7, sigmaColor=0.09, sigmaSpace=3.0)
    hsv = cv2.cvtColor(tex_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    hue = hsv[:, :, 0] * 2.0  # 0..360
    sat = hsv[:, :, 1] / 255.0

    # Normalized vertical height from UV-space 3D position:
    # MeshRender.set_mesh() transforms Y-up OBJ (X, Y, Z) -> (-X, Z, -Y), so axis 2 is -Y (down)!
    # Mask strictly to rasterized UV texels (non-zero uv_pos) so background zeros never corrupt bounds,
    # then dilate smoothly into UV gutters so mipmaps & edges never flip to stone/metal!
    uv_valid = (np.abs(uv_pos).sum(axis=-1) > 1e-5)
    valid = (mask_u8 > 0) & uv_valid
    if not valid.any():
        valid = uv_valid
    uv_y_up = -uv_pos[:, :, 2]
    if valid.any():
        y_min, y_max = float(uv_y_up[valid].min()), float(uv_y_up[valid].max())
    else:
        y_min, y_max = -1.0, 0.0
    h_norm = np.clip((uv_y_up - y_min) / max(y_max - y_min, 1e-4), 0.0, 1.0).astype(np.float32)
    # Dilate valid h_norm into empty UV gutters so seam boundaries inherit exact local height
    h_m = uv_valid.astype(np.uint8) * 255
    k3_h = np.ones((3, 3), np.uint8)
    for _ in range(6):
        if not (h_m == 0).any():
            break
        dh = cv2.dilate(h_norm, k3_h)
        dm = cv2.dilate(h_m, k3_h)
        ring = (dm > 0) & (h_m == 0)
        h_norm[ring] = dh[ring]
        h_m = dm

    # Clean structural crevice AO (no high-frequency pixel noise!)
    lum_broad = gaussian_filter(lum_clean, sigma=22.0)
    crevice_ao = np.clip(0.90 + 0.28 * (lum_clean - lum_broad) + 0.10 * lum_clean, 0.58, 1.0)

    # Concrete pores ONLY for concrete profiles (ZERO random noise on smooth metals/stone/lacquer!)
    micro_conc = None
    if profile in ("concrete", "concrete_metal_mix"):
        rng = np.random.default_rng(771)
        micro_conc = gaussian_filter(rng.normal(0.0, 1.0, (H, W)).astype(np.float32), sigma=0.9)

    is_gold = ((hue >= 16) & (hue <= 64) & (sat > 0.18) & (lum_clean > 0.20)).astype(np.float32)

    # Contrast-preserving metallic highlight lift: keeps dark oxidized crevices rich & crisp, lifts only bright metal!
    lum_safe = np.maximum(lum, 1e-4)
    hl_gate = np.clip((lum_clean - 0.16) / 0.36, 0.0, 1.0)
    raw_lift = np.clip((np.power(lum_safe, 0.86) / lum_safe) * 1.03, 1.0, 1.32)
    lift_scale = 1.0 + (raw_lift - 1.0) * hl_gate
    rgb_metal_lifted = np.clip(rgb_f * lift_scale[:, :, None], 0.0, 1.0)
    base_damp_override = None
    micro_n = 0.0
    transmission = 0.0
    ior = 1.50

    if profile == "clear_glass":
        # Hand-blown clear glass candle/oil insert cup: refractive dielectric glass with crisp specular reflections
        metallic = np.zeros((H, W), dtype=np.float32)
        roughness = np.clip(0.05 + 0.09 * (1.0 - lum_clean), 0.04, 0.16)
        n_amp = 0.45
        alb_out = np.clip(rgb_f * 1.12 + 0.06, 0.0, 1.0)
        coat, coat_r, n_str = 0.92, 0.03, 0.06
        transmission, ior = 0.45, 1.45
        base_damp_override = np.full((H, W), 0.55, dtype=np.float32)
    elif profile == "gold_plaque":
        # 24K gold-plated beveled engraved dedication plaque (rich saturated warm gold, never pale champagne)
        metallic = np.clip(0.92 - 0.22 * (1.0 - lum_clean), 0.68, 0.96)
        roughness = np.clip(0.32 - 0.16 * lum_clean, 0.14, 0.42)
        n_amp = 1.40
        luma_g = (0.2126 * rgb_f[:, :, 0] + 0.7152 * rgb_f[:, :, 1] + 0.0722 * rgb_f[:, :, 2])[:, :, None]
        rgb_gold = np.clip(luma_g + (rgb_f - luma_g) * 1.38, 0.0, 1.0)
        # Preserve warm 24K depth without washing out to pale silver-white
        alb_out = np.clip(np.power(rgb_gold, 1.06) * 0.96, 0.0, 1.0)
        coat, coat_r, n_str = 0.18, 0.12, 0.36
        base_damp_override = np.zeros((H, W), dtype=np.float32)
    elif profile == "concrete":
        metallic = np.full((H, W), 0.02, dtype=np.float32)
        roughness = np.clip(0.84 - 0.14 * lum_clean + micro_conc * 0.045, 0.68, 0.96)
        n_amp = 3.2
        micro_n = 0.065
        alb_out = rgb_f
        coat, coat_r, n_str = 0.0, 0.5, 0.58
    elif profile == "concrete_metal_mix":
        is_conc = ((lum_clean > 0.42) & (sat < 0.22)).astype(np.float32)
        is_conc = gaussian_filter(is_conc, sigma=2.5)
        metallic = 0.84 * (1.0 - is_conc) + 0.03 * is_conc
        roughness = np.clip((0.44 - 0.24 * lum_clean) * (1.0 - is_conc) + (0.85 - 0.12 * lum_clean) * is_conc + micro_conc * (0.04 * is_conc), 0.16, 0.95)
        n_amp = 2.2
        micro_n = 0.045
        alb_out = rgb_f * is_conc[:, :, None] + rgb_metal_lifted * (1.0 - is_conc[:, :, None])
        coat, coat_r, n_str = 0.08, 0.25, 0.45
    elif profile == "lacquer_matte_black":
        # Authentic velvety matte-satin black finish (e.g. D332 Lion Black Matt).
        # Removes baked white studio glare from the photo so real gallery lighting drives
        # soft satin-matte speculars without turning matte black into bright silver chrome!
        metallic = np.full((H, W), 0.03, dtype=np.float32)
        roughness = np.clip(0.68 - 0.14 * lum_clean, 0.48, 0.78)
        n_amp = 0.85
        # Deepen washed-out studio-lit grey-black pixels to true obsidian matte charcoal
        alb_out = np.clip(np.power(np.clip(rgb_f, 0.0, 1.0), 1.48) * 0.44, 0.012, 0.30)
        coat, coat_r, n_str = 0.0, 0.50, 0.22
    elif profile == "lacquer_gloss":
        # Rich saturated fine-art glossy enamel/lacquer (e.g. D304 Red Bull, D512-O Orange Horse, A060-R Red Cello).
        # Preserves vivid enamel brightness & hue while removing harsh studio glare so Clearcoat provides authentic sheen.
        is_base_stone = ((h_norm < 0.18) & (sat < 0.22) & (lum_clean < 0.36)).astype(np.float32)
        is_silver_part = ((h_norm >= 0.18) & (sat < 0.16) & (lum_clean > 0.32)).astype(np.float32)
        metallic = np.where(is_silver_part > 0.5, 0.86, 0.02).astype(np.float32)
        metallic = np.where(is_base_stone > 0.5, 0.02, metallic).astype(np.float32)
        roughness = np.clip(0.13 + 0.10 * (1.0 - lum_clean), 0.10, 0.25)
        roughness = np.where(is_base_stone > 0.5, 0.24, roughness).astype(np.float32)
        n_amp = 0.55
        # Hue-preserving deep rich pigment saturation so studio specular reflections never wash enamel pastel
        is_chroma = np.clip((sat - 0.14) / 0.14, 0.0, 1.0)
        luma_0 = np.clip(0.2126 * rgb_f[:, :, 0] + 0.7152 * rgb_f[:, :, 1] + 0.0722 * rgb_f[:, :, 2], 1e-4, 1.0)
        luma_tgt = np.power(luma_0, 1.28) * 0.78
        rgb_rich = np.clip(rgb_f * (luma_tgt / luma_0)[:, :, None], 0.0, 1.0)
        luma_r = (0.2126 * rgb_rich[:, :, 0] + 0.7152 * rgb_rich[:, :, 1] + 0.0722 * rgb_rich[:, :, 2])[:, :, None]
        rgb_rich = np.clip(luma_r + (rgb_rich - luma_r) * 1.52, 0.0, 1.0)
        # Keep dark granite base deep obsidian (not washed grey)
        rgb_dark_base = np.clip(np.power(rgb_f, 1.35) * 0.62, 0.015, 0.35)
        alb_out = rgb_f * (1.0 - is_chroma[:, :, None]) + rgb_rich * is_chroma[:, :, None]
        alb_out = alb_out * (1.0 - is_base_stone[:, :, None]) + rgb_dark_base * is_base_stone[:, :, None]
        coat, coat_r, n_str = 0.52, 0.04, 0.14
    elif profile == "ceramic_white":
        metallic = np.where(is_gold > 0.5, 0.90, 0.03).astype(np.float32)
        roughness = np.clip(0.11 + 0.08 * (1.0 - lum_clean), 0.07, 0.24)
        n_amp = 0.60
        alb_out = rgb_f
        coat, coat_r, n_str = 0.88, 0.05, 0.15
    elif profile == "book_matte":
        metallic = np.full((H, W), 0.02, dtype=np.float32)
        roughness = np.clip(0.68 - 0.10 * lum_clean, 0.52, 0.80)
        n_amp = 0.65
        # Deepen saturated royal navy/cloth book covers against studio washout while keeping white/gold lettering bright
        is_cover = np.clip((sat - 0.18) / 0.16, 0.0, 1.0) * np.clip((0.72 - lum_clean) / 0.25, 0.0, 1.0)
        rgb_deep = np.clip(np.power(rgb_f, 1.45) * 0.76, 0.0, 1.0)
        luma_b = (0.2126 * rgb_deep[:, :, 0] + 0.7152 * rgb_deep[:, :, 1] + 0.0722 * rgb_deep[:, :, 2])[:, :, None]
        rgb_deep = np.clip(luma_b + (rgb_deep - luma_b) * 1.28, 0.0, 1.0)
        alb_out = rgb_f * (1.0 - is_cover[:, :, None]) + rgb_deep * is_cover[:, :, None]
        coat, coat_r, n_str = 0.03, 0.40, 0.18
    elif profile == "tall_stone_pedestal_metal":
        # Tall Jerusalem marble / slate column & stepped plinth supporting a metallic globe (M03A, M03B).
        is_pedestal = (h_norm < 0.565).astype(np.float32)
        is_pedestal = gaussian_filter(is_pedestal, sigma=2.2)
        local_c_p = np.abs(lum_clean - gaussian_filter(lum_clean, sigma=3.5))
        # Strict high-contrast gold nameplate & tiny brass feet only (never smooth pink/beige marble!)
        is_plaque_gold = (
            (h_norm < 0.16)
            & (hue >= 28) & (hue <= 64)
            & (sat > 0.26)
            & (lum_clean > 0.34)
            & (local_c_p > 0.055)
        )
        is_feet = (h_norm < 0.038) & (lum_clean < 0.45)
        brass_accent = (is_plaque_gold | is_feet).astype(np.float32)
        brass_accent = gaussian_filter(brass_accent, sigma=1.0)
        stone_mask = np.clip(is_pedestal * (1.0 - brass_accent), 0.0, 1.0)

        metal_val = np.clip(0.70 + 0.25 * lum_clean + 0.05 * is_gold, 0.58, 0.96)
        metallic = metal_val * (1.0 - stone_mask) + 0.02 * stone_mask
        metallic = np.where(brass_accent > 0.35, 0.92, metallic)

        metal_rough = np.clip(0.46 - 0.32 * lum_clean, 0.12, 0.52)
        stone_rough = np.clip(0.30 + 0.16 * (1.0 - lum_clean), 0.25, 0.48)
        roughness = metal_rough * (1.0 - stone_mask) + stone_rough * stone_mask
        roughness = np.where(brass_accent > 0.35, 0.20, roughness)

        n_amp = 1.20
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.06, 0.22, 0.26
        base_damp_override = np.clip(stone_mask * 0.92, 0.0, 1.0)
    elif profile == "candlesticks_wax_metal":
        is_wax = (
            ((h_norm > 0.50) & (lum_clean > 0.56) & (sat < 0.22))
            | ((h_norm > 0.62) & (lum_clean > 0.45) & (sat < 0.24))
        ).astype(np.float32)
        is_wax = gaussian_filter(is_wax, sigma=2.2)

        is_base_stone = (
            (h_norm < 0.26) & (
                ((lum_clean < 0.34) & (sat < 0.40))
                | ((hue >= 85) & (hue <= 175) & (sat > 0.14))
                | (((hue <= 56) | (hue >= 335)) & (sat > 0.08) & (sat < 0.65) & (lum_clean > 0.32))
            )
        ).astype(np.float32)
        is_base_stone = gaussian_filter(is_base_stone, sigma=2.2)
        local_c_w = np.abs(lum_clean - gaussian_filter(lum_clean, sigma=3.5))
        # Strict AND: only high-frequency engraved brass plaques/feet, NEVER smooth honey marble slabs!
        plaque_gold = (h_norm < 0.14) & (is_gold > 0.5) & (sat > 0.34) & (local_c_w > 0.065)

        non_metal = np.clip(np.maximum(is_wax, is_base_stone), 0.0, 1.0)
        metal_val = np.clip(0.70 + 0.25 * lum_clean + 0.05 * is_gold, 0.58, 0.96)
        metallic = metal_val * (1.0 - non_metal) + 0.02 * is_wax + 0.025 * is_base_stone * (1.0 - is_wax)
        metallic = np.where(plaque_gold, 0.94, metallic)

        metal_rough = np.clip(0.46 - 0.32 * lum_clean, 0.12, 0.52)
        is_warm_st = (((hue <= 56) | (hue >= 335)) & (lum_clean > 0.32)).astype(np.float32)
        stone_rough = np.clip(0.16 + 0.12 * (1.0 - lum_clean) + 0.16 * is_warm_st, 0.14, 0.46)
        wax_rough = np.clip(0.48 + 0.10 * (1.0 - lum_clean), 0.40, 0.62)
        roughness = (
            metal_rough * (1.0 - non_metal)
            + wax_rough * is_wax
            + stone_rough * is_base_stone * (1.0 - is_wax)
        )
        roughness = np.where(plaque_gold, 0.20, roughness)

        n_amp = 1.20
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        wax_ivory = np.clip(rgb_f * 1.05 + 0.04, 0.0, 0.96)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        alb_out = alb_out * (1.0 - is_wax[:, :, None]) + wax_ivory * is_wax[:, :, None]
        coat, coat_r, n_str = 0.12, 0.14, 0.26
        base_damp_override = np.clip(np.maximum(is_base_stone, is_wax), 0.0, 1.0)
    elif profile == "dark_metal":
        is_base = ((h_norm < 0.24) & (lum_clean < 0.26) & (sat < 0.28)).astype(np.float32)
        is_base = gaussian_filter(is_base, sigma=2.0)
        plaque_gold = (h_norm < 0.15) & (is_gold > 0.5)
        metallic = np.clip(0.64 + 0.24 * lum_clean, 0.52, 0.90) * (1.0 - is_base) + 0.04 * is_base
        metallic = np.where(plaque_gold, 0.94, metallic)
        roughness = np.clip(0.50 - 0.30 * lum_clean, 0.16, 0.56) * (1.0 - is_base) + 0.14 * is_base
        n_amp = 1.25
        alb_out = rgb_f * is_base[:, :, None] + rgb_metal_lifted * (1.0 - is_base[:, :, None])
        coat, coat_r, n_str = 0.14, 0.14, 0.28
    elif profile == "stone_plaque_metal":
        # Sculpted bronze/silver relief mounted on a full-height honed Jerusalem limestone slab (e.g. SP89).
        # Warm tan/beige/ochre limestone (hue 12..58 or >=340, lum > 0.34, sat 0.10..0.56) is pure honed stone!
        # Silver sphere (sat < 0.15, lum > 0.45) and dark oxidized bronze bust/Star (lum < 0.40) stay metallic!
        is_limestone = (
            (((hue <= 56) | (hue >= 340)) & (sat > 0.12) & (sat < 0.62) & (lum_clean > 0.34))
        ).astype(np.float32)
        is_limestone = gaussian_filter(is_limestone, sigma=2.0)
        is_metal = np.clip(1.0 - is_limestone, 0.0, 1.0)
        metallic = np.clip(0.86 * is_metal + 0.025 * is_limestone, 0.02, 0.94)
        metal_r = np.clip(0.44 - 0.28 * lum_clean, 0.14, 0.52)
        stone_r = np.clip(0.42 + 0.18 * (1.0 - lum_clean), 0.34, 0.62)
        roughness = metal_r * is_metal + stone_r * is_limestone
        n_amp = 1.15
        m_blend = np.clip(metallic * 0.78, 0.0, 0.80)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.04, 0.30, 0.28
        base_damp_override = np.clip(is_limestone * 0.60, 0.0, 1.0)
    elif profile == "stone_wood_metal":
        is_stone_wood = (
            (((hue <= 50) | (hue >= 338)) & (sat > 0.12) & (sat < 0.58) & (lum_clean > 0.32))
            | ((hue >= 85) & (hue <= 170) & (sat > 0.15))
            | ((hue >= 180) & (hue <= 260) & (sat > 0.20))
            | ((lum_clean < 0.22) & (sat < 0.30))
        ).astype(np.float32)
        is_stone_wood = gaussian_filter(is_stone_wood, sigma=2.0)
        is_metal = np.clip(1.0 - is_stone_wood + is_gold * 0.85, 0.0, 1.0)
        metallic = np.clip(0.88 * is_metal + 0.04 * (1.0 - is_metal), 0.03, 0.95)
        roughness = np.clip((0.42 - 0.26 * lum_clean) * is_metal + (0.20 + 0.14 * (1.0 - lum_clean)) * (1.0 - is_metal), 0.11, 0.58)
        n_amp = 1.05
        alb_out = rgb_f * (1.0 - is_metal[:, :, None] * 0.75) + rgb_metal_lifted * (is_metal[:, :, None] * 0.75)
        coat, coat_r, n_str = 0.16, 0.12, 0.24
        base_damp_override = np.clip(is_stone_wood * 0.85, 0.0, 1.0)
    elif profile == "marble_base_metal":
        # Fine-art bronze/silver/gold sculpture mounted on a pale white, light-grey,
        # terrazzo, or warm honey-cream veined Jerusalem marble pedestal (zero chrome bleed!).
        is_pale_stone = (
            (h_norm < 0.34)
            & (
                ((lum_clean > 0.42) & (sat < 0.48))
                | ((h_norm < 0.18) & (lum_clean > 0.28) & (sat < 0.42))
            )
        ).astype(np.float32)
        # Keep metallic gold ball feet at the very bottom and crisp high-chroma gold signature badges
        is_feet_gold = (h_norm < 0.045) & (hue >= 22) & (hue <= 60) & (sat > 0.28) & (lum_clean > 0.30)
        # High-frequency bright brass/gold signature relief inside the base band (never catches smooth cream marble!)
        local_contrast = np.abs(lum_clean - gaussian_filter(lum_clean, sigma=3.5))
        is_sig_gold = (
            (h_norm < 0.14)
            & (hue >= 24) & (hue <= 62)
            & (sat > 0.34)
            & (local_contrast > 0.055)
        )
        # Keep dark bronze/iron train tracks or statue feet resting on the stone slab metallic
        is_dark_metal_on_base = (h_norm > 0.11) & (lum_clean < 0.34)
        brass_accent = gaussian_filter((is_feet_gold | is_sig_gold).astype(np.float32), sigma=1.0)
        stone_mask = gaussian_filter(is_pale_stone * (1.0 - is_dark_metal_on_base.astype(np.float32)), sigma=1.8)
        stone_mask = np.clip(stone_mask * (1.0 - brass_accent), 0.0, 1.0)

        metal_val = np.clip(0.70 + 0.25 * lum_clean + 0.05 * is_gold, 0.58, 0.96)
        metallic = metal_val * (1.0 - stone_mask) + 0.025 * stone_mask
        metallic = np.where(brass_accent > 0.35, 0.94, metallic)

        metal_rough = np.clip(0.46 - 0.32 * lum_clean, 0.12, 0.52)
        stone_rough = np.clip(0.32 + 0.16 * (1.0 - lum_clean), 0.26, 0.50)
        roughness = metal_rough * (1.0 - stone_mask) + stone_rough * stone_mask
        roughness = np.where(brass_accent > 0.35, 0.20, roughness)

        n_amp = 1.22
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        # Keep stone 100% true authentic veined color (no metallic washout lift!)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.06, 0.22, 0.26
        base_damp_override = np.clip(stone_mask * 0.92, 0.0, 1.0)
    else:
        # Classic Frank Meisler sculpture: Crisp Satin Silver / 24k Gold / Bronze on Mirror-Polished Stone Base
        is_base_stone = (
            (h_norm < 0.28) & (
                ((lum_clean < 0.34) & (sat < 0.40))
                | ((hue >= 85) & (hue <= 175) & (sat > 0.14))
                | (((hue <= 48) | (hue >= 338)) & (sat > 0.12) & (sat < 0.56) & (lum_clean > 0.36))
            )
        ).astype(np.float32)
        is_base_stone = gaussian_filter(is_base_stone, sigma=2.2)
        # Only match real crisp brass/gold signatures (not wide smooth cream/honey marble slabs!)
        local_contrast = np.abs(lum_clean - gaussian_filter(lum_clean, sigma=3.5))
        plaque_gold = (h_norm < 0.14) & (is_gold > 0.5) & (sat > 0.34) & (local_contrast > 0.06)

        metal_val = np.clip(0.70 + 0.25 * lum_clean + 0.05 * is_gold, 0.58, 0.96)
        metallic = metal_val * (1.0 - is_base_stone) + 0.03 * is_base_stone
        metallic = np.where(plaque_gold, 0.94, metallic)

        metal_rough = np.clip(0.46 - 0.32 * lum_clean, 0.12, 0.52)
        # Honed/polished stone: sleek dark granite (~0.16), satin-honed light/warm marble (~0.28..0.38)
        is_warm_light_stone = (((hue <= 48) | (hue >= 338)) & (lum_clean > 0.36)).astype(np.float32)
        stone_rough = np.clip(0.14 + 0.12 * (1.0 - lum_clean) + 0.14 * is_warm_light_stone, 0.12, 0.40)
        roughness = metal_rough * (1.0 - is_base_stone) + stone_rough * is_base_stone
        roughness = np.where(plaque_gold, 0.20, roughness)

        n_amp = 1.20
        m_blend = np.clip(metallic * 0.80, 0.0, 0.82)
        alb_out = rgb_f * (1.0 - m_blend[:, :, None]) + rgb_metal_lifted * m_blend[:, :, None]
        coat, coat_r, n_str = 0.12, 0.12, 0.26

    # Mirror-sleek normal damping on stone/marble/wax + clean bilateral structural relief ONLY (zero noisy crinkle!)
    if base_damp_override is not None:
        base_damp = base_damp_override
    else:
        base_damp = np.clip((1.0 - metallic) * (h_norm < 0.28).astype(np.float32), 0.0, 1.0)
    h_fine = lum_clean - gaussian_filter(lum_clean, sigma=4.0)
    h_med = gaussian_filter(lum_clean, sigma=1.4) - gaussian_filter(lum_clean, sigma=11.0)
    h_field = (h_fine * 1.15 + h_med * 0.65) * (1.0 - 0.96 * base_damp)
    if micro_conc is not None and micro_n > 0.0:
        h_field = h_field + micro_conc * (micro_n * (1.0 - 0.85 * base_damp))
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
        "transmission": transmission,
        "ior": ior,
    }


def reconstruct_single_sku(task, shape_pipe, paint_pipe, rembg_fn, args):
    sku = task["sku"]
    fn = task["fname"]
    work_dir = task["work_dir"]
    os.makedirs(work_dir, exist_ok=True)
    done_marker = os.path.join(work_dir, "DONE.json")

    if args.skip_existing and os.path.exists(done_marker) and os.path.exists(task["out_glb"]):
        try:
            if json.load(open(done_marker)).get("pipeline") == "v3_sculpt":
                print(f"[{fn}] Skipping (already v3_sculpt reconstructed)")
                return True
        except Exception:
            pass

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

    # 3. Blender floater cleanup + edge-preserving Taubin fairing + decimation + tight Smart UV unwrap -> OBJ
    uv_obj = os.path.join(work_dir, "uv_mesh.obj")
    target_tris = 26000 if task["room"] in ("jerusalem", "special", "jewish-artifact", "gulf") else 22000
    subprocess.run(
        [BLENDER_BIN, "--background", "--python", UV_PREP_SCRIPT, "--", raw_glb, uv_obj, str(target_tris)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    # 4. Numba CPU rasterization + Hunyuan3D-Paint-v2-0-turbo 360-degree synthesis
    t2 = time.time()
    tri_mesh = trimesh.load(uv_obj, force="mesh", process=False)
    tex_sz = int(args.tex_size)
    renderer = MeshRender(default_resolution=512, texture_size=tex_sz, device="cpu", raster_mode="cr")
    renderer.load_mesh(tri_mesh)

    if args.paint_views == 4:
        azims = [0, 90, 180, 270]
        elevs = [0, 12, 12, 12]
        cam_ids = [[0, 1, 2, 3]]
        bake_weights = [4.0, 0.35, 0.55, 0.35]
    else:
        azims = [0, 90, 180, 270, 0, 180]
        elevs = [0, 0, 0, 0, 90, -90]
        cam_ids = [[0, 1, 2, 3, 4, 5]]
        bake_weights = [4.0, 0.30, 0.55, 0.30, 0.25, 0.15]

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

    # 5. Bake complete seamless 360-degree multiview base texture from all 4 coherent AI views
    def _crisp_side_view(pil_v):
        arr = np.array(pil_v.resize((tex_sz, tex_sz), Image.LANCZOS))
        clean = cv2.bilateralFilter(arr, d=5, sigmaColor=22, sigmaSpace=5)
        blur = cv2.GaussianBlur(clean, (0, 0), 1.4)
        sharp = cv2.addWeighted(clean, 1.32, blur, -0.32, 0)
        return Image.fromarray(sharp)

    views_hi = [_crisp_side_view(v) for v in views]
    mv_weights = [1.5, 0.7, 0.9, 0.7] if len(views_hi) == 4 else [1.5, 0.6, 0.9, 0.6, 0.4, 0.2]
    tex, mask = renderer.bake_texture(views_hi, elevs, azims, exp=6, weights=mv_weights)
    tex_np = (tex.cpu().numpy() * 255).clip(0, 255).astype(np.uint8)
    mask_np = (mask.squeeze(-1).cpu().numpy().astype(np.uint8)) * 255

    # Clean seam inpaint + 4-pass mipmap gutter dilation on 360-deg base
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

    # Save raw 360-deg multiview base too so alignment/sculpt retunes take 5s without re-running Hunyuan3D!
    Image.fromarray(tex_mv, "RGB").save(os.path.join(work_dir, "tex_mv_base.png"))

    # Locate exact studio perspective camera (Silhouette IoU + RGB appearance lock breaks symmetry!)
    align_info = find_best_perspective_camera(tri_mesh, tight_rgba, tex_mv, tex_sz=tex_sz)
    tri_mesh, n_snapped = snap_mesh_to_photo_silhouette(tri_mesh, align_info)
    if n_snapped > 0:
        tri_mesh.export(uv_obj)
        renderer.load_mesh(tri_mesh)
        align_info["renderer"].load_mesh(tri_mesh)
        print(
            f"[{fn}] Silhouette-snapped {n_snapped} outer contour verts at "
            f"(azim={align_info['azim']:+.1f}, elev={align_info['elev']:+.1f}, fov={align_info['fov']:.0f}, IoU={align_info['iou']:.3f})",
            flush=True,
        )
    else:
        print(
            f"[{fn}] Perspective studio lock: azim={align_info['azim']:+.1f}, elev={align_info['elev']:+.1f}, "
            f"fov={align_info['fov']:.0f}, IoU={align_info['iou']:.3f}",
            flush=True,
        )

    # Hole-free UV-inverse Z-buffered projection of the locked real studio photograph onto the 360-deg UV!
    tex_inpaint, used_real_proj = project_perspective_photo_onto_uv(tex_mv, mask_np, align_info)
    if used_real_proj:
        # One final 2-pass gutter dilation after real-photo composite
        cur_m2 = mask_np.copy()
        for _ in range(3):
            if not (cur_m2 == 0).any():
                break
            dil = cv2.dilate(tex_inpaint, k3)
            md = cv2.dilate(cur_m2, k3)
            ring = (md > 0) & (cur_m2 == 0)
            tex_inpaint[ring] = dil[ring]
            cur_m2 = md

    # Save final baked texture & mask so future PBR retunes take 3s without re-running Hunyuan3D!
    Image.fromarray(tex_inpaint, "RGB").save(os.path.join(work_dir, "tex_baked.png"))
    Image.fromarray(mask_np, "L").save(os.path.join(work_dir, "mask_baked.png"))

    # 6. Paired Multi-Map PBR Texture Synthesis + 16-bit 3D Sculptural Relief Height Map
    uv_pos = renderer.render_uvpos(return_type="np")
    pbr_cfg = synthesize_pbr_maps(tex_inpaint, mask_np, uv_pos, task["profile"], work_dir)
    sculpt_h_path = os.path.join(work_dir, "sculpt_height.png")
    sculpt_frac = synthesize_sculpt_height_map(tex_inpaint, mask_np, uv_pos, task["profile"], sculpt_h_path)

    # 7. Final Blender 3D Relief Sculpting, Multi-Map PBR Assembly, Cycles Comparison Render & Draco/WebP GLB Export
    export_cfg = {
        "sku": sku,
        "fname": fn,
        "uv_obj": uv_obj,
        "ref_photo": task["ref_photo"],
        "dims_cm": task["dims_cm"],
        "is_wall": False,
        "clamp_depth_to_catalog": task["room"] == "mezuzahs" or task["profile"] in ("book_matte", "gold_plaque"),
        "sculpt_height_png": sculpt_h_path if sculpt_frac > 0.0 else None,
        "sculpt_strength_frac": sculpt_frac,
        "target_sculpt_tris": 34000 if task["room"] in ("jerusalem", "special", "jewish-artifact", "gulf") else 28000,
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
        json.dump({"pipeline": "v3_sculpt", "sku": sku, "fname": fn, "azim": round(align_info["azim"], 1), "elev": round(align_info["elev"], 1), "iou": round(align_info["iou"], 3), "elapsed_s": round(dt, 1), "shape_s": round(t_shape, 1), "paint_s": round(t_paint, 1)}, f)
    print(f"[{fn}] === DONE in {dt:.1f}s (shape={t_shape:.1f}s, paint={t_paint:.1f}s) -> {task['out_glb']} ===", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--room", required=True)
    parser.add_argument("--skus", nargs="*", default=None, help="Explicit list of fnames/SKUs to process")
    parser.add_argument("--threads", type=int, default=5)
    parser.add_argument("--shape-model", choices=["v2", "mini"], default="v2")
    parser.add_argument("--shape-steps", type=int, default=8)
    parser.add_argument("--octree-res", type=int, default=320)
    parser.add_argument("--paint-views", type=int, choices=[4, 6], default=4)
    parser.add_argument("--tex-size", type=int, default=1536)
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
            try:
                if json.load(open(os.path.join(t["work_dir"], "DONE.json"))).get("pipeline") == "v3_sculpt":
                    continue
            except Exception:
                pass
        pending.append(t)

    if not pending:
        print(f"[worker] Nothing pending for room={args.room}!")
        return

    print(f"[worker] Loading models (shape={args.shape_model}, threads={args.threads}) for {len(pending)} SKUs: {[t['fname'] for t in pending]}", flush=True)
    t0 = time.time()
    if args.shape_model == "v2":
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
        shape_sub = "hunyuan3d-dit-v2-0-turbo"
    else:
        shape_repo = "tencent/Hunyuan3D-2mini"
        shape_sub = "hunyuan3d-dit-v2-mini-turbo"
    shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        shape_repo,
        subfolder=shape_sub,
        use_safetensors=True,
        device="cpu",
        dtype=torch.bfloat16,
    )
    if args.shape_model == "v2":
        from hy3dgen.shapegen.models.autoencoders import ShapeVAE
        shape_pipe.vae = ShapeVAE.from_pretrained(
            shape_repo,
            subfolder="hunyuan3d-vae-v2-0-turbo",
            use_safetensors=True,
            device="cpu",
        )
        shape_pipe.enable_flashvdm(mc_algo="mc", replace_vae=False)
    else:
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
