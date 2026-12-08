"""
Bespoke Blender model builders for ALL 22 unique SKUs in Room 9: JEWISH FIGURES (44 catalog pieces).

Modeled directly from frank-meisler.com photography:
  A010   : REB ALTER — black granite base, tall silver & gold Chassidic scholar in fur shtreimel & spectacles
           holding an open golden prayer book!
  A015   : REB CHAIM — black granite base, rotund bronze & gold scholar Rabbi surrounded by stacks of Talmud books!
  A025   : REB CHAIM & YANKEL — black granite base, tall shtreimel-wearing Rabbi leaning warmly over short plump
           Reb Chaim reading a golden Torah scroll together!
  A035   : SIMCHAT TORAH CELEBRATION — revolving black granite base, exuberant dancing bronze/silver father lifting
           a golden-crowned Torah scroll overhead while dancing hand-in-hand with his son holding a Simchat Torah flag!
  A080-1 : CHASSIDIC DANCER (Bronze) — dark granite base, leaping dark-bronze Chassidic dancer kicking leg forward,
           one arm raised to heaven, blowing a slender clarinet!
  A090   : THE ARRIVAL (LONDON) — veined beige Jerusalem marble plinth with bronze railway tracks & sleepers and
           5 bronze Kindertransport children holding suitcases!
  A095   : THE FINAL PARTING (Hamburg) — stepped 2-tier grey granite base with railway track on right, 4 dark-bronze
           children huddled on left vs. 2 lighter bronze children departing right with suitcases!
  A100   : TRAINS TO LIFE - TRAINS TO DEATH (Berlin) — stepped 2-tier white marble base with silver rail tracks
           along front, 4 dark-bronze children walking left vs. 2 bright golden-bronze children walking right!
  A320   : PICTURE AT THE EXHIBITION — tall black granite monolith framing the ornate gold-bordered silver relief
           painting of an Indian beauty (mapped from A320/00.png!) admired closely by a leaning silver Chassidic man!
  A360   : MOSES — stepped emerald-green veined marble base, wind-swept dynamic dark-bronze Moses clasping the
           Twin Tablets of the Law and raising his left arm skyward!
  B060   : KING DAVID — stepped black granite base, majestic silver & gold crowned King David enthroned on the
           Lion of Judah playing his golden harp!
  B080   : KING DAVID (BRONZE) — stepped veined beige marble base, warm museum-bronze King David on Lion throne!
  B120   : FIDDLER ON THE ROOF (BRONZE) — rose-beige veined marble pedestal, slanted roof eaves with twin bronze
           birds, tall chimney post & seated dark-bronze Fiddler playing his figure-8 violin!
  B130   : FIDDLER ON THE ROOF — black granite & brass-trimmed pedestal, bright silver & 24k gold Fiddler perched
           high atop the post playing his golden violin with golden birds below!
  B410   : DAVID & BATSHEVA — black granite base, dramatic sculptural silver King David reclining backwards as a
           curved cradle while Batsheva sits gracefully upon him playing a golden harp!
  B450   : DELILAH — black granite base, stylized silver female seated cross-legged with ornate gold filigree
           bodice holding up a gleaming golden/silver cosmic sphere in her left hand!
  P045   : MINI KING DAVID — black granite base, compact seated silver & gold crowned King David playing a golden
           lyre beside his silver combat helmet, golden sword & parchment scroll!
  P160   : MATCHMAKER — black granite base, whimsical silver & gold Sholom the Matchmaker wearing shtreimel &
           holding matchbook + umbrella riding atop a cute long-eared silver donkey!
  P180   : ADAM & EVE — wide black granite base, two adorable chubby silver figures (Eve with golden apple, Adam)
           flanking a central gleaming golden Tree of Knowledge with leafy boughs & coiled serpent!
  P220   : MATCHMAKER (BRONZE) — green-veined marble base, verdigris & antique bronze Matchmaker riding his donkey!
  SP-BG  : BEN GURION — stepped emerald-green marble pedestal on brass feet, warm museum-bronze full-length statue
           of David Ben-Gurion with iconic twin hair tufts holding the Declaration of Independence scroll!
  SP89   : BEN GURION PLAQUE — upright salmon-beige Jerusalem marble stele with engraved Star of David cradling a
           revolving silver & gold Jerusalem Sphere (RevolveGlobe!) + sculpted contoured bronze Ben-Gurion bust!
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
    make_textured_quad,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_plinth,
    make_sculpted_figure,
    make_string_instrument,
    make_filigree_metal_material,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewish-figures"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jewish-figures"
GLB_BASE = "/workspace/models/jewish-figures"


def _make_harp(name, scale, center, rot_euler, frame_mat, str_mat):
    """Curved royal King David harp / lyre with soundbox, curved neck & strings."""
    s = scale
    bm_f, bm_s = bmesh.new(), bmesh.new()
    # Curved harp soundbox & arched pillar
    loft_tube(bm_f, [
        ((-s * 0.30, 0, -s * 0.48), s * 0.08, s * 0.06),
        ((-s * 0.36, 0,  s * 0.00), s * 0.07, s * 0.055),
        ((-s * 0.22, 0,  s * 0.44), s * 0.06, s * 0.05),
        (( s * 0.16, 0,  s * 0.50), s * 0.055, s * 0.045),
        (( s * 0.36, 0,  s * 0.28), s * 0.05, s * 0.045),
        (( s * 0.24, 0, -s * 0.36), s * 0.06, s * 0.05),
        ((-s * 0.30, 0, -s * 0.48), s * 0.08, s * 0.06),
    ], segs=10)
    for k in range(5):
        t = (k + 1) / 6.0
        x = -s * 0.24 + t * s * 0.52
        loft_tube(bm_s, [((x, 0, -s * 0.40), s * 0.012, s * 0.012), ((x, 0, s * 0.40), s * 0.012, s * 0.012)], segs=6)
    mat_t = Matrix.Translation(Vector(center)) @ Euler(rot_euler).to_matrix().to_4x4()
    bmesh.ops.transform(bm_f, matrix=mat_t, verts=bm_f.verts)
    bmesh.ops.transform(bm_s, matrix=mat_t, verts=bm_s.verts)
    return [
        new_mesh_obj(f"{name}_Frame", bm_f, mat=frame_mat, smooth=True),
        new_mesh_obj(f"{name}_Strings", bm_s, mat=str_mat, smooth=True),
    ]


def _make_rail_track(name, length, y_center, z_top, rail_mat, tie_mat, n_ties=10, rot_z=0.0, x_center=0.0):
    objs = []
    # Wooden/bronze sleepers + twin parallel steel/bronze rails!
    for i in range(n_ties):
        lx = -length * 0.46 + (i / max(1, n_ties - 1)) * length * 0.92
        rx = x_center + lx * math.cos(rot_z)
        ry = y_center + lx * math.sin(rot_z)
        objs.append(make_beveled_box(f"{name}_Tie{i}", (0.009, 0.048, 0.005), (rx, ry, z_top + 0.0025),
                                     bevel=0.0008, rot_euler=(0, 0, rot_z), mat=tie_mat))
    for sy in (-0.016, 0.016):
        rx = x_center - sy * math.sin(rot_z)
        ry = y_center + sy * math.cos(rot_z)
        objs.append(make_beveled_box(f"{name}_Rail{sy:.2f}", (length, 0.0045, 0.006), (rx, ry, z_top + 0.0075),
                                     bevel=0.0008, rot_euler=(0, 0, rot_z), mat=rail_mat))
    return objs


def _make_donkey(name, base_center, scale, mats, body_key="silver", acc_key="gold", rot_z=0.0):
    """Expressive sculpted Frank Meisler donkey with long upright ears, saddle & sturdy hooves."""
    s = scale
    bm_b, bm_a = bmesh.new(), bmesh.new()
    # Barrel torso + neck + long expressive donkey head/muzzle facing left (-X)!
    loft_tube(bm_b, [
        ((-s * 0.38, 0, s * 0.48), s * 0.14, s * 0.16),
        (( 0.00,     0, s * 0.46), s * 0.16, s * 0.18),
        (( s * 0.36, 0, s * 0.48), s * 0.15, s * 0.16),
    ], segs=16)
    add_ellipsoid(bm_b, (-s * 0.36, 0, s * 0.48), (s * 0.16, s * 0.14, s * 0.16))
    add_ellipsoid(bm_b, ( s * 0.36, 0, s * 0.47), (s * 0.16, s * 0.14, s * 0.16))
    # Arched neck & head facing -X
    loft_tube(bm_b, [
        ((-s * 0.34, 0, s * 0.50), s * 0.11, s * 0.10),
        ((-s * 0.48, 0, s * 0.72), s * 0.09, s * 0.08),
        ((-s * 0.54, 0, s * 0.80), s * 0.085, s * 0.08),
    ], segs=14)
    loft_tube(bm_b, [
        ((-s * 0.52, 0, s * 0.80), s * 0.09, s * 0.08),
        ((-s * 0.72, 0, s * 0.72), s * 0.068, s * 0.065),
        ((-s * 0.80, 0, s * 0.68), s * 0.055, s * 0.052),
    ], segs=12)
    add_ellipsoid(bm_b, (-s * 0.80, 0, s * 0.68), (s * 0.058, s * 0.052, s * 0.052))
    # Iconic long donkey ears!
    for sy in (-1, 1):
        loft_tube(bm_b, [
            ((-s * 0.48, sy * s * 0.05, s * 0.84), s * 0.032, s * 0.018),
            ((-s * 0.44, sy * s * 0.10, s * 1.04), s * 0.024, s * 0.014),
            ((-s * 0.42, sy * s * 0.12, s * 1.12), s * 0.008, s * 0.008),
        ], segs=10)
    # Four sturdy legs with slight playful trot stride + hooves!
    legs = [
        (-s * 0.34, -s * 0.08, -s * 0.42, 0.0),
        (-s * 0.28,  s * 0.08, -s * 0.24, 0.0),
        ( s * 0.32, -s * 0.08,  s * 0.36, 0.0),
        ( s * 0.38,  s * 0.08,  s * 0.46, 0.0),
    ]
    for lx0, ly, lx1, _ in legs:
        add_ellipsoid(bm_b, (lx0, ly, s * 0.42), (s * 0.07, s * 0.06, s * 0.08))
        loft_tube(bm_b, [
            ((lx0, ly, s * 0.44), s * 0.055, s * 0.050),
            (((lx0 + lx1) * 0.5, ly, s * 0.22), s * 0.040, s * 0.040),
            ((lx1, ly, s * 0.03), s * 0.038, s * 0.038),
        ], segs=10)
        add_ellipsoid(bm_a, (lx1, ly, s * 0.025), (s * 0.044, s * 0.042, s * 0.030))
    # Tail & ornate golden saddle blanket + bridle!
    loft_tube(bm_b, [((s * 0.46, 0, s * 0.50), s * 0.026, s * 0.026), ((s * 0.56, 0, s * 0.26), s * 0.018, s * 0.018)], segs=8)
    add_ellipsoid(bm_a, (0.0, 0.0, s * 0.54), (s * 0.22, s * 0.175, s * 0.12))
    add_ellipsoid(bm_a, (-s * 0.68, 0.0, s * 0.74), (s * 0.022, s * 0.072, s * 0.070))

    mat_t = Matrix.Translation(Vector(base_center)) @ Matrix.Rotation(rot_z, 4, "Z")
    bmesh.ops.transform(bm_b, matrix=mat_t, verts=bm_b.verts)
    bmesh.ops.transform(bm_a, matrix=mat_t, verts=bm_a.verts)
    return [
        new_mesh_obj(f"{name}_Body", bm_b, mat=mats[body_key], smooth=True),
        new_mesh_obj(f"{name}_Acc", bm_a, mat=mats[acc_key], smooth=True),
    ]


# =====================================================================
# 1. A010 — REB ALTER (Tall Silver & Gold Shtreimel Scholar Holding Prayer Book!)
# =====================================================================
def build_a010_reb_alter(mats):
    objs, z0 = make_plinth("A010Base", w=0.12, d=0.15, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A010Rabbi", height=0.295, base_center=(0, 0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, robe=False, vest_style="lapel",
        head_tilt=(0.12, 0.0, 0.08),
        left_arm_pts=[((-0.036, 0, 0.205), 0.013, 0.013), ((-0.056, -0.022, 0.168), 0.011, 0.011), ((-0.048, -0.048, 0.195), 0.010, 0.010)],
        right_arm_pts=[((0.036, 0, 0.205), 0.013, 0.013), ((0.050, -0.015, 0.162), 0.011, 0.011), ((0.030, -0.035, 0.145), 0.010, 0.010)],
    ))
    # Golden crown top on shtreimel + open golden siddur prayer book in his raised left hand!
    objs.append(make_lathe("A010HatTop", [(0.022, 0), (0.020, 0.010), (0.0, 0.012)], segments=18,
                           center=(0, -0.002, z0 + 0.285), mat=mats["gold"]))
    objs.append(make_beveled_box("A010BookL", (0.026, 0.005, 0.036), (-0.060, -0.058, z0 + 0.202),
                                 bevel=0.001, rot_euler=(0.2, 0.3, -0.4), mat=mats["gold"]))
    objs.append(make_beveled_box("A010BookR", (0.026, 0.005, 0.036), (-0.040, -0.064, z0 + 0.202),
                                 bevel=0.001, rot_euler=(0.2, -0.3, 0.3), mat=mats["gold_antique"]))
    return objs


# =====================================================================
# 2. A015 — REB CHAIM (Rotund Bronze & Gold Rabbi Surrounded by Talmud Books!)
# =====================================================================
def build_a015_reb_chaim(mats):
    objs, z0 = make_plinth("A015Base", w=0.125, d=0.115, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A015Rabbi", height=0.138, base_center=(0.005, 0.006, z0), mats=mats,
        coat_mat_key="bronze_rich", accent_mat_key="gold_antique", face_mat_key="bronze_highlight",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=True, robe=True, vest_style="none",
        left_arm_pts=[((-0.018, 0, 0.095), 0.007, 0.007), ((-0.028, -0.014, 0.078), 0.0065, 0.0065), ((-0.024, -0.026, 0.088), 0.006, 0.006)],
        right_arm_pts=[((0.018, 0, 0.095), 0.007, 0.007), ((0.026, -0.010, 0.072), 0.0065, 0.0065), ((0.016, -0.022, 0.068), 0.006, 0.006)],
    ))
    # Subtle tailored golden tallit sash belt around Reb Chaim's caftan (NO protruding belly ball!)
    objs.append(make_lathe("A015Sash", [(0.020, 0), (0.021, 0.008), (0.019, 0.016)],
                           segments=18, center=(0.005, 0.006, z0 + 0.056), mat=mats["gold_antique"]))
    objs.append(make_beveled_box("A015HandBook", (0.024, 0.005, 0.020), (-0.022, -0.024, z0 + 0.092),
                                 bevel=0.0008, rot_euler=(0.35, 0.25, -0.30), mat=mats["silver"]))
    books = [
        (-0.036, -0.024, 0.006, 0.030, 0.022, 0.008, 0.18, "silver"),
        (-0.034, -0.022, 0.014, 0.028, 0.020, 0.007, -0.10, "gold_antique"),
        (-0.038, -0.020, 0.021, 0.024, 0.018, 0.006, 0.32, "silver"),
        ( 0.036, -0.024, 0.006, 0.028, 0.022, 0.008, -0.25, "gold_antique"),
        ( 0.036, -0.022, 0.014, 0.026, 0.020, 0.006, 0.12, "silver"),
    ]
    for idx, (bx, by, bz, bw, bd, bh, rz, mk) in enumerate(books):
        objs.append(make_beveled_box(f"A015Book_{idx}", (bw, bd, bh), (bx, by, z0 + bz),
                                     bevel=0.001, rot_euler=(0, 0, rz), mat=mats[mk]))
    return objs


# =====================================================================
# 3. A025 — REB CHAIM & YANKEL (Tall Shtreimel Rabbi + Short Plump Companion!)
# =====================================================================
def build_a025_chaim_yankel(mats):
    objs, z0 = make_plinth("A025Base", w=0.145, d=0.088, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A025Yankel", height=0.205, base_center=(-0.022, 0.004, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, robe=False, vest_style="lapel",
        torso_lean=(0.06, 0.14), head_tilt=(0.12, 0.10, -0.20),
    ))
    objs.extend(make_sculpted_figure(
        "A025Chaim", height=0.135, base_center=(0.026, -0.004, z0), mats=mats,
        coat_mat_key="bronze_rich", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=True, robe=True, vest_style="none",
        rot_z=0.18,
    ))
    objs.append(make_beveled_box("A025TorahBook", (0.032, 0.012, 0.018), (0.020, -0.024, z0 + 0.072),
                                 bevel=0.0018, rot_euler=(0.45, 0, 0.18), mat=mats["gold"]))
    return objs


# =====================================================================
# 4. A035 — SIMCHAT TORAH CELEBRATION (Dancing Father with Torah + Son with Flag!)
# =====================================================================
def build_a035_simchat_torah(mats):
    objs, z0 = make_plinth("A035Base", w=0.22, d=0.16, h=0.028, mats=mats, stone_key="black_granite", stepped=True, sig_text="Frank Meisler")
    # Joyful dancing Chassidic father on right (+X) lifting high an ornate crowned Torah scroll!
    objs.extend(make_sculpted_figure(
        "A035Father", height=0.255, base_center=(0.032, 0.0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="silver", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, pose="dancing", vest_style="lapel",
        torso_lean=(-0.10, -0.10), head_tilt=(-0.15, 0, 0.10),
        left_arm_pts=[((-0.032, 0, 0.176), 0.012, 0.012), ((-0.052, -0.012, 0.145), 0.010, 0.010), ((-0.068, -0.010, 0.130), 0.009, 0.009)],
        right_arm_pts=[((0.032, 0, 0.176), 0.012, 0.012), ((0.048, -0.020, 0.215), 0.011, 0.011), ((0.028, -0.025, 0.248), 0.010, 0.010)],
    ))
    # Ornate golden-crowned Torah Scroll lifted joyfully above father's right shoulder!
    objs.append(make_lathe("A035TorahMantle", [(0.022, 0), (0.024, 0.072), (0.016, 0.080), (0.024, 0.095), (0.010, 0.112), (0.0, 0.116)],
                           segments=20, center=(0.056, -0.018, z0 + 0.195), rot_euler=(0.0, 0.22, 0.0), mat=mats["gold"]))
    objs.append(make_lathe("A035TorahSilver", [(0.0245, 0), (0.0245, 0.036)],
                           segments=20, center=(0.056, -0.018, z0 + 0.214), rot_euler=(0.0, 0.22, 0.0), mat=mats["silver"]))

    # Little dancing son on left (-X) holding father's hand and waving a golden Simchat Torah flag!
    objs.extend(make_sculpted_figure(
        "A035Son", height=0.148, base_center=(-0.052, -0.006, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="kippah", beard=False, pose="dancing", vest_style="lapel",
        left_arm_pts=[((-0.018, 0, 0.102), 0.008, 0.008), ((-0.034, -0.010, 0.128), 0.007, 0.007), ((-0.040, -0.012, 0.148), 0.006, 0.006)],
        right_arm_pts=[((0.018, 0, 0.102), 0.008, 0.008), ((0.036, -0.008, 0.118), 0.007, 0.007), ((0.048, -0.006, 0.130), 0.006, 0.006)],
    ))
    objs.append(make_lathe("A035FlagPole", [(0.0022, 0), (0.0022, 0.095)], segments=10,
                           center=(-0.092, -0.016, z0 + 0.135), rot_euler=(0, -0.25, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("A035Flag", (0.044, 0.003, 0.028), (-0.112, -0.016, z0 + 0.208),
                                 bevel=0.0006, rot_euler=(0, -0.18, 0), mat=mats["gold"]))
    return objs


# =====================================================================
# 5. A080-1 — CHASSIDIC DANCER (BRONZE) (Leaping Dancer Playing Clarinet!)
# =====================================================================
def build_a080_chassidic_dancer(mats):
    objs, z0 = make_plinth("A080Base", w=0.14, d=0.14, h=0.024, mats=mats, stone_key="grey_granite", sig_text=None)
    objs.extend(make_sculpted_figure(
        "A080Dancer", height=0.335, base_center=(0.006, 0.0, z0), mats=mats,
        coat_mat_key="bronze_rich", accent_mat_key="bronze_highlight", face_mat_key="bronze_highlight",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, pose="dancing", vest_style="lapel",
        torso_lean=(0.08, -0.08), head_tilt=(0.08, -0.12, 0.18),
        left_arm_pts=[((-0.042, 0, 0.232), 0.016, 0.016), ((-0.072, -0.045, 0.245), 0.014, 0.014), ((-0.054, -0.068, 0.265), 0.012, 0.012)],
        right_arm_pts=[((0.042, 0, 0.232), 0.016, 0.016), ((0.082, -0.015, 0.285), 0.014, 0.014), ((0.092, -0.010, 0.345), 0.012, 0.012)],
    ))
    # Slender flared bronze clarinet extending left-outward from mouth!
    objs.append(make_lathe("A080Clarinet", [(0.004, 0), (0.006, 0.105), (0.014, 0.125), (0.012, 0.128)],
                           segments=16, center=(-0.026, -0.036, z0 + 0.282),
                           rot_euler=(0.10, -1.78, 0.35), mat=mats["bronze_highlight"]))
    return objs


# =====================================================================
# 6-8. KINDERTRANSPORT MEMORIALS: A090 (London), A095 (Hamburg), A100 (Berlin)
# =====================================================================
def _make_kinder_child(prefix, height, pos, mats, coat_key, rot_z=0.0, suitcase_side=1):
    ch = make_sculpted_figure(
        prefix, height=height, base_center=pos, mats=mats,
        coat_mat_key=coat_key, accent_mat_key=coat_key, face_mat_key=coat_key,
        hat_mat_key=coat_key, hat_style="cap" if height > 0.105 else "hair_bob",
        beard=False, robe=(height < 0.105), vest_style="none", rot_z=rot_z
    )
    if suitcase_side != 0:
        sx = pos[0] + suitcase_side * height * 0.24
        ch.append(make_beveled_box(f"{prefix}_Case", (height * 0.24, height * 0.11, height * 0.20),
                                   (sx, pos[1] - 0.006, pos[2] + height * 0.10), bevel=0.002,
                                   rot_euler=(0, 0, rot_z), mat=mats[coat_key]))
    return ch


def build_a090_arrival_london(mats):
    # Warm veined cream-beige Jerusalem marble slab + bronze rail tracks + 5 bronze children with suitcases!
    objs, z0 = make_plinth("A090Marble", w=0.315, d=0.205, h=0.026, mats=mats, stone_key="beige_marble", sig_text=None)
    objs.extend(_make_rail_track("A090Rail", length=0.24, y_center=-0.022, z_top=z0,
                                 rail_mat=mats["bronze_rich"], tie_mat=mats["bronze_dark"], n_ties=11, rot_z=-0.16, x_center=-0.02))
    # Five Kindertransport children standing huddled on right end of railway track!
    children = [
        ("A090C1", 0.168, (0.042,  0.012, z0), 0.18, -1),
        ("A090C2", 0.152, (0.072,  0.004, z0), 0.10,  0),
        ("A090C3", 0.132, (0.095, -0.010, z0), 0.24,  1),
        ("A090C4", 0.112, (0.062, -0.024, z0), -0.10, 0),
        ("A090C5", 0.098, (0.112, -0.026, z0), 0.30,  0),
    ]
    for cname, ch_h, cpos, rz, sc in children:
        objs.extend(_make_kinder_child(cname, ch_h, cpos, mats, "bronze_rich", rot_z=rz, suitcase_side=sc))
    return objs


def build_a095_final_parting_hamburg(mats):
    # Two-level stepped light grey granite plinth: lower left (-X), higher right (+X) with bronze rail track!
    objs = []
    objs.append(make_beveled_box("A095LowBase", (0.175, 0.145, 0.036), (-0.090, 0, 0.018), bevel=0.002, mat=mats["grey_granite"]))
    objs.append(make_beveled_box("A095HighBase", (0.185, 0.145, 0.054), (0.090, 0, 0.027), bevel=0.002, mat=mats["grey_granite"]))
    zL, zR = 0.036, 0.054
    objs.extend(_make_rail_track("A095Rail", length=0.145, y_center=-0.012, z_top=zR,
                                 rail_mat=mats["bronze_rich"], tie_mat=mats["bronze_dark"], n_ties=7, rot_z=-0.08, x_center=0.105))
    # 4 darker patinated bronze children on left facing parting pair
    for idx, (ch_h, cpos) in enumerate([
        (0.158, (-0.118,  0.012, zL)), (0.140, (-0.092,  0.006, zL)),
        (0.122, (-0.138, -0.012, zL)), (0.106, (-0.072, -0.014, zL)),
    ]):
        objs.extend(_make_kinder_child(f"A095L{idx}", ch_h, cpos, mats, "bronze_dark", rot_z=-0.55, suitcase_side=0))
    # 2 warm lighter bronze children departing right across rail tracks with suitcases!
    objs.extend(_make_kinder_child("A095R1", 0.142, (0.052,  0.002, zR), mats, "bronze_highlight", rot_z=-0.35, suitcase_side=1))
    objs.extend(_make_kinder_child("A095R2", 0.116, (0.076, -0.012, zR), mats, "bronze_highlight", rot_z=-0.20, suitcase_side=0))
    return objs


def build_a100_trains_berlin(mats):
    # Stepped 2-tier white architectural marble plinth with silver rail tracks along front terrace!
    objs = []
    objs.append(make_beveled_box("A100Lower", (0.260, 0.200, 0.024), (0, 0, 0.012), bevel=0.002, mat=mats["white_marble"]))
    objs.append(make_beveled_box("A100Upper", (0.236, 0.128, 0.026), (0.008, 0.030, 0.037), bevel=0.002, mat=mats["white_marble"]))
    z_low, z_hi = 0.024, 0.050
    objs.extend(_make_rail_track("A100Rail", length=0.220, y_center=-0.058, z_top=z_low,
                                 rail_mat=mats["silver_satin"], tie_mat=mats["bronze_dark"], n_ties=9, rot_z=-0.10, x_center=-0.010))
    # 4 dark-patinated solemn bronze children on back-left (Trains to Death)
    for idx, (ch_h, cpos) in enumerate([
        (0.168, (-0.068, 0.036, z_hi)), (0.150, (-0.044, 0.026, z_hi)),
        (0.130, (-0.092, 0.022, z_hi)), (0.112, (-0.024, 0.018, z_hi)),
    ]):
        objs.extend(_make_kinder_child(f"A100D{idx}", ch_h, cpos, mats, "bronze_dark", rot_z=0.55, suitcase_side=1 if idx == 0 else 0))
    # 2 bright golden-bronze hopeful children on right (Trains to Life)
    objs.extend(_make_kinder_child("A100L1", 0.155, (0.078, 0.030, z_hi), mats, "bronze_gold_hi", rot_z=-0.50, suitcase_side=-1))
    objs.extend(_make_kinder_child("A100L2", 0.132, (0.046, 0.018, z_hi), mats, "bronze_gold_hi", rot_z=-0.42, suitcase_side=1))
    return objs


# =====================================================================
# 9. A320 — PICTURE AT THE EXHIBITION (Black Monolith + Framed Indian Beauty Relief + Leaning Chassid!)
# =====================================================================
def build_a320_picture_exhibition(mats):
    objs = []
    # Wide black granite base + tall upright black granite exhibition monolith!
    objs_p, z0 = make_plinth("A320Base", w=0.28, d=0.18, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(objs_p)
    objs.append(make_beveled_box("A320Wall", (0.215, 0.022, 0.385), (-0.026, 0.042, z0 + 0.192), bevel=0.0025, mat=mats["black_granite"]))

    # Ornate golden picture frame + real-photo mapped Indian Beauty relief from A320/00.png!
    im = Image.open(os.path.join(REF_BASE, "A320", "00.png")).convert("RGB")
    W, H = im.size
    crop = im.crop((int(W * 0.292), int(H * 0.172), int(W * 0.606), int(H * 0.630)))
    crop.thumbnail((512, 512), Image.LANCZOS)
    c_img = _load_packed_image("tex_A320Pic_col", crop, "sRGB", use_jpeg=True)
    n_img = _load_normal_image("tex_A320Pic_nrm", crop.convert("L"), strength=2.6)
    m_pic = _make_bsdf_mat("FM_A320Pic", metallic=0.86, roughness=0.28, color_img=c_img, normal_img=n_img, normal_strength=0.85)
    objs.append(make_beveled_box("A320GoldFrame", (0.178, 0.012, 0.238), (-0.026, 0.026, z0 + 0.228), bevel=0.003, mat=mats["gold_antique"]))
    objs.append(make_textured_quad("A320Artwork", 0.162, 0.222, center=(-0.026, 0.018, z0 + 0.228), mat=m_pic, thickness=0.003))

    # Expressive silver Chassidic gentleman leaning closely LEFT (-X) admiring the framed painting!
    objs.extend(make_sculpted_figure(
        "A320Visitor", height=0.235, base_center=(0.088, -0.030, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="shtreimel", beard=True, vest_style="lapel",
        rot_z=-1.35, torso_lean=(0.24, 0.0), head_tilt=(-0.18, 0.0, 0.0),
        left_arm_pts=[((-0.026, 0, 0.164), 0.010, 0.010), ((-0.022, 0.024, 0.130), 0.009, 0.009), ((0.0, 0.036, 0.118), 0.008, 0.008)],
        right_arm_pts=[((0.026, 0, 0.164), 0.010, 0.010), ((0.022, 0.024, 0.130), 0.009, 0.009), ((0.0, 0.036, 0.118), 0.008, 0.008)],
    ))
    return objs


# =====================================================================
# 10. A360 — MOSES (Green Veined Marble + Dynamic Wind-Swept Bronze Moses + Tablets!)
# =====================================================================
def build_a360_moses(mats):
    objs, z0 = make_plinth("A360Base", w=0.195, d=0.195, h=0.028, mats=mats, stone_key="green_marble", stepped=True, sig_text="Frank Meisler")
    # Dynamic flowing sculpted multi-pleat wind-swept bronze robes sweeping across the green marble!
    bm_r = bmesh.new()
    for off_x, off_y, rad_f in [(-0.012, -0.008, 1.0), (0.018, 0.004, 0.85), (0.044, 0.010, 0.65)]:
        loft_tube(bm_r, [
            ((off_x + 0.038, off_y, z0 + 0.008), 0.028 * rad_f, 0.020 * rad_f),
            ((off_x + 0.012, off_y, z0 + 0.055), 0.026 * rad_f, 0.022 * rad_f),
            ((off_x * 0.5,   off_y, z0 + 0.125), 0.022 * rad_f, 0.020 * rad_f),
            ((0.0,           0.0,   z0 + 0.180), 0.018 * rad_f, 0.018 * rad_f),
        ], segs=14)
    objs.append(new_mesh_obj("A360SweptRobe", bm_r, mat=mats["bronze_rich"], smooth=True))

    objs.extend(make_sculpted_figure(
        "A360Moses", height=0.255, base_center=(-0.006, -0.004, z0 + 0.004), mats=mats,
        coat_mat_key="bronze_rich", accent_mat_key="bronze_highlight", face_mat_key="bronze_highlight",
        hat_mat_key="bronze_rich", hat_style="none", beard=True, robe=True, vest_style="none",
        torso_lean=(-0.08, 0.10), head_tilt=(-0.18, 0.14, 0.0),
        left_arm_pts=[((-0.028, 0, 0.178), 0.011, 0.011), ((-0.052, -0.018, 0.192), 0.010, 0.010), ((-0.046, -0.030, 0.208), 0.009, 0.009)],
        right_arm_pts=[((0.028, 0, 0.178), 0.011, 0.011), ((0.058, -0.014, 0.226), 0.010, 0.010), ((0.076, -0.018, 0.270), 0.009, 0.009)],
    ))
    for tx in (-0.011, 0.011):
        objs.append(make_beveled_box(f"A360Tab_{tx:.2f}", (0.020, 0.009, 0.058), (-0.052 + tx, -0.024, z0 + 0.205),
                                     bevel=0.003, rot_euler=(0.15, -0.32, 0.2), mat=mats["bronze_highlight"]))
    return objs


# =====================================================================
# 11-12. B060 (KING DAVID Silver) & B080 (KING DAVID Bronze)
# =====================================================================
def _build_king_david(prefix, mats, is_bronze=False):
    stone = "beige_marble" if is_bronze else "black_granite"
    coat = "bronze_rich" if is_bronze else "silver"
    acc = "bronze_highlight" if is_bronze else "gold"
    face = "bronze_highlight" if is_bronze else "silver_satin"
    objs, z0 = make_plinth(f"{prefix}Base", w=0.185, d=0.155, h=0.030, mats=mats, stone_key=stone, stepped=True, sig_text="Frank Meisler")

    # Carved Lion-of-Judah Royal Throne (sleek architectural side panels & lion paws, NO bowling balls!)
    objs.append(make_beveled_box(f"{prefix}ThroneSeat", (0.106, 0.098, 0.068), (0.008, 0.014, z0 + 0.034), bevel=0.004, mat=mats[coat]))
    objs.append(make_beveled_box(f"{prefix}ThroneBack", (0.108, 0.022, 0.165), (0.008, 0.058, z0 + 0.090), bevel=0.005, mat=mats[acc]))
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"{prefix}ThroneSide_{sx}", (0.016, 0.088, 0.092), (0.008 + sx * 0.056, 0.010, z0 + 0.048),
                                     bevel=0.003, mat=mats[acc]))

    # Majestic Crowned & Robed King David seated playing his golden harp!
    objs.extend(make_sculpted_figure(
        f"{prefix}David", height=0.275, base_center=(0.004, -0.004, z0 + 0.006), mats=mats,
        coat_mat_key=coat, accent_mat_key=acc, face_mat_key=face,
        hat_mat_key=acc, hat_style="crown", beard=True, robe=True, vest_style="none", rot_z=0.32,
        left_arm_pts=[((-0.032, 0, 0.192), 0.012, 0.012), ((-0.052, -0.042, 0.168), 0.010, 0.010), ((-0.022, -0.068, 0.182), 0.009, 0.009)],
        right_arm_pts=[((0.032, 0, 0.192), 0.012, 0.012), ((0.044, -0.040, 0.166), 0.010, 0.010), ((0.008, -0.068, 0.180), 0.009, 0.009)],
    ))
    # Royal golden open-ring crown band (authentic biblical crown, not tall chef hat!)
    objs.append(make_lathe(f"{prefix}CrownRing", [(0.021, 0), (0.024, 0.016), (0.020, 0.018), (0.018, 0.0)],
                           segments=18, center=(0.004, -0.004, z0 + 0.258), mat=mats[acc]))
    objs.extend(_make_harp(f"{prefix}Harp", 0.082, (-0.018, -0.064, z0 + 0.190), (0.12, 0.08, 0.45), mats[acc], mats[coat]))
    return objs


def build_b060_king_david_silver(mats):
    return _build_king_david("B060", mats, is_bronze=False)


def build_b080_king_david_bronze(mats):
    return _build_king_david("B080", mats, is_bronze=True)


# =====================================================================
# 13-14. B120 (FIDDLER ON THE ROOF Bronze) & B130 (FIDDLER ON THE ROOF Silver/Gold)
# =====================================================================
def _build_fiddler_on_roof(prefix, mats, is_bronze=True):
    stone = "pink_marble" if is_bronze else "black_granite"
    coat = "bronze_dark" if is_bronze else "silver"
    hi = "bronze_rich" if is_bronze else "gold"
    face = "bronze_highlight" if is_bronze else "silver_satin"
    objs, z0 = make_plinth(f"{prefix}Base", w=0.165, d=0.165, h=0.078, mats=mats, stone_key=stone, sig_text=None)
    if not is_bronze:
        # Brass upper trim frame on B130 black granite pedestal (exact B130/00.jpg!)
        objs.append(make_beveled_box(f"{prefix}BrassTrim", (0.170, 0.170, 0.008), (0, 0, z0 + 0.004), bevel=0.001, mat=mats["gold"]))
        z0 += 0.008

    # Slanted roof ridge beam + twin sculpted birds perched beneath + tall chimney stool post!
    objs.append(make_beveled_box(f"{prefix}Roof", (0.145, 0.070, 0.026), (0.0, 0, z0 + 0.016),
                                 bevel=0.004, rot_euler=(0, -0.10, 0.04), mat=mats[coat]))
    objs.append(make_lathe(f"{prefix}Post", [(0.018, 0), (0.015, 0.230), (0.040, 0.242), (0.040, 0.256)],
                           segments=18, center=(0, 0.008, z0 + 0.026), mat=mats[coat], smooth=True))
    # Two whimsical birds (rooster & dove) flanking the post on the roof!
    for bx, bfx in [(-0.042, 1.0), (0.036, -1.0)]:
        bm_b = bmesh.new()
        add_ellipsoid(bm_b, (bx, -0.024, z0 + 0.068), (0.022, 0.013, 0.016), (0, bfx * 0.25, 0))
        add_ellipsoid(bm_b, (bx - bfx * 0.020, -0.024, z0 + 0.088), (0.010, 0.009, 0.011))
        add_ellipsoid(bm_b, (bx + bfx * 0.024, -0.024, z0 + 0.078), (0.014, 0.008, 0.010), (0, -bfx * 0.4, 0))
        objs.append(new_mesh_obj(f"{prefix}Bird_{bx:.2f}", bm_b, mat=mats[hi], smooth=True))

    # Expressive Seated Fiddler perched atop chimney post playing curved figure-8 violin!
    objs.extend(make_sculpted_figure(
        f"{prefix}Fiddler", height=0.365, base_center=(0.008, 0.010, z0 + 0.214), mats=mats,
        coat_mat_key=coat, accent_mat_key=hi, face_mat_key=face,
        hat_mat_key=coat, hat_style="cap", beard=True, pose="seated", vest_style="lapel",
        rot_z=-0.16, head_tilt=(0.14, 0.30, -0.15), torso_lean=(0.12, 0.08),
        left_arm_pts=[((-0.048, 0, 0.250), 0.018, 0.018), ((-0.086, -0.052, 0.210), 0.015, 0.015), ((-0.035, -0.095, 0.208), 0.013, 0.013)],
        right_arm_pts=[((0.048, 0, 0.250), 0.018, 0.018), ((0.082, -0.054, 0.208), 0.015, 0.015), ((0.086, -0.100, 0.186), 0.013, 0.013)],
    ))
    objs.extend(make_string_instrument(
        f"{prefix}Violin", body_len=0.108, center=(0.062, -0.064, z0 + 0.452),
        rot_euler=(0.38, 2.38, -0.25), body_mat=mats[hi], dark_mat=mats[coat]
    ))
    objs.append(make_beveled_box(f"{prefix}Bow", (0.195, 0.005, 0.005), (0.022, -0.090, z0 + 0.442),
                                 bevel=0.001, rot_euler=(0, 0.42, -0.18), mat=mats[hi]))
    return objs


def build_b120_fiddler_bronze(mats):
    return _build_fiddler_on_roof("B120", mats, is_bronze=True)


def build_b130_fiddler_silver(mats):
    return _build_fiddler_on_roof("B130", mats, is_bronze=False)


# =====================================================================
# 15. B410 — DAVID & BATSHEVA (Sculptural Reclining Silver David Cradle + Batsheva with Gold Harp!)
# =====================================================================
def build_b410_david_batsheva(mats):
    objs, z0 = make_plinth("B410Base", w=0.38, d=0.22, h=0.032, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Reclining sculpted Silver King David (head/crown/beard on right, arched torso & muscular legs left!)
    bm_d, bm_dg, bm_db = bmesh.new(), bmesh.new(), bmesh.new()
    # Sculpted reclining torso + shoulders + neck + articulated noble head!
    loft_tube(bm_d, [
        ((-0.075, 0.0, z0 + 0.056), 0.048, 0.046),
        (( 0.025, 0.0, z0 + 0.066), 0.052, 0.050),
        (( 0.105, 0.0, z0 + 0.118), 0.048, 0.046),
        (( 0.135, 0.0, z0 + 0.168), 0.024, 0.024),
    ], segs=18)
    # Articulated King David head, nose, sculpted curly beard & royal gold crown facing LEFT toward Batsheva!
    add_ellipsoid(bm_d, (0.152, 0.0, z0 + 0.214), (0.038, 0.036, 0.044), (0, -0.22, 0))
    add_ellipsoid(bm_d, (0.115, 0.0, z0 + 0.216), (0.015, 0.008, 0.010))  # prominent nose profile
    loft_tube(bm_db, [
        ((0.125, 0.0, z0 + 0.194), 0.028, 0.030),
        ((0.112, 0.0, z0 + 0.155), 0.024, 0.026),
        ((0.105, 0.0, z0 + 0.132), 0.014, 0.016),
    ], segs=12)
    add_ellipsoid(bm_dg, (0.168, 0.0, z0 + 0.254), (0.028, 0.028, 0.014), (0, 0.45, 0))  # royal gold crown!
    # David's bent legs arching left & reaching hands cradling the golden harp!
    for sy in (-0.042, 0.042):
        loft_tube(bm_d, [
            ((-0.040, sy, z0 + 0.072), 0.032, 0.032),
            ((-0.112, sy, z0 + 0.115), 0.028, 0.028),
            ((-0.188, sy, z0 + 0.038), 0.022, 0.022),
        ], segs=14)
        add_ellipsoid(bm_d, (-0.204, sy, z0 + 0.022), (0.028, 0.018, 0.014))
    # David's reaching right arm toward Batsheva & harp!
    loft_tube(bm_d, [
        ((0.088, -0.042, z0 + 0.118), 0.018, 0.018),
        ((0.022, -0.040, z0 + 0.122), 0.016, 0.016),
        ((-0.012, -0.024, z0 + 0.172), 0.014, 0.014),
    ], segs=12)
    objs.append(new_mesh_obj("B410DavidBody", bm_d, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("B410DavidBeard", bm_db, mat=mats["bronze_dark"], smooth=True))
    objs.append(new_mesh_obj("B410DavidCrown", bm_dg, mat=mats["gold"], smooth=True))

    # Graceful Batsheva reclining on left facing RIGHT (+X) directly toward King David, plucking the golden harp!
    objs.extend(make_sculpted_figure(
        "B410Batsheva", height=0.245, base_center=(-0.105, -0.004, z0 + 0.078), mats=mats,
        coat_mat_key="silver_satin", accent_mat_key="gold", face_mat_key="silver",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, pose="seated", vest_style="none",
        rot_z=1.55, torso_lean=(0.16, 0.0),
        left_arm_pts=[((-0.024, 0, 0.170), 0.010, 0.010), ((-0.016, -0.048, 0.156), 0.009, 0.009), ((0.008, -0.086, 0.168), 0.008, 0.008)],
        right_arm_pts=[((0.024, 0, 0.170), 0.010, 0.010), ((0.028, -0.046, 0.152), 0.009, 0.009), ((0.014, -0.084, 0.164), 0.008, 0.008)],
    ))
    objs.extend(_make_harp("B410Harp", 0.084, (-0.010, -0.016, z0 + 0.228), (0.0, 0.18, 0.12), mats["gold"], mats["silver"]))
    return objs


# =====================================================================
# 16. B450 — DELILAH (Seated Silver Female + Delicate Gold Necklace/Filigree + Raised Cosmic Orb!)
# =====================================================================
def build_b450_delilah(mats):
    objs, z0 = make_plinth("B450Base", w=0.18, d=0.22, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.append(make_lathe("B450Stool", [(0.036, 0), (0.030, 0.075), (0.044, 0.082), (0.0, 0.084)],
                           segments=20, center=(0, 0.018, z0), mat=mats["bronze_dark"]))
    objs.extend(make_sculpted_figure(
        "B450Delilah", height=0.335, base_center=(0.0, 0.008, z0 + 0.010), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=False, pose="seated", vest_style="lapel",
        left_arm_pts=[((-0.036, 0, 0.230), 0.011, 0.011), ((-0.062, -0.028, 0.180), 0.010, 0.010), ((-0.024, -0.054, 0.162), 0.009, 0.009)],
        right_arm_pts=[((0.036, 0, 0.230), 0.011, 0.011), ((0.062, -0.020, 0.258), 0.010, 0.010), ((0.052, -0.034, 0.294), 0.009, 0.009)],
    ))
    # Delicate gleaming golden waist sash + raised cosmic mirror/orb in her left hand (NO brass headlight rings!)
    objs.append(make_lathe("B450WaistGold", [(0.038, 0), (0.040, 0.006), (0.038, 0.012)], segments=22,
                           center=(0, 0.008, z0 + 0.172), mat=mats["gold"]))
    objs.append(make_lathe("B450OrbRing", [(0.016, 0), (0.021, 0), (0.021, 0.007), (0.016, 0.007)],
                           segments=22, center=(0.052, -0.036, z0 + 0.318), rot_euler=(math.pi / 2, 0, 0), mat=mats["gold"]))
    bm_o = bmesh.new()
    add_ellipsoid(bm_o, (0.052, -0.036, z0 + 0.318), (0.015, 0.011, 0.015))
    objs.append(new_mesh_obj("B450OrbCore", bm_o, mat=mats["silver"], smooth=True))
    return objs


# =====================================================================
# 17. P045 — MINI KING DAVID (Compact Seated King David + Helmet, Sword & Scroll!)
# =====================================================================
def build_p045_mini_king_david(mats):
    objs, z0 = make_plinth("P045Base", w=0.115, d=0.115, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "P045David", height=0.098, base_center=(0.010, 0.008, z0), mats=mats,
        coat_mat_key="silver_satin", accent_mat_key="gold", face_mat_key="silver",
        hat_mat_key="gold", hat_style="crown", beard=True, robe=True, vest_style="none", rot_z=-0.22,
    ))
    # Sleek tapered pleated royal cloak hem resting naturally on the granite plinth (NO pillow ball!)
    objs.append(make_lathe("P045CloakSkirt", [(0.026, 0.0), (0.025, 0.008), (0.021, 0.026), (0.015, 0.044)],
                           segments=20, center=(0.010, 0.006, z0), mat=mats["silver_satin"], smooth=True))
    objs.append(make_lathe("P045CloakHemG", [(0.0265, 0.0), (0.0262, 0.004)],
                           segments=20, center=(0.010, 0.006, z0), mat=mats["gold"]))
    objs.extend(_make_harp("P045Harp", 0.030, (0.026, -0.018, z0 + 0.058), (0.1, 0, -0.35), mats["gold"], mats["silver"]))
    objs.append(make_dome("P045Helmet", 0.015, 1.0, center=(-0.036, -0.010, z0), mat=mats["silver"], finial=True))
    objs.append(make_beveled_box("P045Sword", (0.048, 0.004, 0.003), (-0.008, -0.032, z0 + 0.002),
                                 bevel=0.0008, rot_euler=(0, 0, 0.28), mat=mats["gold"]))
    objs.append(make_lathe("P045Scroll", [(0.0045, 0), (0.0045, 0.026)], segments=14,
                           center=(0.016, -0.036, z0 + 0.005), rot_euler=(0, math.pi / 2, 0.25), mat=mats["silver"]))
    return objs


# =====================================================================
# 18 & 20. P160 (MATCHMAKER Silver) & P220 (MATCHMAKER Bronze)
# =====================================================================
def _build_matchmaker(prefix, mats, is_bronze=False):
    stone = "green_marble" if is_bronze else "black_granite"
    donk_b = "bronze_verdigris" if is_bronze else "silver"
    donk_a = "bronze_highlight" if is_bronze else "gold"
    coat = "bronze_rich" if is_bronze else "bronze_dark"
    acc = "bronze_highlight" if is_bronze else "gold"
    face = "bronze_highlight" if is_bronze else "silver_satin"
    objs, z0 = make_plinth(f"{prefix}Base", w=0.145, d=0.195, h=0.026, mats=mats, stone_key=stone, sig_text="Frank Meisler")
    objs.extend(_make_donkey(f"{prefix}Donkey", (0.0, 0.0, z0), scale=0.145, mats=mats, body_key=donk_b, acc_key=donk_a, rot_z=0.30))

    # Matchmaker seated ASTRIDE the donkey's saddle (facing forward-left along donkey's neck, legs gripping BOTH flanks!)
    # Use standing/robe torso planted snugly into saddle + custom straddling legs hugging left & right donkey sides!
    objs.extend(make_sculpted_figure(
        f"{prefix}Sholom", height=0.168, base_center=(0.006, 0.002, z0 + 0.044), mats=mats,
        coat_mat_key=coat, accent_mat_key=acc, face_mat_key=face,
        hat_mat_key=coat, hat_style="shtreimel", beard=True, pose="standing", vest_style="lapel",
        rot_z=0.75, head_tilt=(0.06, 0.0, -0.45),
        left_arm_pts=[((-0.020, 0, 0.116), 0.008, 0.008), ((-0.032, -0.020, 0.100), 0.007, 0.007), ((-0.014, -0.036, 0.108), 0.006, 0.006)],
        right_arm_pts=[((0.020, 0, 0.116), 0.008, 0.008), ((0.030, -0.018, 0.102), 0.007, 0.007), ((0.012, -0.036, 0.108), 0.006, 0.006)],
    ))
    # Straddling rider legs gripping both flanks of the donkey saddle!
    bm_lg = bmesh.new()
    for side in (-1, 1):
        loft_tube(bm_lg, [
            ((0.006, side * 0.018, z0 + 0.095), 0.011, 0.010),
            ((-0.004, side * 0.032, z0 + 0.068), 0.009, 0.009),
            ((0.004, side * 0.030, z0 + 0.038), 0.008, 0.008),
        ], segs=10)
    bmesh.ops.rotate(bm_lg, verts=bm_lg.verts, matrix=Euler((0, 0, 0.30)).to_matrix())
    objs.append(new_mesh_obj(f"{prefix}StraddleLegs", bm_lg, mat=mats[coat], smooth=True))

    objs.append(make_beveled_box(f"{prefix}Book", (0.026, 0.008, 0.028), (-0.018, -0.024, z0 + 0.152),
                                 bevel=0.0018, rot_euler=(0.35, 0.20, 0.55), mat=mats[acc]))
    bm_u = bmesh.new()
    loft_tube(bm_u, [((-0.026, -0.018, z0 + 0.132), 0.0028, 0.0028), ((-0.038, -0.022, z0 + 0.184), 0.0026, 0.0026),
                     ((-0.046, -0.022, z0 + 0.188), 0.0024, 0.0024)], segs=8)
    objs.append(new_mesh_obj(f"{prefix}Cane", bm_u, mat=mats[acc], smooth=True))
    return objs


def build_p160_matchmaker_silver(mats):
    return _build_matchmaker("P160", mats, is_bronze=False)


def build_p220_matchmaker_bronze(mats):
    return _build_matchmaker("P220", mats, is_bronze=True)


# =====================================================================
# 19. P180 — ADAM & EVE (Two Expressive Chubby Silver Figures Flanking Delicate Golden Tree!)
# =====================================================================
def build_p180_adam_eve(mats):
    objs, z0 = make_plinth("P180Base", w=0.145, d=0.072, h=0.016, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Graceful gnarled golden Tree of Knowledge with fine branching twigs & delicate flattened leaves!
    bm_t = bmesh.new()
    loft_tube(bm_t, [((0, 0, z0), 0.011, 0.009), ((-0.002, 0, z0 + 0.038), 0.007, 0.006), ((-0.016, 0, z0 + 0.082), 0.0035, 0.0035)], segs=12)
    loft_tube(bm_t, [((0, 0, z0 + 0.036), 0.0055, 0.0055), ((0.016, 0, z0 + 0.068), 0.0030, 0.0030)], segs=10)
    for lx, ly, lz, ry in [
        (-0.026, -0.004, 0.088, 0.6), (-0.016, 0.004, 0.094, -0.4), (-0.004, -0.004, 0.084, 0.5),
        (0.016, -0.004, 0.074, -0.6), (0.024, 0.002, 0.064, -0.3), (-0.018, 0.002, 0.068, 0.4),
    ]:
        add_ellipsoid(bm_t, (lx, ly, z0 + lz), (0.008, 0.0022, 0.0045), (0.2, ry, 0.1))
    objs.append(new_mesh_obj("P180Tree", bm_t, mat=mats["gold"], smooth=True))

    # Two expressive chubby silver figures with sculpted noses, cheeks, smiles, & knees (NOT faceless snowmen!)
    for side, fname, has_long in [(-1, "Eve", True), (1, "Adam", False)]:
        cx = side * 0.044
        bm_f = bmesh.new()
        add_ellipsoid(bm_f, (cx, 0, z0 + 0.034), (0.022, 0.019, 0.024))
        add_ellipsoid(bm_f, (cx, -0.002, z0 + 0.064), (0.013, 0.013, 0.015))
        # Sculpted face features: nose, smiling cheeks, chin!
        add_ellipsoid(bm_f, (cx, -0.016, z0 + 0.064), (0.0035, 0.005, 0.004))
        for ex in (-0.005, 0.005):
            add_ellipsoid(bm_f, (cx + ex, -0.013, z0 + 0.068), (0.0022, 0.002, 0.0022))
        for lx in (-0.009, 0.009):
            loft_tube(bm_f, [((cx + lx, 0, z0 + 0.020), 0.0065, 0.0065), ((cx + lx, -0.002, z0 + 0.002), 0.007, 0.009)], segs=10)
            loft_tube(bm_f, [((cx + lx * 2.1, 0, z0 + 0.048), 0.0055, 0.0055), ((cx + lx * 2.3, -0.008, z0 + 0.028), 0.0045, 0.0045)], segs=8)
        objs.append(new_mesh_obj(f"P180_{fname}", bm_f, mat=mats["silver"], smooth=True))
        bm_h = bmesh.new()
        add_ellipsoid(bm_h, (cx, 0.005, z0 + 0.068), (0.015, 0.013, 0.014 if not has_long else 0.019))
        objs.append(new_mesh_obj(f"P180_{fname}_Hair", bm_h, mat=mats["bronze_dark"], smooth=True))
    bm_ap = bmesh.new()
    add_ellipsoid(bm_ap, (-0.064, -0.010, z0 + 0.032), (0.0055, 0.0055, 0.0055))
    objs.append(new_mesh_obj("P180Apple", bm_ap, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 21. SP-BG — BEN GURION (Stepped Emerald-Green Marble + Bronze Full-Length Ben-Gurion!)
# =====================================================================
def build_spbg_ben_gurion(mats):
    objs, z0 = make_plinth("SPBGBase", w=0.255, d=0.235, h=0.056, mats=mats,
                           stone_key="green_marble", feet=True, stepped=True, sig_text=None)
    objs.extend(make_sculpted_figure(
        "SPBGBenGurion", height=0.435, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="bronze_rich", accent_mat_key="bronze_highlight", face_mat_key="bronze_highlight",
        hat_mat_key="bronze_highlight", hat_style="none", beard=False, pose="standing", vest_style="tie",
        left_arm_pts=[((-0.048, 0, 0.302), 0.018, 0.018), ((-0.076, -0.034, 0.242), 0.016, 0.016), ((-0.036, -0.072, 0.248), 0.014, 0.014)],
        right_arm_pts=[((0.048, 0, 0.302), 0.018, 0.018), ((0.076, -0.034, 0.242), 0.016, 0.016), ((0.036, -0.072, 0.248), 0.014, 0.014)],
    ))
    # Authentic swept-back wispy side-hair fringes hugging Ben-Gurion's temples (NOT Mickey Mouse balls!)
    bm_tufts = bmesh.new()
    for sx in (-1, 1):
        loft_tube(bm_tufts, [
            ((sx * 0.028, -0.004, z0 + 0.380), 0.009, 0.014),
            ((sx * 0.038,  0.014, z0 + 0.382), 0.011, 0.016),
            ((sx * 0.026,  0.030, z0 + 0.376), 0.007, 0.012),
        ], segs=10)
    objs.append(new_mesh_obj("SPBGHairTufts", bm_tufts, mat=mats["bronze_highlight"], smooth=True))
    objs.append(make_beveled_box("SPBGScroll", (0.102, 0.014, 0.056), (0.004, -0.078, z0 + 0.248),
                                 bevel=0.003, rot_euler=(0.48, 0.06, -0.06), mat=mats["bronze_highlight"]))
    return objs


# =====================================================================
# 22. SP89 — BEN GURION PLAQUE (Salmon-Beige Marble Stele + Contoured Bronze Bust + Revolving Jerusalem Sphere!)
# =====================================================================
def build_sp89_ben_gurion_plaque(mats):
    objs = []
    objs_p, z0 = make_plinth("SP89Base", w=0.220, d=0.135, h=0.024, mats=mats, stone_key="beige_marble", sig_text=None)
    objs.extend(objs_p)
    plq = make_signature_plaque_material("FM_SP89Plq", text="BEN GURION 1951-2001", bg_mode="gold_plaque")
    objs.append(make_beveled_box("SP89PlqBlock", (0.145, 0.032, 0.026), (0.004, -0.032, z0 + 0.013),
                                 bevel=0.002, mat=mats["beige_marble"]))
    objs.append(make_textured_quad("SP89PlqFace", 0.128, 0.020, center=(0.004, -0.049, z0 + 0.014),
                                   mat=plq, thickness=0.002))

    # Upright marble stele with cropped real-photo engraved Star of David + contoured 3D bronze Ben-Gurion bust!
    im = Image.open(os.path.join(REF_BASE, "SP89", "00.png")).convert("RGB")
    W, H = im.size
    crop = im.crop((int(W * 0.296), int(H * 0.128), int(W * 0.736), int(H * 0.728)))
    crop.thumbnail((512, 512), Image.LANCZOS)
    c_img = _load_packed_image("tex_SP89Stele_col", crop, "sRGB", use_jpeg=True)
    n_img = _load_normal_image("tex_SP89Stele_nrm", crop.convert("L"), strength=2.6)
    m_stele = _make_bsdf_mat("FM_SP89Stele", metallic=0.22, roughness=0.38, color_img=c_img, normal_img=n_img, normal_strength=0.80)

    sw, sh, sd = 0.195, 0.268, 0.026
    objs.append(make_beveled_box("SP89MarbleSlab", (sw, sd, sh), (0.012, 0.020, z0 + sh * 0.5), bevel=0.003, mat=mats["beige_marble"]))

    # Sculpted contoured front mesh for stele (Ben-Gurion bronze bust on right rises 3.2cm out in crisp 3D relief!)
    bm = bmesh.new()
    nx, ny = 52, 56
    y_front = 0.020 - sd * 0.5 - 0.0008
    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        z = z0 + v * sh
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = 0.012 - sw * 0.5 + u * sw
            # Bust spans right half: u in [0.46, 0.98], v in [0.16, 0.80]
            h_head = 0.032 * math.exp(-(((u - 0.73) / 0.22) ** 2 + ((v - 0.58) / 0.18) ** 2) * 1.6)
            h_hands = 0.026 * math.exp(-(((u - 0.74) / 0.20) ** 2 + ((v - 0.30) / 0.15) ** 2) * 1.6)
            edge_m = min(u, 1.0 - u, v, 1.0 - v)
            dy = min(0.036, h_head + h_hands * 0.85) * min(1.0, edge_m / 0.03)
            row.append(bm.verts.new((x, y_front - dy, z)))
        grid.append(row)
    uv_l = bm.loops.layers.uv.verify()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            for loop, uvco in zip(f.loops, [(ix / nx, iy / ny), ((ix + 1) / nx, iy / ny),
                                            ((ix + 1) / nx, (iy + 1) / ny), (ix / nx, (iy + 1) / ny)]):
                loop[uv_l].uv = uvco
    objs.append(new_mesh_obj("SP89SteleFront", bm, mat=m_stele, smooth=True, box_uv_scale=None))
    join_objects(objs, name="SP89_StaticPlaque")

    # Revolving miniature Silver & Gold Jerusalem Sphere nestled in the Star of David cradle on left!
    R = 0.044
    sph = []
    bm_low = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_low, u_segments=28, v_segments=16, radius=R * 0.94)
    for v in res["verts"]:
        if v.co.z > 0.002:
            v.co.z = 0.002
    sph.append(new_mesh_obj("SP89GlobeLow", bm_low, mat=mats["silver_satin"], smooth=True))
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    for rz, nb, rf, bh in [(0.002, 12, 0.90, 0.018), (0.018, 8, 0.62, 0.016), (0.030, 4, 0.30, 0.012)]:
        rr = R * rf
        for i in range(nb):
            ang = (i / nb) * math.tau + rz * 15.0
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, rz))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
            make_arch_building_bm(bm_s, bm_d, bm_g, width=0.013, height=bh, depth=0.010,
                                  mat_offset_matrix=m_off, n_arches=1, roof_style="dome" if i % 2 == 0 else "flat")
    sph.append(new_mesh_obj("SP89CityS", bm_s, mat=mats["silver"], smooth=False))
    sph.append(new_mesh_obj("SP89CityD", bm_d, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj("SP89CityG", bm_g, mat=mats["gold"], smooth=True))
    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector((-0.072, -0.004, z0 + 0.150))
    return [globe]


SPECS = {
    "A010":   {"dims": {"height": 32.0, "width": 12.0, "length": 16.0}, "fn": build_a010_reb_alter},
    "A015":   {"dims": {"height": 16.0, "width": 12.0, "length": 11.0}, "fn": build_a015_reb_chaim},
    "A025":   {"dims": {"height": 23.0, "width": 14.0, "length": 8.0},  "fn": build_a025_chaim_yankel},
    "A035":   {"dims": {"height": 34.0, "width": 22.0, "length": 18.0}, "fn": build_a035_simchat_torah},
    "A080-1": {"dims": {"height": 37.0, "width": 15.0, "length": 15.5}, "fn": build_a080_chassidic_dancer},
    "A090":   {"dims": {"height": 21.0, "width": 31.5, "length": 20.5}, "fn": build_a090_arrival_london},
    "A095":   {"dims": {"height": 22.0, "width": 36.0, "length": 14.0}, "fn": build_a095_final_parting_hamburg},
    "A100":   {"dims": {"height": 24.0, "width": 26.0, "length": 20.0}, "fn": build_a100_trains_berlin},
    "A320":   {"dims": {"height": 42.0, "width": 28.0, "length": 24.0}, "fn": build_a320_picture_exhibition},
    "A360":   {"dims": {"height": 28.0, "width": 19.0, "length": 24.0}, "fn": build_a360_moses},
    "B060":   {"dims": {"height": 32.0, "width": 18.0, "length": 13.0}, "fn": build_b060_king_david_silver},
    "B080":   {"dims": {"height": 32.0, "width": 18.0, "length": 13.0}, "fn": build_b080_king_david_bronze},
    "B120":   {"dims": {"height": 62.0, "width": 32.0, "length": 26.0}, "fn": build_b120_fiddler_bronze},
    "B130":   {"dims": {"height": 62.0, "width": 32.0, "length": 26.0}, "fn": build_b130_fiddler_silver},
    "B410":   {"dims": {"height": 39.0, "width": 47.0, "length": 29.0}, "fn": build_b410_david_batsheva},
    "B450":   {"dims": {"height": 37.0, "width": 18.0, "length": 25.0}, "fn": build_b450_delilah},
    "P045":   {"dims": {"height": 13.0, "width": 11.5, "length": 11.5}, "fn": build_p045_mini_king_david},
    "P160":   {"dims": {"height": 28.0, "width": 11.0, "length": 20.0}, "fn": build_p160_matchmaker_silver},
    "P180":   {"dims": {"height": 8.5,  "width": 14.0, "length": 9.0},  "fn": build_p180_adam_eve},
    "P220":   {"dims": {"height": 28.0, "width": 11.0, "length": 20.0}, "fn": build_p220_matchmaker_bronze},
    "SP-BG":  {"dims": {"height": 50.0, "width": 38.0, "length": 36.0}, "fn": build_spbg_ben_gurion},
    "SP89":   {"dims": {"height": 30.0, "width": 26.0, "length": 15.0}, "fn": build_sp89_ben_gurion_plaque, "revolve": "RevolveGlobe"},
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
        join_objects(objs, name=f"JFig_{sku}")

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
        spec["dims"], preserve_aspect=True, revolve_obj_name=rev
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
