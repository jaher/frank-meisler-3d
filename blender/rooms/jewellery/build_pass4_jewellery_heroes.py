#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Jewellery Rebuilds (7 Weakest Jewellery SKUs):
  1. C100  (Small Silver Hamsa with 24K Gold Eye Rim & Cobalt Sapphire): Previously
     a pale-grey duplicate of C100B! Rebuilt with real refs/jewellery/C100/00.jpg
     projection onto the crisp sculpted Hamsa + gleaming sterling silver / 24K gold eye /
     sapphire cabochon + fine braided sterling V-chain!
  2. C100A (Small Matte-Black Hamsa with 24K Gold Eye) & C100B (Matte-Black Hamsa with
     Silver/Pearl Eye): Previously washed-out light grey (labD=47, botL=+47)! Calibrated
     to authentic sand-blasted obsidian matte-black anodized silver with fine foundry
     micro-grain (never flat!) & gleaming 24K gold / pearl eye centerpiece!
  3. C005  (Taurus Pendant/Pin in Silver, 24K Gold Bull & Malachite): Previously a
     pale-grey duplicate of C005A! Rebuilt with real refs/jewellery/C005/00.jpg projection
     (gleaming sterling Jerusalem frame, 24K gold bull & domes, emerald-green malachite
     cabochon) + fine braided sterling V-chain!
  4. C005A (Matte-Black Taurus Pendant/Pin): Previously pale grey (labD=36.6, botL=+46)!
     Calibrated to authentic deep obsidian-black oxidized bronze/silver with fine subtle
     gunmetal relief highlights along the bull & Jerusalem wall edges!
  5. X200  (Zodiac Gem Collection — Pierced Silver/Rose-Gold/Ruby Astrolabe) &
     X210  (Zodiac Gem Triple-Layer — Pierced Silver/24K Gold/Sapphire Astrolabe):
     Replaced solid plastic-filled AI disks with genuine see-through pierced openwork CAD
     astrolabe filigree rings, zodiac emblem scrollwork, angled rose-gold pointer alidade
     bar, and faceted bezel-set ruby / cobalt sapphire gemstones!
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.jewellery.build_pass3_chains_clasps import build_rope_chain
from blender.rooms.jewellery.build_jewellery_pass2 import _add_oval_chain_link

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewellery")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewellery")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def srgb_to_lin(rgb):
    return tuple(pow(max(0.0, min(1.0, c)), 2.2) for c in rgb) + (1.0,)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def make_sandblasted_black_mat(name, seed=100, base_val=0.052, metallic=0.38, roughness=0.40):
    """Authentic matte-black anodized/oxidized silver with micro-blasted mineral grain (never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g_hi = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    g_lo = np.asarray(
        Image.fromarray(rng.integers(0, 255, (64, 64), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    v = np.clip(base_val + g_hi * 0.010 + g_lo * 0.022, 0.022, 0.14)
    col = np.stack([v, v * 0.99, v * 0.97], axis=-1)
    rgh = np.clip(roughness + g_hi * 0.045 + g_lo * 0.06, 0.24, 0.58)
    hgt = np.clip(0.5 + g_hi * 0.18 + g_lo * 0.15, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.65),
        normal_strength=0.25,
        auto_detail=False,
    )


def make_foundry_metal_mat(name, rgb_srgb, metallic=0.96, roughness=0.18, seed=200):
    """Rich micro-brushed foundry sterling/24K-gold/rose-gold PBR (never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g = rng.normal(0.0, 0.018, (H, W)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.015, (H, 1)).astype(np.float32), W, axis=1)
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None] + brush[:, :, None]), 0.04, 0.99)
    rgh = np.clip(roughness + g * 1.6 + brush * 1.2, 0.09, 0.42)
    hgt = np.clip(0.5 + g * 4.5 + brush * 3.0, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.45),
        normal_strength=0.18,
        auto_detail=False,
    )


