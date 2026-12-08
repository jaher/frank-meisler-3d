"""
Bespoke Blender model builders for ALL 26 unique SKUs in Room 12: UNIVERSAL SCULPTURES (52 catalog pieces).

Modeled directly from frank-meisler.com photography:
  A060     : THE CONCERTO — silver & gold bearded virtuoso playing smooth curved golden figure-8 cello!
  A070     : THE CONCERTO (BRONZE) — rich patinated museum bronze cellist on grey granite!
  A150     : CITY TRAIN — black granite base, whimsical twin standing bowler-hat commuters leaning together!
  A220     : FREEWHEELER (FL) — black granite, acrobat doing handstand on penny-farthing bicycle holding umbrella!
  A350     : THE FILM MAKER (FL) — green marble, director in megaphone pose beside tall vintage tripod movie camera!
  B010     : SIGMUND FREUD — black granite, seated silver Freud beside sculpted armchair & open jacket interior!
  B030     : TOULOUSE LAUTREC — black granite, bowler-hat bearded artist with hinged open studio cabinet doors!
  B070     : MOTHER AND CHILD — silver mother with circular cutout belly cradling gleaming golden child!
  B140     : VAN GOGH — black granite, wide-brimmed straw-hat painter resting hand on framed canvas & wooden chair!
  B300     : MARC CHAGALL — black granite, exuberant artist dancing on sloped roof holding blue painting & rooster!
  B320     : VLADIMIR VYSOTSKY — dark green marble, passionate singer strumming golden acoustic guitar!
  B350     : PICASSO — black granite, balding master with open hinged shirt doors holding brush & cubist painting!
  B380     : MINI FREUD — black granite, compact seated Freud beside his beloved chow-chow dog!
  B390     : FREUD FANTASY — black granite, seated silver Freud cradled within sculpted surrealist chair!
  B470     : REMBRANDT — black granite, caped Dutch master holding paintbrushes & artist palette!
  B700     : SALVADOR DALI — green marble, mustachioed surrealist seated in armchair holding golden ring beside ocelot!
  C230     : 'On the Vistula Facing East' — 3D hardcover book mapped with real cover art & cream page block!
  P030     : GENTLEMAN IN THE BATH — black granite, hinged fluted silver & gold-lined clam-shell with reclining gentleman!
  P035     : LADY IN THE BATH — black granite, hinged fluted silver & gold-lined clam-shell with reclining lady!
  P040     : LEDA AND THE SWAN — black granite, standing silver & gold-draped Leda beside graceful curved silver swan!
  SP-COLUM : COLUMBUS PANEL — monumental walnut H-stand & brass rods framing 3D contoured Santa Maria relief panel!
  SP01     : HERZL PLAQUE — salmon-beige Jerusalem marble stele + contoured bronze Herzl bust + revolving Jerusalem Sphere!
  SP02     : EINSTEIN AWARD — black granite E=mc² chalkboard + contoured silver Einstein bust + revolving Jerusalem Sphere!
  SP34     : MOSCOW SPHERE — hexagonal emerald marble base + revolving silver & gold Kremlin/St. Basil City Sphere!
  SP34-1   : SAMARA SPHERE — hexagonal emerald marble base + revolving silver & gold Samara Volga City Sphere!
  SP34-2   : MOSCOW SPHERE (BRONZE) — hexagonal grey marble base + revolving patinated bronze Moscow City Sphere!
"""

import math
import os
import sys
import numpy as np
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
    make_hex_prism,
    make_lathe,
    make_dome,
    make_textured_quad,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_plinth,
    make_dove,
    make_sculpted_figure,
    make_string_instrument,
    make_filigree_metal_material,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/universal-sculptures"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/universal-sculptures"
GLB_BASE = "/workspace/models/universal-sculptures"


def _make_dog_or_cat(name, center, scale, mat, facing_x=-1.0):
    s = scale
    fx = facing_x
    bm = bmesh.new()
    add_ellipsoid(bm, (0, 0, s * 0.42), (s * 0.36, s * 0.22, s * 0.28), (0, fx * 0.22, 0))
    add_ellipsoid(bm, (fx * s * 0.28, 0, s * 0.78), (s * 0.20, s * 0.18, s * 0.22))
    add_ellipsoid(bm, (fx * s * 0.46, 0, s * 0.76), (s * 0.16, s * 0.10, s * 0.10))
    for sy in (-1, 1):
        add_ellipsoid(bm, (fx * s * 0.22, sy * s * 0.14, s * 0.96), (s * 0.08, s * 0.05, s * 0.14))
        loft_tube(bm, [((fx * s * 0.22, sy * s * 0.12, s * 0.40), s * 0.08, s * 0.08),
                       ((fx * s * 0.26, sy * s * 0.12, s * 0.04), s * 0.07, s * 0.07)], segs=8)
        loft_tube(bm, [((-fx * s * 0.20, sy * s * 0.12, s * 0.34), s * 0.09, s * 0.09),
                       ((-fx * s * 0.24, sy * s * 0.12, s * 0.04), s * 0.07, s * 0.07)], segs=8)
    loft_tube(bm, [((-fx * s * 0.32, 0, s * 0.36), s * 0.06, s * 0.06), ((-fx * s * 0.50, 0, s * 0.64), s * 0.05, s * 0.05)], segs=8)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def _make_mini_jerusalem_revolve_globe(prefix, R, center, mats):
    sph = []
    bm_low = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_low, u_segments=28, v_segments=16, radius=R * 0.94)
    for v in res["verts"]:
        if v.co.z > 0.002:
            v.co.z = 0.002
    sph.append(new_mesh_obj(f"{prefix}Low", bm_low, mat=mats["silver_satin"], smooth=True))
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    for rz, nb, rf, bh in [(0.002, 12, 0.90, 0.018), (0.018, 8, 0.62, 0.016), (0.030, 4, 0.30, 0.012)]:
        rr = R * rf
        for i in range(nb):
            ang = (i / nb) * math.tau + rz * 15.0
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, rz))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
            make_arch_building_bm(bm_s, bm_d, bm_g, width=0.013, height=bh, depth=0.010,
                                  mat_offset_matrix=m_off, n_arches=1, roof_style="dome" if i % 2 == 0 else "flat")
    sph.append(new_mesh_obj(f"{prefix}CS", bm_s, mat=mats["silver"], smooth=False))
    sph.append(new_mesh_obj(f"{prefix}CD", bm_d, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj(f"{prefix}CG", bm_g, mat=mats["gold"], smooth=True))
    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector(center)
    return globe


def _make_photo_relief_stele(name, img_path, crop_box, sw, sh, sd, center_xy, z0,
                             slab_mat, metallic=0.28, roughness=0.38, relief_fn=None):
    im = Image.open(img_path).convert("RGB")
    W, H = im.size
    crop = im.crop((int(W * crop_box[0]), int(H * crop_box[1]), int(W * crop_box[2]), int(H * crop_box[3])))
    crop.thumbnail((512, 512), Image.LANCZOS)
    c_img = _load_packed_image(f"tex_{name}_col", crop, "sRGB", use_jpeg=True)
    gray_l = crop.convert("L")
    n_img = _load_normal_image(f"tex_{name}_nrm", gray_l, strength=2.6)
    g_arr = np.asarray(gray_l, dtype=np.float32) / 255.0
    r_lo = max(0.14, roughness - 0.14)
    r_hi = min(0.76, roughness + 0.24)
    r_arr = np.clip(r_hi - g_arr * (r_hi - r_lo), 0.12, 0.84)
    r_pil = Image.fromarray((r_arr * 255.0).astype(np.uint8), mode="L").resize((256, 256), Image.LANCZOS)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    m_front = _make_bsdf_mat(f"FM_{name}", metallic=metallic, roughness=roughness,
                             color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.88)
    objs = [make_beveled_box(f"{name}Slab", (sw, sd, sh), (center_xy[0], center_xy[1], z0 + sh * 0.5),
                             bevel=0.003, mat=slab_mat)]
    bm = bmesh.new()
    nx, ny = 52, 56
    y_front = center_xy[1] - sd * 0.5 - 0.0008
    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        z = z0 + v * sh
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = center_xy[0] - sw * 0.5 + u * sw
            edge_m = min(u, 1.0 - u, v, 1.0 - v)
            dy = (relief_fn(u, v) * min(1.0, edge_m / 0.03)) if relief_fn else 0.0
            row.append(bm.verts.new((x, y_front - dy, z)))
        grid.append(row)
    uv_l = bm.loops.layers.uv.verify()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            for loop, uvco in zip(f.loops, [(ix / nx, iy / ny), ((ix + 1) / nx, iy / ny),
                                            ((ix + 1) / nx, (iy + 1) / ny), (ix / nx, (iy + 1) / ny)]):
                loop[uv_l].uv = uvco
    objs.append(new_mesh_obj(f"{name}Front", bm, mat=m_front, smooth=True, box_uv_scale=None))
    return objs


# =====================================================================
# 1-2. A060 (THE CONCERTO Silver/Gold) & A070 (THE CONCERTO Bronze)
# =====================================================================
def _build_concerto(prefix, mats, is_bronze=False):
    stone = "grey_granite" if is_bronze else "black_granite"
    coat = "bronze_rich" if is_bronze else "silver"
    acc = "bronze_highlight" if is_bronze else "gold"
    face = "bronze_highlight" if is_bronze else "silver_satin"
    cello_m = mats["bronze_mahogany"] if is_bronze else mats["gold"]
    objs, z0 = make_plinth(f"{prefix}Base", w=0.165, d=0.125, h=0.024, mats=mats, stone_key=stone, sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        f"{prefix}Mus", height=0.315, base_center=(-0.022, 0.012, z0), mats=mats,
        coat_mat_key=coat, accent_mat_key=acc, face_mat_key=face,
        hat_mat_key="bronze_dark", hat_style="hair_bob", beard=True, pose="seated", vest_style="tie",
        left_arm_pts=[((-0.036, 0, 0.218), 0.013, 0.013), ((-0.056, -0.048, 0.195), 0.011, 0.011), ((-0.008, -0.068, 0.182), 0.010, 0.010)],
        right_arm_pts=[((0.036, 0, 0.218), 0.013, 0.013), ((0.058, -0.036, 0.242), 0.011, 0.011), ((0.032, -0.056, 0.264), 0.010, 0.010)],
    ))
    objs.extend(make_string_instrument(
        f"{prefix}Cello", body_len=0.175, center=(0.014, -0.034, z0 + 0.156),
        rot_euler=(0.06, -0.08, -0.14), body_mat=cello_m, dark_mat=mats["bronze_dark"], is_cello=True
    ))
    objs.append(make_beveled_box(f"{prefix}Bow", (0.175, 0.004, 0.004), (0.006, -0.068, z0 + 0.176),
                                 bevel=0.0008, rot_euler=(0, 0.34, -0.12), mat=mats[acc]))
    return objs


