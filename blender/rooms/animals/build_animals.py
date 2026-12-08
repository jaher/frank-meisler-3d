"""
Bespoke Blender model builders for ALL 75 unique SKUs in Room 14: ANIMALS (150 catalog pieces).
Pass 2: Eliminated all waffle-grid shaders, upgraded wings to solid cast sculpted membranes,
added seamless chest/rump/neck blends, seated every floating part solidly on its base/plinth,
and articulated every quadruped, primate, bird, feline, reptile, crustacean & insect cleanly!
"""

import json
import math
import os
import re
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from PIL import Image
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import (
    get_material_palette,
    _make_bsdf_mat,
    _fbm_noise,
    _load_packed_image,
    _load_normal_image,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_plinth,
    make_dove,
)
from blender.rooms.color.build_color import (
    build_charging_bull_mesh,
    build_royal_lion_mesh,
    build_arabian_horse_mesh,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/animals"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/animals"
GLB_BASE = "/workspace/models/animals"


def sku_to_filename(sku):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(sku).strip())


def _make_chased_animal_mat(
    name, pattern="fur",
    base_rgb=(0.66, 0.66, 0.68), dark_rgb=(0.14, 0.14, 0.16), burnish_rgb=(0.94, 0.94, 0.96),
    metallic=0.90, rough_lo=0.18, rough_hi=0.58, coat=0.12, coat_roughness=0.20,
    seed=911, uv_scale=3.8, n_strength=2.3, normal_strength=0.70,
):
    """Seamless hand-chased animal metalwork PBR texture (fur, tiger stripes, feathers, or dragon scales)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    size = 256
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = _fbm_noise(size, seed=seed, octaves=4)
    n2 = _fbm_noise(size, seed=seed + 37, octaves=5)

    if pattern == "feathers":
        # Long flowing sculpted avian plumage (rounded overlapping scallops + swept barbules — zero boxy grid!)
        cols, rows = 3.0, 2.0
        row_i = np.floor(y_g * rows)
        u = (x_g * cols + (row_i % 2.0) * 0.5) % 1.0
        v = (y_g * rows) % 1.0
        dx = (u - 0.5) * 2.0
        # Rounded overlapping teardrop feather lobe (smooth arch at top and tapered tip at bottom)
        lobe_r = np.sqrt(dx * dx * 0.96 + ((v - 0.48) * 1.15) ** 2)
        vane_edge = np.clip((1.05 - lobe_r) * 3.4, 0.0, 1.0)
        rachis = np.clip(1.0 - np.abs(dx) * 8.0, 0.0, 1.0) * 0.22 * np.sin(v * math.pi)
        barbs = 0.5 + 0.5 * np.sin((v * 20.0 - np.abs(dx) * 7.5 + n1 * 1.8) * math.pi)
        h = np.clip(0.18 + vane_edge * (0.34 + 0.30 * barbs + rachis) * (0.86 + 0.24 * n2) + 0.08 * n1, 0.0, 1.0)
    elif pattern == "scales":
        # Bold hand-chased overlapping dragon scales (museum-scale scalloped armor plates!)
        cols, rows = 5.0, 5.0
        row_i = np.floor(y_g * rows)
        u = (x_g * cols + (row_i % 2.0) * 0.5) % 1.0
        v = (y_g * rows) % 1.0
        dx = (u - 0.5) * 2.0
        dy = (v - 0.35) * 1.55
        r = np.sqrt(dx * dx + dy * dy)
        dome = np.clip(1.0 - r * 0.90, 0.0, 1.0) ** 0.70
        rim_groove = np.clip((1.06 - r) * 6.5, 0.0, 1.0)
        h = np.clip(dome * rim_groove * (0.84 + 0.26 * n1) + 0.08 * n2, 0.0, 1.0)
    elif pattern == "stripes":
        # Broad organic Bengal tiger chased fur & recessed stripe channels (natural anatomical spacing!)
        warp = (n1 - 0.5) * 0.42
        stripe_wave = np.sin((x_g * 2.0 + warp * 2.6 + np.sin(y_g * math.pi * 2.0) * 0.24) * 2.0 * math.pi)
        # Narrow dark recessed stripe bands (28% of surface) between broad gleaming gold fur panels!
        stripe_mask = np.clip((stripe_wave + 0.48) * 2.1, 0.0, 1.0)
        fur = 0.5 + 0.5 * np.sin((y_g * 24.0 + n2 * 3.6) * 2.0 * math.pi)
        h = np.clip(stripe_mask * (0.62 + 0.28 * fur) + (1.0 - stripe_mask) * (0.14 + 0.14 * fur), 0.0, 1.0)
    else:
        # "fur": fine hand-chased flowing directional fur/mane hair engraving + sand-cast grain
        s1 = 0.5 + 0.5 * np.sin((y_g * 28.0 + n1 * 3.8) * 2.0 * math.pi)
        s2 = 0.5 + 0.5 * np.sin((y_g * 54.0 - x_g * 6.0 + n2 * 5.0) * 2.0 * math.pi)
        h = np.clip(0.28 + 0.42 * s1 + 0.18 * s2 + 0.22 * (n1 - 0.5), 0.0, 1.0)

    base = np.array(base_rgb, dtype=np.float32)
    dark = np.array(dark_rgb, dtype=np.float32)
    burn = np.array(burnish_rgb, dtype=np.float32)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    lo_m = np.clip(h * 1.45, 0.0, 1.0)
    hi_m = np.clip((h - 0.62) * 2.6, 0.0, 1.0)
    for c in range(3):
        col = dark[c] * (1.0 - lo_m) + base[c] * lo_m
        col = col * (1.0 - hi_m * 0.58) + burn[c] * (hi_m * 0.58)
        rgb[:, :, c] = np.clip(col * (0.93 + 0.14 * n2), 0.0, 1.0)

    srgb = np.power(np.clip(rgb, 0.0, 1.0), 1.0 / 2.2)
    rough = np.clip(rough_hi - h * (rough_hi - rough_lo), 0.10, 0.88)

    tag = f"fm_anim_{name.lower()}"
    c_img = _load_packed_image(f"c_{tag}", Image.fromarray((srgb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True, quality=88)
    r_img = _load_packed_image(f"r_{tag}", Image.fromarray((rough * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True, quality=84)
    n_img = _load_normal_image(f"n_{tag}", Image.fromarray((h * 255).astype(np.uint8), "L"), strength=n_strength)
    return _make_bsdf_mat(
        name, base_color=(base_rgb[0], base_rgb[1], base_rgb[2], 1.0),
        metallic=metallic, roughness=(rough_lo + rough_hi) * 0.5,
        coat=coat, coat_roughness=coat_roughness,
        color_img=c_img, rough_img=r_img, normal_img=n_img,
        normal_strength=normal_strength, uv_scale=uv_scale, auto_detail=False,
    )


def _extra_animal_mats(mats):
    mats["matt_black"] = _make_chased_animal_mat(
        "FM_AnimalMattBlack", pattern="fur",
        base_rgb=(0.072, 0.074, 0.080), dark_rgb=(0.015, 0.016, 0.018), burnish_rgb=(0.28, 0.29, 0.31),
        metallic=0.68, rough_lo=0.26, rough_hi=0.64, coat=0.08, coat_roughness=0.26,
        seed=921, uv_scale=4.2, n_strength=2.5, normal_strength=0.72,
    )
    mats["shiny_black"] = _make_bsdf_mat(
        "FM_AnimalShinyBlack", base_color=(0.032, 0.034, 0.038, 1.0),
        metallic=0.82, roughness=0.14, coat=0.75, coat_roughness=0.06
    )
    mats["ceramic_white"] = _make_bsdf_mat(
        "FM_AnimalCeramicWhite", base_color=(0.91, 0.90, 0.88, 1.0),
        metallic=0.04, roughness=0.12, coat=0.90, coat_roughness=0.04
    )
    mats["emerald_eye"] = _make_bsdf_mat(
        "FM_AnimalEmeraldEye", base_color=(0.008, 0.17, 0.09, 1.0),
        metallic=0.05, roughness=0.08, coat=1.0, coat_roughness=0.04
    )
    # Rich hand-chased animal metalwork (fur, feathers, tiger stripes, dragon scales)
    mats["antique_silver"] = _make_chased_animal_mat(
        "FM_AntiqueSilverPatina", pattern="fur",
        base_rgb=(0.64, 0.64, 0.66), dark_rgb=(0.14, 0.14, 0.16), burnish_rgb=(0.94, 0.94, 0.96),
        metallic=0.92, rough_lo=0.18, rough_hi=0.54, coat=0.14, coat_roughness=0.20,
        seed=931, uv_scale=4.0, n_strength=2.2, normal_strength=0.66,
    )
    mats["antique_gold"] = _make_chased_animal_mat(
        "FM_AntiqueGoldPatina", pattern="fur",
        base_rgb=(0.82, 0.62, 0.22), dark_rgb=(0.18, 0.12, 0.03), burnish_rgb=(0.99, 0.86, 0.42),
        metallic=0.94, rough_lo=0.16, rough_hi=0.52, coat=0.16, coat_roughness=0.18,
        seed=937, uv_scale=4.0, n_strength=2.2, normal_strength=0.66,
    )
    mats["antique_bronze"] = _make_chased_animal_mat(
        "FM_AntiqueBronzePatina", pattern="fur",
        base_rgb=(0.28, 0.19, 0.11), dark_rgb=(0.06, 0.04, 0.02), burnish_rgb=(0.56, 0.40, 0.22),
        metallic=0.88, rough_lo=0.20, rough_hi=0.58, coat=0.12, coat_roughness=0.22,
        seed=941, uv_scale=4.0, n_strength=2.3, normal_strength=0.68,
    )
    mats["feathers_silver"] = _make_chased_animal_mat(
        "FM_FeathersSilver", pattern="feathers",
        base_rgb=(0.72, 0.72, 0.74), dark_rgb=(0.16, 0.16, 0.18), burnish_rgb=(0.96, 0.96, 0.98),
        metallic=0.93, rough_lo=0.16, rough_hi=0.52, coat=0.14, coat_roughness=0.20,
        seed=947, uv_scale=1.55, n_strength=2.2, normal_strength=0.60,
    )
    mats["feathers_bronze"] = _make_chased_animal_mat(
        "FM_FeathersBronze", pattern="feathers",
        base_rgb=(0.28, 0.18, 0.10), dark_rgb=(0.06, 0.035, 0.02), burnish_rgb=(0.58, 0.40, 0.20),
        metallic=0.89, rough_lo=0.18, rough_hi=0.56, coat=0.14, coat_roughness=0.22,
        seed=953, uv_scale=1.55, n_strength=2.2, normal_strength=0.60,
    )
    mats["tiger_gold"] = _make_chased_animal_mat(
        "FM_TigerGold", pattern="stripes",
        base_rgb=(0.86, 0.66, 0.22), dark_rgb=(0.14, 0.09, 0.02), burnish_rgb=(1.00, 0.88, 0.44),
        metallic=0.94, rough_lo=0.14, rough_hi=0.58, coat=0.18, coat_roughness=0.16,
        seed=967, uv_scale=1.25, n_strength=2.2, normal_strength=0.62,
    )
    mats["tiger_bronze"] = _make_chased_animal_mat(
        "FM_TigerBronze", pattern="stripes",
        base_rgb=(0.34, 0.22, 0.11), dark_rgb=(0.06, 0.035, 0.015), burnish_rgb=(0.66, 0.46, 0.22),
        metallic=0.89, rough_lo=0.18, rough_hi=0.60, coat=0.14, coat_roughness=0.20,
        seed=971, uv_scale=1.25, n_strength=2.2, normal_strength=0.62,
    )
    mats["scales_gold"] = _make_chased_animal_mat(
        "FM_ScalesGold", pattern="scales",
        base_rgb=(0.86, 0.66, 0.22), dark_rgb=(0.12, 0.08, 0.02), burnish_rgb=(1.00, 0.88, 0.44),
        metallic=0.95, rough_lo=0.14, rough_hi=0.58, coat=0.18, coat_roughness=0.16,
        seed=977, uv_scale=1.75, n_strength=2.5, normal_strength=0.72,
    )
    return mats


def _shift_objs(objs, dx=0.0, dy=0.0, dz=0.0, scale=1.0, rot_z=0.0):
    m = Matrix.Translation(Vector((dx, dy, dz))) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Scale(scale, 4)
    for o in objs:
        o.data.transform(m)
        o.data.update()
    return objs


def _make_feathered_wing(name, side_sign, root_pos, span, chord, mat,
                         sweep_back=0.04, lift_z=0.06, droop_z=-0.02, rot_euler=(0, 0, 0)):
    """Solid watertight sculpted avian/dragon wing with continuous cambered airfoil blade + scalloped primary tips!"""
    bm = bmesh.new()
    s = side_sign
    nu, nv = 16, 7
    # Build solid cambered 3D wing sheet (top + bottom surface) spanning from leading arch to scalloped trailing feathers!
    top_g, bot_g = [], []
    for iu in range(nu + 1):
        u = iu / float(nu)  # 0 at shoulder root -> 1 at outer wingtip
        # Leading edge curve
        lx = s * span * u
        ly = sweep_back * (u ** 1.4)
        lz = lift_z * math.sin(min(1.0, u * 1.15) * math.pi * 0.55) + droop_z * (u ** 2.1)
        # Local chord tapers smoothly at tip & has bold sculpted feather-tip scallops along trailing edge!
        local_chord = chord * (0.65 + 0.52 * math.sin(u * math.pi * 0.85)) * (1.0 - 0.35 * (u ** 3))
        scallop = 1.0 + 0.14 * math.sin(u * math.pi * 9.0) * (0.3 + 0.7 * u)
        t_row, b_row = [], []
        for iv in range(nv + 1):
            v = iv / float(nv)  # 0 at leading edge -> 1 at trailing feather edge
            c_dist = local_chord * v * (1.0 if v < 0.75 else scallop)
            px = lx + s * c_dist * 0.18 * u
            py = ly + c_dist * 0.42
            pz = lz - c_dist * 0.88
            # Airfoil thickness peaks near leading arm (v=0.2) and tapers razor-clean to trailing feather edge!
            thick = chord * 0.11 * math.sin(v * math.pi) * (1.0 - 0.62 * u) + 0.0018
            camber = chord * 0.05 * math.sin(v * math.pi)
            # Ribbed feather fluting ridges along surface
            rib = 0.0022 * math.sin(u * math.pi * 18.0) * v
            t_row.append(bm.verts.new((px, py - thick * 0.5 - camber - rib, pz + thick * 0.3)))
            b_row.append(bm.verts.new((px, py + thick * 0.5 - camber + rib * 0.3, pz - thick * 0.25)))
        top_g.append(t_row)
        bot_g.append(b_row)

    for iu in range(nu):
        for iv in range(nv):
            bm.faces.new((top_g[iu][iv], top_g[iu + 1][iv], top_g[iu + 1][iv + 1], top_g[iu][iv + 1]))
            bm.faces.new((bot_g[iu][iv], bot_g[iu][iv + 1], bot_g[iu + 1][iv + 1], bot_g[iu + 1][iv]))
    # Stitch perimeter edges cleanly so wing is 100% solid watertight
    for iu in range(nu):
        bm.faces.new((top_g[iu][0], bot_g[iu][0], bot_g[iu + 1][0], top_g[iu + 1][0]))
        bm.faces.new((top_g[iu][nv], top_g[iu + 1][nv], bot_g[iu + 1][nv], bot_g[iu][nv]))
    for iv in range(nv):
        bm.faces.new((top_g[0][iv], top_g[0][iv + 1], bot_g[0][iv + 1], bot_g[0][iv]))
        bm.faces.new((top_g[nu][iv], bot_g[nu][iv], bot_g[nu][iv + 1], top_g[nu][iv + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = Matrix.Translation(Vector(root_pos)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def _add_crown(objs, prefix, center, scale, mat):
    """5-point sculpted golden royal crown."""
    s = scale
    objs.append(make_lathe(f"{prefix}CrBand", [(0.014 * s, 0), (0.017 * s, 0.012 * s), (0.012 * s, 0.012 * s), (0.011 * s, 0)],
                           segments=16, center=center, mat=mat))
    bm_p = bmesh.new()
    for i in range(5):
        a = (i / 5.0) * math.tau
        px = center[0] + math.cos(a) * 0.014 * s
        py = center[1] + math.sin(a) * 0.014 * s
        loft_tube(bm_p, [((px, py, center[2] + 0.010 * s), 0.0042 * s, 0.0042 * s),
                         ((px * 1.0 + math.cos(a) * 0.002 * s, py + math.sin(a) * 0.002 * s, center[2] + 0.022 * s), 0.0014 * s, 0.0014 * s)], segs=6)
        add_ellipsoid(bm_p, (px + math.cos(a) * 0.002 * s, py + math.sin(a) * 0.002 * s, center[2] + 0.023 * s), (0.0022 * s, 0.0022 * s, 0.0022 * s))
    objs.append(new_mesh_obj(f"{prefix}CrPts", bm_p, mat=mat, smooth=True))


# =====================================================================
# 1. BULLS: D302 (Silver/Gold), D303 (Bronze), D305 (All-Silver M)
# =====================================================================
def _build_bull(prefix, mats, mode="silver_gold"):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.30, d=0.16, h=0.022, mats=mats,
                           stone_key="black_granite", sig_text="Frank Meisler")
    if mode == "bronze":
        b_m, h_m, f_m = mats["bronze_rich"], mats["bronze_highlight"], mats["bronze_dark"]
    elif mode == "all_silver":
        b_m, h_m, f_m = mats["antique_silver"], mats["silver"], mats["silver"]
    else:
        b_m, h_m, f_m = mats["antique_silver"], mats["gold"], mats["gold"]
    bull = build_charging_bull_mesh(mats, b_m, h_m, f_m)
    _shift_objs(bull, dz=z0, scale=0.92)
    objs.extend(bull)
    return objs


# =====================================================================
# 2. LIONS: D330 (Silver), D331 (Bronze) + P050/A/B/C (Mini Seated Lions)
# =====================================================================
def _build_royal_lion(prefix, mats, is_bronze=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.32, d=0.15, h=0.024, mats=mats,
                           stone_key="black_granite", sig_text="Frank Meisler")
    if is_bronze:
        b_m, m_m, n_m, e_m = mats["bronze_rich"], mats["bronze_dark"], mats["bronze_dark"], mats["gold"]
    else:
        b_m, m_m, n_m, e_m = mats["silver_satin"], mats["antique_silver"], mats["bronze_dark"], mats["gold"]
    lion = build_royal_lion_mesh(mats, b_m, m_m, n_m, e_m, claw_mat=mats["gold"] if not is_bronze else mats["bronze_highlight"])
    _shift_objs(lion, dz=z0, scale=0.95)
    objs.extend(lion)
    return objs


def _build_mini_lion(prefix, mats, body_key="gold", mane_key="antique_gold"):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.090, d=0.060, h=0.020, mats=mats,
                           stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_m = bmesh.new(), bmesh.new()
    # Sphinx-like recumbent Mini Lion with seamless chest/rump, roaring head, tufted mane & curled S-tail!
    loft_tube(bm, [
        ((-0.022, 0, z0 + 0.026), 0.015, 0.014),
        (( 0.002, 0, z0 + 0.022), 0.014, 0.013),
        (( 0.022, 0, z0 + 0.020), 0.014, 0.013),
        (( 0.030, 0, z0 + 0.014), 0.008, 0.008),
    ], segs=16)
    add_ellipsoid(bm, (-0.020, 0, z0 + 0.026), (0.016, 0.015, 0.015))
    add_ellipsoid(bm, ( 0.022, 0, z0 + 0.018), (0.015, 0.014, 0.014))
    add_ellipsoid(bm, (-0.026, 0, z0 + 0.044), (0.014, 0.013, 0.014))
    add_ellipsoid(bm, (-0.038, 0, z0 + 0.041), (0.009, 0.008, 0.007))
    for i in range(16):
        a = (i / 16.0) * math.tau
        loft_tube(bm_m, [
            ((-0.022, math.sin(a) * 0.012, z0 + 0.044 + math.cos(a) * 0.012), 0.0055, 0.0055),
            ((-0.010, math.sin(a) * 0.018, z0 + 0.036 + math.cos(a) * 0.016), 0.0045, 0.0045),
        ], segs=8)
    for sy in (-1, 1):
        loft_tube(bm, [((-0.018, sy * 0.010, z0 + 0.020), 0.006, 0.006),
                       ((-0.032, sy * 0.011, z0 + 0.006), 0.006, 0.005)], segs=10)
        add_ellipsoid(bm, (-0.036, sy * 0.011, z0 + 0.005), (0.008, 0.006, 0.0045))
        add_ellipsoid(bm, ( 0.022, sy * 0.011, z0 + 0.012), (0.013, 0.008, 0.011))
    loft_tube(bm, [((0.025, 0, z0 + 0.020), 0.0038, 0.0038), ((0.038, 0, z0 + 0.038), 0.0030, 0.0030),
                   ((0.026, 0, z0 + 0.048), 0.0045, 0.0045)], segs=8)
    objs.append(new_mesh_obj(f"{prefix}Body", bm, mat=mats[body_key], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Mane", bm_m, mat=mats[mane_key], smooth=True))
    return objs


# =====================================================================
# 3. HORSES: D310/D315/D320 (Prancing), D510/D511 (Proud), D450 (Horse Head Bust)
# =====================================================================
def _build_prancing_horse(prefix, mats, body_key="gold", mane_key="antique_gold"):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.20, d=0.10, h=0.026, mats=mats,
                           stone_key="grey_granite" if body_key != "silver" else "bronze_dark", sig_text="Frank Meisler")
    bm_b, bm_m, bm_e = bmesh.new(), bmesh.new(), bmesh.new()
    # Dynamic rearing/prancing stallion balancing on muscular hind legs with front hooves lifted playfully!
    loft_tube(bm_b, [
        ((-0.045, 0, z0 + 0.095), 0.022, 0.019),
        ((-0.005, 0, z0 + 0.088), 0.020, 0.018),
        (( 0.035, 0, z0 + 0.078), 0.022, 0.019),
    ], segs=18)
    add_ellipsoid(bm_b, (-0.042, 0, z0 + 0.095), (0.024, 0.019, 0.022))
    add_ellipsoid(bm_b, ( 0.036, 0, z0 + 0.078), (0.023, 0.019, 0.021))
    # Proud arched neck & head facing left (-X)
    loft_tube(bm_b, [
        ((-0.042, 0, z0 + 0.095), 0.020, 0.016),
        ((-0.048, 0, z0 + 0.132), 0.015, 0.013),
        ((-0.044, 0, z0 + 0.162), 0.013, 0.011),
    ], segs=14)
    add_ellipsoid(bm_b, (-0.046, 0, z0 + 0.164), (0.014, 0.012, 0.013))
    loft_tube(bm_b, [((-0.046, 0, z0 + 0.164), 0.012, 0.011), ((-0.072, 0, z0 + 0.152), 0.007, 0.007)], segs=12)
    add_ellipsoid(bm_b, (-0.073, 0, z0 + 0.151), (0.008, 0.007, 0.007))
    for sy in (-1, 1):
        loft_tube(bm_b, [((-0.040, sy * 0.006, z0 + 0.174), 0.0035, 0.003), ((-0.044, sy * 0.007, z0 + 0.188), 0.0012, 0.0012)], segs=6)
        add_ellipsoid(bm_e, (-0.056, sy * 0.009, z0 + 0.164), (0.0028, 0.0025, 0.0028))
    # Flowing mane & wind-swept tail
    for i in range(6):
        t = i / 5.0
        loft_tube(bm_m, [((-0.038, 0, z0 + 0.172 - t * 0.068), 0.0055, 0.005),
                         ((-0.022, 0, z0 + 0.164 - t * 0.068), 0.0025, 0.0025)], segs=6)
    loft_tube(bm_m, [((0.044, 0, z0 + 0.082), 0.008, 0.007), ((0.072, 0, z0 + 0.078), 0.009, 0.007),
                     ((0.098, 0, z0 + 0.058), 0.004, 0.004)], segs=10)
    # 2 Rear legs planted firmly on granite + 2 Forelegs prancing dramatically aloft!
    for sy, x_off in [(-0.012, 0.006), (0.012, -0.008)]:
        loft_tube(bm_b, [((0.034, sy, z0 + 0.074), 0.012, 0.010),
                         ((0.044 + x_off, sy * 1.1, z0 + 0.040), 0.0075, 0.007),
                         ((0.024 + x_off, sy * 1.1, z0 + 0.004), 0.0055, 0.0055),
                         ((0.020 + x_off, sy * 1.1, z0), 0.0075, 0.0065)], segs=10)
    # Left foreleg bent high prancing, right foreleg reaching forward-down!
    loft_tube(bm_b, [((-0.040, -0.012, z0 + 0.088), 0.010, 0.009),
                     ((-0.078, -0.014, z0 + 0.076), 0.0065, 0.0065),
                     ((-0.068, -0.014, z0 + 0.046), 0.0055, 0.0055)], segs=10)
    loft_tube(bm_b, [((-0.036, 0.012, z0 + 0.088), 0.010, 0.009),
                     ((-0.066, 0.014, z0 + 0.052), 0.0065, 0.0065),
                     ((-0.088, 0.014, z0 + 0.032), 0.0055, 0.0055)], segs=10)
    objs.append(new_mesh_obj(f"{prefix}Body", bm_b, mat=mats[body_key], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Mane", bm_m, mat=mats[mane_key], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Eyes", bm_e, mat=mats["cavity_dark"], smooth=True))
    return objs


def _build_proud_horse(prefix, mats, gold_mane=True):
    horse = build_arabian_horse_mesh(mats, mats["silver"], mats["gold"] if gold_mane else mats["silver_satin"])
    _shift_objs(horse, scale=1.02, rot_z=math.pi)
    return horse


def build_d450_horse_head(mats):
    objs, z0 = make_plinth("D450Base", w=0.22, d=0.22, h=0.045, mats=mats,
                           stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_lathe("D450Post", [(0.012, 0), (0.010, 0.14)], segments=16, center=(0.0, 0.0, z0), mat=mats["bronze_dark"]))
    bm, bm_m = bmesh.new(), bmesh.new()
    loft_tube(bm, [
        (( 0.040, 0, z0 + 0.110), 0.088, 0.068),
        (( 0.055, 0, z0 + 0.240), 0.105, 0.072),
        (( 0.042, 0, z0 + 0.390), 0.092, 0.062),
        (( 0.015, 0, z0 + 0.515), 0.078, 0.054),
        ((-0.020, 0, z0 + 0.565), 0.062, 0.048),
    ], segs=22)
    add_ellipsoid(bm, (-0.015, 0, z0 + 0.525), (0.086, 0.064, 0.078))
    loft_tube(bm, [
        ((-0.025, 0, z0 + 0.535), 0.066, 0.052),
        ((-0.105, 0, z0 + 0.505), 0.048, 0.040),
        ((-0.185, 0, z0 + 0.455), 0.036, 0.032),
    ], segs=18)
    add_ellipsoid(bm, (-0.192, 0, z0 + 0.450), (0.036, 0.034, 0.034))
    for sy in (-1, 1):
        loft_tube(bm, [((0.008, sy * 0.036, z0 + 0.575), 0.018, 0.014),
                       ((0.024, sy * 0.044, z0 + 0.665), 0.006, 0.005)], segs=10)
        add_ellipsoid(bm, (-0.072, sy * 0.048, z0 + 0.535), (0.014, 0.012, 0.014))
    for i in range(10):
        t = i / 9.0
        mz = z0 + 0.575 - t * 0.36
        mx = 0.045 + math.sin(t * math.pi) * 0.045
        loft_tube(bm_m, [
            ((mx, 0, mz), 0.028, 0.024),
            ((mx + 0.055, 0, mz - 0.035), 0.024, 0.018),
            ((mx + 0.085, 0, mz - 0.075), 0.008, 0.008),
        ], segs=8)
    objs.append(new_mesh_obj("D450Head", bm, mat=mats["bronze_rich"], smooth=True))
    objs.append(new_mesh_obj("D450Mane", bm_m, mat=mats["bronze_dark"], smooth=True))
    return objs


# =====================================================================
# 4. BIG CATS: D480 (Gold Tiger), D490 (Bronze Tiger), D521/D522 (Lioness), В540 (Leopard)
# =====================================================================
def _build_tiger(prefix, mats, is_bronze=False):
    stone = "green_marble" if is_bronze else "black_granite"
    body_m = mats["tiger_bronze"] if is_bronze else mats["tiger_gold"]
    objs, z0 = make_plinth(f"{prefix}Base", w=0.34, d=0.16, h=0.024, mats=mats, stone_key=stone, sig_text="Frank Meisler")
    bm = bmesh.new()
    # Seamless low prowling muscular Bengal Tiger spine, shoulders & haunches!
    loft_tube(bm, [
        ((-0.095, 0, z0 + 0.098), 0.038, 0.036),
        ((-0.025, 0, z0 + 0.092), 0.040, 0.036),
        (( 0.045, 0, z0 + 0.084), 0.034, 0.032),
        (( 0.105, 0, z0 + 0.088), 0.040, 0.036),
        (( 0.130, 0, z0 + 0.080), 0.022, 0.022),
    ], segs=20)
    add_ellipsoid(bm, (-0.088, 0, z0 + 0.098), (0.042, 0.038, 0.038))
    add_ellipsoid(bm, ( 0.104, 0, z0 + 0.086), (0.042, 0.038, 0.038))
    add_ellipsoid(bm, (-0.125, 0, z0 + 0.118), (0.038, 0.036, 0.034))
    add_ellipsoid(bm, (-0.158, 0, z0 + 0.110), (0.024, 0.022, 0.018))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.114, sy * 0.030, z0 + 0.146), (0.011, 0.009, 0.012))
    for hx, hy, hz, kx, ky, kz, fx, fy, fz, rt in [
        (-0.078, -0.024, z0 + 0.088, -0.115, -0.032, z0 + 0.042, -0.152, -0.032, z0 + 0.010, 0.022),
        (-0.062,  0.024, z0 + 0.088, -0.045,  0.032, z0 + 0.042, -0.038,  0.032, z0 + 0.010, 0.022),
        ( 0.096, -0.024, z0 + 0.086,  0.082, -0.032, z0 + 0.042,  0.068, -0.032, z0 + 0.010, 0.024),
        ( 0.104,  0.024, z0 + 0.086,  0.135,  0.032, z0 + 0.044,  0.152,  0.032, z0 + 0.010, 0.024),
    ]:
        loft_tube(bm, [((hx, hy, hz), rt, rt * 0.85), ((kx, ky, kz), rt * 0.62, rt * 0.58), ((fx, fy, fz), rt * 0.52, rt * 0.48)], segs=12)
        add_ellipsoid(bm, (fx - 0.010, fy, z0 + 0.010), (0.022, 0.017, 0.011))
    loft_tube(bm, [
        ((0.120, 0, z0 + 0.088), 0.011, 0.011),
        ((0.175, 0, z0 + 0.105), 0.0085, 0.0085),
        ((0.205, 0, z0 + 0.145), 0.0075, 0.0075),
        ((0.185, 0, z0 + 0.178), 0.0065, 0.0065),
    ], segs=10)
    objs.append(new_mesh_obj(f"{prefix}Body", bm, mat=body_m, smooth=True))
    return objs


def _build_seated_big_cat(prefix, mats, body_key="silver_satin", stone_key="black_granite", has_collar=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.14, d=0.14, h=0.022, mats=mats, stone_key=stone_key, sig_text="Frank Meisler")
    bm = bmesh.new()
    loft_tube(bm, [
        ((0.0,  0.028, z0 + 0.028), 0.036, 0.038),
        ((0.0,  0.014, z0 + 0.095), 0.034, 0.034),
        ((0.0, -0.002, z0 + 0.165), 0.036, 0.032),
        ((0.0, -0.006, z0 + 0.215), 0.024, 0.022),
    ], segs=18)
    add_ellipsoid(bm, (0.0, 0.026, z0 + 0.032), (0.038, 0.038, 0.034))
    add_ellipsoid(bm, (0.0, -0.012, z0 + 0.240), (0.026, 0.028, 0.026))
    add_ellipsoid(bm, (0.0, -0.036, z0 + 0.232), (0.016, 0.018, 0.014))
    for sx in (-1, 1):
        add_ellipsoid(bm, (sx * 0.020, -0.008, z0 + 0.264), (0.008, 0.006, 0.010))
        loft_tube(bm, [((sx * 0.022, -0.012, z0 + 0.155), 0.014, 0.014),
                       ((sx * 0.024, -0.026, z0 + 0.075), 0.011, 0.011),
                       ((sx * 0.024, -0.032, z0 + 0.008), 0.010, 0.010)], segs=12)
        add_ellipsoid(bm, (sx * 0.024, -0.042, z0 + 0.008), (0.012, 0.016, 0.008))
        add_ellipsoid(bm, (sx * 0.032, 0.024, z0 + 0.038), (0.018, 0.030, 0.034))
    loft_tube(bm, [((0.0, 0.048, z0 + 0.018), 0.009, 0.009), ((0.046, 0.046, z0 + 0.010), 0.008, 0.008),
                   ((0.056, 0.004, z0 + 0.008), 0.007, 0.007), ((0.048, -0.024, z0 + 0.008), 0.006, 0.006)], segs=10)
    objs.append(new_mesh_obj(f"{prefix}Cat", bm, mat=mats[body_key], smooth=True))
    if has_collar:
        objs.append(make_lathe(f"{prefix}Collar", [(0.025, 0), (0.028, 0.004), (0.028, 0.012), (0.025, 0.015)],
                               segments=20, center=(0.0, -0.006, z0 + 0.198), mat=mats["gold"]))
    return objs


# =====================================================================
# 5. OWLS: D140 (Small), D340 (Medium on Post), D350 (XL on Branch), P190 (Mini on Leafy Branch)
# =====================================================================
def _build_owl(prefix, mats, style="small"):
    objs = []
    if style == "small":
        p, z0 = make_plinth(f"{prefix}Base", w=0.11, d=0.11, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
        objs.extend(p)
        owl_z, owl_s = z0 + 0.022, 1.0
    elif style == "medium":
        p, z0 = make_plinth(f"{prefix}Base", w=0.12, d=0.12, h=0.038, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
        objs.extend(p)
        objs.append(make_lathe(f"{prefix}Post", [(0.014, 0), (0.016, 0.105), (0.020, 0.115)], segments=18, center=(0, 0, z0), mat=mats["gold"]))
        owl_z, owl_s = z0 + 0.112, 1.45
    elif style == "xl":
        bm_br = bmesh.new()
        loft_tube(bm_br, [((-0.055, 0, 0.0), 0.032, 0.032), ((-0.050, 0, 0.145), 0.028, 0.028),
                          (( 0.070, 0, 0.135), 0.018, 0.018), (( 0.115, 0, 0.105), 0.008, 0.008)], segs=12)
        objs.append(new_mesh_obj(f"{prefix}Branch", bm_br, mat=mats["bronze_dark"], smooth=True))
        owl_z, owl_s = 0.156, 2.05
    else:
        p, z0 = make_plinth(f"{prefix}Base", w=0.085, d=0.065, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
        objs.extend(p)
        bm_br = bmesh.new()
        loft_tube(bm_br, [((-0.012, 0, z0), 0.007, 0.007), ((0.0, 0, z0 + 0.032), 0.006, 0.006),
                          ((0.022, 0, z0 + 0.042), 0.004, 0.004)], segs=10)
        for lx, lz, lr in [(-0.022, z0 + 0.028, 0.55), (0.024, z0 + 0.026, -0.45)]:
            add_ellipsoid(bm_br, (lx, 0, lz), (0.012, 0.004, 0.005), (0, lr, 0))
        objs.append(new_mesh_obj(f"{prefix}Branch", bm_br, mat=mats["silver_satin"], smooth=True))
        owl_z, owl_s = z0 + 0.038, 0.56

    s = owl_s
    bm_b, bm_g, bm_e = bmesh.new(), bmesh.new(), bmesh.new()
    add_ellipsoid(bm_b, (0, 0, owl_z + s * 0.072), (s * 0.044, s * 0.040, s * 0.064))
    add_ellipsoid(bm_g, (0, -s * 0.016, owl_z + s * 0.068), (s * 0.032, s * 0.028, s * 0.052))
    for sx in (-1, 1):
        add_ellipsoid(bm_b, (sx * s * 0.036, s * 0.006, owl_z + s * 0.072), (s * 0.018, s * 0.032, s * 0.056), (0, sx * 0.14, 0))
        loft_tube(bm_g, [((sx * s * 0.016, 0, owl_z + s * 0.018), s * 0.006, s * 0.006),
                         ((sx * s * 0.018, -s * 0.008, owl_z - s * 0.018), s * 0.005, s * 0.005)], segs=8)
    add_ellipsoid(bm_b, (0, s * 0.036, owl_z + s * 0.018), (s * 0.022, s * 0.014, s * 0.034), (0.45, 0, 0))
    add_ellipsoid(bm_b, (0, -s * 0.004, owl_z + s * 0.148), (s * 0.042, s * 0.038, s * 0.036))
    for sx in (-1, 1):
        loft_tube(bm_b, [((sx * s * 0.026, 0, owl_z + s * 0.172), s * 0.010, s * 0.008),
                         ((sx * s * 0.040, 0, owl_z + s * 0.194), s * 0.003, s * 0.003)], segs=8)
        add_ellipsoid(bm_g, (sx * s * 0.017, -s * 0.034, owl_z + s * 0.152), (s * 0.015, s * 0.008, s * 0.015))
        add_ellipsoid(bm_e, (sx * s * 0.017, -s * 0.041, owl_z + s * 0.152), (s * 0.008, s * 0.006, s * 0.008))
    loft_tube(bm_g, [((0, -s * 0.038, owl_z + s * 0.145), s * 0.007, s * 0.007),
                     ((0, -s * 0.052, owl_z + s * 0.130), s * 0.002, s * 0.002)], segs=8)
    objs.append(new_mesh_obj(f"{prefix}OwlBody", bm_b, mat=mats["feathers_silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}OwlGold", bm_g, mat=mats["gold"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}OwlEyes", bm_e, mat=mats["emerald_eye" if style == "mini" else "cavity_dark"], smooth=True))
    return objs


# =====================================================================
# 6. BIRDS: D070 (Falcon), D080 (Eagle on Globe), D090 (Pelican), D410/D420 (Ostriches), P070 (Mini Swan), P720 (Mini Dove)
# =====================================================================
def build_d070_falcon(mats):
    objs, z0 = make_plinth("D070Base", w=0.14, d=0.14, h=0.032, mats=mats, stone_key="beige_marble", sig_text="Frank Meisler")
    objs.append(make_lathe("D070Perch", [(0.016, 0), (0.016, 0.095)], segments=16, center=(0, 0, z0), mat=mats["gold"]))
    objs.append(make_lathe("D070Bar", [(0.012, -0.055), (0.012, 0.055)], segments=16, center=(0, 0, z0 + 0.095),
                           rot_euler=(0, math.pi / 2, 0), mat=mats["gold"]))
    pz = z0 + 0.105
    bm, bm_g = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0, pz + 0.115), (0.048, 0.042, 0.088), (-0.18, 0, 0))
    add_ellipsoid(bm, (0, -0.015, pz + 0.215), (0.028, 0.030, 0.028))
    loft_tube(bm_g, [((0, -0.042, pz + 0.216), 0.010, 0.010), ((0, -0.064, pz + 0.200), 0.003, 0.003)], segs=10)
    add_ellipsoid(bm, (0, 0.042, pz + 0.025), (0.032, 0.016, 0.075), (0.35, 0, 0))
    for sx in (-1, 1):
        loft_tube(bm_g, [((sx * 0.024, 0, pz + 0.045), 0.010, 0.010), ((sx * 0.026, -0.008, pz - 0.008), 0.008, 0.008)], segs=10)
    objs.append(new_mesh_obj("D070Body", bm, mat=mats["feathers_silver"], smooth=True))
    objs.append(new_mesh_obj("D070Gold", bm_g, mat=mats["gold"], smooth=True))
    for sx in (-1, 1):
        objs.append(_make_feathered_wing(f"D070Wing_{sx}", sx, (sx * 0.028, 0.012, pz + 0.155),
                                         span=0.180, chord=0.105, mat=mats["feathers_silver"], lift_z=0.055, droop_z=-0.065))
    return objs


def build_d080_eagle(mats):
    objs, z0 = make_plinth("D080Base", w=0.12, d=0.12, h=0.062, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm_sp = bmesh.new()
    add_ellipsoid(bm_sp, (0, 0, z0 + 0.064), (0.064, 0.064, 0.064))
    objs.append(new_mesh_obj("D080GoldOrb", bm_sp, mat=mats["gold_polished"], smooth=True))
    ez = z0 + 0.124
    bm, bm_g = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0.008, ez + 0.056), (0.040, 0.056, 0.038), (0.45, 0, 0))
    add_ellipsoid(bm, (-0.015, -0.048, ez + 0.088), (0.024, 0.028, 0.024))
    loft_tube(bm_g, [((-0.020, -0.072, ez + 0.086), 0.009, 0.009), ((-0.030, -0.094, ez + 0.072), 0.003, 0.003)], segs=10)
    add_ellipsoid(bm, (0, 0.068, ez + 0.032), (0.036, 0.052, 0.014), (-0.25, 0, 0))
    for sx in (-1, 1):
        loft_tube(bm_g, [((sx * 0.022, 0, ez + 0.032), 0.008, 0.008), ((sx * 0.026, -0.008, ez - 0.006), 0.007, 0.007)], segs=8)
    objs.append(new_mesh_obj("D080EagleBody", bm, mat=mats["feathers_bronze"], smooth=True))
    objs.append(new_mesh_obj("D080EagleGold", bm_g, mat=mats["gold"], smooth=True))
    for sx in (-1, 1):
        objs.append(_make_feathered_wing(f"D080Wing_{sx}", sx, (sx * 0.022, 0.008, ez + 0.074),
                                         span=0.195, chord=0.098, mat=mats["feathers_bronze"], lift_z=0.095, droop_z=0.012))
    return objs


def build_d090_pelican(mats):
    objs, z0 = make_plinth("D090Base", w=0.22, d=0.22, h=0.155, mats=mats, stone_key="walnut_wood", sig_text="Frank Meisler")
    bm = bmesh.new()
    pz = z0
    add_ellipsoid(bm, (0, 0.015, pz + 0.235), (0.092, 0.110, 0.135), (-0.20, 0, 0))
    # Seamless arched pelican neck + dramatic long hooked pouch-bill!
    loft_tube(bm, [((0, -0.01, pz + 0.30), 0.054, 0.052), ((0.012, -0.01, pz + 0.45), 0.036, 0.036),
                   ((0.0, -0.045, pz + 0.54), 0.042, 0.040)], segs=16)
    add_ellipsoid(bm, (0.0, -0.048, pz + 0.54), (0.044, 0.044, 0.042))
    loft_tube(bm, [((0, -0.068, pz + 0.525), 0.036, 0.026), ((-0.055, -0.155, pz + 0.395), 0.038, 0.022),
                   ((-0.115, -0.225, pz + 0.285), 0.012, 0.008)], segs=12)
    for sx in (-1, 1):
        loft_tube(bm, [((sx * 0.042, 0, pz + 0.125), 0.018, 0.018), ((sx * 0.046, 0, pz + 0.015), 0.014, 0.014)], segs=10)
        add_ellipsoid(bm, (sx * 0.046, -0.025, pz + 0.010), (0.038, 0.055, 0.012))
    objs.append(new_mesh_obj("D090PelBody", bm, mat=mats["bronze_dark"], smooth=True))
    for sx in (-1, 1):
        objs.append(_make_feathered_wing(f"D090Wing_{sx}", sx, (sx * 0.065, 0.025, pz + 0.305),
                                         span=0.315, chord=0.185, mat=mats["bronze_dark"], lift_z=0.105, droop_z=-0.195))
    return objs


def _build_ostrich(prefix, mats, is_lady=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.095, d=0.095, h=0.028, mats=mats,
                           stone_key="green_marble" if is_lady else "black_granite", sig_text="Frank Meisler")
    bm, bm_g = bmesh.new(), bmesh.new()
    loft_tube(bm, [((-0.014, 0, z0 + 0.135), 0.009, 0.009), ((-0.012, 0, z0 + 0.004), 0.0055, 0.0055)], segs=10)
    if is_lady:
        loft_tube(bm, [((0.014, 0, z0 + 0.135), 0.009, 0.009), ((0.012, 0, z0 + 0.004), 0.0055, 0.0055)], segs=10)
    else:
        loft_tube(bm, [((0.014, 0, z0 + 0.135), 0.009, 0.009), ((-0.028, 0, z0 + 0.068), 0.006, 0.006),
                       ((0.008, 0, z0 + 0.052), 0.005, 0.005)], segs=10)
        for ex in (-0.016, 0.012):
            add_ellipsoid(bm_g, (ex, -0.012, z0 + 0.014), (0.013, 0.011, 0.015))
    add_ellipsoid(bm, (0.010 if not is_lady else 0.0, 0, z0 + 0.155), (0.055 if not is_lady else 0.044, 0.036, 0.042))
    # Sculpted fanning golden ostrich tail plumes (NOT a sphere!)
    ts = 1.0 if not is_lady else -1.0
    for k in range(5):
        ang = -0.35 + k * 0.18
        loft_tube(bm_g, [((ts * 0.042, 0, z0 + 0.162), 0.008, 0.006),
                         ((ts * (0.075 + 0.01 * math.cos(ang)), 0, z0 + 0.185 + math.sin(ang) * 0.035), 0.005, 0.004),
                         ((ts * 0.088, 0, z0 + 0.175 + math.sin(ang) * 0.040), 0.002, 0.002)], segs=6)
    nx = -0.032 if not is_lady else 0.010
    loft_tube(bm, [((nx, 0, z0 + 0.172), 0.013, 0.013), ((nx - 0.010, 0, z0 + 0.228), 0.008, 0.008),
                   ((nx - 0.004, 0, z0 + 0.262), 0.007, 0.007)], segs=10)
    add_ellipsoid(bm, (nx - 0.006, 0, z0 + 0.268), (0.014, 0.010, 0.011))
    loft_tube(bm_g, [((nx - 0.018, 0, z0 + 0.266), 0.0045, 0.0045), ((nx - 0.034, 0, z0 + 0.264), 0.0018, 0.0018)], segs=8)
    if is_lady:
        _add_crown(objs, prefix, (nx - 0.006, 0, z0 + 0.278), 0.45, mats["gold"])
    objs.append(new_mesh_obj(f"{prefix}Body", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Gold", bm_g, mat=mats["gold"], smooth=True))
    return objs


def build_p070_mini_swan(mats):
    objs, z0 = make_plinth("P070Base", w=0.115, d=0.090, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm = bmesh.new()
    add_ellipsoid(bm, (0.005, 0, z0 + 0.022), (0.034, 0.022, 0.020))
    loft_tube(bm, [((0.024, 0, z0 + 0.024), 0.016, 0.016), ((0.048, 0, z0 + 0.042), 0.004, 0.006)], segs=12)
    for wy in (-1, 1):
        add_ellipsoid(bm, (0.010, wy * 0.017, z0 + 0.026), (0.028, 0.008, 0.014), (wy * 0.16, -0.22, 0))
    loft_tube(bm, [
        ((-0.020, 0, z0 + 0.024), 0.011, 0.011),
        ((-0.018, 0, z0 + 0.048), 0.0075, 0.0075),
        ((-0.014, 0, z0 + 0.072), 0.0062, 0.0062),
        ((-0.022, 0, z0 + 0.084), 0.0068, 0.0068),
        ((-0.034, 0, z0 + 0.076), 0.0045, 0.0045),
        ((-0.042, 0, z0 + 0.064), 0.0018, 0.0018),
    ], segs=12)
    objs.append(new_mesh_obj("P070Swan", bm, mat=mats["matt_black"], smooth=True))
    return objs


def build_p720_mini_dove(mats):
    objs, z0 = make_plinth("P720Base", w=0.048, d=0.048, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_beveled_box("P720Riser", (0.026, 0.026, 0.018), (0, 0, z0 + 0.009), bevel=0.002, mat=mats["black_granite"]))
    objs.append(make_dove("P720Dove", 0.056, (0, 0, z0 + 0.032), mats["gold"], raised_wings=True))
    return objs


# =====================================================================
# 7. HIPPOS: D100 (Silver Hippo + Gold Bird), D100-W (White Ceramic Hippo + Gold Bird)
# =====================================================================
def _build_hippo(prefix, mats, is_white=False):
    b_mat = mats["ceramic_white"] if is_white else mats["silver_satin"]
    bm, bm_g = bmesh.new(), bmesh.new()
    loft_tube(bm, [
        ((-0.115, 0, 0.072), 0.042, 0.044),
        ((-0.055, 0, 0.082), 0.058, 0.056),
        (( 0.015, 0, 0.084), 0.056, 0.054),
        (( 0.055, 0, 0.078), 0.044, 0.044),
    ], segs=22)
    add_ellipsoid(bm, (-0.105, 0, 0.074), (0.048, 0.048, 0.048))
    add_ellipsoid(bm, ( 0.052, 0, 0.078), (0.046, 0.044, 0.044))
    for lx, ly in [(-0.088, -0.032), (-0.088, 0.032), (0.008, -0.034), (0.008, 0.034)]:
        loft_tube(bm, [((lx, ly, 0.058), 0.024, 0.024), ((lx, ly, 0.0), 0.020, 0.020)], segs=12)
    add_ellipsoid(bm, (0.088, 0, 0.068), (0.052, 0.044, 0.022), (0, 0.14, 0))
    add_ellipsoid(bm, (0.084, 0, 0.128), (0.056, 0.044, 0.032), (0, -0.58, 0))
    for sy in (-1, 1):
        add_ellipsoid(bm, (0.042, sy * 0.036, 0.132), (0.012, 0.008, 0.014))
        add_ellipsoid(bm, (0.064, sy * 0.032, 0.136), (0.012, 0.012, 0.012))
        loft_tube(bm_g, [((0.108, sy * 0.024, 0.072), 0.006, 0.006), ((0.118, sy * 0.024, 0.102), 0.0025, 0.0025)], segs=8)
    return [
        new_mesh_obj(f"{prefix}Hippo", bm, mat=b_mat, smooth=True),
        new_mesh_obj(f"{prefix}Tusks", bm_g, mat=mats["gold"], smooth=True),
        make_dove(f"{prefix}Bird", 0.042, (-0.062, 0.0, 0.148), mats["gold"], raised_wings=False),
    ]


# =====================================================================
# 8. CAMELS: D280 (Standing Silver), D290 (Sitting Silver), D290-G (Sitting Gold)
# =====================================================================
def _build_camel(prefix, mats, sitting=False, is_gold=False):
    b_mat = mats["gold"] if is_gold else mats["silver"]
    acc_mat = mats["antique_gold"] if not is_gold else mats["gold_antique"]
    bm, bm_s = bmesh.new(), bmesh.new()
    bz = 0.062 if sitting else 0.155
    loft_tube(bm, [((-0.075, 0, bz), 0.038, 0.034), ((0.0, 0, bz + 0.010), 0.052, 0.042),
                   ((0.072, 0, bz), 0.040, 0.034)], segs=18)
    add_ellipsoid(bm, (-0.070, 0, bz), (0.040, 0.036, 0.038))
    add_ellipsoid(bm, ( 0.068, 0, bz), (0.042, 0.036, 0.038))
    add_ellipsoid(bm, (0.008, 0, bz + 0.054), (0.048, 0.036, 0.046))
    add_ellipsoid(bm_s, (0.008, 0, bz + 0.042), (0.054, 0.042, 0.036))
    for sy in (-1, 1):
        add_ellipsoid(bm_s, (0.008, sy * 0.046, bz + 0.012), (0.032, 0.012, 0.030))
    loft_tube(bm, [
        ((-0.065, 0, bz + 0.004), 0.028, 0.024),
        ((-0.118, 0, bz - 0.018), 0.022, 0.020),
        ((-0.132, 0, bz + 0.055), 0.019, 0.018),
        ((-0.128, 0, bz + 0.112), 0.018, 0.016),
    ], segs=16)
    loft_tube(bm, [((-0.128, 0, bz + 0.112), 0.020, 0.017), ((-0.168, 0, bz + 0.106), 0.013, 0.013)], segs=12)
    add_ellipsoid(bm, (-0.170, 0, bz + 0.106), (0.014, 0.013, 0.013))
    add_ellipsoid(bm_s, (-0.145, 0, bz + 0.078), (0.007, 0.007, 0.016))
    if not sitting:
        for lx, ly in [(-0.055, -0.024), (-0.055, 0.024), (0.062, -0.024), (0.062, 0.024)]:
            loft_tube(bm, [((lx, ly, bz - 0.010), 0.016, 0.016), ((lx + 0.005, ly, bz * 0.50), 0.011, 0.011),
                           ((lx - 0.005, ly, 0.0), 0.013, 0.013)], segs=10)
    else:
        for sy in (-1, 1):
            loft_tube(bm, [((-0.052, sy * 0.032, bz - 0.006), 0.016, 0.016),
                           ((-0.088, sy * 0.044, 0.014), 0.013, 0.013),
                           ((-0.025, sy * 0.042, 0.010), 0.012, 0.012)], segs=10)
            loft_tube(bm, [((0.058, sy * 0.032, bz - 0.006), 0.018, 0.018),
                           ((0.105, sy * 0.044, 0.016), 0.013, 0.013),
                           ((0.035, sy * 0.042, 0.010), 0.012, 0.012)], segs=10)
    return [
        new_mesh_obj(f"{prefix}Camel", bm, mat=b_mat, smooth=True),
        new_mesh_obj(f"{prefix}Saddle", bm_s, mat=acc_mat, smooth=True),
    ]


# =====================================================================
# 9. ELEPHANT (D200) & RHINOCEROS (D437, D437-1)
# =====================================================================
def build_d200_elephant(mats):
    objs, z0 = make_plinth("D200Base", w=0.22, d=0.14, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_g = bmesh.new(), bmesh.new()
    loft_tube(bm, [((-0.068, 0, z0 + 0.115), 0.052, 0.050), ((0.005, 0, z0 + 0.122), 0.062, 0.058),
                   ((0.072, 0, z0 + 0.108), 0.050, 0.048)], segs=22)
    add_ellipsoid(bm, (-0.066, 0, z0 + 0.116), (0.054, 0.052, 0.052))
    add_ellipsoid(bm, ( 0.070, 0, z0 + 0.106), (0.054, 0.050, 0.050))
    add_ellipsoid(bm_g, (0.010, 0, z0 + 0.132), (0.048, 0.056, 0.046))
    for lx, ly in [(-0.045, -0.034), (-0.045, 0.034), (0.060, -0.034), (0.060, 0.034)]:
        loft_tube(bm, [((lx, ly, z0 + 0.095), 0.026, 0.026), ((lx, ly, z0 + 0.002), 0.022, 0.022)], segs=12)
    add_ellipsoid(bm, (-0.092, 0, z0 + 0.132), (0.044, 0.042, 0.046))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.072, sy * 0.048, z0 + 0.132), (0.028, 0.010, 0.042), (sy * 0.25, 0, -sy * 0.35))
        loft_tube(bm_g, [((-0.112, sy * 0.020, z0 + 0.110), 0.008, 0.008),
                         ((-0.158, sy * 0.024, z0 + 0.115), 0.003, 0.003)], segs=8)
    loft_tube(bm, [
        ((-0.122, 0, z0 + 0.118), 0.022, 0.020),
        ((-0.152, 0, z0 + 0.112), 0.016, 0.015),
        ((-0.178, 0, z0 + 0.145), 0.013, 0.012),
        ((-0.188, 0, z0 + 0.188), 0.010, 0.010),
        ((-0.205, 0, z0 + 0.195), 0.007, 0.007),
    ], segs=12)
    loft_tube(bm, [((0.115, 0, z0 + 0.105), 0.008, 0.008), ((0.125, 0, z0 + 0.065), 0.005, 0.005)], segs=8)
    objs.append(new_mesh_obj("D200Body", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj("D200Gold", bm_g, mat=mats["antique_gold"], smooth=True))
    return objs


def _build_rhino(prefix, mats, gold_acc=True):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.28, d=0.14, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_a = bmesh.new(), bmesh.new()
    loft_tube(bm, [
        ((-0.088, 0, z0 + 0.095), 0.048, 0.046),
        ((-0.025, 0, z0 + 0.115), 0.058, 0.054),
        (( 0.042, 0, z0 + 0.108), 0.056, 0.052),
        (( 0.098, 0, z0 + 0.098), 0.048, 0.046),
    ], segs=22)
    add_ellipsoid(bm, (0.096, 0, z0 + 0.098), (0.052, 0.048, 0.048))
    add_ellipsoid(bm, (-0.086, 0, z0 + 0.096), (0.050, 0.046, 0.048))
    for ax in (-0.045, 0.020, 0.072):
        add_ellipsoid(bm, (ax, 0, z0 + 0.108), (0.012, 0.058, 0.056))
    loft_tube(bm, [((-0.092, 0, z0 + 0.098), 0.042, 0.038), ((-0.155, 0, z0 + 0.082), 0.032, 0.028)], segs=16)
    add_ellipsoid(bm, (-0.158, 0, z0 + 0.082), (0.032, 0.030, 0.028))
    loft_tube(bm_a, [((-0.165, 0, z0 + 0.098), 0.013, 0.012), ((-0.175, 0, z0 + 0.145), 0.004, 0.004)], segs=10)
    loft_tube(bm_a, [((-0.132, 0, z0 + 0.112), 0.009, 0.009), ((-0.136, 0, z0 + 0.132), 0.003, 0.003)], segs=8)
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.098, sy * 0.026, z0 + 0.132), (0.010, 0.007, 0.016))
    for lx, ly in [(-0.068, -0.034), (-0.068, 0.034), (0.074, -0.034), (0.074, 0.034)]:
        loft_tube(bm, [((lx, ly, z0 + 0.085), 0.024, 0.024), ((lx, ly, z0 + 0.004), 0.019, 0.019)], segs=12)
        add_ellipsoid(bm_a, (lx - 0.006, ly, z0 + 0.006), (0.021, 0.018, 0.008))
    objs.append(new_mesh_obj(f"{prefix}Body", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Horn", bm_a, mat=mats["gold" if gold_acc else "silver"], smooth=True))
    return objs


# =====================================================================
# 10. DOGS: D160, D210, D220, D470, P060/A/B/C
# =====================================================================
def build_d160_sitting_dog(mats):
    objs, z0 = make_plinth("D160Base", w=0.20, d=0.14, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_e = bmesh.new(), bmesh.new()
    loft_tube(bm, [((0.048, 0, z0 + 0.028), 0.036, 0.034), ((0.005, 0, z0 + 0.078), 0.034, 0.032),
                   ((-0.028, 0, z0 + 0.118), 0.028, 0.026)], segs=18)
    add_ellipsoid(bm, (0.048, 0, z0 + 0.032), (0.038, 0.036, 0.034))
    add_ellipsoid(bm, (-0.042, 0, z0 + 0.132), (0.034, 0.030, 0.030))
    add_ellipsoid(bm, (-0.082, 0, z0 + 0.122), (0.028, 0.022, 0.022))
    for sy in (-1, 1):
        add_ellipsoid(bm_e, (-0.028, sy * 0.034, z0 + 0.105), (0.022, 0.012, 0.046), (sy * 0.18, 0, 0))
        loft_tube(bm, [((-0.024, sy * 0.022, z0 + 0.082), 0.014, 0.014), ((-0.028, sy * 0.024, z0 + 0.010), 0.011, 0.011)], segs=10)
        add_ellipsoid(bm, (-0.038, sy * 0.024, z0 + 0.008), (0.018, 0.012, 0.009))
        add_ellipsoid(bm, (0.046, sy * 0.028, z0 + 0.036), (0.028, 0.022, 0.030))
    loft_tube(bm, [((0.068, 0, z0 + 0.024), 0.008, 0.008), ((0.115, 0, z0 + 0.010), 0.005, 0.005)], segs=8)
    objs.append(new_mesh_obj("D160Dog", bm, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("D160Ears", bm_e, mat=mats["bronze_dark"], smooth=True))
    return objs


def build_d210_poodle(mats):
    objs, z0 = make_plinth("D210Base", w=0.20, d=0.12, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_f, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    loft_tube(bm, [((-0.025, 0, z0 + 0.110), 0.036, 0.032), ((0.042, 0, z0 + 0.105), 0.026, 0.024)], segs=16)
    add_ellipsoid(bm, (0.042, 0, z0 + 0.105), (0.028, 0.025, 0.026))  # seamless rounded poodle rump!
    add_ellipsoid(bm_f, (-0.022, 0, z0 + 0.122), (0.044, 0.038, 0.046))
    add_ellipsoid(bm_f, (-0.046, 0, z0 + 0.186), (0.032, 0.028, 0.028))
    add_ellipsoid(bm, (-0.082, 0, z0 + 0.172), (0.024, 0.014, 0.014))
    add_ellipsoid(bm_g, (-0.052, 0, z0 + 0.152), (0.024, 0.022, 0.008))
    add_ellipsoid(bm_g, (-0.068, 0, z0 + 0.132), (0.008, 0.005, 0.010))
    for lx, ly in [(-0.032, -0.020), (-0.032, 0.020), (0.048, -0.020), (0.048, 0.020)]:
        loft_tube(bm, [((lx, ly, z0 + 0.102), 0.011, 0.011), ((lx + 0.008, ly, z0 + 0.006), 0.007, 0.007)], segs=10)
        add_ellipsoid(bm_f, (lx + 0.005, ly, z0 + 0.032), (0.013, 0.013, 0.014))
    # Tail rooted cleanly INSIDE rounded poodle rump (ZERO gap!)
    loft_tube(bm, [((0.054, 0, z0 + 0.112), 0.0065, 0.0065), ((0.072, 0, z0 + 0.148), 0.005, 0.005)], segs=8)
    add_ellipsoid(bm_f, (0.076, 0, z0 + 0.154), (0.015, 0.015, 0.015))
    objs.append(new_mesh_obj("D210Body", bm, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("D210Fluff", bm_f, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj("D210Gold", bm_g, mat=mats["gold"], smooth=True))
    return objs


def build_d220_bulldog(mats):
    objs, z0 = make_plinth("D220Base", w=0.22, d=0.14, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm = bmesh.new()
    loft_tube(bm, [((0.045, 0, z0 + 0.040), 0.048, 0.046), ((-0.005, 0, z0 + 0.088), 0.054, 0.050),
                   ((-0.040, 0, z0 + 0.132), 0.046, 0.044)], segs=20)
    add_ellipsoid(bm, (0.044, 0, z0 + 0.042), (0.050, 0.046, 0.044))
    add_ellipsoid(bm, (-0.058, 0, z0 + 0.142), (0.046, 0.048, 0.044))
    add_ellipsoid(bm, (-0.092, 0, z0 + 0.128), (0.024, 0.034, 0.024))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.045, sy * 0.042, z0 + 0.168), (0.014, 0.012, 0.014))
        loft_tube(bm, [((-0.032, sy * 0.034, z0 + 0.088), 0.020, 0.020), ((-0.040, sy * 0.036, z0 + 0.012), 0.016, 0.016)], segs=12)
        add_ellipsoid(bm, (-0.050, sy * 0.036, z0 + 0.010), (0.020, 0.016, 0.010))
        add_ellipsoid(bm, (0.045, sy * 0.036, z0 + 0.038), (0.032, 0.024, 0.032))
    objs.append(new_mesh_obj("D220Bulldog", bm, mat=mats["antique_silver"], smooth=True))
    return objs


def build_d470_playful_dog(mats):
    objs, z0 = make_plinth("D470Base", w=0.20, d=0.12, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm, bm_s = bmesh.new(), bmesh.new()
    # Seamless golden playful curly dog resting hindquarters solidly on green marble & batting silver soccer ball!
    loft_tube(bm, [((-0.068, 0, z0 + 0.032), 0.028, 0.026), ((-0.010, 0, z0 + 0.040), 0.032, 0.028),
                   (( 0.032, 0, z0 + 0.052), 0.028, 0.026)], segs=18)
    add_ellipsoid(bm, (-0.064, 0, z0 + 0.030), (0.032, 0.028, 0.028))
    add_ellipsoid(bm, ( 0.032, 0, z0 + 0.054), (0.028, 0.026, 0.028))
    add_ellipsoid(bm, ( 0.042, 0, z0 + 0.088), (0.026, 0.024, 0.026))
    add_ellipsoid(bm, ( 0.068, 0, z0 + 0.088), (0.018, 0.015, 0.014))
    for sy in (-1, 1):
        add_ellipsoid(bm, (0.034, sy * 0.024, z0 + 0.082), (0.014, 0.010, 0.022))
        add_ellipsoid(bm, (-0.054, sy * 0.024, z0 + 0.018), (0.024, 0.016, 0.018))  # planted hind haunches!
    loft_tube(bm, [((-0.086, 0, z0 + 0.036), 0.008, 0.008), ((-0.105, 0, z0 + 0.056), 0.005, 0.005)], segs=8)
    loft_tube(bm, [((0.028, -0.016, z0 + 0.042), 0.012, 0.012), ((0.072, -0.014, z0 + 0.036), 0.010, 0.010)], segs=10)
    loft_tube(bm, [((0.026,  0.016, z0 + 0.040), 0.012, 0.012), ((0.062,  0.016, z0 + 0.010), 0.010, 0.010)], segs=10)
    add_ellipsoid(bm_s, (0.076, -0.012, z0 + 0.018), (0.018, 0.018, 0.018))
    objs.append(new_mesh_obj("D470Pup", bm, mat=mats["antique_gold"], smooth=True))
    objs.append(new_mesh_obj("D470Ball", bm_s, mat=mats["silver"], smooth=True))
    return objs


def _build_mini_dog(prefix, mats, body_key="gold"):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.090, d=0.060, h=0.020, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_b = bmesh.new(), bmesh.new()
    # Seamless seated Mini Dog with rounded haunches, planted hind paws, rooted curved tail & silver ball!
    loft_tube(bm, [((0.020, 0, z0 + 0.018), 0.013, 0.012), ((0.000, 0, z0 + 0.034), 0.012, 0.011),
                   ((-0.014, 0, z0 + 0.048), 0.011, 0.010)], segs=16)
    add_ellipsoid(bm, (0.020, 0, z0 + 0.018), (0.014, 0.013, 0.014))
    add_ellipsoid(bm, (-0.014, 0, z0 + 0.046), (0.012, 0.011, 0.012))
    add_ellipsoid(bm, (-0.016, 0, z0 + 0.060), (0.012, 0.011, 0.011))
    add_ellipsoid(bm, (-0.028, 0, z0 + 0.058), (0.009, 0.007, 0.006))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.010, sy * 0.011, z0 + 0.056), (0.006, 0.004, 0.011))
        add_ellipsoid(bm, ( 0.018, sy * 0.012, z0 + 0.014), (0.012, 0.008, 0.012))  # tucked hind haunch!
        add_ellipsoid(bm, ( 0.006, sy * 0.012, z0 + 0.005), (0.010, 0.006, 0.005))  # planted hind paw!
        loft_tube(bm, [((-0.010, sy * 0.008, z0 + 0.036), 0.005, 0.005),
                       ((-0.026 if sy < 0 else -0.012, sy * 0.009, z0 + 0.005), 0.0045, 0.0045)], segs=8)
    # Tail rooted cleanly INSIDE rounded rump (ZERO floating gap!)
    loft_tube(bm, [((0.026, 0, z0 + 0.018), 0.004, 0.004), ((0.042, 0, z0 + 0.024), 0.0032, 0.0032),
                   ((0.048, 0, z0 + 0.038), 0.0025, 0.0025)], segs=8)
    add_ellipsoid(bm_b, (-0.034, -0.006, z0 + 0.009), (0.009, 0.009, 0.009))
    objs.append(new_mesh_obj(f"{prefix}Dog", bm, mat=mats[body_key], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Ball", bm_b, mat=mats["silver"], smooth=True))
    return objs


# =====================================================================
# 11. CATS: D400 (Cat & Mouse on Stool), D460 (Gray Cat on Books), P200 (Cat & Aquarium)
# =====================================================================
def build_d400_cat_mouse(mats):
    objs, z0 = make_plinth("D400Base", w=0.21, d=0.13, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_lathe("D400StoolTop", [(0.028, 0), (0.028, 0.008)], segments=20, center=(-0.032, 0, z0 + 0.072), mat=mats["gold"], smooth=False))
    for a in (0.3, 2.4, 4.5):
        bm_l = bmesh.new()
        loft_tube(bm_l, [((-0.032 + math.cos(a) * 0.016, math.sin(a) * 0.016, z0 + 0.072), 0.0045, 0.0045),
                         ((-0.032 + math.cos(a) * 0.026, math.sin(a) * 0.026, z0), 0.0042, 0.0042)], segs=8)
        objs.append(new_mesh_obj(f"D400SL_{a:.1f}", bm_l, mat=mats["gold"], smooth=True))
    # Crouched silver cat standing SOLIDLY ON the golden stool with 4 articulated legs & seamlessly rooted curved tail!
    bm_c = bmesh.new()
    cz = z0 + 0.080
    loft_tube(bm_c, [((-0.056, 0, cz + 0.036), 0.021, 0.019), ((-0.020, 0, cz + 0.044), 0.023, 0.020),
                     (( 0.014, 0, cz + 0.042), 0.021, 0.019)], segs=16)
    add_ellipsoid(bm_c, (-0.052, 0, cz + 0.036), (0.022, 0.020, 0.020))
    add_ellipsoid(bm_c, ( 0.014, 0, cz + 0.042), (0.022, 0.020, 0.020))
    add_ellipsoid(bm_c, (-0.072, 0, cz + 0.034), (0.021, 0.020, 0.019))
    for sy in (-1, 1):
        add_ellipsoid(bm_c, (-0.068, sy * 0.014, cz + 0.054), (0.007, 0.005, 0.012))
        # Hind legs crouched solidly onto golden stool top!
        loft_tube(bm_c, [(( 0.006, sy * 0.014, cz + 0.038), 0.010, 0.010),
                         ((-0.014, sy * 0.014, cz + 0.004), 0.008, 0.008)], segs=10)
    # Right foreleg bracing on stool front edge, left foreleg reaching playfully down toward mouse!
    loft_tube(bm_c, [((-0.046,  0.014, cz + 0.032), 0.009, 0.009), ((-0.042,  0.014, cz + 0.002), 0.007, 0.007)], segs=10)
    loft_tube(bm_c, [((-0.048, -0.014, cz + 0.032), 0.009, 0.009), ((-0.082, -0.018, cz + 0.006), 0.007, 0.007)], segs=10)
    # Curved cat tail rooted cleanly inside rump!
    loft_tube(bm_c, [((0.026, 0, cz + 0.044), 0.007, 0.007), ((0.062, 0, cz + 0.052), 0.006, 0.006),
                     ((0.090, 0, cz + 0.074), 0.005, 0.005)], segs=8)
    objs.append(new_mesh_obj("D400Cat", bm_c, mat=mats["silver_satin"], smooth=True))
    bm_m = bmesh.new()
    add_ellipsoid(bm_m, (0.068, -0.015, z0 + 0.014), (0.012, 0.010, 0.015))
    add_ellipsoid(bm_m, (0.068, -0.018, z0 + 0.030), (0.009, 0.008, 0.009))
    for sy in (-1, 1):
        add_ellipsoid(bm_m, (0.068, -0.014 + sy * 0.008, z0 + 0.039), (0.005, 0.003, 0.006))
    objs.append(new_mesh_obj("D400Mouse", bm_m, mat=mats["gold"], smooth=True))
    return objs


def build_d460_gray_cat(mats):
    objs, z0 = make_plinth("D460Base", w=0.18, d=0.11, h=0.020, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.append(make_beveled_box("D460Book", (0.054, 0.042, 0.016), (-0.052, -0.012, z0 + 0.008), bevel=0.002, mat=mats["gold_antique"]))
    bm = bmesh.new()
    # Seamless reclining sleek bronze/grey cat resting paw on books with rounded haunches, neck & tail!
    loft_tube(bm, [((-0.022, 0, z0 + 0.032), 0.026, 0.024), ((0.024, 0, z0 + 0.030), 0.028, 0.025),
                   ((0.058, 0, z0 + 0.024), 0.024, 0.022)], segs=18)
    add_ellipsoid(bm, (-0.022, 0, z0 + 0.032), (0.028, 0.026, 0.026))
    add_ellipsoid(bm, ( 0.054, 0, z0 + 0.024), (0.028, 0.026, 0.024))
    loft_tube(bm, [((-0.024, 0, z0 + 0.042), 0.020, 0.018), ((-0.026, 0, z0 + 0.072), 0.018, 0.017)], segs=14)
    add_ellipsoid(bm, (-0.028, 0, z0 + 0.084), (0.023, 0.023, 0.022))
    add_ellipsoid(bm, (-0.046, 0, z0 + 0.080), (0.012, 0.013, 0.010))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.024, sy * 0.016, z0 + 0.106), (0.007, 0.005, 0.012))
    # Front paws (left resting on books, right tucked forward) + curled hind haunches & tail!
    loft_tube(bm, [((-0.026, -0.016, z0 + 0.028), 0.011, 0.011), ((-0.056, -0.014, z0 + 0.022), 0.009, 0.009)], segs=10)
    loft_tube(bm, [((-0.022,  0.016, z0 + 0.026), 0.011, 0.011), ((-0.042,  0.022, z0 + 0.008), 0.009, 0.009)], segs=10)
    loft_tube(bm, [((0.068, 0, z0 + 0.018), 0.007, 0.007), ((0.078, -0.028, z0 + 0.008), 0.006, 0.006),
                   ((0.042, -0.036, z0 + 0.007), 0.005, 0.005)], segs=8)
    objs.append(new_mesh_obj("D460Cat", bm, mat=mats["bronze_dark"], smooth=True))
    objs.append(make_lathe("D460Collar", [(0.020, 0), (0.023, 0.007)], segments=18, center=(-0.025, 0, z0 + 0.058), mat=mats["gold"]))
    return objs


def build_p200_cat_aquarium(mats):
    objs, z0 = make_plinth("P200Base", w=0.145, d=0.080, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_lathe("P200Col", [(0.020, 0), (0.014, 0.012), (0.012, 0.068), (0.022, 0.078)], segments=18,
                           center=(-0.036, 0, z0), mat=mats["gold"]))
    objs.append(make_beveled_box("P200Tank", (0.044, 0.044, 0.048), (-0.036, 0, z0 + 0.102), bevel=0.002, mat=mats["crystal_glass"]))
    bm_f = bmesh.new()
    add_ellipsoid(bm_f, (-0.036, 0, z0 + 0.102), (0.014, 0.005, 0.009))
    objs.append(new_mesh_obj("P200Fish", bm_f, mat=mats["gold"], smooth=True))
    # Seamless curious cat rearing up gracefully on hind legs peering into crystal fish tank!
    bm_c = bmesh.new()
    loft_tube(bm_c, [((0.036, 0, z0 + 0.036), 0.018, 0.016), ((0.022, 0, z0 + 0.072), 0.016, 0.015),
                     ((0.008, 0, z0 + 0.102), 0.015, 0.014)], segs=16)
    add_ellipsoid(bm_c, (0.036, 0, z0 + 0.038), (0.019, 0.017, 0.018))
    add_ellipsoid(bm_c, (0.008, 0, z0 + 0.102), (0.016, 0.015, 0.015))
    add_ellipsoid(bm_c, (0.002, 0, z0 + 0.122), (0.016, 0.015, 0.015))
    add_ellipsoid(bm_c, (-0.011, 0, z0 + 0.119), (0.009, 0.009, 0.008))
    for sy in (-1, 1):
        add_ellipsoid(bm_c, (0.004, sy * 0.011, z0 + 0.138), (0.005, 0.004, 0.008))
        loft_tube(bm_c, [((0.036, sy * 0.012, z0 + 0.036), 0.009, 0.009), ((0.042, sy * 0.012, z0 + 0.018), 0.007, 0.007),
                         ((0.034, sy * 0.012, z0 + 0.002), 0.006, 0.006)], segs=8)
        loft_tube(bm_c, [((0.006, sy * 0.012, z0 + 0.100), 0.006, 0.006), ((-0.014, sy * 0.012, z0 + 0.098), 0.005, 0.005)], segs=8)
    loft_tube(bm_c, [((0.044, 0, z0 + 0.038), 0.0055, 0.0055), ((0.062, 0, z0 + 0.026), 0.0048, 0.0048),
                     ((0.072, 0, z0 + 0.012), 0.0040, 0.0040)], segs=8)
    objs.append(new_mesh_obj("P200Cat", bm_c, mat=mats["bronze_dark"], smooth=True))
    objs.append(make_lathe("P200Collar", [(0.013, 0), (0.015, 0.005)], segments=16, center=(0.005, 0, z0 + 0.108), mat=mats["gold"]))
    return objs


# =====================================================================
# 12. GOAT (D270) & RAM (D270-1)
# =====================================================================
def _build_goat_or_ram(prefix, mats, is_ram=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.28, d=0.13, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_h = bmesh.new(), bmesh.new()
    loft_tube(bm, [((-0.072, 0, z0 + 0.118), 0.044, 0.040), ((0.0, 0, z0 + 0.114), 0.048, 0.042),
                   ((0.076, 0, z0 + 0.116), 0.044, 0.038)], segs=20)
    add_ellipsoid(bm, (-0.070, 0, z0 + 0.118), (0.046, 0.042, 0.044))
    add_ellipsoid(bm, ( 0.074, 0, z0 + 0.116), (0.046, 0.042, 0.044))
    loft_tube(bm, [((-0.072, 0, z0 + 0.145), 0.032, 0.028), ((-0.125, 0, z0 + 0.122), 0.022, 0.020)], segs=16)
    add_ellipsoid(bm, (-0.128, 0, z0 + 0.120), (0.022, 0.020, 0.019))
    for sy in (-1, 1):
        if is_ram:
            loft_tube(bm_h, [((-0.088, sy * 0.018, z0 + 0.172), 0.015, 0.015), ((-0.068, sy * 0.042, z0 + 0.215), 0.013, 0.013),
                             ((-0.032, sy * 0.052, z0 + 0.185), 0.011, 0.011), ((-0.052, sy * 0.058, z0 + 0.142), 0.008, 0.008),
                             ((-0.082, sy * 0.055, z0 + 0.155), 0.004, 0.004)], segs=10)
        else:
            loft_tube(bm_h, [((-0.085, sy * 0.016, z0 + 0.172), 0.012, 0.012), ((-0.052, sy * 0.036, z0 + 0.205), 0.009, 0.009),
                             ((-0.015, sy * 0.042, z0 + 0.190), 0.004, 0.004)], segs=10)
    for lx, ly in [(-0.062, -0.026), (-0.062, 0.026), (0.068, -0.026), (0.068, 0.026)]:
        loft_tube(bm, [((lx, ly, z0 + 0.095), 0.018, 0.018), ((lx - 0.008, ly, z0 + 0.020), 0.012, 0.012)], segs=10)
        loft_tube(bm_h, [((lx - 0.008, ly, z0 + 0.022), 0.013, 0.013), ((lx - 0.012, ly, z0), 0.016, 0.014)], segs=10)
    objs.append(new_mesh_obj(f"{prefix}Body", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Horns", bm_h, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 13. DOLPHINS: D300 (Single Dolphin Seated Flush on Tower), D301 (Dolphin Reef Connected!)
# =====================================================================
def _make_dolphin_bm(center, scale=1.0, rot_euler=(0, 0, 0)):
    bm = bmesh.new()
    s = scale
    loft_tube(bm, [
        ((-s * 0.105, 0, s * 0.018), s * 0.006, s * 0.005),
        ((-s * 0.075, 0, s * 0.024), s * 0.014, s * 0.012),
        ((-s * 0.025, 0, s * 0.020), s * 0.026, s * 0.024),
        (( s * 0.032, 0, s * 0.032), s * 0.022, s * 0.020),
        (( s * 0.078, 0, s * 0.065), s * 0.011, s * 0.010),
        (( s * 0.095, 0, s * 0.092), s * 0.006, s * 0.006),
    ], segs=16)
    add_ellipsoid(bm, (s * 0.005, 0, s * 0.048), (s * 0.022, s * 0.005, s * 0.018), (0, -0.45, 0))
    for sy in (-1, 1):
        add_ellipsoid(bm, (-s * 0.018, sy * s * 0.028, s * 0.004), (s * 0.014, s * 0.022, s * 0.005), (sy * 0.35, 0, -sy * 0.45))
        add_ellipsoid(bm, (s * 0.098, sy * s * 0.018, s * 0.096), (s * 0.012, s * 0.024, s * 0.005), (0, 0.35, sy * 0.35))
    m = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def build_d300_dolphin(mats):
    objs, z0 = make_plinth("D300Base", w=0.075, d=0.075, h=0.095, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Sculpted silver swivel collar joining dolphin belly SOLIDLY to top of black granite tower!
    objs.append(make_lathe("D300Pin", [(0.018, 0), (0.012, 0.014), (0.016, 0.024)], segments=16, center=(0, 0, z0), mat=mats["silver_satin"]))
    bm = _make_dolphin_bm((0.0, 0, z0 + 0.014), scale=1.05)
    objs.append(new_mesh_obj("D300Dolphin", bm, mat=mats["silver"], smooth=True))
    return objs


def build_d301_dolphin_reef(mats):
    objs, z0 = make_plinth("D301Base", w=0.14, d=0.14, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm_rf = bmesh.new()
    for rx, ry, rh in [(0, 0, 0.118), (-0.032, -0.012, 0.075), (0.034, 0.010, 0.082)]:
        loft_tube(bm_rf, [((rx, ry, z0), 0.028, 0.028), ((rx * 0.5, ry * 0.5, z0 + rh), 0.016, 0.016)], segs=12)
    objs.append(new_mesh_obj("D301Reef", bm_rf, mat=mats["bronze_rich"], smooth=True))
    # Lower dolphin seated flush INTO top of coral reef, upper dolphin belly resting cleanly ON lower dolphin's dorsal crest!
    objs.append(new_mesh_obj("D301Dol1", _make_dolphin_bm((-0.008, 0, z0 + 0.104), 0.72), mat=mats["silver_satin"], smooth=True))
    objs.append(new_mesh_obj("D301Dol2", _make_dolphin_bm((0.004, 0, z0 + 0.144), 0.88, (0, -0.14, 0)), mat=mats["silver"], smooth=True))
    return objs


# =====================================================================
# 14. PRIMATES & BEAR: D430..D436
# =====================================================================
def _build_monkey(prefix, mats, gesture="cigar"):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.105, d=0.105, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm, bm_g = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0.006, z0 + 0.052), (0.034, 0.028, 0.042))
    add_ellipsoid(bm, (0, -0.002, z0 + 0.102), (0.024, 0.024, 0.025))
    add_ellipsoid(bm, (0, -0.022, z0 + 0.095), (0.016, 0.014, 0.013))
    for sx in (-1, 1):
        add_ellipsoid(bm, (sx * 0.025, 0, z0 + 0.104), (0.009, 0.006, 0.011))
        loft_tube(bm, [((sx * 0.020, 0.006, z0 + 0.022), 0.013, 0.013),
                       ((sx * 0.038, -0.022, z0 + 0.028), 0.011, 0.011),
                       ((sx * 0.018, -0.036, z0 + 0.008), 0.010, 0.010)], segs=10)
    if gesture == "see":
        for sx in (-1, 1):
            loft_tube(bm, [((sx * 0.032, 0, z0 + 0.075), 0.010, 0.010), ((sx * 0.048, -0.015, z0 + 0.095), 0.009, 0.009),
                           ((sx * 0.014, -0.024, z0 + 0.108), 0.009, 0.009)], segs=8)
    elif gesture == "hear":
        for sx in (-1, 1):
            loft_tube(bm, [((sx * 0.032, 0, z0 + 0.075), 0.010, 0.010), ((sx * 0.054, -0.008, z0 + 0.088), 0.009, 0.009),
                           ((sx * 0.032, 0.0, z0 + 0.104), 0.009, 0.009)], segs=8)
    elif gesture == "speak":
        for sx in (-1, 1):
            loft_tube(bm, [((sx * 0.032, 0, z0 + 0.075), 0.010, 0.010), ((sx * 0.046, -0.016, z0 + 0.082), 0.009, 0.009),
                           ((sx * 0.012, -0.028, z0 + 0.092), 0.009, 0.009)], segs=8)
    else:
        for sx in (-1, 1):
            loft_tube(bm, [((sx * 0.032, 0, z0 + 0.075), 0.010, 0.010), ((sx * 0.042, -0.018, z0 + 0.055), 0.009, 0.009),
                           ((sx * 0.014, -0.026, z0 + 0.052), 0.009, 0.009)], segs=8)
        objs.append(make_lathe(f"{prefix}Hat", [(0.038, 0), (0.038, 0.005), (0.024, 0.007), (0.021, 0.026), (0.0, 0.028)],
                               segments=22, center=(0, -0.002, z0 + 0.120), mat=mats["antique_gold"]))
        loft_tube(bm_g, [((-0.008, -0.030, z0 + 0.094), 0.0035, 0.0035), ((-0.032, -0.044, z0 + 0.092), 0.0030, 0.0030)], segs=8)
    if gesture in ("see", "hear", "speak"):
        loft_tube(bm_g, [((-0.024, -0.038, z0 + 0.008), 0.005, 0.005), ((0.0, -0.042, z0 + 0.014), 0.007, 0.007),
                         ((0.024, -0.038, z0 + 0.008), 0.004, 0.004)], segs=8)
    objs.append(new_mesh_obj(f"{prefix}Chimp", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Gold", bm_g, mat=mats["gold"], smooth=True))
    return objs


def build_d434_motherhood(mats):
    objs, z0 = make_plinth("D434Base", w=0.16, d=0.14, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Golden sculpted tree stump anchoring Mother Orangutan solidly to the granite plinth!
    objs.append(make_lathe("D434Stump", [(0.044, 0), (0.036, 0.025), (0.038, 0.068), (0.0, 0.068)],
                           segments=16, center=(0.006, 0.012, z0), mat=mats["antique_gold"]))
    bm, bm_g = bmesh.new(), bmesh.new()
    # Mother Orangutan seated solidly on golden stump with bent legs resting on plinth + cradling silver baby!
    add_ellipsoid(bm, (0.010, 0.010, z0 + 0.105), (0.054, 0.046, 0.064))
    add_ellipsoid(bm, (0.005, 0.0, z0 + 0.188), (0.036, 0.034, 0.038))
    add_ellipsoid(bm, (0.004, -0.026, z0 + 0.180), (0.022, 0.018, 0.018))  # expressive orangutan muzzle!
    for sx in (-1, 1):
        loft_tube(bm, [((0.010 + sx * 0.028, 0.006, z0 + 0.065), 0.020, 0.020),
                       ((0.010 + sx * 0.048, -0.032, z0 + 0.048), 0.016, 0.016),
                       ((0.010 + sx * 0.026, -0.042, z0 + 0.008), 0.014, 0.014)], segs=10)
    loft_tube(bm, [((0.042, 0, z0 + 0.145), 0.018, 0.018), ((0.052, -0.038, z0 + 0.115), 0.016, 0.016),
                   ((-0.012, -0.048, z0 + 0.125), 0.015, 0.015)], segs=10)
    loft_tube(bm, [((-0.042, 0, z0 + 0.145), 0.018, 0.018), ((-0.075, -0.022, z0 + 0.115), 0.015, 0.015)], segs=10)
    add_ellipsoid(bm_g, (-0.088, -0.024, z0 + 0.122), (0.018, 0.018, 0.026))
    bm_b = bmesh.new()
    add_ellipsoid(bm_b, (-0.016, -0.036, z0 + 0.135), (0.022, 0.020, 0.026))
    add_ellipsoid(bm_b, (-0.022, -0.040, z0 + 0.166), (0.017, 0.017, 0.017))
    loft_tube(bm_b, [((-0.006, -0.036, z0 + 0.148), 0.007, 0.007), ((0.018, -0.028, z0 + 0.156), 0.006, 0.006)], segs=8)
    objs.append(new_mesh_obj("D434Mom", bm, mat=mats["bronze_rich"], smooth=True))
    objs.append(new_mesh_obj("D434Baby", bm_b, mat=mats["silver_satin"], smooth=True))
    objs.append(new_mesh_obj("D434Pine", bm_g, mat=mats["gold"], smooth=True))
    return objs


def build_d435_bear(mats):
    objs, z0 = make_plinth("D435Base", w=0.20, d=0.16, h=0.024, mats=mats, stone_key="white_marble", sig_text="Frank Meisler")
    objs.append(make_beveled_box("D435Board", (0.165, 0.056, 0.008), (0, 0, z0 + 0.012), bevel=0.003, mat=mats["gold"]))
    bm = bmesh.new()
    bz = z0 + 0.016
    add_ellipsoid(bm, (0, 0, bz + 0.145), (0.056, 0.046, 0.082))
    add_ellipsoid(bm, (0, -0.006, bz + 0.245), (0.042, 0.040, 0.040))
    add_ellipsoid(bm, (0, -0.042, bz + 0.236), (0.022, 0.024, 0.018))
    for sx in (-1, 1):
        add_ellipsoid(bm, (sx * 0.030, 0, bz + 0.278), (0.012, 0.009, 0.012))
        loft_tube(bm, [((sx * 0.028, 0, bz + 0.075), 0.022, 0.022), ((sx * 0.032, 0, bz + 0.004), 0.018, 0.018)], segs=12)
        add_ellipsoid(bm, (sx * 0.032, -0.010, bz + 0.008), (0.018, 0.026, 0.010))
        loft_tube(bm, [((sx * 0.048, 0, bz + 0.185), 0.018, 0.018), ((sx * 0.072, -0.018, bz + 0.145), 0.015, 0.015)], segs=10)
    objs.append(new_mesh_obj("D435Bear", bm, mat=mats["antique_silver"], smooth=True))
    return objs


def build_d436_swinging_chimp(mats):
    objs, z0 = make_plinth("D436Base", w=0.14, d=0.14, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm = bmesh.new()
    # Forked sculpted silver tree trunk + branches!
    loft_tube(bm, [((0.0, 0, z0), 0.028, 0.028), ((-0.010, 0, z0 + 0.145), 0.016, 0.016),
                   ((-0.015, 0, z0 + 0.225), 0.012, 0.012), ((0.068, 0, z0 + 0.245), 0.007, 0.007)], segs=12)
    loft_tube(bm, [((-0.010, 0, z0 + 0.185), 0.011, 0.011), ((-0.055, 0, z0 + 0.255), 0.006, 0.006)], segs=10)
    # Fully articulated playful Chimpanzee swinging by both arms from the right branch with bent kicking legs!
    cx, cz = 0.058, z0 + 0.132
    add_ellipsoid(bm, (cx, 0, cz), (0.022, 0.020, 0.030))
    add_ellipsoid(bm, (cx - 0.004, -0.006, cz + 0.038), (0.017, 0.017, 0.017))
    add_ellipsoid(bm, (cx - 0.010, -0.020, cz + 0.034), (0.010, 0.010, 0.009))
    for sy in (-1, 1):
        add_ellipsoid(bm, (cx - 0.004 + sy * 0.016, -0.004, cz + 0.040), (0.005, 0.004, 0.007))
    # Left & right arms reaching up gripping the overhead branch!
    loft_tube(bm, [((cx - 0.018, 0, cz + 0.022), 0.008, 0.008), ((cx - 0.024, 0, z0 + 0.205), 0.007, 0.007),
                   ((0.032, 0, z0 + 0.236), 0.007, 0.007)], segs=8)
    loft_tube(bm, [((cx + 0.018, 0, cz + 0.022), 0.008, 0.008), ((cx + 0.026, 0, z0 + 0.205), 0.007, 0.007),
                   ((0.064, 0, z0 + 0.244), 0.007, 0.007)], segs=8)
    # Bent swinging chimp legs!
    for sx, kx, kz in [(-0.012, -0.022, -0.048), (0.012, 0.026, -0.052)]:
        loft_tube(bm, [((cx + sx, 0, cz - 0.024), 0.009, 0.009),
                       ((cx + kx, -0.016, cz + kz * 0.6), 0.008, 0.008),
                       ((cx + sx * 0.5, -0.006, cz + kz), 0.007, 0.007)], segs=8)
    objs.append(new_mesh_obj("D436TreeChimp", bm, mat=mats["silver"], smooth=True))
    objs.append(make_dove("D436Bird1", 0.032, (-0.055, 0, z0 + 0.268), mats["gold"], raised_wings=False))
    objs.append(make_dove("D436Bird2", 0.026, (0.066, 0, z0 + 0.258), mats["gold"], raised_wings=False))
    return objs


# =====================================================================
# 15. RABBIT (D150), DRAGON (D530), SCORPION (D500)
# =====================================================================
def build_d150_rabbit(mats):
    objs, z0 = make_plinth("D150Base", w=0.14, d=0.13, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    bm, bm_g = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0.005, z0 + 0.068), (0.038, 0.036, 0.058))
    add_ellipsoid(bm, (0, -0.002, z0 + 0.136), (0.026, 0.028, 0.026))
    for sx in (-1, 1):
        loft_tube(bm, [((sx * 0.012, 0, z0 + 0.156), 0.009, 0.006), ((sx * 0.022, 0, z0 + 0.205), 0.006, 0.004)], segs=10)
        add_ellipsoid(bm, (sx * 0.018, -0.022, z0 + 0.010), (0.014, 0.026, 0.010))
        loft_tube(bm, [((sx * 0.032, -0.006, z0 + 0.095), 0.009, 0.009), ((sx * 0.018, -0.034, z0 + 0.096), 0.008, 0.008)], segs=8)
    loft_tube(bm_g, [((-0.028, -0.036, z0 + 0.072), 0.004, 0.004), ((0.018, -0.038, z0 + 0.125), 0.016, 0.016)], segs=12)
    objs.append(new_mesh_obj("D150Rabbit", bm, mat=mats["antique_silver"], smooth=True))
    objs.append(new_mesh_obj("D150Carrot", bm_g, mat=mats["gold"], smooth=True))
    return objs


def build_d530_dragon(mats):
    objs, z0 = make_plinth("D530Base", w=0.14, d=0.14, h=0.028, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_c = bmesh.new(), bmesh.new()
    # Coiled soaring golden serpentine Dragon seated solidly on granite plinth with silver claws & solid bat-wings!
    loft_tube(bm, [
        (( 0.115, 0, z0 + 0.075), 0.004, 0.004),
        (( 0.072, 0, z0 + 0.038), 0.016, 0.016),
        (( 0.014, 0, z0 + 0.026), 0.026, 0.024),
        (( 0.022, 0, z0 + 0.105), 0.028, 0.026),
        ((-0.024, 0, z0 + 0.162), 0.024, 0.022),
        ((-0.066, 0, z0 + 0.205), 0.022, 0.020),
        ((-0.106, 0, z0 + 0.198), 0.014, 0.013),
    ], segs=16)
    add_ellipsoid(bm, (-0.108, 0, z0 + 0.198), (0.016, 0.014, 0.014))
    for sy in (-1, 1):
        # Sweeping dragon horns
        loft_tube(bm, [((-0.064, sy * 0.012, z0 + 0.222), 0.005, 0.005),
                       ((-0.042, sy * 0.022, z0 + 0.255), 0.002, 0.002)], segs=8)
        # Clawed hind legs planted solidly ON z0!
        loft_tube(bm_c, [((0.012, sy * 0.020, z0 + 0.034), 0.012, 0.012),
                         ((-0.008, sy * 0.022, z0 + 0.004), 0.010, 0.010)], segs=8)
        # Clawed front arms raised dramatically!
        loft_tube(bm_c, [((-0.022, sy * 0.018, z0 + 0.155), 0.009, 0.009),
                         ((-0.062, sy * 0.024, z0 + 0.145), 0.007, 0.007)], segs=8)
    objs.append(new_mesh_obj("D530Dragon", bm, mat=mats["scales_gold"], smooth=True))
    objs.append(new_mesh_obj("D530Claws", bm_c, mat=mats["silver"], smooth=True))
    for sx in (-1, 1):
        objs.append(_make_feathered_wing(f"D530Wing_{sx}", sx, (0.015, 0.010, z0 + 0.150),
                                         span=0.110, chord=0.072, mat=mats["silver"], lift_z=0.088, droop_z=0.015))
    return objs


def build_d500_scorpion(mats):
    bm, bm_g = bmesh.new(), bmesh.new()
    for i in range(6):
        t = i / 5.0
        add_ellipsoid(bm, (-0.018 + t * 0.052, 0, 0.014 + t * 0.004), (0.011, 0.016 * (1.0 - 0.35 * t), 0.009))
    loft_tube(bm, [
        ((0.036, 0, 0.018), 0.008, 0.008), ((0.068, 0, 0.038), 0.007, 0.007),
        ((0.064, 0, 0.072), 0.006, 0.006), ((0.036, 0, 0.082), 0.0055, 0.0055),
    ], segs=10)
    loft_tube(bm_g, [((0.034, 0, 0.082), 0.006, 0.006), ((0.016, 0, 0.074), 0.0018, 0.0018)], segs=8)
    for sy in (-1, 1):
        for lx in (-0.010, 0.002, 0.014, 0.026):
            loft_tube(bm, [((lx, sy * 0.012, 0.014), 0.0032, 0.0032), ((lx, sy * 0.034, 0.018), 0.0028, 0.0028),
                           ((lx + 0.004, sy * 0.044, 0.002), 0.0020, 0.0020)], segs=6)
        loft_tube(bm, [((-0.020, sy * 0.014, 0.014), 0.005, 0.005), ((-0.042, sy * 0.028, 0.014), 0.0055, 0.0055)], segs=8)
        add_ellipsoid(bm_g, (-0.056, sy * 0.024, 0.014), (0.016, 0.009, 0.008), (0, 0, -sy * 0.35))
    return [
        new_mesh_obj("D500Body", bm, mat=mats["bronze_rich"], smooth=True),
        new_mesh_obj("D500Gold", bm_g, mat=mats["gold"], smooth=True),
    ]


# =====================================================================
# 16. CRAB BOXES (N060 Silver/Gold + Pearls, N070 Verdigris Bronze)
# =====================================================================
def _build_crab_box(prefix, mats, is_bronze=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.22, d=0.18, h=0.018, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    b_m = mats["bronze_verdigris"] if is_bronze else mats["silver_satin"]
    acc_m = mats["bronze_rich"] if is_bronze else mats["gold"]
    bm, bm_p = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0.012, z0 + 0.048), (0.088, 0.068, 0.038))
    objs.append(make_lathe(f"{prefix}Rim", [(0.086, 0), (0.090, 0.005), (0.086, 0.010)], segments=28,
                           center=(0, 0.012, z0 + 0.042), mat=acc_m))
    for sx in (-1, 1):
        add_ellipsoid(bm_p, (sx * 0.022, -0.052, z0 + 0.064), (0.007, 0.007, 0.007))
        for ang in (-0.35, -0.05, 0.25, 0.55):
            ax, ay = sx * math.cos(ang) * 0.075, 0.012 + math.sin(ang) * 0.058
            loft_tube(bm, [((ax, ay, z0 + 0.042), 0.009, 0.009),
                           ((ax + sx * 0.042, ay + 0.008, z0 + 0.045), 0.0075, 0.0075),
                           ((ax + sx * 0.056, ay + 0.012, z0 + 0.004), 0.0045, 0.0045)], segs=8)
        loft_tube(bm, [((sx * 0.058, -0.032, z0 + 0.032), 0.014, 0.014),
                       ((sx * 0.078, -0.075, z0 + 0.022), 0.018, 0.014),
                       ((sx * 0.028, -0.092, z0 + 0.016), 0.014, 0.012)], segs=12)
    objs.append(new_mesh_obj(f"{prefix}Crab", bm, mat=b_m, smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Eyes", bm_p, mat=mats["emerald_eye"], smooth=True))
    if not is_bronze:
        bm_prl = bmesh.new()
        add_ellipsoid(bm_prl, (-0.036, -0.088, z0 + 0.020), (0.009, 0.009, 0.009))
        add_ellipsoid(bm_prl, (-0.020, -0.090, z0 + 0.018), (0.008, 0.008, 0.008))
        objs.append(new_mesh_obj(f"{prefix}Pearls", bm_prl, mat=mats["ceramic_white"], smooth=True))
    return objs


# =====================================================================
# 17. FROGS (N240, N250, P680, P700) & PEARL OYSTERS (P020, P025)
# =====================================================================
def _build_frog(prefix, mats, scale=1.0, stone_key="black_granite", has_crown=True, has_cigar=False):
    s = scale
    objs, z0 = make_plinth(f"{prefix}Base", w=0.16 * s, d=0.14 * s, h=0.024 * s, mats=mats, stone_key=stone_key, sig_text="Frank Meisler")
    bm, bm_g, bm_e, bm_d = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0.006 * s, z0 + 0.044 * s), (0.056 * s, 0.052 * s, 0.038 * s))
    add_ellipsoid(bm, (0, -0.026 * s, z0 + 0.048 * s), (0.046 * s, 0.036 * s, 0.028 * s))
    for sx in (-1, 1):
        add_ellipsoid(bm, (sx * 0.028 * s, -0.024 * s, z0 + 0.078 * s), (0.018 * s, 0.016 * s, 0.018 * s))
        add_ellipsoid(bm_e, (sx * 0.028 * s, -0.038 * s, z0 + 0.080 * s), (0.011 * s, 0.008 * s, 0.011 * s))
        add_ellipsoid(bm, (sx * 0.052 * s, 0.018 * s, z0 + 0.026 * s), (0.018 * s, 0.032 * s, 0.022 * s))
        loft_tube(bm, [((sx * 0.038 * s, -0.022 * s, z0 + 0.030 * s), 0.010 * s, 0.010 * s),
                       ((sx * 0.044 * s, -0.038 * s, z0 + 0.005 * s), 0.009 * s, 0.009 * s)], segs=8)
    if has_crown:
        _add_crown(objs, prefix, (0, -0.006 * s, z0 + 0.084 * s), s, mats["gold"])
    if has_cigar:
        # Proportionate gold-banded cigar with dark bronze ash tip cleanly inside frame!
        loft_tube(bm_g, [((-0.028 * s, -0.046 * s, z0 + 0.048 * s), 0.0065 * s, 0.0065 * s),
                         ((-0.064 * s, -0.068 * s, z0 + 0.052 * s), 0.0062 * s, 0.0062 * s)], segs=10)
        loft_tube(bm_d, [((-0.063 * s, -0.067 * s, z0 + 0.052 * s), 0.0064 * s, 0.0064 * s),
                         ((-0.074 * s, -0.074 * s, z0 + 0.053 * s), 0.0052 * s, 0.0052 * s)], segs=10)
        objs.append(new_mesh_obj(f"{prefix}CigarTip", bm_d, mat=mats["bronze_dark"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Frog", bm, mat=mats["silver"], smooth=True))
    if len(bm_g.verts):
        objs.append(new_mesh_obj(f"{prefix}Gold", bm_g, mat=mats["gold"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Eyes", bm_e, mat=mats["emerald_eye"], smooth=True))
    return objs


def _build_pearl_oyster(prefix, mats, is_large=False):
    s = 1.15 if is_large else 0.72
    objs, z0 = make_plinth(f"{prefix}Base", w=0.115 * s, d=0.095 * s, h=0.026 * s, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    def _shell_half(name, hinge_pos, open_angle, is_top):
        nr, nt = 14, 34
        bm_out, bm_in = bmesh.new(), bmesh.new()
        sign = 1.0 if is_top else -1.0
        def _pt(rf, th, toff=0.0):
            fl = math.sin(th * 5.0)
            wr = 1.0 + 0.13 * (rf ** 1.4) * fl
            lx = 0.058 * s * rf * wr * math.cos(th)
            ly = -0.068 * s * rf * wr * (0.55 + 0.45 * math.sin(th))
            lz = sign * (math.sin(rf * math.pi * 0.88) * 0.022 * s + 0.005 * s * (rf ** 1.8) * fl + toff)
            return Vector((lx, ly, lz))
        def _surf(bm, toff, flip):
            rings = []
            cv = bm.verts.new((0, 0, sign * toff))
            for ir in range(1, nr + 1):
                rings.append([bm.verts.new(_pt(ir / nr, (it / (nt - 1)) * math.pi, toff)) for it in range(nt)])
            for it in range(nt - 1):
                bm.faces.new((cv, rings[0][it + 1], rings[0][it]) if flip else (cv, rings[0][it], rings[0][it + 1]))
            for ir in range(nr - 1):
                for it in range(nt - 1):
                    q = (rings[ir][it], rings[ir][it + 1], rings[ir + 1][it + 1], rings[ir + 1][it])
                    bm.faces.new(tuple(reversed(q)) if flip else q)
        _surf(bm_out, 0.004 * s, not is_top)
        _surf(bm_in, 0.0005 * s, is_top)
        rim_pts = [(_pt(1.0, (it / (nt - 1)) * math.pi, 0.0022 * s), 0.0030 * s, 0.0030 * s) for it in range(nt)]
        loft_tube(bm_out, rim_pts, segs=8)
        mt = Matrix.Translation(Vector(hinge_pos)) @ Euler((open_angle, 0, 0)).to_matrix().to_4x4()
        bmesh.ops.transform(bm_out, matrix=mt, verts=bm_out.verts)
        bmesh.ops.transform(bm_in, matrix=mt, verts=bm_in.verts)
        return [new_mesh_obj(f"{name}_Out", bm_out, mat=mats["silver"], smooth=True),
                new_mesh_obj(f"{name}_In", bm_in, mat=mats["gold"], smooth=True)]

    objs.append(make_lathe(f"{prefix}Ped", [(0.022 * s, 0), (0.012 * s, 0.024 * s), (0.024 * s, 0.030 * s)],
                           segments=16, center=(0, 0, z0), mat=mats["silver_satin"]))
    hp = (0, 0.030 * s, z0 + 0.044 * s)
    objs.extend(_shell_half(f"{prefix}Bot", hp, 0.06, False))
    objs.extend(_shell_half(f"{prefix}Top", hp, -1.15 if is_large else -0.58, True))
    bm_f, bm_e = bmesh.new(), bmesh.new()
    add_ellipsoid(bm_f, (0, -0.008 * s, z0 + 0.044 * s), (0.020 * s, 0.018 * s, 0.014 * s))
    for sx in (-1, 1):
        add_ellipsoid(bm_e, (sx * 0.009 * s, -0.022 * s, z0 + 0.054 * s), (0.0045 * s, 0.004 * s, 0.0045 * s))
    objs.append(new_mesh_obj(f"{prefix}Frog", bm_f, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj(f"{prefix}Eyes", bm_e, mat=mats["emerald_eye"], smooth=True))
    if is_large:
        _add_crown(objs, prefix, (0, -0.008 * s, z0 + 0.056 * s), 0.45 * s, mats["gold"])
    return objs


# =====================================================================
# 18. INSECTS & WATERLILY: P010 (Butterfly on Lily), P710 (Mini Fly), P730 (Mini Butterfly)
# =====================================================================
def _make_butterfly(prefix, center, scale, mats, rot_euler=(0.15, 0, 0)):
    s = scale
    bm_b, bm_w, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    loft_tube(bm_b, [((0, -s * 0.45, 0), s * 0.09, s * 0.09), ((0, 0, 0), s * 0.11, s * 0.11),
                     ((0, s * 0.55, 0), s * 0.07, s * 0.07)], segs=10)
    for sx in (-1, 1):
        add_ellipsoid(bm_w, (sx * s * 0.52, -s * 0.15, s * 0.18), (s * 0.50, s * 0.32, s * 0.04), (0, -sx * 0.35, -sx * 0.18))
        add_ellipsoid(bm_w, (sx * s * 0.40,  s * 0.32, s * 0.12), (s * 0.36, s * 0.24, s * 0.04), (0, -sx * 0.28, sx * 0.25))
        add_ellipsoid(bm_g, (sx * s * 0.55, -s * 0.14, s * 0.22), (s * 0.16, s * 0.12, s * 0.04), (0, -sx * 0.35, -sx * 0.18))
    m = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    for bm in (bm_b, bm_w, bm_g):
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return [
        new_mesh_obj(f"{prefix}Body", bm_b, mat=mats["silver"], smooth=True),
        new_mesh_obj(f"{prefix}Wings", bm_w, mat=mats["gold"], smooth=True),
        new_mesh_obj(f"{prefix}Lapis", bm_g, mat=mats["lapis"], smooth=True),
    ]


def build_p010_butterfly_lily(mats):
    objs = [make_lathe("P010Base", [(0.055, 0), (0.055, 0.022), (0.052, 0.024), (0, 0.024)], segments=28, center=(0, 0, 0), mat=mats["green_marble"])]
    z0 = 0.024
    bm_st = bmesh.new()
    loft_tube(bm_st, [((0, 0, z0), 0.003, 0.003), ((0.028, 0, z0 + 0.045), 0.0025, 0.0025), ((0.012, 0, z0 + 0.088), 0.0025, 0.0025)], segs=8)
    add_ellipsoid(bm_st, (0.012, 0, z0 + 0.092), (0.042, 0.036, 0.005))
    objs.append(new_mesh_obj("P010Lily", bm_st, mat=mats["gold"], smooth=True))
    # Cute sculpted frog prince sitting at base of waterlily stem with emerald eyes & crown!
    bm_f, bm_e = bmesh.new(), bmesh.new()
    fx, fy = -0.012, -0.010
    add_ellipsoid(bm_f, (fx, fy, z0 + 0.013), (0.020, 0.018, 0.013))
    for sx in (-1, 1):
        add_ellipsoid(bm_f, (fx + sx * 0.010, fy - 0.008, z0 + 0.024), (0.006, 0.006, 0.006))
        add_ellipsoid(bm_e, (fx + sx * 0.010, fy - 0.013, z0 + 0.025), (0.0035, 0.003, 0.0035))
        add_ellipsoid(bm_f, (fx + sx * 0.018, fy + 0.006, z0 + 0.008), (0.007, 0.011, 0.007))
    objs.append(new_mesh_obj("P010Frog", bm_f, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("P010FrogEyes", bm_e, mat=mats["emerald_eye"], smooth=True))
    _add_crown(objs, "P010", (fx, fy - 0.003, z0 + 0.026), 0.42, mats["gold"])
    objs.extend(_make_butterfly("P010BF", (0.014, 0, z0 + 0.104), 0.028, mats))
    return objs


def build_p710_mini_fly(mats):
    objs, z0 = make_plinth("P710Base", w=0.056, d=0.050, h=0.014, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    bm, bm_w = bmesh.new(), bmesh.new()
    add_ellipsoid(bm, (0, 0, z0 + 0.016), (0.016, 0.011, 0.010))
    add_ellipsoid(bm, (-0.016, 0, z0 + 0.015), (0.008, 0.009, 0.008))
    for sy in (-1, 1):
        add_ellipsoid(bm_w, (0.010, sy * 0.012, z0 + 0.024), (0.020, 0.009, 0.003), (sy * 0.18, -0.18, sy * 0.35))
        for lx in (-0.008, 0.0, 0.008):
            loft_tube(bm, [((lx, sy * 0.008, z0 + 0.012), 0.0022, 0.0022), ((lx, sy * 0.020, z0 + 0.001), 0.0018, 0.0018)], segs=6)
    objs.append(new_mesh_obj("P710Fly", bm, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("P710Wings", bm_w, mat=mats["gold"], smooth=True))
    return objs


def build_p730_mini_butterfly(mats):
    objs, z0 = make_plinth("P730Base", w=0.055, d=0.055, h=0.018, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_lathe("P730Post", [(0.008, 0), (0.003, 0.006), (0.0025, 0.038)], segments=14, center=(0, 0, z0), mat=mats["gold"]))
    objs.extend(_make_butterfly("P730BF", (0, 0, z0 + 0.042), 0.032, mats, rot_euler=(0.35, 0, 0)))
    return objs


# =====================================================================
# MASTER DISPATCH FOR ALL 75 UNIQUE ANIMAL SKUs
# =====================================================================
def build_sku(sku, mats):
    mats = _extra_animal_mats(mats)
    dispatch = {
        "D070": lambda: build_d070_falcon(mats),
        "D080": lambda: build_d080_eagle(mats),
        "D090": lambda: build_d090_pelican(mats),
        "D100": lambda: _build_hippo("D100", mats, is_white=False),
        "D100-W": lambda: _build_hippo("D100W", mats, is_white=True),
        "D140": lambda: _build_owl("D140", mats, "small"),
        "D150": lambda: build_d150_rabbit(mats),
        "D160": lambda: build_d160_sitting_dog(mats),
        "D200": lambda: build_d200_elephant(mats),
        "D210": lambda: build_d210_poodle(mats),
        "D220": lambda: build_d220_bulldog(mats),
        "D270": lambda: _build_goat_or_ram("D270", mats, is_ram=False),
        "D270-1": lambda: _build_goat_or_ram("D2701", mats, is_ram=True),
        "D280": lambda: _build_camel("D280", mats, sitting=False, is_gold=False),
        "D290": lambda: _build_camel("D290", mats, sitting=True, is_gold=False),
        "D290-G": lambda: _build_camel("D290G", mats, sitting=True, is_gold=True),
        "D300": lambda: build_d300_dolphin(mats),
        "D301": lambda: build_d301_dolphin_reef(mats),
        "D302": lambda: _build_bull("D302", mats, "silver_gold"),
        "D303": lambda: _build_bull("D303", mats, "bronze"),
        "D305": lambda: _build_bull("D305", mats, "all_silver"),
        "D310": lambda: _build_prancing_horse("D310", mats, "gold", "antique_gold"),
        "D315": lambda: _build_prancing_horse("D315", mats, "silver", "silver_satin"),
        "D320": lambda: _build_prancing_horse("D320", mats, "bronze_rich", "bronze_dark"),
        "D330": lambda: _build_royal_lion("D330", mats, is_bronze=False),
        "D331": lambda: _build_royal_lion("D331", mats, is_bronze=True),
        "D340": lambda: _build_owl("D340", mats, "medium"),
        "D350": lambda: _build_owl("D350", mats, "xl"),
        "D400": lambda: build_d400_cat_mouse(mats),
        "D410": lambda: _build_ostrich("D410", mats, is_lady=False),
        "D420": lambda: _build_ostrich("D420", mats, is_lady=True),
        "D430": lambda: _build_monkey("D430", mats, "cigar"),
        "D431": lambda: _build_monkey("D431", mats, "see"),
        "D432": lambda: _build_monkey("D432", mats, "hear"),
        "D433": lambda: _build_monkey("D433", mats, "speak"),
        "D434": lambda: build_d434_motherhood(mats),
        "D435": lambda: build_d435_bear(mats),
        "D436": lambda: build_d436_swinging_chimp(mats),
        "D437": lambda: _build_rhino("D437", mats, gold_acc=True),
        "D437-1": lambda: _build_rhino("D4371", mats, gold_acc=False),
        "D450": lambda: build_d450_horse_head(mats),
        "D460": lambda: build_d460_gray_cat(mats),
        "D470": lambda: build_d470_playful_dog(mats),
        "D480": lambda: _build_tiger("D480", mats, is_bronze=False),
        "D490": lambda: _build_tiger("D490", mats, is_bronze=True),
        "D500": lambda: build_d500_scorpion(mats),
        "D510": lambda: _build_proud_horse("D510", mats, gold_mane=True),
        "D511": lambda: _build_proud_horse("D511", mats, gold_mane=False),
        "D521": lambda: _build_seated_big_cat("D521", mats, "silver_satin", "black_granite", False),
        "D522": lambda: _build_seated_big_cat("D522", mats, "bronze_rich", "black_granite", False),
        "D530": lambda: build_d530_dragon(mats),
        "N060": lambda: _build_crab_box("N060", mats, is_bronze=False),
        "N070": lambda: _build_crab_box("N070", mats, is_bronze=True),
        "N240": lambda: _build_frog("N240", mats, 1.0, "black_granite", True, True),
        "N250": lambda: _build_frog("N250", mats, 1.4, "green_marble", True, True),
        "P010": lambda: build_p010_butterfly_lily(mats),
        "P020": lambda: _build_pearl_oyster("P020", mats, is_large=False),
        "P025": lambda: _build_pearl_oyster("P025", mats, is_large=True),
        "P050": lambda: _build_mini_lion("P050", mats, "gold", "antique_gold"),
        "P050A": lambda: _build_mini_lion("P050A", mats, "matt_black", "matt_black"),
        "P050B": lambda: _build_mini_lion("P050B", mats, "shiny_black", "shiny_black"),
        "P050C": lambda: _build_mini_lion("P050C", mats, "silver", "antique_silver"),
        "P060": lambda: _build_mini_dog("P060", mats, "gold"),
        "P060A": lambda: _build_mini_dog("P060A", mats, "matt_black"),
        "P060B": lambda: _build_mini_dog("P060B", mats, "shiny_black"),
        "P060C": lambda: _build_mini_dog("P060C", mats, "silver"),
        "P070": lambda: build_p070_mini_swan(mats),
        "P190": lambda: _build_owl("P190", mats, "mini"),
        "P200": lambda: build_p200_cat_aquarium(mats),
        "P680": lambda: _build_frog("P680", mats, 0.52, "black_granite", True, False),
        "P700": lambda: _build_frog("P700", mats, 0.34, "black_granite", False, False),
        "P710": lambda: build_p710_mini_fly(mats),
        "P720": lambda: build_p720_mini_dove(mats),
        "P730": lambda: build_p730_mini_butterfly(mats),
        "В540": lambda: _build_seated_big_cat("B540", mats, "antique_silver", "green_marble", True),
    }
    return dispatch[sku]()


def main():
    os.makedirs(CMP_BASE, exist_ok=True)
    os.makedirs(GLB_BASE, exist_ok=True)
    skus_meta = json.load(open(os.path.join(REF_BASE, "_skus.json")))

    only = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        only = set(sys.argv[idx + 1:])

    for sku in sorted(skus_meta.keys()):
        if only and sku not in only and sku_to_filename(sku) not in only:
            continue
        reset_scene()
        mats = get_material_palette()
        objs = build_sku(sku, mats)
        fname = sku_to_filename(sku)
        join_objects(objs, name=f"Animal_{fname}")

        ref_dir = os.path.join(REF_BASE, sku)
        files = sorted(f for f in os.listdir(ref_dir) if not f.startswith("_"))
        ref_path = os.path.join(ref_dir, files[0])

        render_verification_views(
            sku=fname,
            ref_photo_path=ref_path,
            out_compare_path=os.path.join(CMP_BASE, f"{fname}.png"),
            front_az_deg=0.0,
            front_elev_deg=10.0,
            alt_az_deg=34.0,
            alt_elev_deg=18.0,
            samples=26,
            res=460,
        )
        dims = skus_meta[sku]["dims"]
        normalize_and_export_glb(
            out_glb_path=os.path.join(GLB_BASE, f"{fname}.glb"),
            dims_cm=dims,
            preserve_aspect=True,
            is_wall=False,
        )


if __name__ == "__main__":
    main()
