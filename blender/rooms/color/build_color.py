"""
Refined Bespoke Blender model builders for ALL 5 unique SKUs in Room 6: MEISLER IN COLOR (9 catalog pieces).
Pass 2: All anatomical seams, floating tail, hip caps, flat snout, and cello-face overlap fixed cleanly!
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import (
    _make_bsdf_mat,
    get_material_palette,
    make_signature_plaque_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_extruded_poly,
    make_textured_quad,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_plinth,
    make_sculpted_figure,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/color"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/color"
GLB_BASE = "/workspace/models/color"


def make_lacquer_mat(name, rgba, metallic=0.18, roughness=0.14, coat=0.85):
    return _make_bsdf_mat(name, base_color=rgba, metallic=metallic, roughness=roughness,
                          coat=coat, coat_roughness=0.05)


# =====================================================================
# Seamless High-Craft Quadruped Sculptors (Zero Flat Caps / Zero Gaps!)
# =====================================================================

def build_charging_bull_mesh(mats, body_mat, horn_mat, hoof_mat):
    """Muscular Frank Meisler Charging Bull — seamless anatomical shoulders, rounded muzzle & glinting eyes."""
    bm_b = bmesh.new()
    bm_h = bmesh.new()
    bm_f = bmesh.new()
    bm_e = bmesh.new()

    # Seamless tapered torso (starts & ends rounded via tapering endpoints + chest/rump spheres!)
    loft_tube(bm_b, [
        ((-0.105, 0, 0.104), 0.036, 0.038),
        ((-0.056, 0, 0.134), 0.068, 0.064),
        (( 0.005, 0, 0.128), 0.062, 0.060),
        (( 0.064, 0, 0.126), 0.052, 0.052),
        (( 0.114, 0, 0.126), 0.054, 0.052),
        (( 0.142, 0, 0.114), 0.022, 0.022),
    ], segs=22)
    add_ellipsoid(bm_b, (-0.054, 0, 0.126), (0.062, 0.060, 0.058))  # massive shoulder hump blend
    add_ellipsoid(bm_b, ( 0.108, 0, 0.122), (0.048, 0.048, 0.046))  # rounded haunch blend
    add_ellipsoid(bm_b, (-0.092, 0, 0.078), (0.044, 0.024, 0.028), (0, -0.35, 0))  # dewlap

    # Sculpted rounded charging bull head, broad nostrils & white-glinting eyes!
    loft_tube(bm_b, [
        ((-0.090, 0, 0.118), 0.046, 0.042),
        ((-0.132, 0, 0.106), 0.038, 0.034),
        ((-0.168, 0, 0.092), 0.026, 0.025),
    ], segs=18)
    add_ellipsoid(bm_b, (-0.172, 0, 0.090), (0.024, 0.028, 0.022))  # rounded broad bull snout (NO flat cut!)
    add_ellipsoid(bm_b, (-0.160, 0, 0.074), (0.022, 0.020, 0.014))  # lower jaw/chin
    for sy in (-1, 1):
        add_ellipsoid(bm_b, (-0.126, sy * 0.030, 0.124), (0.016, 0.012, 0.012))  # brow
        add_ellipsoid(bm_e, (-0.134, sy * 0.033, 0.116), (0.008, 0.006, 0.007))  # gleaming silver/white eye
        add_ellipsoid(bm_b, (-0.110, sy * 0.044, 0.112), (0.014, 0.020, 0.009), (sy * 0.4, 0, 0))  # ear
        loft_tube(bm_h, [
            ((-0.112, sy * 0.026, 0.134), 0.011, 0.011),
            ((-0.116, sy * 0.066, 0.138), 0.0085, 0.0085),
            ((-0.146, sy * 0.072, 0.145), 0.0055, 0.0055),
            ((-0.170, sy * 0.056, 0.152), 0.0020, 0.0020),
        ], segs=10)

    # 4 Muscular Legs tucked cleanly INSIDE shoulder/haunch blends (zero sticking-out hip cap!)
    leg_specs = [
        (-0.046, -0.028, 0.112, -0.064, -0.042, 0.052, -0.098, -0.044, 0.014, 0.028),
        (-0.040,  0.028, 0.112, -0.030,  0.042, 0.048, -0.014,  0.042, 0.020, 0.028),
        ( 0.104, -0.026, 0.116,  0.124, -0.040, 0.056,  0.144, -0.040, 0.014, 0.030),
        ( 0.096,  0.026, 0.116,  0.088,  0.038, 0.054,  0.094,  0.038, 0.014, 0.030),
    ]
    for hx, hy, hz, kx, ky, kz, fx, fy, fz, rt in leg_specs:
        loft_tube(bm_b, [
            ((hx, hy, hz), rt, rt * 0.85),
            ((kx, ky, kz), rt * 0.56, rt * 0.52),
            ((fx, fy, fz + 0.010), rt * 0.42, rt * 0.42),
        ], segs=12)
        loft_tube(bm_f, [
            ((fx, fy, fz + 0.010), rt * 0.45, rt * 0.45),
            ((fx - 0.006, fy, 0.0), rt * 0.66, rt * 0.60),
        ], segs=12)

    # Dynamic arched bull whip-tail rooted cleanly inside rump!
    loft_tube(bm_b, [
        ((0.126, 0, 0.128), 0.011, 0.011),
        ((0.168, 0, 0.156), 0.0075, 0.0075),
        ((0.154, 0, 0.174), 0.0065, 0.0065),
        ((0.115, 0, 0.154), 0.009, 0.008),
        ((0.086, 0, 0.165), 0.012, 0.010),
        ((0.072, 0, 0.176), 0.004, 0.004),
    ], segs=10)

    return [
        new_mesh_obj("BullBody", bm_b, mat=body_mat, smooth=True),
        new_mesh_obj("BullHorns", bm_h, mat=horn_mat, smooth=True),
        new_mesh_obj("BullHooves", bm_f, mat=hoof_mat, smooth=True),
        new_mesh_obj("BullEyes", bm_e, mat=mats["silver"], smooth=True),
    ]


def build_royal_lion_mesh(mats, body_mat, mane_mat, nose_mat, eye_mat, claw_mat=None):
    """Prowling Muscular Frank Meisler Royal Lion — seamless hip blends & sculpted mane ruff."""
    bm_b = bmesh.new()
    bm_m = bmesh.new()
    bm_n = bmesh.new()
    bm_e = bmesh.new()

    loft_tube(bm_b, [
        ((-0.078, 0, 0.136), 0.044, 0.044),
        ((-0.022, 0, 0.130), 0.044, 0.042),
        (( 0.036, 0, 0.118), 0.034, 0.034),
        (( 0.092, 0, 0.124), 0.044, 0.042),
        (( 0.128, 0, 0.112), 0.022, 0.022),
    ], segs=22)
    add_ellipsoid(bm_b, (0.096, 0, 0.120), (0.044, 0.042, 0.040))  # seamless hip blend

    # Sculpted regal lion head
    add_ellipsoid(bm_b, (-0.118, 0, 0.165), (0.046, 0.040, 0.042))
    add_ellipsoid(bm_b, (-0.160, 0, 0.156), (0.030, 0.026, 0.022))
    add_ellipsoid(bm_b, (-0.152, 0, 0.134), (0.024, 0.020, 0.013), (0, 0.18, 0))
    add_ellipsoid(bm_n, (-0.182, 0, 0.162), (0.014, 0.017, 0.012))
    for sy in (-1, 1):
        add_ellipsoid(bm_b, (-0.106, sy * 0.038, 0.200), (0.013, 0.010, 0.014))
        add_ellipsoid(bm_e, (-0.146, sy * 0.024, 0.175), (0.007, 0.007, 0.007))

    # Full continuous flowing mane hood + sculpted swept fur strands
    loft_tube(bm_m, [
        ((-0.112, 0, 0.200), 0.046, 0.054),
        ((-0.092, 0, 0.170), 0.064, 0.068),
        ((-0.072, 0, 0.136), 0.066, 0.068),
        ((-0.052, 0, 0.102), 0.050, 0.054),
    ], segs=20)
    for i in range(20):
        ang = (i / 20.0) * math.tau
        my = math.sin(ang) * 0.054
        mz = 0.166 + math.cos(ang) * 0.052
        loft_tube(bm_m, [
            ((-0.112, my * 0.85, mz), 0.014, 0.013),
            ((-0.072, my * 1.12, mz - 0.024), 0.017, 0.014),
            ((-0.040, my * 1.02, mz - 0.054), 0.009, 0.008),
        ], segs=8)

    # 4 Muscular Stalking Legs tucked cleanly INSIDE chest & hip (ZERO protruding hip cap!)
    legs = [
        (-0.066, -0.024, 0.122, -0.098, -0.034, 0.056, -0.134, -0.034, 0.014, 0.024),
        (-0.046,  0.024, 0.122, -0.044,  0.034, 0.056, -0.050,  0.034, 0.014, 0.024),
        ( 0.094, -0.024, 0.122,  0.066, -0.034, 0.058,  0.052, -0.034, 0.014, 0.028),
        ( 0.104,  0.024, 0.122,  0.146,  0.034, 0.062,  0.172,  0.034, 0.014, 0.028),
    ]
    for hx, hy, hz, kx, ky, kz, fx, fy, fz, rt in legs:
        loft_tube(bm_b, [
            ((hx, hy, hz), rt, rt * 0.85),
            ((kx, ky, kz), rt * 0.62, rt * 0.58),
            ((fx, fy, fz), rt * 0.52, rt * 0.50),
        ], segs=12)
        add_ellipsoid(bm_b, (fx - 0.012, fy, 0.012), (0.026, 0.020, 0.013))
        if claw_mat is not None:
            for cy in (-0.010, 0.0, 0.010):
                add_ellipsoid(bm_n, (fx - 0.034, fy + cy, 0.008), (0.006, 0.0035, 0.0045))

    loft_tube(bm_b, [
        ((0.118, 0, 0.122), 0.011, 0.011),
        ((0.155, 0, 0.148), 0.0085, 0.0085),
        ((0.162, 0, 0.195), 0.0075, 0.0075),
        ((0.146, 0, 0.238), 0.0070, 0.0070),
        ((0.168, 0, 0.244), 0.013, 0.011),
        ((0.180, 0, 0.238), 0.005, 0.004),
    ], segs=10)

    return [
        new_mesh_obj("LionBody", bm_b, mat=body_mat, smooth=True),
        new_mesh_obj("LionMane", bm_m, mat=mane_mat, smooth=True),
        new_mesh_obj("LionNose", bm_n, mat=nose_mat, smooth=True),
        new_mesh_obj("LionEyes", bm_e, mat=eye_mat, smooth=True),
    ]


def build_arabian_horse_mesh(mats, body_mat, mane_mat=None):
    """High-Stepping Proud Arabian Horse — 100% seamless chest/rump/tail/neck/head + dark glossy eyes!"""
    if mane_mat is None:
        mane_mat = body_mat
    bm_b = bmesh.new()
    bm_m = bmesh.new()
    bm_e = bmesh.new()

    # Seamless organic torso with rounded chest & rounded croup/haunches!
    loft_tube(bm_b, [
        ((-0.114, 0, 0.196), 0.020, 0.020),
        ((-0.092, 0, 0.200), 0.044, 0.040),
        ((-0.032, 0, 0.188), 0.039, 0.036),
        (( 0.036, 0, 0.194), 0.046, 0.041),
        (( 0.072, 0, 0.204), 0.036, 0.032),
    ], segs=22)
    add_ellipsoid(bm_b, (-0.088, 0, 0.196), (0.044, 0.038, 0.042))  # seamless rounded croup!
    add_ellipsoid(bm_b, ( 0.052, 0, 0.198), (0.046, 0.038, 0.044))  # seamless proud chest!

    # Arched swan-like Arabian neck rooted DEEP inside the chest (zero seam!) + sculpted cheek/muzzle!
    loft_tube(bm_b, [
        ((0.048, 0, 0.196), 0.044, 0.034),
        ((0.056, 0, 0.268), 0.031, 0.026),
        ((0.044, 0, 0.336), 0.025, 0.021),
        ((0.060, 0, 0.382), 0.023, 0.020),
    ], segs=18)
    add_ellipsoid(bm_b, (0.062, 0, 0.382), (0.026, 0.022, 0.024))  # rounded jaw/cranium!
    loft_tube(bm_b, [
        ((0.062, 0, 0.382), 0.023, 0.020),
        ((0.094, 0, 0.376), 0.017, 0.015),
        ((0.124, 0, 0.363), 0.011, 0.011),
    ], segs=16)
    add_ellipsoid(bm_b, (0.126, 0, 0.362), (0.013, 0.012, 0.012))  # rounded velvety muzzle!
    for sy in (-1, 1):
        add_ellipsoid(bm_e, (0.082, sy * 0.018, 0.386), (0.0055, 0.005, 0.0055))  # bright glossy dark eyes!
        loft_tube(bm_b, [
            ((0.054, sy * 0.013, 0.398), 0.006, 0.005),
            ((0.064, sy * 0.016, 0.425), 0.0022, 0.0022),
        ], segs=8)

    # Sculpted flowing swept Arabian mane crest!
    for i in range(7):
        t = i / 6.0
        mz = 0.398 - t * 0.165
        mx = 0.036 - math.sin(t * math.pi) * 0.014
        loft_tube(bm_m, [
            ((mx + 0.016, 0, mz + 0.006), 0.011, 0.011),
            ((mx - 0.014, 0, mz - 0.006), 0.012, 0.010),
            ((mx - 0.034, 0, mz - 0.026), 0.0035, 0.0035),
        ], segs=8)

    # 4 Graceful Slender High-Stepping Legs rooted CLEANLY inside chest & croup!
    legs = [
        ( 0.054, -0.018, 0.192,  0.094, -0.024, 0.100,  0.132, -0.024, 0.008, 0.022),
        ( 0.044,  0.018, 0.192,  0.054,  0.024, 0.100,  0.050,  0.024, 0.008, 0.022),
        (-0.086, -0.018, 0.192, -0.098, -0.024, 0.102, -0.108, -0.024, 0.008, 0.025),
        (-0.072,  0.018, 0.192, -0.054,  0.024, 0.102, -0.040,  0.024, 0.008, 0.025),
    ]
    for hx, hy, hz, kx, ky, kz, fx, fy, fz, rt in legs:
        loft_tube(bm_b, [
            ((hx, hy, hz), rt, rt * 0.85),
            ((kx, ky, kz), rt * 0.48, rt * 0.46),
            ((fx, fy, fz + 0.008), rt * 0.36, rt * 0.36),
            ((fx + 0.006, fy, 0.0), rt * 0.54, rt * 0.48),
        ], segs=12)

    # High-Arched Flowing Arabian S-Tail ROOTED DEEP INSIDE CROUP (ZERO GAP!!)!
    loft_tube(bm_m, [
        ((-0.096, 0, 0.204), 0.016, 0.014),
        ((-0.132, 0, 0.228), 0.016, 0.014),
        ((-0.160, 0, 0.214), 0.019, 0.015),
        ((-0.166, 0, 0.165), 0.021, 0.015),
        ((-0.156, 0, 0.118), 0.018, 0.013),
        ((-0.180, 0, 0.105), 0.010, 0.008),
        ((-0.192, 0, 0.120), 0.004, 0.003),
    ], segs=12)

    return [
        new_mesh_obj("HorseBody", bm_b, mat=body_mat, smooth=True),
        new_mesh_obj("HorseMane", bm_m, mat=mane_mat, smooth=True),
        new_mesh_obj("HorseEyes", bm_e, mat=mats["cavity_dark"], smooth=True),
    ]


# =====================================================================
# 1. A060-R — CONCERTO (Cellist leaning left so face is 100% visible + smooth glossy cello!)
# =====================================================================
def build_a060_concerto_red(mats):
    objs = []
    burgundy = make_lacquer_mat("FM_CelloBurgundy", (0.28, 0.012, 0.018, 1.0), metallic=0.26, roughness=0.09, coat=0.95)
    black_gloss = make_lacquer_mat("FM_TuxBlack", (0.015, 0.015, 0.018, 1.0), metallic=0.10, roughness=0.18, coat=0.7)

    objs_p, z0 = make_plinth("ConcBase", w=0.150, d=0.145, h=0.042, mats=mats,
                             stone_key="black_granite", feet=False, stepped=False, sig_text="Frank Meisler")
    objs.extend(objs_p)
    # Draped silver sheet-music scroll on front-right granite base edge (to the right of 'Frank Meisler' signature!)
    objs.append(make_beveled_box("ConcSheetTop", (0.032, 0.044, 0.004), (0.052, -0.052, z0 + 0.002), bevel=0.001, mat=mats["silver"]))
    objs.append(make_beveled_box("ConcSheetDrop", (0.032, 0.004, 0.036), (0.052, -0.074, z0 - 0.016), bevel=0.001, mat=mats["silver"]))

    # Sculpted Bearded Cellist positioned slightly LEFT so his expressive face & red bow-tie sit CLEAR beside cello neck!
    objs.extend(make_sculpted_figure(
        "Cellist", height=0.290, base_center=(-0.022, 0.022, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="cavity_dark", face_mat_key="silver_satin",
        hat_style="hair_bob", beard=True, pose="seated",
        left_arm_pts=[
            ((-0.045, 0.015, 0.195), 0.012, 0.012),
            ((-0.068, -0.022, 0.175), 0.010, 0.010),
            ((-0.042, -0.056, 0.152), 0.009, 0.009),
        ],
        right_arm_pts=[
            ((0.045, 0.015, 0.195), 0.012, 0.012),
            ((0.055, -0.016, 0.205), 0.010, 0.010),
            ((0.042, -0.044, 0.215), 0.009, 0.009),
        ]
    ))
    objs.append(make_beveled_box("CellistBowTie", (0.030, 0.012, 0.013), (-0.022, -0.018, z0 + 0.214), bevel=0.002, mat=burgundy))

    # Smooth voluptuous classical figure-8 Glossy BURGUNDY-RED CELLO (proper wide C-bout waist, rounded bouts!)
    cx_c = 0.014
    cy_c = -0.032
    cz_c = z0 + 0.046
    # Classical violin/cello silhouette interpolated smoothly via Catmull-Rom from 11 exact bout stations
    raw_profile = [
        (0.000, 0.000), (0.036, 0.006), (0.054, 0.026), (0.056, 0.052),
        (0.044, 0.076), (0.029, 0.094), (0.040, 0.114), (0.044, 0.138),
        (0.034, 0.158), (0.016, 0.168), (0.000, 0.171),
    ]
    right_half = []
    for i in range(len(raw_profile) - 1):
        p0 = raw_profile[max(0, i - 1)]
        p1 = raw_profile[i]
        p2 = raw_profile[i + 1]
        p3 = raw_profile[min(len(raw_profile) - 1, i + 2)]
        steps = 4 if i < len(raw_profile) - 2 else 5
        for s in range(steps):
            t = s / 4.0
            t2, t3 = t * t, t * t * t
            rx = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            rz = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            right_half.append((cx_c + max(0.0, rx), cz_c + rz))
    left_half = [(cx_c - (px - cx_c), pz) for (px, pz) in reversed(right_half[1:-1])]
    cello_pts = right_half + left_half
    objs.append(make_extruded_poly("CelloBody", cello_pts, 0.032, plane="XZ", offset_axis=cy_c,
                                   bevel=0.0055, mat=burgundy, smooth=True))
    objs.append(make_lathe("CelloEndpin", [(0.0025, 0), (0.0025, 0.050)], segments=12, center=(cx_c, cy_c, z0), mat=mats["silver"]))
    objs.append(make_beveled_box("CelloFingerboard", (0.013, 0.008, 0.165), (cx_c, cy_c - 0.018, cz_c + 0.185),
                                 bevel=0.0012, mat=black_gloss))
    objs.append(make_lathe("CelloScroll", [(0.0095, 0), (0.0095, 0.016)], segments=16,
                           center=(cx_c, cy_c - 0.016, cz_c + 0.275), rot_euler=(0, math.pi / 2, 0), mat=black_gloss))
    objs.append(make_beveled_box("CelloTailpiece", (0.015, 0.006, 0.044), (cx_c, cy_c - 0.018, cz_c + 0.032),
                                 bevel=0.001, mat=black_gloss))
    objs.append(make_beveled_box("CelloBridge", (0.024, 0.004, 0.010), (cx_c, cy_c - 0.020, cz_c + 0.082),
                                 bevel=0.0006, mat=mats["silver"]))
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"CelloFHole_{sx}", (0.0045, 0.004, 0.034),
                                     (cx_c + sx * 0.021, cy_c - 0.0165, cz_c + 0.084), bevel=0.001,
                                     rot_euler=(0, sx * 0.14, 0), mat=mats["enamel_white"]))
    objs.append(make_beveled_box("CelloBowStick", (0.165, 0.004, 0.004), (cx_c - 0.010, cy_c - 0.028, cz_c + 0.120),
                                 bevel=0.0005, rot_euler=(0, -0.22, 0), mat=black_gloss))
    objs.append(make_beveled_box("CelloBowHair", (0.158, 0.002, 0.0025), (cx_c - 0.010, cy_c - 0.026, cz_c + 0.114),
                                 bevel=0.0003, rot_euler=(0, -0.22, 0), mat=mats["enamel_white"]))
    return objs


def build_d304_red_bull(mats):
    red_met = make_lacquer_mat("FM_BullMetallicRed", (0.38, 0.018, 0.014, 1.0), metallic=0.68, roughness=0.16, coat=0.90)
    return build_charging_bull_mesh(mats, red_met, mats["silver"], mats["silver_dark"])


def build_d332_black_lion(mats):
    blk_lacq = make_lacquer_mat("FM_RoyalBlack", (0.018, 0.018, 0.020, 1.0), metallic=0.18, roughness=0.22, coat=0.65)
    return build_royal_lion_mesh(mats, blk_lacq, blk_lacq, blk_lacq, mats["gold"])


def build_d333_white_lion(mats):
    wht_lacq = make_lacquer_mat("FM_RoyalWhite", (0.92, 0.92, 0.91, 1.0), metallic=0.03, roughness=0.15, coat=0.80)
    return build_royal_lion_mesh(mats, wht_lacq, wht_lacq, mats["gold_polished"], mats["gold_polished"], claw_mat=mats["gold_polished"])


def build_d512o_orange_horse(mats):
    # Deep rich saturated burnt-amber orange lacquer calibrated for AgX (matches D512-O/00.jpg!)
    org_lacq = make_lacquer_mat("FM_HorseOrange", (0.72, 0.19, 0.003, 1.0), metallic=0.14, roughness=0.12, coat=0.92)
    return build_arabian_horse_mesh(mats, org_lacq, org_lacq)


SPECS = {
    "A060-R": {"dims": {"height": 36.0, "width": 18.0, "length": 15.0}, "fn": build_a060_concerto_red},
    "D304":   {"dims": {"height": 21.0, "width": 30.0, "length": 17.0}, "fn": build_d304_red_bull},
    "D332":   {"dims": {"height": 25.0, "width": 34.0, "length": 16.0}, "fn": build_d332_black_lion},
    "D333":   {"dims": {"height": 25.0, "width": 34.0, "length": 16.0}, "fn": build_d333_white_lion},
    "D512-O": {"dims": {"height": 45.0, "width": 36.0, "length": 14.0}, "fn": build_d512o_orange_horse},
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
    objs = spec["fn"](mats)
    join_objects(objs, name=f"Color_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=8.0,
        alt_az_deg=36.0, alt_elev_deg=18.0,
        samples=30, res=448, dist_mult=2.40
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