def build_a060_concerto(mats): return _build_concerto("A060", mats, False)
def build_a070_concerto_bronze(mats): return _build_concerto("A070", mats, True)


# =====================================================================
# 3. A150 — CITY TRAIN (Twin Standing Bowler-Hat Commuters!)
# =====================================================================
def build_a150_city_train(mats):
    objs, z0 = make_plinth("A150Base", w=0.145, d=0.115, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "A150P1", height=0.295, base_center=(-0.028, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, vest_style="tie", rot_z=-0.20,
    ))
    objs.extend(make_sculpted_figure(
        "A150P2", height=0.315, base_center=(0.030, 0.002, z0), mats=mats,
        coat_mat_key="silver_satin", accent_mat_key="gold", face_mat_key="silver",
        hat_mat_key="bronze_dark", hat_style="fedora", beard=False, vest_style="lapel", rot_z=0.25,
    ))
    objs.append(make_beveled_box("A150Paper", (0.034, 0.005, 0.044), (0.068, -0.028, z0 + 0.195),
                                 bevel=0.001, rot_euler=(0.25, -0.35, 0.2), mat=mats["gold"]))
    return objs


# =====================================================================
# 4. A220 — FREEWHEELER (Acrobat on Penny-Farthing Bicycle + Umbrella!)
# =====================================================================
def build_a220_freewheeler(mats):
    objs, z0 = make_plinth("A220Base", w=0.20, d=0.12, h=0.024, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Classic Penny-Farthing Bicycle (huge front spoked wheel left + small rear wheel right + fork frame!)
    for wx, wr in [(-0.048, 0.068), (0.048, 0.026)]:
        objs.append(make_lathe(f"A220Wh_{wx:.2f}", [(wr - 0.005, 0), (wr, 0), (wr, 0.008), (wr - 0.005, 0.008)],
                               segments=28, center=(wx, 0.0, z0 + wr), rot_euler=(math.pi / 2, 0, 0),
                               mat=mats["bronze_dark"], cap_bottom=False, cap_top=False))
        for sp in range(8):
            ang = sp * math.pi / 4.0
            objs.append(make_beveled_box(f"A220Sp_{wx:.2f}_{sp}", (wr * 1.92, 0.002, 0.002), (wx, 0.0, z0 + wr),
                                         bevel=0.0002, rot_euler=(0, ang, 0), mat=mats["silver"]))
    bm_fr = bmesh.new()
    loft_tube(bm_fr, [((-0.048, 0, z0 + 0.068), 0.005, 0.005), ((-0.010, 0, z0 + 0.145), 0.006, 0.006),
                      (( 0.048, 0, z0 + 0.026), 0.004, 0.004)], segs=8)
    objs.append(new_mesh_obj("A220Frame", bm_fr, mat=mats["bronze_rich"], smooth=True))
    # Joyful acrobatic cyclist balancing on saddle holding gleaming silver umbrella overhead!
    objs.extend(make_sculpted_figure(
        "A220Rider", height=0.215, base_center=(0.014, 0.0, z0 + 0.145), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, pose="dancing", vest_style="lapel",
        torso_lean=(0.15, -0.35),
        left_arm_pts=[((-0.024, 0, 0.148), 0.009, 0.009), ((-0.032, -0.010, 0.188), 0.008, 0.008), ((-0.012, -0.010, 0.218), 0.007, 0.007)],
    ))
    # Umbrella handle + open arched silver canopy overhead!
    objs.append(make_lathe("A220UmbPole", [(0.0022, 0), (0.0022, 0.095)], segments=10,
                           center=(0.004, -0.006, z0 + 0.305), mat=mats["gold"]))
    objs.append(make_dome("A220UmbCanopy", 0.056, 0.45, center=(0.004, -0.006, z0 + 0.378), mat=mats["silver"], finial=True))
    return objs


# =====================================================================
# 5. A350 — THE FILM MAKER (Green Marble + Director + Vintage Tripod Camera!)
# =====================================================================
def build_a350_film_maker(mats):
    objs, z0 = make_plinth("A350Base", w=0.25, d=0.22, h=0.026, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    # Tall brass tripod + vintage twin-reel golden movie camera + spiraling film ribbon on left (-X)!
    for a in (0.4, 2.5, 4.6):
        bm_t = bmesh.new()
        loft_tube(bm_t, [((-0.074, 0, z0 + 0.285), 0.0038, 0.0038),
                         ((-0.074 + math.cos(a) * 0.048, math.sin(a) * 0.048, z0), 0.0032, 0.0032)], segs=8)
        objs.append(new_mesh_obj(f"A350Trip_{a:.1f}", bm_t, mat=mats["gold_antique"], smooth=True))
    # Spiraling brass film ribbon cascading down the tripod column!
    bm_film = bmesh.new()
    f_pts = []
    for i in range(28):
        t = i / 27.0
        ang = t * math.tau * 2.5
        f_pts.append(((-0.074 + math.cos(ang) * 0.018, math.sin(ang) * 0.018, z0 + 0.275 - t * 0.145), 0.0055, 0.0018))
    loft_tube(bm_film, f_pts, segs=8)
    objs.append(new_mesh_obj("A350FilmRibbon", bm_film, mat=mats["gold"], smooth=True))
    objs.append(make_beveled_box("A350CamBox", (0.048, 0.034, 0.046), (-0.074, 0, z0 + 0.308), bevel=0.003, mat=mats["gold"]))
    objs.append(make_lathe("A350Lens", [(0.009, 0), (0.012, 0.020)], segments=16,
                           center=(-0.050, 0, z0 + 0.308), rot_euler=(0, math.pi / 2, 0), mat=mats["bronze_dark"]))
    for rx in (-0.088, -0.060):
        objs.append(make_lathe(f"A350Reel_{rx:.2f}", [(0.018, 0), (0.018, 0.008)], segments=20,
                               center=(rx, -0.004, z0 + 0.348), rot_euler=(math.pi / 2, 0, 0), mat=mats["gold"], smooth=False))
    # Film director perched on right (+X) gesturing upward + shouting through megaphone angled cleanly right!
    objs.extend(make_sculpted_figure(
        "A350Dir", height=0.335, base_center=(0.032, 0.004, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="gold_antique", hat_style="cap", beard=False, pose="seated", vest_style="lapel",
        left_arm_pts=[((-0.036, 0, 0.232), 0.013, 0.013), ((-0.022, -0.032, 0.228), 0.011, 0.011), ((0.026, -0.048, 0.252), 0.010, 0.010)],
        right_arm_pts=[((0.036, 0, 0.232), 0.013, 0.013), ((0.064, -0.018, 0.278), 0.011, 0.011), ((0.064, -0.018, 0.326), 0.010, 0.010)],
    ))
    # Megaphone extending cleanly forward-right from his mouth/hand with visible hollow flare!
    objs.append(make_lathe("A350Mega", [(0.006, 0), (0.009, 0.014), (0.024, 0.064), (0.026, 0.068), (0.022, 0.068), (0.005, 0.010)],
                           segments=20, center=(0.052, -0.044, z0 + 0.264), rot_euler=(-0.18, 1.98, -0.32),
                           mat=mats["silver_satin"], cap_top=False))
    # Clapperboard standing beside director's right boot + pair of flat silver film canisters on green marble!
    objs.append(make_beveled_box("A350Clap", (0.048, 0.008, 0.038), (0.094, -0.024, z0 + 0.020),
                                 bevel=0.001, rot_euler=(0, 0, -0.25), mat=mats["bronze_dark"]))
    objs.append(make_beveled_box("A350ClapTop", (0.050, 0.009, 0.009), (0.094, -0.024, z0 + 0.045),
                                 bevel=0.001, rot_euler=(0, -0.18, -0.25), mat=mats["silver"]))
    for fc_x, fc_y in [(-0.022, -0.068), (0.006, -0.074)]:
        objs.append(make_lathe(f"A350Can_{fc_x:.2f}", [(0.016, 0), (0.016, 0.008)], segments=20,
                               center=(fc_x, fc_y, z0), mat=mats["silver"], smooth=False))
    return objs


# =====================================================================
# 6, 13, 14. FREUD SERIES: B010 (Sigmund Freud), B380 (Mini Freud), B390 (Freud Fantasy)
# =====================================================================
def _build_freud_sculpt(prefix, h, mats, with_dog=False, fantasy=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=h * 0.54, d=h * 0.44, h=h * 0.072, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Sculpted leather/bronze Psychoanalyst Armchair!
    cw = h * 0.28
    objs.append(make_beveled_box(f"{prefix}ChairSeat", (cw, cw * 0.85, h * 0.18), (-cw * 0.16, h * 0.02, z0 + h * 0.09), bevel=0.006, mat=mats["bronze_dark"]))
    objs.append(make_beveled_box(f"{prefix}ChairBack", (cw, h * 0.04, h * 0.38), (-cw * 0.16, cw * 0.42, z0 + h * 0.22), bevel=0.008, mat=mats["silver_satin" if fantasy else "bronze_dark"]))
    objs.extend(make_sculpted_figure(
        f"{prefix}Freud", height=h * 0.86, base_center=(cw * 0.14 if not fantasy else 0.0, 0.0, z0 + h * 0.02), mats=mats,
        coat_mat_key="silver" if not fantasy else "silver_satin", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="none", beard=True, pose="seated", vest_style="tie",
    ))
    if with_dog:
        objs.append(_make_dog_or_cat(f"{prefix}ChowDog", (-h * 0.18, -h * 0.08, z0), h * 0.24, mats["silver"], facing_x=1.0))
    return objs


def build_b010_freud(mats): return _build_freud_sculpt("B010", 0.48, mats, with_dog=False, fantasy=False)
def build_b380_mini_freud(mats): return _build_freud_sculpt("B380", 0.23, mats, with_dog=True, fantasy=False)
def build_b390_freud_fantasy(mats): return _build_freud_sculpt("B390", 0.29, mats, with_dog=False, fantasy=True)


# =====================================================================
# 7. B030 — TOULOUSE LAUTREC (Bowler Hat + Hinged Open Coat Cabinet Doors!)
# =====================================================================
def build_b030_toulouse_lautrec(mats):
    objs, z0 = make_plinth("B030Base", w=0.22, d=0.18, h=0.028, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B030Artist", height=0.520, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="fedora", beard=True, vest_style="lapel",
    ))
    # Signature Frank Meisler hinged open studio-relief coat doors flanking his torso!
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"B030Door_{sx}", (0.068, 0.012, 0.165), (sx * 0.095, -0.042, z0 + 0.275),
                                     bevel=0.003, rot_euler=(0, 0, sx * 0.35), mat=mats["silver_satin"]))
        objs.append(make_beveled_box(f"B030DoorIn_{sx}", (0.048, 0.006, 0.135), (sx * 0.095, -0.048, z0 + 0.275),
                                     bevel=0.001, rot_euler=(0, 0, sx * 0.35), mat=mats["gold_antique"]))
    return objs


# =====================================================================
# 8. B070 — MOTHER AND CHILD (Silver Mother + Circular Cutout Cradling Golden Child!)
# =====================================================================
def build_b070_mother_child(mats):
    objs, z0 = make_plinth("B070Base", w=0.24, d=0.24, h=0.026, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B070Mother", height=0.400, base_center=(0.0, 0.010, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="hair_bob", beard=False, pose="seated", vest_style="none",
        left_arm_pts=[((-0.048, 0, 0.278), 0.016, 0.016), ((-0.088, -0.036, 0.215), 0.014, 0.014), ((-0.038, -0.072, 0.186), 0.012, 0.012)],
        right_arm_pts=[((0.048, 0, 0.278), 0.016, 0.016), ((0.088, -0.036, 0.215), 0.014, 0.014), ((0.038, -0.072, 0.186), 0.012, 0.012)],
    ))
    # Gleaming golden circular halo/window framing the adorable sculpted golden child on her lap!
    objs.append(make_lathe("B070Halo", [(0.056, 0), (0.068, 0), (0.068, 0.014), (0.056, 0.014)],
                           segments=28, center=(0.0, -0.052, z0 + 0.232), rot_euler=(math.pi / 2, 0, 0),
                           mat=mats["gold"], cap_bottom=False, cap_top=False))
    objs.extend(make_sculpted_figure(
        "B070Child", height=0.125, base_center=(0.0, -0.058, z0 + 0.172), mats=mats,
        coat_mat_key="gold", accent_mat_key="silver", face_mat_key="gold",
        hat_mat_key="gold", hat_style="none", beard=False, pose="seated", vest_style="none",
    ))
    return objs


