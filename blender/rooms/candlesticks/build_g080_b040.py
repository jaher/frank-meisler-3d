#!/usr/bin/env python3
"""
Pass 3 Precision CAD + Hybrid Builds for Candlesticks:
  1. G080 (Menorah Insert for Candlesticks): Full precision CAD metalwork + NB3 carved
     Hebrew "חג שמח" filigree plaque + 9 lathe-turned 24K brass bobeche cups + 3 hand-blown
     honey-amber glass oil cups + brass candlestick socket on photo-sampled Jerusalem marble.
  2. B040 (Large Lions Hanukkah Menorah): Preserves sculpted Lions of Judah & Hebrew plaque
     (FM_PBR_B040 + POM) while replacing the vanishing paper-thin hairline candles with
     9 crisp matte-ivory tapered beeswax candles + blackened cotton wicks.
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageFilter

from blender.lib.materials import (
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
NB3_G080 = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all/work/candlesticks/G080/nb3"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/candlesticks")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks")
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


def revolve_profile(bm, profile_rz, cx, cy, z0, segs=32, uv_l=None):
    rings = []
    v_vals = []
    z_min = min(p[1] for p in profile_rz)
    z_max = max(p[1] for p in profile_rz)
    z_span = max(z_max - z_min, 1e-6)
    for r, z in profile_rz:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + z))])
        else:
            ring = []
            for s in range(segs):
                th = 2.0 * math.pi * (s / float(segs))
                ring.append(bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z0 + z)))
            rings.append(ring)
        v_vals.append((z - z_min) / z_span)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = v_vals[i], v_vals[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            c = r0[0]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((c, r1[sn], r1[s]))
                if uv_l:
                    u0, u1 = s / float(segs), (s + 1) / float(segs)
                    for lp, uv in zip(f.loops, [((u0 + u1) * 0.5, v0), (u1, v1), (u0, v1)]):
                        lp[uv_l].uv = uv
        elif len(r0) == segs and len(r1) == 1:
            c = r1[0]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], c))
                if uv_l:
                    u0, u1 = s / float(segs), (s + 1) / float(segs)
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), ((u0 + u1) * 0.5, v1)]):
                        lp[uv_l].uv = uv
        elif len(r0) == segs and len(r1) == segs:
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                if uv_l:
                    u0, u1 = s / float(segs), (s + 1) / float(segs)
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[uv_l].uv = uv


def make_g080_marble_mat():
    """Photo-sampled warm taupe/beige veined Jerusalem marble from G080/00.png (mirror-tiled)."""
    im = Image.open(os.path.join(ORIG_SCRATCH, "refs/candlesticks/G080/00.png")).convert("RGB")
    W, H = im.size
    # Clean interior of the Jerusalem marble block at bottom of G080/00.png
    crop = im.crop((int(W * 0.35), int(H * 0.675), int(W * 0.64), int(H * 0.725)))
    a = np.asarray(crop)
    # 2x2 seamless mirror-tile
    row = np.concatenate([a, a[:, ::-1, :]], axis=1)
    tile = np.concatenate([row, row[::-1, :, :]], axis=0)
    tile_im = Image.fromarray(tile, "RGB").resize((512, 512), Image.LANCZOS)
    gray = tile_im.convert("L")
    g = np.asarray(gray, dtype=np.float32) / 255.0
    rgh_im = Image.fromarray((np.clip(0.24 + (1.0 - g) * 0.14, 0.18, 0.38) * 255).astype(np.uint8), "L")
    c_img = _load_packed_image("tex_g080_marble_col", tile_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_g080_marble_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image("tex_g080_marble_nrm", gray, strength=0.65)
    return _make_bsdf_mat(
        "FM_G080_JerusalemMarble",
        metallic=0.02,
        roughness=0.25,
        coat=0.35,
        coat_roughness=0.14,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.24,
        auto_detail=False,
    )


def make_amber_glass_mat():
    H, W = 256, 256
    v = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    rng = np.random.default_rng(808)
    rip = np.zeros((H, W), dtype=np.float32)
    for k in range(1, 5):
        for m in range(1, 4):
            rip += float(rng.uniform(-1, 1)) / (k * m) * np.sin(2 * math.pi * k * u + rng.uniform(0, 6.28)) * np.sin(math.pi * m * v)
    rip = rip / (np.std(rip) + 1e-6) * 0.35
    deep = np.exp(-((v - 0.25) / 0.30) ** 2)
    r = np.clip(0.88 - 0.12 * deep + 0.04 * rip, 0.58, 0.96)
    g = np.clip(0.65 - 0.16 * deep + 0.03 * rip, 0.36, 0.80)
    b = np.clip(0.18 - 0.07 * deep + 0.02 * rip, 0.06, 0.32)
    alb_im = Image.fromarray((np.stack([r, g, b], axis=-1) * 255).astype(np.uint8), "RGB")
    rgh_im = Image.fromarray((np.clip(0.08 + 0.04 * (1.0 - deep), 0.05, 0.14) * 255).astype(np.uint8), "L")
    c_img = _load_packed_image("tex_g080_amber_col", alb_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_g080_amber_rgh", rgh_im, "Non-Color", use_jpeg=True)
    mat = _make_bsdf_mat(
        "FM_G080_AmberGlass",
        metallic=0.14,
        roughness=0.08,
        coat=1.0,
        coat_roughness=0.04,
        color_img=c_img,
        rough_img=r_img,
        auto_detail=False,
    )
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["IOR"].default_value = 1.52
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.68
    return mat


def make_g080_plaque_mat():
    """Crop carved Hebrew 'חג שמח' filigree plaque from G080 photo + NB3 maps & export G080-height.webp."""
    src_p = os.path.join(NB3_G080, "enhanced_photo.png")
    if not os.path.exists(src_p):
        src_p = os.path.join(ORIG_SCRATCH, "refs/candlesticks/G080/00.png")
    im = Image.open(src_p).convert("RGB")
    W, H = im.size
    # Exact crop around Hebrew "חג שמח" filigree plaque (center horizontal band y=0.395..0.460, x=0.22..0.78)
    box = (int(W * 0.20), int(H * 0.395), int(W * 0.78), int(H * 0.458))
    plq = im.crop(box).resize((1024, 256), Image.LANCZOS)
    gray = plq.convert("L")
    g = np.asarray(gray, dtype=np.float32) / 255.0

    # Companion heightmap for POM (bright gold Hebrew letters & filigree raised, oxidized crevices recessed)
    h_p = os.path.join(NB3_G080, "height.png")
    if os.path.exists(h_p):
        him = Image.open(h_p).convert("L").crop(box).resize((512, 256), Image.LANCZOS)
        # Blend NB3 height with crisp letter contrast
        ha = np.asarray(him, dtype=np.float32) / 255.0
        ga = np.asarray(gray.resize((512, 256), Image.LANCZOS), dtype=np.float32) / 255.0
        hm = np.clip(0.55 * ha + 0.45 * ga, 0.0, 1.0)
    else:
        hm = np.clip(g, 0.0, 1.0)
    hm_im = Image.fromarray((hm * 255).astype(np.uint8), "L").resize((512, 512), Image.LANCZOS)
    hm_im.save(os.path.join(OUT_STG, "G080-height.webp"), "WEBP", quality=92, method=6)

    rgh_im = Image.fromarray((np.clip(0.54 - g * 0.34, 0.16, 0.62) * 255).astype(np.uint8), "L")
    c_img = _load_packed_image("tex_g080_plq_col", plq, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_g080_plq_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image("tex_g080_plq_nrm", gray.resize((512, 128), Image.LANCZOS), strength=3.6)
    return _make_bsdf_mat(
        "FM_PBR_G080_Plaque",
        metallic=0.86,
        roughness=0.28,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=1.15,
        auto_detail=False,
    )


def build_g080():
    reset_scene()
    mat_marble = make_g080_marble_mat()
    mat_silver = _make_bsdf_mat(
        "FM_G080_BrushedSilver",
        base_color=srgb_to_lin((0.83, 0.84, 0.86)),
        metallic=0.94,
        roughness=0.23,
        auto_detail=True,
    )
    mat_gold = _make_bsdf_mat(
        "FM_G080_BrassGold",
        base_color=srgb_to_lin((0.87, 0.69, 0.28)),
        metallic=0.96,
        roughness=0.19,
        auto_detail=True,
    )
    mat_amber = make_amber_glass_mat()
    mat_plq = make_g080_plaque_mat()

    parts = []
    # 1. Warm Jerusalem marble base block: 8.6 x 4.4 x 2.1 cm
    parts.append(make_beveled_box("G080_MarbleBase", (0.086, 0.044, 0.021), (0.0, 0.0, 0.0105), bevel=0.0012, mat=mat_marble, uv_scale=12.0))

    # 2. Turned brass candlestick socket sitting on marble base (z = 0.021..0.040)
    bm_s = bmesh.new()
    uv_s = bm_s.loops.layers.uv.verify()
    sock_prof = [
        (0.000, 0.000), (0.0155, 0.000), (0.0155, 0.0022), (0.0132, 0.0038),
        (0.0124, 0.0135), (0.0145, 0.0160), (0.0145, 0.0182), (0.0115, 0.0185), (0.0095, 0.0140), (0.000, 0.0140),
    ]
    revolve_profile(bm_s, sock_prof, 0.0, 0.0, 0.021, segs=36, uv_l=uv_s)
    # Brass insertion peg rising cleanly from inside the socket up to the bar underside (z = 0.036..0.068)
    peg_prof = [
        (0.000, 0.000), (0.0090, 0.000), (0.0098, 0.003), (0.0105, 0.032), (0.000, 0.032),
    ]
    revolve_profile(bm_s, peg_prof, 0.0, 0.0, 0.036, segs=32, uv_l=uv_s)
    parts.append(new_mesh_obj("G080_BrassSocketPeg", bm_s, mat=mat_gold, smooth=True, box_uv_scale=None))

    # 3. Horizontal brushed-silver menorah bar (W=24.0 cm, D=2.6 cm, z=0.072..0.084)
    #    with stepped center wing descending to z=0.064 for the Hebrew "חג שמח" filigree plaque!
    parts.append(make_beveled_box("G080_TopBar", (0.240, 0.026, 0.0055), (0.0, 0.0, 0.0815), bevel=0.0012, mat=mat_silver))
    parts.append(make_beveled_box("G080_SubBar", (0.234, 0.022, 0.0075), (0.0, 0.0, 0.0755), bevel=0.0010, mat=mat_silver))
    parts.append(make_beveled_box("G080_CenterWing", (0.118, 0.022, 0.0110), (0.0, 0.0, 0.0695), bevel=0.0012, mat=mat_silver))

    # Trapezoidal raised silver Shamash plinth at center top (z = 0.084..0.092)
    bm_sh = bmesh.new()
    bmesh.ops.create_cube(bm_sh, size=1.0)
    for v in bm_sh.verts:
        if v.co.z > 0:
            v.co.x *= 0.021
            v.co.y *= 0.018
            v.co.z = 0.0922
        else:
            v.co.x *= 0.030
            v.co.y *= 0.023
            v.co.z = 0.0840
    parts.append(new_mesh_obj("G080_ShamashPedestal", bm_sh, mat=mat_silver, smooth=False, box_uv_scale=10.0))

    # 4. Embossed Hebrew "חג שמח" front plaque (flush mounted 0.6mm proud of front face y = -0.011)
    bm_p = bmesh.new()
    pw, ph = 0.132, 0.0145
    y_p = -0.0115
    z_p0 = 0.0655
    v0 = bm_p.verts.new((-pw * 0.5, y_p, z_p0))
    v1 = bm_p.verts.new(( pw * 0.5, y_p, z_p0))
    v2 = bm_p.verts.new(( pw * 0.5, y_p, z_p0 + ph))
    v3 = bm_p.verts.new((-pw * 0.5, y_p, z_p0 + ph))
    fp = bm_p.faces.new((v0, v1, v2, v3))
    uv_p = bm_p.loops.layers.uv.verify()
    for lp, uv in zip(fp.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_p].uv = uv
    parts.append(new_mesh_obj("G080_HebrewPlaque", bm_p, mat=mat_plq, smooth=False, box_uv_scale=None))

    # 5. 9 lathe-turned 24K brass bobeche cups across x = -0.106 .. +0.106 (center index 4 raised on shamash pedestal)
    xs_cups = np.linspace(-0.105, 0.105, 9)
    bm_cups = bmesh.new()
    uv_c = bm_cups.loops.layers.uv.verify()
    cup_prof = [
        (0.000, 0.000), (0.0072, 0.000), (0.0072, 0.0062),
        (0.0114, 0.0074), (0.0118, 0.0096), (0.0094, 0.0100),
        (0.0070, 0.0085), (0.000, 0.0082),
    ]
    for idx, xc in enumerate(xs_cups):
        zc = 0.0920 if idx == 4 else 0.0840
        revolve_profile(bm_cups, cup_prof, float(xc), 0.0, zc, segs=32, uv_l=uv_c)
    parts.append(new_mesh_obj("G080_BrassCups", bm_cups, mat=mat_gold, smooth=True, box_uv_scale=None))

    # 6. 3 hand-blown golden-amber glass oil cups in the center 3 holders (indices 3, 4, 5 — matching G080/00.png!)
    bm_gl = bmesh.new()
    uv_g = bm_gl.loops.layers.uv.verify()
    glass_prof = [
        (0.000, 0.000), (0.0068, 0.000), (0.0092, 0.0040), (0.0096, 0.0085),
        (0.0078, 0.0130), (0.0088, 0.0148), (0.0076, 0.0154), (0.0064, 0.0130),
        (0.0076, 0.0080), (0.0055, 0.0020), (0.000, 0.0018),
    ]
    for idx in (3, 4, 5):
        xc = float(xs_cups[idx])
        zc = (0.0920 if idx == 4 else 0.0840) + 0.0082
        revolve_profile(bm_gl, glass_prof, xc, 0.0, zc, segs=32, uv_l=uv_g)
    parts.append(new_mesh_obj("G080_AmberOilCups", bm_gl, mat=mat_amber, smooth=True, box_uv_scale=None))

    unify_uvs(parts)
    join_objects(parts, name="FM_G080")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/candlesticks/G080/00.png")
    render_verification_views(
        "G080", ref_img, os.path.join(OUT_CMP, "G080_cad_after.png"),
        front_az_deg=0.0, front_elev_deg=7.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.40,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "G080.glb"),
        {"height": 11.0, "width": 24.0, "length": 5.5},
        preserve_aspect=True,
    )
    print("G080 CAD built!")


def build_b040_hybrid():
    """Keep sculpted Lions of Judah menorah (FM_PBR_B040) and replace vanishing hairline candles with crisp matte beeswax tapers."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/B040.glb")
    menorah = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = menorah
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim vanishing old paper-thin hairline candles above the 9 brass cups (z > 0.289)
    bm = bmesh.new()
    bm.from_mesh(menorah.data)
    del_v = [v for v in bm.verts if v.co.z > 0.2895]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(menorah.data)
    bm.free()
    menorah.data.update()

    # Matte creamy-ivory beeswax material + dark braided cotton wick
    mat_wax = _make_bsdf_mat(
        "FM_B040_IvoryBeeswax",
        base_color=srgb_to_lin((0.93, 0.91, 0.85)),
        metallic=0.0,
        roughness=0.58,
        coat=0.06,
        coat_roughness=0.36,
        auto_detail=True,
    )
    mat_wick = _make_bsdf_mat(
        "FM_B040_CandleWick",
        base_color=srgb_to_lin((0.12, 0.10, 0.08)),
        metallic=0.0,
        roughness=0.88,
        auto_detail=False,
    )

    # 9 tapered Hanukkah candles matching B040/00.png:
    # 8 outer candles aligned across x = -0.118 .. +0.118, center Shamash slightly forward (-Y) & slightly lower cup
    outer_xs = [-0.118, -0.088, -0.056, -0.025, 0.025, 0.056, 0.088, 0.118]
    bm_wax = bmesh.new()
    uv_w = bm_wax.loops.layers.uv.verify()
    bm_wk = bmesh.new()
    uv_k = bm_wk.loops.layers.uv.verify()

    candle_prof = [
        (0.000, 0.000), (0.0046, 0.000), (0.0045, 0.058), (0.0040, 0.064),
        (0.0022, 0.069), (0.0008, 0.071), (0.000, 0.071),
    ]
    wick_prof = [
        (0.000, 0.000), (0.0007, 0.000), (0.0005, 0.0045), (0.000, 0.0052),
    ]

    for xc in outer_xs:
        revolve_profile(bm_wax, candle_prof, xc, 0.001, 0.286, segs=24, uv_l=uv_w)
        revolve_profile(bm_wk, wick_prof, xc, 0.001, 0.286 + 0.0705, segs=12, uv_l=uv_k)

    # Center Shamash candle (slightly forward y = -0.009, cup sits slightly lower at z = 0.270..0.342)
    revolve_profile(bm_wax, candle_prof, 0.0, -0.009, 0.270, segs=24, uv_l=uv_w)
    revolve_profile(bm_wk, wick_prof, 0.0, -0.009, 0.270 + 0.0705, segs=12, uv_l=uv_k)

    wax_obj = new_mesh_obj("B040_TaperCandles", bm_wax, mat=mat_wax, smooth=True, box_uv_scale=None)
    wick_obj = new_mesh_obj("B040_CandleWicks", bm_wk, mat=mat_wick, smooth=True, box_uv_scale=None)

    parts = [menorah, wax_obj, wick_obj]
    unify_uvs(parts)
    join_objects(parts, name="FM_B040")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/candlesticks/B040/00.png")
    render_verification_views(
        "B040", ref_img, os.path.join(OUT_CMP, "B040_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=7.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "B040.glb"),
        {"height": 36.0, "width": 44.0, "length": 18.0},
        preserve_aspect=True,
    )
    print("B040 hybrid built!")


if __name__ == "__main__":
    build_g080()
    build_b040_hybrid()
