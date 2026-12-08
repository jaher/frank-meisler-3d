"""
Bespoke Blender model builders for ALL 11 unique SKUs in Room 8: MODERN (20 catalog pieces).
Pass-2 museum-grade sculpted & high-relief edition matching frank-meisler.com photography:
  DA100-BL : DRIPPING DOG — satin deep cobalt-navy hound, brushed pewter-chrome eyes & oversized dripping nose,
             flared 5-toe splayed cartoon paws, seamless haunches, and curved chrome droplet behind!
  DA130-G  : JOLLY FROG — rich gloss teal-emerald pear-shaped frog with upturned smiling snout prow, bright
             burnt-orange bulging eyes with wide black pupils, 4-toe splayed webbed feet, cigarette pointing right!
  DA150-W  : PONDERING DOG — glossy porcelain-white seated hound with tall closely-set pointed ears, gentle
             drooping pondering eyes/eyelids, long teardrop snout & chunky multi-toe paws!
  MM-001   : CONCRETE JERUSALEM SPHERE — self-standing matte porous grey cast-concrete Jerusalem City Sphere
             (resting cleanly above Z=0!) with carved lower fortress buttress bowl & multi-tier Old City domes!
  MM-003   : BLACK CONCRETE SPHERE — matte charcoal cast-concrete revolving Jerusalem City Sphere with carved
             lower stone-arch bowl on brass spindle atop a tall stepped hexagonal black-granite pedestal!
  MM-004   : CONCRETE QUARTER-HEAD — 3D contoured high-relief dark 5-band filigree bronze square plaque with
             sheer-cut porous cast-concrete quarter-face jutting dramatically forward + real-photo PBR & normals!
  MM-007   : GOLDEN QUARTER-MOLD — tall brushed-silver architectural column, brass ferrule, slim steel rod,
             and sculpted 3D crescent hammered-gold & oxidized-silver negative portrait mold with real-photo relief!
  WA-001   : METAL LIONESS ON METAL — 37x37cm wall-mounted 3D contoured Lioness high-relief cast metal plaque!
  WA-002   : METAL HORSE ON METAL — 37x37cm wall-mounted 3D contoured Arabian Horse high-relief metal plaque!
  WA-006   : TWINS (FL) — 66x66cm wall-mounted 3x3 grid of nine beveled cast-aluminum filigree plaques!
  WA-007   : FLOWER GIRL — 21.5x21.5cm wall-mounted cast-silver filigree plaque with gold hibiscus flowers!
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    _fbm_noise,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_hex_prism,
    make_lathe,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/modern"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/modern"
GLB_BASE = "/workspace/models/modern"


def _make_concrete_material(name, base_rgb, dark_rgb, roughness=0.90):
    """Porous raw architectural cast-concrete material with aggregate sand speckles, air-bubble pits & tactile normal/roughness."""
    import numpy as np
    w = 384
    seed = 11 if base_rgb[0] > 100 else 29
    rng = np.random.default_rng(seed + 77)
    n1 = _fbm_noise(w, seed=seed, octaves=5, base_freq=8)
    n2 = _fbm_noise(w, seed=seed + 37, octaves=5, base_freq=16)
    sand = rng.normal(0.5, 0.22, (w, w)).astype(np.float32)
    pits_raw = rng.random((w, w)).astype(np.float32)
    # Scattered dark cast-concrete air-bubble pores & coarse aggregate grains
    from PIL import ImageFilter
    pit_im = Image.fromarray(((pits_raw > 0.965) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.85))
    pit_mask = np.clip(np.asarray(pit_im, dtype=np.float32) / 140.0, 0.0, 1.0)
    speck_hi = (rng.random((w, w)) > 0.86).astype(np.float32)

    br, bg, bb = [v / 255.0 for v in base_rgb]
    dr, dg, db = [v / 255.0 for v in dark_rgb]
    f = np.clip(0.50 * n1 + 0.34 * n2 + 0.22 * (sand - 0.5) + 0.14 * speck_hi - 0.58 * pit_mask, 0.0, 1.0)
    rgb = np.zeros((w, w, 3), dtype=np.float32)
    rgb[:, :, 0] = dr + (br - dr) * f
    rgb[:, :, 1] = dg + (bg - dg) * f
    rgb[:, :, 2] = db + (bb - db) * f

    img = Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")
    r_arr = np.clip(roughness - 0.16 * n1 + 0.14 * pit_mask - 0.10 * speck_hi, 0.58, 0.98)
    r_pil = Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS)
    h_pil = Image.fromarray(np.clip((0.58 * n2 + 0.28 * sand - 0.52 * pit_mask + 0.18 * speck_hi) * 255.0, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS)

    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", h_pil, strength=3.4)
    return _make_bsdf_mat(name, metallic=0.0, roughness=roughness,
                          color_img=c_img, rough_img=r_img, normal_img=n_img,
                          normal_strength=0.95, uv_scale=3.6, auto_detail=False)


def _make_gloss_lacquer(name, rgba, roughness=0.10, coat=0.85):
    return _make_bsdf_mat(name, base_color=rgba, metallic=0.03, roughness=roughness,
                          coat=coat, coat_roughness=0.06)


def _make_photo_metal_mat(name, img_path, crop_box=None, metallic=0.82, roughness=0.32,
                          normal_strength=0.80, sobel_strength=2.4, max_sz=512,
                          replace_white_rgb=None):
    import numpy as np
    im = Image.open(img_path).convert("RGB")
    if crop_box is not None:
        W, H = im.size
        im = im.crop((int(W * crop_box[0]), int(H * crop_box[1]), int(W * crop_box[2]), int(H * crop_box[3])))
    if max(im.size) > max_sz:
        im.thumbnail((max_sz, max_sz), Image.LANCZOS)
    if replace_white_rgb is not None:
        arr = np.asarray(im, dtype=np.uint8).copy()
        wmask = (arr[:, :, 0] > 232) & (arr[:, :, 1] > 232) & (arr[:, :, 2] > 232)
        arr[wmask] = replace_white_rgb
        im = Image.fromarray(arr, mode="RGB")
    gray = im.convert("L")
    g_arr = np.asarray(gray.resize((256, 256), Image.LANCZOS), dtype=np.float32) / 255.0
    r_arr = np.clip(0.14 + (1.0 - g_arr) * 0.48, 0.10, 0.72)
    r_pil = Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L")
    c_img = _load_packed_image(f"tex_{name}_col", im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray, strength=sobel_strength)
    return _make_bsdf_mat(name, metallic=metallic, roughness=roughness,
                          color_img=c_img, rough_img=r_img, normal_img=n_img,
                          normal_strength=normal_strength, auto_detail=False)


def _make_relief_panel_mesh(name, w, h, depth, mat_front, mat_side, relief_fn=None, nx=48, ny=48,
                            uv_bounds=(0.0, 0.0, 1.0, 1.0), z_base=0.0):
    """
    Beveled solid wall-art slab resting cleanly from z = z_base to z = z_base + h (front facing -Y)
    with a subdivided high-resolution sculpted 3D relief front mesh!
    """
    objs = []
    objs.append(make_beveled_box(f"{name}_Backing", (w, depth, h), (0, 0, z_base + h * 0.5),
                                 bevel=min(w, h) * 0.012, mat=mat_side))
    bm = bmesh.new()
    u0, v0, u1, v1 = uv_bounds
    grid = []
    y_front = -depth * 0.5 - 0.0006
    for iy in range(ny + 1):
        v = iy / ny
        z = z_base + v * h
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = -w * 0.5 + u * w
            edge_m = min(u, 1.0 - u, v, 1.0 - v)
            fade = min(1.0, edge_m / 0.035)
            dy = relief_fn(u, v) * fade if relief_fn else 0.0
            row.append(bm.verts.new((x, y_front - dy, z)))
        grid.append(row)

    uv_layer = bm.loops.layers.uv.verify()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            ua = u0 + (ix / nx) * (u1 - u0)
            ub = u0 + ((ix + 1) / nx) * (u1 - u0)
            va = v0 + (iy / ny) * (v1 - v0)
            vb = v0 + ((iy + 1) / ny) * (v1 - v0)
            for loop, uvco in zip(f.loops, [(ua, va), (ub, va), (ub, vb), (ua, vb)]):
                loop[uv_layer].uv = uvco
    objs.append(new_mesh_obj(f"{name}_Front", bm, mat=mat_front, smooth=True, box_uv_scale=None))
    return objs


# =====================================================================
# 1. DA100-BL — DRIPPING DOG (Deep Satin Cobalt Hound + Brushed Pewter Nose/Eyes & Drop!)
# =====================================================================
def build_da100_dripping_dog(mats):
    objs = []
    # Rich deep cobalt navy satin finish matching DA100-BL/00.jpg!
    m_blue = _make_gloss_lacquer("FM_FrankieDeepBlue", (0.024, 0.078, 0.215, 1.0), roughness=0.28, coat=0.22)
    m_pewter = _make_bsdf_mat("FM_FrankiePewter", base_color=(0.76, 0.78, 0.80, 1.0), metallic=0.95, roughness=0.17)

    bm = bmesh.new()
    # Sleek tapered arched hound torso (smooth organic transition from chest through slim waist to arched rump!)
    loft_tube(bm, [
        ((-0.072, 0.0, 0.168), 0.044, 0.050),
        ((-0.020, 0.0, 0.156), 0.042, 0.046),
        ((0.045,  0.0, 0.162), 0.036, 0.042),
        ((0.104,  0.0, 0.184), 0.042, 0.048),
        ((0.128,  0.0, 0.166), 0.028, 0.036),  # sculpted hanging rear hip taper (exact DA100-BL/00.jpg!)
    ], segs=20)
    add_ellipsoid(bm, (-0.068, 0.0, 0.162), (0.052, 0.046, 0.054))
    add_ellipsoid(bm, (0.102,  0.0, 0.176), (0.046, 0.040, 0.046))

    # Graceful S-curved upright tail!
    loft_tube(bm, [
        ((0.118, 0.0, 0.200), 0.014, 0.014),
        ((0.132, 0.0, 0.242), 0.011, 0.011),
        ((0.116, 0.0, 0.272), 0.008, 0.008),
        ((0.100, 0.0, 0.270), 0.004, 0.004),
    ], segs=12)

    # Heavy mournful basset-hound skull + deep drooping jowls & long folded ears!
    add_ellipsoid(bm, (-0.115, 0.0, 0.236), (0.056, 0.052, 0.068), (0, 0.22, 0))
    loft_tube(bm, [
        ((-0.110, 0.0, 0.225), 0.052, 0.056),
        ((-0.152, 0.0, 0.194), 0.052, 0.062),
        ((-0.180, 0.0, 0.174), 0.042, 0.048),
    ], segs=18)
    # Soft heavy hanging cheek jowls flanking the snout
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.148, sy * 0.036, 0.162), (0.038, 0.024, 0.044), (0, 0.15, 0))
        # Wide sculpted basset-hound ears draping seamlessly from upper skull!
        loft_tube(bm, [
            ((-0.095, sy * 0.034, 0.246), 0.024, 0.018),
            ((-0.088, sy * 0.052, 0.192), 0.032, 0.020),
            ((-0.082, sy * 0.050, 0.140), 0.028, 0.018),
        ], segs=14)
        add_ellipsoid(bm, (-0.082, sy * 0.048, 0.136), (0.028, 0.018, 0.020))

    # Seamless tapered front legs flaring into HUGE playful 5-toe splayed cartoon paws!
    for sy in (-1, 1):
        add_ellipsoid(bm, (-0.066, sy * 0.022, 0.148), (0.032, 0.028, 0.032))
        loft_tube(bm, [
            ((-0.066, sy * 0.020, 0.156), 0.028, 0.026),
            ((-0.070, sy * 0.026, 0.088), 0.020, 0.020),
            ((-0.074, sy * 0.036, 0.030), 0.026, 0.024),
            ((-0.078, sy * 0.040, 0.014), 0.035, 0.032),
        ], segs=14)
        add_ellipsoid(bm, (-0.078, sy * 0.040, 0.018), (0.036, 0.034, 0.018))
        # 5 plump fanned cartoon paw toes!
        for ang_t in (-0.95, -0.48, 0.0, 0.48, 0.95):
            tx = -0.078 - math.cos(ang_t) * 0.036
            ty = sy * 0.040 + math.sin(ang_t) * 0.034
            add_ellipsoid(bm, (tx, ty, 0.016), (0.018, 0.015, 0.016))

    # Planted left hind leg with seamless hip blend & 4-toe paw firmly planted at Z=0!
    add_ellipsoid(bm, (0.088, -0.022, 0.162), (0.032, 0.028, 0.032))
    loft_tube(bm, [
        ((0.088, -0.022, 0.172), 0.028, 0.026),
        ((0.080, -0.028, 0.095), 0.020, 0.020),
        ((0.074, -0.032, 0.026), 0.024, 0.024),
        ((0.072, -0.032, 0.012), 0.028, 0.026),
    ], segs=14)
    add_ellipsoid(bm, (0.072, -0.032, 0.016), (0.030, 0.028, 0.016))
    for ang_t in (-0.75, -0.25, 0.25, 0.75):
        tx = 0.072 - math.cos(ang_t) * 0.028
        ty = -0.032 + math.sin(ang_t) * 0.026
        add_ellipsoid(bm, (tx, ty, 0.015), (0.016, 0.014, 0.015))
    objs.append(new_mesh_obj("DA100_DogBody", bm, mat=m_blue, smooth=True))

    # Brushed pewter-chrome features: oversized sculptural nose + smooth hanging drop, metallic oval eyes, & curved rear paw-drop!
    bm_ch = bmesh.new()
    # Sculpted oversized rounded nose seamlessly curving into the hanging teardrop!
    add_ellipsoid(bm_ch, (-0.198, 0.0, 0.186), (0.036, 0.030, 0.038), (0, -0.22, 0))
    loft_tube(bm_ch, [
        ((-0.194, 0.0, 0.160), 0.016, 0.015),
        ((-0.194, 0.0, 0.136), 0.010, 0.010),
        ((-0.194, 0.0, 0.120), 0.011, 0.011),
    ], segs=14)
    add_ellipsoid(bm_ch, (-0.194, 0.0, 0.118), (0.011, 0.011, 0.013))
    # Brushed pewter oval eyes (EXACT match to DA100-BL/00.jpg — metallic eyes, NOT white cartoons!)
    for sy in (-1, 1):
        add_ellipsoid(bm_ch, (-0.146, sy * 0.024, 0.254), (0.018, 0.014, 0.026), (0, -0.22, 0))
    # Iconic separate curved pewter-chrome hind-leg drop / paw-puddle sitting behind the dog!
    loft_tube(bm_ch, [
        ((0.200, 0.018, 0.012), 0.034, 0.032),
        ((0.200, 0.018, 0.032), 0.024, 0.024),
        ((0.196, 0.018, 0.058), 0.013, 0.013),
        ((0.188, 0.018, 0.082), 0.003, 0.003),
    ], segs=16)
    for ang_p in (-1.2, -0.6, 0.0, 0.6, 1.2):
        add_ellipsoid(bm_ch, (0.200 - math.cos(ang_p) * 0.030, 0.018 + math.sin(ang_p) * 0.030, 0.014),
                      (0.014, 0.014, 0.014))
    objs.append(new_mesh_obj("DA100_Pewter", bm_ch, mat=m_pewter, smooth=True))

    # Turn 3/4 matching DA100-BL/00.jpg!
    for o in objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(o.data)
        bmesh.ops.rotate(bm_t, verts=bm_t.verts, matrix=Euler((0, 0, 0.42)).to_matrix())
        bm_t.to_mesh(o.data)
        bm_t.free()
    return objs


# =====================================================================
# 2. DA130-G — JOLLY FROG (Rich Teal-Emerald Pear Frog + Burnt-Orange Eyes + Cigarette!)
# =====================================================================
def build_da130_jolly_frog(mats):
    objs = []
    # Rich saturated gloss teal-emerald & burnt-orange eyes matching DA130-G/00.jpg!
    m_green = _make_gloss_lacquer("FM_FrogTeal", (0.016, 0.285, 0.220, 1.0), roughness=0.08, coat=0.90)
    m_orange = _make_gloss_lacquer("FM_FrogOrange", (0.90, 0.28, 0.015, 1.0), roughness=0.08, coat=0.85)
    m_black = _make_gloss_lacquer("FM_FrogBlk", (0.012, 0.012, 0.015, 1.0), roughness=0.06, coat=0.90)
    m_cig = _make_bsdf_mat("FM_FrogCig", base_color=(0.30, 0.32, 0.34, 1.0), metallic=0.85, roughness=0.22)

    bm = bmesh.new()
    # Plump wide curved-back upright frog silhouette facing RIGHT (+X) like DA130-G/00.jpg!
    loft_tube(bm, [
        ((-0.010, 0.0, 0.056), 0.068, 0.066),
        ((-0.014, 0.0, 0.112), 0.082, 0.076),
        ((-0.008, 0.0, 0.168), 0.068, 0.064),
        ((0.012,  0.0, 0.214), 0.052, 0.050),
        ((0.052,  0.0, 0.238), 0.030, 0.028),  # iconic upturned pointed smiling frog-jaw prow!
    ], segs=24)
    add_ellipsoid(bm, (-0.014, 0.0, 0.114), (0.082, 0.074, 0.072), (0, -0.20, 0))
    # Sleek tucked streamlined frog flanks hugging the sides (blended smoothly, NO bulging side balls!)
    for sy in (-1, 1):
        loft_tube(bm, [
            ((-0.032, sy * 0.048, 0.138), 0.032, 0.022),
            ((-0.042, sy * 0.054, 0.095), 0.038, 0.024),
            ((-0.018, sy * 0.044, 0.062), 0.024, 0.020),
        ], segs=14)
        # Cute slender frog ankles & wide 4-toe splayed webbed cartoon feet!
        loft_tube(bm, [
            ((-0.016, sy * 0.038, 0.064), 0.017, 0.016),
            ((-0.014, sy * 0.042, 0.016), 0.015, 0.015),
        ], segs=12)
        for ang_t in (-0.90, -0.30, 0.30, 0.90):
            tx = -0.014 + math.cos(ang_t) * 0.038
            ty = sy * 0.042 + math.sin(ang_t) * 0.034
            loft_tube(bm, [((-0.014, sy * 0.042, 0.012), 0.009, 0.009), ((tx, ty, 0.010), 0.009, 0.009)], segs=10)
            add_ellipsoid(bm, (tx, ty, 0.012), (0.012, 0.011, 0.010))
        # High arched eye ridges flanking crown!
        add_ellipsoid(bm, (0.006, sy * 0.032, 0.246), (0.026, 0.022, 0.028))
    objs.append(new_mesh_obj("DA130_FrogBody", bm, mat=m_green, smooth=True))

    # Bulging burnt-orange irises + big glossy black pupils facing forward-right!
    bm_eo, bm_eb = bmesh.new(), bmesh.new()
    for sy in (-1, 1):
        add_ellipsoid(bm_eo, (0.016, sy * 0.038, 0.248), (0.022, 0.019, 0.025))
        add_ellipsoid(bm_eb, (0.022, sy * 0.047, 0.248), (0.012, 0.012, 0.015))
    objs.append(new_mesh_obj("DA130_EyesO", bm_eo, mat=m_orange, smooth=True))
    objs.append(new_mesh_obj("DA130_EyesB", bm_eb, mat=m_black, smooth=True))

    # Sleek slender metallic cigarette angling cleanly UP and RIGHT from his upturned smile!
    bm_c = bmesh.new()
    loft_tube(bm_c, [
        ((0.056, 0.0, 0.236), 0.0034, 0.0034),
        ((0.132, -0.015, 0.262), 0.0030, 0.0030),
    ], segs=10)
    objs.append(new_mesh_obj("DA130_Cigarette", bm_c, mat=m_cig, smooth=True))

    # Gentle 3/4 turn matching DA130-G/00.jpg!
    for o in objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(o.data)
        bmesh.ops.rotate(bm_t, verts=bm_t.verts, matrix=Euler((0, 0, -0.24)).to_matrix())
        bm_t.to_mesh(o.data)
        bm_t.free()
    return objs


# =====================================================================
# 3. DA150-W — PONDERING DOG (Gloss Porcelain White Seated Hound — Sad Drooping Eyes!)
# =====================================================================
def build_da150_pondering_dog(mats):
    objs = []
    m_white = _make_gloss_lacquer("FM_PondWhite", (0.94, 0.945, 0.955, 1.0), roughness=0.08, coat=0.90)
    m_black = _make_gloss_lacquer("FM_PondBlack", (0.012, 0.012, 0.015, 1.0), roughness=0.06, coat=0.90)

    bm = bmesh.new()
    # Graceful tapered seated pear body flowing smoothly into long slender neck & head!
    loft_tube(bm, [
        ((0.0, 0.022, 0.048), 0.066, 0.070),
        ((0.0, 0.016, 0.115), 0.058, 0.062),
        ((0.0, 0.004, 0.180), 0.042, 0.044),
        ((0.0, -0.004, 0.234), 0.036, 0.038),
    ], segs=22)
    add_ellipsoid(bm, (0.0, 0.022, 0.072), (0.068, 0.072, 0.068))

    # Soulful long teardrop-shaped drooping muzzle & small round white nose ball!
    add_ellipsoid(bm, (0.0, -0.004, 0.254), (0.042, 0.044, 0.054))
    loft_tube(bm, [
        ((0.0, -0.018, 0.246), 0.036, 0.038),
        ((0.0, -0.048, 0.204), 0.036, 0.036),
        ((0.0, -0.064, 0.168), 0.025, 0.026),
    ], segs=18)
    add_ellipsoid(bm, (0.0, -0.076, 0.162), (0.015, 0.014, 0.014))

    # Twin tall closely-set pointed ears!
    for sx in (-1, 1):
        loft_tube(bm, [
            ((sx * 0.018, 0.004, 0.282), 0.016, 0.012),
            ((sx * 0.021, 0.005, 0.314), 0.012, 0.009),
            ((sx * 0.018, 0.005, 0.338), 0.004, 0.004),
        ], segs=12)
        # Sculpted oval eye sockets & droopy upper eyelids!
        add_ellipsoid(bm, (sx * 0.017, -0.042, 0.264), (0.012, 0.009, 0.016))

    # Seamless tapered front legs flowing smoothly out of chest into 4-toe chunky cartoon paws!
    for sx in (-1, 1):
        add_ellipsoid(bm, (sx * 0.028, -0.006, 0.150), (0.026, 0.024, 0.028))
        loft_tube(bm, [
            ((sx * 0.028, -0.004, 0.156), 0.023, 0.022),
            ((sx * 0.032, -0.028, 0.080), 0.018, 0.018),
            ((sx * 0.034, -0.046, 0.016), 0.023, 0.024),
        ], segs=14)
        add_ellipsoid(bm, (sx * 0.034, -0.046, 0.018), (0.026, 0.026, 0.016))
        for ang_t in (-0.75, -0.25, 0.25, 0.75):
            add_ellipsoid(bm, (sx * 0.034 + math.sin(ang_t) * 0.024, -0.048 - math.cos(ang_t) * 0.026, 0.016),
                          (0.015, 0.018, 0.015))
        # Plump tucked rear haunches & splayed rear paw!
        add_ellipsoid(bm, (sx * 0.056, 0.032, 0.062), (0.032, 0.052, 0.048))
        add_ellipsoid(bm, (sx * 0.064, -0.004, 0.018), (0.026, 0.032, 0.018))
    loft_tube(bm, [((0.0, 0.084, 0.034), 0.012, 0.012), ((0.0, 0.108, 0.060), 0.009, 0.009)], segs=10)
    objs.append(new_mesh_obj("DA150_WhiteBody", bm, mat=m_white, smooth=True))

    # Gentle melancholic/pondering downward-curved thin black eye crescent lines (NOT angry brows!)
    bm_e = bmesh.new()
    for sx in (-1, 1):
        add_ellipsoid(bm_e, (sx * 0.017, -0.050, 0.264), (0.0055, 0.0035, 0.0065))
        # Gentle SAD outer-drooping arched eyelid line (sloping DOWN outward, exact DA150-W/00.jpg!)
        add_ellipsoid(bm_e, (sx * 0.017, -0.050, 0.271), (0.011, 0.0035, 0.0032), (0, sx * 0.28, 0))
    objs.append(new_mesh_obj("DA150_Eyes", bm_e, mat=m_black, smooth=True))

    # Subtle 3/4 pensive pose matching DA150-W/00.jpg!
    for o in objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(o.data)
        bmesh.ops.rotate(bm_t, verts=bm_t.verts, matrix=Euler((0, 0, -0.25)).to_matrix())
        bm_t.to_mesh(o.data)
        bm_t.free()
    return objs


# =====================================================================
# Shared helper: Cast-Concrete Jerusalem City Sphere (for MM-001 & MM-003!)
# =====================================================================
def _build_concrete_jerusalem_globe(prefix, R, mat_conc, mat_dark, z_center=0.0):
    sph = []
    bm_low = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_low, u_segments=44, v_segments=26, radius=R * 0.93)
    for v in res["verts"]:
        if v.co.z > 0.006:
            v.co.z = 0.006
        elif v.co.z < -R * 0.88:
            v.co.z = -R * 0.88
    if z_center != 0.0:
        bmesh.ops.translate(bm_low, verts=bm_low.verts, vec=Vector((0, 0, z_center)))
    sph.append(new_mesh_obj(f"{prefix}_Core", bm_low, mat=mat_conc, smooth=True))

    bm_c, bm_d = bmesh.new(), bmesh.new()
    # Sculpted lower fortress wall & buttress arches hugging the curved lower bowl + 4 Old City tiers!
    tiers = [
        (-0.072, 10, 0.62, 0.036, 0.032, -0.52),
        (-0.038, 16, 0.88, 0.044, 0.034, -0.22),
        (0.004,  18, 0.95, 0.044, 0.031,  0.00),
        (0.040,  14, 0.76, 0.040, 0.028,  0.00),
        (0.070,  10, 0.50, 0.034, 0.025,  0.00),
        (0.092,   5, 0.24, 0.026, 0.022,  0.00),
    ]
    for ring_z, n_b, r_f, bh_b, bw_b, tilt in tiers:
        rr = R * r_f
        for i in range(n_b):
            ang = (i / n_b) * math.tau + ring_z * 11.0
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, ring_z + z_center))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
            bh = bh_b * (0.78 + 0.36 * ((i * 5 + int(abs(ring_z) * 200)) % 4) / 3.0)
            make_arch_building_bm(bm_c, bm_d, bm_c, width=bw_b, height=bh, depth=bw_b * 0.74,
                                  mat_offset_matrix=m_off, n_arches=2 if bw_b > 0.028 else 1,
                                  roof_style="dome" if (i % 3 == 0) else "flat")
    add_ellipsoid(bm_c, (0, 0, R * 0.94 + z_center), (R * 0.24, R * 0.24, R * 0.20))
    sph.append(new_mesh_obj(f"{prefix}_City", bm_c, mat=mat_conc, smooth=False))
    sph.append(new_mesh_obj(f"{prefix}_Cavs", bm_d, mat=mat_dark, smooth=False))
    return sph


# =====================================================================
# 4. MM-001 — CONCRETE JERUSALEM SPHERE (Raw Porous Concrete Resting Cleanly Above Z=0!)
# =====================================================================
def build_mm001_concrete_sphere(mats):
    m_conc = _make_concrete_material("FM_ConcLight", (168, 166, 158), (82, 80, 74), roughness=0.92)
    m_cdark = _make_bsdf_mat("FM_ConcLightCav", base_color=(0.18, 0.175, 0.165, 1.0), metallic=0.0, roughness=0.94)
    R = 0.100
    return _build_concrete_jerusalem_globe("MM001", R=R, mat_conc=m_conc, mat_dark=m_cdark, z_center=R * 0.88)


# =====================================================================
# 5. MM-003 — BLACK CONCRETE SPHERE (Charcoal Sphere + Stepped Hexagonal Black Granite Base!)
# =====================================================================
def build_mm003_black_concrete_sphere(mats):
    objs = []
    # Stepped HEXAGONAL black-granite architectural pedestal matching MM-003/00.jpg!
    objs.append(make_hex_prism("MM003Tier1", radius=0.088, height=0.036, z_bottom=0.0,   bevel=0.002, rot_z=math.pi / 6.0, mat=mats["black_granite"]))
    objs.append(make_hex_prism("MM003Tier2", radius=0.068, height=0.044, z_bottom=0.036, bevel=0.002, rot_z=math.pi / 6.0, mat=mats["black_granite"]))
    objs.append(make_hex_prism("MM003Tier3", radius=0.046, height=0.056, z_bottom=0.080, bevel=0.002, rot_z=math.pi / 6.0, mat=mats["black_granite"]))
    objs.append(make_lathe("MM003Spindle", [
        (0.017, 0.0), (0.015, 0.005), (0.0055, 0.010), (0.0055, 0.030), (0.020, 0.036), (0.0, 0.038)
    ], segments=24, center=(0, 0, 0.136), mat=mats["gold_antique"], smooth=True))
    join_objects(objs, name="MM003_StaticBase")

    m_bconc = _make_concrete_material("FM_ConcBlack", (82, 84, 88), (30, 32, 35), roughness=0.90)
    m_bdark = _make_bsdf_mat("FM_ConcBlackCav", base_color=(0.035, 0.038, 0.042, 1.0), metallic=0.0, roughness=0.95)
    R = 0.100
    sph = _build_concrete_jerusalem_globe("MM003", R=R, mat_conc=m_bconc, mat_dark=m_bdark, z_center=0.0)
    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, 0.172 + R * 0.86))
    return [globe]


# =====================================================================
# 6. MM-004 — CONCRETE QUARTER-HEAD (Contoured High-Relief Bronze Plaque + Sculpted Concrete Face!)
# =====================================================================
def build_mm004_concrete_quarter_head(mats):
    # Exact pixel-measured crop strictly inside the dark bronze frame of MM-004/00.jpg (0% white margin!)
    mat_front = _make_photo_metal_mat(
        "FM_MM004Photo", os.path.join(REF_BASE, "MM-004", "00.jpg"),
        crop_box=(0.124, 0.110, 0.852, 0.898), metallic=0.35, roughness=0.58,
        normal_strength=0.95, sobel_strength=3.0, max_sz=512
    )

    # Smooth 3D high-relief height field aligned to the exact cropped bronze plaque + concrete quarter-head!
    def quarter_head_relief(u, v):
        if u < 0.36 or u > 0.82 or v < 0.04 or v > 0.97:
            return 0.0
        left_step = max(0.0, min(1.0, (u - 0.37) / 0.04))
        du_r = max(0.0, (u - 0.42) / 0.38)
        dv = (v - 0.52) / 0.46
        oval = max(0.0, 1.0 - du_r * du_r * 0.95 - dv * dv * 0.95)
        base_dome = 0.056 * left_step * (oval ** 0.55)
        nose = 0.018 * math.exp(-(((u - 0.47) / 0.07) ** 2 + ((v - 0.44) / 0.14) ** 2))
        brow = 0.012 * math.exp(-(((u - 0.54) / 0.14) ** 2 + ((v - 0.66) / 0.14) ** 2))
        return min(0.068, base_dome + (nose + brow) * left_step)

    W = 0.160
    objs = _make_relief_panel_mesh(
        "MM004", w=W, h=W, depth=0.012,
        mat_front=mat_front, mat_side=mats["bronze_dark"],
        relief_fn=quarter_head_relief, nx=64, ny=64, z_base=0.0
    )
    # Discreet rear dark easel block so upright sculpture stands solidly on plinth
    objs.append(make_beveled_box("MM004Easel", (0.046, 0.052, 0.012), (0, 0.030, 0.006), bevel=0.001, mat=mats["bronze_dark"]))
    return objs


# =====================================================================
# 7. MM-007 — GOLDEN QUARTER-MOLD (Silver Column + Rod + Contoured Gold/Silver Portrait Crescent!)
# =====================================================================
def build_mm007_golden_quarter_mold(mats):
    objs = []
    # Tall brushed-silver architectural rectangular column + brass collar + steel rod (exact MM-007/02.jpg!)
    objs.append(make_beveled_box("MM007SilverColumn", (0.068, 0.068, 0.180), (0, 0, 0.090), bevel=0.0022, mat=mats["silver_satin"]))
    objs.append(make_lathe("MM007Collar", [(0.012, 0), (0.010, 0.004), (0.006, 0.009), (0.004, 0.011)],
                           segments=20, center=(0, 0, 0.180), mat=mats["gold_polished"]))
    objs.append(make_lathe("MM007Rod", [(0.0028, 0), (0.0028, 0.088)],
                           segments=14, center=(0, 0, 0.188), mat=mats["bronze_dark"]))

    # Sculpted 3D crescent quarter-mold with real-photo oxidized silver portrait + gleaming gold outer crescent shell!
    # Tightly crop MM-007/00.jpg onto the crescent head silhouette (skipping the white background & lower rod!)
    mat_mold = _make_photo_metal_mat(
        "FM_MM007MoldFace", os.path.join(REF_BASE, "MM-007", "00.jpg"),
        crop_box=(0.20, 0.05, 0.67, 0.84), metallic=0.88, roughness=0.26,
        normal_strength=0.90, sobel_strength=2.6, max_sz=512,
        replace_white_rgb=(216, 178, 90)
    )

    # Build sculpted crescent-shaped 3D solid (front mapped to MM-007/00.jpg portrait, curved gold shell back!)
    z_m0 = 0.254
    mh = 0.112
    mw = 0.064
    nu, nv = 28, 36
    bm_f = bmesh.new()
    bm_b = bmesh.new()
    uv_layer = bm_f.loops.layers.uv.verify()

    def crescent_x_bounds(v):
        # Smooth crescent outline matching MM-007/00.jpg!
        # Left edge bows slightly inward at temple/neck and flares out at top hairline
        xl = -0.50 + 0.26 * (1.0 - v) ** 1.4 - 0.10 * math.sin(v * math.pi)
        # Right edge bows gracefully outward like a crescent moon!
        xr = 0.10 + 0.42 * math.sin(v * math.pi * 0.92 + 0.12)
        return xl, xr

    grid_f, grid_b = [], []
    for iv in range(nv + 1):
        v = iv / nv
        xl, xr = crescent_x_bounds(v)
        z = z_m0 + v * mh
        rf, rb = [], []
        for iu in range(nu + 1):
            t = iu / nu  # 0..1 across crescent width
            nx_norm = xl + t * (xr - xl)  # in [-0.5, +0.5]
            x = nx_norm * mw
            # Front sculpted contour: subtle nose/cheek depth & raised golden rim on right!
            arc = math.sin(t * math.pi)
            y_f = -0.012 - 0.012 * arc * math.sin(v * math.pi)
            # Thick rounded hammered-gold rear mold shell curving smoothly back (matching MM-007/01.jpg & 02.jpg!)
            y_b = 0.006 + 0.022 * (arc ** 0.7) * (math.sin(v * math.pi) ** 0.55)
            rf.append(bm_f.verts.new((x, y_f, z)))
            rb.append(bm_b.verts.new((x, y_b, z)))
        grid_f.append(rf)
        grid_b.append(rb)

    # Front textured portrait surface
    for iv in range(nv):
        for iu in range(nu):
            f = bm_f.faces.new((grid_f[iv][iu], grid_f[iv][iu + 1], grid_f[iv + 1][iu + 1], grid_f[iv + 1][iu]))
            xl0, xr0 = crescent_x_bounds(iv / nv)
            xl1, xr1 = crescent_x_bounds((iv + 1) / nv)
            u00 = max(0.01, min(0.99, (xl0 + (iu / nu) * (xr0 - xl0)) + 0.50))
            u10 = max(0.01, min(0.99, (xl0 + ((iu + 1) / nu) * (xr0 - xl0)) + 0.50))
            u11 = max(0.01, min(0.99, (xl1 + ((iu + 1) / nu) * (xr1 - xl1)) + 0.50))
            u01 = max(0.01, min(0.99, (xl1 + (iu / nu) * (xr1 - xl1)) + 0.50))
            v0, v1 = iv / nv, (iv + 1) / nv
            for loop, uvco in zip(f.loops, [(u00, v0), (u10, v0), (u11, v1), (u01, v1)]):
                loop[uv_layer].uv = uvco
    objs.append(new_mesh_obj("MM007PortraitFront", bm_f, mat=mat_mold, smooth=True, box_uv_scale=None))

    # Back hammered gold shell + closed gold perimeter rim!
    grid_e = []
    for iv in range(nv + 1):
        v = iv / nv
        xl, xr = crescent_x_bounds(v)
        z = z_m0 + v * mh
        row_e = []
        for iu in range(nu + 1):
            t = iu / nu
            x = (xl + t * (xr - xl)) * mw
            arc = math.sin(t * math.pi)
            y_f = -0.012 - 0.012 * arc * math.sin(v * math.pi)
            row_e.append(bm_b.verts.new((x, y_f + 0.0005, z)))
        grid_e.append(row_e)

    for iv in range(nv):
        for iu in range(nu):
            bm_b.faces.new((grid_b[iv][iu], grid_b[iv + 1][iu], grid_b[iv + 1][iu + 1], grid_b[iv][iu + 1]))
    # Stitch all 4 perimeter edges smoothly in 24k gold!
    for iv in range(nv):
        bm_b.faces.new((grid_e[iv][0], grid_b[iv][0], grid_b[iv + 1][0], grid_e[iv + 1][0]))
        bm_b.faces.new((grid_e[iv][nu], grid_e[iv + 1][nu], grid_b[iv + 1][nu], grid_b[iv][nu]))
    for iu in range(nu):
        bm_b.faces.new((grid_e[0][iu], grid_e[0][iu + 1], grid_b[0][iu + 1], grid_b[0][iu]))
        bm_b.faces.new((grid_e[nv][iu], grid_b[nv][iu], grid_b[nv][iu + 1], grid_e[nv][iu + 1]))
    objs.append(new_mesh_obj("MM007GoldShell", bm_b, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 8. WA-001 — METAL LIONESS ON METAL (37x37cm 3D Contoured Wall Relief!)
# =====================================================================
def build_wa001_metal_lioness(mats):
    mat_front = _make_photo_metal_mat(
        "FM_WA001Lioness", os.path.join(REF_BASE, "WA-001", "00.jpg"),
        crop_box=(0.0, 0.0, 1.0, 1.0), metallic=0.80, roughness=0.34,
        normal_strength=0.90, sobel_strength=2.8, max_sz=512
    )

    def lioness_relief(u, v):
        h_head = 0.020 * math.exp(-(((u - 0.56) / 0.28) ** 2 + ((v - 0.72) / 0.21) ** 2) * 1.4)
        h_snout = 0.022 * math.exp(-(((u - 0.83) / 0.16) ** 2 + ((v - 0.72) / 0.15) ** 2) * 1.8)
        h_ear = 0.016 * math.exp(-(((u - 0.24) / 0.11) ** 2 + ((v - 0.82) / 0.13) ** 2) * 2.0)
        h_neck = 0.016 * math.exp(-(((u - 0.46) / 0.22) ** 2 + ((v - 0.28) / 0.30) ** 2) * 1.3)
        return min(0.026, h_head + h_snout * 0.75 + h_ear * 0.6 + h_neck * 0.85)

    return _make_relief_panel_mesh(
        "WA001", w=0.37, h=0.37, depth=0.018,
        mat_front=mat_front, mat_side=mats["bronze_rich"],
        relief_fn=lioness_relief, nx=52, ny=52, z_base=0.0
    )


# =====================================================================
# 9. WA-002 — METAL HORSE ON METAL (37x37cm 3D Contoured Wall Relief!)
# =====================================================================
def build_wa002_metal_horse(mats):
    mat_front = _make_photo_metal_mat(
        "FM_WA002Horse", os.path.join(REF_BASE, "WA-002", "00.jpg"),
        crop_box=(0.0, 0.0, 1.0, 1.0), metallic=0.84, roughness=0.30,
        normal_strength=0.90, sobel_strength=2.8, max_sz=512
    )

    def horse_relief(u, v):
        h_hd = 0.018 * math.exp(-(((u - 0.66) / 0.11) ** 2 + ((v - 0.88) / 0.08) ** 2) * 2.0)
        h_nk = 0.020 * math.exp(-(((u - 0.76) / 0.10) ** 2 + ((v - 0.73) / 0.16) ** 2) * 1.8)
        h_ch = 0.024 * math.exp(-(((u - 0.84) / 0.18) ** 2 + ((v - 0.49) / 0.13) ** 2) * 1.5)
        h_l1 = 0.012 * math.exp(-(((u - (0.58 + (v - 0.10) * 0.35)) / 0.04) ** 2 + ((v - 0.25) / 0.20) ** 2) * 2.2)
        h_l2 = 0.014 * math.exp(-(((u - 0.74) / 0.045) ** 2 + ((v - 0.24) / 0.21) ** 2) * 2.2)
        h_riv = 0.010 * math.exp(-(((u - 0.13) / 0.036) ** 2 + ((v - 0.50) / 0.036) ** 2) * 3.0)
        return min(0.026, max(h_hd, h_nk, h_ch, h_l1, h_l2, h_riv))

    return _make_relief_panel_mesh(
        "WA002", w=0.37, h=0.37, depth=0.018,
        mat_front=mat_front, mat_side=mats["silver_satin"],
        relief_fn=horse_relief, nx=52, ny=52, z_base=0.0
    )


# =====================================================================
# 10. WA-006 — TWINS (FL) (66x66cm 3x3 Grid of 9 Beveled Cast Aluminum Plaques!)
# =====================================================================
def build_wa006_twins(mats):
    objs = []
    mat_front = _make_photo_metal_mat(
        "FM_WA006Twins", os.path.join(REF_BASE, "WA-006", "00.png"),
        crop_box=(0.022, 0.018, 0.972, 0.972), metallic=0.84, roughness=0.28,
        normal_strength=0.72, sobel_strength=2.2, max_sz=512
    )
    W = 0.66
    objs.append(make_beveled_box("WA006BackFrame", (W * 0.97, 0.010, W * 0.97), (0, 0.008, W * 0.5),
                                 bevel=0.002, mat=mats["cavity_dark"]))
    gap = 0.010
    tw = (W - 2 * gap) / 3.0
    for row in range(3):
        for col in range(3):
            cx = -W * 0.5 + tw * 0.5 + col * (tw + gap)
            cz_base = row * (tw + gap)
            pad = 0.008
            u0 = col / 3.0 + pad
            u1 = (col + 1) / 3.0 - pad
            v0 = row / 3.0 + pad
            v1 = (row + 1) / 3.0 - pad
            tile_objs = _make_relief_panel_mesh(
                f"WA006_T{row}_{col}", w=tw, h=tw, depth=0.016,
                mat_front=mat_front, mat_side=mats["silver_satin"],
                relief_fn=None, nx=4, ny=4, uv_bounds=(u0, v0, u1, v1), z_base=cz_base
            )
            for to in tile_objs:
                bm_t = bmesh.new()
                bm_t.from_mesh(to.data)
                bmesh.ops.translate(bm_t, verts=bm_t.verts, vec=Vector((cx, -0.004, 0.0)))
                bm_t.to_mesh(to.data)
                bm_t.free()
                objs.append(to)
    return objs


# =====================================================================
# 11. WA-007 — FLOWER GIRL (21.5x21.5cm Beveled Cast Silver Filigree Wall Plaque!)
# =====================================================================
def build_wa007_flower_girl(mats):
    mat_front = _make_photo_metal_mat(
        "FM_WA007FlowerGirl", os.path.join(REF_BASE, "WA-007", "00.jpg"),
        crop_box=(0.052, 0.062, 0.946, 0.948), metallic=0.86, roughness=0.26,
        normal_strength=0.80, sobel_strength=2.4, max_sz=512
    )
    return _make_relief_panel_mesh(
        "WA007", w=0.215, h=0.215, depth=0.022,
        mat_front=mat_front, mat_side=mats["silver_satin"],
        relief_fn=None, nx=6, ny=6, z_base=0.0
    )


SPECS = {
    "DA100-BL": {"dims": {"height": 32.0, "width": 18.0, "length": 44.0}, "fn": build_da100_dripping_dog},
    "DA130-G":  {"dims": {"height": 30.0, "width": 17.0, "length": 19.0}, "fn": build_da130_jolly_frog},
    "DA150-W":  {"dims": {"height": 33.0, "width": 19.0, "length": 33.0}, "fn": build_da150_pondering_dog},
    "MM-001":   {"dims": {"height": 20.0, "width": 20.0, "length": 20.0}, "fn": build_mm001_concrete_sphere},
    "MM-003":   {"dims": {"height": 40.0, "width": 20.0, "length": 20.0}, "fn": build_mm003_black_concrete_sphere, "revolve": "RevolveGlobe"},
    "MM-004":   {"dims": {"height": 16.0, "width": 16.0, "length": 11.0}, "fn": build_mm004_concrete_quarter_head},
    "MM-007":   {"dims": {"height": 36.0, "width": 8.0,  "length": 8.0},  "fn": build_mm007_golden_quarter_mold},
    "WA-001":   {"dims": {"height": 37.0, "width": 37.0, "length": 4.0},  "fn": build_wa001_metal_lioness, "is_wall": True},
    "WA-002":   {"dims": {"height": 37.0, "width": 37.0, "length": 4.0},  "fn": build_wa002_metal_horse,   "is_wall": True},
    "WA-006":   {"dims": {"height": 66.0, "width": 66.0, "length": 3.0},  "fn": build_wa006_twins,         "is_wall": True},
    "WA-007":   {"dims": {"height": 21.5, "width": 21.5, "length": 2.5},  "fn": build_wa007_flower_girl,   "is_wall": True},
}


def find_ref_file(sku):
    sdir = os.path.join(REF_BASE, sku)
    if os.path.isdir(sdir):
        files = sorted(os.listdir(sdir))
        if files:
            return os.path.join(sdir, files[0])
    return ""


def build_sku(sku):
    spec = SPECS[sku]
    reset_scene()
    mats = get_material_palette()
    rev = spec.get("revolve")
    is_wall = spec.get("is_wall", False)
    objs = spec["fn"](mats)
    if not rev:
        join_objects(objs, name=f"Modern_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=4.0 if is_wall else 8.0,
        alt_az_deg=34.0, alt_elev_deg=14.0 if is_wall else 18.0,
        samples=28, res=448, dist_mult=2.35
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True, revolve_obj_name=rev, is_wall=is_wall
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