# =====================================================================
# 9. B140 — VAN GOGH (Wide Straw Hat + Framed Self-Portrait Easel & Wooden Chair!)
# =====================================================================
def build_b140_van_gogh(mats):
    objs, z0 = make_plinth("B140Base", w=0.42, d=0.25, h=0.034, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B140VG", height=0.615, base_center=(-0.095, 0.0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold_antique", face_mat_key="silver_satin",
        hat_mat_key="gold_antique", hat_style="fedora", beard=True, vest_style="lapel",
        right_arm_pts=[((0.068, 0, 0.428), 0.022, 0.022), ((0.145, -0.016, 0.375), 0.019, 0.019), ((0.195, -0.018, 0.358), 0.016, 0.016)],
    ))
    # Iconic Arles wooden chair on right (+X) supporting Van Gogh's framed golden canvas!
    cx = 0.125
    objs.append(make_beveled_box("B140Seat", (0.110, 0.100, 0.016), (cx, 0.0, z0 + 0.145), bevel=0.002, mat=mats["silver_satin"]))
    for lx in (-0.044, 0.044):
        for ly in (-0.040, 0.040):
            objs.append(make_lathe(f"B140CL_{lx:.2f}_{ly:.2f}", [(0.006, 0), (0.006, 0.148 if ly < 0 else 0.285)],
                                   segments=10, center=(cx + lx, ly, z0), mat=mats["silver_satin"]))
    objs.append(make_beveled_box("B140Frame", (0.145, 0.016, 0.175), (cx, -0.018, z0 + 0.265), bevel=0.004, mat=mats["gold_antique"]))
    objs.append(make_beveled_box("B140Canvas", (0.118, 0.018, 0.148), (cx, -0.020, z0 + 0.265), bevel=0.002, mat=mats["silver"]))
    return objs


