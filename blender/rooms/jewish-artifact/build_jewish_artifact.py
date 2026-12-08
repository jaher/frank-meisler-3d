"""
Bespoke Blender model builders for ALL 19 unique SKUs in Room 4: JEWISH ARTIFACT (35 catalog pieces).

Every piece modeled directly from frank-meisler.com photography:
  A110 : KALININGRAD — walnut pedestal on 4 brass feet, 3 reaching dark-bronze sculpted arms & open hands
  B260 : NOAH'S ARK & WAVES — granite base, curling silver waves, dove-prow Ark, porthole animals, Noah, domed canopy + Dove
  B340 : WEDDING — black granite L-stand, open-door Jerusalem cabinet with golden dome & interior chuppah wedding figures
  B360 : TORAH SHRINE — granite base, open-door Jerusalem Aron Kodesh revealing vertical white Hebrew Torah scroll on rollers
  B400 : PASSOVER — granite base, wide open-door domed Jerusalem shrine with festive seated Passover Seder table inside
  B420 : ACACIA TREE — beige marble plinth, sweeping dark-bronze flat-topped desert Acacia tree with 2 golden perched birds
  B460 : PENTATEUCH — tall black granite stand, silver open Torah scroll crossed by 5 golden Hebrew book ribbons + golden flame
  C110 : HAMSA HAI — silver Hamsa hand with 3-turret Jerusalem crown, cobalt lapis eye & central golden 'חי' medallion
  C111 : HAMSA HAI ON BASE — C110 Hamsa Hai mounted on glossy black granite L-stand
  E090 : MINI KETUBA — granite base, arched Jerusalem silver/gold Ketubah case with lapis & klezmer relief
  E120 : JERUSALEM KETUBA — granite base, silver arched Ketubah case with broad gold dome, lapis & oval Jerusalem relief
  E140 : SEFER BAR MITZVAH — granite base on feet, open-door cylindrical silver/gold Torah case showing inscribed Hebrew scroll
  E150 : SEFER TORAH — granite base on feet, closed cylindrical silver/gold Torah case with beaded dome finial & Star of David
  E160 : SHADAI KETUBA — tall black granite L-stand, arched Torah case with open left door showing exposed parchment
  G040 : RIMON (KIDDUSH CUP) — black granite base on feet, silver pomegranate chalice with gold interior, lapis & Hebrew rim
  G050 : DRADLE — square black granite base, tilted silver pomegranate dreidel with gold meridian bands, lapis & Hebrew letters
  G100 : DOVE KIDDUSH CUP — beige marble base on feet, silver/gold grape chalice + faceted domed dove lid resting beside base
  L130 : NOAH'S ARK PLAQUE — granite base, left-prow dove Ark with whale/fish waves, porthole animals & domed Jerusalem cabin
  L180 : SIMCHAT TORAH PLAQUE — granite base, oval silver/gold wreath crowned by Jerusalem skyline framing joyful dancing figures
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont

from blender.lib.materials import (
    FONT_SANS_BOLD,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    get_material_palette,
    make_hebrew_banner_material,
    make_klaf_scroll_material,
    make_signature_plaque_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_dome,
    make_extruded_poly,
    make_star_of_david,
    make_textured_quad,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_uv_cylinder,
    make_filigree_metal_material,
    make_plinth,
    make_lapis_cabochon,
    make_dove,
    make_sculpted_figure,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewish-artifact"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jewish-artifact"
GLB_BASE = "/workspace/models/jewish-artifact"


def make_l_stand(name, w, h, foot_d, slab_t, mat, feet=False, sig_text=None, mats=None):
    objs = []
    fh = 0.008 if feet else 0.0
    if feet and mats:
        for sx in (-1, 1):
            for sy in (-1, 1):
                objs.append(make_lathe(f"{name}_Ft_{sx}_{sy}",
                                       [(0.004, 0), (0.0065, 0.0025), (0.0065, 0.0055), (0.004, fh)],
                                       segments=14, center=(sx * w * 0.40, sy * foot_d * 0.36, 0.0), mat=mats["gold_antique"]))
    foot_h = 0.018
    y_back = foot_d * 0.5 - slab_t * 0.5
    objs.append(make_beveled_box(f"{name}_Foot", (w, foot_d, foot_h), (0, 0, fh + foot_h * 0.5), bevel=0.0014, mat=mat, uv_scale=3.0))
    objs.append(make_beveled_box(f"{name}_Back", (w, slab_t, h - fh - foot_h + 0.002),
                                 (0, y_back, fh + foot_h - 0.002 + (h - fh - foot_h + 0.002) * 0.5),
                                 bevel=0.0012, mat=mat, uv_scale=3.0))
    if sig_text and mats:
        sm = make_signature_plaque_material(f"FM_{name}_Sig", text=sig_text, bg_mode="dark")
        objs.append(make_textured_quad(f"{name}_Sig", min(w * 0.48, 0.08), foot_h * 0.65,
                                       center=(0, -foot_d * 0.5 - 0.0008, fh + foot_h * 0.5), mat=sm, thickness=0.0012))
    return objs, (y_back - slab_t * 0.5), (fh + foot_h)


def make_jerusalem_skyline_crown(name, width, y_c, z_base, mats, central_dome_r=0.022):
    """Multi-turret Old City Jerusalem crown with gold central dome & flanking silver towers."""
    objs = []
    hw = width * 0.5
    objs.append(make_beveled_box(f"{name}_MidT", (central_dome_r * 2.1, 0.028, central_dome_r * 1.4),
                                 (0, y_c, z_base + central_dome_r * 0.7), bevel=0.0012, mat=mats["silver"]))
    objs.append(make_dome(f"{name}_MainDome", central_dome_r, 0.92,
                          center=(0, y_c, z_base + central_dome_r * 1.35), mat=mats["gold"], finial=True))
    for side in (-1, 1):
        for idx, (xf, hf, wf, dm) in enumerate([(0.44, 1.35, 0.22, "gold"), (0.76, 1.05, 0.20, "silver")]):
            tx = side * hw * xf
            th = central_dome_r * hf
            tw = width * wf
            objs.append(make_beveled_box(f"{name}_T_{side}_{idx}", (tw, 0.024, th),
                                         (tx, y_c, z_base + th * 0.5), bevel=0.0010, mat=mats["silver_satin"]))
            objs.append(make_beveled_box(f"{name}_W_{side}_{idx}", (tw * 0.35, 0.004, th * 0.42),
                                         (tx, y_c - 0.0125, z_base + th * 0.52), bevel=0.0003, mat=mats["cavity_dark"]))
            objs.append(make_dome(f"{name}_D_{side}_{idx}", tw * 0.42, 0.90,
                                  center=(tx, y_c, z_base + th), mat=mats[dm]))
    return objs


def make_hand_and_arm(bm, base_pos, tip_pos, wrist_r, scale=1.0, spread_angle=0.0):
    """Sculpted expressive Holocaust memorial forearm & cupped reaching human hand (A110 Kaliningrad)."""
    p0 = Vector(base_pos)
    p1 = Vector(tip_pos)
    up = (p1 - p0).normalized()
    # Sculpted slender tapering fluted forearm rising cleanly
    mid = p0.lerp(p1, 0.55) + Vector((math.sin(spread_angle) * 0.006, 0.003, 0.0))
    loft_tube(bm, [
        (p0, wrist_r * 1.95, wrist_r * 1.50),
        (mid, wrist_r * 1.15, wrist_r * 0.90),
        (p1, wrist_r * 0.88, wrist_r * 0.62),
    ], segs=10)
    # Flat tapered organic human palm (NOT a round ball!)
    ref = Vector((0, 1, 0))
    side = up.cross(ref).normalized()
    if side.length < 0.1:
        side = Vector((1, 0, 0))
    fwd = side.cross(up).normalized()
    loft_tube(bm, [
        (p1, wrist_r * 0.90, wrist_r * 0.52),
        (p1 + up * (wrist_r * 1.35) + fwd * (wrist_r * 0.15), wrist_r * 1.48, wrist_r * 0.48),
        (p1 + up * (wrist_r * 2.45) + fwd * (wrist_r * 0.20), wrist_r * 1.35, wrist_r * 0.36),
    ], segs=10)
    palm_c = p1 + up * (wrist_r * 1.55)
    # 5 expressive curved clutching/reaching fingers arching gracefully upward & slightly inward!
    fingers = [
        (-1.45, -0.55, 0.85, 0.32),  # thumb angled out & curling in
        (-0.82,  0.18, 1.25, 0.25),  # index
        (-0.22,  0.24, 1.42, 0.26),  # middle
        ( 0.40,  0.18, 1.28, 0.25),  # ring
        ( 0.95,  0.05, 1.02, 0.22),  # pinky
    ]
    for sx, sy, fl, fr in fingers:
        f0 = palm_c + side * (sx * wrist_r * 0.82) + up * (wrist_r * (0.15 if sx < -1.2 else 0.95))
        f1 = f0 + up * (fl * wrist_r * 1.05) + side * (sx * wrist_r * 0.32) - fwd * (wrist_r * 0.35)
        f2 = f1 + up * (fl * wrist_r * 0.85) + side * (sx * wrist_r * 0.12) - fwd * (wrist_r * 0.95)
        f3 = f2 + up * (fl * wrist_r * 0.45) - fwd * (wrist_r * 0.80)
        loft_tube(bm, [
            (f0, wrist_r * fr * 1.05, wrist_r * fr * 0.95),
            (f1, wrist_r * fr * 0.90, wrist_r * fr * 0.82),
            (f2, wrist_r * fr * 0.72, wrist_r * fr * 0.65),
            (f3, wrist_r * fr * 0.50, wrist_r * fr * 0.45),
        ], segs=8)


# =====================================================================
# 1. A110 — KALININGRAD (Yantarny Holocaust Memorial — dark bronze crossing arms & inlaid walnut base!)
# =====================================================================
def build_a110_kaliningrad(mats):
    objs = []
    objs_p, z0 = make_plinth("A110Wood", w=0.175, d=0.175, h=0.050, mats=mats,
                             stone_key="walnut_wood", feet=True, stepped=True, sig_text=None)
    objs.extend(objs_p)
    # Pale marble commemorative stone inlays on front & sides of upper walnut tier (matches A110/00.jpg!)
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"A110Inlay_{sx}", (0.056, 0.004, 0.014),
                                     (sx * 0.036, -0.077, 0.044), bevel=0.0006, mat=mats["beige_marble"]))
    objs.append(make_beveled_box("A110BronzePad", (0.118, 0.118, 0.012), (0, 0, z0 + 0.006), bevel=0.002, mat=mats["bronze_dark"]))
    z1 = z0 + 0.012

    bm = bmesh.new()
    # Three expressive crossing dark charcoal-bronze arms & cupped reaching hands (matches A110/00.jpg!)
    make_hand_and_arm(bm, (-0.022,  0.006, z1), ( 0.018,  0.002, z1 + 0.240), wrist_r=0.0135, spread_angle=0.10)
    make_hand_and_arm(bm, ( 0.028, -0.004, z1), (-0.012, -0.006, z1 + 0.180), wrist_r=0.0125, spread_angle=-0.22)
    make_hand_and_arm(bm, (-0.008, -0.014, z1), ( 0.002, -0.016, z1 + 0.125), wrist_r=0.0115, spread_angle=0.05)
    objs.append(new_mesh_obj("A110Hands", bm, mat=mats["bronze_dark"], smooth=True))
    return objs


# =====================================================================
# 2 & 18. B260 (NOAH'S ARK & WAVES) & L130 (NOAH'S ARK PLAQUE)
# =====================================================================
def build_noahs_ark(mats, with_waves=True):
    objs = []
    d = 1.0 if with_waves else -1.0
    objs_p, z0 = make_plinth("ArkBase", w=0.165 if with_waves else 0.135, d=0.095, h=0.036, mats=mats,
                             stone_key="black_granite", feet=False, stepped=with_waves,
                             sig_text=None if with_waves else "Frank Meisler")
    objs.extend(objs_p)
    if with_waves:
        # Dark black granite rear vertical backing slab visible behind B260 in B260/00.png!
        objs.append(make_beveled_box("ArkBackSlab", (0.145, 0.016, 0.285), (0, 0.036, z0 + 0.142),
                                     bevel=0.002, mat=mats["black_granite"]))

    z_keel = z0 + (0.046 if with_waves else 0.012)

    # Organic curling multi-crest stylized silver waves with gold star/fish accents (B260/00.png!)
    if with_waves:
        bm_w = bmesh.new()
        for side in (-1, 1):
            s = float(side)
            for idx, (zw, yw, x_end, curl_z, rad) in enumerate([
                (0.014, -0.012, 0.175, 0.038, 0.010),
                (0.026, -0.020, 0.148, 0.052, 0.0085),
                (0.008,  0.002, 0.155, 0.020, 0.009),
            ]):
                loft_tube(bm_w, [
                    ((s * 0.020, yw, z0 + zw), rad * 1.15, rad * 0.75),
                    ((s * x_end * 0.55, yw - 0.005, z0 + zw + 0.006), rad, rad * 0.70),
                    ((s * x_end * 0.92, yw - 0.008, z0 + curl_z), rad * 0.80, rad * 0.60),
                    ((s * x_end,        yw - 0.006, z0 + curl_z - 0.010), rad * 0.45, rad * 0.40),
                    ((s * x_end * 0.88, yw - 0.004, z0 + curl_z - 0.014), rad * 0.25, rad * 0.25),
                ], segs=10)
        objs.append(new_mesh_obj("ArkWaves", bm_w, mat=mats["silver"], smooth=True))

    hull_pts = [
        (-d * 0.092, z_keel), (d * 0.088, z_keel),
        (d * 0.125, z_keel + 0.038), (d * 0.138, z_keel + 0.084),
        (d * 0.112, z_keel + 0.088), (d * 0.085, z_keel + 0.068),
        (-d * 0.092, z_keel + 0.068), (-d * 0.125, z_keel + 0.105),
        (-d * 0.148, z_keel + 0.102), (-d * 0.122, z_keel + 0.042),
    ]
    objs.append(make_extruded_poly("ArkHull", hull_pts, 0.052, plane="XZ", bevel=0.003, mat=mats["silver_satin"], smooth=True))
    for k in range(3):
        zr = z_keel + 0.014 + k * 0.018
        objs.append(make_beveled_box(f"ArkPlank_{k}", (0.205 + k * 0.018, 0.056, 0.0042), (0, 0, zr), bevel=0.001, mat=mats["silver"]))

    # Iconic Sculpted GOLDEN DOVE PROW with cobalt lapis eye!
    bm_prow = bmesh.new()
    loft_tube(bm_prow, [
        ((d * 0.088, 0, z_keel + 0.052), 0.022, 0.024),
        ((d * 0.128, 0, z_keel + 0.078), 0.020, 0.022),
        ((d * 0.152, 0, z_keel + 0.118), 0.018, 0.019),
        ((d * 0.165, 0, z_keel + 0.128), 0.015, 0.016),
    ], segs=14)
    add_ellipsoid(bm_prow, (d * 0.176, 0, z_keel + 0.128), (0.018, 0.010, 0.009), (0, d * 0.2, 0))
    objs.append(new_mesh_obj("ArkDoveProw", bm_prow, mat=mats["gold"], smooth=True))
    objs.extend(make_lapis_cabochon("ArkProwEye", 0.0045, 0.0045, 0.004, (d * 0.162, -0.016, z_keel + 0.130), mats["lapis"], mats["gold"]))

    # Golden upper hull rail + 4 arched animal portholes
    objs.append(make_beveled_box("ArkGoldRail", (0.20, 0.058, 0.014), (0, 0, z_keel + 0.068), bevel=0.002, mat=mats["gold"]))
    for i, px in enumerate([-0.062, -0.020, 0.022, 0.064]):
        objs.append(make_beveled_box(f"ArkPortDark_{i}", (0.028, 0.010, 0.028), (px, -0.026, z_keel + 0.044),
                                     bevel=0.002, mat=mats["cavity_dark"]))
        bm_an = bmesh.new()
        add_ellipsoid(bm_an, (px, -0.030, z_keel + 0.043), (0.011, 0.012, 0.011))
        for ex in (-0.008, 0.008):
            add_ellipsoid(bm_an, (px + ex, -0.028, z_keel + 0.053), (0.004, 0.004, 0.005))
        objs.append(new_mesh_obj(f"ArkAnimal_{i}", bm_an, mat=mats["silver"] if i % 2 == 0 else mats["gold_antique"], smooth=True))

    if with_waves:
        objs.extend(make_sculpted_figure("ArkNoah", 0.068, (-d * 0.132, 0, z_keel + 0.104), mats,
                                         coat_mat_key="silver", accent_mat_key="gold", hat_style="kippah", beard=True, robe=True))
    else:
        bm_wf = bmesh.new()
        loft_tube(bm_wf, [((-0.055, -0.028, z_keel + 0.022), 0.006, 0.005), ((-0.032, -0.030, z_keel + 0.016), 0.012, 0.007),
                          ((-0.008, -0.028, z_keel + 0.020), 0.009, 0.006)], segs=10)
        objs.append(new_mesh_obj("ArkWhale", bm_wf, mat=mats["silver_dark"], smooth=True))
        bm_fi = bmesh.new()
        add_ellipsoid(bm_fi, (0.040, -0.030, z_keel + 0.016), (0.016, 0.006, 0.008))
        objs.append(new_mesh_obj("ArkGoldFish", bm_fi, mat=mats["gold"], smooth=True))

    # Ornate Two-Story Golden-Domed Jerusalem Ark Sanctuary House with Arched Filigree Portals & Peeking Animals!
    z_deck = z_keel + 0.074
    hw_cab = 0.066 if with_waves else 0.052
    h_cab = 0.118 if with_waves else 0.106
    fil_g = make_filigree_metal_material("FM_ArkDomeFil", base_rgb=(228, 188, 86), dark_rgb=(44, 30, 12), pattern="lattice")
    fil_s = make_filigree_metal_material("FM_ArkArchFil", base_rgb=(218, 212, 202), dark_rgb=(36, 32, 26), pattern="arabesque")
    objs.append(make_beveled_box("ArkHouse", (hw_cab * 2.0, 0.048, h_cab), (0, 0, z_deck + h_cab * 0.5),
                                 bevel=0.0025, mat=mats["silver"]))
    # Ornate filigree arches on front instead of bare flat black boxes!
    if with_waves:
        for side in (-1, 1):
            ax = side * hw_cab * 0.44
            objs.append(make_beveled_box(f"ArkBayBg_{side}", (hw_cab * 0.72, 0.008, h_cab * 0.76),
                                         (ax, -0.022, z_deck + h_cab * 0.44), bevel=0.001, mat=mats["cavity_dark"]))
            # Upper golden filigree lunette arch + sculpted silver lion/giraffe inside lower opening!
            objs.append(make_dome(f"ArkBayArch_{side}", hw_cab * 0.34, 0.85, center=(ax, -0.023, z_deck + h_cab * 0.54), mat=fil_g))
            bm_in = bmesh.new()
            if side == -1:  # sculpted silver lion standing in left arch
                add_ellipsoid(bm_in, (ax, -0.028, z_deck + 0.028), (0.018, 0.012, 0.014))
                add_ellipsoid(bm_in, (ax - 0.010, -0.030, z_deck + 0.044), (0.013, 0.012, 0.014))
            else:  # sculpted long-necked silver/gold giraffe in right arch!
                add_ellipsoid(bm_in, (ax + 0.004, -0.028, z_deck + 0.024), (0.015, 0.011, 0.012))
                loft_tube(bm_in, [((ax + 0.002, -0.029, z_deck + 0.030), 0.006, 0.006),
                                  ((ax + 0.008, -0.030, z_deck + 0.062), 0.0045, 0.0045)], segs=8)
                add_ellipsoid(bm_in, (ax + 0.004, -0.031, z_deck + 0.066), (0.009, 0.006, 0.006))
            objs.append(new_mesh_obj(f"ArkDeckAnimal_{side}", bm_in, mat=mats["silver"], smooth=True))
    else:
        # L130: Central ornate arched golden filigree sanctuary doorway + twin flanking silver Jerusalem turrets!
        objs.append(make_beveled_box("ArkL130Door", (hw_cab * 0.86, 0.008, h_cab * 0.66),
                                     (0, -0.023, z_deck + h_cab * 0.36), bevel=0.002, mat=fil_g, uv_scale=12.0))
        objs.append(make_dome("ArkL130Arch", hw_cab * 0.44, 0.90, center=(0, -0.021, z_deck + h_cab * 0.66), mat=fil_s))
        for side in (-1, 1):
            objs.append(make_beveled_box(f"ArkL130Tur_{side}", (hw_cab * 0.40, 0.046, h_cab * 1.12),
                                         (side * hw_cab * 0.92, 0, z_deck + h_cab * 0.56), bevel=0.0015, mat=mats["silver"]))
            objs.append(make_dome(f"ArkL130TurD_{side}", hw_cab * 0.19, 0.95, center=(side * hw_cab * 0.92, 0, z_deck + h_cab * 1.12), mat=mats["gold"]))

    objs.append(make_dome("ArkTopDome", hw_cab * 0.84, 1.02, center=(0, 0, z_deck + h_cab - 0.002), mat=fil_g, finial=False))
    objs.append(make_lathe("ArkDomeRim", [(hw_cab * 0.88, 0), (hw_cab * 0.92, 0.006), (hw_cab * 0.84, 0.010)],
                           segments=28, center=(0, 0, z_deck + h_cab - 0.004), mat=mats["gold_polished"]))
    objs.append(make_dove("ArkTopDove", 0.028, (0, 0, z_deck + h_cab + hw_cab * 0.86 + 0.008), mats["silver"], flip_x=(d < 0)))
    return objs


# =====================================================================
# 3, 4, 5. B340 (WEDDING), B360 (TORAH SHRINE), B400 (PASSOVER) — Open-Door Cabinets!
# =====================================================================
def build_cabinet_diorama(mats, mode="wedding"):
    objs = []
    if mode == "wedding":
        stand_objs, y_wall, z0 = make_l_stand("WedStand", 0.20, 0.45, 0.12, 0.018, mats["black_granite"],
                                              feet=False, sig_text="Frank Meisler", mats=mats)
        objs.extend(stand_objs)
        cab_w, cab_h, cab_d = 0.175, 0.245, 0.068
        y0 = y_wall - cab_d * 0.5 - 0.002
        z_cab = z0 + 0.055
    elif mode == "torah_shrine":
        objs_p, z0 = make_plinth("ShrineBase", w=0.20, d=0.145, h=0.036, mats=mats, stone_key="black_granite", stepped=True)
        objs.extend(objs_p)
        cab_w, cab_h, cab_d = 0.165, 0.275, 0.095
        y0 = 0.005
        z_cab = z0 + 0.006
    else:  # passover
        objs_p, z0 = make_plinth("PassBase", w=0.28, d=0.16, h=0.042, mats=mats, stone_key="black_granite", stepped=True)
        objs.extend(objs_p)
        cab_w, cab_h, cab_d = 0.205, 0.195, 0.115
        y0 = 0.006
        z_cab = z0 + 0.005

    # Architectural Silver & Gold Cabinet Shell (deep hollowed recessed sanctuary chamber!)
    t_wall = 0.015
    objs.append(make_beveled_box("CabFloor", (cab_w, cab_d, t_wall), (0, y0, z_cab + t_wall * 0.5), bevel=0.0015, mat=mats["silver"]))
    objs.append(make_beveled_box("CabRoof", (cab_w, cab_d, t_wall), (0, y0, z_cab + cab_h - t_wall * 0.5), bevel=0.0015, mat=mats["silver"]))
    objs.append(make_beveled_box("CabBack", (cab_w, t_wall, cab_h), (0, y0 + cab_d * 0.5 - t_wall * 0.5, z_cab + cab_h * 0.5),
                                 bevel=0.0015, mat=mats["cavity_dark"]))
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"CabSide_{sx}", (t_wall, cab_d, cab_h),
                                     (sx * (cab_w * 0.5 - t_wall * 0.5), y0, z_cab + cab_h * 0.5),
                                     bevel=0.0015, mat=mats["silver_satin"]))

    # Multi-turret Jerusalem Skyline & Golden Dome crowning the cabinet!
    objs.extend(make_jerusalem_skyline_crown("CabCrown", cab_w * 0.96, y0, z_cab + cab_h - 0.002, mats,
                                             central_dome_r=cab_w * (0.28 if mode == "passover" else 0.20)))

    # TWO WIDE OPEN HINGED SIDE DOORS (swung open left & right!) with relief/Hebrew panels!
    fil_d = make_filigree_metal_material("FM_CabDoorFil", base_rgb=(210, 204, 194), dark_rgb=(36, 30, 22), pattern="arabesque")
    heb_d = make_hebrew_banner_material("FM_CabDoorHeb",
                                        "קול ששון\nוקול שמחה" if mode == "wedding" else "מה נשתנה\nהלילה הזה" if mode == "passover" else "עץ חיים היא\nלמחזיקים בה",
                                        bg_rgb=(218, 178, 76), ink_rgb=(36, 22, 8), font_size=48)
    door_w = cab_w * 0.46
    door_h = cab_h * 0.88
    for side in (-1, 1):
        hx = side * (cab_w * 0.5)
        ang = -side * 0.28
        dcx = hx + side * (door_w * 0.52)
        dcy = y0 - cab_d * 0.5 - 0.012
        objs.append(make_beveled_box(f"CabDoor_{side}", (door_w, 0.010, door_h), (dcx, dcy, z_cab + cab_h * 0.5),
                                     bevel=0.0015, rot_euler=(0, 0, ang), mat=mats["silver"]))
        pmat = mats["cavity_dark"] if mode == "torah_shrine" else (fil_d if side == -1 else heb_d)
        objs.append(make_textured_quad(f"CabDoorArt_{side}", door_w * 0.76, door_h * 0.76,
                                       center=(dcx - side * 0.002, dcy - 0.0065, z_cab + cab_h * 0.5),
                                       rot_euler=(0, 0, ang), mat=pmat, thickness=0.002))
        if mode == "torah_shrine":
            objs.append(make_star_of_david(f"ShrineDoorStar_{side}", radius=door_w * 0.24, thickness=0.004,
                                           center=(dcx - side * 0.003, dcy - 0.009, z_cab + cab_h * 0.52),
                                           rot_euler=(0, 0, ang), mat=mats["gold"], ring=True))

    # Interior Sculpted Diorama Scene!
    z_in = z_cab + t_wall
    if mode == "torah_shrine":
        # Open white Hebrew Torah Scroll suspended between twin turned Etz Chaim rollers!
        klaf = make_klaf_scroll_material("FM_ShrineTorah", mode="exposed")
        objs.append(make_textured_quad("ShrineParchment", cab_w * 0.44, cab_h * 0.68,
                                       center=(0, y0 - 0.006, z_in + cab_h * 0.44), mat=klaf, thickness=0.004))
        for sx in (-1, 1):
            rx = sx * cab_w * 0.25
            objs.append(make_lathe(f"ShrineRoll_{sx}", [(0.011, 0), (0.011, cab_h * 0.68)],
                                   segments=20, center=(rx, y0 - 0.008, z_in + cab_h * 0.10), mat=mats["white_wax"]))
            objs.append(make_lathe(f"ShrineRollerPin_{sx}", [(0.004, 0), (0.004, cab_h * 0.84)],
                                   segments=14, center=(rx, y0 - 0.008, z_in + 0.005), mat=mats["silver"]))
            for zf in (0.025, cab_h * 0.78):
                objs.append(make_lathe(f"ShrineDisc_{sx}_{zf:.2f}", [(0.016, 0), (0.016, 0.006), (0.006, 0.014)],
                                       segments=20, center=(rx, y0 - 0.008, z_in + zf), mat=mats["gold_polished"]))
    elif mode == "wedding":
        # Sculpted Wedding Chuppah Canopy + Bride, Groom, Rabbi & Klezmers inside!
        objs.append(make_beveled_box("ChuppahTop", (cab_w * 0.68, 0.036, 0.008), (0, y0 - 0.005, z_in + cab_h * 0.72),
                                     bevel=0.001, mat=mats["gold"]))
        objs.extend(make_sculpted_figure("WedGroom", cab_h * 0.56, (-0.018, y0 - 0.008, z_in), mats,
                                         coat_mat_key="silver", accent_mat_key="gold", hat_style="fedora", beard=False))
        objs.extend(make_sculpted_figure("WedBride", cab_h * 0.52, (0.016, y0 - 0.008, z_in), mats,
                                         coat_mat_key="silver", accent_mat_key="gold_polished", hat_style="hair_bob", robe=True))
        objs.extend(make_sculpted_figure("WedRabbi", cab_h * 0.54, (0.052, y0 - 0.012, z_in), mats,
                                         coat_mat_key="silver_satin", accent_mat_key="gold", hat_style="shtreimel", beard=True, robe=True))
        objs.extend(make_sculpted_figure("WedKlez", cab_h * 0.44, (-0.056, y0 - 0.014, z_in), mats,
                                         coat_mat_key="silver_satin", accent_mat_key="gold_antique", hat_style="cap", beard=True))
    else:  # passover
        # Festive round draped Passover Seder Table + 5 seated family members & golden Seder plate!
        objs.append(make_lathe("SederTable", [(0.048, 0), (0.054, 0.042), (0.056, 0.046), (0.0, 0.046)],
                               segments=28, center=(0, y0 - 0.010, z_in), mat=mats["silver"], smooth=True))
        objs.append(make_lathe("SederPlate", [(0.022, 0), (0.024, 0.004), (0.0, 0.004)],
                               segments=20, center=(0, y0 - 0.016, z_in + 0.046), mat=mats["gold_polished"]))
        for idx, (fx, fy, rz) in enumerate([(-0.058, 0.002, 0.7), (-0.030, 0.028, 0.25), (0.0, 0.032, 0.0),
                                            (0.032, 0.028, -0.25), (0.058, 0.002, -0.7)]):
            objs.extend(make_sculpted_figure(f"SederGuest_{idx}", cab_h * 0.58, (fx, y0 + fy, z_in), mats,
                                             coat_mat_key="silver" if idx % 2 == 0 else "silver_satin",
                                             accent_mat_key="gold", hat_style="kippah" if idx == 2 else "cap",
                                             beard=(idx == 2), pose="seated", rot_z=rz))
    return objs


# =====================================================================
# 6. B420 — ACACIA TREE (Organic gnarled dark bronze desert Acacia with jagged leaf fronds!)
# =====================================================================
def build_b420_acacia(mats):
    objs = []
    objs_p, z0 = make_plinth("AcaciaBase", w=0.148, d=0.095, h=0.032, mats=mats,
                             stone_key="beige_marble", feet=True, stepped=False, sig_text="Frank Meisler")
    objs.extend(objs_p)

    bm_tr = bmesh.new()
    # Flared gnarled organic roots gripping the marble (NO flat shiny pancake!)
    for rx, ry, r0 in [(-0.048, 0.0, 0.010), (-0.034, -0.016, 0.008), (0.032, 0.012, 0.009),
                       (0.024, -0.018, 0.008), (-0.018, 0.020, 0.008)]:
        loft_tube(bm_tr, [
            ((rx, ry, z0 + 0.003), r0 * 0.7, r0 * 0.6),
            ((rx * 0.45, ry * 0.45, z0 + 0.014), r0 * 1.0, r0 * 0.9),
            ((0.0, 0.0, z0 + 0.046), 0.013, 0.012),
        ], segs=8)

    # Twisted organic dark-bronze primary & secondary boughs curving outward into umbrella shape!
    boughs = [
        [(0, 0, 0.034), (-0.016, 0, 0.064), (-0.052, -0.006, 0.098), (-0.096, -0.008, 0.128)],
        [(0, 0, 0.034), ( 0.014, 0, 0.066), ( 0.048,  0.004, 0.100), ( 0.094,  0.006, 0.132)],
        [(0, 0, 0.038), (-0.006, -0.005, 0.072), (-0.022, -0.010, 0.112), (-0.042, -0.012, 0.145)],
        [(0, 0, 0.038), ( 0.008,  0.004, 0.074), ( 0.028,  0.008, 0.114), ( 0.052,  0.010, 0.148)],
        [(0, 0, 0.046), (-0.044,  0.006, 0.070), (-0.106,  0.004, 0.092)],  # lower-left twig for perched bird!
        [(0, 0, 0.048), ( 0.046, -0.006, 0.074), ( 0.096, -0.008, 0.106)],
    ]
    for path in boughs:
        pts_r = [((px, py, z0 + pz), 0.011 - i * 0.0024, 0.009 - i * 0.0020) for i, (px, py, pz) in enumerate(path)]
        loft_tube(bm_tr, pts_r, segs=8)

    # Crisp jagged layered bronze Acacia foliage sprays (flat beveled fan fronds — NO round walnut balls!)
    frond_poly = [
        (0.0, 0.0), (-0.42, 0.25), (-0.75, 0.62), (-0.48, 0.58), (-0.64, 0.98),
        (-0.28, 0.78), (-0.22, 1.18), (0.0, 0.90), (0.24, 1.16), (0.30, 0.76),
        (0.66, 0.96), (0.48, 0.56), (0.76, 0.60), (0.42, 0.24),
    ]
    spray_specs = [
        (-0.082, -0.008, 0.118, 0.044, 0.38,  0.10),
        (-0.056,  0.008, 0.126, 0.050, 0.22, -0.15),
        (-0.026, -0.010, 0.132, 0.052, 0.10,  0.12),
        ( 0.004,  0.006, 0.134, 0.054, -0.02, -0.10),
        ( 0.036, -0.008, 0.132, 0.052, -0.16,  0.14),
        ( 0.068,  0.008, 0.128, 0.050, -0.32, -0.12),
        ( 0.094, -0.004, 0.118, 0.044, -0.48,  0.10),
        (-0.068,  0.002, 0.104, 0.038, 0.45,  0.22),
        ( 0.072,  0.000, 0.106, 0.040, -0.45, -0.20),
    ]
    objs.append(new_mesh_obj("AcaciaBronzeTree", bm_tr, mat=mats["bronze_rich"], smooth=True))
    for idx, (sx, sy, sz, sc, tilt_y, twist_z) in enumerate(spray_specs):
        pts_s = [(px * sc, pz * sc) for (px, pz) in frond_poly]
        fr = make_extruded_poly(f"AcaciaFrond_{idx}", pts_s, 0.0055, plane="XZ", bevel=0.0008,
                                mat=mats["bronze_rich"] if idx % 2 == 0 else mats["bronze_dark"], smooth=False)
        fr.rotation_euler = Euler((0.12 * ((idx % 2) * 2 - 1), tilt_y, twist_z))
        fr.location = Vector((sx, sy, z0 + sz))
        objs.append(fr)

    objs.append(make_dove("AcaciaBirdL", 0.022, (-0.106, 0.004, z0 + 0.102), mats["gold"], flip_x=False))
    objs.append(make_dove("AcaciaBirdR", 0.022, ( 0.064, 0.006, z0 + 0.184), mats["gold"], flip_x=True))
    return objs


# =====================================================================
# 7. B460 — PENTATEUCH (Open Silver Torah + 5 Golden Hebrew Ribbons + Flame!)
# =====================================================================
def build_b460_pentateuch(mats):
    objs = []
    stand_objs, y_wall, z0 = make_l_stand("PentStand", 0.26, 0.44, 0.18, 0.024, mats["black_granite"],
                                          feet=False, sig_text="Frank Meisler", mats=mats)
    objs.extend(stand_objs)
    y0 = y_wall - 0.028

    # Twin vertical silver Torah scroll cylinders with turned golden Etz Chaim rollers & finials!
    roll_h = 0.245
    z_bot = z0 + 0.085
    for sx in (-1, 1):
        rx = sx * 0.072
        objs.append(make_lathe(f"PentRoll_{sx}", [(0.016, 0), (0.016, roll_h)],
                               segments=28, center=(rx, y0, z_bot), mat=mats["silver"], smooth=True))
        # Turned golden finials at top & bottom of each roller
        objs.append(make_lathe(f"PentTopFin_{sx}", [(0.026, 0), (0.026, 0.008), (0.012, 0.016), (0.010, 0.044), (0.014, 0.056), (0.0, 0.068)],
                               segments=22, center=(rx, y0, z_bot + roll_h), mat=mats["gold"]))
        objs.append(make_lathe(f"PentBotFin_{sx}", [(0.0, -0.065), (0.012, -0.050), (0.008, -0.036), (0.012, -0.014), (0.026, -0.006), (0.026, 0.0)],
                               segments=22, center=(rx, y0, z_bot), mat=mats["gold"]))

    # Central brushed silver open scroll field between the two rollers
    objs.append(make_beveled_box("PentScrollSheet", (0.145, 0.010, roll_h * 0.94), (0, y0 + 0.004, z_bot + roll_h * 0.5),
                                 bevel=0.001, mat=mats["silver_satin"]))

    # FIVE diagonal gleaming Golden Ribbons inscribed with the Five Books of Moses! (Exact B460/00.jpg!)
    books = ["דברים", "במדבר", "ויקרא", "שמות", "בראשית"]
    for idx, bname in enumerate(books):
        zb = z_bot + 0.034 + idx * 0.043
        bmat = make_hebrew_banner_material(f"FM_PentBook_{idx}", bname, bg_rgb=(176, 134, 48), ink_rgb=(28, 16, 6), font_size=102)
        objs.append(make_textured_quad(f"PentRibbon_{idx}", 0.168, 0.028,
                                       center=(0, y0 - 0.018, zb), rot_euler=(0, -0.10, 0),
                                       mat=bmat, thickness=0.0045))

    # Sculpted Golden Burning-Bush Flame crest rising above center of the scroll!
    bm_fl = bmesh.new()
    for fx, fz, rr in [(-0.022, 0.028, 0.007), (-0.008, 0.048, 0.008), (0.006, 0.056, 0.0085), (0.022, 0.036, 0.007)]:
        loft_tube(bm_fl, [
            ((fx * 0.4, y0 - 0.006, z_bot + roll_h - 0.006), rr * 1.2, rr * 0.8),
            ((fx * 1.1, y0 - 0.008, z_bot + roll_h + fz * 0.55), rr, rr * 0.65),
            ((fx * 0.85, y0 - 0.006, z_bot + roll_h + fz), rr * 0.35, rr * 0.30),
        ], segs=8)
    objs.append(new_mesh_obj("PentFlame", bm_fl, mat=mats["gold_polished"], smooth=True))
    return objs


# =====================================================================
# 8 & 9. C110 (HAMSA HAI) & C111 (HAMSA HAI ON BASE)
# =====================================================================
def build_hamsa_hai(mats, on_base=False):
    objs = []
    if on_base:
        stand_objs, y_wall, z0 = make_l_stand("HamsaStand", 0.068, 0.112, 0.056, 0.012, mats["black_granite"])
        objs.extend(stand_objs)
        y0 = y_wall - 0.009
        zc = 0.054
    else:
        y0 = 0.0
        zc = 0.034

    # Sculpted Silver Hamsa Palm + 3 downward rounded fingers + 2 symmetrical outer thumbs!
    bm_h = bmesh.new()
    add_ellipsoid(bm_h, (0, y0, zc), (0.0165, 0.0055, 0.0135))
    # 3 downward fingers (middle longest!)
    for fx, fl, fr in [(-0.0088, 0.021, 0.0040), (0.0, 0.025, 0.0044), (0.0088, 0.021, 0.0040)]:
        loft_tube(bm_h, [
            ((fx, y0, zc - 0.005), fr * 1.1, fr * 0.9),
            ((fx, y0, zc - 0.005 - fl * 0.65), fr, fr * 0.85),
            ((fx, y0, zc - 0.005 - fl), fr * 0.88, fr * 0.78),
        ], segs=12)
    # 2 symmetrical splayed thumbs
    for sx in (-1, 1):
        loft_tube(bm_h, [
            ((sx * 0.012, y0, zc + 0.002), 0.0042, 0.0038),
            ((sx * 0.021, y0, zc - 0.005), 0.0036, 0.0034),
            ((sx * 0.023, y0, zc - 0.009), 0.0030, 0.0028),
        ], segs=10)
    objs.append(new_mesh_obj("HamsaHand", bm_h, mat=mats["silver"], smooth=True))

    # 3-Turret Tall Slender Stepped Jerusalem Skyline Crown + Prominently Visible Cobalt Lapis Eye!
    objs.append(make_beveled_box("HamsaMidT", (0.0115, 0.010, 0.017), (0, y0, zc + 0.018), bevel=0.0010, mat=mats["silver"]))
    objs.append(make_dome("HamsaMidDome", 0.0056, 0.90, center=(0, y0, zc + 0.026), mat=mats["gold_polished"]))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"HamsaT1_{side}", (0.0065, 0.009, 0.015), (side * 0.0095, y0, zc + 0.015), bevel=0.0008, mat=mats["silver_satin"]))
        objs.append(make_dome(f"HamsaD1_{side}", 0.0032, 0.95, center=(side * 0.0095, y0, zc + 0.022), mat=mats["gold"]))
        objs.append(make_beveled_box(f"HamsaT2_{side}", (0.0055, 0.008, 0.011), (side * 0.0145, y0, zc + 0.012), bevel=0.0007, mat=mats["silver"]))
        objs.append(make_dome(f"HamsaD2_{side}", 0.0026, 0.90, center=(side * 0.0145, y0, zc + 0.017), mat=mats["gold_antique"]))
    objs.extend(make_lapis_cabochon("HamsaEye", 0.0040, 0.0034, 0.0042, (0, y0 - 0.0060, zc + 0.019), mats["lapis"], mats["gold"]))

    # Central Round Hollow-Rimmed Golden 'חי' (Chai) Medallion cleanly visible IN FRONT of palm (square=True -> bold undistorted!)
    chai_mat = make_hebrew_banner_material("FM_HamsaChai", "חי", bg_rgb=(218, 174, 66), ink_rgb=(32, 18, 6), font_size=210, border=False, square=True)
    objs.append(make_lathe("HamsaMedRim", [(0.0070, 0), (0.0086, 0), (0.0086, 0.0034), (0.0070, 0.0034), (0.0070, 0)],
                           segments=28, center=(0, y0 - 0.0052, zc - 0.001), rot_euler=(math.pi / 2, 0, 0),
                           mat=mats["gold_polished"], cap_bottom=False, cap_top=False))
    objs.append(make_textured_quad("HamsaChai", 0.0132, 0.0132, center=(0, y0 - 0.0072, zc - 0.001),
                                   mat=chai_mat, thickness=0.0014))
    return objs


# =====================================================================
# 10 & 11. E090 (MINI KETUBA) & E120 (JERUSALEM KETUBA)
# =====================================================================
def build_ketubah_case(mats, is_large=False):
    objs = []
    w_b = 0.165 if is_large else 0.130
    objs_p, z0 = make_plinth("KetBase", w=w_b, d=0.095, h=0.028, mats=mats,
                             stone_key="black_granite", feet=False, stepped=False,
                             sig_text="Frank Meisler")
    objs.extend(objs_p)

    for sx in (-1, 1):
        objs.append(make_lathe(f"KetPost_{sx}", [(0.006, 0), (0.006, 0.016)], segments=14,
                               center=(sx * w_b * 0.25, 0, z0), mat=mats["silver"]))

    z_c = z0 + 0.014
    cw = 0.155 if is_large else 0.115
    ch = 0.245 if is_large else 0.185
    cd = 0.042

    pts = [(-cw * 0.5, z_c), (cw * 0.5, z_c), (cw * 0.5, z_c + ch * 0.82)]
    for i in range(1, 16):
        a = (i / 16.0) * math.pi
        pts.append((math.cos(a) * cw * 0.48, z_c + ch * 0.82 + math.sin(a) * (cw * 0.26)))
    pts.append((-cw * 0.5, z_c + ch * 0.82))
    objs.append(make_extruded_poly("KetBody", pts, cd, plane="XZ", bevel=0.0022, mat=mats["silver"], smooth=True))

    if is_large:
        objs.append(make_dome("KetGoldDome", cw * 0.28, 0.82, center=(0, 0, z_c + ch * 0.94), mat=mats["gold"], finial=True))
        objs.extend(make_lapis_cabochon("KetLapis", 0.008, 0.008, 0.006, (0, -cd * 0.5 - 0.002, z_c + ch * 0.86), mats["lapis"], mats["gold"]))
    else:
        objs.extend(make_jerusalem_skyline_crown("KetCrown", cw * 0.94, 0, z_c + ch * 0.88, mats, central_dome_r=0.018))
        objs.extend(make_lapis_cabochon("KetLapis", 0.007, 0.007, 0.006, (0, -cd * 0.5 - 0.002, z_c + ch * 0.82), mats["lapis"], mats["gold"]))

    fil_g = make_filigree_metal_material("FM_KetFilG", base_rgb=(222, 184, 82), dark_rgb=(36, 24, 12), pattern="arabesque")
    med_w, med_h = cw * 0.72, ch * 0.54
    objs.append(make_beveled_box("KetFrontFrame", (med_w, 0.008, med_h), (0, -cd * 0.5 - 0.003, z_c + ch * 0.46),
                                 bevel=0.0025, mat=fil_g, uv_scale=10.0))
    # Properly oriented FRONT-FACING circular silver & gold medallion relief (NO sideways mushroom shelf!)
    if is_large:
        objs.append(make_lathe("KetMedRim", [(med_w * 0.34, 0), (med_w * 0.42, 0), (med_w * 0.42, 0.007), (med_w * 0.34, 0.007), (med_w * 0.34, 0)],
                               segments=32, center=(0, -cd * 0.5 - 0.006, z_c + ch * 0.46), rot_euler=(math.pi / 2, 0, 0),
                               mat=mats["gold"], cap_bottom=False, cap_top=False))
        objs.append(make_lathe("KetMedDisc", [(0.0, 0), (med_w * 0.35, 0), (med_w * 0.35, 0.005), (0.0, 0.005)],
                               segments=32, center=(0, -cd * 0.5 - 0.005, z_c + ch * 0.46), rot_euler=(math.pi / 2, 0, 0),
                               mat=mats["silver"]))
        # Tiny Old City domes silhouetted on the front of the circular medallion!
        objs.append(make_dome("KetCityD1", med_w * 0.14, 0.90, center=(0, -cd * 0.5 - 0.011, z_c + ch * 0.48), mat=mats["gold_polished"]))
        objs.append(make_beveled_box("KetCityW", (med_w * 0.46, 0.006, med_w * 0.26), (0, -cd * 0.5 - 0.011, z_c + ch * 0.43), bevel=0.001, mat=mats["silver"]))
    else:
        # E090: Miniature twin sculpted silver Klezmers celebrating in front of the golden filigree arch!
        objs.extend(make_sculpted_figure("KetKlezL", 0.072, (-0.022, -cd * 0.5 - 0.012, z_c + ch * 0.25), mats,
                                         coat_mat_key="silver", accent_mat_key="gold", hat_style="shtreimel", beard=True, pose="dancing"))
        objs.extend(make_sculpted_figure("KetKlezR", 0.072, ( 0.022, -cd * 0.5 - 0.012, z_c + ch * 0.25), mats,
                                         coat_mat_key="silver", accent_mat_key="gold", hat_style="fedora", beard=True, pose="dancing"))

    he_mat = make_hebrew_banner_material("FM_KetBanner", "כתובה", bg_rgb=(218, 178, 76), ink_rgb=(36, 22, 8), font_size=110)
    objs.append(make_textured_quad("KetLabel", cw * 0.62, 0.022, center=(0, -cd * 0.5 - 0.006, z_c + 0.022),
                                   mat=he_mat, thickness=0.0025))
    return objs


# =====================================================================
# 12, 13, 14. E140 (SEFER BAR MITZVAH), E150 (SEFER TORAH), E160 (SHADAI KETUBA)
# =====================================================================
def build_sefer_case(mats, mode="bar_mitzvah"):
    objs = []
    if mode == "shadai":
        stand_objs, y_wall, z0 = make_l_stand("ShadaiStand", 0.070, 0.192, 0.092, 0.016, mats["black_granite"],
                                              feet=True, mats=mats)
        objs.extend(stand_objs)
        y0 = y_wall - 0.018
        z_case = z0 + 0.016
        r, ch = 0.017, 0.115
    else:
        objs_p, z0 = make_plinth("SeferBase", w=0.098, d=0.082, h=0.028, mats=mats,
                                 stone_key="black_granite", feet=True, stepped=False,
                                 sig_text="Frank Meisler")
        objs.extend(objs_p)
        y0 = 0.0
        z_case = z0 + 0.014
        r, ch = 0.029, 0.135
        # Twin short golden ark legs beneath the cylindrical Sephardic Torah case
        for sx in (-1, 1):
            objs.append(make_lathe(f"SeferFoot_{sx}", [(0.006, 0), (0.007, 0.008), (0.005, 0.016)],
                                   segments=14, center=(sx * r * 0.55, y0, z0), mat=mats["gold"]))

    # Cylindrical Silver Sephardic Torah Ark Case + Ornate Golden Beaded Dome Crown + Rimonim!
    objs.append(make_lathe("SeferCyl", [(r, 0), (r * 1.04, 0.006), (r, 0.012), (r, ch - 0.010), (r * 1.06, ch)],
                           segments=32, center=(0, y0, z_case), mat=mats["silver"], smooth=True))
    fil_g = make_filigree_metal_material("FM_SeferDome", base_rgb=(228, 190, 88), dark_rgb=(42, 28, 12), pattern="lattice")
    objs.append(make_dome("SeferDome", r * 0.94, 1.25, center=(0, y0, z_case + ch - 0.002), mat=fil_g, finial=True))
    objs.extend(make_lapis_cabochon("SeferLapis", r * 0.22, r * 0.22, r * 0.20,
                                    (0, y0 - r * 0.92, z_case + ch + r * 0.22), mats["lapis"], mats["gold"]))

    if mode in ("bar_mitzvah", "shadai"):
        # OPEN LEFT HINGED DOOR revealing exposed kosher Hebrew Torah/Ketubah parchment inside!
        klaf = make_klaf_scroll_material("FM_SeferKlaf", mode="exposed")
        objs.append(make_textured_quad("SeferParchment", r * 1.48, ch * 0.78,
                                       center=(0, y0 - r * 1.02, z_case + ch * 0.48), mat=klaf, thickness=0.003))
        # Arched filigree silver & gold left door swung open!
        door_w, door_h = r * 1.55, ch * 0.80
        fil_d = make_filigree_metal_material("FM_SeferDoor", base_rgb=(218, 182, 82), dark_rgb=(36, 26, 12), pattern="arabesque")
        objs.append(make_beveled_box("SeferOpenDoor", (door_w, 0.007, door_h),
                                     (-r * 1.95, y0 - r * 0.82, z_case + ch * 0.48),
                                     bevel=0.0014, rot_euler=(0, 0, 0.22), mat=mats["silver"]))
        objs.append(make_textured_quad("SeferDoorIn", door_w * 0.78, door_h * 0.80,
                                       center=(-r * 1.95, y0 - r * 0.82 - 0.0042, z_case + ch * 0.48),
                                       rot_euler=(0, 0, 0.22), mat=fil_d, thickness=0.0016))
        he_top = make_hebrew_banner_material("FM_SeferTop", "שמע ישראל", bg_rgb=(218, 178, 76), ink_rgb=(36, 22, 8), font_size=90)
        objs.append(make_textured_quad("SeferTopBand", r * 1.65, ch * 0.11,
                                       center=(0, y0 - r * 1.06, z_case + ch * 0.90), mat=he_top, thickness=0.0022))
    else:  # sefer_torah (closed cylindrical ornate Torah with golden crown + Star of David 'ש'!)
        objs.append(make_star_of_david("SeferStar", radius=r * 0.72, thickness=0.006,
                                       center=(0, y0 - r - 0.003, z_case + ch * 0.46), mat=mats["gold_polished"], ring=True))
        he_s = make_hebrew_banner_material("FM_SeferTorahHe", "תורה", bg_rgb=(218, 178, 76), ink_rgb=(36, 22, 8), font_size=112)
        objs.append(make_textured_quad("SeferCrownBanner", r * 1.4, ch * 0.14,
                                       center=(0, y0 - r - 0.003, z_case + ch * 0.78), mat=he_s, thickness=0.0025))
    return objs


# =====================================================================
# 15 & 17. G040 (RIMON KIDDUSH CUP) & G100 (DOVE KIDDUSH CUP + LID)
# =====================================================================
def build_kiddush_cup(mats, is_dove=False):
    objs = []
    if is_dove:
        objs_p, z0 = make_plinth("DoveCupBase", w=0.095, d=0.095, h=0.020, mats=mats,
                                 stone_key="beige_marble", feet=True, stepped=False, hebrew_text="שבת שלום")
        objs.extend(objs_p)
        cx_cup = -0.024
    else:
        objs_p, z0 = make_plinth("RimonBase", w=0.085, d=0.085, h=0.028, mats=mats,
                                 stone_key="black_granite", feet=True, stepped=False, sig_text="Frank Meisler")
        objs.extend(objs_p)
        cx_cup = 0.0

    # Sculpted Silver & Gold Goblet Foot, Stem & Cup!
    foot_prof = [
        (0.032, 0.0), (0.031, 0.004), (0.022, 0.012), (0.009, 0.022),
        (0.007, 0.044), (0.012, 0.050), (0.008, 0.056), (0.016, 0.068)
    ]
    objs.append(make_lathe("CupStem", foot_prof, segments=32, center=(cx_cup, 0, z0), mat=mats["silver"], smooth=True))
    objs.append(make_lathe("CupFootGold", [(0.0325, 0), (0.0335, 0.0025), (0.031, 0.005)],
                           segments=32, center=(cx_cup, 0, z0 + 0.001), mat=mats["gold"]))

    if is_dove:
        # Authentic HEXAGONAL faceted chalice bowl (6 clean flat faces!) with gleaming gold interior & filigree collar!
        bowl_outer = [(0.014, 0.0), (0.026, 0.014), (0.033, 0.044), (0.039, 0.072), (0.037, 0.074)]
        bowl_inner = [(0.034, 0.074), (0.029, 0.044), (0.019, 0.014), (0.0, 0.010)]
        objs.append(make_lathe("DoveBowlOut", bowl_outer, segments=6, center=(cx_cup, 0, z0 + 0.065),
                               mat=mats["silver"], smooth=False, cap_top=False))
        objs.append(make_lathe("DoveBowlIn", list(reversed(bowl_inner)), segments=6, center=(cx_cup, 0, z0 + 0.065),
                               mat=mats["gold_polished"], smooth=False, cap_bottom=True))
        objs.append(make_lathe("DoveBowlGoldRim", [(0.036, 0), (0.040, 0.003), (0.037, 0.007)],
                               segments=6, center=(cx_cup, 0, z0 + 0.132), mat=mats["gold"]))
        bm_gr = bmesh.new()
        for row, cnt in [(0, 3), (1, 3), (2, 2), (3, 1)]:
            for k in range(cnt):
                ox = (k - (cnt - 1) * 0.5) * 0.0055
                add_ellipsoid(bm_gr, (cx_cup + ox, -0.031, z0 + 0.114 - row * 0.0052), (0.0034, 0.0034, 0.0034), u_seg=8, v_seg=6)
        objs.append(new_mesh_obj("DoveCupGrapes", bm_gr, mat=mats["gold"], smooth=True))

        # Separate hexagonal silver-tiled domed Dove Lid resting CLEANLY BESIDE the marble base (zero overlap!)
        lid_x = 0.088
        fil_l = make_filigree_metal_material("FM_DoveLid", base_rgb=(218, 214, 206), dark_rgb=(96, 90, 82), pattern="stone")
        objs.append(make_lathe("DoveLid", [(0.038, 0.0), (0.036, 0.010), (0.024, 0.026), (0.008, 0.038), (0.0, 0.040)],
                               segments=6, center=(lid_x, -0.006, 0.0), mat=fil_l, smooth=False))
        objs.append(make_lathe("DoveLidRim", [(0.0375, 0), (0.040, 0.002), (0.038, 0.005)],
                               segments=6, center=(lid_x, -0.006, 0.0), mat=mats["gold_antique"]))
        objs.append(make_dove("DoveLidBird", 0.024, (lid_x, -0.006, 0.046), mats["gold_polished"], flip_x=False))
    else:
        bowl_outer = [(0.014, 0.0), (0.029, 0.014), (0.036, 0.036), (0.034, 0.058), (0.037, 0.068), (0.035, 0.070)]
        bowl_inner = [(0.033, 0.070), (0.030, 0.054), (0.031, 0.034), (0.020, 0.012), (0.0, 0.008)]
        objs.append(make_lathe("RimonBowlOut", bowl_outer, segments=32, center=(cx_cup, 0, z0 + 0.064),
                               mat=mats["silver"], smooth=True, cap_top=False))
        objs.append(make_lathe("RimonBowlIn", list(reversed(bowl_inner)), segments=32, center=(cx_cup, 0, z0 + 0.064),
                               mat=mats["gold_polished"], smooth=True, cap_bottom=True))
        objs.append(make_lathe("RimonGoldRim", [(0.034, 0), (0.038, 0.004), (0.034, 0.008)],
                               segments=32, center=(cx_cup, 0, z0 + 0.128), mat=mats["gold_polished"]))
        # Hebrew 'קידוש' silver-and-gold filigree frieze band around upper bowl!
        kid_m = make_hebrew_banner_material("FM_RimonKid", "קידוש  בורא פרי הגפן  קידוש",
                                            bg_rgb=(196, 192, 184), ink_rgb=(42, 30, 14), font_size=62)
        objs.append(make_uv_cylinder("RimonFrieze", radius=0.0356, height=0.016, center=(cx_cup, 0, z0 + 0.118),
                                     segs=32, mat=kid_m, u_span=1.0, v_span=1.0))
        # Subtle nestled cobalt lapis cabochons around mid bowl (proportioned like G040/00.jpg!)
        for k in range(4):
            ang = (k / 4.0) * math.tau
            lx, ly = cx_cup + math.sin(ang) * 0.0348, -math.cos(ang) * 0.0348
            objs.extend(make_lapis_cabochon(f"RimonLapis_{k}", 0.0040, 0.0040, 0.0032, (lx, ly, z0 + 0.096), mats["lapis"], mats["gold"]))
    return objs


# =====================================================================
# 16. G050 — DRADLE (Tilted Pomegranate Dreidel with clean letters BELOW band & resting brass cup!)
# =====================================================================
def build_g050_dradle(mats):
    objs = []
    objs_p, z0 = make_plinth("DradleBase", w=0.074, d=0.074, h=0.030, mats=mats,
                             stone_key="black_granite", feet=False, stepped=False, sig_text="Frank Meisler")
    objs.extend(objs_p)
    # Brass resting swivel pedestal cup cleanly supporting the tilted dreidel point!
    objs.append(make_lathe("DrRestCup", [(0.011, 0), (0.008, 0.004), (0.010, 0.009), (0.004, 0.010)],
                           segments=22, center=(0.004, 0.0, z0), mat=mats["gold_antique"]))

    parts = []
    dr_prof = [
        (0.0, 0.0), (0.006, 0.008), (0.022, 0.022), (0.034, 0.044),
        (0.036, 0.056), (0.031, 0.072), (0.016, 0.084), (0.008, 0.088)
    ]
    parts.append(make_lathe("DrBody", dr_prof, segments=32, center=(0, 0, 0), mat=mats["silver"], smooth=True))
    stem_prof = [(0.008, 0.0), (0.006, 0.012), (0.013, 0.024), (0.011, 0.028), (0.005, 0.026)]
    parts.append(make_lathe("DrStem", stem_prof, segments=24, center=(0, 0, 0.086), mat=mats["gold"]))
    # Golden filigree equatorial band at z=0.058 + 4 crisp Hebrew letters cleanly BELOW band at z=0.039 (ZERO overlap!)
    fil_g = make_filigree_metal_material("FM_DrFil", base_rgb=(224, 186, 84), dark_rgb=(36, 26, 12), pattern="arabesque")
    parts.append(make_lathe("DrEqBand", [(0.0345, -0.005), (0.0382, 0.0), (0.0345, 0.005)],
                            segments=32, center=(0, 0, 0.058), mat=fil_g))
    for k, ch in enumerate(["נ", "ג", "ה", "פ"]):
        ang = (k / 4.0) * math.tau
        lx, ly = math.sin(ang) * 0.0325, -math.cos(ang) * 0.0325
        lmat = make_hebrew_banner_material(f"FM_Dr_{k}", ch, bg_rgb=(218, 214, 208), ink_rgb=(24, 18, 12), font_size=220, border=False, square=True)
        parts.append(make_textured_quad(f"DrLet_{k}", 0.015, 0.015, center=(lx, ly, 0.039),
                                        rot_euler=(0.30, 0, ang), mat=lmat, thickness=0.003))
        ang2 = ang + math.pi / 4.0
        parts.extend(make_lapis_cabochon(f"DrLapis_{k}", 0.0042, 0.0042, 0.0040,
                                         (math.sin(ang2) * 0.031, -math.cos(ang2) * 0.031, 0.070), mats["lapis"], mats["gold"]))

    dr = join_objects(parts, name="DradleSpin")
    dr.rotation_euler = Euler((0.0, -0.40, 0.0))  # Tilted left like G050/00.jpg!
    dr.location = Vector((0.004, 0.0, z0 + 0.006))
    objs.append(dr)
    return objs


# =====================================================================
# 19. L180 — SIMCHAT TORAH PLAQUE (Oval Filigree Medallion + Jerusalem Crown + Dancers!)
# =====================================================================
def build_l180_simchat_torah(mats):
    objs = []
    objs_p, z0 = make_plinth("STBase", w=0.145, d=0.088, h=0.026, mats=mats,
                             stone_key="black_granite", feet=False, stepped=False, sig_text="Frank Meisler")
    objs.extend(objs_p)

    # Large oval hollow silver & gold filigree medallion wreath rising from base
    cx, cz = 0.0, z0 + 0.118
    rx, rz = 0.088, 0.112
    fil_g = make_filigree_metal_material("FM_STFil", base_rgb=(220, 184, 86), dark_rgb=(44, 34, 18), pattern="arabesque")
    bm_rim = bmesh.new()
    segs = 44
    fo, fi, bo, bi = [], [], [], []
    for i in range(segs):
        a = (i / segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        fo.append(bm_rim.verts.new((ca * rx, -0.014, cz + sa * rz)))
        fi.append(bm_rim.verts.new((ca * rx * 0.78, -0.014, cz + sa * rz * 0.78)))
        bo.append(bm_rim.verts.new((ca * rx,  0.014, cz + sa * rz)))
        bi.append(bm_rim.verts.new((ca * rx * 0.78,  0.014, cz + sa * rz * 0.78)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_rim.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
        bm_rim.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
        bm_rim.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
        bm_rim.faces.new((bi[i], fi[i], fi[ni], bi[ni]))
    objs.append(new_mesh_obj("STOvalFrame", bm_rim, mat=mats["silver"], smooth=True))

    # Recessed arabesque backing disc inside the oval medallion
    back_pts = [(math.cos(i / 36.0 * math.tau) * rx * 0.80, cz + math.sin(i / 36.0 * math.tau) * rz * 0.80) for i in range(36)]
    objs.append(make_extruded_poly("STBackDisc", back_pts, 0.008, plane="XZ", offset_axis=0.006,
                                   bevel=0.001, mat=fil_g, smooth=True, uv_scale=12.0))

    # Multi-turret Jerusalem Skyline & Golden Dome crowning top of oval!
    objs.extend(make_jerusalem_skyline_crown("STCrown", rx * 1.45, 0.0, cz + rz * 0.86, mats, central_dome_r=0.022))

    # Joyful sculpted dancing Simchat Torah figures (dancer holding golden Torah scroll + klezmer musician!)
    objs.extend(make_sculpted_figure("STDancer1", 0.145, (0.014, -0.008, z0 + 0.022), mats,
                                     coat_mat_key="silver", accent_mat_key="gold", hat_style="fedora", beard=True, pose="dancing"))
    objs.extend(make_sculpted_figure("STDancer2", 0.132, (-0.036, -0.008, z0 + 0.022), mats,
                                     coat_mat_key="silver_satin", accent_mat_key="gold_antique", hat_style="kippah", beard=True, pose="dancing"))
    # Slender twin-roller golden miniature Torah scroll + bottom 'שמחת תורה' golden ribbon!
    for sx in (-0.008, 0.008):
        objs.append(make_lathe(f"STTorahR_{sx:.3f}", [(0.0045, 0), (0.0045, 0.056), (0.007, 0.060), (0.0, 0.070)],
                               segments=14, center=(0.022 + sx, -0.022, z0 + 0.076), rot_euler=(0.0, 0.22, 0.0), mat=mats["gold_polished"]))
    st_mat = make_hebrew_banner_material("FM_STBanner", "שמחת תורה", bg_rgb=(218, 178, 76), ink_rgb=(32, 18, 8), font_size=92)
    objs.append(make_textured_quad("STBotRibbon", 0.115, 0.020, center=(0, -0.016, z0 + 0.014), mat=st_mat, thickness=0.0028))
    return objs


SPECS = {
    "A110": {"dims": {"height": 38.0, "width": 19.0, "length": 19.0}, "fn": build_a110_kaliningrad},
    "B260": {"dims": {"height": 41.0, "width": 35.0, "length": 11.0}, "fn": lambda m: build_noahs_ark(m, True)},
    "B340": {"dims": {"height": 48.0, "width": 31.5, "length": 12.0}, "fn": lambda m: build_cabinet_diorama(m, "wedding")},
    "B360": {"dims": {"height": 42.0, "width": 21.0, "length": 16.0}, "fn": lambda m: build_cabinet_diorama(m, "torah_shrine")},
    "B400": {"dims": {"height": 36.0, "width": 28.0, "length": 16.0}, "fn": lambda m: build_cabinet_diorama(m, "passover")},
    "B420": {"dims": {"height": 21.0, "width": 22.0, "length": 9.5},  "fn": build_b420_acacia},
    "B460": {"dims": {"height": 46.0, "width": 30.0, "length": 22.0}, "fn": build_b460_pentateuch},
    "C110": {"dims": {"height": 6.5,  "width": 4.0,  "length": 1.8},  "fn": lambda m: build_hamsa_hai(m, False)},
    "C111": {"dims": {"height": 11.0, "width": 6.5,  "length": 5.5},  "fn": lambda m: build_hamsa_hai(m, True)},
    "E090": {"dims": {"height": 29.0, "width": 14.0, "length": 11.0}, "fn": lambda m: build_ketubah_case(m, False)},
    "E120": {"dims": {"height": 38.0, "width": 21.0, "length": 11.0}, "fn": lambda m: build_ketubah_case(m, True)},
    "E140": {"dims": {"height": 25.0, "width": 11.0, "length": 8.0},  "fn": lambda m: build_sefer_case(m, "bar_mitzvah")},
    "E150": {"dims": {"height": 25.0, "width": 11.0, "length": 8.0},  "fn": lambda m: build_sefer_case(m, "sefer_torah")},
    "E160": {"dims": {"height": 19.0, "width": 7.0,  "length": 10.0}, "fn": lambda m: build_sefer_case(m, "shadai")},
    "G040": {"dims": {"height": 16.0, "width": 8.5,  "length": 8.5},  "fn": lambda m: build_kiddush_cup(m, False)},
    "G050": {"dims": {"height": 13.0, "width": 7.0,  "length": 7.0},  "fn": build_g050_dradle},
    "G100": {"dims": {"height": 17.0, "width": 12.5, "length": 8.5},  "fn": lambda m: build_kiddush_cup(m, True)},
    "L130": {"dims": {"height": 25.0, "width": 22.0, "length": 9.0},  "fn": lambda m: build_noahs_ark(m, False)},
    "L180": {"dims": {"height": 26.0, "width": 22.0, "length": 9.0},  "fn": build_l180_simchat_torah},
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
    join_objects(objs, name=f"Artifact_{sku}")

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
        spec["dims"], preserve_aspect=True
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
