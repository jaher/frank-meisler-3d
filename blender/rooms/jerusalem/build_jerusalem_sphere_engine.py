#!/usr/bin/env python3
"""
Unified Museum-Grade Jerusalem Sphere Architecture + Full-Sphere PBR/POM Engine.

Solves BOTH user-reported defects across ALL Jerusalem Spheres (K020, K020-2, K010, K150, K200, K200-2)
and BOTH Jerusalem Trophies (M03A, M03B):
  1. FULL-SPHERE TEXTURE & POM CONTINUITY:
     - Single unified 2048x2048 metallic PBR + 1024x1024 UV-registered POM heightmap (`FM_<SKU>_PhotoSphere`,
       or `FM_PBR_<SKU>_PhotoSphere` for M03A/M03B) covering BOTH lower wall bowl AND entire upper
       architectural Old City cityscape, equatorial ramparts, towers, stairways, bridges, domes, minarets,
       and top-down apex citadel!
     - Upper atlas quadrants harvest real sparkling sand-cast foundry texture & filigree directly from the
       high-res macro studio photos (`K020/01..03.jpg`) and match the exact tone, patina, metallic ORM,
       normal strength, and POM relief depth of the sphere's own lower-wall panorama — ZERO equator seam,
       ZERO untextured surfaces, ZERO POM blackouts on the upper half, and padded 2.5% gutters so 64-step
       POM (`maxOffset=0.018`) never bleeds across seams!
  2. TRUE ARCHITECTURAL VARIETY (NOT UNIFORM BLOCKS WITH WINDOWS):
     - 12+ distinct interlocking Old City Jerusalem architectural archetypes inspired directly by K020 macro
       photos `01.jpg`, `02.jpg`, `03.jpg`:
         * 2-bay & 3-bay open colonnade loggia bridges with slender turned columns & keyhole arches
         * Diagonal stepped stone stairways & flying ramps cutting across 1.5–2 vertical levels
         * Flared chalice/corbel lookout towers (`01.jpg`!)
         * Blind filigree-arch sanctuaries with embossed golden lacework & circular oculi (`01.jpg`, `03.jpg`!)
         * Tall narrow square & octagonal watchtowers/belfries with pyramidal & stepped caps
         * Octagonal drum rotundas with fluted/ribbed domes & conical Dormition-style spires
         * Curved vaulted barrel-roof bazaars (khans) with stone-course ribs
         * Recessed walled courtyard & hammam dome clusters breaking up horizontal monotony
         * Stepped sawtooth & crenellated rampart walls with asymmetric pitched gables & twin lancets
         * Hero multi-story landmarks: Church of Mary Magdalene (3 onion domes + filigree facade),
           7-Branch Menorah Sanctuary, Lion of Judah Bastion, Classical Triangular Temple Pediment,
           10–12 varied-height lathe-turned cylindrical minarets, and a dense terraced top-down
           Apex Acropolis crowned by the octagonal Dome of the Rock!
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter

from blender.lib.materials import _load_packed_image, _load_normal_image
from blender.lib.mesh_utils import new_mesh_obj
from blender.rooms.jerusalem.build_k020_masterpiece import _make_fbm_grid

MACRO_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/K020"


# ---------------------------------------------------------------------------
# 1. Unified 2048x2048 Full-Sphere PBR + POM Atlas Builder (Bottom + Top!)
# ---------------------------------------------------------------------------

# Safe inner UV boxes (2.8% margin > POM maxOffset=0.018 so parallax rays NEVER cross boundaries!)
# Blender/glTF UV: u=0 left..1 right, v=0 bottom..1 top (PIL row y=0 is v=1, y=H is v=0).
QUAD_BOXES = {
    0: (0.030, 0.470, 0.528, 0.722),  # Primary textured sand-cast masonry (silver / bronze)
    1: (0.530, 0.970, 0.528, 0.722),  # Secondary textured accent masonry (champagne gold / burnished bronze)
    2: (0.030, 0.470, 0.778, 0.972),  # Embossed filigree lattice, ashlar stone courses & relief panels
    3: (0.530, 0.722, 0.778, 0.972),  # Burnished cupola / dome / minaret metal (planished gleam)
    4: (0.778, 0.972, 0.778, 0.972),  # Deep oxidized hollow interior shadow cavity
}


def _extract_macro_grain(target_h, target_w, seed=101):
    """
    Harvest real high-frequency sand-cast granular pebble patina & filigree detail directly from
    Frank Meisler's studio macro photos (`K020/01.jpg`, `02.jpg`, `03.jpg`) and make seamlessly tileable!
    """
    patches = []
    for fn, box in [
        ("01.jpg", (180, 320, 520, 620)),
        ("02.jpg", (240, 180, 620, 560)),
        ("03.jpg", (200, 220, 580, 600)),
    ]:
        p = os.path.join(MACRO_DIR, fn)
        if os.path.exists(p):
            im = Image.open(p).convert("L").crop(box).resize((target_w, target_h), Image.Resampling.LANCZOS)
            arr = np.asarray(im, dtype=np.float32) / 255.0
            # Extract zero-mean high-pass sand-cast grain + subtle micro-chiseling
            blur = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=9)), dtype=np.float32) / 255.0
            hp = arr - blur
            # Mirror-blend edges for 100% seamless tiling
            hp_t = 0.5 * hp + 0.25 * np.flip(hp, axis=0) + 0.25 * np.flip(hp, axis=1)
            patches.append(hp_t)
    if patches:
        macro_hp = np.mean(patches, axis=0).astype(np.float32)
    else:
        fbm, hi = _make_fbm_grid(target_h, target_w, seed)
        macro_hp = (fbm - 0.5) * 0.25 + hi * 0.06
    return macro_hp


def _make_ashlar_courses(H, W, rows=12, cols=8, seed=10):
    """Subtle hand-chiseled Jerusalem limestone/cast-metal ashlar course grooves & pebble texture."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    y_norm = yy / float(H) * rows
    row_id = np.floor(y_norm).astype(np.int32)
    x_shift = (row_id % 2) * 0.5
    x_norm = xx / float(W) * cols + x_shift

    dy = np.abs(y_norm - np.round(y_norm))
    dx = np.abs(x_norm - np.round(x_norm))
    # Soft organic hand-cast stone mortar lines (never rigid digital grid!)
    fbm, _ = _make_fbm_grid(H, W, seed + 5, octaves=((12, 0.5), (36, 0.5)))
    wob = (fbm - 0.5) * 0.14
    h_seam = np.exp(-(((dy + wob * 0.35) / 0.055) ** 2)).astype(np.float32)
    v_seam = np.exp(-(((dx + wob * 0.35) / 0.050) ** 2)).astype(np.float32)
    mortar = np.clip(np.maximum(h_seam, v_seam * 0.85), 0.0, 1.0)

    # Slight per-stone height & patina variation
    stone_vals = rng.uniform(-0.08, 0.08, (rows + 2, cols + 2)).astype(np.float32)
    ri = np.clip(row_id, 0, rows + 1)
    ci = np.clip(np.floor(x_norm).astype(np.int32) % (cols + 1), 0, cols + 1)
    block_var = stone_vals[ri, ci]
    return mortar, block_var


def _make_filigree_lattice(H, W):
    """Ornate embossed Jerusalem arch lattice / rosette filigree relief matching K020/01.jpg & 03.jpg."""
    im = Image.new("L", (W, H), 38)
    dr = ImageDraw.Draw(im)
    # Repeating ornate Byzantine/Jerusalem rosettes, interlaced scrolls & beaded borders
    nx, ny = 8, 4
    cw, ch = W // nx, H // ny
    for gy in range(ny):
        for gx in range(nx):
            cx = gx * cw + cw // 2
            cy = gy * ch + ch // 2
            r = min(cw, ch) * 0.42
            # Outer beaded medallion ring
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=215, width=max(3, int(r * 0.12)))
            dr.ellipse([cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62], outline=195, width=max(2, int(r * 0.09)))
            # 8 radiating petals & 6-point Star of David / geometric filigree spokes
            for k in range(8):
                ang = k * math.pi * 0.25
                px = cx + math.cos(ang) * r * 0.88
                py = cy + math.sin(ang) * r * 0.88
                dr.line([(cx, cy), (px, py)], fill=205, width=max(2, int(r * 0.08)))
                bx = cx + math.cos(ang + math.pi * 0.125) * r * 0.72
                by = cy + math.sin(ang + math.pi * 0.125) * r * 0.72
                br = r * 0.13
                dr.ellipse([bx - br, by - br, bx + br, by + br], fill=235)
            # Center raised boss
            cr = r * 0.20
            dr.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=248)
    # Horizontal decorative beaded frieze bands
    for fy in range(0, H, ch):
        dr.rectangle([0, max(0, fy - 4), W, min(H, fy + 4)], fill=185)
    im = im.filter(ImageFilter.GaussianBlur(radius=1.2))
    return np.asarray(im, dtype=np.float32) / 255.0


