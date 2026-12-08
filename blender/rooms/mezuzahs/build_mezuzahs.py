"""
Refined Bespoke Blender model builders for ALL 17 unique SKUs in Room 2: MEZUZAHS (34 catalog pieces).

Every single piece verified and refined directly against frank-meisler.com photography:
  F040, F045       : ZION MEZUZAH (Silver/Gold & Bronze) — rounded arched crown, lapis, 'ציון', exposed Klaf
  F050             : BAR MITZVAH MEZUZAH (ON A BASE) — silver Torah Ark, rimonim finials, lapis, gold heraldic crest, pink marble L-stand on 4 brass feet
  F060             : MAGEN DAVID MEZUZAH — exposed Klaf cylinder, top circular Star disc, bold 3D golden Star of David (zero Z-fighting)
  F070             : GEFEN MEZUZAH — exposed Klaf scroll behind sinuous 3D golden grapevine, 3-lobed vine leaves, grape clusters & lapis dome
  F080, F080-S     : TOLEDO MEZUZAH — twin pairs of fluted columns, Moorish horseshoe filigree arch, stacked vertical 'ש/ד/י', 2-3 lapis gems
  F090             : TWELVE TRIBES MEZUZAH — twin gold columns, golden crown dome, 5 stacked silver/gold tribal relief drums
  F100, F100-Silver: SHALOM MEZUZAH — Jerusalem turret crown + oval lapis, Hebrew oval rim, exposed Klaf, open left arched-gate Star door
  F120, F130       : INDEPENDENCE MEZUZAH (tilted) & LARGE (25cm upright) — silver Hebrew-inscribed scroll drum, broad gold ring caps, golden Star medallion
  F140             : MENORAH MEZUZAH — exposed Klaf behind smooth 7-branched golden Menorah, curved Hebrew gold arch, sculpted golden Dove atop!
  F200, F201       : GATE MEZUZAH (Silver/Gold & Mahogany Bronze) — rounded arched crown, cobalt lapis, 'שלום', exposed Klaf
  F210             : JERUSALEM MEZUZAH — multi-turret Jerusalem crown + lapis, curved 'ירושלים' arch over exposed Klaf
  Q                : Parchment/Klaf/Scroll — slender aged mottled parchment roll with spiral ends & hand-scribed 'שדי'
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from blender.lib.materials import (
    FONT_SANS_BOLD,
    _fbm_noise,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    get_material_palette,
    make_hebrew_banner_material,
    make_klaf_scroll_material,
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
    make_menorah_relief,
    make_textured_quad,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/mezuzahs"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/mezuzahs"
GLB_BASE = "/workspace/models/mezuzahs"


def make_silver_inscribed_scroll_material(name="FM_IndScrollSilver"):
    """Brushed silver metallic cylindrical scroll engraved with dense Hebrew Declaration text (F120/F130!)."""
    w, h = 512, 768
    img = Image.new("RGB", (w, h), (218, 214, 206))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_SANS_BOLD, 24)
    lines = [
        "בארץ ישראל קם העם היהודי",
        "בה עוצבה דמותו הרוחנית",
        "הדתית והמדינית בה חי חיי",
        "קוממיות ממלכתית בה יצר",
        "נכסי תרבות לאומיים וכלל",
        "אנושיים והוריש לעולם כולו",
        "את ספר הספרים הנצחי לאחר",
        "שהוגלה העם מארצו בכוח הזרוע",
        "שמר לה אמונים בכל ארצות",
        "פזוריו ולא חדל מתפילה ומתקוה",
        "לשוב לארצו ולחדש בתוכה את",
        "חירותו המדינית מתוך קשר",
        "היסטורי ומסורתי זה חתרו",
        "היהודים בכל דור לשוב ולהאחז",
        "במולדתם העתיקה ובדורות האחרונים",
        "שבו לארצם בהמונים וחלוצים",
        "ומעפילים ומגינים הפריחו נשמות",
        "החיו שפתם העברית בנו כפרים",
        "וערים והקימו ישוב גדל והולך",
        "השליט על משקו ותרבותו שוחר",
    ]
    y = 26
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=f)
        tw = bb[2] - bb[0]
        d.text(((w - tw) / 2, y), ln, fill=(36, 32, 28), font=f)
        y += 35
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.2)
    return _make_bsdf_mat(name, metallic=0.68, roughness=0.30, color_img=c_img, normal_img=n_img, normal_strength=0.32)


def make_vertical_shaddai_material(name="FM_VertShaddai", all_silver=False):
    """Dark Moorish filigree lattice panel with bold vertically stacked Hebrew 'ש / ד / י' (F080 / F080-S)."""
    w, h = 256, 640
    bg = (22, 20, 18)
    fil = (195, 192, 186) if all_silver else (175, 134, 48)
    let = (232, 230, 226) if all_silver else (238, 198, 92)
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    # Fine Moorish diamond lattice filigree background
    step = 28
    for y in range(-w, h + w, step):
        d.line([(0, y), (w, y + w)], fill=fil, width=3)
        d.line([(w, y), (0, y + w)], fill=fil, width=3)
    for y in range(16, h, step):
        for x in range(16, w, step):
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=bg, outline=fil, width=2)
    # Bold vertical stacked Hebrew ש / ד / י
    f = ImageFont.truetype(FONT_SANS_BOLD, 128)
    for ch, cy in [("ש", 130), ("ד", 295), ("י", 455)]:
        bb = d.textbbox((0, 0), ch, font=f)
        tw = bb[2] - bb[0]
        for ox, oy in [(-4, 0), (4, 0), (0, -4), (0, 4)]:
            d.text(((w - tw) / 2 + ox, cy + oy), ch, fill=(14, 12, 10), font=f)
        d.text(((w - tw) / 2, cy), ch, fill=let, font=f)
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=False)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.6)
    return _make_bsdf_mat(name, metallic=0.86, roughness=0.30, color_img=c_img, normal_img=n_img, normal_strength=0.45)


def make_aged_parchment_q_material(name="FM_KlafAgedQ"):
    """Authentic mottled cream-ochre aged kosher Klaf scroll with hand-scribed 'שדי' matching Q/00.jpg."""
    w, h = 512, 768
    n1 = _fbm_noise(256, seed=711, octaves=5)
    n2 = _fbm_noise(256, seed=719, octaves=4)
    n1_arr = np.asarray(Image.fromarray((n1 * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0
    n2_arr = np.asarray(Image.fromarray((n2 * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0

    # Organic aged sheepskin mottling
    base = np.array([0.66, 0.56, 0.39], dtype=np.float32)
    hi = np.array([0.84, 0.77, 0.62], dtype=np.float32)
    stain = np.array([0.44, 0.35, 0.22], dtype=np.float32)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        col = base[c] * (1.0 - n1_arr) + hi[c] * n1_arr
        st_m = np.clip((n2_arr - 0.58) * 2.5, 0.0, 1.0)
        col = col * (1.0 - st_m * 0.65) + stain[c] * (st_m * 0.65)
        arr[:, :, c] = col
    img = Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(img)
    # Subtle rolled overlap seam & crisp black hand-scribed 'שדי'
    d.line([(int(w * 0.22), 0), (int(w * 0.22), h)], fill=(95, 76, 48), width=4)
    f = ImageFont.truetype(FONT_SANS_BOLD, 56)
    txt = "שדי"
    bb = d.textbbox((0, 0), txt, font=f)
    tw = bb[2] - bb[0]
    d.text(((w - tw) / 2, int(h * 0.22)), txt, fill=(28, 20, 14), font=f)
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=0.7)
    return _make_bsdf_mat(name, metallic=0.0, roughness=0.78, color_img=c_img, normal_img=n_img, normal_strength=0.18)


def make_uv_cylinder(name, radius, height, center=(0, 0, 0), segs=28, mat=None,
                     u_span=1.0, u_offset=0.0, rot_euler=(0, 0, 0)):
    bm = bmesh.new()
    hh = height * 0.5
    bot, top = [], []
    for i in range(segs + 1):
        t = i / segs
        ang = -math.pi * 1.5 + t * math.tau
        x = math.cos(ang) * radius
        y = math.sin(ang) * radius
        bot.append(bm.verts.new((x, y, -hh)))
        top.append(bm.verts.new((x, y, hh)))
    uv = bm.loops.layers.uv.verify()
    for i in range(segs):
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        u0 = u_offset + (i / segs) * u_span
        u1 = u_offset + ((i + 1) / segs) * u_span
        for loop, uvco in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            loop[uv].uv = uvco
    cb = bm.verts.new((0, 0, -hh))
    ct = bm.verts.new((0, 0, hh))
    for i in range(segs):
        fb = bm.faces.new((cb, bot[i + 1], bot[i]))
        ft = bm.faces.new((ct, top[i], top[i + 1]))
        for f in (fb, ft):
            for loop in f.loops:
                loop[uv].uv = (0.05, 0.05)

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=None)


def make_l_stand(name, width, height, foot_depth, slab_t, mat):
    """Seamless L-shaped stone gallery display stand (flush rear corner — zero gap!)."""
    objs = []
    foot_h = 0.011
    y_back = foot_depth * 0.5 - slab_t * 0.5
    # Foot spans full depth cleanly to rear of Back!
    objs.append(make_beveled_box(
        f"{name}_Foot", (width, foot_depth, foot_h),
        center=(0.0, 0.0, foot_h * 0.5), bevel=0.0008, mat=mat, uv_scale=8.0
    ))
    objs.append(make_beveled_box(
        f"{name}_Back", (width, slab_t, height - foot_h + 0.002),
        center=(0.0, y_back, foot_h - 0.002 + (height - foot_h + 0.002) * 0.5),
        bevel=0.0008, mat=mat, uv_scale=8.0
    ))
    return objs, (y_back - slab_t * 0.5)


def make_lapis_cabochon(name, rx, rz, depth, center, mat_lapis, mat_bezel=None):
    objs = []
    if mat_bezel is not None:
        bm_r = bmesh.new()
        segs = 24
        ri_x, ri_z = rx * 0.94, rz * 0.94
        ro_x, ro_z = rx * 1.24, rz * 1.24
        y0, y1 = -depth * 0.35, depth * 0.55
        fi, fo, bi, bo = [], [], [], []
        for i in range(segs):
            a = (i / segs) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            fi.append(bm_r.verts.new((ca * ri_x, y0, sa * ri_z)))
            fo.append(bm_r.verts.new((ca * ro_x, y0, sa * ro_z)))
            bi.append(bm_r.verts.new((ca * ri_x, y1, sa * ri_z)))
            bo.append(bm_r.verts.new((ca * ro_x, y1, sa * ro_z)))
        for i in range(segs):
            ni = (i + 1) % segs
            bm_r.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
            bm_r.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
            bm_r.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
            bm_r.faces.new((bi[i], fi[i], fi[ni], bi[ni]))
        bmesh.ops.translate(bm_r, verts=bm_r.verts, vec=Vector(center))
        objs.append(new_mesh_obj(f"{name}_Bezel", bm_r, mat=mat_bezel, smooth=True))

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=1.0)
    bmesh.ops.scale(bm, vec=(rx, depth * 0.72, rz), verts=bm.verts)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((center[0], center[1] - depth * 0.12, center[2])))
    objs.append(new_mesh_obj(name, bm, mat=mat_lapis, smooth=True))
    return objs


def make_fluted_column(name, r, h, center, mat):
    prof = [
        (r * 1.32, 0.0), (r * 1.32, h * 0.05), (r * 1.05, h * 0.08),
        (r * 0.96, h * 0.12), (r * 0.92, h * 0.88), (r * 1.08, h * 0.92),
        (r * 1.34, h * 0.96), (r * 1.34, h),
    ]
    return make_lathe(name, prof, segments=16, center=center, mat=mat, smooth=True)


def make_filigree_strips(name, x, y, z_bot, z_top, w, d, mat_dark, mat_metal):
    objs = [make_beveled_box(f"{name}_bg", (w, d * 0.6, z_top - z_bot), (x, y + d * 0.2, (z_bot + z_top) * 0.5), bevel=0.0002, mat=mat_dark)]
    n = max(4, int((z_top - z_bot) / max(w * 0.9, 0.005)))
    step = (z_top - z_bot) / n
    for i in range(n):
        zc = z_bot + (i + 0.5) * step
        objs.append(make_beveled_box(f"{name}_d{i}", (w * 0.55, d * 0.9, w * 0.55), (x, y - d * 0.15, zc),
                                     bevel=0.0002, rot_euler=(0, math.pi / 4, 0), mat=mat_metal))
    return objs


def make_arch_ribbon(name, cx, cz, r_in, r_out, depth, y_off, mat, segs=24, with_uv=False):
    bm = bmesh.new()
    y0, y1 = y_off - depth * 0.5, y_off + depth * 0.5
    fi, fo, bi, bo = [], [], [], []
    for i in range(segs + 1):
        a = (i / segs) * math.pi
        ca, sa = math.cos(a), math.sin(a)
        fi.append(bm.verts.new((cx + ca * r_in, y0, cz + sa * r_in)))
        fo.append(bm.verts.new((cx + ca * r_out, y0, cz + sa * r_out)))
        bi.append(bm.verts.new((cx + ca * r_in, y1, cz + sa * r_in)))
        bo.append(bm.verts.new((cx + ca * r_out, y1, cz + sa * r_out)))
    uv = bm.loops.layers.uv.verify() if with_uv else None
    for i in range(segs):
        ff = bm.faces.new((fi[i], fo[i], fo[i + 1], fi[i + 1]))
        if with_uv:
            u0, u1 = 1.0 - (i / segs), 1.0 - ((i + 1) / segs)
            for loop, uvco in zip(ff.loops, [(u0, 0.0), (u0, 1.0), (u1, 1.0), (u1, 0.0)]):
                loop[uv].uv = uvco
        bm.faces.new((bo[i], bi[i], bi[i + 1], bo[i + 1]))
        bm.faces.new((fo[i], bo[i], bo[i + 1], fo[i + 1]))
        bm.faces.new((bi[i], fi[i], fi[i + 1], bi[i + 1]))
    bm.faces.new((bi[0], bo[0], fo[0], fi[0]))
    bm.faces.new((fi[-1], fo[-1], bo[-1], bi[-1]))
    return new_mesh_obj(name, bm, mat=mat, smooth=False if with_uv else True, box_uv_scale=None if with_uv else 8.0)


def make_vine_leaf(name, scale, center, rot_y, mat):
    """Sculpted 3-lobed flat beveled golden grapevine leaf (replaces oval balls!)."""
    pts = [
        (0.0, -0.55), (0.28, -0.35), (0.62, -0.40), (0.48, -0.05),
        (0.70, 0.20), (0.32, 0.26), (0.22, 0.62), (0.0, 0.78),
        (-0.22, 0.62), (-0.32, 0.26), (-0.70, 0.20), (-0.48, -0.05),
        (-0.62, -0.40), (-0.28, -0.35),
    ]
    pts_s = [(x * scale, z * scale) for (x, z) in pts]
    obj = make_extruded_poly(name, pts_s, 0.0022, plane="XZ", bevel=0.0004, mat=mat, smooth=True)
    obj.rotation_euler = Euler((0.0, rot_y, 0.0))
    obj.location = Vector(center)
    return obj


def make_dove_topper(name, width, center, mat):
    """Sculpted golden Dove of Peace perched atop F140 Menorah Mezuzah!"""
    bm = bmesh.new()
    s = width
    # Smooth dove body, chest, upright head/beak, fanned tail, folded wing
    def _ell(cx, cy, cz, rx, ry, rz, rot=(0, 0, 0)):
        res = bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=1.0)
        bmesh.ops.scale(bm, vec=(rx, ry, rz), verts=res["verts"])
        if rot != (0, 0, 0):
            bmesh.ops.rotate(bm, matrix=Euler(rot).to_matrix(), verts=res["verts"])
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((cx, cy, cz)))

    _ell(0.0, 0.0, 0.0, s * 0.42, s * 0.22, s * 0.24, (0, 0.12, 0))
    _ell(-s * 0.28, 0.0, s * 0.22, s * 0.16, s * 0.15, s * 0.18)
    _ell(-s * 0.42, 0.0, s * 0.24, s * 0.10, s * 0.06, s * 0.05)  # beak
    _ell(s * 0.44, 0.0, -s * 0.05, s * 0.26, s * 0.12, s * 0.11, (0, -0.25, 0))  # tail
    _ell(s * 0.06, -s * 0.10, s * 0.10, s * 0.34, s * 0.10, s * 0.18, (0, -0.18, 0))  # wing
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


# =====================================================================
# 1. F040 & F045 — ZION MEZUZAH (Rounded ornate arch crown + 'ציון'!)
# =====================================================================
def build_zion(mats, is_bronze=False):
    objs = []
    m_main = mats["bronze_rich"] if is_bronze else mats["silver"]
    m_acc = mats["bronze_highlight"] if is_bronze else mats["gold"]
    stand_mat = mats["beige_marble"] if is_bronze else mats["black_granite"]
    klaf_mat = make_klaf_scroll_material("FM_KlafZion", mode="exposed")
    zion_mat = make_hebrew_banner_material("FM_ZionText", "ציון",
                                           bg_rgb=(135, 92, 52) if is_bronze else (232, 194, 88),
                                           ink_rgb=(24, 14, 6), font_size=122)

    stand_objs, y_wall = make_l_stand("ZionStand", 0.056, 0.168, 0.044, 0.010, stand_mat)
    objs.extend(stand_objs)

    y0 = y_wall - 0.0085
    zc_bot, zc_top = 0.018, 0.152
    W = 0.040
    # Rounded arched crown silhouette (NO sharp gable!) matching F040/00.jpg & F045/00.jpg
    pts = [(-W * 0.5, zc_bot + 0.010), (W * 0.5, zc_bot + 0.010), (W * 0.5, zc_top - 0.016)]
    for i in range(1, 18):
        a = (i / 18.0) * math.pi
        pts.append((math.cos(a) * W * 0.44, zc_top - 0.016 + math.sin(a) * 0.022))
    pts.append((-W * 0.5, zc_top - 0.016))
    objs.append(make_extruded_poly("ZionBody", pts, 0.015, plane="XZ", offset_axis=y0 + 0.001, bevel=0.0009, mat=m_main, smooth=True))

    # Ornate arched gold/bronze crown hood framing the cobalt lapis gem + twin side mini-turrets!
    objs.append(make_arch_ribbon("ZionCrownArch", 0.0, zc_top - 0.014, 0.011, 0.0185, 0.007, y0 - 0.0068, m_acc))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"ZionSideT_{side}", (0.0075, 0.012, 0.020), (side * 0.0165, y0 - 0.003, zc_top - 0.022), bevel=0.0008, mat=m_main))
        objs.append(make_dome(f"ZionSideD_{side}", 0.0036, 0.9, center=(side * 0.0165, y0 - 0.003, zc_top - 0.012), mat=m_acc))
        objs.extend(make_filigree_strips(f"ZionFil_{side}", side * 0.0162, y0 - 0.0065, zc_bot + 0.016, zc_top - 0.032, 0.0072, 0.0040, mats["cavity_dark"], m_acc))
        objs.append(make_fluted_column(f"ZionCol_{side}", 0.0022, zc_top - zc_bot - 0.052, (side * 0.0108, y0 - 0.0082, zc_bot + 0.018), mat=m_acc))

    # Exposed cylindrical rolled kosher Hebrew parchment scroll + curved inner arch hood above scroll!
    objs.append(make_uv_cylinder("ZionKlaf", radius=0.0086, height=0.088, center=(0.0, y0 - 0.0048, 0.072), mat=klaf_mat, u_span=2.0, u_offset=-0.5))
    objs.append(make_arch_ribbon("ZionScrollArch", 0.0, 0.108, 0.0078, 0.0118, 0.006, y0 - 0.0082, m_acc))

    objs.extend(make_lapis_cabochon("ZionLapis", 0.0046, 0.0046, 0.0046, (0.0, y0 - 0.0088, zc_top - 0.009), mats["lapis"], m_acc))
    objs.append(make_textured_quad("ZionHeader", 0.021, 0.0085, center=(0.0, y0 - 0.0094, zc_top - 0.023), mat=zion_mat, thickness=0.0024))
    objs.append(make_lathe("ZionTopEye", [(0.0035, 0.0), (0.0052, 0.003), (0.0042, 0.007), (0.0, 0.009)],
                           segments=16, center=(0.0, y0 - 0.003, zc_top + 0.004), mat=m_acc))

    objs.append(make_beveled_box("ZionBotBar", (W * 0.88, 0.014, 0.012), (0.0, y0 - 0.0045, zc_bot + 0.011), bevel=0.0014, mat=m_acc))
    objs.append(make_lathe("ZionBotTab", [(0.0035, 0.0), (0.0052, 0.003), (0.0052, 0.008), (0.0030, 0.011)],
                           segments=18, center=(0.0, y0 - 0.004, zc_bot - 0.001), mat=m_main))
    return objs


# =====================================================================
# 2. F050 — BAR MITZVAH MEZUZAH (ON A BASE)
# =====================================================================
def build_bar_mitzvah(mats):
    objs = []
    silver, gold, gold_ant, gold_pol, lapis = mats["silver"], mats["gold"], mats["gold_antique"], mats["gold_polished"], mats["lapis"]
    stand_mat = mats["pink_marble"]

    # 4 turned brass bun feet beneath pink-veined marble L-stand (exact F050/00.jpg detail!)
    foot_h = 0.007
    for fx in (-0.024, 0.024):
        for fy in (-0.032, 0.032):
            objs.append(make_lathe(f"BMBaseFt_{fx:.2f}_{fy:.2f}", [(0.004, 0.0), (0.0065, 0.002), (0.0065, 0.005), (0.004, foot_h)],
                                   segments=16, center=(fx, fy, 0.0), mat=gold_pol))
    objs.append(make_beveled_box("BMBase", (0.070, 0.088, 0.018), (0.0, 0.0, foot_h + 0.009), bevel=0.0012, mat=stand_mat, uv_scale=6.0))
    objs.append(make_beveled_box("BMBack", (0.068, 0.018, 0.162), (0.0, 0.035, foot_h + 0.018 + 0.081), bevel=0.0012, mat=stand_mat, uv_scale=6.0))
    y0 = 0.026 - 0.022

    # Sculptural cylindrical silver Torah Ark case resting on scrolled gold twin feet
    objs.append(make_lathe("BMCase", [
        (0.021, 0.0), (0.024, 0.006), (0.022, 0.014), (0.022, 0.072),
        (0.020, 0.086), (0.015, 0.098), (0.008, 0.106), (0.0, 0.108)
    ], segments=32, center=(0.0, y0, 0.042), mat=silver, smooth=True))

    objs.append(make_lathe("BMCenterFinial", [
        (0.0055, 0.0), (0.0068, 0.004), (0.0045, 0.009), (0.0060, 0.015),
        (0.0034, 0.021), (0.0018, 0.024), (0.0, 0.026)
    ], segments=20, center=(0.0, y0, 0.149), mat=gold, smooth=True))
    for side in (-1, 1):
        # Delicate slender rimonim finials + twin scrolled golden ark feet
        objs.append(make_lathe(f"BMRimon_{side}", [
            (0.0022, 0.0), (0.0024, 0.008), (0.0036, 0.012), (0.0018, 0.016), (0.0, 0.018)
        ], segments=16, center=(side * 0.0155, y0 - 0.003, 0.130), mat=silver, smooth=True))
        objs.append(make_lathe(f"BMFoot_{side}", [
            (0.0050, 0.0), (0.0062, 0.004), (0.0045, 0.010), (0.0038, 0.014)
        ], segments=16, center=(side * 0.014, y0 - 0.006, 0.030), mat=gold, smooth=True))

    objs.extend(make_lapis_cabochon("BMLapis", 0.0052, 0.0064, 0.0050, (0.0, y0 - 0.0195, 0.128), lapis, gold))
    # Sculpted golden Torah Crown crest (3 regal crown lobes + top pearls) above the central Star-of-David cartouche!
    bm_cr = bmesh.new()
    for sx, sz, rr in [(-0.0075, 0.105, 0.0042), (0.0, 0.107, 0.0052), (0.0075, 0.105, 0.0042)]:
        res = bmesh.ops.create_uvsphere(bm_cr, u_segments=12, v_segments=8, radius=1.0)
        bmesh.ops.scale(bm_cr, vec=(rr, 0.0032, rr * 1.15), verts=res["verts"])
        bmesh.ops.translate(bm_cr, verts=res["verts"], vec=Vector((sx, y0 - 0.0228, sz)))
        res_p = bmesh.ops.create_uvsphere(bm_cr, u_segments=10, v_segments=6, radius=0.0018)
        bmesh.ops.translate(bm_cr, verts=res_p["verts"], vec=Vector((sx, y0 - 0.0235, sz + rr * 1.25)))
    objs.append(new_mesh_obj("BMCrownCrest", bm_cr, mat=gold, smooth=True))
    objs.append(make_beveled_box("BMCrownBase", (0.021, 0.0042, 0.0036), (0.0, y0 - 0.0228, 0.100), bevel=0.0007, mat=gold_ant))
    objs.append(make_star_of_david("BMCartouche", radius=0.0135, thickness=0.0042, center=(0.0, y0 - 0.0238, 0.078), mat=gold_ant, ring=True))
    objs.append(make_star_of_david("BMCartoucheInner", radius=0.0085, thickness=0.0052, center=(0.0, y0 - 0.0245, 0.078), mat=gold_pol, ring=False))

    objs.append(make_lathe("BMHinge", [(0.0030, 0.0), (0.0032, 0.024), (0.0030, 0.026)], segments=14, center=(-0.023, y0 - 0.003, 0.068), mat=silver))
    objs.append(make_beveled_box("BMClasp", (0.0055, 0.0045, 0.0075), (0.023, y0 - 0.003, 0.078), bevel=0.001, mat=gold))
    he_mat = make_hebrew_banner_material("FM_BMHe", "ושם לך שלום", bg_rgb=(218, 214, 206), ink_rgb=(36, 30, 22), font_size=68)
    objs.append(make_textured_quad("BMBanner", 0.028, 0.0075, center=(0.0, y0 - 0.0235, 0.050), mat=he_mat, thickness=0.0022))
    return objs


# =====================================================================
# 3. F060 — MAGEN DAVID MEZUZAH (Clean non-Z-fighting 3D Star + flat top medallion!)
# =====================================================================
def build_magen_david(mats):
    objs = []
    silver, gold, gold_pol = mats["silver"], mats["gold"], mats["gold_polished"]
    klaf_mat = make_klaf_scroll_material("FM_KlafMD", mode="exposed")

    stand_objs, y_wall = make_l_stand("MDStand", 0.046, 0.142, 0.056, 0.010, mats["black_granite"])
    objs.extend(stand_objs)
    y0 = y_wall - 0.015

    objs.append(make_uv_cylinder("MDKlaf", radius=0.0094, height=0.082, center=(0.0, y0, 0.068), mat=klaf_mat, u_span=2.0, u_offset=-0.5))
    # Flat slanted circular silver top cap with raised golden Star of David medallion (matches F060/00.jpg!)
    objs.append(make_lathe("MDTopCollar", [(0.0108, 0.0), (0.0114, 0.004), (0.0108, 0.012)], segments=28, center=(0.0, y0, 0.108), mat=silver))
    objs.append(make_lathe("MDTopDisc", [(0.0, 0.0), (0.0115, 0.0), (0.0115, 0.0035), (0.0, 0.0035)],
                           segments=28, center=(0.0, y0 - 0.002, 0.123), rot_euler=(math.pi * 0.42, 0, 0), mat=silver))
    objs.append(make_star_of_david("MDTopStar", radius=0.0085, thickness=0.0026,
                                   center=(0.0, y0 - 0.0048, 0.123), rot_euler=(-0.22, 0, 0), mat=gold_pol, ring=False))
    objs.append(make_lathe("MDBotCap", [(0.0045, 0.0), (0.0095, 0.004), (0.0112, 0.010), (0.0108, 0.017)],
                           segments=28, center=(0.0, y0, 0.012), mat=silver, smooth=True))
    for zring in (0.027, 0.109):
        objs.append(make_lathe(f"MDGoldRing_{zring:.2f}", [(0.0112, 0.0), (0.0118, 0.002), (0.0112, 0.004)],
                               segments=28, center=(0.0, y0, zring), mat=gold_pol))

    # Crisp 3D elongated skeletal Golden Star of David framing the full height of the exposed parchment + gold mounting tabs!
    objs.append(make_star_of_david("MDHeroStar", radius=0.029, thickness=0.0048,
                                   center=(0.0, y0 - 0.0108, 0.068), mat=gold_pol, ring=False,
                                   inner_ratio=0.72, z_scale=1.45))
    for zt in (0.134, 0.012):
        objs.append(make_lathe(f"MDMountTab_{zt:.3f}", [(0.0018, 0.0), (0.0045, 0.0), (0.0045, 0.0028), (0.0018, 0.0028)],
                               segments=18, center=(0.0, y0 - 0.004, zt), rot_euler=(math.pi / 2, 0, 0),
                               mat=gold, cap_bottom=False, cap_top=False))
    return objs


# =====================================================================
# 4. F070 — GEFEN MEZUZAH (Exposed Klaf + Visible Lapis + 3-lobed Vine Leaves!)
# =====================================================================
def build_gefen(mats):
    objs = []
    silver, silver_satin, gold, gold_ant, lapis = mats["silver"], mats["silver_satin"], mats["gold"], mats["gold_antique"], mats["lapis"]
    klaf_mat = make_klaf_scroll_material("FM_KlafGefen", mode="exposed")

    stand_objs, y_wall = make_l_stand("GefStand", 0.054, 0.132, 0.044, 0.010, mats["beige_marble"])
    objs.extend(stand_objs)
    y0 = y_wall - 0.009

    # Architectural silver side pilasters framing EXPOSED WHITE HEBREW PARCHMENT SCROLL!
    objs.append(make_beveled_box("GefBack", (0.030, 0.012, 0.088), (0.0, y0 + 0.002, 0.066), bevel=0.0014, mat=silver_satin))
    objs.append(make_uv_cylinder("GefKlaf", radius=0.0084, height=0.072, center=(0.0, y0 - 0.0038, 0.063), mat=klaf_mat, u_span=2.0, u_offset=-0.5))

    # Arched silver top medallion + prominently visible Cobalt Lapis Lazuli cabochon!
    objs.append(make_dome("GefTopDome", 0.013, 0.72, center=(0.0, y0 + 0.001, 0.108), mat=silver, finial=True))
    objs.extend(make_lapis_cabochon("GefLapis", 0.0044, 0.0044, 0.0046, (0.0, y0 - 0.0108, 0.115), lapis, gold))

    he_top = make_hebrew_banner_material("FM_GefTop", "גפן ממצרים", font_size=64)
    objs.append(make_textured_quad("GefTopBar", 0.036, 0.0085, center=(0.0, y0 - 0.0096, 0.104), mat=he_top, thickness=0.0032))
    objs.append(make_beveled_box("GefBotRim", (0.034, 0.015, 0.0085), (0.0, y0 - 0.002, 0.022), bevel=0.0012, mat=gold_ant))
    objs.append(make_lathe("GefBotTab", [(0.004, 0.0), (0.006, 0.004), (0.005, 0.009)], segments=16, center=(0.0, y0 - 0.003, 0.011), mat=silver))

    # Sinuous 3D Golden Grapevine (Gefen) winding gracefully in front of the exposed parchment!
    bm_v = bmesh.new()
    steps, segs = 36, 10
    rings = []
    for i in range(steps + 1):
        t = i / steps
        vx = math.sin(t * math.pi * 2.2 - 0.4) * 0.0115
        vz = 0.026 + t * 0.074
        vy = y0 - 0.0125 - 0.0022 * math.sin(t * math.pi)
        r = 0.0020 * (1.0 - 0.25 * t)
        ring = []
        for j in range(segs):
            a = (j / segs) * math.tau
            ring.append(bm_v.verts.new((vx + math.cos(a) * r, vy + math.sin(a) * r, vz)))
        rings.append(ring)
    for k in range(steps):
        for j in range(segs):
            nj = (j + 1) % segs
            bm_v.faces.new((rings[k][j], rings[k][nj], rings[k + 1][nj], rings[k + 1][j]))
    objs.append(new_mesh_obj("GefenVineStem", bm_v, mat=gold, smooth=True))

    bm_gr = bmesh.new()
    for (cx, cz) in [(-0.007, 0.088), (0.008, 0.068), (-0.006, 0.048), (0.007, 0.034)]:
        for row, cnt in [(0, 3), (1, 3), (2, 2), (3, 1)]:
            for k in range(cnt):
                gx = cx + (k - (cnt - 1) * 0.5) * 0.0036
                gz = cz - row * 0.0033
                res = bmesh.ops.create_uvsphere(bm_gr, u_segments=8, v_segments=6, radius=0.0022)
                bmesh.ops.translate(bm_gr, verts=res["verts"], vec=Vector((gx, y0 - 0.0142, gz)))
    objs.append(new_mesh_obj("GefenGrapes", bm_gr, mat=gold, smooth=True))

    # Crisp 3-lobed sculpted golden grape leaves (NO oval pills!)
    for (lx, lz, rot) in [(0.009, 0.090, -0.45), (-0.010, 0.070, 0.50), (0.010, 0.052, -0.50), (-0.009, 0.034, 0.40)]:
        objs.append(make_vine_leaf(f"GefLeaf_{lz:.3f}", scale=0.0115, center=(lx, y0 - 0.0135, lz), rot_y=rot, mat=gold_ant))
    return objs


# =====================================================================
# 5. F080 & F080-S — TOLEDO MEZUZAH (Twin pairs of columns + stacked 'ש/ד/י'!)
# =====================================================================
def build_toledo(mats, all_silver=False):
    objs = []
    silver, silver_satin, dark, lapis = mats["silver"], mats["silver_satin"], mats["cavity_dark"], mats["lapis"]
    m_acc = silver if all_silver else mats["gold"]
    vert_mat = make_vertical_shaddai_material("FM_TolVert_" + ("S" if all_silver else "G"), all_silver=all_silver)

    if not all_silver:
        stand_objs, y_wall = make_l_stand("TolStand", 0.056, 0.128, 0.044, 0.010, mats["beige_marble"])
        objs.extend(stand_objs)
        y0 = y_wall - 0.011
        z0 = 0.014
    else:
        y0 = 0.0
        z0 = 0.0

    W, H = 0.046, 0.098
    objs.append(make_beveled_box("TolBody", (W, 0.018, H * 0.86), (0.0, y0, z0 + H * 0.43), bevel=0.0012, mat=silver_satin))
    objs.append(make_beveled_box("TolBase", (W * 1.06, 0.022, 0.010), (0.0, y0 - 0.001, z0 + 0.005), bevel=0.0010, mat=silver))
    objs.append(make_beveled_box("TolCornice", (W * 1.08, 0.021, 0.008), (0.0, y0 - 0.001, z0 + H * 0.88), bevel=0.0008, mat=m_acc))
    for i in range(6):
        mx = -W * 0.44 + i * (W * 0.88 / 5.0)
        objs.append(make_beveled_box(f"TolMerl_{i}", (0.0055, 0.009, 0.0065), (mx, y0 - 0.005, z0 + H * 0.94), bevel=0.0004, mat=silver))

    if all_silver:
        objs.append(make_dome("TolCrest", 0.013, 0.90, center=(0.0, y0, z0 + H * 0.92), mat=silver, finial=True))
        objs.extend(make_lapis_cabochon("TolTopLapis", 0.0038, 0.0038, 0.0040, (0.0, y0 - 0.010, z0 + H * 0.98), lapis, silver))
    else:
        objs.append(make_dome("TolGoldDome", 0.0145, 0.92, center=(0.0, y0, z0 + H * 0.91), mat=mats["gold"], finial=True))

    # TWO PAIRS of slender fluted columns flanking the Moorish horseshoe arch (matches F080 & F080-S!)
    for side in (-1, 1):
        for off in (0.0138, 0.0192):
            objs.append(make_fluted_column(f"TolCol_{side}_{off:.3f}", 0.0024, H * 0.50, (side * off, y0 - 0.0102, z0 + 0.010), mat=m_acc))
        objs.extend(make_lapis_cabochon(f"TolLapis_{side}", 0.0034, 0.0034, 0.0038, (side * 0.0165, y0 - 0.0102, z0 + H * 0.74), lapis, m_acc))

    # Moorish Horseshoe Arch surround + crisp filigree vertical stacked 'ש / ד / י' center panel!
    objs.append(make_textured_quad("TolVertShaddai", 0.0195, 0.056, center=(0.0, y0 - 0.0102, z0 + 0.040), mat=vert_mat, thickness=0.0030))
    objs.append(make_arch_ribbon("TolHorseshoeRim", 0.0, z0 + 0.062, 0.0092, 0.0126, 0.0048, y0 - 0.0112, m_acc))
    return objs


# =====================================================================
# 6. F090 — TWELVE TRIBES MEZUZAH
# =====================================================================
def build_twelve_tribes(mats):
    objs = []
    silver, silver_satin, gold, gold_pol, gold_ant, dark = mats["silver"], mats["silver_satin"], mats["gold"], mats["gold_polished"], mats["gold_antique"], mats["cavity_dark"]

    stand_objs, y_wall = make_l_stand("TTStand", 0.050, 0.146, 0.046, 0.010, mats["black_granite"])
    objs.extend(stand_objs)
    y0 = y_wall - 0.012

    # 4 engraved golden-silver Tribal Emblem drums matching F090/00.jpg (Tower, Winged Stag, Ship, Lion + Hebrew ribbons)
    def _make_tribe_band_mat(idx, sym_name, heb_label):
        w, h = 256, 160
        img = Image.new("RGB", (w, h), (196, 192, 184))
        d = ImageDraw.Draw(img)
        # Fine brushed silver texture lines + warm gold border
        for yy in range(0, h, 4):
            d.line([(0, yy), (w, yy)], fill=(182, 178, 170), width=1)
        d.rectangle([0, 0, w, 10], fill=(208, 166, 68))
        d.rectangle([0, h - 10, w, h], fill=(208, 166, 68))
        gold_c = (218, 174, 68)
        dark_c = (72, 52, 22)
        cx, cy = w // 2, 68
        if sym_name == "tower":
            # Fortified Tower of David silhouette
            d.rectangle([cx - 34, cy - 32, cx + 34, cy + 28], fill=gold_c, outline=dark_c, width=3)
            for mx in (-34, -14, 6, 22):
                d.rectangle([cx + mx, cy - 46, cx + mx + 12, cy - 32], fill=gold_c, outline=dark_c, width=2)
            d.rectangle([cx - 10, cy - 4, cx + 10, cy + 26], fill=dark_c)
        elif sym_name == "stag":
            # Running Stag / Gazelle of Naphtali
            d.ellipse([cx - 38, cy - 14, cx + 34, cy + 16], fill=gold_c, outline=dark_c, width=3)
            d.polygon([(cx + 18, cy - 10), (cx + 42, cy - 38), (cx + 54, cy - 32), (cx + 32, cy - 4)], fill=gold_c, outline=dark_c)
            d.line([(cx + 44, cy - 38), (cx + 36, cy - 52)], fill=dark_c, width=3)
            d.line([(cx + 48, cy - 38), (cx + 56, cy - 50)], fill=dark_c, width=3)
            for lx in (-28, -14, 14, 26):
                d.line([(cx + lx, cy + 12), (cx + lx - 6, cy + 32)], fill=dark_c, width=5)
        elif sym_name == "ship":
            # Sailboat of Zebulun
            d.polygon([(cx - 46, cy + 8), (cx + 46, cy + 8), (cx + 30, cy + 30), (cx - 30, cy + 30)], fill=gold_c, outline=dark_c)
            d.polygon([(cx - 6, cy - 44), (cx + 34, cy + 4), (cx - 6, cy + 4)], fill=gold_c, outline=dark_c)
            d.polygon([(cx - 12, cy - 34), (cx - 38, cy + 4), (cx - 12, cy + 4)], fill=(232, 198, 102), outline=dark_c)
        else:
            # Lion of Judah
            d.ellipse([cx - 40, cy - 14, cx + 28, cy + 20], fill=gold_c, outline=dark_c, width=3)
            d.ellipse([cx + 10, cy - 32, cx + 44, cy + 2], fill=(228, 184, 72), outline=dark_c, width=3)
            for lx in (-32, -16, 12, 26):
                d.line([(cx + lx, cy + 14), (cx + lx, cy + 32)], fill=dark_c, width=6)
        # Golden Hebrew tribal scroll ribbon across bottom of panel
        d.rounded_rectangle([cx - 56, 112, cx + 56, 144], radius=8, fill=(228, 188, 84), outline=dark_c, width=2)
        f = ImageFont.truetype(FONT_SANS_BOLD, 24)
        bb = d.textbbox((0, 0), heb_label, font=f)
        tw = bb[2] - bb[0]
        d.text((cx - tw / 2, 115), heb_label, fill=(38, 24, 10), font=f)
        c_img = _load_packed_image(f"tex_FM_Tribe_{idx}_col", img, "sRGB", use_jpeg=True)
        n_img = _load_normal_image(f"tex_FM_Tribe_{idx}_nrm", img.convert("L"), strength=1.5)
        return _make_bsdf_mat(f"FM_TribeMat_{idx}", metallic=0.84, roughness=0.28, color_img=c_img, normal_img=n_img, normal_strength=0.45)

    tribes = [("lion", "יהודה"), ("ship", "זבולון"), ("stag", "נפתלי"), ("tower", "ירושלים")]
    for k, (sym, heb) in enumerate(tribes):
        zk = 0.025 + k * 0.0238
        t_mat = _make_tribe_band_mat(k, sym, heb)
        objs.append(make_uv_cylinder(f"TTDrum_{k}", radius=0.0126, height=0.0215,
                                     center=(0.0, y0, zk + 0.012), segs=28, mat=t_mat,
                                     u_span=2.0, u_offset=-0.5))
        objs.append(make_lathe(f"TTRing_{k}", [(0.0128, 0.0), (0.0138, 0.0016), (0.0128, 0.0028)],
                               segments=28, center=(0.0, y0, zk), mat=gold))

    for side in (-1, 1):
        objs.append(make_fluted_column(f"TTCol_{side}", 0.0032, 0.098, (side * 0.0155, y0 - 0.004, 0.022), mat=gold_pol))
        objs.append(make_dome(f"TTSideFin_{side}", 0.0034, 1.1, center=(side * 0.0155, y0 - 0.004, 0.125), mat=gold))

    objs.append(make_beveled_box("TTTopCap", (0.036, 0.022, 0.008), (0.0, y0 - 0.002, 0.122), bevel=0.0010, mat=silver))
    objs.append(make_dome("TTDome", 0.0130, 0.90, center=(0.0, y0, 0.125), mat=gold, finial=True))
    objs.append(make_beveled_box("TTBotCap", (0.036, 0.022, 0.009), (0.0, y0 - 0.002, 0.019), bevel=0.0010, mat=gold_ant))
    return objs


# =====================================================================
# 7. F100 & F100-Silver — SHALOM MEZUZAH (Arched gate on open door + wide crenellated base!)
# =====================================================================
def build_shalom_hinged(mats, all_silver=False):
    objs = []
    silver, silver_satin, dark, lapis = mats["silver"], mats["silver_satin"], mats["cavity_dark"], mats["lapis"]
    m_acc = silver if all_silver else mats["gold"]
    m_ant = silver_satin if all_silver else mats["gold_antique"]
    klaf_mat = make_klaf_scroll_material("FM_KlafShalom", mode="exposed")

    if not all_silver:
        stand_objs, y_wall = make_l_stand("ShalStand", 0.064, 0.144, 0.044, 0.010, mats["beige_marble"])
        objs.extend(stand_objs)
        y0 = y_wall - 0.010
        z0 = 0.014
    else:
        y0 = 0.0
        z0 = 0.0

    cx = 0.007
    cz = z0 + 0.054
    rx, rz = 0.0215, 0.0315
    oval_pts = [(cx + math.cos(i / 40.0 * math.tau) * rx, cz + math.sin(i / 40.0 * math.tau) * rz) for i in range(40)]
    objs.append(make_extruded_poly("ShalomBody", oval_pts, 0.015, plane="XZ", offset_axis=y0, bevel=0.0012, mat=silver_satin, smooth=True))

    bm_kp = bmesh.new()
    k_verts = [bm_kp.verts.new((cx + math.cos(i / 36.0 * math.tau) * (rx * 0.72), y0 - 0.0080, cz + math.sin(i / 36.0 * math.tau) * (rz * 0.74))) for i in range(36)]
    fk = bm_kp.faces.new(k_verts)
    uv = bm_kp.loops.layers.uv.verify()
    for loop in fk.loops:
        co = loop.vert.co
        u = (co.x - cx) / (rx * 1.5) + 0.5
        v = (co.z - cz) / (rz * 1.5) + 0.5
        loop[uv].uv = (u, v)
    objs.append(new_mesh_obj("ShalomKlafOval", bm_kp, mat=klaf_mat, smooth=False, box_uv_scale=None))

    # Raised oval beaded frame rim around parchment
    bm_rim = bmesh.new()
    segs_r = 40
    ri_x, ri_z = rx * 0.72, rz * 0.74
    ro_x, ro_z = rx * 0.94, rz * 0.94
    yr0, yr1 = y0 - 0.0102, y0 - 0.0068
    fi, fo, bi, bo = [], [], [], []
    for i in range(segs_r):
        a = (i / segs_r) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        fi.append(bm_rim.verts.new((cx + ca * ri_x, yr0, cz + sa * ri_z)))
        fo.append(bm_rim.verts.new((cx + ca * ro_x, yr0, cz + sa * ro_z)))
        bi.append(bm_rim.verts.new((cx + ca * ri_x, yr1, cz + sa * ri_z)))
        bo.append(bm_rim.verts.new((cx + ca * ro_x, yr1, cz + sa * ro_z)))
    for i in range(segs_r):
        ni = (i + 1) % segs_r
        bm_rim.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
        bm_rim.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
        bm_rim.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
        bm_rim.faces.new((bi[i], fi[i], fi[ni], bi[ni]))
    objs.append(new_mesh_obj("ShalomOvalRim", bm_rim, mat=m_acc, smooth=True))

    # Hinged Oval Door SWUNG OPEN TO THE LEFT with arched gate surround & Star of David (exact F100/F100-S!)
    hx = cx - rx - 0.001
    objs.append(make_lathe("ShalomHinge", [(0.0026, 0.0), (0.0028, 0.018), (0.0026, 0.020)], segments=14, center=(hx, y0 - 0.0085, cz - 0.010), mat=silver))
    dcx = hx - rx * 0.72
    drx, drz = rx * 0.68, rz * 0.72
    d_pts = [(dcx + math.cos(i / 36.0 * math.tau) * drx, cz + math.sin(i / 36.0 * math.tau) * drz) for i in range(36)]
    objs.append(make_extruded_poly("ShalomOpenDoor", d_pts, 0.0055, plane="XZ", offset_axis=y0 - 0.0095, bevel=0.0008, mat=silver, smooth=True))
    # Sculpted arched Jerusalem gateway + dome framing the Star of David on the open door!
    objs.append(make_beveled_box("DoorGateL", (0.0032, 0.0032, 0.020), (dcx - 0.0068, y0 - 0.0124, cz - 0.002), bevel=0.0005, mat=silver_satin))
    objs.append(make_beveled_box("DoorGateR", (0.0032, 0.0032, 0.020), (dcx + 0.0068, y0 - 0.0124, cz - 0.002), bevel=0.0005, mat=silver_satin))
    objs.append(make_dome("DoorGateDome", 0.0058, 0.75, center=(dcx, y0 - 0.0122, cz + 0.008), mat=m_acc))
    objs.append(make_star_of_david("ShalomDoorStar", radius=0.0062, thickness=0.0028, center=(dcx, y0 - 0.0132, cz), mat=m_acc, ring=True))

    # Right clasp pin & wide architectural silver arched footing below the oval!
    objs.append(make_beveled_box("ShalomLatch", (0.007, 0.005, 0.004), (cx + rx + 0.002, y0 - 0.0085, cz - 0.002), bevel=0.0006, mat=m_acc))
    objs.append(make_beveled_box("ShalomFootWall", (rx * 1.95, 0.014, 0.012), (cx, y0 - 0.002, z0 + 0.019), bevel=0.0010, mat=silver))
    objs.append(make_lathe("ShalomBotTab", [(0.005, 0.0), (0.008, 0.004), (0.009, 0.009), (0.006, 0.013)], segments=18, center=(cx, y0 - 0.003, z0 + 0.006), mat=silver))

    # Multi-Turret Jerusalem Crown atop oval + large oval Cobalt Lapis cabochon!
    z_cr = cz + rz - 0.004
    objs.append(make_beveled_box("ShalCenterTower", (0.0155, 0.015, 0.028), (cx, y0, z_cr + 0.014), bevel=0.0010, mat=m_ant))
    objs.append(make_dome("ShalCenterDome", 0.0072, 0.95, center=(cx, y0, z_cr + 0.027), mat=m_acc, finial=True))
    objs.extend(make_lapis_cabochon("ShalLapis", 0.0046, 0.0074, 0.0050, (cx, y0 - 0.0085, z_cr + 0.014), lapis, m_acc))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"ShalInnerT_{side}", (0.0082, 0.013, 0.022), (cx + side * 0.0125, y0, z_cr + 0.009), bevel=0.0007, mat=silver))
        objs.append(make_beveled_box(f"ShalInnerW_{side}", (0.0032, 0.003, 0.007), (cx + side * 0.0125, y0 - 0.0068, z_cr + 0.011), bevel=0.0002, mat=dark))
        objs.append(make_dome(f"ShalInnerD_{side}", 0.0036, 1.0, center=(cx + side * 0.0125, y0, z_cr + 0.019), mat=m_acc))
        objs.append(make_beveled_box(f"ShalOuterT_{side}", (0.0075, 0.012, 0.015), (cx + side * 0.0195, y0, z_cr + 0.004), bevel=0.0006, mat=silver_satin))
        objs.append(make_beveled_box(f"ShalOuterW_{side}", (0.0030, 0.003, 0.006), (cx + side * 0.0195, y0 - 0.0062, z_cr + 0.004), bevel=0.0002, mat=dark))
    return objs


# =====================================================================
# 8. F120 & F130 — INDEPENDENCE MEZUZAH (Hebrew-inscribed Silver Scroll + Flat Gold Disc Caps!)
# =====================================================================
def build_independence(mats, is_large=False):
    objs = []
    silver, gold, gold_pol, dark = mats["silver"], mats["gold"], mats["gold_polished"], mats["cavity_dark"]
    scroll_mat = make_silver_inscribed_scroll_material("FM_IndScroll_" + ("L" if is_large else "S"))

    H_stand = 0.245 if is_large else 0.156
    W_stand = 0.046 if is_large else 0.060
    stand_objs, y_wall = make_l_stand("IndStand", W_stand, H_stand, 0.052, 0.010, mats["black_granite"])
    objs.extend(stand_objs)

    tube_h = 0.192 if is_large else 0.108
    r = 0.0112
    y0 = y_wall - 0.014
    z_mid = H_stand * 0.51
    tilt = 0.0 if is_large else -0.14

    tube_parts = []
    # Engraved silver cylindrical scroll with dense Hebrew Declaration calligraphy!
    tube_parts.append(make_uv_cylinder("IndScrollCore", radius=r, height=tube_h, center=(0.0, 0.0, 0.0),
                                       segs=32, mat=scroll_mat, u_span=2.0, u_offset=-0.5))
    # Gleaming gold collar bands wrapping the silver scroll!
    band_fracs = [-0.42, -0.24, 0.24, 0.42] if not is_large else [-0.44, -0.28, -0.14, 0.14, 0.28, 0.44]
    for idx, bf in enumerate(band_fracs):
        zb = bf * tube_h
        tube_parts.append(make_lathe(f"IndBand_{idx}", [(r * 1.01, 0.0), (r * 1.11, 0.0018), (r * 1.11, 0.0052), (r * 1.01, 0.0070)],
                                     segments=32, center=(0.0, 0.0, zb - 0.0035), mat=gold_pol))

    # Broad flat-ringed gold disc scroll end-caps + scalloped silver mounting eyelet tabs (NO rocket cones!)
    cap_prof = [
        (r * 1.05, 0.0), (r * 1.38, 0.002), (r * 1.42, 0.0055),
        (r * 1.36, 0.0085), (r * 0.92, 0.010), (r * 0.55, 0.013), (0.0, 0.014)
    ]
    tube_parts.append(make_lathe("IndTopCap", cap_prof, segments=32, center=(0.0, 0.0, tube_h * 0.5), mat=gold_pol))
    bot_prof = [(rr, -zz) for (rr, zz) in reversed(cap_prof)]
    tube_parts.append(make_lathe("IndBotCap", bot_prof, segments=32, center=(0.0, 0.0, -tube_h * 0.5), mat=gold_pol))
    # Top & bottom eyelet mounting tabs
    for zt in (tube_h * 0.5 + 0.013, -tube_h * 0.5 - 0.013):
        tube_parts.append(make_lathe(f"IndEye_{zt:.3f}", [(0.0, 0.0), (0.0046, 0.0), (0.0046, 0.0025), (0.0, 0.0025)],
                                     segments=18, center=(0.0, 0.0, zt), rot_euler=(math.pi / 2, 0, 0), mat=silver))

    # Central circular GOLD-RIMMED medallion with dark recessed background & gleaming Gold Star of David!
    tube_parts.append(make_lathe("IndMedRim", [(0.0088, 0.0), (0.0108, 0.0), (0.0108, 0.0042), (0.0088, 0.0042), (0.0088, 0.0)],
                                 segments=28, center=(0.0, -r - 0.0005, 0.0), rot_euler=(math.pi / 2, 0, 0),
                                 mat=gold_pol, cap_bottom=False, cap_top=False))
    tube_parts.append(make_lathe("IndMedDark", [(0.0, 0.0), (0.0090, 0.0), (0.0090, 0.0022), (0.0, 0.0022)],
                                 segments=24, center=(0.0, -r - 0.0002, 0.0), rot_euler=(math.pi / 2, 0, 0), mat=dark))
    tube_parts.append(make_star_of_david("IndMedStar", radius=0.0082, thickness=0.0026,
                                         center=(0.0, -r - 0.0038, 0.0), mat=gold_pol, ring=False))

    tube_joined = join_objects(tube_parts, name="IndTube")
    tube_joined.rotation_euler = Euler((0.0, tilt, 0.0))
    tube_joined.location = Vector((0.0, y0, z_mid))
    objs.append(tube_joined)
    return objs


# =====================================================================
# 9. F140 — MENORAH MEZUZAH (Exposed Klaf + Smooth 7-Branched Menorah + Gold Hebrew Arch + Golden Dove!)
# =====================================================================
def build_menorah_mez(mats):
    objs = []
    silver, silver_satin, gold, gold_ant, dark = mats["silver"], mats["silver_satin"], mats["gold"], mats["gold_antique"], mats["cavity_dark"]
    klaf_mat = make_klaf_scroll_material("FM_KlafMenorah", mode="exposed")
    arch_mat = make_hebrew_banner_material("FM_MenArch", "כי מציון תצא תורה", font_size=56)

    stand_objs, y_wall = make_l_stand("MenStand", 0.056, 0.128, 0.044, 0.010, mats["beige_marble"])
    objs.extend(stand_objs)
    y0 = y_wall - 0.010
    z0 = 0.015
    W, H = 0.042, 0.098

    # Silver architectural filigree frame with EXPOSED WHITE HEBREW PARCHMENT SCROLL behind the golden Menorah!
    objs.append(make_beveled_box("MenFrame", (W, 0.014, H * 0.84), (0.0, y0 + 0.001, z0 + H * 0.42), bevel=0.0012, mat=silver_satin))
    objs.append(make_uv_cylinder("MenKlaf", radius=0.0095, height=H * 0.68, center=(0.0, y0 - 0.0025, z0 + H * 0.44), mat=klaf_mat, u_span=2.0, u_offset=-0.5))
    for side in (-1, 1):
        objs.extend(make_filigree_strips(f"MenFil_{side}", side * 0.0168, y0 - 0.0068, z0 + 0.008, z0 + H * 0.78, 0.0065, 0.0040, dark, silver))

    # Smooth sculpted 7-branched Golden Menorah standing proudly in front of the exposed parchment!
    objs.append(make_menorah_relief("MenHero", width=0.022, height=0.046, depth=0.0048, center=(0.0, y0 - 0.0124, z0 + H * 0.39), mat=gold))
    # Curved golden Hebrew arch ('כי מציון תצא תורה') framing top of Menorah!
    objs.append(make_arch_ribbon("MenGoldArch", 0.0, z0 + H * 0.65, 0.012, 0.0185, 0.0062, y0 - 0.0105, arch_mat, segs=24, with_uv=True))
    # Sculpted Silver Filigree Crown Backing + Perched Golden Dove of Peace at apex (exact F140/00.jpg!)
    objs.append(make_dome("MenTopBack", 0.013, 0.90, center=(0.0, y0, z0 + H * 0.80), mat=silver))
    objs.append(make_dove_topper("MenTopDove", width=0.018, center=(0.0, y0 - 0.0105, z0 + H * 0.88), mat=gold))
    objs.append(make_beveled_box("MenBotPlinth", (W * 0.90, 0.016, 0.009), (0.0, y0 - 0.002, z0 + 0.005), bevel=0.0012, mat=gold_ant))
    return objs


# =====================================================================
# 10. F200 & F201 — GATE MEZUZAH (Smooth Rounded Crown Arch + Lapis + 'שלום'!)
# =====================================================================
def build_gate_mez(mats, is_bronze=False):
    objs = []
    lapis = mats["lapis"]
    klaf_mat = make_klaf_scroll_material("FM_KlafGate", mode="exposed")

    if is_bronze:
        m_main = mats["bronze_mahogany"]
        m_acc = mats["bronze_highlight"]
        y0 = 0.0
        z0 = 0.0
    else:
        m_main = mats["silver"]
        m_acc = mats["gold"]
        stand_objs, y_wall = make_l_stand("GateStand", 0.050, 0.118, 0.044, 0.010, mats["black_granite"])
        objs.extend(stand_objs)
        y0 = y_wall - 0.010
        z0 = 0.014

    W, H = 0.036, 0.098
    # Sleek rounded-crown Gate silhouette (NO boxy square steps!) matching F200/00.jpg & F201/00.jpg
    pts = [(-W * 0.5, z0 + 0.012), (W * 0.5, z0 + 0.012), (W * 0.5, z0 + H * 0.80)]
    for i in range(1, 18):
        a = (i / 18.0) * math.pi
        pts.append((math.cos(a) * W * 0.44, z0 + H * 0.80 + math.sin(a) * 0.020))
    pts.append((-W * 0.5, z0 + H * 0.80))
    objs.append(make_extruded_poly("GateBody", pts, 0.016, plane="XZ", offset_axis=y0, bevel=0.0014, mat=m_main, smooth=True))

    if not is_bronze:
        objs.append(make_arch_ribbon("GateGoldCrown", 0.0, z0 + H * 0.81, 0.0072, 0.0128, 0.0055, y0 - 0.0075, m_acc))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"GatePillar_{side}", (0.0062, 0.0060, H * 0.62), (side * 0.0132, y0 - 0.0080, z0 + H * 0.44), bevel=0.0010, mat=m_main))

    objs.extend(make_lapis_cabochon("GateLapis", 0.0050, 0.0050, 0.0050, (0.0, y0 - 0.0092, z0 + H * 0.86), lapis, m_acc))

    shal_mat = make_hebrew_banner_material("FM_GateShalom", "שלום",
                                           bg_rgb=(110, 48, 22) if is_bronze else (228, 186, 78),
                                           ink_rgb=(245, 222, 168) if is_bronze else (28, 16, 6), font_size=118)
    objs.append(make_textured_quad("GateShalom", 0.022, 0.0092, center=(0.0, y0 - 0.0094, z0 + H * 0.72), mat=shal_mat, thickness=0.0022))

    objs.append(make_uv_cylinder("GateKlaf", radius=0.0080, height=0.056, center=(0.0, y0 - 0.0058, z0 + H * 0.40), mat=klaf_mat, u_span=2.0, u_offset=-0.5))
    objs.append(make_beveled_box("GateBotCradle", (W * 0.88, 0.016, 0.010), (0.0, y0 - 0.002, z0 + 0.011), bevel=0.0020, mat=m_acc if not is_bronze else m_main))
    objs.append(make_lathe("GateBotFoot", [(0.0038, 0.0), (0.0058, 0.004), (0.0048, 0.009)], segments=16, center=(0.0, y0 - 0.002, z0), mat=m_main))
    return objs


# =====================================================================
# 11. F210 — JERUSALEM MEZUZAH (Multi-turret skyline + curved 'ירושלים' arch over Klaf!)
# =====================================================================
def build_jerusalem_mez(mats):
    objs = []
    silver, silver_satin, gold, gold_ant, dark, lapis = mats["silver"], mats["silver_satin"], mats["gold"], mats["gold_antique"], mats["cavity_dark"], mats["lapis"]
    klaf_mat = make_klaf_scroll_material("FM_KlafJer", mode="exposed")
    jer_arch = make_hebrew_banner_material("FM_JerMezArch", "ירושלים", font_size=70)

    stand_objs, y_wall = make_l_stand("JerStand", 0.052, 0.126, 0.044, 0.010, mats["black_granite"])
    objs.extend(stand_objs)
    y0 = y_wall - 0.010
    z0 = 0.014

    objs.append(make_beveled_box("JerBody", (0.036, 0.015, 0.068), (0.0, y0, z0 + 0.046), bevel=0.0012, mat=silver_satin))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"JerWall_{side}", (0.0072, 0.0062, 0.060), (side * 0.0138, y0 - 0.0076, z0 + 0.045), bevel=0.0008, mat=silver))
        objs.append(make_fluted_column(f"JerCol_{side}", 0.0018, 0.054, (side * 0.0096, y0 - 0.0092, z0 + 0.018), mat=gold))
    objs.append(make_uv_cylinder("JerKlaf", radius=0.0080, height=0.054, center=(0.0, y0 - 0.0055, z0 + 0.044), mat=klaf_mat, u_span=2.0, u_offset=-0.5))

    # Signature curved golden 'ירושלים' arch directly above the exposed scroll (exact F210/00.jpg!)
    objs.append(make_arch_ribbon("JerScrollArch", 0.0, z0 + 0.066, 0.0085, 0.0155, 0.0058, y0 - 0.0098, jer_arch, segs=24, with_uv=True))

    # Multi-Turret Jerusalem Skyline Crown + Cobalt Lapis Cabochon!
    z_cr = z0 + 0.080
    objs.append(make_beveled_box("JerCrownCenter", (0.015, 0.015, 0.022), (0.0, y0 - 0.001, z_cr + 0.011), bevel=0.0010, mat=gold_ant))
    objs.append(make_dome("JerCrownDome", 0.0072, 0.95, center=(0.0, y0 - 0.001, z_cr + 0.021), mat=gold, finial=True))
    objs.extend(make_lapis_cabochon("JerLapis", 0.0040, 0.0040, 0.0044, (0.0, y0 - 0.0092, z_cr + 0.012), lapis, gold))
    for side in (-1, 1):
        objs.append(make_beveled_box(f"JerT1_{side}", (0.0078, 0.013, 0.019), (side * 0.0112, y0, z_cr + 0.008), bevel=0.0006, mat=silver))
        objs.append(make_beveled_box(f"JerW1_{side}", (0.0030, 0.003, 0.006), (side * 0.0112, y0 - 0.0068, z_cr + 0.010), bevel=0.0002, mat=dark))
        objs.append(make_dome(f"JerD1_{side}", 0.0034, 0.95, center=(side * 0.0112, y0, z_cr + 0.017), mat=gold))
        objs.append(make_beveled_box(f"JerT2_{side}", (0.0068, 0.012, 0.014), (side * 0.0170, y0, z_cr + 0.004), bevel=0.0006, mat=silver_satin))
        objs.append(make_dome(f"JerD2_{side}", 0.0028, 0.85, center=(side * 0.0170, y0, z_cr + 0.010), mat=gold_ant))

    objs.append(make_beveled_box("JerBot", (0.036, 0.016, 0.010), (0.0, y0 - 0.002, z0 + 0.010), bevel=0.0018, mat=silver))
    objs.append(make_beveled_box("JerBotGold", (0.024, 0.005, 0.006), (0.0, y0 - 0.0095, z0 + 0.010), bevel=0.0008, mat=gold_ant))
    return objs


# =====================================================================
# 12. Q — Parchment / Klaf / Scroll (Slender aged mottled parchment roll!)
# =====================================================================
def build_klaf_scroll(mats):
    objs = []
    scroll_mat = make_aged_parchment_q_material("FM_KlafAgedQ")
    objs.append(make_uv_cylinder("KlafRollOuter", radius=0.0076, height=0.120, center=(0.0, 0.0, 0.060),
                                 segs=36, mat=scroll_mat, u_span=1.0, u_offset=0.0))
    for z_end in (0.1201, -0.0001):
        objs.append(make_lathe(f"KlafEnd_{z_end:.3f}", [(0.0020, 0.0), (0.0048, 0.0), (0.0050, 0.0005), (0.0020, 0.0005)],
                               segments=24, center=(0.0, 0.0, z_end), mat=mats["bronze_dark"]))
    return objs


SPECS = {
    "F040":        {"dims": {"height": 16.8, "width": 4.7, "length": 2.2}, "fn": lambda m: build_zion(m, False)},
    "F045":        {"dims": {"height": 16.8, "width": 4.7, "length": 2.2}, "fn": lambda m: build_zion(m, True)},
    "F050":        {"dims": {"height": 19.0, "width": 7.0, "length": 10.0},"fn": lambda m: build_bar_mitzvah(m)},
    "F060":        {"dims": {"height": 14.5, "width": 3.2, "length": 4.0}, "fn": lambda m: build_magen_david(m)},
    "F070":        {"dims": {"height": 13.0, "width": 4.5, "length": 2.3}, "fn": lambda m: build_gefen(m)},
    "F080":        {"dims": {"height": 12.6, "width": 5.0, "length": 2.5}, "fn": lambda m: build_toledo(m, False)},
    "F080-S":      {"dims": {"height": 12.6, "width": 5.0, "length": 2.5}, "fn": lambda m: build_toledo(m, True)},
    "F090":        {"dims": {"height": 14.5, "width": 3.8, "length": 2.5}, "fn": lambda m: build_twelve_tribes(m)},
    "F100":        {"dims": {"height": 14.3, "width": 4.0, "length": 2.5}, "fn": lambda m: build_shalom_hinged(m, False)},
    "F100-Silver": {"dims": {"height": 14.3, "width": 4.0, "length": 2.5}, "fn": lambda m: build_shalom_hinged(m, True)},
    "F120":        {"dims": {"height": 15.5, "width": 4.0, "length": 2.5}, "fn": lambda m: build_independence(m, False)},
    "F130":        {"dims": {"height": 25.0, "width": 4.0, "length": 2.5}, "fn": lambda m: build_independence(m, True)},
    "F140":        {"dims": {"height": 12.7, "width": 4.7, "length": 2.2}, "fn": lambda m: build_menorah_mez(m)},
    "F200":        {"dims": {"height": 11.5, "width": 3.7, "length": 2.0}, "fn": lambda m: build_gate_mez(m, False)},
    "F201":        {"dims": {"height": 12.5, "width": 4.5, "length": 2.0}, "fn": lambda m: build_gate_mez(m, True)},
    "F210":        {"dims": {"height": 12.5, "width": 4.0, "length": 2.0}, "fn": lambda m: build_jerusalem_mez(m)},
    "Q":           {"dims": {"height": 12.0, "width": 2.0, "length": 2.0}, "fn": lambda m: build_klaf_scroll(m)},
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
    join_objects(objs, name=f"Mezuzah_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=5.0,
        alt_az_deg=34.0, alt_elev_deg=14.0,
        samples=28, res=448, dist_mult=2.45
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