# =====================================================================
# 10. B300 — MARC CHAGALL (Dancing on Sloped Roof + Blue Painting + Rooster & Brushes!)
# =====================================================================
def build_b300_marc_chagall(mats):
    objs, z0 = make_plinth("B300Base", w=0.32, d=0.24, h=0.036, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Pitched silver Vitebsk village roof & chimney beneath Chagall!
    objs.append(make_beveled_box("B300RoofL", (0.14, 0.16, 0.022), (-0.045, 0, z0 + 0.052),
                                 bevel=0.004, rot_euler=(0, -0.55, 0), mat=mats["silver_satin"]))
    objs.append(make_beveled_box("B300RoofR", (0.14, 0.16, 0.022), (0.045, 0, z0 + 0.052),
                                 bevel=0.004, rot_euler=(0, 0.55, 0), mat=mats["silver_satin"]))
    # Joyful dancing Chagall lifting paintbrush/palette & golden rooster high overhead!
    objs.extend(make_sculpted_figure(
        "B300Chagall", height=0.690, base_center=(0.0, 0.0, z0 + 0.088), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver", hat_style="none", beard=False, pose="dancing", vest_style="tie",
        left_arm_pts=[((-0.078, 0, 0.478), 0.026, 0.026), ((-0.155, -0.032, 0.425), 0.022, 0.022), ((-0.215, -0.042, 0.395), 0.019, 0.019)],
        right_arm_pts=[((0.078, 0, 0.478), 0.026, 0.026), ((0.145, -0.024, 0.585), 0.022, 0.022), ((0.165, -0.028, 0.685), 0.019, 0.019)],
    ))
    # Blue enameled Chagall canvas held in right hand + golden rooster perched on raised left hand!
    objs.append(make_beveled_box("B300BluePic", (0.110, 0.014, 0.135), (-0.235, -0.044, z0 + 0.472),
                                 bevel=0.003, rot_euler=(0, 0.25, 0.18), mat=mats["enamel_blue"]))
    objs.append(make_dove("B300Rooster", 0.115, (0.168, -0.028, z0 + 0.800), mats["gold"], raised_wings=True))
    return objs


# =====================================================================
# 11. B320 — VLADIMIR VYSOTSKY (Passionate Bard with Golden Guitar & Chain!)
# =====================================================================
def build_b320_vysotsky(mats):
    objs, z0 = make_plinth("B320Base", w=0.36, d=0.24, h=0.034, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B320Bard", height=0.615, base_center=(0.012, 0.0, z0), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="dancing", vest_style="lapel",
        left_arm_pts=[((-0.070, 0, 0.425), 0.024, 0.024), ((-0.145, -0.028, 0.395), 0.020, 0.020), ((-0.175, -0.036, 0.368), 0.018, 0.018)],
        right_arm_pts=[((0.070, 0, 0.425), 0.024, 0.024), ((0.148, -0.024, 0.515), 0.020, 0.020), ((0.195, -0.028, 0.595), 0.018, 0.018)],
    ))
    # Classic 7-string Russian acoustic golden guitar held dramatically by neck on left (-X)!
    objs.extend(make_string_instrument("B320Guitar", 0.220, (-0.175, -0.042, z0 + 0.245),
                                       (0.10, -0.45, 0.12), mats["gold"], mats["bronze_dark"]))
    return objs


# =====================================================================
# 12. B350 — PICASSO (Open Hinged Shirt Doors + Paintbrush + Cubist Canvas!)
# =====================================================================
def build_b350_picasso(mats):
    objs, z0 = make_plinth("B350Base", w=0.26, d=0.20, h=0.032, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B350Picasso", height=0.520, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="silver_satin", hat_style="none", beard=False, vest_style="none",
        left_arm_pts=[((-0.062, 0, 0.362), 0.020, 0.020), ((-0.145, -0.016, 0.365), 0.017, 0.017), ((-0.205, -0.020, 0.368), 0.015, 0.015)],
        right_arm_pts=[((0.062, 0, 0.362), 0.020, 0.020), ((0.135, -0.018, 0.352), 0.017, 0.017), ((0.175, -0.024, 0.345), 0.015, 0.015)],
    ))
    # Hinged open silver coat-doors framing Picasso's artistic torso + brush + cubist canvas!
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"B350Door_{sx}", (0.078, 0.010, 0.145), (sx * 0.102, -0.046, z0 + 0.305),
                                     bevel=0.002, rot_euler=(0, 0, sx * 0.20), mat=mats["silver_satin"]))
    objs.append(make_lathe("B350Brush", [(0.004, 0), (0.003, 0.135)], segments=10,
                           center=(-0.215, -0.020, z0 + 0.365), rot_euler=(0, -0.55, 0), mat=mats["gold"]))
    objs.append(make_beveled_box("B350Canvas", (0.115, 0.014, 0.155), (0.205, -0.026, z0 + 0.315),
                                 bevel=0.003, rot_euler=(0, -0.22, -0.18), mat=mats["bronze_dark"]))
    return objs


