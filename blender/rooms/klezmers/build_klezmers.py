"""
Bespoke Blender model builders for ALL 23 unique SKUs in Room 10: KLEZMERS (46 catalog pieces).

Modeled directly from frank-meisler.com photography:
  A080   : CHASSIDIC DANCER — leaping silver & gold dancer kicking leg forward & blowing golden clarinet!
  A230   : CHASSIDIC FIDDLER — silver & gold standing Chassidic violinist with miniature golden violin case!
  A235   : CHASSIDIC FIDDLER (BRONZE) — rich patinated bronze standing violinist with bronze violin case!
  A310   : CHASSID IN ACTION — hilarious acrobatic upside-down Klezmer handstanding on a golden cafe stool blowing trumpet!
  B280   : SPECIAL MUSICIANS — monumental emerald-marble stacked acrobatic duo (drummer-trumpeter + fiddler atop shoulders)!
  B280-1 : SPECIAL MUSICIAN — emerald-marble solo acrobatic trumpeter perched joyfully atop bass drum!
  S01A   : ORCH. FIDDLER — classic Klezmer orchestra violinist + golden violin case!
  S02A   : ORCH. SAXOPHONIST — Klezmer blowing gleaming curved golden saxophone!
  S03A   : ORCH. TROMBONIST — shtreimel Klezmer extending long golden slide-trombone!
  S04A   : ORCH. CONTRABASS PLAYER — Klezmer standing beside tall curved golden double-bass!
  S05A   : ORCH. ACCORDIONIST — joyful bearded Klezmer squeezing pleated golden-silver bellows accordion + case!
  S06A   : ORCH. DRUMMER — Klezmer carrying giant engraved marching bass drum & top gold cymbal + mallet!
  S07A   : ORCH. PIANIST — seated concert Klezmer on golden swivel stool playing upright pewter piano with gold keys & violin!
  S08A   : ORCH. BALALAIKA PLAYER — dancing Klezmer balancing on wine barrel strumming triangular golden balalaika!
  S09A   : FLAUTIST — bronze-coat Klezmer playing horizontal silver/gold transverse flute!
  S09A-1 : ORCH. FLUTE PLAYER — dark-coat shtreimel Klezmer playing long angled golden flute!
  S11A   : PHILHARMONIC TROMBONIST — green round marble, swallowtail tuxedo trombonist + golden music stand!
  S12A   : PHILHARMONIC VIOLINIST — green round marble, swallowtail tuxedo violinist + golden music stand!
  S13A   : ORCH. GUITARIST — fedora Klezmer balancing on speaker amp jamming on golden electric guitar!
  S14A   : ORCH. SOUSAPHONE — Klezmer coiled inside giant gleaming brass-gold marching sousaphone!
  S15A   : ORCH. PERCUSSIONIST — beaming Klezmer behind full 3-piece drum kit ('THE KLEZMERS') + cymbal stand!
  S16A   : ORCH. CLARINETIST — Klezmer in cap playing vertical golden-keyed clarinet!
  S17A   : ORCH. TRUMPET PLAYER — shtreimel Klezmer blowing horizontal golden 3-valve trumpet!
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
    make_lathe,
    make_extruded_poly,
    make_textured_quad,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_plinth,
    make_sculpted_figure,
    make_string_instrument,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/klezmers"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/klezmers"
GLB_BASE = "/workspace/models/klezmers"


# =====================================================================
# Shared Bespoke Instrument Helpers
# =====================================================================
def _make_trumpet(name, length, center, rot_euler, mat):
    L = length
    obj = make_lathe(name, [
        (L * 0.04, 0.0), (L * 0.025, L * 0.08), (L * 0.032, L * 0.65),
        (L * 0.065, L * 0.86), (L * 0.16, L * 1.00), (L * 0.14, L * 1.01),
    ], segments=18, center=center, rot_euler=rot_euler, mat=mat, smooth=True)
    return [obj]


def _make_saxophone(name, scale, center, rot_euler, mat):
    s = scale
    bm = bmesh.new()
    # Iconic J-curved brass saxophone neck, body tube, lower U-bow & upturned flared bell!
    loft_tube(bm, [
        ((-s * 0.14, -s * 0.18,  s * 0.44), s * 0.028, s * 0.028),
        (( 0.00,     -s * 0.06,  s * 0.40), s * 0.036, s * 0.036),
        (( 0.00,      0.00,      s * 0.04), s * 0.056, s * 0.056),
        (( 0.00,     -s * 0.06, -s * 0.34), s * 0.072, s * 0.072),
        (( 0.00,     -s * 0.22, -s * 0.38), s * 0.078, s * 0.078),
        (( 0.00,     -s * 0.30, -s * 0.14), s * 0.105, s * 0.105),
        (( 0.00,     -s * 0.34,  s * 0.04), s * 0.165, s * 0.165),
    ], segs=14)
    mat_t = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat_t, verts=bm.verts)
    return [new_mesh_obj(name, bm, mat=mat, smooth=True)]


def _make_trombone(name, length, center, rot_euler, mat):
    L = length
    bm = bmesh.new()
    # Upper bell tube + parallel lower slide loop!
    loft_tube(bm, [
        ((-L * 0.35, 0,  L * 0.032), L * 0.014, L * 0.014),
        (( L * 0.16, 0,  L * 0.032), L * 0.018, L * 0.018),
        (( L * 0.32, 0,  L * 0.032), L * 0.068, L * 0.068),
    ], segs=14)
    loft_tube(bm, [
        ((-L * 0.35, 0,  L * 0.032), L * 0.014, L * 0.014),
        ((-L * 0.38, 0,  0.000),     L * 0.014, L * 0.014),
        ((-L * 0.32, 0, -L * 0.032), L * 0.013, L * 0.013),
        (( L * 0.52, 0, -L * 0.032), L * 0.013, L * 0.013),
        (( L * 0.55, 0, -L * 0.006), L * 0.013, L * 0.013),
        (( L * 0.00, 0,  0.000),     L * 0.013, L * 0.013),
    ], segs=10)
    mat_t = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat_t, verts=bm.verts)
    return [new_mesh_obj(name, bm, mat=mat, smooth=True)]


def _make_music_stand(name, x, y, z0, height, mat):
    objs = []
    objs.append(make_lathe(f"{name}_Pole", [(0.015, 0), (0.012, 0.004), (0.0022, 0.008), (0.0022, height)],
                           segments=14, center=(x, y, z0), mat=mat))
    objs.append(make_beveled_box(f"{name}_Desk", (0.032, 0.003, 0.024), (x, y, z0 + height),
                                 bevel=0.0006, rot_euler=(0.55, 0, 0.25), mat=mat))
    return objs


def _make_round_green_base(name, radius, h, mats):
    objs = []
    objs.append(make_lathe(f"{name}_Green", [(radius, 0), (radius, h * 0.72), (radius * 0.92, h), (0.0, h)],
                           segments=32, center=(0, 0, 0), mat=mats["green_marble"], smooth=True))
    return objs, h


# =====================================================================
# 1. A080 — CHASSIDIC DANCER (Silver & Gold Clarinet Dancer!)
# =====================================================================
def build_a080_chassidic_dancer_silver(mats):
    objs, z0 = make_plinth("A080SBase", w=0.14, d=0.14, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A080SDancer", height=0.335, base_center=(0.006, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, pose="dancing", vest_style="lapel",
        torso_lean=(0.06, -0.08), head_tilt=(0.06, -0.10, 0.16),
        left_arm_pts=[((-0.038, 0, 0.232), 0.014, 0.014), ((-0.066, -0.042, 0.244), 0.012, 0.012), ((-0.050, -0.064, 0.264), 0.011, 0.011)],
        right_arm_pts=[((0.038, 0, 0.232), 0.014, 0.014), ((0.078, -0.015, 0.285), 0.012, 0.012), ((0.088, -0.010, 0.342), 0.011, 0.011)],
    ))
    objs.append(make_lathe("A080SClar", [(0.004, 0), (0.006, 0.102), (0.014, 0.122), (0.012, 0.125)],
                           segments=16, center=(-0.024, -0.034, z0 + 0.282),
                           rot_euler=(0.10, -1.78, 0.35), mat=mats["gold"]))
    return objs


# =====================================================================
# 2-3. A230 (CHASSIDIC FIDDLER Silver) & A235 (CHASSIDIC FIDDLER Bronze)
# =====================================================================
def _build_standing_fiddler(prefix, height, mats, is_bronze=False):
    stone = "grey_granite" if is_bronze else "black_granite"
    coat = "bronze_rich" if is_bronze else "silver"
    acc = "bronze_highlight" if is_bronze else "gold"
    face = "bronze_highlight" if is_bronze else "silver_satin"
    hat = "bronze_dark"
    bw = height * 0.44
    objs, z0 = make_plinth(f"{prefix}Base", w=bw, d=bw * 0.82, h=height * 0.085, mats=mats, stone_key=stone, sig_text="Frank Meisler")
    fh = height * 0.90
    objs.extend(make_sculpted_figure(
        f"{prefix}Fig", height=fh, base_center=(-bw * 0.08, 0.0, z0), mats=mats,
        coat_mat_key=coat, accent_mat_key=acc, face_mat_key=face,
        hat_mat_key=hat, hat_style="cap", beard=True, pose="standing", vest_style="lapel",
        head_tilt=(0.10, 0.24, -0.15), torso_lean=(0.06, 0.06),
        left_arm_pts=[((-fh * 0.11, 0, fh * 0.68), fh * 0.036, fh * 0.036), ((-fh * 0.18, -fh * 0.10, fh * 0.62), fh * 0.032, fh * 0.032), ((-fh * 0.08, -fh * 0.18, fh * 0.66), fh * 0.028, fh * 0.028)],
        right_arm_pts=[((fh * 0.11, 0, fh * 0.68), fh * 0.036, fh * 0.036), ((fh * 0.18, -fh * 0.14, fh * 0.66), fh * 0.032, fh * 0.032), ((fh * 0.22, -fh * 0.22, fh * 0.72), fh * 0.028, fh * 0.028)],
    ))
    objs.extend(make_string_instrument(
        f"{prefix}Violin", body_len=fh * 0.28,
        center=(fh * 0.11, -fh * 0.15, z0 + fh * 0.72),
        rot_euler=(0.30, 1.82, -0.30), body_mat=mats[acc], dark_mat=mats[hat]
    ))
    objs.append(make_beveled_box(f"{prefix}Bow", (fh * 0.44, fh * 0.012, fh * 0.012), (fh * 0.04, -fh * 0.20, z0 + fh * 0.72),
                                 bevel=0.0008, rot_euler=(0, 0.22, -0.22), mat=mats[acc]))
    # Miniature violin case resting at his right foot!
    objs.append(make_beveled_box(f"{prefix}Case", (bw * 0.34, bw * 0.18, bw * 0.10), (bw * 0.22, -bw * 0.16, z0 + bw * 0.05),
                                 bevel=0.002, rot_euler=(0, 0, 0.45), mat=mats[acc]))
    return objs


def build_a230_fiddler_silver(mats):
    return _build_standing_fiddler("A230", 0.35, mats, is_bronze=False)


def build_a235_fiddler_bronze(mats):
    return _build_standing_fiddler("A235", 0.35, mats, is_bronze=True)


# =====================================================================
# 4. A310 — CHASSID IN ACTION (Acrobatic Upside-Down Handstand on Stool Blowing Trumpet!)
# =====================================================================
def build_a310_chassid_in_action(mats):
    objs, z0 = make_plinth("A310Base", w=0.16, d=0.12, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Classic ornate bentwood golden cafe stool!
    objs.append(make_lathe("A310StoolTop", [(0.044, 0), (0.044, 0.009), (0.0, 0.010)], segments=22,
                           center=(0, 0, z0 + 0.068), mat=mats["gold"]))
    for i in range(4):
        a = i * math.pi * 0.5 + math.pi * 0.25
        bm_l = bmesh.new()
        loft_tube(bm_l, [((math.cos(a) * 0.032, math.sin(a) * 0.032, z0 + 0.070), 0.004, 0.004),
                         ((math.cos(a) * 0.042, math.sin(a) * 0.042, z0), 0.0038, 0.0038)], segs=8)
        objs.append(new_mesh_obj(f"A310Leg{i}", bm_l, mat=mats["gold"], smooth=True))

    # Hilarious upside-down acrobatic Klezmer balancing on one arm atop the golden stool, boots kicking skyward!
    fig_objs = make_sculpted_figure(
        "A310Acrobat", height=0.250, base_center=(0.0, 0.0, 0.0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="cap", beard=True, pose="dancing", vest_style="lapel",
        left_arm_pts=[((-0.028, 0, 0.172), 0.011, 0.011), ((-0.014, 0, 0.238), 0.010, 0.010), ((0.0, 0, 0.275), 0.009, 0.009)],
        right_arm_pts=[((0.028, 0, 0.172), 0.011, 0.011), ((0.052, -0.022, 0.200), 0.010, 0.010), ((0.032, -0.038, 0.215), 0.009, 0.009)],
    )
    # Flip upside-down (180 deg around X) and perch hand solidly onto stool top at z0 + 0.078!
    mat_flip = Matrix.Translation(Vector((0.0, 0.0, z0 + 0.345))) @ Euler((math.pi, 0.18, 0.25)).to_matrix().to_4x4()
    for fo in fig_objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(fo.data)
        bmesh.ops.transform(bm_t, matrix=mat_flip, verts=bm_t.verts)
        bm_t.to_mesh(fo.data)
        bm_t.free()
        objs.append(fo)
    # Golden trumpet mouthpiece plugged directly into his upside-down mouth!
    objs.extend(_make_trumpet("A310Trumpet", 0.085, (-0.004, -0.026, z0 + 0.138), (0, math.pi / 2 + 0.12, 0.15), mats["gold"]))
    return objs


# =====================================================================
# 5-6. B280 (SPECIAL MUSICIANS Stacked Duo) & B280-1 (SPECIAL MUSICIAN Solo on Drum)
# =====================================================================
def _make_crisp_drum(name, radius, depth, center, rot_euler, body_mat, rim_mat, head_mat=None):
    """Crisp cylindrical bass drum with sharp flat drumheads (zero pillow shading!)."""
    r, d = radius, depth
    prof = [(0.0, 0.0), (r * 0.94, 0.0), (r, 0.002), (r, d - 0.002), (r * 0.94, d), (0.0, d)]
    out = [make_lathe(f"{name}_Shell", prof, segments=28, center=center, rot_euler=rot_euler, mat=body_mat, smooth=False)]
    # Twin raised gleaming golden tension hoops framing front & back rims!
    for end_z in (0.002, d - 0.006):
        rp = [(r * 0.96, end_z), (r * 1.05, end_z), (r * 1.05, end_z + 0.005), (r * 0.96, end_z + 0.005)]
        out.append(make_lathe(f"{name}_Rim_{end_z:.3f}", rp, segments=28, center=center, rot_euler=rot_euler, mat=rim_mat, smooth=False))
    if head_mat is not None:
        hp = [(0.0, -0.0015), (r * 0.90, -0.0015), (r * 0.90, 0.001), (0.0, 0.001)]
        out.append(make_lathe(f"{name}_Head", hp, segments=28, center=center, rot_euler=rot_euler, mat=head_mat, smooth=False))
    return out


def _build_b280_stack(prefix, mats, with_top_fiddler=True):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.23, d=0.19, h=0.042, mats=mats, stone_key="green_marble", stepped=True, sig_text=None)
    # Crisp flat-headed silver & gold marching bass drum resting solidly on the emerald marble!
    objs.extend(_make_crisp_drum(f"{prefix}Drum", 0.052, 0.064, (0.016, -0.032, z0 + 0.052),
                                 (math.pi / 2, 0, 0.25), mats["bronze_dark"], mats["gold"], mats["silver_satin"]))

    # Lower acrobatic dark-bronze musician crouching/balancing joyfully on the bass drum blowing golden trumpet!
    objs.extend(make_sculpted_figure(
        f"{prefix}LowMus", height=0.330, base_center=(-0.010, 0.008, z0 + 0.088), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="top_hat", beard=True, pose="dancing", vest_style="lapel",
        left_arm_pts=[((-0.038, 0, 0.228), 0.014, 0.014), ((-0.078, -0.025, 0.195), 0.012, 0.012), ((-0.072, -0.045, 0.160), 0.011, 0.011)],
    ))
    objs.extend(_make_trumpet(f"{prefix}LowTr", 0.115, (-0.080, -0.048, z0 + 0.245), (0, -math.pi / 2 - 0.15, -0.2), mats["gold"]))

    if with_top_fiddler:
        # Second tall silver-and-gold Klezmer standing right on the lower musician's shoulders playing violin!
        objs.extend(make_sculpted_figure(
            f"{prefix}TopMus", height=0.310, base_center=(-0.005, 0.008, z0 + 0.390), mats=mats,
            coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
            hat_mat_key="bronze_dark", hat_style="cap", beard=True, pose="standing", vest_style="lapel",
            head_tilt=(0.08, 0.22, -0.10),
            left_arm_pts=[((-0.036, 0, 0.214), 0.012, 0.012), ((-0.062, -0.036, 0.196), 0.011, 0.011), ((-0.022, -0.056, 0.210), 0.010, 0.010)],
            right_arm_pts=[((0.036, 0, 0.214), 0.012, 0.012), ((0.062, -0.040, 0.204), 0.011, 0.011), ((0.066, -0.068, 0.222), 0.010, 0.010)],
        ))
        objs.extend(make_string_instrument(
            f"{prefix}TopViolin", body_len=0.088, center=(0.038, -0.048, z0 + 0.618),
            rot_euler=(0.30, 1.85, -0.28), body_mat=mats["gold"], dark_mat=mats["bronze_dark"]
        ))
        objs.append(make_beveled_box(f"{prefix}TopBow", (0.145, 0.004, 0.004), (0.016, -0.066, z0 + 0.616),
                                     bevel=0.0008, rot_euler=(0, 0.22, -0.20), mat=mats["gold"]))
    return objs


def build_b280_special_musicians(mats):
    return _build_b280_stack("B280", mats, with_top_fiddler=True)


def build_b280_1_special_musician(mats):
    return _build_b280_stack("B280_1", mats, with_top_fiddler=False)


# =====================================================================
# 7. S01A — ORCH. FIDDLER
# =====================================================================
def build_s01a_orch_fiddler(mats):
    return _build_standing_fiddler("S01A", 0.155, mats, is_bronze=False)


# =====================================================================
# 8. S02A — ORCH. SAXOPHONIST
# =====================================================================
def build_s02a_saxophonist(mats):
    objs, z0 = make_plinth("S02ABase", w=0.082, d=0.072, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S02AFig", height=0.132, base_center=(-0.004, 0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.015, 0, 0.090), 0.006, 0.006), ((-0.012, -0.018, 0.074), 0.0055, 0.0055), ((0.010, -0.028, 0.076), 0.005, 0.005)],
        right_arm_pts=[((0.015, 0, 0.090), 0.006, 0.006), ((0.024, -0.014, 0.068), 0.0055, 0.0055), ((0.018, -0.028, 0.062), 0.005, 0.005)],
    ))
    objs.extend(_make_saxophone("S02ASax", 0.078, (0.018, -0.024, z0 + 0.072), (0.0, 0.15, -0.55), mats["gold"]))
    return objs


# =====================================================================
# 9. S03A — ORCH. TROMBONIST
# =====================================================================
def build_s03a_trombonist(mats):
    objs, z0 = make_plinth("S03ABase", w=0.082, d=0.072, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S03AFig", height=0.132, base_center=(-0.008, 0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.015, 0, 0.090), 0.006, 0.006), ((-0.006, -0.022, 0.102), 0.0055, 0.0055), ((0.010, -0.026, 0.112), 0.005, 0.005)],
        right_arm_pts=[((0.015, 0, 0.090), 0.006, 0.006), ((0.028, -0.020, 0.098), 0.0055, 0.0055), ((0.036, -0.026, 0.114), 0.005, 0.005)],
    ))
    objs.extend(_make_trombone("S03ATrom", 0.112, (0.028, -0.022, z0 + 0.116), (0.0, -0.24, 0.18), mats["gold"]))
    return objs


# =====================================================================
# 10. S04A — ORCH. CONTRABASS PLAYER
# =====================================================================
def build_s04a_contrabass(mats):
    objs, z0 = make_plinth("S04ABase", w=0.090, d=0.080, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S04AFig", height=0.145, base_center=(-0.014, 0.004, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="fedora", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.100), 0.006, 0.006), ((-0.024, -0.018, 0.082), 0.0055, 0.0055), ((-0.004, -0.028, 0.072), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.100), 0.006, 0.006), ((0.028, -0.014, 0.115), 0.0055, 0.0055), ((0.026, -0.020, 0.128), 0.005, 0.005)],
    ))
    objs.extend(make_string_instrument(
        "S04ABass", body_len=0.098, center=(0.022, -0.016, z0 + 0.068),
        rot_euler=(0.06, -0.10, -0.18), body_mat=mats["gold"], dark_mat=mats["bronze_dark"], is_cello=True
    ))
    objs.append(make_beveled_box("S04ABow", (0.082, 0.0028, 0.0028), (0.010, -0.032, z0 + 0.072),
                                 bevel=0.0005, rot_euler=(0, 0.12, -0.15), mat=mats["silver"]))
    return objs


# =====================================================================
# 11. S05A — ORCH. ACCORDIONIST
# =====================================================================
def build_s05a_accordionist(mats):
    objs, z0 = make_plinth("S05ABase", w=0.098, d=0.080, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S05AFig", height=0.145, base_center=(0.004, 0.004, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.100), 0.006, 0.006), ((-0.028, -0.016, 0.086), 0.0055, 0.0055), ((-0.012, -0.028, 0.088), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.100), 0.006, 0.006), ((0.032, -0.018, 0.080), 0.0055, 0.0055), ((0.024, -0.030, 0.078), 0.005, 0.005)],
    ))
    # Sculpted pleated bellows accordion (5 angled gold/silver folds + white/silver piano key block!)
    for k in range(5):
        ox = -0.012 + k * 0.009
        oz = 0.088 - k * 0.003
        objs.append(make_beveled_box(f"S05AAcc_{k}", (0.0065, 0.022, 0.036), (ox, -0.030, z0 + oz),
                                     bevel=0.001, rot_euler=(0, 0.28, -0.18), mat=mats["gold" if k % 2 == 0 else "bronze_rich"]))
    objs.append(make_beveled_box("S05AAccKeys", (0.008, 0.024, 0.040), (-0.018, -0.032, z0 + 0.090),
                                 bevel=0.0012, rot_euler=(0, 0.28, -0.18), mat=mats["silver"]))
    objs.append(make_beveled_box("S05ACase", (0.032, 0.022, 0.014), (-0.030, -0.020, z0 + 0.007),
                                 bevel=0.002, rot_euler=(0, 0, 0.25), mat=mats["silver"]))
    return objs


# =====================================================================
# 12. S06A — ORCH. DRUMMER (Giant Marching Bass Drum + Top Cymbal + Mallet!)
# =====================================================================
def build_s06a_drummer(mats):
    objs, z0 = make_plinth("S06ABase", w=0.110, d=0.096, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S06AFig", height=0.148, base_center=(-0.012, 0.006, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.102), 0.006, 0.006), ((-0.036, -0.012, 0.094), 0.0055, 0.0055), ((-0.048, -0.016, 0.104), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.102), 0.006, 0.006), ((0.030, -0.022, 0.096), 0.0055, 0.0055), ((0.026, -0.032, 0.090), 0.005, 0.005)],
    ))
    # Crisp flat-headed strapped marching bass drum with gleaming golden tension hoops + top cymbal + mallet!
    objs.extend(_make_crisp_drum("S06ADrum", 0.033, 0.032, (0.018, -0.042, z0 + 0.088),
                                 (math.pi / 2, 0, -0.40), mats["bronze_dark"], mats["gold"], mats["bronze_rich"]))
    objs.append(make_lathe("S06ACymbal", [(0.022, 0), (0.008, 0.005), (0.0, 0.007)], segments=22,
                           center=(0.016, -0.026, z0 + 0.128), mat=mats["gold"]))
    objs.append(make_lathe("S06AMallet", [(0.002, 0), (0.002, 0.036), (0.007, 0.040), (0.0, 0.044)], segments=12,
                           center=(-0.060, -0.012, z0 + 0.102), rot_euler=(0, -0.25, 0), mat=mats["gold"]))
    return objs


# =====================================================================
# 13. S07A — ORCH. PIANIST (Seated Pianist + Dark Pewter Upright Piano + Mini Violin!)
# =====================================================================
def build_s07a_pianist(mats):
    objs, z0 = make_plinth("S07ABase", w=0.135, d=0.150, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Classic dark antique-pewter upright piano matching S07A/00.jpg + gleaming gold keys, pedals & top violin!
    objs.append(make_beveled_box("S07APianoBody", (0.046, 0.098, 0.105), (0.036, 0.00, z0 + 0.052), bevel=0.003, mat=mats["bronze_dark"]))
    objs.append(make_beveled_box("S07APianoPanel", (0.004, 0.082, 0.038), (0.012, 0.00, z0 + 0.082), bevel=0.001, mat=mats["silver_satin"]))
    objs.append(make_beveled_box("S07APianoKeyBed", (0.032, 0.094, 0.014), (0.010, 0.00, z0 + 0.056), bevel=0.002, mat=mats["bronze_dark"]))
    objs.append(make_beveled_box("S07AKeys", (0.018, 0.084, 0.005), (0.006, 0.00, z0 + 0.064), bevel=0.0008, mat=mats["gold"]))
    objs.append(make_beveled_box("S07APedals", (0.014, 0.022, 0.004), (0.010, 0.00, z0 + 0.006), bevel=0.0008, mat=mats["gold"]))
    objs.extend(make_string_instrument("S07ATopViolin", 0.038, (0.034, 0.004, z0 + 0.112),
                                       (math.pi / 2, 0.15, 0.35), mats["gold"], mats["bronze_dark"]))
    objs.append(make_lathe("S07AStool", [(0.018, 0), (0.006, 0.008), (0.005, 0.034), (0.018, 0.038), (0.018, 0.044)],
                           segments=18, center=(-0.038, 0.0, z0), mat=mats["gold"]))
    objs.extend(make_sculpted_figure(
        "S07APianist", height=0.132, base_center=(-0.036, 0.0, z0 + 0.006), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="hair_bob", beard=False, pose="seated", vest_style="lapel",
        rot_z=math.pi / 2, torso_lean=(0.18, 0.0),
        left_arm_pts=[((-0.015, 0, 0.092), 0.006, 0.006), ((-0.018, -0.020, 0.072), 0.0055, 0.0055), ((-0.014, -0.040, 0.062), 0.005, 0.005)],
        right_arm_pts=[((0.015, 0, 0.092), 0.006, 0.006), ((0.018, -0.020, 0.072), 0.0055, 0.0055), ((0.014, -0.040, 0.062), 0.005, 0.005)],
    ))
    return objs


# =====================================================================
# 14. S08A — ORCH. BALALAIKA PLAYER (Balancing Squarely on Wine Barrel + Joined Triangular Balalaika!)
# =====================================================================
def build_s08a_balalaika(mats):
    objs, z0 = make_plinth("S08ABase", w=0.105, d=0.105, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Horizontal golden-banded wine barrel centered squarely under the dancer!
    objs.append(make_lathe("S08ABarrel", [(0.019, 0), (0.025, 0.018), (0.025, 0.044), (0.019, 0.062)], segments=22,
                           center=(-0.030, -0.002, z0 + 0.024), rot_euler=(0, math.pi / 2, 0.10), mat=mats["bronze_rich"], smooth=True))
    objs.append(make_lathe("S08ABand", [(0.0258, 0), (0.0258, 0.014)], segments=22,
                           center=(-0.007, 0.000, z0 + 0.024), rot_euler=(0, math.pi / 2, 0.10), mat=mats["gold"]))
    # Joyful dancing silver Klezmer balancing squarely atop the wine barrel!
    objs.extend(make_sculpted_figure(
        "S08AFig", height=0.135, base_center=(0.0, 0.0, z0 + 0.046), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="lapel",
        torso_lean=(0.06, -0.10),
    ))
    # Joined single-transform triangular Russian balalaika (soundbox + continuous neck + peghead, ZERO detachment!)
    tri = [(-0.022, -0.016), (0.022, -0.016), (0.004, 0.022), (0.003, 0.068), (-0.003, 0.068), (-0.004, 0.022)]
    bal = make_extruded_poly("S08ABala", tri, 0.010, plane="XZ", bevel=0.0018, mat=mats["gold"], smooth=True)
    bm_b = bmesh.new()
    bm_b.from_mesh(bal.data)
    bmesh.ops.transform(bm_b, matrix=Matrix.Translation(Vector((-0.006, -0.022, z0 + 0.128))) @ Euler((0.12, -0.52, 0.10)).to_matrix().to_4x4(), verts=bm_b.verts)
    bm_b.to_mesh(bal.data); bm_b.free()
    objs.append(bal)
    return objs


# =====================================================================
# 15-16. S09A (FLAUTIST Transverse) & S09A-1 (ORCH. FLUTE PLAYER Angled)
# =====================================================================
def build_s09a_flautist(mats):
    objs, z0 = make_plinth("S09ABase", w=0.088, d=0.078, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S09AFig", height=0.138, base_center=(0.006, 0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.095), 0.006, 0.006), ((-0.028, -0.020, 0.104), 0.0055, 0.0055), ((-0.024, -0.026, 0.116), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.095), 0.006, 0.006), ((0.018, -0.022, 0.104), 0.0055, 0.0055), ((0.004, -0.028, 0.116), 0.005, 0.005)],
    ))
    objs.append(make_lathe("S09AFlute", [(0.0024, 0), (0.0024, 0.082)], segments=12,
                           center=(0.012, -0.024, z0 + 0.118), rot_euler=(0, -math.pi / 2, 0.10), mat=mats["silver"]))
    return objs


def build_s09a1_flute_player(mats):
    objs, z0 = make_plinth("S09A1Base", w=0.082, d=0.072, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S09A1Fig", height=0.138, base_center=(0.008, 0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.095), 0.006, 0.006), ((-0.028, -0.020, 0.108), 0.0055, 0.0055), ((-0.036, -0.026, 0.124), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.095), 0.006, 0.006), ((0.012, -0.022, 0.106), 0.0055, 0.0055), ((-0.010, -0.028, 0.120), 0.005, 0.005)],
    ))
    objs.append(make_lathe("S09A1Flute", [(0.0024, 0), (0.0026, 0.084)], segments=12,
                           center=(0.010, -0.024, z0 + 0.118), rot_euler=(0, -math.pi / 2 - 0.35, 0.12), mat=mats["gold"]))
    return objs


# =====================================================================
# 17-18. S11A (PHILHARMONIC TROMBONIST) & S12A (PHILHARMONIC VIOLINIST)
# =====================================================================
def build_s11a_philharmonic_trombonist(mats):
    objs, z0 = _make_round_green_base("S11ABase", radius=0.048, h=0.020, mats=mats)
    objs.extend(make_sculpted_figure(
        "S11AFig", height=0.152, base_center=(-0.010, 0.008, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="hair_bob", beard=False, vest_style="tie",
        torso_lean=(-0.10, 0.0),
        left_arm_pts=[((-0.016, 0, 0.104), 0.006, 0.006), ((-0.008, -0.022, 0.116), 0.0055, 0.0055), ((0.008, -0.028, 0.126), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.104), 0.006, 0.006), ((0.026, -0.022, 0.116), 0.0055, 0.0055), ((0.032, -0.028, 0.128), 0.005, 0.005)],
    ))
    objs.extend(_make_trombone("S11ATrom", 0.095, (0.022, -0.024, z0 + 0.130), (0, -0.35, 0.25), mats["gold"]))
    objs.extend(_make_music_stand("S11AStand", 0.028, -0.024, z0, 0.072, mats["gold"]))
    return objs


def build_s12a_philharmonic_violinist(mats):
    objs, z0 = _make_round_green_base("S12ABase", radius=0.048, h=0.020, mats=mats)
    objs.extend(make_sculpted_figure(
        "S12AFig", height=0.155, base_center=(-0.010, 0.006, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, vest_style="lapel",
        head_tilt=(0.10, 0.22, -0.15),
        left_arm_pts=[((-0.016, 0, 0.106), 0.006, 0.006), ((-0.028, -0.018, 0.096), 0.0055, 0.0055), ((-0.010, -0.028, 0.102), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.106), 0.006, 0.006), ((0.028, -0.022, 0.104), 0.0055, 0.0055), ((0.034, -0.034, 0.112), 0.005, 0.005)],
    ))
    objs.extend(make_string_instrument("S12AViolin", 0.044, (0.018, -0.026, z0 + 0.116),
                                       (0.30, 1.85, -0.25), mats["gold"], mats["bronze_dark"]))
    objs.append(make_beveled_box("S12ABow", (0.068, 0.0022, 0.0022), (0.004, -0.034, z0 + 0.116),
                                 bevel=0.0005, rot_euler=(0, 0.25, -0.20), mat=mats["gold"]))
    objs.extend(_make_music_stand("S12AStand", 0.028, -0.024, z0, 0.072, mats["gold"]))
    return objs


# =====================================================================
# 19. S13A — ORCH. GUITARIST (Balancing on Speaker Amp + Golden Electric Guitar!)
# =====================================================================
def build_s13a_guitarist(mats):
    objs, z0 = make_plinth("S13ABase", w=0.095, d=0.090, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Vintage silver & dark-grill guitar speaker amplifier cabinet!
    objs.append(make_beveled_box("S13AAmp", (0.038, 0.032, 0.042), (0, 0, z0 + 0.021), bevel=0.0025, mat=mats["silver"]))
    objs.append(make_lathe("S13ASpeaker", [(0.014, 0), (0.010, 0.003), (0.0, 0.004)], segments=20,
                           center=(0, -0.016, z0 + 0.021), rot_euler=(math.pi / 2, 0, 0), mat=mats["cavity_dark"]))
    # Rockin' fedora Klezmer dancing atop the speaker amp with gleaming golden electric guitar!
    objs.extend(make_sculpted_figure(
        "S13AFig", height=0.162, base_center=(0.0, 0.0, z0 + 0.040), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="fedora", beard=True, pose="dancing", vest_style="lapel",
    ))
    objs.extend(make_string_instrument("S13AGuitar", 0.048, (0.016, -0.024, z0 + 0.122),
                                       (0.08, -1.35, -0.15), mats["gold"], mats["bronze_dark"]))
    return objs


# =====================================================================
# 20. S14A — ORCH. SOUSAPHONE (Giant Coiled Brass-Gold Marching Sousaphone!)
# =====================================================================
def build_s14a_sousaphone(mats):
    objs, z0 = make_plinth("S14ABase", w=0.092, d=0.080, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S14AFig", height=0.145, base_center=(-0.008, 0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=True, vest_style="lapel",
    ))
    # Giant coiled brass-gold sousaphone tubing wrapping right around his torso + towering flared golden bell!
    bm_s = bmesh.new()
    pts_coil = []
    for i in range(18):
        a = -math.pi * 0.4 + (i / 17.0) * math.tau * 1.15
        r_c = 0.030 + (i / 17.0) * 0.008
        pts_coil.append(((math.cos(a) * r_c - 0.004, math.sin(a) * 0.026, z0 + 0.088 + math.sin(a) * 0.018), 0.0065, 0.0065))
    loft_tube(bm_s, pts_coil, segs=12)
    # Towering curved neck & giant flared golden sousaphone bell rising above his right shoulder!
    loft_tube(bm_s, [
        ((0.026, 0.004, z0 + 0.105), 0.009, 0.009),
        ((0.034, 0.006, z0 + 0.148), 0.015, 0.015),
        ((0.024, -0.010, z0 + 0.168), 0.032, 0.032),
    ], segs=18)
    objs.append(new_mesh_obj("S14ASousa", bm_s, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 21. S15A — ORCH. PERCUSSIONIST (Full 3-Piece Jazz/Klezmer Drum Kit!)
# =====================================================================
def build_s15a_percussionist(mats):
    objs, z0 = make_plinth("S15ABase", w=0.135, d=0.125, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S15AFig", height=0.135, base_center=(0.0, 0.024, z0), mats=mats,
        coat_mat_key="silver_satin", accent_mat_key="gold", face_mat_key="silver",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=True, pose="seated", vest_style="lapel",
        left_arm_pts=[((-0.016, 0, 0.092), 0.006, 0.006), ((-0.028, -0.020, 0.078), 0.0055, 0.0055), ((-0.026, -0.038, 0.072), 0.005, 0.005)],
        right_arm_pts=[((0.016, 0, 0.092), 0.006, 0.006), ((0.028, -0.020, 0.078), 0.0055, 0.0055), ((0.026, -0.038, 0.072), 0.005, 0.005)],
    ))
    # Crisp flat-headed front bass drum with gleaming golden drumhead + flanking crisp golden tom-toms + crash cymbal!
    objs.extend(_make_crisp_drum("S15ABass", 0.027, 0.034, (-0.006, -0.048, z0 + 0.028),
                                 (math.pi / 2, 0, 0.15), mats["bronze_dark"], mats["silver"], mats["gold_antique"]))
    objs.extend(_make_crisp_drum("S15ATomL", 0.015, 0.022, (-0.042, -0.024, z0 + 0.044),
                                 (0.3, 0.4, 0), mats["gold"], mats["silver"], mats["silver_satin"]))
    objs.extend(_make_crisp_drum("S15ATomR", 0.017, 0.028, (0.034, -0.024, z0 + 0.028),
                                 (0, 0, 0), mats["gold"], mats["silver"], mats["silver_satin"]))
    objs.append(make_lathe("S15ACymPole", [(0.002, 0), (0.002, 0.080)], segments=10, center=(-0.028, -0.014, z0), mat=mats["silver"]))
    objs.append(make_lathe("S15ACymTop", [(0.020, 0), (0.007, 0.004), (0.0, 0.006)], segments=20,
                           center=(-0.028, -0.014, z0 + 0.078), mat=mats["gold"]))
    return objs


# =====================================================================
# 22. S16A — ORCH. CLARINETIST
# =====================================================================
def build_s16a_clarinetist(mats):
    objs, z0 = make_plinth("S16ABase", w=0.082, d=0.072, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S16AFig", height=0.138, base_center=(-0.004, 0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.015, 0, 0.095), 0.006, 0.006), ((-0.014, -0.020, 0.080), 0.0055, 0.0055), ((0.006, -0.028, 0.082), 0.005, 0.005)],
        right_arm_pts=[((0.015, 0, 0.095), 0.006, 0.006), ((0.022, -0.018, 0.086), 0.0055, 0.0055), ((0.012, -0.026, 0.094), 0.005, 0.005)],
    ))
    objs.append(make_lathe("S16AClar", [(0.0020, 0), (0.0026, 0.056), (0.0050, 0.068)], segments=14,
                           center=(0.002, -0.022, z0 + 0.114), rot_euler=(math.pi * 0.72, -0.22, 0.10), mat=mats["gold"]))
    return objs


# =====================================================================
# 23. S17A — ORCH. TRUMPET PLAYER
# =====================================================================
def build_s17a_trumpeter(mats):
    objs, z0 = make_plinth("S17ABase", w=0.082, d=0.076, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "S17AFig", height=0.132, base_center=(-0.008, 0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        left_arm_pts=[((-0.015, 0, 0.090), 0.006, 0.006), ((-0.006, -0.020, 0.100), 0.0055, 0.0055), ((0.010, -0.026, 0.108), 0.005, 0.005)],
        right_arm_pts=[((0.015, 0, 0.090), 0.006, 0.006), ((0.026, -0.018, 0.098), 0.0055, 0.0055), ((0.024, -0.026, 0.108), 0.005, 0.005)],
    ))
    objs.extend(_make_trumpet("S17ATrumpet", 0.072, (0.004, -0.024, z0 + 0.112), (0, math.pi / 2 - 0.12, 0.18), mats["gold"]))
    return objs


SPECS = {
    "A080":   {"dims": {"height": 37.0, "width": 15.0, "length": 15.5}, "fn": build_a080_chassidic_dancer_silver},
    "A230":   {"dims": {"height": 35.0, "width": 18.0, "length": 13.0}, "fn": build_a230_fiddler_silver},
    "A235":   {"dims": {"height": 35.0, "width": 18.0, "length": 13.0}, "fn": build_a235_fiddler_bronze},
    "A310":   {"dims": {"height": 34.0, "width": 18.0, "length": 12.0}, "fn": build_a310_chassid_in_action},
    "B280":   {"dims": {"height": 76.0, "width": 27.0, "length": 21.0}, "fn": build_b280_special_musicians},
    "B280-1": {"dims": {"height": 47.0, "width": 27.0, "length": 21.0}, "fn": build_b280_1_special_musician},
    "S01A":   {"dims": {"height": 15.0, "width": 10.0, "length": 8.0},  "fn": build_s01a_orch_fiddler},
    "S02A":   {"dims": {"height": 15.0, "width": 8.0,  "length": 7.0},  "fn": build_s02a_saxophonist},
    "S03A":   {"dims": {"height": 15.0, "width": 8.0,  "length": 7.0},  "fn": build_s03a_trombonist},
    "S04A":   {"dims": {"height": 18.0, "width": 9.0,  "length": 8.0},  "fn": build_s04a_contrabass},
    "S05A":   {"dims": {"height": 17.0, "width": 11.0, "length": 8.0},  "fn": build_s05a_accordionist},
    "S06A":   {"dims": {"height": 17.0, "width": 13.0, "length": 12.0}, "fn": build_s06a_drummer},
    "S07A":   {"dims": {"height": 17.0, "width": 13.0, "length": 16.0}, "fn": build_s07a_pianist},
    "S08A":   {"dims": {"height": 20.0, "width": 12.0, "length": 18.0}, "fn": build_s08a_balalaika},
    "S09A":   {"dims": {"height": 16.0, "width": 9.0,  "length": 8.0},  "fn": build_s09a_flautist},
    "S09A-1": {"dims": {"height": 16.0, "width": 8.0,  "length": 7.0},  "fn": build_s09a1_flute_player},
    "S11A":   {"dims": {"height": 18.0, "width": 10.0, "length": 9.0},  "fn": build_s11a_philharmonic_trombonist},
    "S12A":   {"dims": {"height": 18.0, "width": 10.0, "length": 9.0},  "fn": build_s12a_philharmonic_violinist},
    "S13A":   {"dims": {"height": 23.0, "width": 13.0, "length": 10.0}, "fn": build_s13a_guitarist},
    "S14A":   {"dims": {"height": 19.0, "width": 13.0, "length": 8.0},  "fn": build_s14a_sousaphone},
    "S15A":   {"dims": {"height": 16.0, "width": 15.0, "length": 13.0}, "fn": build_s15a_percussionist},
    "S16A":   {"dims": {"height": 16.0, "width": 8.0,  "length": 7.0},  "fn": build_s16a_clarinetist},
    "S17A":   {"dims": {"height": 15.0, "width": 8.0,  "length": 13.0}, "fn": build_s17a_trumpeter},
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
    join_objects(objs, name=f"Klezmer_{sku}")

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
