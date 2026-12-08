"""
Bespoke Blender model builders for ALL 23 unique SKUs in Room 11: PROFESSIONS & HOBBIES (47 catalog pieces).

Modeled directly from frank-meisler.com photography:
  A040 : BALANCING ACT — black granite, accountant balancing over slanted legless desk with computer & ledgers!
  A050 : LADY ON THE MOVE — grey marble, multitasking career woman on skateboard with briefcase, baby & bag!
  A120 : THE LEARNED FRIEND — black granite, wigged barrister in flowing dark courtroom gown gesturing with writ!
  A130 : DOCTOR IN THE HOUSE — black granite, silver doctor leaning on golden hospital bed-frame!
  A160 : POKER PLAYER — green marble, chin-in-hand poker player at floating card table with royal flush & cocktail!
  A200 : DENTAL PRACTICE — wide black granite, dentist & reclining patient in silver/gold mechanical dental chair!
  A210 : PHARMACIST — black granite, silver pharmacist leaning on dark apothecary cabinet with golden mortar & jars!
  A240 : GOLFER — black granite with mini gold flag, silver & gold golfer mid-backswing with golf club!
  A250 : TENNIS PLAYER (FL) — black granite, serving male tennis player tossing golden ball with racquet behind!
  A255 : FISHERMAN — green marble, bearded silver fisherman with long curved golden rod & dangling golden fish!
  A260 : LE CHEF — black granite, chef in tall puffy toque hat tossing golden frying pan & lifting golden ladle!
  A270 : EXECUTIVE POWER — green marble, executive running on inclined treadmill lifting dumbbell & briefcase!
  A280 : SKIER — white snow-marble, crouched dark-bronze & gold skier on twin silver skis with ski poles!
  A290 : WINNING STROKE (FL) — green marble, female tennis player in pleated skirt swinging golden racquet!
  A300 : THE LEGAL LADY — black granite, female attorney holding golden writ leaning on column with Scales of Justice!
  A370 : HUNTER — grey granite, bearded hunter with bird atop cap, long golden rifle & rooster at feet!
  A380 : THE LUCKY FISHERMAN — green marble, fisherman in waders holding giant golden fish beside loyal bronze dog!
  A400 : IN THE NET — green marble, tall leaping golden-jersey basketball player dunking over defender into gold hoop!
  A410 : FOOTBALL PLAYERS — green marble, acrobatic mid-air gold-jersey soccer player volleying golden football!
  A420 : CHESS PLAYERS — green marble, thinking chess master behind floating chessboard with pieces & rival hand!
  A430 : HOCKEY PLAYER — stepped white ice-marble, gold-jerseyed ice skater swinging long dark hockey stick!
  B490 : PORTRAIT OF AN EXECUTIVE (FL) — black granite, suited executive on phone at desk with gold laptop & globe!
  B600 : MAN OF DECISION — stepped green marble, tall suited executive beside pedestal desk with golden globe!
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import get_material_palette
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
    make_sculpted_figure,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/professions"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/professions"
GLB_BASE = "/workspace/models/professions"


def _make_racquet(name, center, rot_euler, mat, scale=1.0):
    s = scale
    objs = []
    # Handle + oval strung racquet head!
    objs.append(make_lathe(f"{name}_Hdl", [(0.0025 * s, 0), (0.0025 * s, 0.036 * s)], segments=10,
                           center=center, rot_euler=rot_euler, mat=mat))
    bm = bmesh.new()
    segs = 20
    rx, rz = 0.016 * s, 0.024 * s
    pts = [((math.cos(i / segs * math.tau) * rx, 0, 0.058 * s + math.sin(i / segs * math.tau) * rz), 0.0025 * s, 0.0025 * s) for i in range(segs + 1)]
    loft_tube(bm, pts, segs=8, smooth_spline=False)
    for k in range(-2, 3):
        x = k * rx * 0.36
        loft_tube(bm, [((x, 0, 0.038 * s), 0.0007 * s, 0.0007 * s), ((x, 0, 0.078 * s), 0.0007 * s, 0.0007 * s)], segs=5)
    mat_t = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat_t, verts=bm.verts)
    objs.append(new_mesh_obj(f"{name}_Head", bm, mat=mat, smooth=True))
    return objs


def _make_mini_globe(name, center, radius, mats):
    objs = []
    objs.append(make_lathe(f"{name}_St", [(radius * 0.7, 0), (radius * 0.2, radius * 0.5), (radius * 0.2, radius * 1.1)],
                           segments=14, center=(center[0], center[1], center[2] - radius * 1.8), mat=mats["gold"]))
    bm = bmesh.new()
    add_ellipsoid(bm, center, (radius, radius, radius))
    objs.append(new_mesh_obj(f"{name}_Sp", bm, mat=mats["silver"], smooth=True))
    objs.append(make_lathe(f"{name}_Ring", [(radius * 1.08, 0), (radius * 1.18, 0), (radius * 1.18, 0.003), (radius * 1.08, 0.003)],
                           segments=22, center=center, rot_euler=(math.pi / 2, 0.35, 0), mat=mats["gold"], cap_bottom=False, cap_top=False))
    return objs


# =====================================================================
# 1. A040 — BALANCING ACT (Accountant Balancing Over Legless Desk + Computer!)
# =====================================================================
def build_a040_balancing_act(mats):
    objs, z0 = make_plinth("A040Base", w=0.20, d=0.18, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A040Acc", height=0.245, base_center=(0.014, 0.024, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="seated", vest_style="tie",
        torso_lean=(0.35, 0.0),
        left_arm_pts=[((-0.028, 0, 0.168), 0.011, 0.011), ((-0.048, -0.045, 0.140), 0.010, 0.010), ((-0.032, -0.088, 0.132), 0.009, 0.009)],
        right_arm_pts=[((0.028, 0, 0.168), 0.011, 0.011), ((0.048, -0.045, 0.140), 0.010, 0.010), ((0.032, -0.088, 0.132), 0.009, 0.009)],
    ))
    # Floating legless slanted accountant desktop balanced across his knees + CRT monitor & ledgers!
    objs.append(make_beveled_box("A040Desk", (0.195, 0.092, 0.009), (-0.006, -0.026, z0 + 0.118),
                                 bevel=0.002, rot_euler=(0.05, 0.10, 0.0), mat=mats["silver_satin"]))
    objs.append(make_beveled_box("A040Mon", (0.046, 0.042, 0.044), (-0.016, -0.034, z0 + 0.146),
                                 bevel=0.003, rot_euler=(0.05, 0.10, -0.25), mat=mats["bronze_dark"]))
    objs.append(make_beveled_box("A040Ledgers", (0.048, 0.052, 0.018), (-0.068, -0.028, z0 + 0.128),
                                 bevel=0.0015, rot_euler=(0.05, 0.10, 0.15), mat=mats["gold"]))
    return objs


# =====================================================================
# 2. A050 — LADY ON THE MOVE (Career Lady on Skateboard with Briefcase & Baby!)
# =====================================================================
def build_a050_lady_on_move(mats):
    objs, z0 = make_plinth("A050Base", w=0.17, d=0.11, h=0.022, mats=mats, stone_key="grey_granite", sig_text="Frank Meisler")
    # Rolling metallic skateboard with 4 golden wheels!
    objs.append(make_beveled_box("A050Board", (0.095, 0.032, 0.006), (0.0, 0.0, z0 + 0.014), bevel=0.002, mat=mats["silver_satin"]))
    for sx in (-0.030, 0.030):
        for sy in (-0.016, 0.016):
            objs.append(make_lathe(f"A050W_{sx:.2f}_{sy:.2f}", [(0.007, 0), (0.007, 0.006)], segments=14,
                                   center=(sx, sy, z0 + 0.007), rot_euler=(math.pi / 2, 0, 0), mat=mats["gold"]))
    # Dynamic striding silver lady with flowing hair, briefcase & shopping bag!
    objs.extend(make_sculpted_figure(
        "A050Lady", height=0.205, base_center=(0.0, 0.0, z0 + 0.018), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_long", beard=False, pose="dancing", vest_style="lapel",
        torso_lean=(0.14, 0.10),
        left_arm_pts=[((-0.024, 0, 0.142), 0.009, 0.009), ((-0.052, -0.016, 0.130), 0.008, 0.008), ((-0.072, -0.020, 0.116), 0.007, 0.007)],
        right_arm_pts=[((0.024, 0, 0.142), 0.009, 0.009), ((0.056, -0.012, 0.122), 0.008, 0.008), ((0.078, -0.014, 0.096), 0.007, 0.007)],
    ))
    objs.append(make_beveled_box("A050Briefcase", (0.048, 0.014, 0.036), (0.084, -0.014, z0 + 0.094),
                                 bevel=0.002, rot_euler=(0, 0.25, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("A050ShopBag", (0.028, 0.018, 0.032), (-0.080, -0.018, z0 + 0.122),
                                 bevel=0.002, rot_euler=(0, -0.30, 0), mat=mats["gold_antique"]))
    return objs


# =====================================================================
# 3. A120 — THE LEARNED FRIEND (Wigged Barrister in Flowing Dark Gown!)
# =====================================================================
def build_a120_learned_friend(mats):
    objs, z0 = make_plinth("A120Base", w=0.14, d=0.14, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A120Barrister", height=0.335, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="hair_bob", beard=False, pose="standing", vest_style="lapel",
        left_arm_pts=[((-0.038, 0, 0.232), 0.014, 0.014), ((-0.078, -0.025, 0.232), 0.012, 0.012), ((-0.105, -0.038, 0.228), 0.011, 0.011)],
        right_arm_pts=[((0.038, 0, 0.232), 0.014, 0.014), ((0.068, -0.024, 0.205), 0.012, 0.012), ((0.048, -0.042, 0.212), 0.011, 0.011)],
    ))
    objs.append(make_beveled_box("A120Brief", (0.042, 0.014, 0.056), (0.054, -0.040, z0 + 0.222),
                                 bevel=0.002, rot_euler=(0.15, -0.25, 0.2), mat=mats["gold"]))
    return objs


# =====================================================================
# 4. A130 — DOCTOR IN THE HOUSE (Doctor Leaning on Golden Hospital Bed-Frame!)
# =====================================================================
def build_a130_doctor(mats):
    objs, z0 = make_plinth("A130Base", w=0.22, d=0.115, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Classic brass/golden hospital bed-frame headboard on left (-X) with vertical bars!
    for bx in (-0.095, -0.018):
        objs.append(make_lathe(f"A130Post_{bx:.2f}", [(0.004, 0), (0.004, 0.132), (0.008, 0.138), (0.0, 0.144)],
                               segments=12, center=(bx, 0.0, z0), mat=mats["gold"]))
    for bz in (0.042, 0.118):
        objs.append(make_beveled_box(f"A130Bar_{bz:.2f}", (0.080, 0.006, 0.006), (-0.056, 0.0, z0 + bz), bevel=0.001, mat=mats["gold"]))
    for k in range(4):
        objs.append(make_lathe(f"A130Sp_{k}", [(0.0025, 0), (0.0025, 0.078)], segments=8,
                               center=(-0.082 + k * 0.017, 0.0, z0 + 0.042), mat=mats["gold"]))
    # Patient's cute little silver feet peeking through bed bars!
    for fx in (-0.068, -0.042):
        bm_f = bmesh.new()
        add_ellipsoid(bm_f, (fx, -0.008, z0 + 0.062), (0.008, 0.016, 0.014))
        objs.append(new_mesh_obj(f"A130Foot_{fx:.2f}", bm_f, mat=mats["silver"], smooth=True))

    # Suave silver-coated Doctor leaning comfortably against bed post on right (+X)!
    objs.extend(make_sculpted_figure(
        "A130Doc", height=0.295, base_center=(0.046, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, vest_style="tie",
        torso_lean=(0.0, -0.08),
        left_arm_pts=[((-0.034, 0, 0.205), 0.012, 0.012), ((-0.062, -0.008, 0.165), 0.011, 0.011), ((-0.066, -0.004, 0.132), 0.010, 0.010)],
    ))
    return objs


# =====================================================================
# 5. A160 — POKER PLAYER (Chin-in-Hand at Card Table + Royal Flush & Cocktail!)
# =====================================================================
def build_a160_poker_player(mats):
    objs, z0 = make_plinth("A160Base", w=0.16, d=0.15, h=0.028, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A160Player", height=0.335, base_center=(0.0, 0.022, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="seated", vest_style="tie",
        left_arm_pts=[((-0.036, 0, 0.232), 0.013, 0.013), ((-0.052, -0.036, 0.188), 0.011, 0.011), ((-0.012, -0.048, 0.268), 0.010, 0.010)],
        right_arm_pts=[((0.036, 0, 0.232), 0.013, 0.013), ((0.048, -0.042, 0.188), 0.011, 0.011), ((0.028, -0.056, 0.215), 0.010, 0.010)],
    ))
    # Floating poker card table + fanned golden Royal Flush cards + martini glass & chips!
    objs.append(make_beveled_box("A160Table", (0.205, 0.130, 0.009), (0, -0.024, z0 + 0.168), bevel=0.002, mat=mats["silver_satin"]))
    for k in range(4):
        objs.append(make_beveled_box(f"A160Card_{k}", (0.020, 0.002, 0.030), (0.024 + k * 0.007, -0.048, z0 + 0.216),
                                     bevel=0.0004, rot_euler=(0.15, -0.20 + k * 0.14, 0.1), mat=mats["gold"]))
    # Cocktail glass & poker chips on table!
    objs.append(make_lathe("A160Martini", [(0.010, 0), (0.002, 0.004), (0.002, 0.022), (0.016, 0.036), (0.014, 0.036), (0.0, 0.022)],
                           segments=16, center=(-0.054, -0.048, z0 + 0.172), mat=mats["gold"]))
    objs.append(make_lathe("A160Chips", [(0.012, 0), (0.012, 0.016)], segments=16, center=(-0.078, -0.036, z0 + 0.172), mat=mats["gold_antique"]))
    return objs


# =====================================================================
# 6. A200 — DENTAL PRACTICE (Dentist & Reclining Patient in Dental Chair!)
# =====================================================================
def build_a200_dental_practice(mats):
    objs, z0 = make_plinth("A200Base", w=0.22, d=0.24, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Mechanical Dental Chair pedestal + reclining seat & backrest!
    objs.append(make_lathe("A200ChairBase", [(0.052, 0), (0.048, 0.012), (0.020, 0.024), (0.020, 0.068)],
                           segments=22, center=(0, 0.0, z0), mat=mats["gold"]))
    objs.append(make_beveled_box("A200Seat", (0.088, 0.110, 0.018), (0.0, -0.010, z0 + 0.072),
                                 bevel=0.004, rot_euler=(-0.22, 0, 0), mat=mats["silver_satin"]))
    objs.append(make_beveled_box("A200Back", (0.084, 0.018, 0.115), (0.0, 0.056, z0 + 0.122),
                                 bevel=0.004, rot_euler=(0.45, 0, 0), mat=mats["silver_satin"]))
    # Standing silver Dentist leaning attentively from behind-left (-X) over reclining Patient!
    objs.extend(make_sculpted_figure(
        "A200Dentist", height=0.235, base_center=(-0.056, 0.030, z0 + 0.012), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, vest_style="lapel",
        rot_z=-0.55, torso_lean=(0.22, 0.12),
    ))
    objs.extend(make_sculpted_figure(
        "A200Patient", height=0.195, base_center=(0.018, 0.010, z0 + 0.048), mats=mats,
        coat_mat_key="gold_antique", accent_mat_key="silver", face_mat_key="silver",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, pose="seated", vest_style="none",
        torso_lean=(-0.38, 0.0), rot_z=0.30,
    ))
    return objs


# =====================================================================
# 7. A210 — PHARMACIST (Silver Pharmacist Leaning on Apothecary Cabinet!)
# =====================================================================
def build_a210_pharmacist(mats):
    objs, z0 = make_plinth("A210Base", w=0.22, d=0.115, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Dark bronze apothecary chest with drawers + golden mortar & pestle + apothecary bottles!
    objs.append(make_beveled_box("A210Cab", (0.078, 0.068, 0.125), (-0.056, 0.0, z0 + 0.062), bevel=0.003, mat=mats["bronze_dark"]))
    for k in range(3):
        objs.append(make_beveled_box(f"A210Drw_{k}", (0.064, 0.008, 0.026), (-0.056, -0.036, z0 + 0.026 + k * 0.034),
                                     bevel=0.001, mat=mats["gold_antique"]))
    # Golden mortar & pestle + glass-like silver medicine vials on cabinet top!
    objs.append(make_lathe("A210Mortar", [(0.011, 0), (0.016, 0.012), (0.018, 0.024), (0.014, 0.024), (0.011, 0.008)],
                           segments=18, center=(-0.072, -0.006, z0 + 0.125), mat=mats["gold"]))
    objs.append(make_lathe("A210Bottle", [(0.008, 0), (0.008, 0.022), (0.004, 0.026), (0.004, 0.032)],
                           segments=14, center=(-0.040, -0.008, z0 + 0.125), mat=mats["gold"]))
    objs.extend(make_sculpted_figure(
        "A210Pharm", height=0.295, base_center=(0.044, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, vest_style="tie",
        torso_lean=(0.0, -0.08),
        left_arm_pts=[((-0.034, 0, 0.205), 0.012, 0.012), ((-0.058, -0.006, 0.160), 0.011, 0.011), ((-0.062, -0.004, 0.132), 0.010, 0.010)],
    ))
    return objs


# =====================================================================
# 8. A240 — GOLFER (Dynamic Backswing + Golden Golf Club + Mini Flag!)
# =====================================================================
def build_a240_golfer(mats):
    objs, z0 = make_plinth("A240Base", w=0.125, d=0.105, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A240Golfer", height=0.200, base_center=(0.010, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, pose="dancing", vest_style="lapel",
        torso_lean=(0.08, -0.10),
        left_arm_pts=[((-0.022, 0, 0.138), 0.009, 0.009), ((0.008, -0.028, 0.156), 0.008, 0.008), ((0.032, -0.022, 0.172), 0.007, 0.007)],
        right_arm_pts=[((0.022, 0, 0.138), 0.009, 0.009), ((0.044, -0.016, 0.156), 0.008, 0.008), ((0.038, -0.020, 0.174), 0.007, 0.007)],
    ))
    # Long golden golf club angled across overhead backswing + miniature golden pin flag on plinth!
    objs.append(make_lathe("A240ClubShaft", [(0.0022, 0), (0.0022, 0.125)], segments=10,
                           center=(0.048, -0.018, z0 + 0.172), rot_euler=(0, -1.25, 0.25), mat=mats["gold"]))
    objs.append(make_beveled_box("A240ClubHead", (0.022, 0.008, 0.010), (-0.068, -0.018, z0 + 0.212),
                                 bevel=0.002, rot_euler=(0, -0.35, 0), mat=mats["gold"]))
    objs.append(make_lathe("A240FlagPole", [(0.0018, 0), (0.0018, 0.068)], segments=8,
                           center=(-0.042, -0.030, z0), rot_euler=(0, -0.35, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("A240Flag", (0.022, 0.002, 0.014), (-0.068, -0.030, z0 + 0.058),
                                 bevel=0.0005, rot_euler=(0, -0.35, 0), mat=mats["gold"]))
    return objs


# =====================================================================
# 9. A250 — TENNIS PLAYER (FL) (Serving Male Tennis Player + Ball Toss + Racquet!)
# =====================================================================
def build_a250_tennis_male(mats):
    objs, z0 = make_plinth("A250Base", w=0.135, d=0.135, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A250Player", height=0.215, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="lapel",
        left_arm_pts=[((-0.024, 0, 0.148), 0.009, 0.009), ((-0.056, -0.012, 0.168), 0.008, 0.008), ((-0.064, -0.012, 0.184), 0.007, 0.007)],
        right_arm_pts=[((0.024, 0, 0.148), 0.009, 0.009), ((0.044, -0.014, 0.188), 0.008, 0.008), ((0.042, -0.016, 0.232), 0.007, 0.007)],
    ))
    objs.extend(_make_racquet("A250Racq", (-0.064, -0.012, z0 + 0.180), (0.0, -0.45, 0.2), mats["gold"], scale=1.05))
    bm_b = bmesh.new()
    add_ellipsoid(bm_b, (0.042, -0.016, z0 + 0.244), (0.0075, 0.0075, 0.0075))
    objs.append(new_mesh_obj("A250Ball", bm_b, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 10. A255 — FISHERMAN (Green Marble + Long Curved Rod & Dangling Golden Fish!)
# =====================================================================
def build_a255_fisherman(mats):
    objs, z0 = make_plinth("A255Base", w=0.13, d=0.12, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A255Fish", height=0.195, base_center=(-0.012, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=True, vest_style="lapel",
        right_arm_pts=[((0.022, 0, 0.134), 0.009, 0.009), ((0.036, -0.022, 0.122), 0.008, 0.008), ((0.026, -0.034, 0.136), 0.007, 0.007)],
    ))
    # Tall flexible golden fishing rod + fishing line & dangling golden fish!
    bm_rod = bmesh.new()
    loft_tube(bm_rod, [((0.014, -0.032, z0 + 0.118), 0.0028, 0.0028), ((0.056, -0.034, z0 + 0.200), 0.0022, 0.0022),
                       ((0.088, -0.034, z0 + 0.248), 0.0014, 0.0014)], segs=8)
    loft_tube(bm_rod, [((0.088, -0.034, z0 + 0.248), 0.0008, 0.0008), ((0.088, -0.034, z0 + 0.078), 0.0008, 0.0008)], segs=6)
    # Sculpted dangling golden fish!
    add_ellipsoid(bm_rod, (0.088, -0.034, z0 + 0.068), (0.012, 0.006, 0.020))
    add_ellipsoid(bm_rod, (0.088, -0.034, z0 + 0.044), (0.014, 0.004, 0.009))
    objs.append(new_mesh_obj("A255RodFish", bm_rod, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 11. A260 — LE CHEF (Tall Puffy Chef Toque + Frying Pan + Raised Ladle!)
# =====================================================================
def build_a260_le_chef(mats):
    objs, z0 = make_plinth("A260Base", w=0.13, d=0.12, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A260Chef", height=0.225, base_center=(-0.006, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="none", beard=False, vest_style="lapel",
        left_arm_pts=[((-0.025, 0, 0.154), 0.010, 0.010), ((-0.044, -0.024, 0.136), 0.009, 0.009), ((-0.012, -0.044, 0.128), 0.008, 0.008)],
        right_arm_pts=[((0.025, 0, 0.154), 0.010, 0.010), ((0.048, -0.016, 0.194), 0.009, 0.009), ((0.036, -0.018, 0.238), 0.008, 0.008)],
    ))
    # Tall puffy white-silver Chef's Toque Hat!
    objs.append(make_lathe("A260Toque", [(0.018, 0), (0.020, 0.016), (0.028, 0.032), (0.024, 0.046), (0.0, 0.048)],
                           segments=20, center=(-0.006, -0.002, z0 + 0.208), mat=mats["silver"], smooth=True))
    # Golden frying pan held forward + raised golden ladle!
    objs.append(make_lathe("A260Pan", [(0.028, 0), (0.032, 0.010), (0.028, 0.012), (0.0, 0.006)],
                           segments=22, center=(0.032, -0.048, z0 + 0.122), mat=mats["gold"]))
    objs.append(make_beveled_box("A260PanHdl", (0.048, 0.006, 0.005), (-0.004, -0.046, z0 + 0.128), bevel=0.001, mat=mats["bronze_dark"]))
    objs.append(make_lathe("A260Ladle", [(0.002, 0), (0.002, 0.046), (0.009, 0.052), (0.0, 0.056)],
                           segments=14, center=(0.030, -0.018, z0 + 0.238), rot_euler=(0, -1.1, 0), mat=mats["gold"]))
    return objs


# =====================================================================
# 12. A270 — EXECUTIVE POWER (Jogging on Inclined Treadmill + Dumbbell & Briefcase!)
# =====================================================================
def build_a270_executive_power(mats):
    objs, z0 = make_plinth("A270Base", w=0.22, d=0.14, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    # Inclined silver & gold gym treadmill deck + control console upright!
    objs.append(make_beveled_box("A270Deck", (0.175, 0.072, 0.016), (0.0, 0.0, z0 + 0.014),
                                 bevel=0.003, rot_euler=(0, -0.08, 0), mat=mats["silver_satin"]))
    objs.append(make_beveled_box("A270Belt", (0.140, 0.056, 0.004), (0.006, 0.0, z0 + 0.024),
                                 bevel=0.001, rot_euler=(0, -0.08, 0), mat=mats["gold_antique"]))
    objs.append(make_beveled_box("A270ConsolePost", (0.012, 0.062, 0.112), (-0.072, 0.0, z0 + 0.072),
                                 bevel=0.002, rot_euler=(0, 0.18, 0), mat=mats["silver"]))
    objs.append(make_beveled_box("A270ConsoleTop", (0.042, 0.068, 0.012), (-0.082, 0.0, z0 + 0.126),
                                 bevel=0.002, rot_euler=(0, 0.52, 0), mat=mats["silver_satin"]))
    # Energetic silver executive jogging on treadmill lifting briefcase & dumbbell!
    objs.extend(make_sculpted_figure(
        "A270Exec", height=0.215, base_center=(0.018, 0.0, z0 + 0.024), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="tie",
        left_arm_pts=[((-0.024, 0, 0.148), 0.009, 0.009), ((-0.048, -0.010, 0.188), 0.008, 0.008), ((-0.054, -0.010, 0.228), 0.007, 0.007)],
        right_arm_pts=[((0.024, 0, 0.148), 0.009, 0.009), ((0.054, -0.010, 0.168), 0.008, 0.008), ((0.056, -0.010, 0.196), 0.007, 0.007)],
    ))
    objs.append(make_beveled_box("A270Brief", (0.036, 0.012, 0.044), (-0.038, -0.010, z0 + 0.270),
                                 bevel=0.002, rot_euler=(0, -0.25, 0), mat=mats["gold"]))
    # Dumbbell in right hand!
    objs.append(make_lathe("A270Dumb", [(0.012, 0), (0.012, 0.008), (0.003, 0.010), (0.003, 0.028), (0.012, 0.030), (0.012, 0.038)],
                           segments=14, center=(0.058, -0.010, z0 + 0.222), rot_euler=(0, math.pi / 2, 0), mat=mats["bronze_dark"]))
    return objs


# =====================================================================
# 13. A280 — SKIER (White Snow-Marble + Crouched Skier on Twin Silver Skis!)
# =====================================================================
def build_a280_skier(mats):
    objs, z0 = make_plinth("A280Base", w=0.18, d=0.16, h=0.022, mats=mats, stone_key="white_marble", sig_text=None)
    # Twin long silver downhill skis with curved upturned tips!
    for sy in (-0.024, 0.024):
        objs.append(make_beveled_box(f"A280Ski_{sy:.2f}", (0.195, 0.016, 0.004), (0.0, sy, z0 + 0.004),
                                     bevel=0.001, rot_euler=(0, 0, -0.22), mat=mats["silver"]))
    # Crouched dark-bronze & gold alpine skier with pom-pom hat & twin ski poles!
    objs.extend(make_sculpted_figure(
        "A280Skier", height=0.205, base_center=(0.0, 0.0, z0 + 0.006), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, pose="seated", vest_style="lapel",
        torso_lean=(0.35, 0.14), rot_z=-0.25,
        left_arm_pts=[((-0.024, 0, 0.142), 0.009, 0.009), ((-0.058, -0.024, 0.128), 0.008, 0.008), ((-0.072, -0.032, 0.118), 0.007, 0.007)],
        right_arm_pts=[((0.024, 0, 0.142), 0.009, 0.009), ((0.056, -0.026, 0.122), 0.008, 0.008), ((0.064, -0.036, 0.104), 0.007, 0.007)],
    ))
    # Twin golden ski poles plugged directly into his left & right gloved hands angling down to snow!
    bm_pl = bmesh.new()
    loft_tube(bm_pl, [((-0.072, -0.022, z0 + 0.120), 0.0020, 0.0020), ((-0.095, 0.018, z0 + 0.006), 0.0018, 0.0018)], segs=8)
    loft_tube(bm_pl, [((0.064, -0.028, z0 + 0.108), 0.0020, 0.0020), ((0.088, 0.012, z0 + 0.006), 0.0018, 0.0018)], segs=8)
    objs.append(new_mesh_obj("A280Poles", bm_pl, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 14. A290 — WINNING STROKE (FL) (Female Tennis Player Mid-Forehand Swing!)
# =====================================================================
def build_a290_winning_stroke(mats):
    objs, z0 = make_plinth("A290Base", w=0.16, d=0.095, h=0.022, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A290Lady", height=0.185, base_center=(-0.010, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, pose="dancing", vest_style="none",
        left_arm_pts=[((-0.022, 0, 0.128), 0.008, 0.008), ((-0.044, -0.014, 0.110), 0.007, 0.007), ((-0.028, -0.026, 0.104), 0.006, 0.006)],
        right_arm_pts=[((0.022, 0, 0.128), 0.008, 0.008), ((0.048, -0.018, 0.116), 0.007, 0.007), ((0.056, -0.022, 0.124), 0.006, 0.006)],
    ))
    # Flared pleated silver tennis skirt + gleaming golden racquet!
    objs.append(make_lathe("A290Skirt", [(0.028, 0), (0.022, 0.024), (0.018, 0.032)], segments=20,
                           center=(-0.010, 0.0, z0 + 0.072), mat=mats["silver_satin"]))
    objs.extend(_make_racquet("A290Racq", (0.048, -0.022, z0 + 0.122), (0.0, 0.72, -0.2), mats["gold"], scale=0.90))
    return objs


# =====================================================================
# 15. A300 — THE LEGAL LADY (Female Attorney + Classical Column + Scales of Justice!)
# =====================================================================
def build_a300_legal_lady(mats):
    objs, z0 = make_plinth("A300Base", w=0.20, d=0.14, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Classical fluted column on right (+X) supporting golden Scales of Justice!
    objs.append(make_lathe("A300Col", [(0.022, 0), (0.016, 0.012), (0.015, 0.165), (0.024, 0.178), (0.024, 0.186)],
                           segments=20, center=(0.056, 0.0, z0), mat=mats["silver_satin"]))
    # Golden Scales of Justice with crisp suspension cords hanging from beam ends to pans!
    objs.append(make_beveled_box("A300ScaleBar", (0.056, 0.004, 0.004), (0.072, -0.022, z0 + 0.132), bevel=0.0008, mat=mats["gold"]))
    for sx in (-0.024, 0.024):
        objs.append(make_lathe(f"A300Cord_{sx:.2f}", [(0.0012, 0), (0.0012, 0.032)], segments=8,
                               center=(0.072 + sx, -0.022, z0 + 0.100), mat=mats["gold"]))
        objs.append(make_lathe(f"A300Pan_{sx:.2f}", [(0.012, 0), (0.014, 0.005), (0.0, 0.003)], segments=16,
                               center=(0.072 + sx, -0.022, z0 + 0.098), mat=mats["gold"]))
    # Poised silver Legal Lady raising golden writ aloft + briefcase at her feet!
    objs.extend(make_sculpted_figure(
        "A300Lady", height=0.315, base_center=(-0.012, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, vest_style="lapel",
        left_arm_pts=[((-0.036, 0, 0.218), 0.012, 0.012), ((-0.072, -0.014, 0.258), 0.011, 0.011), ((-0.088, -0.016, 0.305), 0.010, 0.010)],
        right_arm_pts=[((0.036, 0, 0.218), 0.012, 0.012), ((0.062, -0.012, 0.186), 0.011, 0.011), ((0.066, -0.006, 0.188), 0.010, 0.010)],
    ))
    objs.append(make_beveled_box("A300Writ", (0.034, 0.005, 0.044), (-0.106, -0.016, z0 + 0.324),
                                 bevel=0.001, rot_euler=(0, -0.25, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("A300Case", (0.042, 0.016, 0.032), (-0.064, -0.018, z0 + 0.016), bevel=0.002, mat=mats["bronze_dark"]))
    return objs


# =====================================================================
# 16. A370 — HUNTER (Bearded Hunter + Rifle + Bird on Cap + Rooster at Feet!)
# =====================================================================
def build_a370_hunter(mats):
    objs, z0 = make_plinth("A370Base", w=0.135, d=0.115, h=0.022, mats=mats, stone_key="grey_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A370Hunter", height=0.155, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.018, 0, 0.106), 0.007, 0.007), ((-0.026, -0.018, 0.092), 0.006, 0.006), ((-0.008, -0.028, 0.096), 0.0055, 0.0055)],
        right_arm_pts=[((0.018, 0, 0.106), 0.007, 0.007), ((0.032, -0.018, 0.098), 0.006, 0.006), ((0.024, -0.028, 0.104), 0.0055, 0.0055)],
    ))
    # Long gleaming golden hunting rifle held across chest!
    objs.append(make_lathe("A370Rifle", [(0.0038, 0), (0.0042, 0.045), (0.0026, 0.125)], segments=12,
                           center=(-0.026, -0.028, z0 + 0.092), rot_euler=(0, 1.32, 0.15), mat=mats["gold"]))
    # Sculpted golden songbird perched atop his cap & proud golden rooster standing on plinth!
    objs.append(make_dove("A370CapBird", 0.026, (0.0, 0.0, z0 + 0.158), mats["gold"], raised_wings=True))
    objs.append(make_dove("A370PlinthBird", 0.032, (-0.048, -0.024, z0 + 0.014), mats["gold"], flip_x=True, raised_wings=False))
    return objs


# =====================================================================
# 17. A380 — THE LUCKY FISHERMAN (Green Marble + Giant Golden Fish + Faithful Dog!)
# =====================================================================
def build_a380_lucky_fisherman(mats):
    objs, z0 = make_plinth("A380Base", w=0.165, d=0.130, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A380Fish", height=0.185, base_center=(-0.024, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, vest_style="lapel",
        right_arm_pts=[((0.020, 0, 0.128), 0.008, 0.008), ((0.036, -0.018, 0.145), 0.007, 0.007), ((0.032, -0.024, 0.164), 0.0065, 0.0065)],
    ))
    bm_f = bmesh.new()
    add_ellipsoid(bm_f, (0.010, -0.024, z0 + 0.156), (0.014, 0.008, 0.028), (0, 0.15, 0))
    add_ellipsoid(bm_f, (0.006, -0.024, z0 + 0.186), (0.015, 0.005, 0.010))
    loft_tube(bm_f, [((-0.044, -0.016, z0 + 0.092), 0.002, 0.002), ((-0.072, -0.016, z0 + 0.185), 0.0014, 0.0014)], segs=8)
    objs.append(new_mesh_obj("A380BigFish", bm_f, mat=mats["gold"], smooth=True))
    # Loyal little seated bronze dog with snout, floppy ears, front paws & wagging tail looking up at fish!
    bm_d = bmesh.new()
    add_ellipsoid(bm_d, (0.046, -0.010, z0 + 0.024), (0.016, 0.013, 0.018), (0, -0.25, 0))
    add_ellipsoid(bm_d, (0.038, -0.012, z0 + 0.048), (0.011, 0.011, 0.012))
    add_ellipsoid(bm_d, (0.024, -0.012, z0 + 0.050), (0.010, 0.007, 0.006))  # snout pointing toward fish!
    for sy in (-0.011, 0.011):
        add_ellipsoid(bm_d, (0.040, -0.012 + sy, z0 + 0.045), (0.005, 0.004, 0.011))
        loft_tube(bm_d, [((0.034, -0.012 + sy * 0.7, z0 + 0.028), 0.0045, 0.0045),
                         ((0.028, -0.012 + sy * 0.7, z0 + 0.004), 0.0045, 0.0045)], segs=8)
    loft_tube(bm_d, [((0.058, -0.010, z0 + 0.018), 0.004, 0.004), ((0.070, -0.010, z0 + 0.036), 0.003, 0.003)], segs=8)
    objs.append(new_mesh_obj("A380Dog", bm_d, mat=mats["bronze_dark"], smooth=True))
    return objs


# =====================================================================
# 18. A400 — IN THE NET (Basketball Players Dunking into Golden Backboard Hoop!)
# =====================================================================
def build_a400_basketball(mats):
    objs, z0 = make_plinth("A400Base", w=0.17, d=0.14, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    # Standing silver defending player below + high-flying golden-jersey dunker soaring above him!
    objs.extend(make_sculpted_figure(
        "A400Def", height=0.220, base_center=(-0.012, 0.008, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="none",
    ))
    objs.extend(make_sculpted_figure(
        "A400Dunk", height=0.205, base_center=(0.016, -0.014, z0 + 0.145), mats=mats,
        coat_mat_key="gold", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="none",
        left_arm_pts=[((-0.022, 0, 0.142), 0.009, 0.009), ((-0.034, -0.012, 0.184), 0.008, 0.008), ((-0.026, -0.014, 0.218), 0.007, 0.007)],
    ))
    # Gleaming square golden basketball backboard frame + rim + golden basketball right in the net!
    objs.append(make_beveled_box("A400Board", (0.068, 0.006, 0.052), (-0.028, 0.004, z0 + 0.376), bevel=0.0015, mat=mats["gold"]))
    objs.append(make_beveled_box("A400BoardIn", (0.052, 0.007, 0.036), (-0.028, 0.004, z0 + 0.376), bevel=0.001, mat=mats["silver_satin"]))
    objs.append(make_lathe("A400Rim", [(0.015, 0), (0.018, 0), (0.018, 0.004), (0.015, 0.004)],
                           segments=18, center=(-0.024, -0.018, z0 + 0.354), mat=mats["gold"], cap_bottom=False, cap_top=False))
    bm_b = bmesh.new()
    add_ellipsoid(bm_b, (-0.018, -0.018, z0 + 0.362), (0.013, 0.013, 0.013))
    objs.append(new_mesh_obj("A400Ball", bm_b, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 19. A410 — FOOTBALL PLAYERS (Mid-Air Acrobatic Gold-Jersey Volley!)
# =====================================================================
def build_a410_football(mats):
    objs, z0 = make_plinth("A410Base", w=0.175, d=0.155, h=0.024, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    # Grounded dark-bronze defender lunging right + soaring gold-jersey striker volleying golden ball!
    objs.extend(make_sculpted_figure(
        "A410P1", height=0.220, base_center=(0.012, 0.012, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="none",
        torso_lean=(0.15, 0.25),
    ))
    objs.extend(make_sculpted_figure(
        "A410P2", height=0.215, base_center=(-0.020, -0.014, z0 + 0.095), mats=mats,
        coat_mat_key="gold", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="none",
        torso_lean=(0.10, -0.35),
    ))
    # Golden soccer ball right at the striker's kicking boot (contacting cleanly, zero floating gap!)
    bm_b = bmesh.new()
    add_ellipsoid(bm_b, (-0.054, -0.014, z0 + 0.118), (0.016, 0.016, 0.016))
    objs.append(new_mesh_obj("A410Ball", bm_b, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 20. A420 — CHESS PLAYERS (Deep-Thinking Player + Floating Chessboard & Pieces!)
# =====================================================================
def build_a420_chess_players(mats):
    objs, z0 = make_plinth("A420Base", w=0.16, d=0.16, h=0.026, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A420Player", height=0.345, base_center=(-0.010, 0.022, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="seated", vest_style="tie",
        left_arm_pts=[((-0.036, 0, 0.238), 0.013, 0.013), ((-0.048, -0.042, 0.188), 0.011, 0.011), ((-0.014, -0.046, 0.276), 0.010, 0.010)],
    ))
    # Floating metallic chessboard table + 8x8 engraved pattern + miniature silver & gold chess pieces!
    objs.append(make_beveled_box("A420Table", (0.165, 0.145, 0.009), (0.004, -0.022, z0 + 0.172), bevel=0.002, mat=mats["silver_satin"]))
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                objs.append(make_beveled_box(f"A420Sq_{r}_{c}", (0.032, 0.028, 0.002),
                                             (-0.048 + c * 0.032, -0.064 + r * 0.028, z0 + 0.177),
                                             bevel=0.0003, mat=mats["bronze_dark"]))
    # Miniature silver & gold chess pieces standing across the board!
    pieces = [(-0.045, -0.052, 0.024, "gold"), (-0.012, -0.042, 0.018, "silver"), (0.022, -0.056, 0.026, "gold"),
              (0.048, -0.026, 0.022, "silver"), (-0.024, -0.012, 0.020, "gold"), (0.018, -0.008, 0.028, "silver")]
    for idx, (px, py, ph, mk) in enumerate(pieces):
        objs.append(make_lathe(f"A420Pc_{idx}", [(0.006, 0), (0.003, ph * 0.65), (0.005, ph * 0.85), (0.0, ph)],
                               segments=12, center=(px, py, z0 + 0.177), mat=mats[mk]))
    return objs


# =====================================================================
# 21. A430 — HOCKEY PLAYER (Stepped White Ice-Marble + Gold-Jerseyed Skater & Stick!)
# =====================================================================
def build_a430_hockey_player(mats):
    objs, z0 = make_plinth("A430Base", w=0.145, d=0.155, h=0.032, mats=mats, stone_key="white_marble", stepped=True, sig_text=None)
    objs.extend(make_sculpted_figure(
        "A430Skater", height=0.235, base_center=(0.0, 0.0, z0 + 0.008), mats=mats,
        coat_mat_key="gold", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="none",
        torso_lean=(0.24, 0.12),
        left_arm_pts=[((-0.026, 0, 0.162), 0.010, 0.010), ((-0.048, -0.024, 0.124), 0.009, 0.009), ((-0.018, -0.044, 0.106), 0.008, 0.008)],
        right_arm_pts=[((0.026, 0, 0.162), 0.010, 0.010), ((0.044, -0.024, 0.128), 0.009, 0.009), ((0.018, -0.042, 0.118), 0.008, 0.008)],
    ))
    # Ice skate blades + ONE continuous bent dark-bronze hockey stick & blade + black puck on ice!
    for sx in (-0.018, 0.018):
        objs.append(make_beveled_box(f"A430Blade_{sx:.2f}", (0.004, 0.036, 0.008), (sx, -0.006, z0 + 0.004), bevel=0.0006, mat=mats["silver"]))
    bm_st = bmesh.new()
    loft_tube(bm_st, [
        ((-0.050, -0.036, z0 + 0.152), 0.0036, 0.0044),
        (( 0.016, -0.044, z0 + 0.092), 0.0036, 0.0044),
        (( 0.068, -0.050, z0 + 0.012), 0.0038, 0.0052),
        (( 0.108, -0.054, z0 + 0.012), 0.0036, 0.0070),
    ], segs=8, smooth_spline=False)
    objs.append(new_mesh_obj("A430HockeyStick", bm_st, mat=mats["bronze_dark"], smooth=False))
    objs.append(make_lathe("A430Puck", [(0.009, 0), (0.009, 0.005), (0.0, 0.005)], segments=16,
                           center=(0.088, -0.068, z0), mat=mats["cavity_dark"]))
    return objs


# =====================================================================
# 22. B490 — PORTRAIT OF AN EXECUTIVE (FL) (Suited Executive on Phone + Gold Laptop & Globe!)
# =====================================================================
def build_b490_portrait_executive(mats):
    objs, z0 = make_plinth("B490Base", w=0.24, d=0.21, h=0.030, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B490Exec", height=0.355, base_center=(0.024, 0.026, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver_satin", hat_style="none", beard=False, pose="seated", vest_style="tie",
        left_arm_pts=[((-0.042, 0, 0.246), 0.015, 0.015), ((-0.058, -0.044, 0.194), 0.013, 0.013), ((-0.032, -0.074, 0.186), 0.012, 0.012)],
        right_arm_pts=[((0.042, 0, 0.246), 0.015, 0.015), ((0.068, -0.022, 0.244), 0.013, 0.013), ((0.044, -0.024, 0.296), 0.012, 0.012)],
    ))
    # Floating executive desk with open gleaming golden laptop, desktop globe & briefcase on plinth!
    objs.append(make_beveled_box("B490Desk", (0.210, 0.120, 0.010), (-0.014, -0.026, z0 + 0.172), bevel=0.002, mat=mats["silver_satin"]))
    objs.append(make_beveled_box("B490LapB", (0.066, 0.050, 0.005), (0.004, -0.036, z0 + 0.180), bevel=0.001, mat=mats["gold"]))
    objs.append(make_beveled_box("B490LapS", (0.066, 0.005, 0.048), (0.004, -0.058, z0 + 0.204),
                                 bevel=0.001, rot_euler=(0.25, 0, 0), mat=mats["gold"]))
    objs.extend(_make_mini_globe("B490Globe", (-0.088, -0.034, z0 + 0.222), 0.024, mats))
    objs.append(make_beveled_box("B490Phone", (0.012, 0.010, 0.036), (0.064, -0.006, z0 + 0.304),
                                 bevel=0.002, rot_euler=(0.2, 0.25, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("B490Brief", (0.052, 0.018, 0.040), (0.088, -0.028, z0 + 0.020), bevel=0.002, mat=mats["bronze_rich"]))
    return objs


# =====================================================================
# 23. B600 — MAN OF DECISION (Stepped Green Marble + Tall Suited Executive + Side Globe!)
# =====================================================================
def build_b600_man_of_decision(mats):
    objs, z0 = make_plinth("B600Base", w=0.28, d=0.22, h=0.034, mats=mats, stone_key="green_marble", stepped=True, sig_text=None)
    objs.extend(make_sculpted_figure(
        "B600Exec", height=0.455, base_center=(0.014, 0.0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver_satin", hat_style="none", beard=False, pose="standing", vest_style="tie",
        left_arm_pts=[((-0.052, 0, 0.318), 0.018, 0.018), ((-0.084, -0.018, 0.244), 0.016, 0.016), ((-0.088, -0.024, 0.205), 0.014, 0.014)],
        right_arm_pts=[((0.052, 0, 0.318), 0.018, 0.018), ((0.092, -0.022, 0.296), 0.016, 0.016), ((0.096, -0.034, 0.354), 0.014, 0.014)],
    ))
    # Floating side table resting under his left hand crowned with a gleaming silver & gold globe!
    objs.append(make_beveled_box("B600SideShelf", (0.115, 0.085, 0.010), (-0.118, -0.014, z0 + 0.196), bevel=0.002, mat=mats["silver_satin"]))
    objs.extend(_make_mini_globe("B600Globe", (-0.128, -0.014, z0 + 0.256), 0.030, mats))
    return objs


SPECS = {
    "A040": {"dims": {"height": 28.0, "width": 23.0, "length": 23.0}, "fn": build_a040_balancing_act},
    "A050": {"dims": {"height": 24.0, "width": 21.0, "length": 11.0}, "fn": build_a050_lady_on_move},
    "A120": {"dims": {"height": 37.0, "width": 22.0, "length": 15.0}, "fn": build_a120_learned_friend},
    "A130": {"dims": {"height": 33.0, "width": 24.0, "length": 12.0}, "fn": build_a130_doctor},
    "A160": {"dims": {"height": 38.0, "width": 22.0, "length": 17.0}, "fn": build_a160_poker_player},
    "A200": {"dims": {"height": 26.0, "width": 23.0, "length": 27.0}, "fn": build_a200_dental_practice},
    "A210": {"dims": {"height": 33.0, "width": 24.0, "length": 12.0}, "fn": build_a210_pharmacist},
    "A240": {"dims": {"height": 23.0, "width": 13.0, "length": 10.5}, "fn": build_a240_golfer},
    "A250": {"dims": {"height": 25.5, "width": 14.0, "length": 14.0}, "fn": build_a250_tennis_male},
    "A255": {"dims": {"height": 27.0, "width": 13.0, "length": 12.0}, "fn": build_a255_fisherman},
    "A260": {"dims": {"height": 27.0, "width": 13.0, "length": 12.0}, "fn": build_a260_le_chef},
    "A270": {"dims": {"height": 31.0, "width": 24.0, "length": 16.0}, "fn": build_a270_executive_power},
    "A280": {"dims": {"height": 24.0, "width": 17.0, "length": 20.0}, "fn": build_a280_skier},
    "A290": {"dims": {"height": 21.0, "width": 20.0, "length": 9.0},  "fn": build_a290_winning_stroke},
    "A300": {"dims": {"height": 38.0, "width": 22.0, "length": 16.0}, "fn": build_a300_legal_lady},
    "A370": {"dims": {"height": 18.0, "width": 14.0, "length": 12.0}, "fn": build_a370_hunter},
    "A380": {"dims": {"height": 22.0, "width": 18.0, "length": 14.0}, "fn": build_a380_lucky_fisherman},
    "A400": {"dims": {"height": 42.0, "width": 21.0, "length": 17.0}, "fn": build_a400_basketball},
    "A410": {"dims": {"height": 33.0, "width": 19.0, "length": 20.0}, "fn": build_a410_football},
    "A420": {"dims": {"height": 40.0, "width": 18.0, "length": 23.0}, "fn": build_a420_chess_players},
    "A430": {"dims": {"height": 28.0, "width": 13.0, "length": 17.0}, "fn": build_a430_hockey_player},
    "B490": {"dims": {"height": 42.0, "width": 29.0, "length": 24.0}, "fn": build_b490_portrait_executive},
    "B600": {"dims": {"height": 51.0, "width": 38.0, "length": 23.0}, "fn": build_b600_man_of_decision},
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
    join_objects(objs, name=f"Prof_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=34.0, alt_elev_deg=17.0,
        samples=24, res=416, dist_mult=2.38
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
