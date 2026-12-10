#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuild of mezuzahs/F080 (Jerusalem Arched Mezuzah on Warm Jerusalem Marble Stand).

Previously F080.glb was accidentally an identical copy of all-silver F080-S.glb, missing
both the warm veined cream/rose Jerusalem marble rectangular backplate and the 24K gold
arch/column accents shown in F080-enhanced_photo.png.

This script:
1. Imports the crisp sculpted filigree mezuzah case from F080-S.glb and re-projects its
   front UV cleanly onto F080-enhanced_photo.png (capturing authentic 24K gilded columns,
   arches, Hebrew 'ש' Shin, sapphire blue gems, and oxidized silver filigree recesses).
2. Builds a precision beveled warm Jerusalem marble rectangular stand (photo-sampled from
   the border of F080-enhanced_photo.png, with rich veined micro-roughness & normal detail).
3. Exports F080.glb at exact true scale + F080-height.webp (from NB3 F080-height.png) and
   renders a BEFORE/AFTER Cycles verification sheet.
"""
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageFilter

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, make_beveled_box, reset_scene
from blender.lib.studio import render_verification_views

NB3_DIR = "/workspace/meisler-nanobanana/all"
REF_IMG = os.path.join(NB3_DIR, "F080-enhanced_photo.png")
HEIGHT_IMG = os.path.join(NB3_DIR, "F080-height.png")
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/mezuzahs")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/mezuzahs")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def build_marble_backplate_mat(photo_im):
    """Sample real warm veined Jerusalem marble from F080-enhanced_photo.png margins & build rich PBR."""
    W, H = photo_im.size
    arr = np.asarray(photo_im, dtype=np.float32) / 255.0
    # Find marble bounding box (non-white pixels)
    non_w = (arr.min(axis=2) < 0.92)
    ys, xs = np.where(non_w)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    mw, mh = x1 - x0, y1 - y0
    # Sample strictly interior veined stone pixels (zero white background edge!)
    l_crop = photo_im.crop((x0 + max(8, int(mw * 0.03)), y0 + int(mh * 0.16), x0 + max(18, int(mw * 0.11)), y1 - int(mh * 0.16)))
    r_crop = photo_im.crop((x1 - max(18, int(mw * 0.11)), y0 + int(mh * 0.16), x1 - max(8, int(mw * 0.03)), y1 - int(mh * 0.16)))
    l_arr = np.asarray(l_crop, dtype=np.float32) / 255.0
    r_arr = np.asarray(r_crop, dtype=np.float32) / 255.0
    mean_col = 0.5 * (l_arr.mean(axis=(0, 1)) + r_arr.mean(axis=(0, 1)))  # authentic warm rose-cream stone!

    # Synthesize seamless 512x512 multi-scale veined Jerusalem stone calibrated directly to photo palette
    rng = np.random.default_rng(80)
    H, W = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Periodic multi-octave marble veins (zero UV seams in X or Y!)
    u = xx / W * 2.0 * np.pi
    v = yy / H * 2.0 * np.pi
    warp = (
        0.55 * np.sin(u * 2.0 + v * 1.0 + 0.7)
        + 0.35 * np.cos(u * 3.0 - v * 2.0 + 1.4)
        + 0.22 * np.sin(u * 5.0 + v * 3.0 + 2.1)
    )
    veins = np.sin(u * 1.0 + v * 2.0 + warp * 2.2) * 0.5 + 0.5
    fine_v = np.power(np.abs(np.sin(u * 4.0 - v * 3.0 + warp * 3.4)), 0.35)
    # Periodic tileable mineral grain
    g_lo = np.asarray(
        Image.fromarray(rng.integers(0, 255, (64, 64), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0
    g_hi = rng.normal(0.0, 0.015, (H, W)).astype(np.float32)

    # Blend warm cream body with darker terracotta/rose mineral veins matching photo exactly
    vein_dark = mean_col * np.array([0.82, 0.68, 0.56], dtype=np.float32)
    vein_lite = np.clip(mean_col * np.array([1.10, 1.08, 1.04], dtype=np.float32), 0.0, 0.96)
    t_vein = np.clip(veins * 0.52 + (1.0 - fine_v) * 0.28 + (g_lo - 0.5) * 0.35, 0.0, 1.0)
    mix = vein_lite[None, None, :] * (1.0 - t_vein[:, :, None]) + vein_dark[None, None, :] * t_vein[:, :, None]
    mix = np.clip(mix + g_hi[:, :, None], 0.08, 0.96)
    luma = 0.2126 * mix[:, :, 0] + 0.7152 * mix[:, :, 1] + 0.0722 * mix[:, :, 2]

    c_im = Image.fromarray((mix * 255).astype(np.uint8), "RGB")
    r_arr = np.clip(0.24 + (0.72 - luma) * 0.22 + rng.normal(0, 0.015, (512, 512)), 0.14, 0.42)
    r_im = Image.fromarray((r_arr * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(0.5 + (luma - luma.mean()) * 1.4, 0, 1) * 255).astype(np.uint8), "L")

    return _make_bsdf_mat(
        "FM_F080_JerusalemMarble",
        metallic=0.0,
        roughness=0.22,
        coat=0.35,
        coat_roughness=0.10,
        color_img=_load_packed_image("tex_F080_marble_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_F080_marble_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_F080_marble_nrm", h_im, strength=0.45),
        normal_strength=0.22,
        auto_detail=False,
    )


def build_f080():
    reset_scene()
    photo = Image.open(REF_IMG).convert("RGB")
    W, H = photo.size
    arr = np.asarray(photo, dtype=np.float32) / 255.0
    non_w = arr.min(axis=2) < 0.92
    ys, xs = np.where(non_w)
    px0, px1 = int(xs.min()), int(xs.max())
    py0, py1 = int(ys.min()), int(ys.max())
    pw, ph = px1 - px0, py1 - py0

    # Import crisp sculpted mezuzah filigree mesh from F080-S.glb
    bpy.ops.import_scene.gltf(filepath="/workspace/models/mezuzahs/F080-S.glb")
    mez = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = mez
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Measure current mezuzah dimensions
    bm = bmesh.new()
    bm.from_mesh(mez.data)
    xs_m = [v.co.x for v in bm.verts]
    ys_m = [v.co.y for v in bm.verts]
    zs_m = [v.co.z for v in bm.verts]
    mw_cur = max(xs_m) - min(xs_m)
    md_cur = max(ys_m) - min(ys_m)
    mh_cur = max(zs_m) - min(zs_m)
    cx_m = 0.5 * (min(xs_m) + max(xs_m))
    cy_m = 0.5 * (min(ys_m) + max(ys_m))
    zmin_m = min(zs_m)

    # Catalog dimensions of F080 (with marble stand): H=16.0 cm, W=7.0 cm, L=4.5 cm (aspect ~0.41)
    # Photo marble proportions: W/H = pw/ph (~0.405), mezuzah inside marble spans ~78% width, ~80% height
    slab_h = 0.160
    slab_w = slab_h * (pw / ph)
    slab_t = 0.016

    # Scale & position sculpted mezuzah cleanly centered on front face of marble slab
    target_mh = slab_h * 0.785
    target_mw = slab_w * 0.760
    sx = target_mw / max(mw_cur, 1e-5)
    sz = target_mh / max(mh_cur, 1e-5)
    sy = 0.5 * (sx + sz)
    z_off = slab_h * 0.075  # sits cleanly near bottom of marble slab just like photo!
    y_front_slab = -slab_t * 0.5

    for v in bm.verts:
        nx = (v.co.x - cx_m) * sx
        ny = (v.co.y - cy_m) * sy
        nz = (v.co.z - zmin_m) * sz + z_off
        v.co = Vector((nx, ny, nz))

    # Seat back of mezuzah flush against marble front face (y = y_front_slab + 0.002 embed)
    ymax_new = max(v.co.y for v in bm.verts)
    dy_seat = (y_front_slab + 0.0022) - ymax_new
    for v in bm.verts:
        v.co.y += dy_seat

    bm.to_mesh(mez.data)
    bm.free()
    mez.data.update()

    # Crop exact mezuzah region from F080-enhanced_photo.png and re-project front UVs
    # Photo coordinates of mezuzah inside the marble slab:
    # Horizontal: 12%..88% of slab width; Vertical: 13.5%..93% from top of slab!
    mx0 = px0 + int(pw * 0.12)
    mx1 = px0 + int(pw * 0.88)
    my0 = py0 + int(ph * 0.135)
    my1 = py0 + int(ph * 0.930)
    mez_crop = photo.crop((mx0, my0, mx1, my1)).resize((1024, 1536), Image.Resampling.LANCZOS)

    # Calibrate metal PBR texture from mez_crop: rich gold/silver contrast & crisp sapphire blues
    mc = np.asarray(mez_crop, dtype=np.float32) / 255.0
    luma = 0.2126 * mc[:, :, 0] + 0.7152 * mc[:, :, 1] + 0.0722 * mc[:, :, 2]
    # Deepen oxidized filigree crevices while keeping gilded columns vibrant
    gamma_sc = np.power(np.clip(luma, 1e-4, 1.0), 0.22)
    mc_cal = np.clip(mc * gamma_sc[:, :, None], 0.0, 1.0)
    # Boost gold warmth where R > B + 0.08
    gold_m = np.clip((mc_cal[:, :, 0] - mc_cal[:, :, 2] - 0.05) * 4.5, 0.0, 1.0)
    mc_cal[:, :, 0] = np.clip(mc_cal[:, :, 0] * (1.0 + 0.16 * gold_m), 0.0, 1.0)
    mc_cal[:, :, 1] = np.clip(mc_cal[:, :, 1] * (1.0 + 0.06 * gold_m), 0.0, 1.0)
    mc_cal[:, :, 2] = np.clip(mc_cal[:, :, 2] * (1.0 - 0.22 * gold_m), 0.0, 1.0)

    rgh_m = np.clip(0.32 - luma * 0.14 - gold_m * 0.05, 0.14, 0.48)
    met_m = np.clip(0.88 + gold_m * 0.09 - (luma < 0.18) * 0.20, 0.55, 0.97)
    # Keep blue sapphire cabochons glossy dielectric (B > R + 0.12)
    blue_m = np.clip((mc_cal[:, :, 2] - mc_cal[:, :, 0] - 0.08) * 6.0, 0.0, 1.0)
    met_m = met_m * (1.0 - 0.92 * blue_m)
    rgh_m = rgh_m * (1.0 - 0.65 * blue_m) + 0.08 * blue_m

    c_im = Image.fromarray((mc_cal * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh_m * 255).astype(np.uint8), "L")
    m_im = Image.fromarray((met_m * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8), "L")

    mat_mez = _make_bsdf_mat(
        "FM_PBR_F080",
        metallic=0.90,
        roughness=0.24,
        color_img=_load_packed_image("tex_F080_mez_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_F080_mez_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_F080_mez_nrm", h_im, strength=1.1),
        normal_strength=0.45,
        auto_detail=False,
    )
    # Wire per-pixel metallic map (dielectric sapphire gems vs metallic gold/silver filigree)
    nt = mat_mez.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = _load_packed_image("tex_F080_mez_met", m_im, "Non-Color", use_jpeg=True)
    nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])
    mez.data.materials.clear()
    mez.data.materials.append(mat_mez)

    # Clean planar front UV projection on mezuzah matching mez_crop exactly
    while len(mez.data.uv_layers) > 0:
        mez.data.uv_layers.remove(mez.data.uv_layers[-1])
    uvl = mez.data.uv_layers.new(name="UVMap")
    xs_n = [v.co.x for v in mez.data.vertices]
    zs_n = [v.co.z for v in mez.data.vertices]
    x_lo, x_hi = min(xs_n), max(xs_n)
    z_lo, z_hi = min(zs_n), max(zs_n)
    for poly in mez.data.polygons:
        for li in poly.loop_indices:
            v = mez.data.vertices[mez.data.loops[li].vertex_index].co
            u = (v.x - x_lo) / max(x_hi - x_lo, 1e-5)
            vv = (v.z - z_lo) / max(z_hi - z_lo, 1e-5)
            uvl.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, vv)))

    # Build beveled warm Jerusalem marble display slab + subtle bottom L-foot stand (like F050/F045!)
    mat_marble = build_marble_backplate_mat(photo)
    slab = make_beveled_box(
        "F080_MarbleSlab",
        (slab_w, slab_t, slab_h),
        (0.0, 0.0, slab_h * 0.5),
        bevel=0.0014,
        mat=mat_marble,
    )
    # Subtle recessed rear marble stabilizer foot so it stands securely on gallery plinths
    foot_d = 0.028
    foot_h = 0.011
    foot = make_beveled_box(
        "F080_MarbleFoot",
        (slab_w * 0.96, foot_d, foot_h),
        (0.0, slab_t * 0.5 + foot_d * 0.5 - 0.002, foot_h * 0.5),
        bevel=0.0012,
        mat=mat_marble,
    )

    parts = [mez, slab, foot]
    unify_uvs(parts)
    join_objects(parts, name="FM_F080")

    # Export heightmap webp cropped to mezuzah region matching UV layout
    if os.path.exists(HEIGHT_IMG):
        him = Image.open(HEIGHT_IMG).convert("L")
        hw, hh = him.size
        # Scale crop coords from photo to heightmap
        hx0, hx1 = int(mx0 * hw / W), int(mx1 * hw / W)
        hy0, hy1 = int(my0 * hh / H), int(my1 * hh / H)
        him.crop((hx0, hy0, hx1, hy1)).resize((512, 768), Image.Resampling.LANCZOS).save(
            os.path.join(OUT_STG, "F080-height.webp"), "WEBP", quality=90
        )

    render_verification_views(
        "F080",
        REF_IMG,
        os.path.join(OUT_CMP, "F080_hybrid_after.png"),
        front_az_deg=0.0,
        front_elev_deg=6.0,
        alt_az_deg=34.0,
        alt_elev_deg=16.0,
        samples=32,
        res=512,
        dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "F080.glb"),
        {"height": 16.0, "width": 6.6, "length": 4.2},
        preserve_aspect=True,
    )
    print("F080 Jerusalem marble hybrid built!")


if __name__ == "__main__":
    build_f080()