def build_unified_sphere_atlas(sku, pano_path, y_top, y_bot, roll_frac, mode="silver_gold", seed=220, out_hmap_path=None, mat_name=None):
    """
    Build ONE unified 2048x2048 metallic PBR + POM material (`FM_<SKU>_PhotoSphere`) whose:
      - Bottom half (`v = 0.00..0.50`) is the real studio lower-wall panorama (`pano_2048.png`)
      - Top half (`v = 0.50..1.00`) is 4 seamless photo-calibrated foundry PBR+POM quadrants
        matching the exact metallic tone, sand-cast pebble grain, roughness, AO, normal & POM
        depth of the bottom half!
    Returns (material, lower_height_1024x2048) for physical displacement of the lower bowl.
    """
    AW, AH = 2048, 2048
    albedo_full = np.zeros((AH, AW, 3), dtype=np.float32)
    orm_full = np.zeros((AH, AW, 3), dtype=np.float32)
    height_full = np.zeros((AH, AW), dtype=np.float32)

    # --- A. LOWER HALF OF ATLAS (PIL rows y = 1024..2048 -> UV v = 0.00..0.50) ---
    # Inner panorama lives in PIL rows 1075..1997 (UV v = 0.025..0.475) with 52px edge padding!
    LH_IN = 922
    pano = Image.open(pano_path).convert("RGB")
    pW, pH = pano.size
    crop = pano.crop((0, int(round(pH * y_top)), pW, int(round(pH * y_bot))))
    arr_raw = np.asarray(crop.resize((AW, LH_IN), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    if abs(roll_frac) > 1e-4:
        arr_raw = np.roll(arr_raw, shift=int(AW * roll_frac), axis=1)

    # Edge-preserving gentle clean-up (eliminates studio sparkle noise while keeping arched gates,
    # Lions of Judah, Menorah reliefs, and stone rampart panels razor-clean — NO harsh UnsharpMask glitter!)
    im_clean = Image.fromarray((arr_raw * 255).astype(np.uint8), "RGB")
    im_med = im_clean.filter(ImageFilter.MedianFilter(size=3))
    pa = (np.asarray(im_clean, dtype=np.float32) * 0.70 + np.asarray(im_med, dtype=np.float32) * 0.30) / 255.0
    luma = 0.299 * pa[..., 0] + 0.587 * pa[..., 1] + 0.114 * pa[..., 2]
    # Harvest exact same macro sand-cast foundry grain as upper half so bottom & top share ONE unified cast metal texture!
    macro_hp_lo = np.tile(_extract_macro_grain(461, 1024, seed=seed + 11), (2, 2))[:LH_IN, :AW]
    fbm_lo, _ = _make_fbm_grid(LH_IN, AW, seed=seed, octaves=((32, 0.50), (96, 0.35), (256, 0.15)))

    # Shared calibrated material palette for BOTH lower half AND upper half!
    if mode == "silver_gold":
        prim_rgb = np.array([0.80, 0.79, 0.77], dtype=np.float32)
        sec_rgb = np.array([0.87, 0.75, 0.42], dtype=np.float32)
        burn_rgb = np.array([0.90, 0.78, 0.47], dtype=np.float32)
        prim_rgh, sec_rgh, prim_met, sec_met = 0.29, 0.23, 0.91, 0.94

        goldness = np.clip((pa[..., 0] - pa[..., 2] - 0.052) / 0.19, 0.0, 1.0)
        dark_cav = np.clip((0.36 - luma) / 0.28, 0.0, 1.0) ** 1.35
        gold_w = goldness * (1.0 - dark_cav * 0.85)
        shade_mod = np.clip(0.44 + luma * 0.64, 0.18, 1.05)
        lo_alb = (prim_rgb[None, None, :] * (1.0 - gold_w[..., None]) + sec_rgb[None, None, :] * gold_w[..., None]) * shade_mod[..., None]
        lo_alb = lo_alb * 0.70 + pa * 0.30
        lo_alb = lo_alb * (1.0 + macro_hp_lo * 0.22 + (fbm_lo - 0.5) * 0.06)[..., None] * (1.0 - dark_cav[..., None] * 0.74)
        lo_ao = np.clip(0.32 + luma * 0.78 - dark_cav * 0.26, 0.16, 1.0)
        lo_rgh = np.clip(prim_rgh - gold_w * 0.05 + dark_cav * 0.52 - macro_hp_lo * 0.16 - (fbm_lo - 0.5) * 0.05, 0.18, 0.88)
        lo_met = np.clip(prim_met + gold_w * 0.03 - dark_cav * 0.70, 0.15, 0.95)
        hi_w = gold_w
    elif mode == "dark_bronze":
        # Rich warm espresso-chestnut antique bronze — IDENTICAL tone on BOTH bottom bowl and upper Old City!
        # (Zero spurious white/silver specular blotches!)
        prim_rgb = np.array([0.45, 0.30, 0.18], dtype=np.float32)
        sec_rgb = np.array([0.62, 0.45, 0.27], dtype=np.float32)
        burn_rgb = np.array([0.74, 0.57, 0.34], dtype=np.float32)
        prim_rgh, sec_rgh, prim_met, sec_met = 0.33, 0.27, 0.89, 0.92

        dark_cav = np.clip((0.28 - luma) / 0.22, 0.0, 1.0) ** 1.25
        burnish = np.clip((luma - 0.38) / 0.38, 0.0, 1.0)
        shade_mod = np.clip(0.44 + luma * 0.66, 0.20, 1.08)
        br_col = (prim_rgb[None, None, :] * (1.0 - burnish[..., None]) + sec_rgb[None, None, :] * burnish[..., None]) * shade_mod[..., None]
        lo_alb = br_col * 0.78 + pa * 0.22
        lo_alb = lo_alb * (1.0 + macro_hp_lo * 0.24 + (fbm_lo - 0.5) * 0.06)[..., None] * (1.0 - dark_cav[..., None] * 0.68)
        lo_ao = np.clip(0.36 + luma * 0.74 - dark_cav * 0.22, 0.18, 1.0)
        lo_rgh = np.clip(prim_rgh - burnish * 0.07 + dark_cav * 0.44 - macro_hp_lo * 0.16 - (fbm_lo - 0.5) * 0.05, 0.20, 0.86)
        lo_met = np.clip(prim_met + burnish * 0.03 - dark_cav * 0.62, 0.18, 0.94)
        hi_w = burnish
    else:  # warm_bronze (K200-2) — authentic burnished antique espresso-bronze (never orange!)
        prim_rgb = np.array([0.49, 0.35, 0.21], dtype=np.float32)
        sec_rgb = np.array([0.68, 0.54, 0.32], dtype=np.float32)
        burn_rgb = np.array([0.78, 0.64, 0.39], dtype=np.float32)
        prim_rgh, sec_rgh, prim_met, sec_met = 0.31, 0.25, 0.91, 0.93

        dark_cav = np.clip((0.30 - luma) / 0.24, 0.0, 1.0) ** 1.25
        burnish = np.clip((luma - 0.38) / 0.38, 0.0, 1.0)
        shade_mod = np.clip(0.44 + luma * 0.66, 0.20, 1.08)
        lo_alb = (prim_rgb[None, None, :] * (1.0 - burnish[..., None]) + sec_rgb[None, None, :] * burnish[..., None]) * shade_mod[..., None]
        lo_alb = lo_alb * 0.76 + pa * 0.24
        lo_alb = lo_alb * (1.0 + macro_hp_lo * 0.24 + (fbm_lo - 0.5) * 0.06)[..., None] * (1.0 - dark_cav[..., None] * 0.70)
        lo_ao = np.clip(0.34 + luma * 0.76 - dark_cav * 0.24, 0.18, 1.0)
        lo_rgh = np.clip(prim_rgh - burnish * 0.07 + dark_cav * 0.46 - macro_hp_lo * 0.16 - (fbm_lo - 0.5) * 0.05, 0.19, 0.87)
        lo_met = np.clip(prim_met + burnish * 0.03 - dark_cav * 0.64, 0.16, 0.95)
        hi_w = burnish

    lo_alb = np.clip(lo_alb, 0.03, 0.95)
    # Clean, smooth architectural heightmap for the lower bowl (matching upper hemisphere relief scale 1:1!)
    # Smooth micro-glitter via radius=2.0 blur before computing architectural relief contrast, so walls
    # stay smoothly cast, carved Lions/Menorahs rise cleanly, and arched portals recess cleanly with ZERO static!
    luma_clean = np.asarray(
        Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=2.0)),
        dtype=np.float32,
    ) / 255.0
    luma_broad = np.asarray(
        Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=24.0)),
        dtype=np.float32,
    ) / 255.0
    lo_hgt = np.clip(
        0.58 + (luma_clean - luma_broad) * 0.86 + hi_w * 0.08 - dark_cav * 0.36 + macro_hp_lo * 0.18,
        0.16, 0.90,
    )
    # Separate ultra-smooth monumental displacement map (radius=10px!) for the 3D lower bowl vertices
    # so vertex normals stay buttery smooth & architectural — NEVER crumpled spiky foil!
    lo_disp_smooth = np.asarray(
        Image.fromarray((np.clip(lo_hgt, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=10.0)),
        dtype=np.float32,
    ) / 255.0
    lo_orm = np.stack([lo_ao, lo_rgh, lo_met], axis=-1)

    # Place lower bowl into PIL rows 1075..1997 with 51px top/bottom clamped padding inside rows 1024..2048
    pad_t = 51
    y_lo0 = 1024 + pad_t
    y_lo1 = y_lo0 + LH_IN
    albedo_full[y_lo0:y_lo1] = lo_alb
    orm_full[y_lo0:y_lo1] = lo_orm
    height_full[y_lo0:y_lo1] = lo_hgt
    albedo_full[1024:y_lo0] = lo_alb[0:1]
    orm_full[1024:y_lo0] = lo_orm[0:1]
    height_full[1024:y_lo0] = lo_hgt[0:1]
    albedo_full[y_lo1:2048] = lo_alb[-1:]
    orm_full[y_lo1:2048] = lo_orm[-1:]
    height_full[y_lo1:2048] = lo_hgt[-1:]

    # --- B. UPPER HALF OF ATLAS (PIL rows y = 0..1024 -> UV v = 0.50..1.00) ---
    # Built from real K020 macro foundry sand-cast grain + ashlar stone courses + embossed filigree
    # calibrated to the EXACT SAME luminance, hue, metallic ORM & POM relief amplitude as the lower bowl!
    QH, QW = 512, 1024
    macro_hp = _extract_macro_grain(QH, QW, seed=seed + 31)
    fbm_q0, hi_q0 = _make_fbm_grid(QH, QW, seed=seed + 33, octaves=((16, 0.32), (48, 0.30), (144, 0.24), (384, 0.14)))
    fbm_q1, hi_q1 = _make_fbm_grid(QH, QW, seed=seed + 37, octaves=((16, 0.32), (48, 0.30), (144, 0.24), (384, 0.14)))
    mortar0, block0 = _make_ashlar_courses(QH, QW, rows=10, cols=10, seed=seed + 41)
    mortar1, block1 = _make_ashlar_courses(QH, QW, rows=8, cols=10, seed=seed + 43)

    # Match lower-bowl gleaming metallic luminance 1:1 so bottom & top read as ONE continuous museum cast!
    # Quadrant 0 (PIL y=512..1024, x=0..1024 -> UV u=0..0.5, v=0.50..0.75): Primary Textured Masonry
    grain0 = np.clip((fbm_q0 - 0.5) * 0.34 + macro_hp * 0.95 + hi_q0 * 0.08 + block0, -0.45, 0.45)
    q0_shade = np.clip(0.95 + grain0 * 0.48 - mortar0 * 0.22, 0.32, 1.14)
    q0_alb = np.clip(prim_rgb[None, None, :] * q0_shade[..., None], 0.06, 0.95)
    q0_ao = np.clip(0.92 - mortar0 * 0.34 + grain0 * 0.20, 0.36, 1.0)
    q0_rgh = np.clip(prim_rgh + mortar0 * 0.26 - grain0 * 0.24, 0.14, 0.72)
    q0_met = np.clip(prim_met - mortar0 * 0.28, 0.52, 0.96)
    q0_hgt = np.clip(0.60 + grain0 * 0.58 - mortar0 * 0.36, 0.08, 0.96)

    albedo_full[512:1024, 0:1024] = q0_alb
    orm_full[512:1024, 0:1024] = np.stack([q0_ao, q0_rgh, q0_met], axis=-1)
    height_full[512:1024, 0:1024] = q0_hgt

    # Quadrant 1 (PIL y=512..1024, x=1024..2048 -> UV u=0.5..1.0, v=0.50..0.75): Secondary Gold/Burnished Masonry
    grain1 = np.clip((fbm_q1 - 0.5) * 0.30 + macro_hp * 0.85 + hi_q1 * 0.06 + block1, -0.45, 0.45)
    q1_shade = np.clip(0.94 + grain1 * 0.42 - mortar1 * 0.20, 0.34, 1.14)
    q1_alb = np.clip(sec_rgb[None, None, :] * q1_shade[..., None], 0.08, 0.96)
    q1_ao = np.clip(0.93 - mortar1 * 0.32 + grain1 * 0.18, 0.38, 1.0)
    q1_rgh = np.clip(sec_rgh + mortar1 * 0.24 - grain1 * 0.20, 0.13, 0.68)
    q1_met = np.clip(sec_met - mortar1 * 0.24, 0.58, 0.97)
    q1_hgt = np.clip(0.62 + grain1 * 0.52 - mortar1 * 0.32, 0.10, 0.96)

    albedo_full[512:1024, 1024:2048] = q1_alb
    orm_full[512:1024, 1024:2048] = np.stack([q1_ao, q1_rgh, q1_met], axis=-1)
    height_full[512:1024, 1024:2048] = q1_hgt

    # Quadrant 2 (PIL y=0..512, x=0..1024 -> UV u=0..0.5, v=0.75..1.00): High-Relief Filigree Lattice & Rosettes
    fil = _make_filigree_lattice(QH, QW)
    q2_bg = prim_rgb * 0.26  # Deep oxidized cast recess behind raised golden/burnished lacework!
    q2_fg = sec_rgb * 0.96
    q2_alb = np.clip(
        (q2_bg[None, None, :] * (1.0 - fil[..., None]) + q2_fg[None, None, :] * fil[..., None])
        * (0.94 + macro_hp[..., None] * 0.45),
        0.03, 0.95,
    )
    q2_ao = np.clip(0.28 + fil * 0.72, 0.22, 1.0)
    q2_rgh = np.clip(0.62 - fil * 0.40, 0.16, 0.78)
    q2_met = np.clip(0.45 + fil * 0.50, 0.35, 0.96)
    q2_hgt = np.clip(0.16 + fil * 0.78 + macro_hp * 0.18, 0.06, 0.98)

    albedo_full[0:512, 0:1024] = q2_alb
    orm_full[0:512, 0:1024] = np.stack([q2_ao, q2_rgh, q2_met], axis=-1)
    height_full[0:512, 0:1024] = q2_hgt

    # Quadrant 3a (PIL y=0..512, x=1024..1536 -> UV u=0.50..0.75, v=0.75..1.00): Planished Burnished Cupola/Dome Metal
    fbm_d, hi_d = _make_fbm_grid(QH, 512, seed=seed + 47, octaves=((16, 0.45), (64, 0.35), (192, 0.20)))
    dy_g, dx_g = np.mgrid[0:QH, 0:512].astype(np.float32)
    ribs = np.cos((dx_g / 512.0) * 16.0 * math.pi) * 0.5 + 0.5  # subtle vertical dome fluting ribs!
    d_pits = (fbm_d - 0.5) * 0.22 + (ribs - 0.5) * 0.18 + hi_d * 0.03
    q3a_alb = np.clip(burn_rgb[None, None, :] * (0.92 + d_pits[..., None] * 0.35), 0.12, 0.96)
    q3a_ao = np.clip(0.86 + d_pits * 0.28, 0.55, 1.0)
    q3a_rgh = np.clip(0.21 - d_pits * 0.16, 0.11, 0.38)
    q3a_met = np.clip(0.95 - (1.0 - ribs) * 0.04, 0.86, 0.98)
    q3a_hgt = np.clip(0.58 + d_pits * 0.65, 0.20, 0.95)

    albedo_full[0:512, 1024:1536] = q3a_alb
    orm_full[0:512, 1024:1536] = np.stack([q3a_ao, q3a_rgh, q3a_met], axis=-1)
    height_full[0:512, 1024:1536] = q3a_hgt

    # Quadrant 3b (PIL y=0..512, x=1536..2048 -> UV u=0.75..1.00, v=0.75..1.00): Deep Oxidized Hollow Cavity
    fbm_c, hi_c = _make_fbm_grid(QH, 512, seed=seed + 53, octaves=((16, 0.5), (64, 0.5)))
    cv = np.clip(0.028 + (fbm_c - 0.5) * 0.018 + hi_c * 0.004, 0.012, 0.055)
    q3b_alb = np.stack([cv * 1.12, cv * 0.96, cv * 0.78], axis=-1)
    q3b_ao = np.full((QH, 512), 0.18, dtype=np.float32)
    q3b_rgh = np.clip(0.86 + (fbm_c - 0.5) * 0.08, 0.72, 0.96)
    q3b_met = np.full((QH, 512), 0.16, dtype=np.float32)
    q3b_hgt = np.clip(0.10 + (fbm_c - 0.5) * 0.08, 0.04, 0.22)

    albedo_full[0:512, 1536:2048] = q3b_alb
    orm_full[0:512, 1536:2048] = np.stack([q3b_ao, q3b_rgh, q3b_met], axis=-1)
    height_full[0:512, 1536:2048] = q3b_hgt

    # Convert to PIL & save UV-registered 1024x1024 POM heightmap!
    alb_img = Image.fromarray((np.clip(albedo_full, 0, 1) * 255).astype(np.uint8), "RGB")
    orm_img = Image.fromarray((np.clip(orm_full, 0, 1) * 255).astype(np.uint8), "RGB")
    hgt_img = Image.fromarray((np.clip(height_full, 0, 1) * 255).astype(np.uint8), "L")

    if out_hmap_path:
        hgt_img.resize((1024, 1024), Image.Resampling.LANCZOS).save(out_hmap_path, "WEBP", quality=92)

    m_name = mat_name or f"FM_{sku}_PhotoSphere"
    mat = bpy.data.materials.new(m_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = _load_packed_image(f"{sku}_unified_albedo", alb_img, "sRGB", use_jpeg=True)
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = _load_packed_image(f"{sku}_unified_orm", orm_img, "Non-Color", use_jpeg=True)
    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = _load_normal_image(f"{sku}_unified_normal", hgt_img, strength=1.35)

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.55

    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    gltf_ao = bpy.data.node_groups.get("glTF Material Output")
    if gltf_ao is None:
        gltf_ao = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        gltf_ao.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    ao_node = nt.nodes.new("ShaderNodeGroup")
    ao_node.node_tree = gltf_ao
    nt.links.new(sep.outputs["Red"], ao_node.inputs["Occlusion"])

    # Also sample each sphere's REAL upper-hemisphere photo (`0.04..y_top`) so 3D upper structures
    # & equatorial battlements register directly to the exact gold/silver/tower regions of its photo!
    up_crop = pano.crop((0, int(round(pH * 0.04)), pW, max(int(round(pH * 0.06)), int(round(pH * y_top)))))
    up_arr = np.asarray(up_crop.resize((1024, 256), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    if abs(roll_frac) > 1e-4:
        up_arr = np.roll(up_arr, shift=int(1024 * roll_frac), axis=1)
    up_luma = 0.299 * up_arr[..., 0] + 0.587 * up_arr[..., 1] + 0.114 * up_arr[..., 2]
    if mode == "silver_gold":
        up_acc = np.clip((up_arr[..., 0] - up_arr[..., 2] - 0.055) / 0.20, 0.0, 1.0)
    else:
        up_acc = np.clip((up_luma - 0.38) / 0.36, 0.0, 1.0)

    # Top 7% rim strip of the lower-wall photo directly drives equatorial merlon colors & bastion peaks!
    rim_rows = max(4, int(LH_IN * 0.07))
    rim_acc_1d = hi_w[:rim_rows, :].mean(axis=0).astype(np.float32)
    rim_hgt_1d = lo_hgt[:rim_rows, :].mean(axis=0).astype(np.float32)

    return mat, lo_disp_smooth, {
        "rim_acc": rim_acc_1d,
        "rim_hgt": rim_hgt_1d,
        "up_acc": up_acc,
        "up_luma": up_luma,
    }


# ---------------------------------------------------------------------------
# 2. Atlas-Aware Architectural Geometry Primitives (Zero UV Stretching!)
# ---------------------------------------------------------------------------

def _assign_quadrant_box_uvs(bm, faces, quad_id, uv_layer, uv_scale=22.0):
    """
    Assign crisp true-scale tri-planar box UVs strictly inside `QUAD_BOXES[quad_id]`
    so every wall, roof, stair, dome, and flank has zero stretching AND zero POM seam bleed!
    """
    u0, u1, v0, v1 = QUAD_BOXES[quad_id]
    du, dv = (u1 - u0), (v1 - v0)
    for f in faces:
        f.material_index = 0  # ALL faces share the ONE unified PhotoSphere material!
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        # Compute local projected coordinates per face & center inside the safe tile window
        coords = []
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                s, t = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay:
                s, t = co.y * uv_scale, co.z * uv_scale
            else:
                s, t = co.x * uv_scale, co.z * uv_scale
            coords.append((s, t))
        # Wrap face centroid cleanly into [0.15, 0.85] of quadrant & clamp vertices strictly inside [0, 1]!
        sc = sum(c[0] for c in coords) / len(coords)
        tc = sum(c[1] for c in coords) / len(coords)
        # Deterministic pseudo-random offset from centroid so adjacent roofs/walls show rich unique grain!
        s_off = (sc % 0.65) + 0.175 - sc
        t_off = (tc % 0.65) + 0.175 - tc
        # If a large face exceeds 0.90 span, scale it down gently to fit strictly inside the padded box
        s_vals = [c[0] + s_off for c in coords]
        t_vals = [c[1] + t_off for c in coords]
        s_span = max(s_vals) - min(s_vals)
        t_span = max(t_vals) - min(t_vals)
        s_mid = 0.5 * (max(s_vals) + min(s_vals))
        t_mid = 0.5 * (max(t_vals) + min(t_vals))
        s_fit = min(1.0, 0.92 / max(s_span, 1e-5))
        t_fit = min(1.0, 0.92 / max(t_span, 1e-5))
        for lp, (sv, tv) in zip(f.loops, zip(s_vals, t_vals)):
            lu = min(0.98, max(0.02, 0.5 + (sv - s_mid) * s_fit))
            lv = min(0.98, max(0.02, 0.5 + (tv - t_mid) * t_fit))
            lp[uv_layer].uv = (u0 + lu * du, v0 + lv * dv)


def _add_box(bm, sx, sy, sz, mat4, quad_id, uvl, uv_scale=18.0):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.transform(bm, matrix=mat4 @ Matrix.Diagonal((sx, sy, sz, 1.0)), verts=verts)
    vset = set(verts)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    _assign_quadrant_box_uvs(bm, faces, quad_id, uvl, uv_scale=uv_scale)
    return faces


def _add_cyl(bm, r1, r2, h, segs, mat4, quad_id, uvl, smooth=True, uv_scale=20.0):
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h)
    verts = ret["verts"]
    bmesh.ops.transform(bm, matrix=mat4, verts=verts)
    vset = set(verts)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    for f in faces:
        f.smooth = smooth
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    _assign_quadrant_box_uvs(bm, faces, quad_id, uvl, uv_scale=uv_scale)
    return faces


def _add_dome(bm, r, h_scale, mat4, quad_id, uvl, u_segs=14, v_segs=6, ribbed=False):
    rings = []
    for vi in range(v_segs):
        t = vi / float(v_segs)
        ang = t * (math.pi * 0.5)
        rr = r * math.cos(ang)
        zz = r * h_scale * math.sin(ang) - (0.0007 if vi == 0 else 0.0)
        row = []
        for s in range(u_segs):
            a = 2.0 * math.pi * s / u_segs
            r_cur = rr * (1.0 + (0.055 * math.cos(u_segs * 0.5 * a) if ribbed else 0.0))
            row.append(bm.verts.new(mat4 @ Vector((r_cur * math.cos(a), r_cur * math.sin(a), zz))))
        rings.append(row)
    apex = bm.verts.new(mat4 @ Vector((0.0, 0.0, r * h_scale)))
    faces = []
    for vi in range(len(rings) - 1):
        r0, r1 = rings[vi], rings[vi + 1]
        for s in range(u_segs):
            sn = (s + 1) % u_segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
            faces.append(f)
    for s in range(u_segs):
        sn = (s + 1) % u_segs
        f = bm.faces.new((rings[-1][s], rings[-1][sn], apex))
        f.smooth = True
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    _assign_quadrant_box_uvs(bm, faces, quad_id, uvl, uv_scale=24.0)
    return faces


def _add_onion_dome(bm, r, h, mat4, quad_id, uvl, u_segs=16):
    prof = [(0.54, 0.0), (0.88, 0.16), (1.04, 0.32), (0.98, 0.48), (0.72, 0.64), (0.38, 0.78), (0.14, 0.90), (0.05, 0.97)]
    rings = []
    for rf, zf in prof:
        rings.append([bm.verts.new(mat4 @ Vector((r * rf * math.cos(2 * math.pi * s / u_segs), r * rf * math.sin(2 * math.pi * s / u_segs), h * zf))) for s in range(u_segs)])
    apex = bm.verts.new(mat4 @ Vector((0.0, 0.0, h * 1.08)))
    faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(u_segs):
            sn = (s + 1) % u_segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
            faces.append(f)
    for s in range(u_segs):
        sn = (s + 1) % u_segs
        f = bm.faces.new((rings[-1][s], rings[-1][sn], apex))
        f.smooth = True
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    _assign_quadrant_box_uvs(bm, faces, quad_id, uvl, uv_scale=26.0)
    return faces


def _add_curved_arch_band(bm, ax, y_pos, spring_z, arch_r, depth, thick, mat4, quad_id, uvl, segs=6, pointed=False):
    """Build either a smooth semicircular or pointed Gothic/Islamic arch eyebrow."""
    for k in range(segs):
        t0 = k / float(segs)
        t1 = (k + 1) / float(segs)
        tm = 0.5 * (t0 + t1)
        am = math.pi * tm
        if pointed:
            # Pointed ogee apex rises 35% higher than semicircular radius!
            px = ax + math.cos(am) * arch_r
            pz = spring_z + (math.sin(am) ** 0.72) * (arch_r * 1.32)
            # Tangent slope
            px0 = math.cos(math.pi * t0) * arch_r
            pz0 = (math.sin(math.pi * t0) ** 0.72) * (arch_r * 1.32)
            px1 = math.cos(math.pi * t1) * arch_r
            pz1 = (math.sin(math.pi * t1) ** 0.72) * (arch_r * 1.32)
            seg_len = math.hypot(px1 - px0, pz1 - pz0) * 1.25
            rot_y = math.atan2(pz1 - pz0, px1 - px0)
        else:
            px = ax + math.cos(am) * arch_r
            pz = spring_z + math.sin(am) * arch_r
            seg_len = arch_r * (math.pi / segs) * 1.28
            rot_y = am - math.pi * 0.5
        _add_box(bm, seg_len, depth, thick, mat4 @ Matrix.Translation((px, y_pos, pz)) @ Matrix.Rotation(rot_y, 4, "Y"), quad_id, uvl)


# ---------------------------------------------------------------------------
# 3. 12+ Distinct Old City Jerusalem Architectural Archetypes (K020 01..03.jpg!)
# ---------------------------------------------------------------------------

def arch_colonnade_bridge(bm, w, d, h, M, q_wall, q_acc, uvl, n_bays=2):
    """Open 2-bay or 3-bay colonnade loggia bridge with slender turned columns & gold cornice (01.jpg, 02.jpg!)."""
    hw, hd = w * 0.5, d * 0.5
    # Deep recessed shadow void behind open colonnade
    _add_box(bm, w * 0.94, d * 0.45, h * 0.92, M @ Matrix.Translation((0.0, hd * 0.55, h * 0.46)), q_wall, uvl)
    _add_box(bm, w * 0.84, 0.0016, h * 0.80, M @ Matrix.Translation((0.0, 0.001, h * 0.42)), 4, uvl)
    # Slender turned front columns & horseshoe arch lintels
    bay_w = w / float(n_bays)
    col_r = min(0.0015, bay_w * 0.12)
    spring_z = h * 0.54
    for i in range(n_bays + 1):
        cx = -hw + i * bay_w
        if i in (0, n_bays):
            _add_box(bm, col_r * 2.4, d * 0.42, h, M @ Matrix.Translation((cx + (-col_r if i == n_bays else col_r), -hd + d * 0.21, h * 0.5)), q_wall, uvl)
        else:
            _add_cyl(bm, col_r, col_r * 0.92, spring_z, 10, M @ Matrix.Translation((cx, -hd + 0.0022, spring_z * 0.5)), q_wall, uvl)
            _add_box(bm, col_r * 2.8, 0.0038, 0.0018, M @ Matrix.Translation((cx, -hd + 0.0022, spring_z)), q_acc, uvl)
    for b in range(n_bays):
        ax = -hw + (b + 0.5) * bay_w
        _add_curved_arch_band(bm, ax, -hd + 0.0020, spring_z, bay_w * 0.42, 0.0044, 0.0018, M, q_acc, uvl, segs=5)
    # Continuous projecting gold bridge entablature & top walkway parapet!
    _add_box(bm, w * 1.04, d * 0.55, h * 0.22, M @ Matrix.Translation((0.0, -hd + d * 0.25, h * 0.89)), q_acc, uvl)
    _add_box(bm, w * 1.02, 0.0024, 0.0026, M @ Matrix.Translation((0.0, -hd + 0.0012, h + 0.0012)), q_wall, uvl)
    # Circular oculus boss above middle column (01.jpg!)
    if n_bays == 2:
        _add_cyl(bm, 0.0012, 0.0012, 0.0020, 8, M @ Matrix.Translation((0.0, -hd - 0.0002, h * 0.88)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 4, uvl)


def arch_diagonal_stairway(bm, w, d, h, M, q_wall, q_acc, uvl, flip=1.0):
    """Diagonal stepped Old City stone staircase & flying ramp cutting upward across levels (02.jpg, 03.jpg!)."""
    hw, hd = w * 0.5, d * 0.5
    # Back retaining wall with tucked-under arched cellar vault on the high side
    _add_box(bm, w * 0.96, d * 0.52, h * 1.08, M @ Matrix.Translation((0.0, hd * 0.46, h * 0.54)), q_wall, uvl)
    _add_box(bm, w * 0.34, 0.0016, h * 0.46, M @ Matrix.Translation((flip * hw * 0.38, -hd + 0.0038, h * 0.23)), 4, uvl)
    _add_curved_arch_band(bm, flip * hw * 0.38, -hd + 0.0026, h * 0.32, w * 0.19, 0.0038, 0.0016, M, q_wall, uvl, segs=5)
    # 7 physical carved stone stair treads climbing diagonally from (-flip*hw, 0) to (+flip*hw, 1.15*h)!
    n_st = 7
    h_span = h * 1.18
    for si in range(n_st):
        t = (si + 0.5) / float(n_st)
        sx_p = flip * (-hw + t * w)
        sz_p = t * h_span
        step_w = (w / n_st) * 1.18
        step_h = (h_span / n_st) * 1.15
        # Stair tread & solid stone riser support below
        _add_box(bm, step_w, d * 0.44, sz_p, M @ Matrix.Translation((sx_p, -hd + d * 0.24, sz_p * 0.5)), q_wall, uvl)
        _add_box(bm, step_w * 1.04, d * 0.48, 0.0014, M @ Matrix.Translation((sx_p, -hd + d * 0.24, sz_p + 0.0005)), q_acc if si % 2 == 0 else q_wall, uvl)
    # Slanted stone parapet handrail running along front of staircase (02.jpg!)
    slope_len = math.hypot(w, h_span)
    slope_ang = math.atan2(h_span, w) * (-flip)
    _add_box(bm, slope_len, 0.0024, 0.0032, M @ Matrix.Translation((0.0, -hd + 0.0012, h_span * 0.5 + 0.0022)) @ Matrix.Rotation(slope_ang, 4, "Y"), q_acc, uvl)


def arch_corbel_chalice_tower(bm, w, d, h, M, q_wall, q_acc, uvl):
    """Flared chalice/corbel lookout tower topped by low golden dome (iconic 01.jpg tower above Mary Magdalene!)."""
    # Slender tapered octagonal pedestal shaft flaring out to wide bracketed balcony
    tw = min(w * 0.68, 0.015)
    _add_cyl(bm, tw * 0.34, tw * 0.42, h * 0.55, 8, M @ Matrix.Translation((0.0, -0.001, h * 0.275)), q_wall, uvl, smooth=False)
    # Flared chalice corbel capital!
    _add_cyl(bm, tw * 0.42, tw * 0.72, h * 0.30, 8, M @ Matrix.Translation((0.0, -0.001, h * 0.70)), q_acc, uvl, smooth=False)
    # Balcony cornice & dark slit window
    _add_box(bm, tw * 1.30, tw * 1.15, h * 0.24, M @ Matrix.Translation((0.0, -0.001, h * 0.96)), q_wall, uvl)
    _add_box(bm, tw * 0.22, 0.0022, h * 0.24, M @ Matrix.Translation((0.0, -tw * 0.58, h * 0.94)), 4, uvl)
    # Low burnished dome crown
    _add_dome(bm, tw * 0.58, 0.78, M @ Matrix.Translation((0.0, -0.001, h * 1.08)), 3, uvl, u_segs=14, v_segs=6)


def arch_filigree_sanctuary(bm, w, d, h, M, q_wall, q_acc, uvl):
    """Pointed Gothic/Islamic arch sanctuary inset with embossed filigree latticework & pitched gable (01.jpg, 03.jpg!)."""
    hw, hd = w * 0.5, d * 0.5
    _add_box(bm, w * 0.96, d * 0.62, h, M @ Matrix.Translation((0.0, hd * 0.36, h * 0.5)), q_wall, uvl)
    # Recessed EMBOSSED FILIGREE LATTICE panel inside arch (Atlas Quadrant 2!)
    _add_box(bm, w * 0.54, 0.0018, h * 0.68, M @ Matrix.Translation((0.0, -hd + 0.0036, h * 0.38)), 2, uvl, uv_scale=15.0)
    # Flanking piers + pointed arch surround in accent metal
    pw = w * 0.24
    _add_box(bm, pw, 0.0044, h, M @ Matrix.Translation((-hw + pw * 0.5, -hd + 0.0022, h * 0.5)), q_wall, uvl)
    _add_box(bm, pw, 0.0044, h, M @ Matrix.Translation((hw - pw * 0.5, -hd + 0.0022, h * 0.5)), q_wall, uvl)
    _add_curved_arch_band(bm, 0.0, -hd + 0.0018, h * 0.42, w * 0.28, 0.0048, 0.0018, M, q_acc, uvl, segs=6, pointed=True)
    # Circular oculus bosses in spandrels
    for sx in (-hw * 0.68, hw * 0.68):
        _add_cyl(bm, 0.0011, 0.0011, 0.0018, 8, M @ Matrix.Translation((sx, -hd - 0.0002, h * 0.82)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 4, uvl)
    # Sculpted triangular pitched gable pediment roof!
    gh = min(0.0075, w * 0.38)
    for sgn in (-1.0, 1.0):
        slen = math.hypot(hw * 1.02, gh)
        ang = math.atan2(gh, hw * 1.02)
        _add_box(bm, slen, d * 0.88, 0.0020, M @ Matrix.Translation((sgn * hw * 0.48, 0.0, h + gh * 0.50)) @ Matrix.Rotation(sgn * ang, 4, "Y"), q_acc, uvl)
    _add_box(bm, w * 0.64, d * 0.78, gh * 0.60, M @ Matrix.Translation((0.0, 0.0005, h + gh * 0.28)), q_wall, uvl)


def arch_octagonal_rotunda(bm, w, d, h, M, q_wall, q_acc, uvl, conical=False):
    """Octagonal/cylindrical stone drum rotunda with clerestory arches & ribbed cupola or Dormition conical roof!"""
    r = min(w, d) * 0.46
    # Square terraced podium base
    _add_box(bm, w * 0.94, d * 0.90, h * 0.42, M @ Matrix.Translation((0.0, 0.0, h * 0.21)), q_wall, uvl)
    # Octagonal drum rising proudly above podium
    drum_h = h * 0.68
    _add_cyl(bm, r, r * 0.96, drum_h, 8, M @ Matrix.Translation((0.0, -0.0005, h * 0.42 + drum_h * 0.5)), q_wall, uvl, smooth=False)
    # Recessed clerestory arch windows around the front facets
    for k in (-2, -1, 0, 1, 2):
        ang = k * (math.pi * 0.25)
        _add_box(bm, r * 0.34, 0.0020, drum_h * 0.48,
                 M @ Matrix.Translation((r * 0.95 * math.sin(ang), -0.0005 - r * 0.95 * math.cos(ang), h * 0.42 + drum_h * 0.52)) @ Matrix.Rotation(ang, 4, "Z"),
                 4, uvl)
    # Accent cornice collar + either ribbed burnished cupola OR steep conical Dormition spire!
    z_top = h * 0.42 + drum_h
    _add_cyl(bm, r * 1.05, r * 1.02, 0.0022, 12, M @ Matrix.Translation((0.0, -0.0005, z_top)), q_acc, uvl, smooth=False)
    if conical:
        _add_cyl(bm, r * 0.96, 0.0012, r * 1.45, 14, M @ Matrix.Translation((0.0, -0.0005, z_top + r * 0.72)), 3, uvl, smooth=True)
    else:
        _add_dome(bm, r * 0.92, 0.88, M @ Matrix.Translation((0.0, -0.0005, z_top + 0.0008)), 3, uvl, u_segs=16, v_segs=7, ribbed=True)


def arch_barrel_vault_khan(bm, w, d, h, M, q_wall, q_acc, uvl):
    """Vaulted semicircular stone barrel-roof bazaar/khan with transverse ribs & recessed arched doors."""
    hw, hd = w * 0.5, d * 0.5
    body_h = h * 0.72
    _add_box(bm, w * 0.96, d * 0.55, body_h, M @ Matrix.Translation((0.0, hd * 0.40, body_h * 0.5)), q_wall, uvl)
    # Twin recessed arched portals
    for sgn in (-1.0, 1.0):
        px = sgn * w * 0.24
        _add_box(bm, w * 0.24, 0.0018, body_h * 0.68, M @ Matrix.Translation((px, -hd + 0.0038, body_h * 0.34)), 4, uvl)
        _add_curved_arch_band(bm, px, -hd + 0.0022, body_h * 0.46, w * 0.14, 0.0040, 0.0016, M, q_acc, uvl, segs=5)
    for px in (-hw + w * 0.08, 0.0, hw - w * 0.08):
        _add_box(bm, w * 0.14, 0.0042, body_h, M @ Matrix.Translation((px, -hd + 0.0021, body_h * 0.5)), q_wall, uvl)
    # Horizontal half-cylinder stone barrel vault roof + 3 transverse accent stone ribs!
    vr = d * 0.46
    _add_cyl(bm, vr, vr, w * 0.94, 14, M @ Matrix.Translation((0.0, 0.0, body_h)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"), q_wall, uvl, smooth=True)
    for rx in (-w * 0.34, 0.0, w * 0.34):
        _add_cyl(bm, vr * 1.07, vr * 1.07, 0.0020, 14, M @ Matrix.Translation((rx, 0.0, body_h)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"), q_acc, uvl, smooth=True)


def arch_stepped_fortress_wall(bm, w, d, h, M, q_wall, q_acc, uvl, sawtooth=True):
    """Jagged fortress rampart with sawtooth triangular OR notched merlons, embrasure slits & terrace courtyard (03.jpg!)."""
    hw, hd = w * 0.5, d * 0.5
    # Low recessed rear courtyard + tall proud front parapet wall
    _add_box(bm, w * 0.94, d * 0.64, h * 0.62, M @ Matrix.Translation((0.0, hd * 0.30, h * 0.31)), q_wall, uvl)
    _add_box(bm, w * 0.98, d * 0.36, h, M @ Matrix.Translation((0.0, -hd + d * 0.18, h * 0.5)), q_wall, uvl)
    # Twin vertical arrow slits + low arched postern gate on one side
    for sx in (-w * 0.28, w * 0.26):
        _add_box(bm, 0.0018, 0.0022, h * 0.28, M @ Matrix.Translation((sx, -hd - 0.0001, h * 0.66)), 4, uvl)
    _add_box(bm, w * 0.24, 0.0020, h * 0.42, M @ Matrix.Translation((0.0, -hd - 0.0001, h * 0.21)), 4, uvl)
    _add_curved_arch_band(bm, 0.0, -hd - 0.0002, h * 0.34, w * 0.13, 0.0026, 0.0015, M, q_acc, uvl, segs=5)
    # Crown with authentic sawtooth triangular merlons (03.jpg!) or heavy notched gold crenellations
    n_m = max(4, int(round(w / 0.0040)))
    step = w / float(n_m)
    for mi in range(n_m):
        mx = -hw + (mi + 0.5) * step
        if sawtooth:
            _add_cyl(bm, step * 0.44, 0.0004, 0.0038, 4, M @ Matrix.Translation((mx, -hd + 0.0016, h + 0.0018)) @ Matrix.Rotation(math.pi * 0.25, 4, "Z"), q_acc, uvl, smooth=False)
        else:
            _add_box(bm, step * 0.58, 0.0030, 0.0032, M @ Matrix.Translation((mx, -hd + 0.0015, h + 0.0016)), q_acc, uvl)
    # Tiny miniature dome peeking out from the courtyard behind the rampart!
    _add_dome(bm, min(w, d) * 0.28, 0.85, M @ Matrix.Translation((w * 0.18, hd * 0.28, h * 0.62)), 3, uvl, u_segs=12, v_segs=5)


def arch_square_belfry_tower(bm, w, d, h, M, q_wall, q_acc, uvl):
    """Tall narrow 2-story square watchtower/belfry with flared cornice & pyramidal stone cap (02.jpg left, 03.jpg!)."""
    tw = min(w * 0.56, 0.014)
    th = h * 1.48  # rises proudly above neighboring roofs!
    # Low flanking wing beside the tall tower so it interlocks organically
    _add_box(bm, w * 0.96, d * 0.72, h * 0.68, M @ Matrix.Translation((0.0, 0.001, h * 0.34)), q_wall, uvl)
    _add_box(bm, w * 0.26, 0.0018, h * 0.44, M @ Matrix.Translation((w * 0.24, -d * 0.36 - 0.0001, h * 0.22)), 4, uvl)
    # Tall square watchtower shaft on left side
    tx = -w * 0.16
    _add_box(bm, tw, tw * 0.94, th, M @ Matrix.Translation((tx, -d * 0.14, th * 0.5)), q_wall, uvl)
    # Belt course + belfry arch slit + flared accent capital
    _add_box(bm, tw * 1.16, tw * 1.10, 0.0020, M @ Matrix.Translation((tx, -d * 0.14, th * 0.56)), q_acc, uvl)
    _add_box(bm, tw * 0.34, 0.0022, th * 0.20, M @ Matrix.Translation((tx, -d * 0.14 - tw * 0.47, th * 0.74)), 4, uvl)
    _add_box(bm, tw * 1.24, tw * 1.18, 0.0026, M @ Matrix.Translation((tx, -d * 0.14, th)), q_acc, uvl)
    # Pyramidal stone turret cap!
    _add_cyl(bm, tw * 0.78, 0.0008, tw * 0.75, 4, M @ Matrix.Translation((tx, -d * 0.14, th + tw * 0.38)) @ Matrix.Rotation(math.pi * 0.25, 4, "Z"), q_wall, uvl, smooth=False)


def arch_domed_courtyard(bm, w, d, h, M, q_wall, q_acc, uvl):
    """Low terraced courtyard wall with offset arched gateway, side garden terrace & burnished cupola."""
    hw, hd = w * 0.5, d * 0.5
    # Left higher domed hammam pavilion + right low recessed terrace courtyard!
    _add_box(bm, w * 0.52, d * 0.86, h * 0.88, M @ Matrix.Translation((-hw * 0.46, 0.0, h * 0.44)), q_wall, uvl)
    _add_box(bm, w * 0.20, 0.0020, h * 0.50, M @ Matrix.Translation((-hw * 0.46, -hd * 0.86, h * 0.25)), 4, uvl)
    _add_curved_arch_band(bm, -hw * 0.46, -hd * 0.86, h * 0.44, w * 0.12, 0.0032, 0.0016, M, q_acc, uvl, segs=5)
    _add_dome(bm, min(w * 0.25, d * 0.38), 0.86, M @ Matrix.Translation((-hw * 0.46, 0.0, h * 0.88)), 3, uvl, u_segs=14, v_segs=6)
    # Right recessed terrace wall + tiny stepped balcony + arched doorway
    _add_box(bm, w * 0.48, d * 0.62, h * 0.54, M @ Matrix.Translation((hw * 0.48, hd * 0.22, h * 0.27)), q_wall, uvl)
    _add_box(bm, w * 0.48, 0.0024, h * 0.20, M @ Matrix.Translation((hw * 0.48, -hd * 0.38, h * 0.60)), q_acc, uvl)
    _add_box(bm, w * 0.20, 0.0018, h * 0.36, M @ Matrix.Translation((hw * 0.48, -hd * 0.38 - 0.0002, h * 0.20)), 4, uvl)


def arch_asymmetric_gable_house(bm, w, d, h, M, q_wall, q_acc, uvl, flip=1.0):
    """Asymmetric Old City terraced house with sloped shed roof, arched porch & hooded balcony (01.jpg, 02.jpg!)."""
    hw, hd = w * 0.5, d * 0.5
    _add_box(bm, w * 0.96, d * 0.66, h * 0.88, M @ Matrix.Translation((0.0, hd * 0.30, h * 0.44)), q_wall, uvl)
    # Offset arched doorway + recessed interior shadow
    ax = -flip * w * 0.14
    _add_box(bm, w * 0.38, 0.0018, h * 0.60, M @ Matrix.Translation((ax, -hd + 0.0036, h * 0.30)), 4, uvl)
    _add_box(bm, w * 0.26, 0.0040, h * 0.88, M @ Matrix.Translation((-hw + w * 0.13, -hd + 0.0020, h * 0.44)), q_wall, uvl)
    _add_box(bm, w * 0.34, 0.0040, h * 0.96, M @ Matrix.Translation((hw - w * 0.17, -hd + 0.0020, h * 0.48)), q_wall, uvl)
    _add_curved_arch_band(bm, ax, -hd + 0.0018, h * 0.44, w * 0.21, 0.0044, 0.0017, M, q_acc, uvl, segs=6)
    # Slanted asymmetric shed/lean-to cornice roof + raised corner parapet!
    ang = flip * 0.28
    _add_box(bm, w * 1.04, d * 0.88, 0.0022, M @ Matrix.Translation((0.0, 0.0, h * 0.96)) @ Matrix.Rotation(ang, 4, "Y"), q_acc, uvl)
    _add_cyl(bm, 0.0012, 0.0012, 0.0018, 8, M @ Matrix.Translation((flip * hw * 0.58, -hd - 0.0001, h * 0.72)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 4, uvl)


def arch_minaret_textured(bm, pos, height, base_r, uvl):
    """Tall slender lathe-turned Jerusalem minaret mapped into unified PhotoSphere atlas (01..03.jpg!)."""
    M0 = Matrix.Translation(pos)
    _add_box(bm, base_r * 2.5, base_r * 2.5, height * 0.20, M0 @ Matrix.Translation((0.0, 0.0, height * 0.10)), 0, uvl)
    _add_cyl(bm, base_r * 1.04, base_r * 0.92, height * 0.38, 14, M0 @ Matrix.Translation((0.0, 0.0, height * 0.37)), 0, uvl, smooth=True)
    _add_cyl(bm, base_r * 1.46, base_r * 1.46, height * 0.052, 14, M0 @ Matrix.Translation((0.0, 0.0, height * 0.56)), 0, uvl, smooth=True)
    _add_cyl(bm, base_r * 1.52, base_r * 1.52, height * 0.018, 14, M0 @ Matrix.Translation((0.0, 0.0, height * 0.59)), 3, uvl, smooth=True)
    _add_cyl(bm, base_r * 0.86, base_r * 0.84, height * 0.20, 14, M0 @ Matrix.Translation((0.0, 0.0, height * 0.69)), 0, uvl, smooth=True)
    for k in range(4):
        ang = k * math.pi * 0.5
        _add_box(bm, base_r * 0.44, base_r * 0.30, height * 0.088,
                 M0 @ Matrix.Translation((math.cos(ang) * base_r * 0.82, math.sin(ang) * base_r * 0.82, height * 0.69)) @ Matrix.Rotation(ang + math.pi * 0.5, 4, "Z"),
                 4, uvl)
    _add_cyl(bm, base_r * 1.26, base_r * 1.26, height * 0.044, 14, M0 @ Matrix.Translation((0.0, 0.0, height * 0.80)), 0, uvl, smooth=True)
    _add_dome(bm, base_r * 0.96, 1.42, M0 @ Matrix.Translation((0.0, 0.0, height * 0.82)), 3, uvl, u_segs=12, v_segs=6)
    _add_cyl(bm, base_r * 0.16, base_r * 0.06, height * 0.068, 8, M0 @ Matrix.Translation((0.0, 0.0, height * 0.98)), 3, uvl, smooth=True)


def arch_mary_magdalene_textured(bm, pos, yaw_rad, uvl):
    """Hero 2-story Church of Mary Magdalene with embossed filigree windows & 3 golden onion domes (01.jpg!)."""
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw_rad, 4, "Z")
    w, d, h = 0.030, 0.019, 0.028
    _add_box(bm, w, d, h, M @ Matrix.Translation((0.0, 0.0, h * 0.5)), 0, uvl)
    # 2 tiers of triple arches with filigree medallions & raised golden studs (01.jpg!)
    for rz in (h * 0.28, h * 0.66):
        for rx in (-0.0088, 0.0, 0.0088):
            _add_box(bm, 0.0056, 0.0020, 0.0074, M @ Matrix.Translation((rx, -d * 0.5 - 0.0002, rz)), 2 if abs(rx) < 0.001 else 4, uvl)
            if abs(rx) > 0.001:
                _add_cyl(bm, 0.0016, 0.0016, 0.0018, 10, M @ Matrix.Translation((rx, -d * 0.5 - 0.0010, rz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 3, uvl)
    # Pitched silver gable + stepped lantern drum + 3 gleaming burnished onion domes!
    for sgn in (-1.0, 1.0):
        _add_box(bm, w * 0.58, d * 0.94, 0.0024, M @ Matrix.Translation((sgn * w * 0.25, 0.0, h + 0.0036)) @ Matrix.Rotation(sgn * 0.38, 4, "Y"), 0, uvl)
    _add_box(bm, 0.0115, 0.0115, 0.0068, M @ Matrix.Translation((0.0, 0.0, h + 0.0068)), 0, uvl)
    _add_onion_dome(bm, 0.0078, 0.0165, M @ Matrix.Translation((0.0, 0.0, h + 0.0100)), 3, uvl, u_segs=16)
    for sgn in (-1.0, 1.0):
        _add_onion_dome(bm, 0.0044, 0.0094, M @ Matrix.Translation((sgn * 0.0110, 0.0025, h + 0.0044)), 3, uvl, u_segs=12)


def arch_menorah_sanctuary_textured(bm, pos, yaw_rad, uvl, scale=1.0):
    """Hero 7-Branch Golden Menorah Sanctuary + broad gilded cupola (02.jpg & K150/00.jpg!)."""
    s = scale
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw_rad, 4, "Z")
    w, d, h = 0.028 * s, 0.017 * s, 0.028 * s
    _add_box(bm, w, d, h, M @ Matrix.Translation((0.0, 0.0, h * 0.5)), 0, uvl)
    _add_box(bm, w + 0.0018 * s, d + 0.0018 * s, 0.0024 * s, M @ Matrix.Translation((0.0, 0.0, h + 0.0010 * s)), 0, uvl)
    _add_dome(bm, 0.0124 * s, 0.68, M @ Matrix.Translation((0.0, 0.0, h + 0.0020 * s)), 3, uvl, u_segs=16, v_segs=6, ribbed=True)
    # Recessed sanctuary border + 7-branch curved Menorah relief
    yf = -d * 0.5 - 0.0010 * s
    zc = h * 0.54
    _add_box(bm, 0.0018 * s, 0.0022 * s, 0.0155 * s, M @ Matrix.Translation((0.0, yf, zc)), 3, uvl)
    _add_box(bm, 0.0068 * s, 0.0022 * s, 0.0018 * s, M @ Matrix.Translation((0.0, yf, zc - 0.0074 * s)), 3, uvl)
    for br_r in (0.0036 * s, 0.0060 * s, 0.0086 * s):
        segs = 8
        for k in range(segs):
            am = math.pi + math.pi * ((k + 0.5) / segs)
            px = math.cos(am) * br_r
            pz = zc + 0.0064 * s + math.sin(am) * (br_r * 0.92)
            seg_len = br_r * (math.pi / segs) * 1.28
            _add_box(bm, seg_len, 0.0020 * s, 0.0015 * s, M @ Matrix.Translation((px, yf, pz)) @ Matrix.Rotation(am - math.pi * 0.5, 4, "Y"), 3, uvl)


def arch_lion_bastion_textured(bm, pos, yaw_rad, uvl):
    """Hero 2-story Lion of Judah Citadel Bastion (03.jpg!)."""
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw_rad, 4, "Z")
    w, d, h = 0.025, 0.017, 0.032
    _add_box(bm, w, d, h, M @ Matrix.Translation((0.0, 0.0, h * 0.5)), 0, uvl)
    for mx in (-0.0085, -0.0028, 0.0028, 0.0085):
        _add_box(bm, 0.0034, 0.0034, 0.0036, M @ Matrix.Translation((mx, -d * 0.5 + 0.0016, h + 0.0018)), 1, uvl)
    # Recessed filigree panel + proud sculpted Lion relief
    _add_box(bm, 0.015, 0.0016, 0.018, M @ Matrix.Translation((0.0, -d * 0.5 - 0.0004, h * 0.55)), 2, uvl)
    # Lion silhouette strokes in burnished gold
    Ml = M @ Matrix.Translation((0.0, -d * 0.5 - 0.0015, h * 0.55))
    for px, pz, sx, sz, ry in [
        (0.0, -0.0006, 0.0034, 0.0062, 0.22), (-0.0005, 0.0038, 0.0040, 0.0038, 0.08),
        (0.0028, 0.0022, 0.0034, 0.0015, -0.35), (0.0024, 0.0002, 0.0032, 0.0014, -0.18),
        (0.0014, -0.0052, 0.0018, 0.0038, -0.26), (-0.0024, -0.0054, 0.0018, 0.0038, 0.28),
        (-0.0036, -0.0008, 0.0015, 0.0046, 0.25),
    ]:
        _add_box(bm, sx, 0.0018, sz, Ml @ Matrix.Translation((px, 0.0, pz)) @ Matrix.Rotation(ry, 4, "Y"), 3, uvl)


def arch_temple_pediment_textured(bm, pos, yaw_rad, uvl, scale=1.0):
    """Classical 4-column Temple Pediment facade with golden triangular gable (K150/00.jpg!)."""
    s = scale
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw_rad, 4, "Z")
    w, d, h = 0.026 * s, 0.016 * s, 0.022 * s
    _add_box(bm, w, d, h, M @ Matrix.Translation((0.0, 0.0, h * 0.5)), 0, uvl)
    _add_box(bm, w * 0.70, 0.0018 * s, h * 0.72, M @ Matrix.Translation((0.0, -d * 0.5 + 0.0022 * s, h * 0.42)), 4, uvl)
    for cx in (-0.34 * w, -0.11 * w, 0.11 * w, 0.34 * w):
        _add_cyl(bm, 0.0015 * s, 0.0014 * s, h * 0.86, 8, M @ Matrix.Translation((cx, -d * 0.5 - 0.0005 * s, h * 0.44)), 1, uvl)
    gh = 0.0098 * s
    _add_box(bm, w * 1.14, d * 0.96, 0.0025 * s, M @ Matrix.Translation((0.0, -0.0004 * s, h + 0.0012 * s)), 1, uvl)
    for sgn in (-1.0, 1.0):
        slen = math.hypot(w * 0.58, gh)
        ang = math.atan2(gh, w * 0.58)
        _add_box(bm, slen, d * 0.94, 0.0024 * s, M @ Matrix.Translation((sgn * w * 0.28, -0.0004 * s, h + gh * 0.52)) @ Matrix.Rotation(sgn * ang, 4, "Y"), 3, uvl)
    _add_box(bm, w * 0.62, d * 0.80, gh * 0.56, M @ Matrix.Translation((0.0, 0.0006 * s, h + gh * 0.30)), 2, uvl)


# ---------------------------------------------------------------------------
# 4. Complete Canonical Sphere Builder (Returns Single Unified Revolving Mesh!)
# ---------------------------------------------------------------------------

def build_unified_jerusalem_globe(
    sku,
    pano_path,
    y_top,
    y_bot,
    roll_frac,
    mode="silver_gold",
    seed=220,
    out_hmap_path=None,
    mat_name=None,
    n_tiers=8,
    n_merlons=72,
    merlon_scale=1.0,
    gold_wall_ratio=0.20,
    front_menorah=False,
    finial_scale=1.05,
    mini_mode=False,
):
    """
    Build the ENTIRE Jerusalem Sphere (lower photo-displaced bowl + equatorial fortified battlements +
    organically varied 12-archetype Old City upper hemisphere + dense terraced top-down Apex Acropolis)
    in canonical K020 coordinates (`z = 0.1375..0.4515`, equator `z = 0.293`, radius `0.158`) using
    ONE SINGLE UNIFIED `FM_<SKU>_PhotoSphere` PBR + POM material across top AND bottom!
    """
    mat_unified, lower_hgt, photo_reg = build_unified_sphere_atlas(
        sku, pano_path, y_top, y_bot, roll_frac, mode=mode, seed=seed,
        out_hmap_path=out_hmap_path, mat_name=mat_name,
    )
    rim_acc = photo_reg["rim_acc"]
    rim_hgt = photo_reg["rim_hgt"]
    up_acc = photo_reg["up_acc"]
    up_luma = photo_reg["up_luma"]

    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")

    # === PART 1: HIGH-RES LOWER ARCHITECTURAL WALL BOWL (UV v ∈ [0.025, 0.475]) ===
    # Broad smooth monumental vertex relief (3.2mm max from radius=9px low-pass heightmap) so curved
    # stone ramparts, arched gates & Lions of Judah catch clean museum speculars with ZERO crumpled foil noise!
    n_u, n_v = 200, 72
    H_map, W_map = lower_hgt.shape
    z_b0, z_b1 = 0.1375, 0.2935
    zs_prof = np.array([0.138, 0.146, 0.158, 0.172, 0.188, 0.207, 0.228, 0.252, 0.275, 0.294])
    rs_prof = np.array([0.026, 0.062, 0.094, 0.112, 0.124, 0.136, 0.146, 0.153, 0.157, 0.158])

    rings_lo = []
    for vi in range(n_v + 1):
        vf = vi / float(n_v)
        z = z_b0 + vf * (z_b1 - z_b0)
        r_base = float(np.interp(z, zs_prof, rs_prof))
        row = []
        for ui in range(n_u):
            uf = ui / float(n_u)
            phi = (uf - 0.5) * 2.0 * math.pi
            hx = int(uf * (W_map - 1)) % W_map
            hy = int(np.clip((1.0 - vf) * (H_map - 1), 0, H_map - 1))
            h_val = float(lower_hgt[hy, hx])
            edge_taper = math.sin(min(1.0, vf * 4.5) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - vf) * 6.0) * math.pi * 0.5)
            disp = (h_val - 0.56) * 0.0028 * edge_taper
            r = r_base + disp
            row.append(bm.verts.new((r * math.sin(phi), -r * math.cos(phi), z)))
        rings_lo.append(row)

    bot_c = bm.verts.new((0.0, 0.0, z_b0))
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm.faces.new((bot_c, rings_lo[0][un], rings_lo[0][ui]))
        f.smooth = True
        for lp in f.loops:
            lp[uvl].uv = (0.5, 0.026)

    for vi in range(n_v):
        v0 = 0.025 + (vi / float(n_v)) * 0.450
        v1 = 0.025 + ((vi + 1) / float(n_v)) * 0.450
        for ui in range(n_u):
            un = (ui + 1) % n_u
            u0 = ui / float(n_u)
            u1 = (ui + 1) / float(n_u)
            f = bm.faces.new((rings_lo[vi][ui], rings_lo[vi][un], rings_lo[vi + 1][un], rings_lo[vi + 1][ui]))
            f.smooth = True
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uvl].uv = uv

    # Sleek compact south-pole molded bearing ring right above the granite swivel stem
    # (cleanly covers south pole pinch in bottom-up views without breaking the authentic spherical silhouette!)
    _add_cyl(bm, 0.027, 0.042, 0.0055, 36, Matrix.Translation((0.0, 0.0, z_b0 + 0.0028)), 1, uvl, smooth=True)

    # Dark inner shelf floor behind the lower wall rim
    inner_top = [bm.verts.new((0.122 * math.sin((ui / float(n_u) - 0.5) * 2.0 * math.pi), -0.122 * math.cos((ui / float(n_u) - 0.5) * 2.0 * math.pi), z_b1 - 0.002)) for ui in range(n_u)]
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm.faces.new((rings_lo[-1][ui], rings_lo[-1][un], inner_top[un], inner_top[ui]))
        f.smooth = False
        for lp in f.loops:
            lp[uvl].uv = (0.88, 0.88)  # dark cavity quadrant

    # === PART 2: PHOTO-REGISTERED EQUATORIAL RAMPARTS & BASTION TURRETS ===
    # Sample each merlon's color & bastion prominence directly from the top rim of the SKU's own wall photo!
    z_rim = 0.2925
    r_rim = 0.1578
    rim_acc_thresh = float(np.percentile(rim_acc, 58))
    rim_hgt_thresh = float(np.percentile(rim_hgt, 78))
    for i in range(n_merlons):
        uf = i / float(n_merlons)
        phi = (uf - 0.5) * 2.0 * math.pi
        deg = math.degrees(phi)
        rx_idx = int(uf * (len(rim_acc) - 1)) % len(rim_acc)
        # Window average across the merlon's span so color transitions match the photo wall directly below!
        w_half = max(2, len(rim_acc) // (n_merlons * 2))
        idxs = [(rx_idx + k) % len(rim_acc) for k in range(-w_half, w_half + 1)]
        loc_acc = float(np.mean(rim_acc[idxs]))
        loc_hgt = float(np.mean(rim_hgt[idxs]))
        is_acc = loc_acc > max(0.24, rim_acc_thresh)
        is_bastion_peak = loc_hgt > rim_hgt_thresh
        q_par = 1 if is_acc else 0
        r_cur = r_rim + (0.0028 if is_bastion_peak else 0.0)
        h_boost = 1.24 if is_bastion_peak else 1.0
        pos_m = Vector((r_cur * math.sin(phi), -r_cur * math.cos(phi), z_rim))
        M = Matrix.Translation(pos_m) @ Matrix.Rotation(phi, 4, "Z")
        seg_w = (2.0 * math.pi * r_cur / n_merlons) * 1.08
        _add_box(bm, seg_w, 0.0086 if is_bastion_peak else 0.0076, 0.0068 * merlon_scale * h_boost, M @ Matrix.Translation((0.0, 0.0, 0.0018 * merlon_scale * h_boost)), q_par, uvl)
        # Alternate sawtooth triangular merlons (03.jpg!) & square crenellations (02.jpg!) by sector
        if (-92 <= deg <= -24) or (110 <= deg <= 165):
            _add_cyl(bm, seg_w * 0.42, 0.0005, 0.0062 * merlon_scale * h_boost, 4, M @ Matrix.Translation((0.0, -0.0003, 0.0076 * merlon_scale * h_boost)) @ Matrix.Rotation(math.pi * 0.25, 4, "Z"), 3 if is_acc else 0, uvl, smooth=False)
        else:
            _add_box(bm, seg_w * 0.58, 0.0084, 0.0060 * merlon_scale * h_boost, M @ Matrix.Translation((0.0, -0.0002, 0.0076 * merlon_scale * h_boost)), 3 if is_acc else 0, uvl)
        _add_box(bm, seg_w * 0.96, 0.0046, 0.0024, M @ Matrix.Translation((0.0, -0.0022, -0.0018)), q_par, uvl)
        _add_cyl(bm, 0.0017, 0.0012, 0.0020, 8, M @ Matrix.Translation((0.0, -0.0044, -0.0046)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 3 if (i % 2 == 0 or is_acc) else 0, uvl)

    # Detect the top 6 distinct photographed watchtower bastion peaks along the equator rim & crown them in 3D!
    n_bins = 36
    bin_h = [float(np.mean(rim_hgt[int(b * len(rim_hgt) / n_bins):int((b + 1) * len(rim_hgt) / n_bins)])) for b in range(n_bins)]
    bin_a = [float(np.mean(rim_acc[int(b * len(rim_acc) / n_bins):int((b + 1) * len(rim_acc) / n_bins)])) for b in range(n_bins)]
    picked_bins = []
    for b in sorted(range(n_bins), key=lambda k: bin_h[k], reverse=True):
        if all(min((b - pb) % n_bins, (pb - b) % n_bins) >= 4 for pb in picked_bins):
            picked_bins.append(b)
            if len(picked_bins) >= 6:
                break
    for b in picked_bins:
        uf_b = (b + 0.5) / float(n_bins)
        phi_c = (uf_b - 0.5) * 2.0 * math.pi
        is_acc_b = bin_a[b] > max(0.24, rim_acc_thresh)
        q_t = 1 if is_acc_b else 0
        q_top = 3 if is_acc_b else 0
        hang, prot, nm = 5.2, 0.0062, 3
        r_c = r_rim + prot
        _add_box(bm, 2.0 * math.radians(hang) * r_c, 0.012, 0.012,
                 Matrix.Translation(((r_rim + prot * 0.55) * math.sin(phi_c), -(r_rim + prot * 0.55) * math.cos(phi_c), 0.2935)) @ Matrix.Rotation(phi_c, 4, "Z"),
                 q_t, uvl)
        for mi in range(nm):
            af = ((mi + 0.5) / nm) * 2.0 - 1.0
            ph = phi_c + af * math.radians(hang) * 0.85
            M = Matrix.Translation((r_c * math.sin(ph), -r_c * math.cos(ph), 0.3022)) @ Matrix.Rotation(ph, 4, "Z")
            mw = (2.0 * math.radians(hang) * r_c / nm) * 0.56
            _add_box(bm, mw, 0.0088, 0.0078, M, q_top, uvl)

    # === PART 3: TEXTURED STEPPED BEDROCK SHELL + RECESSED HOLLOW CORE (ZERO SMOOTH BLACK GAPS TOP-DOWN!) ===
    # Innermost cavity stays cleanly behind vertical pierced windows; stepped masonry terraces fill alley floors!
    _add_dome(bm, 0.120, 0.94, Matrix.Translation((0.0, 0.0, 0.292)), 4, uvl, u_segs=32, v_segs=14)
    for tz, tr in [(0.302, 0.134), (0.319, 0.128), (0.336, 0.120), (0.352, 0.109), (0.368, 0.095), (0.384, 0.079), (0.400, 0.061), (0.414, 0.044)]:
        _add_cyl(bm, tr, tr * 0.96, 0.015, 24, Matrix.Translation((0.0, 0.0, tz)), 0, uvl, smooth=False)

    # === PART 4: ORGANIC MULTI-ARCHETYPE UPPER OLD CITY MOSAIC (DENSE INTERLOCKING — ZERO UNIFORM BLOCKS!) ===
    rng = np.random.default_rng(seed * 97 + 13)
    if n_tiers >= 8:
        tiers = [
            (0.293, 0.141, 28, 0.022, 0.024),
            (0.309, 0.136, 26, 0.022, 0.024),
            (0.326, 0.129, 24, 0.021, 0.023),
            (0.342, 0.120, 22, 0.021, 0.023),
            (0.358, 0.108, 19, 0.020, 0.022),
            (0.374, 0.094, 16, 0.020, 0.021),
            (0.390, 0.077, 13, 0.019, 0.020),
            (0.406, 0.056, 10, 0.019, 0.019),
        ]
    elif n_tiers == 7:
        tiers = [
            (0.293, 0.141, 26, 0.023, 0.025),
            (0.312, 0.135, 24, 0.023, 0.024),
            (0.331, 0.126, 21, 0.022, 0.023),
            (0.350, 0.114, 18, 0.021, 0.022),
            (0.369, 0.098, 15, 0.021, 0.021),
            (0.388, 0.079, 12, 0.020, 0.020),
            (0.406, 0.057,  9, 0.019, 0.019),
        ]
    else:  # 6 tiers for mini spheres & trophies
        tiers = [
            (0.293, 0.140, 22, 0.027, 0.026),
            (0.317, 0.132, 20, 0.026, 0.025),
            (0.341, 0.121, 17, 0.025, 0.024),
            (0.365, 0.105, 14, 0.024, 0.023),
            (0.388, 0.083, 11, 0.023, 0.021),
            (0.407, 0.057,  9, 0.021, 0.020),
        ]

    # Reserve exact zones for hero multi-story landmarks so they shine cleanly without intersection!
    if front_menorah:
        hero_zones = [(0, 0.0, 16.0), (1, 0.0, 16.0), (2, -38.0, 16.0), (3, -38.0, 16.0), (0, 62.0, 16.0), (1, 62.0, 16.0)]
    else:
        hero_zones = [(0, 54.0, 16.0), (1, 54.0, 16.0), (0, -124.0, 16.0), (1, -124.0, 16.0), (1, -46.0, 15.0), (2, -46.0, 15.0)]

    # Photo-guided archetype pools matching real photographed features at each (phi, elevation)!
    pool_bright_gold = ["rotunda_dome", "chalice_tower", "colonnade_2", "rotunda_cone", "colonnade_3"]
    pool_mid_wall = ["filigree_sanctuary", "stepped_fortress", "barrel_khan", "belfry_tower", "stepped_notched"]
    pool_shadow_terrace = ["stairway", "domed_courtyard", "gable_house", "colonnade_2", "stairway"]
    up_acc_thresh = float(np.percentile(up_acc, int(round((1.0 - gold_wall_ratio) * 100))))
    up_luma_hi = float(np.percentile(up_luma, 68))
    up_luma_lo = float(np.percentile(up_luma, 34))

    for r_idx, (zb, rad, n_b, bh, bd) in enumerate(tiers):
        # Organic uneven angular spacing (variable lot widths 0.72x..1.42x — NOT uniform blocks!)
        raw_weights = rng.uniform(0.72, 1.42, size=n_b)
        raw_weights /= raw_weights.sum()
        cum_ang = np.cumsum(np.concatenate([[0.0], raw_weights[:-1]])) * 360.0 + float(rng.uniform(0.0, 360.0))
        prev_type = ""
        # Elevation row inside the upper-hemisphere panorama (r_idx=0 bottom row .. last tier near top)
        uy = int(np.clip((1.0 - (r_idx + 0.5) / float(len(tiers))) * (up_acc.shape[0] - 1), 0, up_acc.shape[0] - 1))

        for bi in range(n_b):
            deg = ((cum_ang[bi] + 180.0) % 360.0) - 180.0
            if any(hz_r == r_idx and abs(((deg - hz_d + 180.0) % 360.0) - 180.0) < hz_sp for hz_r, hz_d, hz_sp in hero_zones):
                continue

            uf_b = ((deg + 180.0) / 360.0) % 1.0
            ux = int(uf_b * (up_acc.shape[1] - 1)) % up_acc.shape[1]
            ph_acc = float(up_acc[max(0, uy - 6):min(up_acc.shape[0], uy + 7), max(0, ux - 8):min(up_acc.shape[1], ux + 9)].mean())
            ph_lum = float(up_luma[max(0, uy - 6):min(up_luma.shape[0], uy + 7), max(0, ux - 8):min(up_luma.shape[1], ux + 9)].mean())

            lot_w = (2.0 * math.pi * rad * float(raw_weights[bi])) * float(rng.uniform(0.94, 1.06))
            # Taller buildings where real photo shows bright rising towers/domes!
            h_var = bh * float(rng.uniform(0.76, 1.26)) * (1.14 if ph_lum > up_luma_hi else 0.94)
            r_var = rad + float(rng.uniform(-0.0050, 0.0045))
            z_var = zb + float(rng.uniform(-0.0030, 0.0035))
            phi = math.radians(deg)
            pos = Vector((r_var * math.sin(phi), -r_var * math.cos(phi), z_var))
            yaw = phi + float(rng.uniform(-0.07, 0.07))
            M = Matrix.Translation(pos) @ Matrix.Rotation(yaw, 4, "Z")

            # Directly register building metal finish (gold/burnished vs silver/bronze) to the real SKU photo!
            wall_is_acc = (ph_acc > up_acc_thresh)
            q_wall = 1 if wall_is_acc else 0
            q_acc = 0 if wall_is_acc else (3 if ph_acc > up_acc_thresh * 0.75 else 1)

            # Register architectural archetype directly to the real photo's highlight/shadow structure!
            if ph_lum > up_luma_hi or ph_acc > up_acc_thresh:
                pool = pool_bright_gold
            elif ph_lum < up_luma_lo:
                pool = pool_shadow_terrace
            else:
                pool = pool_mid_wall
            atype = pool[int(rng.integers(0, len(pool)))]
            if atype == prev_type:
                atype = pool[(pool.index(atype) + 1) % len(pool)]
            prev_type = atype

            if atype == "colonnade_2":
                arch_colonnade_bridge(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, n_bays=2)
            elif atype == "colonnade_3":
                arch_colonnade_bridge(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, n_bays=3 if lot_w > 0.022 else 2)
            elif atype == "stairway":
                arch_diagonal_stairway(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, flip=1.0 if bi % 2 == 0 else -1.0)
            elif atype == "chalice_tower":
                arch_corbel_chalice_tower(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl)
            elif atype == "filigree_sanctuary":
                arch_filigree_sanctuary(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl)
            elif atype == "rotunda_dome":
                arch_octagonal_rotunda(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, conical=False)
            elif atype == "rotunda_cone":
                arch_octagonal_rotunda(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, conical=True)
            elif atype == "barrel_khan":
                arch_barrel_vault_khan(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl)
            elif atype == "stepped_fortress":
                arch_stepped_fortress_wall(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, sawtooth=True)
            elif atype == "stepped_notched":
                arch_stepped_fortress_wall(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, sawtooth=False)
            elif atype == "belfry_tower":
                arch_square_belfry_tower(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl)
            elif atype == "domed_courtyard":
                arch_domed_courtyard(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl)
            else:
                arch_asymmetric_gable_house(bm, lot_w, bd, h_var, M, q_wall, q_acc, uvl, flip=1.0 if bi % 2 == 0 else -1.0)

    # === PART 5: HERO MULTI-STORY HISTORICAL LANDMARKS + SLENDER MINARETS ===
    if front_menorah:
        arch_menorah_sanctuary_textured(bm, Vector((0.0, -0.132, 0.308)), 0.0, uvl, scale=1.15)
        phi_tp = math.radians(-38.0)
        arch_temple_pediment_textured(bm, Vector((0.120 * math.sin(phi_tp), -0.120 * math.cos(phi_tp), 0.342)), phi_tp, uvl, scale=1.15)
        phi_ch = math.radians(62.0)
        arch_mary_magdalene_textured(bm, Vector((0.132 * math.sin(phi_ch), -0.132 * math.cos(phi_ch), 0.308)), phi_ch, uvl)
    else:
        phi_ch = math.radians(54.0)
        arch_mary_magdalene_textured(bm, Vector((0.132 * math.sin(phi_ch), -0.132 * math.cos(phi_ch), 0.308)), phi_ch, uvl)
        phi_mn = math.radians(-124.0)
        arch_menorah_sanctuary_textured(bm, Vector((0.132 * math.sin(phi_mn), -0.132 * math.cos(phi_mn), 0.308)), phi_mn, uvl)
        phi_ln = math.radians(-46.0)
        arch_lion_bastion_textured(bm, Vector((0.128 * math.sin(phi_ln), -0.128 * math.cos(phi_ln), 0.320)), phi_ln, uvl)
        # Classical Temple Pediment on rear-right terrace
        phi_tp = math.radians(128.0)
        arch_temple_pediment_textured(bm, Vector((0.118 * math.sin(phi_tp), -0.118 * math.cos(phi_tp), 0.345)), phi_tp, uvl)

    # 10 organic varied-height slender turned minarets punctuating the skyline!
    minarets = [
        (+40.0, 0.139, 0.306, 0.058, 0.0036),
        (+78.0, 0.131, 0.322, 0.056, 0.0035),
        (-28.0, 0.137, 0.312, 0.054, 0.0034),
        (-76.0, 0.129, 0.324, 0.055, 0.0034),
        (-138.0, 0.126, 0.328, 0.054, 0.0034),
        (+136.0, 0.128, 0.325, 0.052, 0.0033),
        (+12.0, 0.104, 0.362, 0.046, 0.0030),
        (-54.0, 0.098, 0.368, 0.044, 0.0029),
        (+102.0, 0.088, 0.382, 0.042, 0.0028),
        (-164.0, 0.092, 0.378, 0.043, 0.0028),
    ]
    if mini_mode:
        minarets = minarets[:6]
    for m_deg, m_rad, m_z, m_h, m_r in minarets:
        mph = math.radians(m_deg)
        arch_minaret_textured(bm, Vector((m_rad * math.sin(mph), -m_rad * math.cos(mph), m_z)), m_h, m_r, uvl)

    # === PART 6: RICH INTERLOCKING TOP-DOWN APEX ACROPOLIS & DOME OF THE ROCK ===
    # Designed specifically to look extraordinary from BOTH front/oblique AND straight TOP-DOWN!
    # Irregular stepped stone acropolis plateau + courtyard alleys + miniature arches + varied domes!
    _add_cyl(bm, 0.044, 0.041, 0.012, 12, Matrix.Translation((0.0, 0.0, 0.422)), 0, uvl, smooth=False)
    # 6 radiating terraced parapet wings & miniature roof domes forming an authentic Old City hilltop!
    for k in range(6):
        ang = math.radians(k * 60.0 + 18.0)
        Mk = Matrix.Translation((0.025 * math.sin(ang), -0.025 * math.cos(ang), 0.426)) @ Matrix.Rotation(ang, 4, "Z")
        if k % 3 == 0:
            arch_stepped_fortress_wall(bm, 0.022, 0.014, 0.012, Mk, 0, 1, uvl, sawtooth=(k == 0))
        elif k % 3 == 1:
            arch_barrel_vault_khan(bm, 0.020, 0.013, 0.011, Mk, 0, 1, uvl)
        else:
            arch_domed_courtyard(bm, 0.021, 0.014, 0.011, Mk, 0, 1, uvl)

    # Central elevated Temple Mount stone courtyard platform + miniature staircase!
    _add_box(bm, 0.032, 0.028, 0.008, Matrix.Translation((0.0, 0.0, 0.432)), 0, uvl)
    for sx in (-0.014, -0.007, 0.0, 0.007, 0.014):
        _add_box(bm, 0.0038, 0.0022, 0.0026, Matrix.Translation((sx, -0.0145, 0.4368)), 1, uvl)
        _add_box(bm, 0.0038, 0.0022, 0.0026, Matrix.Translation((sx, +0.0145, 0.4368)), 1, uvl)

    # Iconic Octagonal Dome of the Rock crowning the summit!
    M_apex = Matrix.Translation((-0.002, -0.001, 0.436))
    fs = finial_scale
    _add_cyl(bm, 0.0118 * fs, 0.0112 * fs, 0.0062 * fs, 8, M_apex @ Matrix.Translation((0.0, 0.0, 0.0031 * fs)), 2, uvl, smooth=False)
    _add_cyl(bm, 0.0092 * fs, 0.0088 * fs, 0.0026 * fs, 16, M_apex @ Matrix.Translation((0.0, 0.0, 0.0068 * fs)), 1, uvl, smooth=True)
    _add_dome(bm, 0.0090 * fs, 0.92, M_apex @ Matrix.Translation((0.0, 0.0, 0.0076 * fs)), 3, uvl, u_segs=18, v_segs=8, ribbed=True)
    _add_cyl(bm, 0.0015 * fs, 0.0006 * fs, 0.0034 * fs, 10, M_apex @ Matrix.Translation((0.0, 0.0, 0.0168 * fs)), 3, uvl, smooth=True)
    # Companion mini cupolas & belfry turrets flanking the summit platform
    _add_dome(bm, 0.0056 * fs, 0.82, Matrix.Translation((0.017, -0.004, 0.434)), 3, uvl, u_segs=12, v_segs=5)
    _add_dome(bm, 0.0052 * fs, 0.78, Matrix.Translation((-0.017, 0.006, 0.433)), 0, uvl, u_segs=12, v_segs=5)
    _add_cyl(bm, 0.0036 * fs, 0.0008 * fs, 0.010 * fs, 6, Matrix.Translation((0.008, 0.015, 0.438)), 1, uvl, smooth=False)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    globe = new_mesh_obj("RevolveGlobe", bm, mat=mat_unified, smooth=False, box_uv_scale=None)
    return globe
