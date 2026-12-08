"""
Bespoke Blender model builders for ALL 5 unique SKUs in Room 7: SPECIAL PROJECTS (7 catalog pieces).

Modeled directly from frank-meisler.com photography:
  B100   : LARGE FIDDLER (BRONZE) — tall veined beige marble pedestal, dark patinated bronze fiddler perched
           high on a roof chimney/post playing his curved figure-8 violin with a proud bronze rooster beneath!
  B250   : БОЛЬШОЙ НОЕВ КОВЧЕГ (Large Noah's Ark) — monumental deep-hulled silver & gold Phoenician Ark with
           twin ornate filigree arched doors, peeking interior animals, warm ribbed gold dome crown, dove prow on
           right, Noah & dog on stern, elephant/ram/dove porthole animals!
  B495-2 : PORTRAIT OF AN EXECUTIVE LADY (Copy) [NO PHOTO in catalog — crafted in Frank Meisler's signature
           Portrait-of-an-Executive style: black granite base, walnut executive desk with gold desk lamp, laptop
           & files, seated silver executive lady with dark bronze bob hair & gold blazer lapels!]
  SP-KS  : KAZAKHSTAN SPHERE — hexagonal black granite & stepped silver base, cylindrical pedestal column with
           gold ring, monumental revolving silver & gold Kazakhstan City Sphere (encrusted steppe/mountain relief
           lower bowl + Astana/Almaty skyline upper hemisphere) crowned by a rearing Equestrian Warrior on golden
           Baiterek column!
  Z      : DEDICATION PLAQUE [NO PHOTO in catalog — authentic beveled gleaming 24k gold engraved Frank Meisler
           museum dedication plaque!]
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import (
    get_material_palette,
    make_signature_plaque_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_hex_prism,
    make_lathe,
    make_dome,
    make_extruded_poly,
    make_textured_quad,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_filigree_metal_material,
    make_plinth,
    make_sculpted_figure,
    make_string_instrument,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/special"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/special"
GLB_BASE = "/workspace/models/special"


# =====================================================================
# 1. B100 — LARGE FIDDLER (BRONZE) (Matches B100/00.jpg!)
# =====================================================================
def build_b100_large_fiddler(mats):
    objs = []
    # Square veined cream-beige Jerusalem marble pedestal block (exact B100/00.jpg!)
    objs_p, z0 = make_plinth("B100Marble", w=0.20, d=0.20, h=0.088, mats=mats,
                             stone_key="beige_marble", feet=False, stepped=False, sig_text=None)
    objs.extend(objs_p)

    # Dark patinated museum bronze palette (matches rich dark patina of B100/00.jpg!)
    brz_dk = mats["bronze_dark"]
    brz_rc = mats["bronze_rich"]
    brz_hi = mats["bronze_highlight"]

    # Slanted roof-beam timber resting on marble + tall vertical chimney/post!
    objs.append(make_beveled_box("B100RoofBeam", (0.165, 0.068, 0.030), (0.014, 0, z0 + 0.018),
                                 bevel=0.005, rot_euler=(0, -0.09, 0.06), mat=brz_dk))
    objs.append(make_lathe("B100Post", [(0.020, 0), (0.017, 0.250), (0.042, 0.262), (0.042, 0.276)],
                           segments=18, center=(0.0, 0.010, z0 + 0.028), mat=brz_dk, smooth=True))

    # Proud Sculpted Bronze Rooster perched on the roof beam facing left (exact B100/00.jpg!)
    bm_r = bmesh.new()
    # Plump feathered breast & body
    add_ellipsoid(bm_r, (-0.014, -0.032, z0 + 0.104), (0.030, 0.017, 0.024), (0, 0.30, 0))
    # Proud upright neck & head
    loft_tube(bm_r, [
        ((-0.024, -0.032, z0 + 0.114), 0.015, 0.014),
        ((-0.034, -0.032, z0 + 0.146), 0.012, 0.011),
        ((-0.038, -0.032, z0 + 0.162), 0.011, 0.010),
    ], segs=10)
    # Beak & serrated rooster comb!
    add_ellipsoid(bm_r, (-0.052, -0.032, z0 + 0.160), (0.012, 0.004, 0.0045), (0, -0.15, 0))
    for k, (cx, cz) in enumerate([(-0.042, 0.174), (-0.035, 0.177), (-0.028, 0.174)]):
        add_ellipsoid(bm_r, (cx, -0.032, z0 + cz), (0.0055, 0.0035, 0.0075))
    # Fanned arched rooster tail feathers!
    for idx, (tz, tx, ang) in enumerate([(0.132, 0.036, -0.45), (0.145, 0.032, -0.75), (0.118, 0.038, -0.18)]):
        loft_tube(bm_r, [
            ((0.008, -0.032, z0 + 0.110), 0.010, 0.006),
            ((tx * 0.7, -0.032, z0 + tz), 0.008, 0.0045),
            ((tx + 0.012, -0.032, z0 + tz - 0.018), 0.003, 0.003),
        ], segs=8)
    # Two slender standing legs onto roof beam
    for lx in (-0.020, -0.006):
        loft_tube(bm_r, [((lx, -0.032, z0 + 0.085), 0.0042, 0.0042), ((lx, -0.032, z0 + 0.032), 0.0035, 0.0035)], segs=8)
    objs.append(new_mesh_obj("B100Rooster", bm_r, mat=brz_rc, smooth=True))

    # Expressive Sculpted Seated Dark Bronze Fiddler perched atop the chimney post!
    # Head tilted affectionately toward his violin, torso gently leaning forward/right (exact B100/00.jpg!)
    objs.extend(make_sculpted_figure(
        "B100Fiddler", height=0.395, base_center=(0.010, 0.012, z0 + 0.232), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="bronze_rich", face_mat_key="bronze_rich",
        hat_mat_key="bronze_dark", hat_style="cap", beard=True, pose="seated",
        vest_style="lapel", rot_z=-0.16,
        head_tilt=(0.14, 0.34, -0.18), torso_lean=(0.12, 0.10),
        left_arm_pts=[
            ((-0.052, 0.0, 0.272), 0.020, 0.020),
            ((-0.095, -0.055, 0.228), 0.017, 0.017),
            ((-0.038, -0.102, 0.224), 0.014, 0.014),
        ],
        right_arm_pts=[
            ((0.052, 0.0, 0.272), 0.020, 0.020),
            ((0.088, -0.058, 0.225), 0.017, 0.017),
            ((0.092, -0.108, 0.200), 0.014, 0.014),
        ]
    ))

    # Smooth curved figure-8 Bronze Violin tucked under his right chin angled downward + slender Bow!
    objs.extend(make_string_instrument(
        "B100Violin", body_len=0.115,
        center=(0.068, -0.068, z0 + 0.488),
        rot_euler=(0.38, 2.38, -0.25),
        body_mat=brz_rc, dark_mat=brz_dk, is_cello=False
    ))
    # Slender violin bow angled naturally from his left hand across the strings!
    objs.append(make_beveled_box("B100Bow", (0.210, 0.005, 0.005), (0.026, -0.096, z0 + 0.478),
                                 bevel=0.001, rot_euler=(0.0, 0.42, -0.18), mat=brz_hi))
    return objs


# =====================================================================
# 2. B250 — БОЛЬШОЙ НОЕВ КОВЧЕГ (Large Deep-Hulled Noah's Ark with Double Doors!)
# =====================================================================
def build_b250_large_ark(mats):
    objs = []
    # Deep rounded U-keeled silver Phoenician Ark resting directly on rounded hull (exact B250/00.jpg!)
    hull_pts = [
        (-0.072, 0.000), (0.072, 0.000), (0.118, 0.018), (0.155, 0.062),
        (0.198, 0.145), (0.172, 0.162), (0.125, 0.132), (-0.125, 0.132),
        (-0.180, 0.205), (-0.218, 0.202), (-0.175, 0.092), (-0.125, 0.022),
    ]
    objs.append(make_extruded_poly("B250Hull", hull_pts, 0.116, plane="XZ", bevel=0.008, mat=mats["silver_satin"], smooth=True))

    # Fine carved horizontal plank ribs across lower silver hull + vertical center hinge groove!
    for k in range(6):
        zr = 0.014 + k * 0.019
        w_row = 0.16 + k * 0.032
        objs.append(make_beveled_box(f"B250Plank_{k}", (w_row, 0.121, 0.0045), (0, 0, zr), bevel=0.001, mat=mats["silver"]))
    # Subtle golden anchor / fish medallion on lower right hull (exact B250/00.jpg!)
    objs.append(make_beveled_box("B250CenterSeam", (0.003, 0.126, 0.315), (0, 0, 0.165), bevel=0.0006, mat=mats["cavity_dark"]))
    add_ell_bm = bmesh.new()
    add_ellipsoid(add_ell_bm, (0.052, -0.062, 0.022), (0.020, 0.006, 0.009), (0, 0.15, 0))
    objs.append(new_mesh_obj("B250HullFish", add_ell_bm, mat=mats["gold_antique"], smooth=True))

    # Iconic Sculpted Silver & Gold Dove Prow on the right (+X)!
    bm_p = bmesh.new()
    loft_tube(bm_p, [
        ((0.128, 0, 0.112), 0.032, 0.036),
        ((0.185, 0, 0.152), 0.028, 0.032),
        ((0.208, 0, 0.202), 0.022, 0.025),
        ((0.222, 0, 0.216), 0.017, 0.020),
    ], segs=16)
    add_ellipsoid(bm_p, (0.236, 0, 0.214), (0.022, 0.013, 0.012), (0, 0.22, 0))
    objs.append(new_mesh_obj("B250DoveProw", bm_p, mat=mats["silver"], smooth=True))
    # Golden collar band & folded wing relief on dove prow
    bm_pw = bmesh.new()
    add_ellipsoid(bm_pw, (0.195, -0.026, 0.158), (0.032, 0.010, 0.022), (0, 0.55, 0))
    add_ellipsoid(bm_pw, (0.195,  0.026, 0.158), (0.032, 0.010, 0.022), (0, 0.55, 0))
    objs.append(new_mesh_obj("B250DoveWingG", bm_pw, mat=mats["gold"], smooth=True))

    # Golden arched animal gallery rail along deck + sculpted recognizable animals peeking out!
    objs.append(make_beveled_box("B250GoldBand", (0.258, 0.122, 0.028), (0, 0, 0.130), bevel=0.003, mat=mats["gold_antique"]))
    for i, px in enumerate([-0.088, -0.034, 0.034, 0.088]):
        objs.append(make_beveled_box(f"B250Port_{i}", (0.036, 0.016, 0.028), (px, -0.056, 0.118), bevel=0.003, mat=mats["cavity_dark"]))
    # Elephant head with trunk & ears at center-left (-0.034)
    bm_el = bmesh.new()
    add_ellipsoid(bm_el, (-0.034, -0.066, 0.118), (0.016, 0.018, 0.017))
    for ex in (-1, 1):
        add_ellipsoid(bm_el, (-0.034 + ex * 0.020, -0.062, 0.120), (0.012, 0.007, 0.016))
    loft_tube(bm_el, [((-0.034, -0.076, 0.112), 0.007, 0.007), ((-0.034, -0.080, 0.088), 0.0055, 0.0055),
                      ((-0.038, -0.078, 0.070), 0.004, 0.004)], segs=8)
    # Two little doves/swans at center-right (+0.034), ram with horns at +0.088, bear/hippo at -0.088!
    for dx in (-0.008, 0.008):
        add_ellipsoid(bm_el, (0.034 + dx, -0.066, 0.112), (0.008, 0.012, 0.012))
    add_ellipsoid(bm_el, (0.088, -0.065, 0.118), (0.014, 0.016, 0.014))
    for hx in (-1, 1):
        add_ellipsoid(bm_el, (0.088 + hx * 0.014, -0.062, 0.126), (0.009, 0.006, 0.009), (0, hx * 0.5, 0))
    add_ellipsoid(bm_el, (-0.088, -0.064, 0.118), (0.014, 0.015, 0.014))
    objs.append(new_mesh_obj("B250GalleryAnimals", bm_el, mat=mats["silver"], smooth=True))

    # Noah + Little Dog perched together on the curved stern deck (-X)!
    objs.extend(make_sculpted_figure("B250Noah", 0.095, (-0.175, 0, 0.200), mats,
                                     coat_mat_key="bronze_rich", accent_mat_key="gold", face_mat_key="silver_satin",
                                     hat_style="kippah", beard=True, robe=True, vest_style="none"))
    bm_dog = bmesh.new()
    add_ellipsoid(bm_dog, (-0.218, 0, 0.218), (0.018, 0.010, 0.011))
    add_ellipsoid(bm_dog, (-0.232, 0, 0.228), (0.010, 0.009, 0.010))
    objs.append(new_mesh_obj("B250SternDog", bm_dog, mat=mats["silver"], smooth=True))

    # Monumental Twin-Arched Silver & Gold Upper Sanctuary House with Ornate Filigree Panels & Warm Gold Ribbed Dome!
    z_deck = 0.144
    objs.append(make_beveled_box("B250House", (0.214, 0.106, 0.194), (0, 0, z_deck + 0.097), bevel=0.004, mat=mats["silver"]))
    # Corner silver parapet turrets flanking the dome!
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"B250Turret_{sx}", (0.014, 0.098, 0.022), (sx * 0.100, 0, z_deck + 0.204),
                                     bevel=0.002, mat=mats["silver"]))

    # Ornate silver arabesque filigree recessed arch medallions + sculpted golden frames + miniature arched doorways!
    fil_s = make_filigree_metal_material("FM_B250FiligreeS", base_rgb=(215, 212, 206), dark_rgb=(64, 60, 56), pattern="arabesque")
    for side in (-1, 1):
        ax = side * 0.050
        # Recessed ornate arched upper lunette filled with fine cast-silver filigree (NOT white eyeballs!)
        objs.append(make_lathe(f"B250ArchRing_{side}", [(0.032, 0), (0.041, 0), (0.041, 0.009), (0.032, 0.009), (0.032, 0)],
                               segments=26, center=(ax, -0.054, z_deck + 0.140), rot_euler=(math.pi / 2, 0, 0),
                               mat=mats["gold_antique"], cap_bottom=False, cap_top=False))
        objs.append(make_lathe(f"B250ArchFiligree_{side}", [(0.0, 0), (0.033, 0), (0.033, 0.007), (0.0, 0.007)],
                               segments=26, center=(ax, -0.053, z_deck + 0.140), rot_euler=(math.pi / 2, 0, 0),
                               mat=fil_s))
        # Twin golden Ionic pilaster columns & lintel framing the recessed portal doorway below!
        objs.append(make_beveled_box(f"B250Lintel_{side}", (0.072, 0.014, 0.012), (ax, -0.054, z_deck + 0.098),
                                     bevel=0.002, mat=mats["gold_antique"]))
        for cx in (-0.028, 0.028):
            objs.append(make_beveled_box(f"B250Col_{side}_{cx:.2f}", (0.011, 0.012, 0.088), (ax + cx, -0.054, z_deck + 0.052),
                                         bevel=0.0018, mat=mats["silver_satin"]))
        # Compact dark recessed doorway portal + sculpted miniature animal/figure peeking inside!
        objs.append(make_beveled_box(f"B250DoorCav_{side}", (0.038, 0.012, 0.080), (ax, -0.050, z_deck + 0.050),
                                     bevel=0.001, mat=mats["cavity_dark"]))
        bm_in = bmesh.new()
        add_ellipsoid(bm_in, (ax, -0.052, z_deck + 0.032), (0.014, 0.012, 0.022))
        add_ellipsoid(bm_in, (ax, -0.054, z_deck + 0.062), (0.011, 0.011, 0.012))
        objs.append(new_mesh_obj(f"B250DoorFig_{side}", bm_in, mat=mats["gold"] if side == -1 else mats["silver"], smooth=True))

    # Warm Ribbed Antique GOLD Dome + Silver Arched Front Gable + Golden Lantern Cupola Finial (exact B250/00.jpg!)
    fil_g = make_filigree_metal_material("FM_B250GoldDome", base_rgb=(220, 178, 86), dark_rgb=(78, 54, 22),
                                         metallic=0.92, roughness=0.28, pattern="ribs")
    objs.append(make_dome("B250Dome", 0.092, 0.78, center=(0, 0, z_deck + 0.192), mat=fil_g, finial=False))
    # Sculpted silver front gable hood resting on the dome front + golden lantern pavilion finial!
    objs.append(make_lathe("B250FrontGable", [(0.0, 0), (0.044, 0), (0.044, 0.016), (0.0, 0.016)],
                           segments=24, center=(0, -0.046, z_deck + 0.212), rot_euler=(math.pi / 2, 0, 0), mat=mats["silver"]))
    objs.append(make_beveled_box("B250LanternBase", (0.034, 0.034, 0.022), (0, 0, z_deck + 0.268), bevel=0.002, mat=mats["silver"]))
    objs.append(make_lathe("B250LanternRoof", [(0.024, 0), (0.014, 0.014), (0.004, 0.032), (0.0, 0.038)],
                           segments=16, center=(0, 0, z_deck + 0.278), mat=mats["gold"]))
    return objs


# =====================================================================
# 3. B495-2 — PORTRAIT OF AN EXECUTIVE LADY (NO PHOTO — Meisler Executive Desk Style!)
# =====================================================================
def build_b495_executive_lady(mats):
    objs = []
    objs_p, z0 = make_plinth("ExecBase", w=0.28, d=0.22, h=0.034, mats=mats,
                             stone_key="black_granite", feet=False, stepped=False, sig_text="Frank Meisler")
    objs.extend(objs_p)

    # Executive polished walnut/bronze desk with recessed front panel, brass trim, gold lamp, laptop & folders!
    objs.append(make_beveled_box("ExecDeskBody", (0.215, 0.095, 0.105), (0, -0.032, z0 + 0.052), bevel=0.003, mat=mats["bronze_rich"]))
    objs.append(make_beveled_box("ExecDeskPanel", (0.185, 0.008, 0.078), (0, -0.078, z0 + 0.052), bevel=0.002, mat=mats["bronze_dark"]))
    objs.append(make_beveled_box("ExecDeskTop", (0.232, 0.108, 0.012), (0, -0.032, z0 + 0.108), bevel=0.002, mat=mats["walnut_wood"]))
    z_desk = z0 + 0.114
    # Open silver & gold laptop + stack of golden folders + banker's desk lamp!
    objs.append(make_beveled_box("ExecLapBase", (0.058, 0.044, 0.004), (-0.012, -0.028, z_desk + 0.002), bevel=0.0008, mat=mats["silver"]))
    objs.append(make_beveled_box("ExecLapScreen", (0.058, 0.004, 0.042), (-0.012, -0.008, z_desk + 0.022),
                                 bevel=0.0008, rot_euler=(-0.22, 0, 0), mat=mats["silver"]))
    objs.append(make_beveled_box("ExecFiles", (0.046, 0.052, 0.014), (0.072, -0.034, z_desk + 0.007), bevel=0.001, mat=mats["gold_antique"]))
    objs.append(make_lathe("ExecLamp", [(0.018, 0), (0.006, 0.008), (0.005, 0.064), (0.024, 0.074), (0.016, 0.090), (0.0, 0.092)],
                           segments=18, center=(-0.084, -0.040, z_desk), mat=mats["gold_polished"]))
    # Tall executive swivel chair backrest behind her
    objs.append(make_beveled_box("ExecChairBack", (0.098, 0.018, 0.168), (0, 0.066, z0 + 0.136), bevel=0.005, mat=mats["bronze_dark"]))

    # Sculpted Poised Silver Executive Lady with sleek dark-bronze bob hair & tailored gold lapels!
    objs.extend(make_sculpted_figure(
        "ExecLady", height=0.295, base_center=(0.0, 0.034, z0 + 0.012), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, pose="seated",
        vest_style="lapel",
        left_arm_pts=[
            ((-0.036, 0.0, 0.204), 0.012, 0.012),
            ((-0.050, -0.030, 0.148), 0.010, 0.010),
            ((-0.030, -0.062, 0.125), 0.009, 0.009),
        ],
        right_arm_pts=[
            ((0.036, 0.0, 0.204), 0.012, 0.012),
            ((0.054, -0.026, 0.150), 0.010, 0.010),
            ((0.034, -0.060, 0.125), 0.009, 0.009),
        ]
    ))
    return objs


# =====================================================================
# 4. SP-KS — KAZAKHSTAN SPHERE (Hexagonal Base + City Sphere + Equestrian Warrior Apex!)
# =====================================================================
def build_spks_kazakhstan_sphere(mats):
    objs = []
    # Stepped hexagonal black granite & ornate silver plinth on brass feet (exact SP-KS/00.jpg!)
    fh = 0.010
    for i in range(6):
        a = (i / 6.0) * math.tau + math.pi / 6.0
        objs.append(make_lathe(f"KSFt_{i}", [(0.006, 0), (0.009, 0.003), (0.009, 0.007), (0.006, fh)],
                               segments=14, center=(math.cos(a) * 0.088, math.sin(a) * 0.088, 0.0), mat=mats["gold_antique"]))
    objs.append(make_hex_prism("KSGranite", radius=0.105, height=0.024, z_bottom=fh, bevel=0.0018, rot_z=math.pi / 6.0, mat=mats["black_granite"]))
    objs.append(make_hex_prism("KSSilverTier1", radius=0.086, height=0.022, z_bottom=fh + 0.024, bevel=0.0016, rot_z=math.pi / 6.0, mat=mats["silver_satin"]))
    objs.append(make_hex_prism("KSSilverTier2", radius=0.064, height=0.016, z_bottom=fh + 0.046, bevel=0.0014, rot_z=math.pi / 6.0, mat=mats["silver"]))
    plq = make_signature_plaque_material("FM_KSSig", text="KAZAKHSTAN", bg_mode="gold_plaque")
    objs.append(make_textured_quad("KSPlaque", 0.082, 0.016, center=(0, -0.092, fh + 0.012), mat=plq, thickness=0.002))

    # Tall cylindrical silver pedestal column with golden inscription band ('АСТАНА')!
    z_col = fh + 0.062
    objs.append(make_lathe("KSCol", [(0.026, 0), (0.026, 0.072)], segments=28, center=(0, 0, z_col), mat=mats["silver_satin"], smooth=True))
    objs.append(make_lathe("KSColGold", [(0.0265, 0), (0.0285, 0.003), (0.0285, 0.014), (0.0265, 0.017)],
                           segments=28, center=(0, 0, z_col + 0.040), mat=mats["gold_antique"], smooth=True))

    join_objects(objs, name="SPKS_StaticStand")

    # Revolving KAZAKHSTAN CITY SPHERE + Equestrian Warrior Statue rearing on golden column at apex!
    R = 0.118
    cz = z_col + 0.070 + R
    sph = []
    # Richly sculpted hammered-silver mountain terrace & steppe relief lower hemisphere (matches SP-KS/00.jpg!)
    steppe_mat = make_filigree_metal_material("FM_KSMtnSilver", base_rgb=(198, 196, 192), dark_rgb=(74, 70, 66),
                                              metallic=0.92, roughness=0.34, pattern="stone")
    bm_low = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_low, u_segments=48, v_segments=28, radius=R * 0.94)
    for v in res["verts"]:
        if v.co.z > 0.005:
            v.co.z = 0.005
        else:
            ang = math.atan2(v.co.y, v.co.x)
            # Crisp terraced Kazakh mountain folds & valleys across the lower silver globe!
            rip = (
                1.0
                + 0.055 * math.sin(ang * 8.0 + v.co.z * 28.0) * math.cos(v.co.z * 32.0)
                + 0.032 * math.cos(ang * 15.0 - v.co.z * 54.0)
            )
            v.co.x *= rip
            v.co.y *= rip
    sph.append(new_mesh_obj("KSLowerSteppe", bm_low, mat=steppe_mat, smooth=True))

    # Mini sculpted silver & antique-gold steppe pavilions / yurts / mountain cliffs emerging around the lower bowl!
    bm_ls, bm_ld, bm_lg = bmesh.new(), bmesh.new(), bmesh.new()
    for lat_deg, n_m, sz in [(-18, 14, 0.022), (-40, 10, 0.018)]:
        lat = math.radians(lat_deg)
        rr = R * 0.93 * math.cos(lat)
        zz = R * 0.93 * math.sin(lat)
        for i in range(n_m):
            ang = (i / n_m) * math.tau + lat * 2.2
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, zz))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(lat * 0.55, 4, "X")
            make_arch_building_bm(bm_ls, bm_ld, bm_lg, width=sz, height=sz * 0.85, depth=sz * 0.65,
                                  mat_offset_matrix=m_off, n_arches=1, roof_style="dome" if (i % 2 == 0) else "flat")
    sph.append(new_mesh_obj("KSLowerArchS", bm_ls, mat=mats["silver"], smooth=False))
    sph.append(new_mesh_obj("KSLowerArchD", bm_ld, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj("KSLowerArchG", bm_lg, mat=mats["gold_antique"], smooth=True))

    # Dense 3-tier silver & gold Kazakhstan Cityscape (Khan Shatyr tent, Ak Orda dome, mosques, spires!)
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    for ring_z, n_b, r_f, bh_base in [(0.002, 18, 0.90, 0.048), (0.044, 14, 0.67, 0.052), (0.078, 8, 0.40, 0.042)]:
        rr = R * r_f
        for i in range(n_b):
            ang = (i / n_b) * math.tau + ring_z * 9.0
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, ring_z))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
            bh = bh_base * (0.72 + 0.55 * ((i * 5 + int(ring_z * 100)) % 4) / 3.0)
            bw = 0.026 if (i % 3 == 0) else 0.032
            make_arch_building_bm(bm_s, bm_d, bm_g, width=bw, height=bh, depth=0.022,
                                  mat_offset_matrix=m_off, n_arches=2, roof_style="dome" if (i % 2 == 0) else "flat")
            if i % 3 == 1:
                # Golden skyscraper / minaret accent spire!
                add_ellipsoid(bm_g, pos + Vector((0, 0, bh + 0.012)), (0.005, 0.005, 0.018))
    sph.append(new_mesh_obj("KSCityS", bm_s, mat=mats["silver"], smooth=False))
    sph.append(new_mesh_obj("KSCityD", bm_d, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj("KSCityG", bm_g, mat=mats["gold_antique"], smooth=True))

    # Golden Baiterek pedestal pillar rising from top center of city + Iconic Silver Equestrian Warrior Statue!
    sph.append(make_lathe("KSBaiterek", [(0.012, 0), (0.009, 0.056), (0.018, 0.068), (0.010, 0.074)],
                          segments=18, center=(0, 0, R * 0.80), mat=mats["gold"]))
    z_eq = R * 0.80 + 0.072
    bm_eq = bmesh.new()
    loft_tube(bm_eq, [((-0.026, 0, z_eq + 0.022), 0.011, 0.010), ((0.022, 0, z_eq + 0.026), 0.012, 0.010)], segs=12)
    loft_tube(bm_eq, [((0.020, 0, z_eq + 0.028), 0.009, 0.008), ((0.034, 0, z_eq + 0.052), 0.007, 0.007),
                      ((0.044, 0, z_eq + 0.048), 0.005, 0.005)], segs=10)
    for lx, lz0, lx1 in [(-0.022, 0.020, -0.030), (-0.016, 0.020, -0.012), (0.018, 0.024, 0.032), (0.014, 0.024, 0.018)]:
        loft_tube(bm_eq, [((lx, 0, z_eq + lz0), 0.0045, 0.0045), ((lx1, 0, z_eq - 0.004), 0.0032, 0.0032)], segs=8)
    sph.append(new_mesh_obj("KSHorseApex", bm_eq, mat=mats["silver"], smooth=True))
    sph.extend(make_sculpted_figure(
        "KSWarrior", height=0.066, base_center=(-0.002, 0, z_eq + 0.022), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", hat_style="crown", pose="seated", vest_style="none",
        right_arm_pts=[((0.010, 0, 0.046), 0.004, 0.004), ((0.022, 0, 0.066), 0.0035, 0.0035)]
    ))

    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, cz))
    return [globe]


# =====================================================================
# 5. Z — DEDICATION PLAQUE (NO PHOTO — Authentic Beveled 24k Gold Museum Plaque!)
# =====================================================================
def build_z_dedication_plaque(mats):
    objs = []
    plq_m = make_signature_plaque_material("FM_DedicationZ", text="Frank Meisler", bg_mode="gold_plaque")
    objs.append(make_beveled_box("ZPlaqueBody", (0.080, 0.006, 0.040), (0, 0, 0.020), bevel=0.0014, mat=mats["gold"]))
    objs.append(make_textured_quad("ZPlaqueFront", 0.074, 0.034, center=(0, -0.0034, 0.020), mat=plq_m, thickness=0.0012))
    return objs


SPECS = {
    "B100":   {"dims": {"height": 68.0, "width": 30.0, "length": 26.0}, "fn": build_b100_large_fiddler},
    "B250":   {"dims": {"height": 45.0, "width": 50.0, "length": 14.0}, "fn": build_b250_large_ark},
    "B495-2": {"dims": {"height": 40.0, "width": 28.0, "length": 23.0}, "fn": build_b495_executive_lady},
    "SP-KS":  {"dims": {"height": 42.0, "width": 32.0, "length": 32.0}, "fn": build_spks_kazakhstan_sphere, "revolve": "RevolveGlobe"},
    "Z":      {"dims": {"height": 4.0,  "width": 8.0,  "length": 0.8},  "fn": build_z_dedication_plaque},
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
    objs = spec["fn"](mats)
    if not rev:
        join_objects(objs, name=f"Special_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=448, dist_mult=2.40
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True, revolve_obj_name=rev
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
