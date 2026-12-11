#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Smooth-Normal & Gloss Lacquer Calibration for `modern`:
  1. DA150-W (White Dog): Eliminates severe split-vertex triangle faceting (65,986 verts / 22k tris)
     via UV-safe area-weighted smooth normals and upgrades dim grey-white (mean 0.71) to crisp
     luminous satin-gloss porcelain white (0.78..0.96 preserving subtle crease shading & dark eye
     accents + clearcoat 0.35).
  2. DA130-G (Turquoise Frog): Eliminates split-vertex triangle faceting (60,496 verts / 22k tris)
     via UV-safe smooth normals and boosts dull teal to vibrant glossy turquoise-emerald lacquer
     with vivid tangerine-orange eyes and bright metallic rod accent.
"""

import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import numpy as np
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/modern")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/modern")
TEX_DIR = os.path.join(PASS_SCRATCH, "tex/modern")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def calibrate_modern(sku):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/modern/{sku}.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    apply_uv_safe_smooth_normals(obj)

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }

    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    alb_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "albedo" in n.image.name.lower())
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())

    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    m_orig = np.clip(orm[..., 2], 0.0, 1.0)
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

    if sku == "DA150-W":
        # Preserve dark charcoal eye/nostril pixels while lifting body to crisp luminous porcelain white
        dark_mask = 1.0 - smoothstep(0.18, 0.42, luma)
        w_p5 = float(np.percentile(luma[dark_mask < 0.2], 5))
        w_p95 = float(np.percentile(luma[dark_mask < 0.2], 95))
        w_norm = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
        w_val = 0.78 + 0.18 * np.power(w_norm, 0.85)
        white_rgb = np.stack([w_val * 0.992, w_val * 0.996, w_val * 1.00], axis=-1)
        dark_rgb = np.clip(rgb * 0.55, 0.015, 0.18)
        dm3 = dark_mask[..., None]
        new_rgb = np.clip(white_rgb * (1.0 - dm3) + dark_rgb * dm3, 0.0, 1.0)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
        new_rough = np.clip(0.14 + 0.10 * (1.0 - ao), 0.12, 0.28)
        new_met = np.zeros_like(ao)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.42
            bsdf.inputs["Coat Roughness"].default_value = 0.09
        print(f"[DA150-W] Smooth porcelain calibrated: mean={new_rgb.mean(axis=(0,1)).round(3)}", flush=True)

    elif sku == "DA130-G":
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        # Detect ONLY true orange eyes & dark pupils — original ORM had spurious metallic patches on belly/toes!
        orange_mask = smoothstep(0.12, 0.26, r - b) * smoothstep(0.32, 0.55, r)
        pupil_mask = (1.0 - smoothstep(0.08, 0.20, luma)) * (1.0 - orange_mask)
        body_mask = np.clip(1.0 - np.maximum(orange_mask, pupil_mask), 0.0, 1.0)

        # Pure vibrant glossy turquoise-emerald lacquer matching real photo (zero grey chrome patches!)
        b_p5 = float(np.percentile(luma[body_mask > 0.5], 5))
        b_p95 = float(np.percentile(luma[body_mask > 0.5], 95))
        b_norm = np.clip((luma - b_p5) / max(1e-4, b_p95 - b_p5), 0.0, 1.0)
        shade = 0.54 + 0.52 * np.power(b_norm, 0.85)
        turq_rgb = np.stack([0.03 * shade, 0.58 * shade, 0.49 * shade], axis=-1)
        orange_rgb = np.stack([0.96 * np.clip(shade, 0.72, 1.08), 0.44 * np.clip(shade, 0.72, 1.08), 0.04 * shade], axis=-1)
        pupil_rgb = np.full_like(turq_rgb, 0.018)

        new_rgb = np.clip(
            turq_rgb * body_mask[..., None]
            + orange_rgb * orange_mask[..., None]
            + pupil_rgb * pupil_mask[..., None],
            0.0, 1.0,
        )
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
        new_rough = np.clip(0.16 + 0.10 * (1.0 - ao), 0.14, 0.30)
        new_met = np.full_like(ao, 0.0)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.24
            bsdf.inputs["Coat Roughness"].default_value = 0.14
        print(f"[DA130-G] Pure smooth turquoise gloss calibrated: orange={100*orange_mask.mean():.1f}%", flush=True)

    alb_fp = os.path.join(TEX_DIR, f"{sku}_pass6_albedo.png")
    orm_fp = os.path.join(TEX_DIR, f"{sku}_pass6_orm.png")
    save_and_bind(nt.nodes, "albedo", new_alb, alb_fp, colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, orm_fp, colorspace="Non-Color")

    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=30, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 modern gloss DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku in ["DA150-W", "DA130-G"]:
        if not only or sku in only:
            calibrate_modern(sku)
