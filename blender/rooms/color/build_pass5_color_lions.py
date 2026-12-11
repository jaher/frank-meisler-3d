#!/usr/bin/env python3
"""
Pass 5 Deep Likeness PBR Calibration for `color` (D332 Black Lion & D333 White Lion):
  1. D332 (Royal Lion Black): Upgrades chalky matte grey (roughness=0.64, mean albedo=0.065)
     to sleek satin-obsidian jet-black lacquer (albedo 0.008..0.055 preserving full sculpted
     crevice shading + satin roughness 0.21..0.35 modulated by AO + clearcoat 0.35) matching
     the real product photo.
  2. D333 (Royal Lion White): Upgrades dim grey-white porcelain & pale beige nose/claws to
     crisp luminous satin porcelain white (0.82..0.96 with preserved crevice shading, metallic=0)
     contrasted with gleaming 24K mirror gold (metallic=0.96, roughness=0.16) on nose, eyes,
     claws, and hind-leg tufts matching the real product photo.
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

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/color")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/color")
TEX_DIR = os.path.join(PASS_SCRATCH, "tex/color")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def img_to_np(bl_img):
    w, h = bl_img.size[:]
    arr = np.array(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    # Blender stores bottom-to-top; flip vertically for PIL
    return np.flipud(arr)


def save_and_bind(bl_nodes, target_name, arr_01, out_fp, colorspace="sRGB"):
    arr_u8 = np.clip(np.round(arr_01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(arr_u8, "RGBA" if arr_u8.shape[2] == 4 else "RGB").save(out_fp)
    new_img = bpy.data.images.load(out_fp, check_existing=False)
    new_img.colorspace_settings.name = colorspace
    new_img.pack()
    for n in bl_nodes:
        if n.type == "TEX_IMAGE" and n.image:
            nm = n.image.name.lower()
            if target_name == "orm":
                hit = ("orm" in nm) and ("normal" not in nm)
            else:
                hit = target_name in nm
            if hit:
                n.image = new_img


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def apply_uv_safe_smooth_normals(obj):
    """Compute area-weighted smooth normals across coincident split vertices WITHOUT welding UVs."""
    mesh = obj.data
    verts = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", verts)
    verts = verts.reshape(-1, 3)

    # Quantize 3D positions to 1e-5 m buckets to group coincident UV-seam/flat-split vertices
    keys = np.round(verts * 1e5).astype(np.int64)
    # Build area-weighted face normals accumulated per unique 3D vertex position
    acc = {}
    for poly in mesh.polygons:
        poly.use_smooth = True
        fn = np.array(poly.normal, dtype=np.float64) * float(poly.area)
        for vi in poly.vertices:
            k = (int(keys[vi, 0]), int(keys[vi, 1]), int(keys[vi, 2]))
            prev = acc.get(k)
            if prev is None:
                acc[k] = fn.copy()
            else:
                prev += fn

    loop_normals = []
    for loop in mesh.loops:
        vi = loop.vertex_index
        k = (int(keys[vi, 0]), int(keys[vi, 1]), int(keys[vi, 2]))
        n = acc.get(k)
        if n is not None:
            l = float(np.linalg.norm(n))
            if l > 1e-12:
                n = n / l
            else:
                n = np.array([0.0, 0.0, 1.0])
        else:
            n = np.array([0.0, 0.0, 1.0])
        loop_normals.append((float(n[0]), float(n[1]), float(n[2])))

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def calibrate_lion(sku):
    reset_scene()
    src_glb = f"/workspace/models/color/{sku}.glb"
    bpy.ops.import_scene.gltf(filepath=src_glb)
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    apply_uv_safe_smooth_normals(obj)

    # Preserve exact true catalog dimensions from imported mesh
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
    r_orig = np.clip(orm[..., 1], 0.0, 1.0)
    m_orig = np.clip(orm[..., 2], 0.0, 1.0)

    if sku == "D332":
        # Jet-black velvety satin lacquer with full sculpted crevice contrast (never flat!)
        luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
        p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
        norm = np.clip((luma - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
        # Deep obsidian sRGB ~0.008 in deep mane crevices up to ~0.052 on smooth muscle highlights
        val = 0.008 + 0.044 * np.power(norm, 1.20)
        new_rgb = np.stack([val * 0.97, val * 0.985, val * 1.00], axis=-1)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)

        # True velvety satin lacquer roughness: smooth flanks ~0.28..0.33, mane crevices ~0.42..0.46
        r_var = (r_orig - float(r_orig.mean())) * 1.2
        new_rough = np.clip(0.29 + 0.16 * (1.0 - ao) + r_var, 0.26, 0.48)
        new_met = np.full_like(ao, 0.06)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)

        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.20
            bsdf.inputs["Coat Roughness"].default_value = 0.22

        print(f"[D332] Calibrated satin jet-black: mean_rgb={new_rgb.mean(axis=(0,1)).round(4)}, rough={new_rough.mean():.3f}", flush=True)

    elif sku == "D333":
        # Porcelain white with blazing 24K metallic gold nose, eyes, claws, and hind-leg tufts
        r_ch, g_ch, b_ch = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        luma = 0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch
        warm = (r_ch - b_ch) + 0.35 * np.maximum(0.0, g_ch - b_ch)
        # Detect gold pixels cleanly from existing warm albedo regions OR original metallic channel
        gold_from_col = smoothstep(0.065, 0.16, warm) * smoothstep(0.18, 0.45, r_ch)
        gold_from_met = smoothstep(0.22, 0.55, m_orig)
        gold_mask = np.clip(np.maximum(gold_from_col, gold_from_met), 0.0, 1.0)
        gold_pct = 100.0 * float((gold_mask > 0.3).mean())
        print(f"[D333] Detected gold accent pixels: {gold_pct:.2f}% (nose/eyes/claws/tufts)", flush=True)

        # Crisp luminous satin porcelain white with strong mane-crevice shading (never flat/washed)
        w_p5, w_p95 = float(np.percentile(luma[gold_mask < 0.2], 5)), float(np.percentile(luma[gold_mask < 0.2], 95))
        w_norm = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
        w_val = 0.66 + 0.28 * np.power(w_norm, 0.90)
        white_rgb = np.stack([w_val * 0.995, w_val * 0.997, w_val * 1.00], axis=-1)

        # Rich gleaming 24K gold modulated by local shading
        g_shade = 0.78 + 0.28 * np.clip(luma / max(1e-4, float(np.percentile(luma, 80))), 0.0, 1.15)
        gold_rgb = np.stack([0.94 * g_shade, 0.72 * g_shade, 0.22 * g_shade], axis=-1)

        gm3 = gold_mask[..., None]
        new_rgb = np.clip(white_rgb * (1.0 - gm3) + gold_rgb * gm3, 0.0, 1.0)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)

        # Satin porcelain roughness ~0.24..0.36 (mane relief reads crisply), 24K gold mirror-polished ~0.16
        white_rough = np.clip(0.24 + 0.14 * (1.0 - ao), 0.22, 0.42)
        gold_rough = np.full_like(ao, 0.16)
        new_rough = white_rough * (1.0 - gold_mask) + gold_rough * gold_mask
        new_met = 0.00 * (1.0 - gold_mask) + 0.96 * gold_mask
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)

        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.15
            bsdf.inputs["Coat Roughness"].default_value = 0.22

        print(f"[D333] Calibrated porcelain+24K: white_mean={white_rgb.mean():.3f}, gold_pct={gold_pct:.2f}%", flush=True)

    alb_fp = os.path.join(TEX_DIR, f"{sku}_pass5_albedo.png")
    orm_fp = os.path.join(TEX_DIR, f"{sku}_pass5_orm.png")
    save_and_bind(nt.nodes, "albedo", new_alb, alb_fp, colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, orm_fp, colorspace="Non-Color")

    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 5 color lion DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku in ["D332", "D333"]:
        if not only or sku in only:
            calibrate_lion(sku)