# =====================================================================
# 15. B470 — REMBRANDT (Dutch Master in Beret & Cape + Palette & Brushes!)
# =====================================================================
def build_b470_rembrandt(mats):
    objs, z0 = make_plinth("B470Base", w=0.34, d=0.24, h=0.034, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    objs.extend(make_sculpted_figure(
        "B470Rem", height=0.620, base_center=(0.0, 0.0, z0), mats=mats,
        coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="cap", beard=False, vest_style="lapel",
        left_arm_pts=[((-0.072, 0, 0.432), 0.024, 0.024), ((-0.165, -0.024, 0.395), 0.020, 0.020), ((-0.235, -0.032, 0.425), 0.018, 0.018)],
        right_arm_pts=[((0.072, 0, 0.432), 0.024, 0.024), ((0.165, -0.024, 0.382), 0.020, 0.020), ((0.225, -0.032, 0.372), 0.018, 0.018)],
    ))
    # Artist brushes in left hand + oval golden-accented painter's palette in right hand!
    objs.append(make_lathe("B470Brush", [(0.0045, 0), (0.003, 0.165)], segments=10,
                           center=(-0.220, -0.032, z0 + 0.415), rot_euler=(0, -0.85, 0), mat=mats["gold"]))
    bm_pal = bmesh.new()
    add_ellipsoid(bm_pal, (0.248, -0.032, z0 + 0.376), (0.072, 0.052, 0.010), (0.18, 0.15, 0))
    objs.append(new_mesh_obj("B470Palette", bm_pal, mat=mats["silver_satin"], smooth=True))
    return objs


# =====================================================================
# 16. B700 — SALVADOR DALI (Green Marble + Armchair + Golden Ring + Pet Ocelot!)
# =====================================================================
def build_b700_dali(mats):
    objs, z0 = make_plinth("B700Base", w=0.34, d=0.28, h=0.032, mats=mats, stone_key="green_marble", sig_text="Frank Meisler")
    objs.append(make_beveled_box("B700Chair", (0.16, 0.15, 0.12), (-0.035, 0.022, z0 + 0.06), bevel=0.005, mat=mats["bronze_dark"]))
    objs.extend(make_sculpted_figure(
        "B700Dali", height=0.440, base_center=(-0.035, 0.014, z0 + 0.010), mats=mats,
        coat_mat_key="bronze_dark", accent_mat_key="gold", face_mat_key="silver_satin",
        hat_mat_key="bronze_dark", hat_style="none", beard=False, pose="seated", vest_style="lapel",
        left_arm_pts=[((-0.050, 0, 0.305), 0.016, 0.016), ((-0.088, -0.028, 0.348), 0.014, 0.014), ((-0.076, -0.032, 0.405), 0.012, 0.012)],
    ))
    # Signature upturned Salvador Dali handlebar mustache + raised golden surrealist ring + pet ocelot!
    bm_m = bmesh.new()
    for sx in (-1, 1):
        loft_tube(bm_m, [(( -0.035, -0.028, z0 + 0.378), 0.003, 0.003),
                         ((-0.035 + sx * 0.036, -0.032, z0 + 0.398), 0.0022, 0.0022)], segs=8)
    objs.append(new_mesh_obj("B700Mustache", bm_m, mat=mats["bronze_dark"], smooth=True))
    objs.append(make_lathe("B700Ring", [(0.018, 0), (0.024, 0), (0.024, 0.008), (0.018, 0.008)],
                           segments=22, center=(-0.110, -0.024, z0 + 0.435), rot_euler=(math.pi / 2, 0, 0),
                           mat=mats["gold"], cap_bottom=False, cap_top=False))
    objs.append(_make_dog_or_cat("B700Ocelot", (0.088, -0.022, z0), 0.145, mats["silver"], facing_x=-1.0))
    return objs


# =====================================================================
# 17. C230 — "On the Vistula Facing East" (3D Hardcover Autobiography Book!)
# =====================================================================
def build_c230_book(mats):
    im = Image.open(os.path.join(REF_BASE, "C230", "00.png")).convert("RGB")
    W, H = im.size
    crop = im.crop((int(W * 0.278), int(H * 0.120), int(W * 0.722), int(H * 0.878)))
    crop.thumbnail((512, 512), Image.LANCZOS)
    c_img = _load_packed_image("tex_C230Cover_col", crop, "sRGB", use_jpeg=True)
    m_cov = _make_bsdf_mat("FM_C230Cover", metallic=0.05, roughness=0.35, color_img=c_img)
    m_blue = _make_bsdf_mat("FM_C230Spine", base_color=(0.06, 0.10, 0.30, 1.0), metallic=0.05, roughness=0.45)
    m_page = _make_bsdf_mat("FM_C230Pages", base_color=(0.92, 0.90, 0.85, 1.0), metallic=0.0, roughness=0.78)

    bw, bh, bd = 0.145, 0.210, 0.025
    objs = [
        make_beveled_box("C230CoverBox", (bw, bd, bh), (0, 0, bh * 0.5), bevel=0.002, mat=m_blue),
        make_beveled_box("C230Pages", (bw - 0.008, bd - 0.006, bh - 0.008), (0.003, 0, bh * 0.5), bevel=0.001, mat=m_page),
        make_textured_quad("C230Front", bw - 0.002, bh - 0.002, center=(0, -bd * 0.5 - 0.0008, bh * 0.5), mat=m_cov, thickness=0.0012),
    ]
    return objs


# =====================================================================
# 18-19. P030 (GENTLEMAN IN THE BATH) & P035 (LADY IN THE BATH)
# =====================================================================
def _build_clam_bath(prefix, mats, is_lady=False):
    objs, z0 = make_plinth(f"{prefix}Base", w=0.115, d=0.095, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")

    # True concave fluted scalloped giant-clam shell half (silver ribbed outer + gleaming 24k gold concave inner!)
    def _concave_clam_half(name, hinge_pos, open_angle, is_top):
        # Build concentric polar mesh in local frame where hinge is at y = +0.036, shell spans y in [-0.044, +0.036]
        nr, nt = 16, 40
        bm_out, bm_in = bmesh.new(), bmesh.new()
        sign = 1.0 if is_top else -1.0

        def _shell_pt(r_frac, th, thick_off=0.0):
            # Fan angle from hinge (back +Y) outward toward ruffled front lip (-Y)
            flute = math.sin(th * 5.0)
            wave_r = 1.0 + 0.14 * (r_frac ** 1.4) * flute
            rx = 0.062 * r_frac * wave_r * math.cos(th)
            ry = -0.042 - 0.038 * r_frac * wave_r * math.sin(th) + 0.042
            # Center shifted so hinge sits right at (0, 0, 0) in local coords!
            lx = 0.062 * r_frac * wave_r * math.cos(th)
            ly = -0.072 * r_frac * wave_r * (0.55 + 0.45 * math.sin(th))
            # Bowl depth (concave cavity + fluted vertical ripples along rim!)
            bowl = math.sin(r_frac * math.pi * 0.88) * 0.026
            rim_wave = 0.0065 * (r_frac ** 1.8) * flute
            concentric = 0.0018 * math.sin(r_frac * math.pi * 9.0) * (1.0 if thick_off > 0 else 0.25)
            lz = sign * (bowl + rim_wave + concentric + thick_off)
            return Vector((lx, ly, lz))

        def _make_surface(bm, thick_off, flip_face):
            rings = []
            c_v = bm.verts.new((0.0, 0.0, sign * thick_off))
            for ir in range(1, nr + 1):
                rf = ir / nr
                ring = []
                for it in range(nt):
                    th = (it / (nt - 1)) * math.pi  # 0 (right) -> pi/2 (front) -> pi (left)
                    ring.append(bm.verts.new(_shell_pt(rf, th, thick_off)))
                rings.append(ring)
            for it in range(nt - 1):
                tri = (c_v, rings[0][it + 1], rings[0][it]) if flip_face else (c_v, rings[0][it], rings[0][it + 1])
                bm.faces.new(tri)
            for ir in range(nr - 1):
                for it in range(nt - 1):
                    q = (rings[ir][it], rings[ir][it + 1], rings[ir + 1][it + 1], rings[ir + 1][it])
                    bm.faces.new(tuple(reversed(q)) if flip_face else q)
            return rings[-1]

        # Outer silver ribbed shell + solid rim bridge + concave gold inner liner!
        _make_surface(bm_out, thick_off=0.0045, flip_face=(not is_top))
        _make_surface(bm_in, thick_off=0.0005, flip_face=is_top)
        # Add thick sculpted silver outer edge roll along the outer rim (rf = 1.0)
        rim_pts = [(_shell_pt(1.0, (it / (nt - 1)) * math.pi, 0.0024), 0.0032, 0.0032) for it in range(nt)]
        loft_tube(bm_out, rim_pts, segs=8)

        mat_t = Matrix.Translation(Vector(hinge_pos)) @ Euler((open_angle, 0, 0)).to_matrix().to_4x4()
        bmesh.ops.transform(bm_out, matrix=mat_t, verts=bm_out.verts)
        bmesh.ops.transform(bm_in, matrix=mat_t, verts=bm_in.verts)
        return [
            new_mesh_obj(f"{name}_Out", bm_out, mat=mats["silver"], smooth=True),
            new_mesh_obj(f"{name}_GoldIn", bm_in, mat=mats["gold"], smooth=True),
        ]

    # Sculpted branching silver coral/wave pedestal anchoring shell cleanly to black granite!
    bm_cor = bmesh.new()
    for bx, by, r_top in [(0.0, 0.004, 0.015), (-0.018, -0.006, 0.009), (0.018, -0.004, 0.009), (0.0, 0.018, 0.010)]:
        loft_tube(bm_cor, [((bx * 1.1, by * 1.1, z0), r_top * 0.9, r_top * 0.9),
                           ((bx * 0.5, by * 0.5, z0 + 0.018), r_top * 0.65, r_top * 0.65),
                           ((bx * 0.8, by * 0.8, z0 + 0.034), r_top * 0.85, r_top * 0.85)], segs=10)
    objs.append(new_mesh_obj(f"{prefix}CoralPed", bm_cor, mat=mats["silver_satin"], smooth=True))

    # Real hinge barrel connecting both concave clam halves at the back!
    hinge_pos = (0.0, 0.032, z0 + 0.048)
    objs.append(make_lathe(f"{prefix}Hinge", [(0.0055, -0.014), (0.0055, 0.014)], segments=14,
                           center=hinge_pos, rot_euler=(0, math.pi / 2, 0), mat=mats["silver"]))
    # Note right-hand rule around +X: -X rotation lifts -Y shell upward toward +Z!
    objs.extend(_concave_clam_half(f"{prefix}Bot", hinge_pos, open_angle=0.06, is_top=False))
    objs.extend(_concave_clam_half(f"{prefix}Top", hinge_pos, open_angle=-1.18, is_top=True))

    # Reclining sculpted silver bather nestled snugly INSIDE the golden shell bath cavity!
    bm_f = bmesh.new()
    bz = z0 + 0.033
    # Torso reclining from left headrest toward right pelvis + seamless neck!
    loft_tube(bm_f, [
        ((-0.029, -0.004, bz + 0.015), 0.0055, 0.0055),
        ((-0.022, -0.004, bz + 0.010), 0.009, 0.008),
        ((-0.008, -0.004, bz + 0.005), 0.011, 0.009),
        (( 0.008, -0.004, bz + 0.002), 0.011, 0.009),
    ], segs=12)
    # Head + nose resting on left shell wall looking upward
    add_ellipsoid(bm_f, (-0.033, -0.004, bz + 0.018), (0.0102, 0.0092, 0.0102), (0, -0.35, 0))
    add_ellipsoid(bm_f, (-0.031, -0.004, bz + 0.027), (0.0022, 0.0022, 0.0032))
    # Pair of bent raised knees + shins + feet lounging playfully toward right side of clam!
    for sy, k_off in [(-0.0085, 0.0), (0.0085, 0.005)]:
        loft_tube(bm_f, [
            ((0.007, sy - 0.004, bz + 0.003), 0.0058, 0.0058),
            ((0.022, sy - 0.004, bz + 0.021 + k_off), 0.0048, 0.0048),
            ((0.038, sy - 0.004, bz + 0.005), 0.0038, 0.0038),
        ], segs=10)
        add_ellipsoid(bm_f, (0.042, sy - 0.004, bz + 0.007), (0.0052, 0.0032, 0.0032))
    # Articulated arms resting on chest / holding mirror!
    for sy in (-1, 1):
        loft_tube(bm_f, [
            ((-0.020, sy * 0.011 - 0.004, bz + 0.010), 0.0038, 0.0038),
            ((-0.010, sy * 0.014 - 0.004, bz + 0.015), 0.0034, 0.0034),
            ((-0.004, sy * 0.004 - 0.004, bz + 0.020), 0.0032, 0.0032),
        ], segs=8)
    objs.append(new_mesh_obj(f"{prefix}Bather", bm_f, mat=mats["silver"], smooth=True))

    if is_lady:
        # Lady: flowing golden hair + golden hand mirror + adorable golden frog with green eyes on front plinth!
        bm_hr = bmesh.new()
        for sy in (-0.007, 0.0, 0.007):
            loft_tube(bm_hr, [((-0.036, sy - 0.004, bz + 0.022), 0.0042, 0.0042),
                              ((-0.047, sy - 0.004, bz + 0.014), 0.0036, 0.0036)], segs=8)
        objs.append(new_mesh_obj(f"{prefix}Hair", bm_hr, mat=mats["gold"], smooth=True))
        objs.append(make_lathe(f"{prefix}Mirror", [(0.0014, 0), (0.0014, 0.009), (0.0055, 0.014), (0.0055, 0.017), (0.0, 0.018)],
                               segments=12, center=(-0.004, -0.004, bz + 0.016), rot_euler=(0.25, -0.55, 0), mat=mats["gold"]))
        # Adorable golden frog prince perched on front-right plinth!
        bm_frg = bmesh.new()
        add_ellipsoid(bm_frg, (0.024, -0.032, z0 + 0.007), (0.011, 0.010, 0.007))
        add_ellipsoid(bm_frg, (0.024, -0.038, z0 + 0.010), (0.008, 0.006, 0.005))
        objs.append(new_mesh_obj(f"{prefix}Frog", bm_frg, mat=mats["gold"], smooth=True))
        bm_fe = bmesh.new()
        for ex in (-0.0045, 0.0045):
            add_ellipsoid(bm_fe, (0.024 + ex, -0.040, z0 + 0.014), (0.0024, 0.0024, 0.0024))
        objs.append(new_mesh_obj(f"{prefix}FrogEyes", bm_fe, mat=mats["enamel_green"], smooth=True))
    else:
        # Gentleman: Roman golden laurel wreath + golden slipper inside top shell + folded silver newspaper on plinth!
        objs.append(make_lathe(f"{prefix}Laurel", [(0.009, 0), (0.0115, 0), (0.0115, 0.0035), (0.009, 0.0035)],
                               segments=16, center=(-0.035, -0.004, bz + 0.020), rot_euler=(0, -0.55, 0),
                               mat=mats["gold"], cap_bottom=False, cap_top=False))
        objs.append(make_beveled_box(f"{prefix}News", (0.036, 0.018, 0.004), (0.028, -0.030, z0 + 0.003),
                                     bevel=0.001, rot_euler=(0, 0, 0.42), mat=mats["silver_satin"]))
        # Golden slipper resting flush against the concave gold interior of the raised upper shell!
        objs.append(make_beveled_box(f"{prefix}Slipper", (0.016, 0.006, 0.007), (0.0, 0.015, z0 + 0.088),
                                     bevel=0.0015, rot_euler=(-1.05, 0, -0.25), mat=mats["gold"]))
    return objs


def build_p030_gentleman_bath(mats): return _build_clam_bath("P030", mats, False)
def build_p035_lady_bath(mats): return _build_clam_bath("P035", mats, True)


# =====================================================================
# 20. P040 — LEDA AND THE SWAN (Standing Leda on Rippling Silver Pond + Graceful Swan!)
# =====================================================================
def build_p040_leda_swan(mats):
    objs, z0 = make_plinth("P040Base", w=0.13, d=0.11, h=0.022, mats=mats, stone_key="black_granite", sig_text="Frank Meisler")
    # Rippling sculpted silver pond covering the top of the black granite plinth + dark pond stones!
    bm_pond = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_pond, u_segments=28, v_segments=10, radius=1.0)
    for v in res["verts"]:
        ang = math.atan2(v.co.y, v.co.x)
        wob = 1.0 + 0.12 * math.sin(ang * 3.0) + 0.06 * math.cos(ang * 5.0)
        v.co.x *= 0.052 * wob
        v.co.y *= 0.040 * wob
        v.co.z = max(0.0, v.co.z) * 0.0055
    bmesh.ops.translate(bm_pond, verts=bm_pond.verts, vec=Vector((0.0, 0.0, z0)))
    objs.append(new_mesh_obj("P040Pond", bm_pond, mat=mats["silver"], smooth=True))
    bm_rk = bmesh.new()
    add_ellipsoid(bm_rk, (-0.018, -0.022, z0 + 0.006), (0.011, 0.008, 0.005))
    add_ellipsoid(bm_rk, (0.002, -0.026, z0 + 0.005), (0.008, 0.006, 0.004))
    objs.append(new_mesh_obj("P040Rocks", bm_rk, mat=mats["bronze_dark"], smooth=True))

    # Standing Leda on left (-X) with draped golden tunic, bare SILVER legs, and sculpted top chignon bun!
    lz0 = z0 + 0.004
    leda_x, leda_rot = -0.032, -0.22
    objs.extend(make_sculpted_figure(
        "P040Leda", height=0.116, base_center=(leda_x, 0.0, lz0), mats=mats,
        coat_mat_key="gold_antique", accent_mat_key="silver", face_mat_key="silver",
        hat_mat_key="silver_satin", hat_style="none", beard=False, vest_style="none", rot_z=leda_rot,
        left_arm_pts=[((-0.016, 0, 0.082), 0.0048, 0.0048), ((-0.022, -0.008, 0.062), 0.0042, 0.0042), ((-0.014, -0.014, 0.052), 0.0038, 0.0038)],
        right_arm_pts=[((0.016, 0, 0.082), 0.0048, 0.0048), ((0.022, -0.008, 0.062), 0.0042, 0.0042), ((0.012, -0.014, 0.052), 0.0038, 0.0038)],
    ))
    # Chignon hair bun seated snugly on Leda's crown + rotated silver shin sleeves matching Leda's stance!
    bm_lb = bmesh.new()
    add_ellipsoid(bm_lb, (leda_x, 0.003, lz0 + 0.106), (0.0062, 0.0066, 0.0054))
    objs.append(new_mesh_obj("P040LedaBun", bm_lb, mat=mats["silver_satin"], smooth=True))
    bm_ll = bmesh.new()
    for sx in (-0.0084, 0.0084):
        loft_tube(bm_ll, [((sx, 0, lz0 + 0.044), 0.0068, 0.0068), ((sx, 0, lz0 + 0.003), 0.0052, 0.0052)], segs=10)
    bmesh.ops.rotate(bm_ll, cent=(0, 0, 0), matrix=Euler((0, 0, leda_rot)).to_matrix(), verts=bm_ll.verts)
    bmesh.ops.translate(bm_ll, verts=bm_ll.verts, vec=Vector((leda_x, 0.0, 0.0)))
    objs.append(new_mesh_obj("P040LedaLegs", bm_ll, mat=mats["silver"], smooth=True))

    # Graceful gliding silver Swan on right (+X) with rounded chest, smooth S-neck, folded wings & golden beak!
    bm_sw = bmesh.new()
    sx0 = 0.028
    # Plump feathered swan body + rounded breast + upturned pointed tail
    add_ellipsoid(bm_sw, (sx0 - 0.004, 0.0, lz0 + 0.018), (0.024, 0.017, 0.016))
    loft_tube(bm_sw, [
        ((sx0 - 0.016, 0.0, lz0 + 0.017), 0.014, 0.014),
        ((sx0 + 0.004, 0.0, lz0 + 0.018), 0.017, 0.017),
        ((sx0 + 0.022, 0.0, lz0 + 0.021), 0.012, 0.012),
        ((sx0 + 0.034, 0.0, lz0 + 0.032), 0.003, 0.005),
    ], segs=14)
    # Sculpted folded wings hugging both sides of swan back
    for wy in (-1, 1):
        add_ellipsoid(bm_sw, (sx0 + 0.006, wy * 0.014, lz0 + 0.022), (0.022, 0.006, 0.012), (wy * 0.18, -0.22, 0))
    # Smooth high-resolution S-curved swan neck rising to waist/chest height (ZERO clipping with Leda!)
    loft_tube(bm_sw, [
        ((sx0 - 0.016, 0.0, lz0 + 0.020), 0.0080, 0.0080),
        ((sx0 - 0.014, 0.0, lz0 + 0.036), 0.0058, 0.0058),
        ((sx0 - 0.011, 0.0, lz0 + 0.052), 0.0048, 0.0048),
        ((sx0 - 0.013, 0.0, lz0 + 0.064), 0.0046, 0.0046),
        ((sx0 - 0.019, 0.0, lz0 + 0.068), 0.0052, 0.0052),
        ((sx0 - 0.025, 0.0, lz0 + 0.065), 0.0045, 0.0045),
    ], segs=12)
    objs.append(new_mesh_obj("P040Swan", bm_sw, mat=mats["silver_satin"], smooth=True))
    # Delicate golden swan beak angled down-left cleanly with generous air gap from Leda!
    bm_bk = bmesh.new()
    loft_tube(bm_bk, [
        ((sx0 - 0.025, 0.0, lz0 + 0.064), 0.0032, 0.0032),
        ((sx0 - 0.032, 0.0, lz0 + 0.057), 0.0014, 0.0014),
    ], segs=8)
    objs.append(new_mesh_obj("P040SwanBeak", bm_bk, mat=mats["gold"], smooth=True))
    return objs


# =====================================================================
# 21. SP-COLUM — COLUMBUS PANEL (Walnut H-Stand + Brass Rods + Contoured Silver Relief Panel!)
# =====================================================================
def build_sp_colum_panel(mats):
    objs = []
    # Monumental polished walnut H-shaped floor/table stand + twin vertical walnut & brass stanchions!
    objs.append(make_beveled_box("ColCross", (0.72, 0.06, 0.065), (0, 0, 0.032), bevel=0.004, mat=mats["walnut_wood"]))
    for sx in (-1, 1):
        objs.append(make_beveled_box(f"ColFoot_{sx}", (0.065, 0.34, 0.065), (sx * 0.34, 0, 0.032), bevel=0.004, mat=mats["walnut_wood"]))
        objs.append(make_lathe(f"ColPost_{sx}", [(0.022, 0), (0.018, 0.82), (0.012, 0.87), (0.0, 0.90)],
                               segments=20, center=(sx * 0.34, 0, 0.064), mat=mats["walnut_wood"]))
        for bz in (0.064, 0.24, 0.78):
            objs.append(make_lathe(f"ColCollar_{sx}_{bz:.2f}", [(0.025, 0), (0.025, 0.024)],
                                   segments=20, center=(sx * 0.34, 0, bz), mat=mats["gold_antique"]))
            if bz > 0.1:
                objs.append(make_beveled_box(f"ColBrk_{sx}_{bz:.2f}", (0.10, 0.014, 0.018), (sx * 0.29, 0, bz + 0.012),
                                             bevel=0.002, mat=mats["gold_antique"]))

    # Sculpted contoured 3D Santa Maria & Columbus metallic relief panel suspended between stanchions!
    def columbus_relief(u, v):
        # Protruding ship bow & hull bottom-center + Columbus bust & circular astrolabe center + arched canopy top!
        h_bow = 0.075 * math.exp(-(((u - 0.50) / 0.26) ** 2 + ((v - 0.34) / 0.26) ** 2) * 1.4)
        h_fig = 0.055 * math.exp(-(((u - 0.52) / 0.22) ** 2 + ((v - 0.64) / 0.16) ** 2) * 1.6)
        h_sail = 0.060 * math.exp(-(((u - 0.54) / 0.42) ** 2 + ((v - 0.92) / 0.12) ** 2) * 1.6)
        return min(0.088, max(h_bow, h_fig, h_sail))

    objs.extend(_make_photo_relief_stele(
        "ColPanel", os.path.join(REF_BASE, "SP-COLUM", "00.jpg"),
        crop_box=(0.272, 0.048, 0.628, 0.692), sw=0.52, sh=0.68, sd=0.024,
        center_xy=(0.0, 0.0), z0=0.18, slab_mat=mats["silver_satin"],
        metallic=0.86, roughness=0.28, relief_fn=columbus_relief
    ))
    return objs


# =====================================================================
# 22. SP01 — HERZL PLAQUE (Salmon-Beige Marble + Contoured Bronze Herzl + Revolving Jerusalem Sphere!)
# =====================================================================
def build_sp01_herzl_plaque(mats):
    objs, z0 = make_plinth("SP01Base", w=0.215, d=0.130, h=0.024, mats=mats, stone_key="beige_marble", sig_text=None)
    plq = make_signature_plaque_material("FM_SP01Plq", text="THEODOR HERZL", bg_mode="gold_plaque")
    objs.append(make_beveled_box("SP01PlqBlk", (0.140, 0.032, 0.024), (0.004, -0.030, z0 + 0.012), bevel=0.002, mat=mats["beige_marble"]))
    objs.append(make_textured_quad("SP01PlqFace", 0.122, 0.018, center=(0.004, -0.047, z0 + 0.012), mat=plq, thickness=0.002))

    def herzl_relief(u, v):
        h_hd = 0.032 * math.exp(-(((u - 0.62) / 0.22) ** 2 + ((v - 0.64) / 0.18) ** 2) * 1.5)
        h_sh = 0.028 * math.exp(-(((u - 0.60) / 0.28) ** 2 + ((v - 0.34) / 0.22) ** 2) * 1.4)
        return min(0.036, max(h_hd, h_sh))

    objs.extend(_make_photo_relief_stele(
        "SP01Stele", os.path.join(REF_BASE, "SP01", "00.jpg"),
        crop_box=(0.240, 0.032, 0.712, 0.805), sw=0.195, sh=0.290, sd=0.026,
        center_xy=(0.014, 0.020), z0=z0, slab_mat=mats["beige_marble"],
        metallic=0.26, roughness=0.36, relief_fn=herzl_relief
    ))
    join_objects(objs, name="SP01_StaticPlaque")
    globe = _make_mini_jerusalem_revolve_globe("SP01", 0.046, (-0.072, -0.002, z0 + 0.185), mats)
    return [globe]


# =====================================================================
# 23. SP02 — EINSTEIN AWARD (Black Granite E=mc² Chalkboard + Contoured Silver Einstein + Revolving Sphere!)
# =====================================================================
def build_sp02_einstein_award(mats):
    objs, z0 = make_plinth("SP02Base", w=0.230, d=0.135, h=0.026, mats=mats, stone_key="black_granite", sig_text=None)

    def einstein_relief(u, v):
        h_hd = 0.032 * math.exp(-(((u - 0.28) / 0.22) ** 2 + ((v - 0.62) / 0.18) ** 2) * 1.5)
        h_coat = 0.026 * math.exp(-(((u - 0.34) / 0.28) ** 2 + ((v - 0.32) / 0.22) ** 2) * 1.4)
        h_arm = 0.022 * math.exp(-(((u - 0.62) / 0.18) ** 2 + ((v - 0.42) / 0.12) ** 2) * 1.8)
        return min(0.036, max(h_hd, h_coat, h_arm))

    objs.extend(_make_photo_relief_stele(
        "SP02Stele", os.path.join(REF_BASE, "SP02", "00.jpg"),
        crop_box=(0.205, 0.055, 0.728, 0.805), sw=0.205, sh=0.265, sd=0.024,
        center_xy=(-0.012, 0.016), z0=z0, slab_mat=mats["black_granite"],
        metallic=0.30, roughness=0.34, relief_fn=einstein_relief
    ))
    join_objects(objs, name="SP02_StaticPlaque")
    globe = _make_mini_jerusalem_revolve_globe("SP02", 0.046, (0.088, -0.004, z0 + 0.182), mats)
    return [globe]


# =====================================================================
# 24-26. WORLD CITY SPHERES: SP34 (Moscow Silver), SP34-1 (Samara), SP34-2 (Moscow Bronze)
# =====================================================================
def _build_russian_city_sphere(prefix, mats, is_bronze=False, city_label="MOSCOW"):
    stone = "grey_granite" if is_bronze else "green_marble"
    coat = "bronze_rich" if is_bronze else "silver"
    sat = "bronze_rich" if is_bronze else "silver_satin"
    acc = "bronze_highlight" if is_bronze else "gold"
    objs = []
    fh = 0.010
    for i in range(6):
        a = (i / 6.0) * math.tau + math.pi / 6.0
        objs.append(make_lathe(f"{prefix}Ft_{i}", [(0.006, 0), (0.009, 0.003), (0.009, 0.007), (0.006, fh)],
                               segments=14, center=(math.cos(a) * 0.086, math.sin(a) * 0.086, 0.0), mat=mats[acc]))
    objs.append(make_hex_prism(f"{prefix}Base1", radius=0.102, height=0.026, z_bottom=fh, bevel=0.002, rot_z=math.pi / 6.0, mat=mats[stone]))
    objs.append(make_hex_prism(f"{prefix}Base2", radius=0.078, height=0.024, z_bottom=fh + 0.026, bevel=0.002, rot_z=math.pi / 6.0, mat=mats[stone]))
    plq = make_signature_plaque_material(f"FM_{prefix}Plq", text=city_label, bg_mode="gold_plaque")
    objs.append(make_textured_quad(f"{prefix}Plq", 0.074, 0.016, center=(0, -0.090, fh + 0.013), mat=plq, thickness=0.002))
    z_col = fh + 0.050
    objs.append(make_lathe(f"{prefix}Col", [(0.026, 0), (0.026, 0.068)], segments=26, center=(0, 0, z_col), mat=mats[sat]))
    objs.append(make_lathe(f"{prefix}ColG", [(0.027, 0), (0.029, 0.003), (0.029, 0.014), (0.027, 0.017)],
                           segments=26, center=(0, 0, z_col + 0.036), mat=mats[acc]))
    join_objects(objs, name=f"{prefix}_StaticStand")

    R = 0.118
    cz = z_col + 0.066 + R
    sph = []
    st_mat = make_filigree_metal_material(
        f"FM_{prefix}LowTex",
        base_rgb=(132, 92, 54) if is_bronze else (196, 194, 190),
        dark_rgb=(42, 26, 14) if is_bronze else (68, 64, 60),
        metallic=0.90, roughness=0.34, pattern="stone"
    )
    bm_low = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_low, u_segments=40, v_segments=22, radius=R * 0.94)
    for v in res["verts"]:
        if v.co.z > 0.004:
            v.co.z = 0.004
    sph.append(new_mesh_obj(f"{prefix}LowBowl", bm_low, mat=st_mat, smooth=True))

    # Kremlin walls, St. Basil's onion domes & spires across 3 ascending tiers!
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    for ring_z, n_b, r_f, bh_base in [(0.002, 18, 0.90, 0.050), (0.044, 14, 0.66, 0.054), (0.078, 8, 0.38, 0.046)]:
        rr = R * r_f
        for i in range(n_b):
            ang = (i / n_b) * math.tau + ring_z * 9.0
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, ring_z))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
            bh = bh_base * (0.76 + 0.48 * ((i * 5) % 4) / 3.0)
            make_arch_building_bm(bm_s, bm_d, bm_g, width=0.028, height=bh, depth=0.022,
                                  mat_offset_matrix=m_off, n_arches=2, roof_style="dome")
            if i % 2 == 0:
                # Iconic Russian onion-dome spire crowning cathedral towers!
                add_ellipsoid(bm_g, pos + Vector((0, 0, bh + 0.012)), (0.007, 0.007, 0.016))
    sph.append(new_mesh_obj(f"{prefix}CityS", bm_s, mat=mats[coat], smooth=False))
    sph.append(new_mesh_obj(f"{prefix}CityD", bm_d, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj(f"{prefix}CityG", bm_g, mat=mats[acc], smooth=True))
    # Central Spasskaya/Cathedral golden spire crowning apex!
    sph.append(make_lathe(f"{prefix}Apex", [(0.018, 0), (0.014, 0.036), (0.008, 0.068), (0.002, 0.095), (0.0, 0.100)],
                          segments=18, center=(0, 0, R * 0.78), mat=mats[acc]))

    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, cz))
    return [globe]