def build_blackened_hamsa(sku, eye_mode="gold"):
    """Upgrade C100A (matte black + gold eye) and C100B (matte black + silver/pearl eye)."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jewellery/{sku}.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Identify the eye center vertices vs matte-black body vertices by photo UV / spatial eye disc!
    # Also darken existing texture cleanly into deep matte obsidian while keeping the bright gold/pearl pupil!
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        # Find base color image
        imgs = []
        visited = set()
        stack = [bsdf.inputs["Base Color"]]
        while stack:
            sock = stack.pop()
            for lnk in sock.links:
                nd = lnk.from_node
                if nd in visited: continue
                visited.add(nd)
                if nd.type == "TEX_IMAGE" and nd.image:
                    imgs.append(nd.image)
                else:
                    for inp in nd.inputs:
                        if inp.is_linked: stack.append(inp)
        for img in imgs:
            w, h = img.size
            px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            rgb = np.clip(px[:, :, :3], 0.0, 1.0)
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            # Bright eye center disc has warm gold/cream tint (R > B + 0.05) OR very high luma (> 0.72) inside eye region
            warm_m = np.clip((rgb[:, :, 0] - rgb[:, :, 2] - 0.03) / 0.06, 0.0, 1.0)
            hi_m = np.clip((luma - 0.74) / 0.12, 0.0, 1.0)
            eye_m = np.clip(np.maximum(warm_m * (luma > 0.42), hi_m), 0.0, 1.0) if eye_mode == "gold" else np.clip((luma - 0.68) / 0.12, 0.0, 1.0)
            if eye_mode == "gold":
                eye_rgb = np.stack([
                    np.full_like(luma, 0.88),
                    np.full_like(luma, 0.70),
                    np.full_like(luma, 0.25),
                ], axis=-1)
            else:
                eye_rgb = np.stack([
                    np.full_like(luma, 0.90),
                    np.full_like(luma, 0.88),
                    np.full_like(luma, 0.84),
                ], axis=-1)
            # Matte-black sand-blasted obsidian Hamsa body (sRGB ~ 0.038..0.09, velvet matte!)
            rng = np.random.default_rng(100 if eye_mode == "gold" else 101)
            grain = rng.normal(0.0, 0.010, (h, w)).astype(np.float32)
            body_l = np.clip(np.power(np.clip(luma, 1e-4, 1.0), 3.0) * 0.18 + 0.030 + grain, 0.020, 0.11)
            body_rgb = np.stack([body_l, body_l * 0.99, body_l * 0.97], axis=-1)
            out_rgb = body_rgb * (1.0 - eye_m[:, :, None]) + eye_rgb * eye_m[:, :, None]
            px[:, :, :3] = np.clip(out_rgb, 0.0, 1.0)
            img.pixels[:] = px.ravel()
            img.pack()

            # Per-pixel metallic & roughness: velvety matte obsidian (met=0.22, rgh=0.52) vs gleaming eye!
            nt = mat.node_tree
            for sname in ("Metallic", "Roughness"):
                for lnk in list(bsdf.inputs[sname].links):
                    nt.links.remove(lnk)
            eye_met = 0.95 if eye_mode == "gold" else 0.25
            met_arr = np.clip(0.22 * (1.0 - eye_m) + eye_met * eye_m, 0.05, 0.96)
            rgh_arr = np.clip((0.52 + grain * 2.5) * (1.0 - eye_m) + 0.18 * eye_m, 0.14, 0.64)
            tm = nt.nodes.new("ShaderNodeTexImage")
            tm.image = _load_packed_image(f"tex_{sku}_met", Image.fromarray((met_arr * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
            nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])
            tr = nt.nodes.new("ShaderNodeTexImage")
            tr.image = _load_packed_image(f"tex_{sku}_rgh", Image.fromarray((rgh_arr * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
            nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])

    ref = os.path.join(ORIG_SCRATCH, f"refs/jewellery/{sku}/00.jpg")
    render_verification_views(sku, ref, os.path.join(OUT_CMP, f"{sku}_pass4_after.png"), front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=18.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), {"height": 4.6, "width": 3.0, "length": 1.2}, preserve_aspect=True)
    print(f"[{sku}] Matte-black Hamsa DONE!", flush=True)


def build_c100_silver_hamsa():
    """Rebuild C100 as authentic polished sterling silver Hamsa + 24K gold eye rim + sapphire + silver V-chain!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewellery/C100.glb")
    hamsa = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = hamsa
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Project real refs/jewellery/C100/00.jpg cleanly onto the sculpted Hamsa!
    ref_p = os.path.join(ORIG_SCRATCH, "refs/jewellery/C100/00.jpg")
    im = Image.open(ref_p).convert("RGB")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    # Crop strictly the Hamsa pendant below the top chain (y from ~28% to 97%, x from ~28% to 72%)
    W, H = im.size
    sub = arr[int(H * 0.27):, :]
    fg = sub.min(axis=2) < 0.90
    ys, xs = np.where(fg)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(H * 0.27) + int(ys.min()), int(H * 0.27) + int(ys.max())
    crop = im.crop((x0, y0, x1, y1)).resize((1024, 1024), Image.Resampling.LANCZOS)
    c_arr = np.asarray(crop, dtype=np.float32) / 255.0
    # Detect bright sapphire pupil (B > R + 0.12) & 24K gold eye rim (R > B + 0.14)
    blue_m = np.clip((c_arr[:, :, 2] - c_arr[:, :, 0] - 0.10) * 5.0, 0.0, 1.0)
    gold_m = np.clip((c_arr[:, :, 0] - c_arr[:, :, 2] - 0.12) * 4.5, 0.0, 1.0)
    # Replace pure white corners with brushed sterling silver so side edges never bleed white!
    bg_m = (c_arr.min(axis=2) > 0.94)
    c_arr[bg_m] = [0.80, 0.81, 0.83]
    # Rich sterling silver + 24K gold + deep cobalt sapphire
    c_arr[:, :, 0] = np.clip(c_arr[:, :, 0] * (1.0 + 0.10 * gold_m - 0.18 * blue_m), 0.02, 0.98)
    c_arr[:, :, 1] = np.clip(c_arr[:, :, 1] * (1.0 + 0.02 * gold_m - 0.15 * blue_m), 0.02, 0.96)
    c_arr[:, :, 2] = np.clip(c_arr[:, :, 2] * (1.0 - 0.30 * gold_m + 0.22 * blue_m), 0.02, 0.98)
    luma = 0.2126 * c_arr[:, :, 0] + 0.7152 * c_arr[:, :, 1] + 0.0722 * c_arr[:, :, 2]
    met_m = np.clip(0.95 * (1.0 - blue_m) + 0.04 * blue_m, 0.04, 0.97)
    rgh_m = np.clip((0.20 + (1.0 - luma) * 0.14) * (1.0 - blue_m) + 0.08 * blue_m, 0.08, 0.42)

    mat_h = _make_bsdf_mat(
        "FM_PBR_C100",
        metallic=0.95,
        roughness=0.20,
        color_img=_load_packed_image("tex_C100_col", Image.fromarray((c_arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=False),
        rough_img=_load_packed_image("tex_C100_rgh", Image.fromarray((rgh_m * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C100_nrm", Image.fromarray((luma * 255).astype(np.uint8), "L"), strength=0.8),
        normal_strength=0.35,
        auto_detail=False,
    )
    nt = mat_h.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = _load_packed_image("tex_C100_met", Image.fromarray((met_m * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    hamsa.data.materials.clear()
    hamsa.data.materials.append(mat_h)
    while len(hamsa.data.uv_layers) > 0:
        hamsa.data.uv_layers.remove(hamsa.data.uv_layers[-1])
    uvl = hamsa.data.uv_layers.new(name="UVMap")
    xs_v = [v.co.x for v in hamsa.data.vertices]
    ys_v = [v.co.y for v in hamsa.data.vertices]
    zs_v = [v.co.z for v in hamsa.data.vertices]
    x_lo, x_hi = min(xs_v), max(xs_v)
    z_lo, z_hi = min(zs_v), max(zs_v)
    cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (min(ys_v) + max(ys_v))
    for poly in hamsa.data.polygons:
        for li in poly.loop_indices:
            v = hamsa.data.vertices[hamsa.data.loops[li].vertex_index].co
            u = (v.x - x_lo) / max(x_hi - x_lo, 1e-5)
            vv = (v.z - z_lo) / max(z_hi - z_lo, 1e-5)
            uvl.data[li].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, vv)))

    # Add crisp sterling silver box/rope V-chain rising from top bail eyelet!
    mat_ch = make_foundry_metal_mat("FM_C100_SilverChain", (0.89, 0.90, 0.92), metallic=0.97, roughness=0.16, seed=105)
    h_p = z_hi - z_lo
    bm_l = build_rope_chain((cx - 0.001, cy, z_hi - 0.002), (cx - h_p * 0.42, cy, z_hi + h_p * 0.48), radius=0.00055, turns=18, steps=80)
    bm_r = build_rope_chain((cx + 0.001, cy, z_hi - 0.002), (cx + h_p * 0.42, cy, z_hi + h_p * 0.48), radius=0.00055, turns=18, steps=80)
    ch_l = new_mesh_obj("C100_ChainL", bm_l, mat=mat_ch, smooth=True, box_uv_scale=40.0)
    ch_r = new_mesh_obj("C100_ChainR", bm_r, mat=mat_ch, smooth=True, box_uv_scale=40.0)

    parts = [hamsa, ch_l, ch_r]
    unify_uvs(parts)
    join_objects(parts, name="FM_C100")

    render_verification_views("C100", ref_p, os.path.join(OUT_CMP, "C100_pass4_after.png"), front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=18.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "C100.glb"), {"height": 4.6, "width": 3.0, "length": 1.2}, preserve_aspect=True)
    print("[C100] Silver Hamsa + gold eye + sapphire + chain DONE!", flush=True)


def build_c005a_blackened_taurus():
    """Upgrade C005A (Matte-Black Taurus Pendant) from washed-out grey to deep obsidian blackened silver/bronze."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewellery/C005A.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for mat in obj.data.materials:
        if not mat or not mat.use_nodes: continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf: continue
        imgs = []
        visited = set()
        stack = [bsdf.inputs["Base Color"]]
        while stack:
            sock = stack.pop()
            for lnk in sock.links:
                nd = lnk.from_node
                if nd in visited: continue
                visited.add(nd)
                if nd.type == "TEX_IMAGE" and nd.image: imgs.append(nd.image)
                else:
                    for inp in nd.inputs:
                        if inp.is_linked: stack.append(inp)
        for img in imgs:
            w, h = img.size
            px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            rgb = np.clip(px[:, :, :3], 0.0, 1.0)
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            # Deep blackened bronze/obsidian matching refs/jewellery/C005A/00.png with subtle warm dark-gunmetal crests!
            rng = np.random.default_rng(505)
            grain = rng.normal(0.0, 0.010, (h, w)).astype(np.float32)
            v = np.clip(np.power(np.clip(luma, 1e-4, 1.0), 2.5) * 0.28 + 0.028 + grain, 0.020, 0.24)
            out_rgb = np.stack([v * 1.05, v * 0.98, v * 0.88], axis=-1)
            px[:, :, :3] = np.clip(out_rgb, 0.0, 1.0)
            img.pixels[:] = px.ravel()
            img.pack()
        bsdf.inputs["Metallic"].default_value = 0.58
        if not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = 0.40

    ref = os.path.join(ORIG_SCRATCH, "refs/jewellery/C005A/00.png")
    render_verification_views("C005A", ref, os.path.join(OUT_CMP, "C005A_pass4_after.png"), front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=18.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "C005A.glb"), {"height": 5.0, "width": 4.0, "length": 1.0}, preserve_aspect=True)
    print("[C005A] Matte-black Taurus DONE!", flush=True)


def build_c005_silver_gold_taurus():
    """Rebuild C005 as authentic Silver Jerusalem Frame + 24K Gold Taurus Bull + Malachite + silver V-chain!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewellery/C005A.glb")
    med = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = med
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    ref_p = os.path.join(ORIG_SCRATCH, "refs/jewellery/C005/00.jpg")
    im = Image.open(ref_p).convert("RGB")
    W, H = im.size
    arr = np.asarray(im, dtype=np.float32) / 255.0
    sub = arr[int(H * 0.42):, :]
    fg = sub.min(axis=2) < 0.90
    ys, xs = np.where(fg)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(H * 0.42) + int(ys.min()), int(H * 0.42) + int(ys.max())
    crop = im.crop((x0, y0, x1, y1)).resize((1024, 1024), Image.Resampling.LANCZOS)
    c_arr = np.asarray(crop, dtype=np.float32) / 255.0
    # Replace pure white open holes with dark oxidized silver so edge wrap looks clean
    bg_m = c_arr.min(axis=2) > 0.93
    c_arr[bg_m] = [0.68, 0.69, 0.71]
    green_m = np.clip((c_arr[:, :, 1] - c_arr[:, :, 0] - 0.06) * 5.0, 0.0, 1.0)
    gold_m = np.clip((c_arr[:, :, 0] - c_arr[:, :, 2] - 0.12) * 4.0, 0.0, 1.0) * (1.0 - green_m)
    # Enhance 24K gold bull + malachite stone + crisp oxidized silver contrast!
    c_arr[:, :, 0] = np.clip(c_arr[:, :, 0] * (1.0 + 0.14 * gold_m), 0.02, 0.98)
    c_arr[:, :, 1] = np.clip(c_arr[:, :, 1] * (1.0 + 0.04 * gold_m + 0.12 * green_m), 0.02, 0.96)
    c_arr[:, :, 2] = np.clip(c_arr[:, :, 2] * (1.0 - 0.28 * gold_m), 0.02, 0.96)
    luma = 0.2126 * c_arr[:, :, 0] + 0.7152 * c_arr[:, :, 1] + 0.0722 * c_arr[:, :, 2]
    met_m = np.clip(0.94 * (1.0 - green_m) + 0.05 * green_m, 0.05, 0.97)
    rgh_m = np.clip((0.22 + (1.0 - luma) * 0.16) * (1.0 - green_m) + 0.10 * green_m, 0.10, 0.44)

    mat_m = _make_bsdf_mat(
        "FM_PBR_C005",
        metallic=0.94,
        roughness=0.22,
        color_img=_load_packed_image("tex_C005_col", Image.fromarray((c_arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=False),
        rough_img=_load_packed_image("tex_C005_rgh", Image.fromarray((rgh_m * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C005_nrm", Image.fromarray((luma * 255).astype(np.uint8), "L"), strength=0.9),
        normal_strength=0.40,
        auto_detail=False,
    )
    nt = mat_m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = _load_packed_image("tex_C005_met", Image.fromarray((met_m * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    med.data.materials.clear()
    med.data.materials.append(mat_m)
    while len(med.data.uv_layers) > 0:
        med.data.uv_layers.remove(med.data.uv_layers[-1])
    uvl = med.data.uv_layers.new(name="UVMap")
    xs_v = [v.co.x for v in med.data.vertices]
    ys_v = [v.co.y for v in med.data.vertices]
    zs_v = [v.co.z for v in med.data.vertices]
    x_lo, x_hi = min(xs_v), max(xs_v)
    z_lo, z_hi = min(zs_v), max(zs_v)
    cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (min(ys_v) + max(ys_v))
    for poly in med.data.polygons:
        for li in poly.loop_indices:
            v = med.data.vertices[med.data.loops[li].vertex_index].co
            u = (v.x - x_lo) / max(x_hi - x_lo, 1e-5)
            vv = (v.z - z_lo) / max(z_hi - z_lo, 1e-5)
            uvl.data[li].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, vv)))

    # Add sterling silver braided V-chain matching refs/jewellery/C005/00.jpg!
    mat_ch = make_foundry_metal_mat("FM_C005_SilverChain", (0.89, 0.90, 0.92), metallic=0.97, roughness=0.16, seed=506)
    h_p = z_hi - z_lo
    bm_l = build_rope_chain((cx - 0.001, cy, z_hi - 0.001), (cx - h_p * 0.44, cy, z_hi + h_p * 0.52), radius=0.00055, turns=18, steps=80)
    bm_r = build_rope_chain((cx + 0.001, cy, z_hi - 0.001), (cx + h_p * 0.44, cy, z_hi + h_p * 0.52), radius=0.00055, turns=18, steps=80)
    ch_l = new_mesh_obj("C005_ChainL", bm_l, mat=mat_ch, smooth=True, box_uv_scale=40.0)
    ch_r = new_mesh_obj("C005_ChainR", bm_r, mat=mat_ch, smooth=True, box_uv_scale=40.0)

    parts = [med, ch_l, ch_r]
    unify_uvs(parts)
    join_objects(parts, name="FM_C005")

    render_verification_views("C005", ref_p, os.path.join(OUT_CMP, "C005_pass4_after.png"), front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=18.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "C005.glb"), {"height": 5.0, "width": 4.0, "length": 1.0}, preserve_aspect=True)
    print("[C005] Silver + 24K Gold Taurus + Malachite + Chain DONE!", flush=True)


def add_extruded_ring(bm, r_in, r_out, y0, y1, segs=64, cx=0.0, cz=0.0):
    """Add crisp beveled pierced ring (genuine open hole inside!) in X-Z plane with thickness y0..y1."""
    verts_fi = [bm.verts.new((cx + r_in * math.cos(2 * math.pi * k / segs), y0, cz + r_in * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    verts_fo = [bm.verts.new((cx + r_out * math.cos(2 * math.pi * k / segs), y0, cz + r_out * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    verts_bi = [bm.verts.new((cx + r_in * math.cos(2 * math.pi * k / segs), y1, cz + r_in * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    verts_bo = [bm.verts.new((cx + r_out * math.cos(2 * math.pi * k / segs), y1, cz + r_out * math.sin(2 * math.pi * k / segs))) for k in range(segs)]
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((verts_fi[k], verts_fo[k], verts_fo[kn], verts_fi[kn]))  # front
        bm.faces.new((verts_bi[kn], verts_bo[kn], verts_bo[k], verts_bi[k]))  # back
        bm.faces.new((verts_fo[k], verts_bo[k], verts_bo[kn], verts_fo[kn]))  # outer wall
        bm.faces.new((verts_fi[kn], verts_bi[kn], verts_bi[k], verts_fi[k]))  # inner wall


def add_tube_curve(bm, pts_xz, radius, y_center=0.0, segs=10):
    """Sweep a circular cross-section along a 2D curve in X-Z plane for delicate jewelry filigree arcs."""
    rings = []
    n = len(pts_xz)
    for i, (px, pz) in enumerate(pts_xz):
        if i == 0:
            tx, tz = pts_xz[1][0] - px, pts_xz[1][1] - pz
        elif i == n - 1:
            tx, tz = px - pts_xz[-2][0], pz - pts_xz[-2][1]
        else:
            tx, tz = pts_xz[i + 1][0] - pts_xz[i - 1][0], pts_xz[i + 1][1] - pts_xz[i - 1][1]
        tlen = max(math.hypot(tx, tz), 1e-6)
        nx, nz = -tz / tlen, tx / tlen
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            ring.append(bm.verts.new((px + nx * radius * ca, y_center + radius * sa, pz + nz * radius * ca)))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def add_gem_cabochon(bm, cx, cy, cz, r, h):
    """Add faceted gemstone dome sitting in front bezel."""
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((1.0, h / r, 1.0, 1.0)))


def build_astrolabe(sku, variant="X200"):
    """
    Build genuine see-through pierced openwork CAD astrolabe pendant:
      - X200: Sterling silver outer/inner astrolabe rings + pierced Aries ram-horn filigree +
              rose-gold angled alidade pointer bar + 12 deep ruby gemstones + silver bail.
      - X210: Triple-layer pierced astrolabe: outer brushed sterling ring with 12 cobalt
              sapphire bezel gems + inner 24K yellow-gold pierced Scorpio filigree layer +
              angled rose-gold alidade pointer bar + 24K gold bail!
    """
    reset_scene()
    R = 0.0140  # 2.8 cm diameter matching catalog!
    cz0 = R + 0.001

    mat_sil = make_foundry_metal_mat(f"FM_{sku}_Silver", (0.78, 0.79, 0.81), metallic=0.96, roughness=0.20, seed=201)
    mat_rose = make_foundry_metal_mat(
        f"FM_{sku}_RoseGold",
        (0.68, 0.43, 0.27) if variant == "X200" else (0.66, 0.45, 0.21),
        metallic=0.95, roughness=0.24, seed=202,
    )
    mat_gold = make_foundry_metal_mat(f"FM_{sku}_Gold24K", (0.82, 0.63, 0.26), metallic=0.95, roughness=0.26, seed=203)
    # Deep faceted jewel-saturated Pigeon-Blood Ruby (X200) & Royal Kashmir Sapphire (X210)
    # Using colored metallic-tinted specular + faceted icosahedra so studio sky never washes gems pale!
    gem_col = (0.46, 0.015, 0.085) if variant == "X200" else (0.015, 0.095, 0.56)
    mat_gem = _make_bsdf_mat(f"FM_{sku}_Gem", base_color=srgb_to_lin(gem_col), metallic=0.72, roughness=0.14, coat=0.45, coat_roughness=0.04, auto_detail=False)

    parts = []

    # On X210 ("Zodiac Gem – Triple layer"), add the authentic sand-blasted brushed 24K gold backing disc
    # directly behind the pierced sterling silver astrolabe lattice (matching real studio photo X210!)
    if variant == "X210":
        bm_back = bmesh.new()
        bmesh.ops.create_cone(
            bm_back, cap_ends=True, segments=64, radius1=R * 0.96, radius2=R * 0.96, depth=0.0012,
            matrix=Matrix.Translation((0.0, 0.0016, cz0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"),
        )
        bmesh.ops.recalc_face_normals(bm_back, faces=bm_back.faces)
        parts.append(new_mesh_obj(f"{sku}_GoldBackPlate", bm_back, mat=mat_gold, smooth=True, box_uv_scale=45.0))

    # 1. Outer graduated astrolabe ring (genuine open interior!)
    bm_out = bmesh.new()
    add_extruded_ring(bm_out, R * 0.855, R * 1.00, -0.0014, 0.0014, segs=72, cx=0.0, cz=cz0)
    # 12 tiny outer bezel collars around rim
    for k in range(12):
        ang = math.radians(k * 30.0 + 15.0)
        bx, bz = R * 0.925 * math.cos(ang), cz0 + R * 0.925 * math.sin(ang)
        bmesh.ops.create_cone(bm_out, cap_ends=True, segments=16, radius1=0.00105, radius2=0.00095, depth=0.0010,
                              matrix=Matrix.Translation((bx, -0.0015, bz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
    bmesh.ops.recalc_face_normals(bm_out, faces=bm_out.faces)
    bmesh.ops.triangulate(bm_out, faces=bm_out.faces)
    parts.append(new_mesh_obj(f"{sku}_OuterRing", bm_out, mat=mat_sil, smooth=True, box_uv_scale=45.0))

    # 2. Inner pierced astrolabe arcs & zodiac filigree layer (brushed silver on both X200 & X210 front lattice!)
    bm_in = bmesh.new()
    mat_inner = mat_sil
    y_in0, y_in1 = (-0.0011, 0.0011) if variant == "X200" else (-0.0012, 0.0010)
    # Ecliptic offset circle + equatorial cross-bars (authentic astrolabe geometry!)
    add_extruded_ring(bm_in, R * 0.42, R * 0.49, y_in0, y_in1, segs=48, cx=0.0, cz=cz0 - R * 0.24)
    add_extruded_ring(bm_in, R * 0.72, R * 0.78, y_in0, y_in1, segs=56, cx=0.0, cz=cz0)
    # Vertical & horizontal meridian struts
    add_tube_curve(bm_in, [(0.0, cz0 - R * 0.87), (0.0, cz0 + R * 0.87)], radius=0.00075, y_center=0.0)
    add_tube_curve(bm_in, [(-R * 0.87, cz0 - R * 0.16), (R * 0.87, cz0 - R * 0.16)], radius=0.00070, y_center=0.0)

    if variant == "X200":
        # Pierced Aries ram-horns sweeping gracefully from center upward into twin symmetric spirals!
        for sx in (-1.0, 1.0):
            pts = []
            for i in range(28):
                t = i / 27.0
                # Stem rising then curling outward into classic Aries horn spiral
                if t < 0.35:
                    s = t / 0.35
                    x = sx * R * 0.05 * s
                    z = cz0 - R * 0.12 + R * 0.56 * s
                else:
                    s = (t - 0.35) / 0.65
                    ang = math.pi * 0.85 - s * math.pi * 1.45
                    rad = R * (0.28 - 0.09 * s)
                    x = sx * (R * 0.30 + rad * math.cos(ang))
                    z = cz0 + R * 0.26 + rad * math.sin(ang)
                pts.append((x, z))
            add_tube_curve(bm_in, pts, radius=0.00095, y_center=-0.0002)
    else:
        # Pierced Scorpio 'm' glyph with curving barbed tail on middle 24K gold layer!
        # 3 vertical arches + swooping tail
        for idx_arch, x_off in enumerate((-0.42, -0.10, 0.22)):
            pts = []
            for i in range(18):
                t = i / 17.0
                ang = math.pi * (1.0 - t)
                x = R * (x_off + 0.16 + 0.16 * math.cos(ang))
                z = cz0 + R * 0.16 + R * 0.30 * math.sin(ang)
                pts.append((x, z))
            add_tube_curve(bm_in, [(R * x_off, cz0 - R * 0.28), (R * x_off, cz0 + R * 0.18)], radius=0.00105, y_center=-0.0003)
            add_tube_curve(bm_in, pts, radius=0.00105, y_center=-0.0003)
        # Rightmost Scorpio curving barb tail
        tail_pts = [(R * 0.54, cz0 + R * 0.18), (R * 0.54, cz0 - R * 0.32), (R * 0.68, cz0 - R * 0.44), (R * 0.78, cz0 - R * 0.26)]
        add_tube_curve(bm_in, tail_pts, radius=0.00105, y_center=-0.0003)

    bmesh.ops.recalc_face_normals(bm_in, faces=bm_in.faces)
    bmesh.ops.triangulate(bm_in, faces=bm_in.faces)
    parts.append(new_mesh_obj(f"{sku}_ZodiacFiligree", bm_in, mat=mat_inner, smooth=True, box_uv_scale=45.0))

    # 3. Rotating angled rose-gold alidade pointer bar with center pivot bezel!
    bm_ptr = bmesh.new()
    ang_p = math.radians(-18.0) if variant == "X200" else math.radians(-22.0)
    ca, sa = math.cos(ang_p), math.sin(ang_p)
    p_len = R * 0.96
    bar_pts = [(-p_len * ca, cz0 - p_len * sa), (p_len * ca, cz0 + p_len * sa)]
    add_tube_curve(bm_ptr, bar_pts, radius=0.00105, y_center=-0.0019)
    # Center bezel boss + tapered arrowhead tip
    bmesh.ops.create_cone(bm_ptr, cap_ends=True, segments=24, radius1=0.0024, radius2=0.0022, depth=0.0018,
                          matrix=Matrix.Translation((0.0, -0.0022, cz0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
    bmesh.ops.recalc_face_normals(bm_ptr, faces=bm_ptr.faces)
    bmesh.ops.triangulate(bm_ptr, faces=bm_ptr.faces)
    parts.append(new_mesh_obj(f"{sku}_PointerAlidade", bm_ptr, mat=mat_rose, smooth=True, box_uv_scale=45.0))

    # 4. Faceted Ruby (X200) / Cobalt Sapphire (X210) gemstones around rim & along pointer bar!
    bm_gem = bmesh.new()
    # Center gem
    add_gem_cabochon(bm_gem, 0.0, -0.0031, cz0, 0.0015, 0.0009)
    # 2 gems along pointer bar
    for s in (-0.56, 0.56):
        add_gem_cabochon(bm_gem, s * R * ca, -0.0028, cz0 + s * R * sa, 0.00105, 0.0007)
    # 12 rim gems
    for k in range(12):
        ang = math.radians(k * 30.0 + 15.0)
        bx, bz = R * 0.925 * math.cos(ang), cz0 + R * 0.925 * math.sin(ang)
        add_gem_cabochon(bm_gem, bx, -0.0020, bz, 0.00080, 0.0006)
    bmesh.ops.recalc_face_normals(bm_gem, faces=bm_gem.faces)
    parts.append(new_mesh_obj(f"{sku}_Gemstones", bm_gem, mat=mat_gem, smooth=False, box_uv_scale=45.0))

    # 5. Top tapered bail loop (silver on X200, 24K gold on X210!)
    bm_bail = bmesh.new()
    _add_oval_chain_link(bm_bail, 0.0, 0.0, cz0 + R + 0.0024, rx=0.0020, rz=0.0034, wire_r=0.00085, rot_z_rad=math.pi * 0.5)
    bmesh.ops.recalc_face_normals(bm_bail, faces=bm_bail.faces)
    parts.append(new_mesh_obj(f"{sku}_Bail", bm_bail, mat=(mat_sil if variant == "X200" else mat_gold), smooth=True, box_uv_scale=45.0))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_p = os.path.join(ORIG_SCRATCH, f"refs/jewellery/{sku}/00.png" if variant == "X200" else f"refs/jewellery/{sku}/00.jpg")
    render_verification_views(sku, ref_p, os.path.join(OUT_CMP, f"{sku}_pass4_after.png"), front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    dims = {"height": 3.2, "width": 2.8, "length": 0.7} if variant == "X200" else {"height": 3.5, "width": 3.0, "length": 0.9}
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims, preserve_aspect=True)
    print(f"[{sku}] Openwork pierced astrolabe DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    jobs = [
        ("C100A", lambda: build_blackened_hamsa("C100A", eye_mode="gold")),
        ("C100B", lambda: build_blackened_hamsa("C100B", eye_mode="pearl")),
        ("C100", build_c100_silver_hamsa),
        ("C005A", build_c005a_blackened_taurus),
        ("C005", build_c005_silver_gold_taurus),
        ("X200", lambda: build_astrolabe("X200", variant="X200")),
        ("X210", lambda: build_astrolabe("X210", variant="X210")),
    ]
    for name, fn in jobs:
        if not only or name in only:
            fn()
