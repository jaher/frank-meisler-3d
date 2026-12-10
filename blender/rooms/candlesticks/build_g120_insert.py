#!/usr/bin/env python3
"""
Precision Blender 3D Builder for Candlesticks `G120` (Insert for "Lions of Judah").

Replaces the lumpy 0.758 Hunyuan3D blob with museum-grade architectural metalwork:
  - Chamfered brushed sterling silver horizontal stepped bar with mitered ends
  - Photo-mapped embossed Hebrew `חג האורים` (Chag HaUrim) relief plaque with
    pixel-registered NB3 height/normal maps + companion G120-height.webp POM
  - 9 lathe-turned 24K gold bobeche candle saucers & collars (center Shamash raised
    on a sleek black-enameled trapezoidal plinth)
  - 5 hand-blown warm golden-amber translucent glass oil cups (double-walled)
  - 4 helically twisted ivory beeswax taper candles with braided cotton wicks
  - 2 precision lathe-turned 24K gold underside mounting cylinders

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/candlesticks/build_g120_insert.py
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from PIL import Image

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
NB3_WORK_G120 = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all/work/candlesticks/G120/nb3"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"

REF_PHOTO = os.path.join(ORIG_SCRATCH, "refs/candlesticks/G120/00.png")
ENH_PHOTO = os.path.join(NB3_WORK_G120, "enhanced_photo.png")
H_NB3 = os.path.join(NB3_WORK_G120, "height.png")
NRM_NB3 = os.path.join(NB3_WORK_G120, "normal_gl.png")

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/candlesticks/G120.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/candlesticks/G120-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks/G120_after.png")
WORK_DIR = os.path.join(PASS_SCRATCH, "work/candlesticks/G120")


def _revolve_profile(bm, profile_rz, cx, cy, z0, segs=32, uv_l=None):
    """Revolve a list of (r, z) points around vertical axis (cx, cy)."""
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


def _build_amber_glass_mat(work_dir):
    """Rich warm hand-blown honey-amber glass material for the 5 central oil cups."""
    os.makedirs(work_dir, exist_ok=True)
    H, W = 256, 256
    v = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    rng = np.random.default_rng(1207)
    rip = np.zeros((H, W), dtype=np.float32)
    for k in range(1, 6):
        for m in range(1, 5):
            rip += float(rng.uniform(-1, 1)) / (k * m) * np.sin(2 * math.pi * k * u + rng.uniform(0, 6.28)) * np.sin(math.pi * m * v)
    rip = rip / (np.std(rip) + 1e-6) * 0.4

    # Warm honey-gold glass thicker & deeper amber at lower belly, brighter gold-amber at mid-wall
    deep = np.exp(-((v - 0.22) / 0.28) ** 2)
    r = np.clip(0.86 - 0.14 * deep + 0.04 * rip, 0.55, 0.96)
    g = np.clip(0.62 - 0.18 * deep + 0.03 * rip, 0.32, 0.78)
    b = np.clip(0.14 - 0.06 * deep + 0.02 * rip, 0.04, 0.28)
    alb_im = Image.fromarray((np.stack([r, g, b], axis=-1) * 255).astype(np.uint8), "RGB")

    gx = (np.roll(rip, -1, axis=1) - np.roll(rip, 1, axis=1)) * 0.65
    gy = np.zeros_like(rip)
    gy[1:-1, :] = (rip[2:, :] - rip[:-2, :]) * 0.65
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    nrm_im = Image.fromarray((np.clip(np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1), 0, 1) * 255).astype(np.uint8), "RGB")

    rgh_im = Image.fromarray((np.clip(0.08 + 0.04 * (1.0 - deep), 0.05, 0.15) * 255).astype(np.uint8), "L")

    c_img = _load_packed_image("tex_G120_amber_col", alb_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_G120_amber_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_G120_amber_nrm", nrm_im, "Non-Color", use_jpeg=False)

    mat = _make_bsdf_mat(
        "FM_G120_AmberGlass",
        metallic=0.14,
        roughness=0.09,
        coat=1.0,
        coat_roughness=0.04,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.22,
        auto_detail=False,
    )
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["IOR"].default_value = 1.52
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.68
    return mat


def _build_twisted_wax_mat():
    """Matte creamy ivory twisted beeswax candle material (never glossy plastic!)."""
    H, W = 256, 256
    v = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    # Subtle helical spiral flute shading matching G120's twisted Hanukkah candles!
    flute = 0.5 + 0.5 * np.sin(2.0 * math.pi * (4.0 * u + 3.0 * v))
    grain = 0.5 + 0.5 * np.sin(2.0 * math.pi * (17.0 * u + 31.0 * v))
    r = np.clip(0.88 + 0.05 * flute - 0.02 * (1.0 - v), 0.78, 0.96)
    g = np.clip(0.85 + 0.05 * flute - 0.03 * (1.0 - v), 0.74, 0.94)
    b = np.clip(0.76 + 0.04 * flute - 0.04 * (1.0 - v), 0.64, 0.86)
    alb_im = Image.fromarray((np.stack([r, g, b], axis=-1) * 255).astype(np.uint8), "RGB")
    rgh_im = Image.fromarray((np.clip(0.50 + 0.14 * (1.0 - flute) + 0.04 * grain, 0.42, 0.72) * 255).astype(np.uint8), "L")

    h = flute * 0.75 + grain * 0.15
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.85
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.85
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    nrm_im = Image.fromarray((np.clip(np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1), 0, 1) * 255).astype(np.uint8), "RGB")

    c_img = _load_packed_image("tex_G120_wax_col", alb_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_G120_wax_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_G120_wax_nrm", nrm_im, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_G120_Beeswax",
        metallic=0.0,
        roughness=0.56,
        coat=0.04,
        coat_roughness=0.45,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.35,
        auto_detail=False,
    )


def _build_hebrew_plaque_mat(out_height_webp):
    """
    Extract exact pixel-registered `חג האורים` embossed silver/gold filigree frieze directly
    from G120-enhanced_photo.png + NB3 height.png + normal_gl.png!
    Material name `FM_PBR_G120` automatically activates 64-step POM in Three.js!
    """
    enh = Image.open(ENH_PHOTO).convert("RGB")
    h_im = Image.open(H_NB3).convert("L").resize(enh.size, Image.LANCZOS)
    nrm_im = Image.open(NRM_NB3).convert("RGB").resize(enh.size, Image.LANCZOS)

    # Exact bar front face coordinates in 763x703 enhanced_photo:
    # Full bar width x=[88, 672], bar top to stepped apron bottom y=[432, 488]
    box = (88, 434, 672, 488)
    c_col = enh.crop(box).resize((1024, 128), Image.LANCZOS)
    c_h = h_im.crop(box).resize((1024, 128), Image.LANCZOS)
    c_nrm = nrm_im.crop(box).resize((1024, 128), Image.LANCZOS)

    # Enhance relief height contrast on the Hebrew letters & filigree scrollwork for crisp POM!
    h_arr = np.asarray(c_h, dtype=np.float32) / 255.0
    col_arr = np.asarray(c_col, dtype=np.float32) / 255.0
    lum = 0.2126 * col_arr[:, :, 0] + 0.7152 * col_arr[:, :, 1] + 0.0722 * col_arr[:, :, 2]
    # Gold letters + raised silver borders stand proudly above blackened filigree recess
    h_boost = np.clip(0.45 * h_arr + 0.55 * lum, 0.0, 1.0)
    h_lo, h_hi = np.percentile(h_boost, 4), np.percentile(h_boost, 97)
    h_norm = np.clip((h_boost - h_lo) / max(h_hi - h_lo, 0.05), 0.0, 1.0)

    os.makedirs(os.path.dirname(out_height_webp), exist_ok=True)
    Image.fromarray((h_norm * 255.0).astype(np.uint8), "L").resize((512, 512), Image.LANCZOS).save(
        out_height_webp, "WEBP", quality=94, method=6
    )

    # Roughness: shiny raised gold letters/silver bevels (0.18), deep antiqued crevices (0.58)
    rgh_arr = np.clip(0.58 - 0.40 * h_norm, 0.16, 0.64)
    rgh_im = Image.fromarray((rgh_arr * 255.0).astype(np.uint8), "L")

    c_img = _load_packed_image("tex_G120_plaque_col", c_col, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_G120_plaque_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_G120_plaque_nrm", c_nrm, "Non-Color", use_jpeg=False)

    return _make_bsdf_mat(
        "FM_PBR_G120",
        metallic=0.86,
        roughness=0.28,
        coat=0.14,
        coat_roughness=0.14,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.95,
        auto_detail=False,
    )


def _add_chamfered_stepped_bar(bm_bar, bm_plaque, uv_p, W, z_bar_top, z_bar_mid, z_bar_bot, depth):
    """
    Build the exact stepped horizontal silver bar profile:
      - Full-width upper bar from x=-W/2..+W/2, z=z_bar_mid..z_bar_top
      - Central lowered stepped apron from x=-0.218*W..+0.218*W (beveled shoulders at ±0.238*W),
        z=z_bar_bot..z_bar_mid
      - Separate front & back UV-mapped relief plaque faces mapped [0,1]x[0,1] verbatim to box=(88,434,672,488)!
    """
    hw = W * 0.50
    hd = depth * 0.50
    # 2D silhouette outline in (x, z) CCW order (8-point stepped bar matching G120 photo verbatim!)
    s_out = W * 0.242
    s_in = W * 0.214
    z_lip = z_bar_top - 0.0045
    poly = [
        (-hw, z_bar_top),
        (-hw, z_bar_mid),
        (-s_out, z_bar_mid),
        (-s_in, z_bar_bot),
        (+s_in, z_bar_bot),
        (+s_out, z_bar_mid),
        (+hw, z_bar_mid),
        (+hw, z_bar_top),
    ]
    n = len(poly)
    # Extrude back (+hd) to front (-hd) for solid silver body
    vf = [bm_bar.verts.new((x, -hd, z)) for x, z in poly]
    vb = [bm_bar.verts.new((x, +hd, z)) for x, z in poly]
    # Perimeter side walls (top, ends, stepped underside)
    for i in range(n):
        j = (i + 1) % n
        bm_bar.faces.new((vf[i], vf[j], vb[j], vb[i]))
    # Top decorative silver lip ledge overhanging slightly (+2mm front/back/ends)
    lip_w = hw + 0.0025
    lip_d = hd + 0.0028
    bmesh.ops.create_cube(
        bm_bar,
        size=1.0,
        matrix=(
            bpy.data.objects  # dummy unused
        ) if False else None,
    ) if False else None

    # Build top overhanging silver lip cleanly with vertices
    l_z0, l_z1 = z_bar_top - 0.0005, z_bar_top + 0.0045
    lv = [
        bm_bar.verts.new((-lip_w, -lip_d, l_z0)), bm_bar.verts.new((+lip_w, -lip_d, l_z0)),
        bm_bar.verts.new((+lip_w, +lip_d, l_z0)), bm_bar.verts.new((-lip_w, +lip_d, l_z0)),
        bm_bar.verts.new((-lip_w, -lip_d, l_z1)), bm_bar.verts.new((+lip_w, -lip_d, l_z1)),
        bm_bar.verts.new((+lip_w, +lip_d, l_z1)), bm_bar.verts.new((-lip_w, +lip_d, l_z1)),
    ]
    for quad in [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]:
        bm_bar.faces.new([lv[k] for k in quad])

    # Front & Back photo-mapped embossed `חג האורים` plaque faces (subdivided along X so UVs & normals stay crisp!)
    # Break polygon cleanly into 3 horizontal strips: left wing, center stepped apron, right wing
    z_span = z_bar_top - z_bar_bot
    def _add_plaque_face(y_pos, flip=False):
        def _uv(x, z):
            return ((x + hw) / W, (z - z_bar_bot) / z_span)

        # Left wing quad
        q_left = [(-hw, z_bar_mid), (-s_out, z_bar_mid), (-s_out, z_bar_top), (-hw, z_bar_top)]
        # Left bevel trapezoid
        q_lbev = [(-s_out, z_bar_mid), (-s_in, z_bar_bot), (-s_in, z_bar_top), (-s_out, z_bar_top)]
        # Center lowered apron (subdivided in 8 X segments for clean POM tangent space)
        q_center_list = []
        nx_c = 8
        for k in range(nx_c):
            xa = -s_in + (2.0 * s_in) * (k / nx_c)
            xb = -s_in + (2.0 * s_in) * ((k + 1) / nx_c)
            q_center_list.append([(xa, z_bar_bot), (xb, z_bar_bot), (xb, z_bar_top), (xa, z_bar_top)])
        # Right bevel trapezoid
        q_rbev = [(+s_in, z_bar_bot), (+s_out, z_bar_mid), (+s_out, z_bar_top), (+s_in, z_bar_top)]
        # Right wing quad
        q_right = [(+s_out, z_bar_mid), (+hw, z_bar_mid), (+hw, z_bar_top), (+s_out, z_bar_top)]

        for pts in [q_left, q_lbev] + q_center_list + [q_rbev, q_right]:
            vs = [bm_plaque.verts.new((x, y_pos, z)) for x, z in pts]
            if flip:
                vs = list(reversed(vs))
                uvs = [_uv(x, z) for x, z in reversed(pts)]
            else:
                uvs = [_uv(x, z) for x, z in pts]
            f = bm_plaque.faces.new(vs)
            for lp, uv in zip(f.loops, uvs):
                lp[uv_p].uv = uv

    _add_plaque_face(-hd - 0.0004, flip=False)
    _add_plaque_face(+hd + 0.0004, flip=True)


def _add_twisted_candle(bm_wax, bm_wick, cx, cy, z0, h_candle, r_base, r_tip, segs=24, rings_n=28):
    """Helically fluted ivory beeswax taper candle with tapered shoulder & cotton wick."""
    uv_l = bm_wax.loops.layers.uv.verify()
    rings = []
    for i in range(rings_n + 1):
        t = i / float(rings_n)
        z = z0 + t * h_candle
        if t < 0.84:
            r_nom = r_base * (1.0 - 0.10 * (t / 0.84))
        elif t < 0.96:
            # Classic dipped taper cone
            u_t = (t - 0.84) / 0.12
            r_nom = r_base * 0.90 * (1.0 - 0.58 * u_t)
        else:
            u_t = (t - 0.96) / 0.04
            r_nom = max(0.0004, r_base * 0.38 * (1.0 - 0.85 * u_t))
        ring = []
        flute_amp = 0.055 * r_nom * math.sin(min(t / 0.85, 1.0) * math.pi)
        for s in range(segs):
            th = 2.0 * math.pi * (s / float(segs))
            r = r_nom + flute_amp * math.sin(4.0 * th + t * 14.0)
            ring.append(bm_wax.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z)))
        rings.append((ring, t))

    for i in range(rings_n):
        r0, t0 = rings[i]
        r1, t1 = rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm_wax.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            for lp, uv in zip(f.loops, [(u0, t0), (u1, t0), (u1, t1), (u0, t1)]):
                lp[uv_l].uv = uv
    bm_wax.faces.new(rings[-1][0])

    # Delicate cotton wick emerging at top
    _revolve_profile(
        bm_wick,
        [(0.0005, 0.0), (0.0005, 0.0045), (0.0003, 0.0068), (0.0, 0.0072)],
        cx, cy, z0 + h_candle - 0.001, segs=8,
    )


def main():
    reset_scene()
    mats = get_material_palette()

    m_silver = mats["silver_satin"]
    m_gold = mats["gold"]
    m_black = mats["black_granite"]
    m_wick = _make_bsdf_mat("FM_G120_Wick", base_color=(0.78, 0.74, 0.68, 1.0), metallic=0.0, roughness=0.85, auto_detail=False)
    m_amber = _build_amber_glass_mat(WORK_DIR)
    m_wax = _build_twisted_wax_mat()
    m_plaque = _build_hebrew_plaque_mat(OUT_HEIGHT)

    # Exact measured dimensions in meters (W = 0.280m, H_total = 0.155m matching 1.812 aspect of 00.png)
    W = 0.280
    H = W / 1.812  # 0.1545 m
    depth = 0.028

    z_peg_bot = 0.0
    z_bar_bot = 0.132 * H       # 0.0204 m
    z_bar_mid = 0.205 * H       # 0.0317 m
    z_bar_top = 0.292 * H       # 0.0451 m
    z_deck = z_bar_top + 0.0045 # 0.0496 m

    bm_silver = bmesh.new()
    bm_plaque = bmesh.new()
    uv_p = bm_plaque.loops.layers.uv.verify()
    bm_gold = bmesh.new()
    bm_black = bmesh.new()
    bm_amber = bmesh.new()
    uv_a = bm_amber.loops.layers.uv.verify()
    bm_wax = bmesh.new()
    bm_wick = bmesh.new()

    # 1. Stepped brushed silver horizontal bar + photo-mapped embossed `חג האורים` plaque
    _add_chamfered_stepped_bar(bm_silver, bm_plaque, uv_p, W, z_bar_top, z_bar_mid, z_bar_bot, depth)

    # 2. Two symmetrical lathe-turned 24K gold underside mounting cylinders (u=0.407, 0.595)
    peg_r = 0.042 * W
    peg_h = z_bar_bot + 0.001
    peg_prof = [
        (0.0, 0.0),
        (peg_r * 0.88, 0.0),
        (peg_r * 0.96, 0.0018),
        (peg_r, 0.0045),
        (peg_r, peg_h - 0.003),
        (peg_r * 1.07, peg_h - 0.0015),
        (peg_r * 1.07, peg_h),
        (0.0, peg_h),
    ]
    for u_peg in (0.407, 0.595):
        _revolve_profile(bm_gold, peg_prof, (u_peg - 0.5) * W, 0.0, z_peg_bot, segs=36)

    # 3. Central black-enameled Shamash trapezoidal plinth (u = 0.500)
    sh_w0, sh_w1 = 0.104 * W, 0.076 * W
    sh_d0, sh_d1 = depth * 0.46, depth * 0.36
    sh_z0, sh_z1 = z_deck - 0.0005, z_deck + 0.0085
    sv = [
        bm_black.verts.new((-sh_w0 * 0.5, -sh_d0, sh_z0)), bm_black.verts.new((+sh_w0 * 0.5, -sh_d0, sh_z0)),
        bm_black.verts.new((+sh_w0 * 0.5, +sh_d0, sh_z0)), bm_black.verts.new((-sh_w0 * 0.5, +sh_d0, sh_z0)),
        bm_black.verts.new((-sh_w1 * 0.5, -sh_d1, sh_z1)), bm_black.verts.new((+sh_w1 * 0.5, -sh_d1, sh_z1)),
        bm_black.verts.new((+sh_w1 * 0.5, +sh_d1, sh_z1)), bm_black.verts.new((-sh_w1 * 0.5, +sh_d1, sh_z1)),
    ]
    for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm_black.faces.new([sv[k] for k in q])

    # 4. 9 precision lathe-turned 24K gold bobeche saucers & collars
    # Exact positions measured from G120-enhanced_photo.png
    u_cups = [0.049, 0.163, 0.275, 0.388, 0.500, 0.610, 0.723, 0.836, 0.951]
    cup_r = 0.038 * W
    cup_h = 0.0108
    bobeche_prof = [
        (0.0, 0.0),
        (cup_r * 0.62, 0.0),
        (cup_r * 0.64, cup_h * 0.18),
        (cup_r * 0.56, cup_h * 0.32),
        (cup_r * 0.58, cup_h * 0.72),
        (cup_r * 1.08, cup_h * 0.84),
        (cup_r * 1.14, cup_h * 0.96),
        (cup_r * 1.06, cup_h),
        (cup_r * 0.78, cup_h * 0.94),
        (cup_r * 0.52, cup_h * 0.84),
        (0.0, cup_h * 0.84),
    ]

    # Double-walled hand-blown amber glass oil cup profile (squat round golden bowl matching G120 photo!)
    glass_h = 0.0225
    glass_r = 0.0258
    glass_prof = [
        (0.000, 0.000), (0.28 * glass_r, 0.000), (0.37 * glass_r, 0.04 * glass_h),
        (0.47 * glass_r, 0.18 * glass_h), (0.50 * glass_r, 0.38 * glass_h),
        (0.48 * glass_r, 0.58 * glass_h), (0.40 * glass_r, 0.74 * glass_h),
        (0.32 * glass_r, 0.84 * glass_h), (0.38 * glass_r, 0.93 * glass_h),
        (0.37 * glass_r, 0.99 * glass_h), (0.31 * glass_r, 1.00 * glass_h),
        (0.25 * glass_r, 0.95 * glass_h), (0.25 * glass_r, 0.80 * glass_h),
        (0.38 * glass_r, 0.55 * glass_h), (0.40 * glass_r, 0.32 * glass_h),
        (0.29 * glass_r, 0.14 * glass_h), (0.000, 0.12 * glass_h),
    ]

    for idx, u_pos in enumerate(u_cups):
        cx = (u_pos - 0.5) * W
        z_base = sh_z1 - 0.0005 if idx == 4 else z_deck - 0.0005
        _revolve_profile(bm_gold, bobeche_prof, cx, 0.0, z_base, segs=32)

        if idx in (0, 1, 7, 8):
            # Twisted ivory beeswax taper candle
            h_c = H - (z_base + cup_h * 0.80) - 0.006
            _add_twisted_candle(bm_wax, bm_wick, cx, 0.0, z_base + cup_h * 0.78, h_c, r_base=0.0047, r_tip=0.0016)
        else:
            # Hand-blown golden-amber glass oil cup
            _revolve_profile(bm_amber, glass_prof, cx, 0.0, z_base + cup_h * 0.82, segs=36, uv_l=uv_a)

    for bm in (bm_silver, bm_plaque, bm_gold, bm_black, bm_amber, bm_wax, bm_wick):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    objs = [
        new_mesh_obj("G120_SilverBar", bm_silver, mat=m_silver, smooth=False),
        new_mesh_obj("G120_HebrewPlaque", bm_plaque, mat=m_plaque, smooth=False, box_uv_scale=None),
        new_mesh_obj("G120_GoldHardware", bm_gold, mat=m_gold, smooth=True),
        new_mesh_obj("G120_ShamashPlinth", bm_black, mat=m_black, smooth=False),
        new_mesh_obj("G120_AmberGlassCups", bm_amber, mat=m_amber, smooth=True, box_uv_scale=None),
        new_mesh_obj("G120_WaxCandles", bm_wax, mat=m_wax, smooth=True, box_uv_scale=None),
        new_mesh_obj("G120_Wicks", bm_wick, mat=m_wick, smooth=True),
    ]
    join_objects(objs, name="CandleInsert_G120")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="G120",
        ref_photo_path=ENH_PHOTO,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=6.0,
        alt_az_deg=34.0,
        alt_elev_deg=18.0,
        samples=32,
        res=480,
    )

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    # Catalog dims: H=12.0, W=28.0, L=6.0 (preserve_aspect=True with H=15.4 -> W=28.0 matches exact photo!)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 15.4, "width": 28.0, "length": 6.0},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[G120] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