def build_sp34_moscow(mats): return _build_russian_city_sphere("SP34", mats, False, "MOSCOW")
def build_sp34_1_samara(mats): return _build_russian_city_sphere("SP34_1", mats, False, "SAMARA")
def build_sp34_2_moscow_bronze(mats): return _build_russian_city_sphere("SP34_2", mats, True, "MOSCOW")


SPECS = {
    "A060":     {"dims": {"height": 36.0, "width": 18.0, "length": 12.0}, "fn": build_a060_concerto},
    "A070":     {"dims": {"height": 36.0, "width": 18.0, "length": 12.0}, "fn": build_a070_concerto_bronze},
    "A150":     {"dims": {"height": 37.0, "width": 14.0, "length": 11.5}, "fn": build_a150_city_train},
    "A220":     {"dims": {"height": 42.0, "width": 25.0, "length": 15.0}, "fn": build_a220_freewheeler},
    "A350":     {"dims": {"height": 48.0, "width": 26.0, "length": 33.0}, "fn": build_a350_film_maker},
    "B010":     {"dims": {"height": 50.0, "width": 33.0, "length": 25.0}, "fn": build_b010_freud},
    "B030":     {"dims": {"height": 58.0, "width": 22.0, "length": 20.0}, "fn": build_b030_toulouse_lautrec},
    "B070":     {"dims": {"height": 44.0, "width": 26.0, "length": 29.0}, "fn": build_b070_mother_child},
    "B140":     {"dims": {"height": 69.0, "width": 50.0, "length": 29.0}, "fn": build_b140_van_gogh},
    "B300":     {"dims": {"height": 95.0, "width": 55.0, "length": 33.0}, "fn": build_b300_marc_chagall},
    "B320":     {"dims": {"height": 71.0, "width": 55.0, "length": 29.0}, "fn": build_b320_vysotsky},
    "B350":     {"dims": {"height": 58.0, "width": 51.0, "length": 22.0}, "fn": build_b350_picasso},
    "B380":     {"dims": {"height": 23.0, "width": 14.0, "length": 18.0}, "fn": build_b380_mini_freud},
    "B390":     {"dims": {"height": 29.0, "width": 21.0, "length": 22.0}, "fn": build_b390_freud_fantasy},
    "B470":     {"dims": {"height": 70.0, "width": 63.0, "length": 28.0}, "fn": build_b470_rembrandt},
    "B700":     {"dims": {"height": 50.0, "width": 38.0, "length": 36.0}, "fn": build_b700_dali},
    "C230":     {"dims": {"height": 21.0, "width": 14.5, "length": 2.5},  "fn": build_c230_book},
    "P030":     {"dims": {"height": 12.0, "width": 13.0, "length": 9.0},  "fn": build_p030_gentleman_bath},
    "P035":     {"dims": {"height": 12.0, "width": 13.0, "length": 9.0},  "fn": build_p035_lady_bath},
    "P040":     {"dims": {"height": 14.0, "width": 13.0, "length": 11.5}, "fn": build_p040_leda_swan},
    "SP-COLUM": {"dims": {"height": 95.0, "width": 84.0, "length": 34.0}, "fn": build_sp_colum_panel},
    "SP01":     {"dims": {"height": 33.0, "width": 24.0, "length": 14.0}, "fn": build_sp01_herzl_plaque, "revolve": "RevolveGlobe"},
    "SP02":     {"dims": {"height": 30.0, "width": 26.0, "length": 14.5}, "fn": build_sp02_einstein_award, "revolve": "RevolveGlobe"},
    "SP34":     {"dims": {"height": 42.0, "width": 32.0, "length": 32.0}, "fn": build_sp34_moscow, "revolve": "RevolveGlobe"},
    "SP34-1":   {"dims": {"height": 38.0, "width": 28.0, "length": 28.0}, "fn": build_sp34_1_samara, "revolve": "RevolveGlobe"},
    "SP34-2":   {"dims": {"height": 42.0, "width": 32.0, "length": 32.0}, "fn": build_sp34_2_moscow_bronze, "revolve": "RevolveGlobe"},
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
        join_objects(objs, name=f"Univ_{sku}")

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
