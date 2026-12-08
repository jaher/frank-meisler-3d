"""
Refined Bespoke Blender model builders for ALL 13 unique SKUs in Room 3: CANDLESTICKS (18 catalog pieces).
Pass 2: Every Pass-1 visual defect fixed directly against frank-meisler.com photography.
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
    _fbm_noise,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    _overlay_metal_grain_on_pil,
    get_material_palette,
    make_hebrew_banner_material,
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
    make_arch_building_bm,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/candlesticks"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/candlesticks"
GLB_BASE = "/workspace/models/candlesticks"


# =====================================================================
# Texture Generators for Ornate Cast Relief & Filigree Surfaces
# =====================================================================

def make_filigree_metal_material(name="FM_FiligreeMetal", base_rgb=(190, 186, 178),
                                 dark_rgb=(28, 25, 22), metallic=0.88, roughness=0.30,
                                 pattern="arabesque"):
    """Rich normal-mapped dark-recessed cast metal filigree / Jerusalem stonework / floral scroll."""
    w, h = 384, 384
    img = Image.new("RGB", (w, h), dark_rgb)
    d = ImageDraw.Draw(img)
    if pattern == "lattice":
        step = 32
        for y in range(-w, h + w, step):
            d.line([(0, y), (w, y + w)], fill=base_rgb, width=5)
            d.line([(w, y), (0, y + w)], fill=base_rgb, width=5)
        for y in range(16, h, step):
            for x in range(16, w, step):
                d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=dark_rgb, outline=base_rgb, width=3)
    elif pattern == "stone_vine":
        # Subtle antique cast silver & warm gold-patinated Jerusalem masonry (no harsh black brick grid!)
        img = Image.new("RGB", (w, h), (118, 108, 92))
        d = ImageDraw.Draw(img)
        for row in range(16):
            y0 = row * 24
            off = (row % 2) * 18
            for col in range(-1, 12):
                x0 = col * 36 + off
                shade = 186 + ((row * 7 + col * 13) % 28)
                d.rectangle([x0 + 2, y0 + 2, x0 + 34, y0 + 22], fill=(shade, shade - 4, shade - 10),
                            outline=(98, 86, 68), width=2)
        for k in range(8):
            cx, cy = (k * 52) % w, (k * 64) % h
            d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], outline=(218, 184, 96), width=3)
    else:  # arabesque filigree (G160, G070 door)
        step = 48
        for y in range(0, h + step, step):
            for x in range(0, w + step, step):
                d.ellipse([x - 20, y - 20, x + 20, y + 20], outline=base_rgb, width=4)
                d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=base_rgb, width=3)
                d.arc([x, y, x + step, y + step], 0, 270, fill=base_rgb, width=4)
    img = _overlay_metal_grain_on_pil(img, 0.16, seed=abs(hash(name)) % 5000 + 400)
    gray = img.convert("L")
    rough = Image.eval(gray, lambda v: int(182 - v * 0.54))
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough.resize((256, 256), Image.LANCZOS), "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray.resize((256, 256), Image.LANCZOS), strength=2.3)
    return _make_bsdf_mat(name, metallic=metallic, roughness=roughness,
                          color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.70, auto_detail=False)


def make_uv_cylinder(name, radius, height, center=(0, 0, 0), segs=28, mat=None, u_span=2.0, v_span=1.0):
    bm = bmesh.new()
    hh = height * 0.5
    bot, top = [], []
    for i in range(segs + 1):
        t = i / segs
        ang = -math.pi * 1.5 + t * math.tau
        x, y = math.cos(ang) * radius, math.sin(ang) * radius
        bot.append(bm.verts.new((x, y, -hh)))
        top.append(bm.verts.new((x, y, hh)))
    uv = bm.loops.layers.uv.verify()
    for i in range(segs):
        f = bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        u0, u1 = (i / segs) * u_span, ((i + 1) / segs) * u_span
        for loop, uvco in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, v_span), (u0, v_span)]):
            loop[uv].uv = uvco
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=None)


# =====================================================================
# Smooth Spline & Organic Sculpting Helpers
# =====================================================================

def _catmull_rom(pts, samples_per_seg=4):
    """Smooth Catmull-Rom interpolation of [(Vector, rx, ry), ...] so limbs & tails curve organically!"""
    if len(pts) < 3:
        return pts
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        steps = samples_per_seg if i < n - 2 else samples_per_seg + 1
        for s in range(steps):
            t = s / samples_per_seg
            t2, t3 = t * t, t * t * t
            def _cr(a, b, c, d):
                return 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
            pos = Vector((
                _cr(p0[0].x, p1[0].x, p2[0].x, p3[0].x),
                _cr(p0[0].y, p1[0].y, p2[0].y, p3[0].y),
                _cr(p0[0].z, p1[0].z, p2[0].z, p3[0].z),
            ))
            rx = max(0.0005, _cr(p0[1], p1[1], p2[1], p3[1]))
            ry = max(0.0005, _cr(p0[2], p1[2], p2[2], p3[2]))
            out.append((pos, rx, ry))
    return out


def _loft_tube(bm, pts_radii, segs=12, cap_start=True, cap_end=True, smooth_spline=False):
    pts = [(Vector(p), rx, ry) for (p, rx, ry) in pts_radii]
    if smooth_spline and len(pts) >= 3:
        pts = _catmull_rom(pts, samples_per_seg=4)
    rings = []
    n = len(pts)
    for i, (p, rx, ry) in enumerate(pts):
        if i == 0:
            tang = (pts[1][0] - p).normalized()
        elif i == n - 1:
            tang = (p - pts[-2][0]).normalized()
        else:
            tang = (pts[i + 1][0] - pts[i - 1][0]).normalized()
        if tang.length < 1e-6:
            tang = Vector((0, 0, 1))
        y_ax = Vector((0, 1, 0))
        if abs(tang.dot(y_ax)) > 0.92:
            y_ax = Vector((1, 0, 0))
        side = tang.cross(y_ax).normalized()
        up = side.cross(tang).normalized()
        ring = []
        for j in range(segs):
            a = (j / segs) * math.tau
            v_pos = p + side * (math.cos(a) * rx) + up * (math.sin(a) * ry)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for k in range(n - 1):
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((rings[k][j], rings[k][nj], rings[k + 1][nj], rings[k + 1][j]))
    if cap_start:
        c0 = bm.verts.new(pts[0][0])
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((c0, rings[0][nj], rings[0][j]))
    if cap_end:
        c1 = bm.verts.new(pts[-1][0])
        for j in range(segs):
            nj = (j + 1) % segs
            bm.faces.new((c1, rings[-1][j], rings[-1][nj]))


def _add_ellipsoid(bm, center, radii, rot=(0, 0, 0), u_seg=14, v_seg=10):
    res = bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=res["verts"])
    if rot != (0, 0, 0):
        bmesh.ops.rotate(bm, matrix=Euler(rot).to_matrix(), verts=res["verts"])
    bmesh.ops.translate(bm, verts=res["verts"], vec=Vector(center))
    return res["verts"]


def make_plinth_with_feet(name, w, d, h, mats, stone_key="black_granite",
                          feet=True, stepped=False, hebrew_text=None, sig_text=None,
                          plaque_dark_flush=False):
    objs = []
    foot_h = 0.009 if feet else 0.0
    if feet:
        for sx in (-1, 1):
            for sy in (-1, 1):
                objs.append(make_lathe(
                    f"{name}_Ft_{sx}_{sy}",
                    [(0.0055, 0.0), (0.0085, 0.003), (0.0085, 0.0065), (0.0055, foot_h)],
                    segments=16, center=(sx * (w * 0.42), sy * (d * 0.36), 0.0), mat=mats["gold_antique"]
                ))
    stone = mats[stone_key]
    if stepped:
        h1, h2 = h * 0.64, h * 0.36
        objs.append(make_beveled_box(f"{name}_Low", (w, d, h1), (0, 0, foot_h + h1 * 0.5),
                                     bevel=0.0018, mat=stone, uv_scale=3.0))
        objs.append(make_beveled_box(f"{name}_Top", (w * 0.92, d * 0.88, h2),
                                     (0, 0, foot_h + h1 + h2 * 0.5), bevel=0.0014, mat=stone, uv_scale=3.0))
    else:
        objs.append(make_beveled_box(f"{name}_Slab", (w, d, h), (0, 0, foot_h + h * 0.5),
                                     bevel=0.0016, mat=stone, uv_scale=3.0))

    top_z = foot_h + h
    plaque_z = foot_h + (h * 0.32 if stepped else h * 0.50)
    if hebrew_text:
        is_dark = (stone_key == "black_granite")
        he_mat = make_hebrew_banner_material(
            f"FM_{name}_Heb", hebrew_text,
            bg_rgb=(12, 12, 13) if is_dark else (188, 146, 58),
            ink_rgb=(245, 206, 98) if is_dark else (28, 16, 6),
            font_size=104 if len(hebrew_text) <= 12 else 74,
            border=(not plaque_dark_flush)
        )
        pw = min(w * 0.56, 0.165)
        ph = min(h * (0.56 if stepped else 0.72), 0.024)
        objs.append(make_textured_quad(f"{name}_HebPlaque", pw, ph,
                                       center=(0.0, -d * 0.5 - 0.0008, plaque_z),
                                       mat=he_mat, thickness=0.0014))
    elif sig_text:
        sig_mat = make_signature_plaque_material(f"FM_{name}_Sig", text=sig_text, bg_mode="dark")
        pw = min(w * 0.50, 0.095)
        ph = min(h * 0.70, 0.021)
        objs.append(make_textured_quad(f"{name}_SigPlaque", pw, ph,
                                       center=(0.0, -d * 0.5 - 0.0008, plaque_z),
                                       mat=sig_mat, thickness=0.0012))
    return objs, top_z


def make_taper_candle(name, radius, height, base_center, mats):
    objs = []
    r, h = radius, height
    prof = [
        (r * 0.92, 0.0), (r * 1.00, h * 0.06), (r * 0.92, h * 0.62),
        (r * 0.80, h * 0.88), (r * 0.62, h * 0.94), (r * 0.25, h * 0.98), (0.0, h)
    ]
    objs.append(make_lathe(f"{name}_Wax", prof, segments=18, center=base_center, mat=mats["white_wax"], smooth=True))
    objs.append(make_lathe(
        f"{name}_Wick", [(0.0007, 0.0), (0.0005, 0.0055), (0.0, 0.0065)],
        segments=8, center=(base_center[0], base_center[1], base_center[2] + h - 0.0005), mat=mats["wick"]
    ))
    return objs


def make_candle_cup(name, r, h, center, mat, flared=True):
    if flared:
        prof = [
            (r * 0.45, 0.0), (r * 0.58, h * 0.20), (r * 0.68, h * 0.55),
            (r * 1.05, h * 0.88), (r * 1.08, h), (r * 0.78, h),
            (r * 0.72, h * 0.35), (0.0, h * 0.35)
        ]
    else:
        prof = [
            (r * 0.60, 0.0), (r * 0.85, h * 0.15), (r * 0.88, h * 0.85),
            (r * 1.06, h), (r * 0.75, h), (r * 0.70, h * 0.35), (0.0, h * 0.35)
        ]
    return make_lathe(name, prof, segments=22, center=center, mat=mat, smooth=True)


def make_oil_juglet_turret(name, r, h, center, mat):
    prof = [
        (r * 0.65, 0.0), (r * 0.85, h * 0.14), (r * 0.72, h * 0.26),
        (r * 1.02, h * 0.50), (r * 0.96, h * 0.72), (r * 0.56, h * 0.86),
        (r * 0.62, h * 0.94), (r * 0.45, h), (0.0, h)
    ]
    return make_lathe(name, prof, segments=22, center=center, mat=mat, smooth=True)


def make_dove(name, scale, center, mat, flip_x=False):
    bm = bmesh.new()
    s = scale
    fx = -1.0 if flip_x else 1.0
    _add_ellipsoid(bm, (0.0, 0.0, 0.0), (s * 0.44, s * 0.22, s * 0.26), (0, fx * 0.15, 0))
    _add_ellipsoid(bm, (-fx * s * 0.28, 0.0, s * 0.24), (s * 0.17, s * 0.15, s * 0.18))
    _add_ellipsoid(bm, (-fx * s * 0.44, 0.0, s * 0.26), (s * 0.11, s * 0.055, s * 0.045))
    _add_ellipsoid(bm, (fx * s * 0.46, 0.0, -s * 0.08), (s * 0.30, s * 0.14, s * 0.10), (0, -fx * 0.30, 0))
    for wy in (-1, 1):
        _add_ellipsoid(bm, (fx * s * 0.16, wy * s * 0.15, s * 0.32),
                       (s * 0.34, s * 0.075, s * 0.26), (wy * 0.30, -fx * 0.55, 0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_rampant_lion(name, face_dir, scale, foot_pos, mats, with_pad=False):
    """
    Sculpted Rampant Heraldic Lion of Judah (Pass 2):
    - Smooth Catmull-Rom muscular feline torso, bent haunches, gripping forelimbs & flowing S-tail
    - Continuous sculpted bronze-gold fluted mane cape (NO shiny round balloon balls!)
    - Flowing tapered teardrop tail tuft
    """
    objs = []
    s = scale
    d = float(face_dir)
    fx, fy, fz = foot_pos

    if with_pad:
        objs.append(make_beveled_box(
            f"{name}_Pad", (s * 0.46, s * 0.32, s * 0.075),
            (fx, fy, fz + s * 0.0375), bevel=s * 0.014, mat=mats["silver_satin"]
        ))
        objs.append(make_beveled_box(
            f"{name}_PadRim", (s * 0.38, s * 0.24, s * 0.025),
            (fx, fy, fz + s * 0.082), bevel=s * 0.008, mat=mats["bronze_gold"]
        ))
        z0 = fz + s * 0.092
    else:
        z0 = fz

    bm_body = bmesh.new()
    bm_mane = bmesh.new()

    def P(lx, ly, lz):
        return Vector((fx + d * lx * s, fy + ly * s, z0 + lz * s))

    # 1. Full muscular cat-like S-curved torso (deep haunches -> slender waist -> broad barrel chest)
    torso_pts = [
        (P(-0.14, 0.0, 0.34), s * 0.125, s * 0.118),
        (P(-0.16, 0.0, 0.48), s * 0.128, s * 0.118),
        (P(-0.08, 0.0, 0.62), s * 0.094, s * 0.095),
        (P(0.03,  0.0, 0.76), s * 0.138, s * 0.132),
        (P(0.11,  0.0, 0.89), s * 0.145, s * 0.138),
        (P(0.15,  0.0, 1.00), s * 0.110, s * 0.108),
    ]
    _loft_tube(bm_body, torso_pts, segs=18, smooth_spline=True)

    # 2. Smoothly curved muscular hind legs planting solidly on base/pad
    for side_y, sx in [(-0.078, -0.02), (0.078, 0.05)]:
        hind_pts = [
            (P(-0.14, side_y * 0.85, 0.40), s * 0.092, s * 0.076),
            (P(sx + 0.03, side_y, 0.27), s * 0.072, s * 0.060),
            (P(sx - 0.10, side_y, 0.14), s * 0.052, s * 0.048),
            (P(sx - 0.01, side_y, 0.045), s * 0.048, s * 0.050),
            (P(sx + 0.09, side_y, 0.030), s * 0.066, s * 0.058),
        ]
        _loft_tube(bm_body, hind_pts, segs=12, smooth_spline=True)

    # 3. Muscular curved reaching forelegs gripping forward
    for side_y, z_sh, z_el, z_pw in [(-0.088, 0.86, 0.76, 0.81), (0.088, 0.78, 0.64, 0.66)]:
        fore_pts = [
            (P(0.10, side_y, z_sh), s * 0.074, s * 0.066),
            (P(0.24, side_y * 0.85, z_el), s * 0.056, s * 0.052),
            (P(0.37, side_y * 0.65, z_pw), s * 0.048, s * 0.046),
            (P(0.46, side_y * 0.45, z_pw + 0.015), s * 0.058, s * 0.054),
        ]
        _loft_tube(bm_body, fore_pts, segs=12, smooth_spline=True)

    # 4. Proud sculpted roaring feline head (clear muzzle, roaring jaw, bold brow, ears)
    _add_ellipsoid(bm_body, P(0.18, 0.0, 1.06), (s * 0.118, s * 0.102, s * 0.106))
    _add_ellipsoid(bm_body, P(0.30, 0.0, 1.065), (s * 0.080, s * 0.068, s * 0.054))
    _add_ellipsoid(bm_body, P(0.29, 0.0, 0.99), (s * 0.072, s * 0.054, s * 0.036), (0, -d * 0.28, 0))
    _add_ellipsoid(bm_body, P(0.36, 0.0, 1.085), (s * 0.030, s * 0.034, s * 0.026))
    for ey in (-0.076, 0.076):
        _add_ellipsoid(bm_body, P(0.15, ey, 1.155), (s * 0.032, s * 0.024, s * 0.036))

    # 5. Continuous sculpted antique bronze-gold MANE CAPE with sweeping fur strands (NO round balls!)
    # Core continuous hood draping from crown over back of head down to shoulders & chest
    mane_hood = [
        (P(0.16, 0.0, 1.18), s * 0.085, s * 0.108),
        (P(0.06, 0.0, 1.14), s * 0.135, s * 0.145),
        (P(-0.02, 0.0, 1.00), s * 0.150, s * 0.158),
        (P(0.00, 0.0, 0.86), s * 0.148, s * 0.156),
        (P(0.06, 0.0, 0.74), s * 0.125, s * 0.138),
    ]
    _loft_tube(bm_mane, mane_hood, segs=18, smooth_spline=True)
    # Swept sculpted fur lock strands hugging the hood (organic tapering ribbons, NOT spheres!)
    for i in range(14):
        ang = (i / 14.0) * math.tau
        cy = math.sin(ang) * 0.125
        cz_top = 1.06 + math.cos(ang) * 0.115
        cx_top = 0.12 - max(0.0, -math.cos(ang)) * 0.06
        _loft_tube(bm_mane, [
            (P(cx_top, cy * 0.9, cz_top), s * 0.034, s * 0.028),
            (P(cx_top - 0.11, cy * 1.12, cz_top - 0.12), s * 0.038, s * 0.032),
            (P(cx_top - 0.08, cy * 1.02, cz_top - 0.25), s * 0.022, s * 0.020),
        ], segs=8, smooth_spline=True)

    # 6. Flowing Catmull-Rom S-Curved Lion Tail with tapered sculpted fur-tuft tip!
    tail_pts = [
        (P(-0.20, 0.0, 0.36), s * 0.034, s * 0.034),
        (P(-0.33, 0.0, 0.44), s * 0.027, s * 0.027),
        (P(-0.40, 0.0, 0.62), s * 0.024, s * 0.024),
        (P(-0.32, 0.0, 0.84), s * 0.022, s * 0.022),
        (P(-0.37, 0.0, 1.02), s * 0.020, s * 0.020),
        (P(-0.48, 0.0, 0.98), s * 0.017, s * 0.017),
    ]
    _loft_tube(bm_body, tail_pts, segs=10, smooth_spline=True)
    # Sculpted curved teardrop tuft at tail tip (NO round marble!)
    tuft_pts = [
        (P(-0.47, 0.0, 0.98), s * 0.022, s * 0.020),
        (P(-0.52, 0.0, 0.90), s * 0.044, s * 0.034),
        (P(-0.49, 0.0, 0.81), s * 0.034, s * 0.028),
        (P(-0.43, 0.0, 0.77), s * 0.014, s * 0.012),
    ]
    _loft_tube(bm_mane, tuft_pts, segs=10, smooth_spline=True)

    objs.append(new_mesh_obj(f"{name}_SilverBody", bm_body, mat=mats["silver_satin"], smooth=True))
    objs.append(new_mesh_obj(f"{name}_GoldMane", bm_mane, mat=mats["bronze_gold"], smooth=True))
    return objs


def make_vine_leaf(name, scale, center, rot_euler, mat):
    pts = [
        (0.0, -0.55), (0.28, -0.35), (0.62, -0.40), (0.48, -0.05),
        (0.70, 0.20), (0.32, 0.26), (0.22, 0.62), (0.0, 0.78),
        (-0.22, 0.62), (-0.32, 0.26), (-0.70, 0.20), (-0.48, -0.05),
        (-0.62, -0.40), (-0.28, -0.35),
    ]
    pts_s = [(x * scale, z * scale) for (x, z) in pts]
    obj = make_extruded_poly(name, pts_s, scale * 0.16, plane="XZ", bevel=scale * 0.03, mat=mat, smooth=True)
    obj.rotation_euler = Euler(rot_euler)
    obj.location = Vector(center)
    return obj


# =====================================================================
# 1 & 2. B035 & B040 — LIONS HANUKKAH MENORAHS (Refined!)
# =====================================================================
def build_lions_menorah(mats, with_candles=False, hebrew_plaque=None):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "LionsMenBase", w=0.38, d=0.130, h=0.056, mats=mats,
        stone_key="black_granite", feet=True, stepped=True,
        hebrew_text=hebrew_plaque, plaque_dark_flush=True
    )
    objs.extend(objs_p)

    trunk_h = 0.268
    bar_w = 0.36
    bar_z = z0 + trunk_h
    # Sculpted silver-and-bronze vine tree trunk with ornate arched vine brackets (matches B035/00.png & B040/00.png!)
    bm_tr = bmesh.new()
    _loft_tube(bm_tr, [
        ((0, 0, z0), 0.034, 0.024),
        ((0, 0, z0 + 0.045), 0.022, 0.018),
        ((0, 0, z0 + 0.145), 0.019, 0.017),
        ((0, 0, z0 + 0.220), 0.025, 0.019),
        ((0, 0, bar_z), 0.042, 0.021),
    ], segs=16, smooth_spline=True)
    for side in (-1, 1):
        _loft_tube(bm_tr, [
            ((0, 0, z0 + 0.185), 0.017, 0.015),
            ((side * 0.052, 0, z0 + 0.236), 0.015, 0.014),
            ((side * 0.120, 0, bar_z - 0.010), 0.013, 0.014),
            ((side * 0.174, 0, bar_z - 0.003), 0.011, 0.014),
        ], segs=12, smooth_spline=True)
    objs.append(new_mesh_obj("LionsTreeTrunk", bm_tr, mat=mats["bronze_gold"], smooth=True))

    # Decorative twining golden vine & grape relief running up the trunk & across the crossbar
    bm_vine = bmesh.new()
    v_pts = [((math.sin(i * 0.65) * 0.016, -0.018, z0 + 0.015 + i * 0.026), 0.0038, 0.0038) for i in range(11)]
    _loft_tube(bm_vine, v_pts, segs=8, smooth_spline=True)
    objs.append(new_mesh_obj("LionsTrunkVine", bm_vine, mat=mats["gold_antique"], smooth=True))

    # Ornate silver-filigree & bronze-gold horizontal top bar
    fil_mat = make_filigree_metal_material("FM_LionsBarFil", base_rgb=(176, 148, 86), dark_rgb=(44, 34, 20), pattern="arabesque")
    objs.append(make_beveled_box("LionsTopBar", (bar_w, 0.032, 0.022), (0, 0, bar_z + 0.004),
                                 bevel=0.003, mat=fil_mat, uv_scale=8.0))
    objs.append(make_beveled_box("LionsTopTrim", (bar_w * 0.98, 0.034, 0.005), (0, 0, bar_z + 0.015),
                                 bevel=0.0012, mat=mats["gold"]))

    # 9 Golden Candle Cups at uniform height across the bar (matching real B035 & B040 photos!)
    for idx in range(9):
        frac = (idx - 4) / 4.0
        cx = frac * (bar_w * 0.45)
        is_shamash = (idx == 4)
        cz = bar_z + 0.016
        objs.append(make_candle_cup(f"LionsCup_{idx}", 0.0135, 0.017, (cx, 0, cz), mats["gold_polished"]))
        if with_candles:
            ch = 0.088 if is_shamash else 0.098
            objs.extend(make_taper_candle(f"LionsCand_{idx}", 0.0055, ch, (cx, 0, cz + 0.012), mats))

    # Twin majestic sculpted rampant silver & antique bronze-gold Lions standing directly on granite!
    objs.extend(make_rampant_lion("LionLeft",  +1, 0.195, (-0.106, 0.0, z0), mats, with_pad=False))
    objs.extend(make_rampant_lion("LionRight", -1, 0.195, ( 0.106, 0.0, z0), mats, with_pad=False))
    return objs


# =====================================================================
# 3. G010 — "LIONS OF JUDAH" CANDLESTICKS (Clean filigree sconces + refined lions!)
# =====================================================================
def build_g010_lions_candlesticks(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G010Base", w=0.295, d=0.118, h=0.026, mats=mats,
        stone_key="beige_marble", feet=True, stepped=False, hebrew_text="להדליק נר של שבת"
    )
    objs.extend(objs_p)

    objs.extend(make_rampant_lion("G010LionL", +1, 0.122, (-0.088, 0.0, z0), mats, with_pad=True))
    objs.extend(make_rampant_lion("G010LionR", -1, 0.122, ( 0.088, 0.0, z0), mats, with_pad=True))

    fil_mat = make_filigree_metal_material("FM_G010Fil", base_rgb=(215, 212, 206), dark_rgb=(20, 18, 16), pattern="lattice")

    for side in (-1, 1):
        sx = side * 0.026
        # Clean non-overlapping filigree cylindrical sconce (ZERO Z-fighting!)
        objs.append(make_uv_cylinder(f"G010FilCore_{side}", radius=0.0112, height=0.068,
                                     center=(sx, 0.0, z0 + 0.088), segs=24, mat=fil_mat, u_span=2.0, v_span=1.5))
        objs.append(make_lathe(f"G010BotCap_{side}", [(0.005, 0.0), (0.010, 0.003), (0.0125, 0.009), (0.0112, 0.014)],
                               segments=24, center=(sx, 0.0, z0 + 0.042), mat=mats["gold_polished"]))
        objs.append(make_lathe(f"G010TopCollar_{side}", [(0.0112, 0.0), (0.0132, 0.004), (0.0122, 0.012)],
                               segments=24, center=(sx, 0.0, z0 + 0.120), mat=mats["gold"]))
        objs.append(make_candle_cup(f"G010Cup_{side}", 0.017, 0.020, (sx, 0, z0 + 0.130), mats["gold_polished"]))
        objs.extend(make_taper_candle(f"G010Cand_{side}", 0.0072, 0.102, (sx, 0, z0 + 0.145), mats))
    return objs


# =====================================================================
# 4. G070 — SHABAT CANDLESTICKS (Ornate filigree arches + curved open sanctuary door!)
# =====================================================================
def build_g070_shabat(mats):
    objs = []
    fil_s = make_filigree_metal_material("FM_G070DoorFil", base_rgb=(215, 212, 206), dark_rgb=(32, 28, 24), pattern="arabesque")
    col_mat = make_filigree_metal_material("FM_G070ColFil", base_rgb=(212, 206, 196), dark_rgb=(48, 38, 24), pattern="stone_vine")
    sanct_mat = make_hebrew_banner_material("FM_G070Sanct", "להדליק\nנר של\nשבת", bg_rgb=(208, 166, 62), ink_rgb=(32, 18, 8), font_size=56)

    for side in (-1, 1):
        cx = side * 0.056
        objs.append(make_beveled_box(
            f"G070Granite_{side}", (0.096, 0.096, 0.020), (cx, 0.0, 0.010),
            bevel=0.0014, mat=mats["black_granite"], uv_scale=3.0
        ))
        z0 = 0.020
        # Sculpted tiered silver & gold chalice pedestal with golden flared base crown
        objs.append(make_lathe(
            f"G070Ped_{side}",
            [(0.038, 0.0), (0.036, 0.006), (0.028, 0.014), (0.018, 0.026), (0.015, 0.034)],
            segments=28, center=(cx, 0, z0), mat=mats["silver"], smooth=True
        ))
        objs.append(make_lathe(
            f"G070GoldPedRim_{side}", [(0.0385, 0), (0.0395, 0.003), (0.037, 0.006)],
            segments=28, center=(cx, 0, z0 + 0.001), mat=mats["gold"]
        ))
        objs.append(make_lathe(
            f"G070GoldCalyx_{side}", [(0.027, 0.0), (0.021, 0.012), (0.016, 0.024)],
            segments=20, center=(cx, 0, z0 + 0.010), mat=mats["gold_antique"], smooth=True
        ))
        # Ornate textured architectural cylindrical sanctuary column
        objs.append(make_uv_cylinder(f"G070Shaft_{side}", radius=0.0195, height=0.088,
                                     center=(cx, 0, z0 + 0.078), segs=28, mat=col_mat, u_span=2.0, v_span=1.5))
        for zb in (0.034, 0.118):
            objs.append(make_lathe(f"G070Band_{side}_{zb:.2f}", [(0.0195, 0), (0.0225, 0.004), (0.0195, 0.008)],
                                   segments=28, center=(cx, 0, z0 + zb), mat=mats["gold"]))

        # Arched doorway frame on front of each candlestick
        objs.append(make_beveled_box(f"G070ColL_{side}", (0.004, 0.005, 0.056), (cx - 0.011, -0.019, z0 + 0.076), bevel=0.0006, mat=mats["silver"]))
        objs.append(make_beveled_box(f"G070ColR_{side}", (0.004, 0.005, 0.056), (cx + 0.011, -0.019, z0 + 0.076), bevel=0.0006, mat=mats["silver"]))
        # Curved arched pediment above door
        objs.append(make_dome(f"G070ArchTop_{side}", 0.013, 0.72, center=(cx, -0.016, z0 + 0.104), mat=mats["silver"]))

        if side == 1:
            # RIGHT candlestick: OPEN ARCHED FILIGREE DOOR swung left, revealing inscribed gold sanctuary inside!
            objs.append(make_textured_quad("G070SanctInterior", 0.019, 0.046, center=(cx, -0.0205, z0 + 0.076),
                                           mat=sanct_mat, thickness=0.0022))
            # Arched open door outline
            d_pts = [(-0.011, -0.022), (0.011, -0.022), (0.011, 0.012)]
            for i in range(1, 12):
                a = (i / 12.0) * math.pi
                d_pts.append((math.cos(a) * 0.011, 0.012 + math.sin(a) * 0.011))
            d_pts.append((-0.011, 0.012))
            door = make_extruded_poly("G070ArchedDoor", d_pts, 0.0038, plane="XZ", bevel=0.0006, mat=fil_s, smooth=True, uv_scale=18.0)
            door.rotation_euler = Euler((0, 0, 0.22))
            door.location = Vector((cx - 0.023, -0.022, z0 + 0.078))
            objs.append(door)
        else:
            # LEFT candlestick: Closed ornate golden relief panel on front of arched door!
            objs.append(make_beveled_box("G070ClosedPanel", (0.018, 0.004, 0.044), (cx, -0.0205, z0 + 0.076),
                                         bevel=0.0008, mat=mats["gold_antique"]))

        objs.append(make_candle_cup(f"G070Cup_{side}", 0.022, 0.018, (cx, 0, z0 + 0.122), mats["gold_polished"]))
        objs.extend(make_taper_candle(f"G070Cand_{side}", 0.0075, 0.110, (cx, 0, z0 + 0.134), mats))
    return objs


# =====================================================================
# 5. G080 — MENORAH INSERT FOR CANDLESTICKS (Crisp bold 'חג שמח'!)
# =====================================================================
def build_g080_insert(mats):
    objs = []
    objs.append(make_beveled_box("G080Stand", (0.072, 0.048, 0.022), (0, 0, 0.011),
                                 bevel=0.0012, mat=mats["beige_marble"], uv_scale=4.0))
    objs.append(make_lathe("G080Socket", [(0.014, 0), (0.015, 0.007), (0.011, 0.009)],
                           segments=24, center=(0, 0, 0.022), mat=mats["gold_antique"]))
    objs.append(make_lathe("G080Plug", [(0.011, 0.0), (0.011, 0.028), (0.014, 0.032)],
                           segments=24, center=(0, 0, 0.031), mat=mats["gold_polished"]))

    bar_w = 0.240
    bar_z = 0.072
    bar_pts = [
        (-bar_w * 0.50, bar_z + 0.008), (bar_w * 0.50, bar_z + 0.008),
        (bar_w * 0.44, bar_z - 0.008), (0.044, bar_z - 0.010),
        (0.038, bar_z - 0.017), (-0.038, bar_z - 0.017),
        (-0.044, bar_z - 0.010), (-bar_w * 0.44, bar_z - 0.008)
    ]
    objs.append(make_extruded_poly("G080Bar", bar_pts, 0.024, plane="XZ", offset_axis=0.0,
                                   bevel=0.0016, mat=mats["silver"], smooth=False))
    he_mat = make_hebrew_banner_material("FM_G080Heb", "חג שמח", bg_rgb=(28, 22, 14), ink_rgb=(242, 202, 92), font_size=118)
    objs.append(make_textured_quad("G080Banner", 0.078, 0.018, center=(0, -0.0132, bar_z - 0.003),
                                   mat=he_mat, thickness=0.0024))

    for idx in range(9):
        cx = ((idx - 4) / 4.0) * (bar_w * 0.44)
        if idx == 4:
            objs.append(make_oil_juglet_turret(f"G080Center_{idx}", 0.012, 0.028, (cx, 0, bar_z + 0.008), mats["gold"]))
        elif idx in (3, 5):
            objs.append(make_oil_juglet_turret(f"G080Mid_{idx}", 0.010, 0.021, (cx, 0, bar_z + 0.008), mats["gold"]))
        else:
            objs.append(make_candle_cup(f"G080Cup_{idx}", 0.011, 0.012, (cx, 0, bar_z + 0.008), mats["gold_polished"]))
    return objs


# =====================================================================
# 6. G090 — GRAPE CANDLESTICKS (Carved relief columns + lush vines + perched doves!)
# =====================================================================
def build_g090_grape(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G090Base", w=0.195, d=0.125, h=0.024, mats=mats,
        stone_key="pink_marble", feet=False, stepped=False, hebrew_text="שבת שלום"
    )
    objs.extend(objs_p)

    col_mat = make_filigree_metal_material("FM_G090StoneVine", base_rgb=(202, 198, 190), dark_rgb=(42, 34, 22), pattern="stone_vine")

    for side in (-1, 1):
        cx = side * 0.044
        objs.append(make_lathe(
            f"G090Foot_{side}",
            [(0.036, 0.0), (0.035, 0.006), (0.031, 0.012), (0.024, 0.018), (0.022, 0.024)],
            segments=32, center=(cx, 0, z0), mat=mats["silver"], smooth=True
        ))
        objs.append(make_lathe(f"G090FootGold_{side}", [(0.0365, 0), (0.0375, 0.003), (0.0355, 0.006)],
                               segments=32, center=(cx, 0, z0 + 0.001), mat=mats["gold"]))
        # Rich normal-mapped stone & engraved vine cylindrical column (replaces smooth bare tube!)
        objs.append(make_uv_cylinder(f"G090Col_{side}", radius=0.0208, height=0.108,
                                     center=(cx, 0, z0 + 0.076), segs=28, mat=col_mat, u_span=2.0, v_span=2.0))

        # Dense intertwined twin 3D sculpted antique-gold grapevines wrapping the column!
        bm_v = bmesh.new()
        for phase in (0.0, math.pi):
            v_pts = []
            for i in range(24):
                t = i / 23.0
                ang = phase + t * math.tau * 1.4 + (0.3 if side > 0 else -0.3)
                v_pts.append(((cx + math.sin(ang) * 0.0228, -math.cos(ang) * 0.0228, z0 + 0.025 + t * 0.100), 0.0030, 0.0030))
            _loft_tube(bm_v, v_pts, segs=8, smooth_spline=True)
        objs.append(new_mesh_obj(f"G090Vine_{side}", bm_v, mat=mats["gold_antique"], smooth=True))

        bm_gr = bmesh.new()
        for ang, zc in [(-0.45, 0.100), (0.45, 0.072), (-0.15, 0.048), (0.85, 0.092), (-0.95, 0.068), (2.4, 0.080)]:
            gx0 = cx + math.sin(ang) * 0.0238
            gy0 = -math.cos(ang) * 0.0238
            tx, ty = math.cos(ang), math.sin(ang)
            for row, cnt in [(0, 3), (1, 3), (2, 2), (3, 1)]:
                for k in range(cnt):
                    off = (k - (cnt - 1) * 0.5) * 0.0040
                    _add_ellipsoid(bm_gr, (gx0 + tx * off, gy0 + ty * off, z0 + zc - row * 0.0038),
                                   (0.0028, 0.0028, 0.0028), u_seg=8, v_seg=6)
            objs.append(make_vine_leaf(
                f"G090Leaf_{side}_{ang:.2f}", scale=0.015,
                center=(cx + math.sin(ang + 0.55) * 0.0242, -math.cos(ang + 0.55) * 0.0242, z0 + zc + 0.010),
                rot_euler=(0.0, 0.25 * side, ang + 0.55), mat=mats["gold_antique"]
            ))
        objs.append(new_mesh_obj(f"G090Grapes_{side}", bm_gr, mat=mats["gold"], smooth=True))

        # Signature miniature perched golden Dove on the upper outer shoulder of EACH candlestick (exact G090/00.jpg!)
        objs.append(make_dove(f"G090Dove_{side}", 0.018, (cx + side * 0.026, -0.004, z0 + 0.106),
                              mats["gold"], flip_x=(side < 0)))

        objs.append(make_lathe(
            f"G090Bobeche_{side}",
            [(0.020, 0.0), (0.032, 0.004), (0.033, 0.012), (0.031, 0.016),
             (0.016, 0.016), (0.015, 0.006), (0.0, 0.006)],
            segments=32, center=(cx, 0, z0 + 0.128), mat=mats["gold_polished"], smooth=True
        ))
    return objs


# =====================================================================
# 7. G1 — GLASS INSERT SET (NO PHOTO)
# =====================================================================
def build_g1_glass_inserts(mats):
    objs = []
    for side in (-1, 1):
        cx = side * 0.024
        prof = [
            (0.0, 0.0), (0.0105, 0.0), (0.0115, 0.008), (0.0135, 0.044),
            (0.0168, 0.049), (0.0152, 0.050), (0.0120, 0.045),
            (0.0102, 0.006), (0.0, 0.006)
        ]
        objs.append(make_lathe(f"G1Glass_{side}", prof, segments=28, center=(cx, 0, 0.0),
                               mat=mats["crystal_glass"], smooth=True))
        objs.append(make_lathe(f"G1Collar_{side}", [(0.0115, 0), (0.0126, 0.001), (0.0126, 0.004), (0.0118, 0.005)],
                               segments=28, center=(cx, 0, 0.008), mat=mats["gold_polished"]))
    return objs


# =====================================================================
# 8. G110 — FLOWER CANDLESTICKS (Clean layered calyx -> Hebrew collar -> 4-petal lotus cup!)
# =====================================================================
def build_g110_flower(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G110Base", w=0.160, d=0.105, h=0.022, mats=mats,
        stone_key="beige_marble", feet=True, stepped=False, hebrew_text="שבת קודש"
    )
    objs.extend(objs_p)

    for side, word in [(-1, "שבת"), (1, "קודש")]:
        cx = side * 0.036
        # Graceful waisted silver floral chalice stem
        objs.append(make_lathe(
            f"G110Stem_{side}",
            [(0.030, 0.0), (0.029, 0.005), (0.022, 0.014), (0.010, 0.028),
             (0.0085, 0.052), (0.016, 0.066), (0.014, 0.072)],
            segments=28, center=(cx, 0, z0), mat=mats["silver"], smooth=True
        ))
        objs.append(make_lathe(f"G110FootRim_{side}", [(0.0305, 0), (0.0315, 0.003), (0.0295, 0.006)],
                               segments=28, center=(cx, 0, z0 + 0.001), mat=mats["gold"]))
        # Lower sculpted 6-petal golden floral calyx BELOW the Hebrew collar (ZERO overlap!)
        bm_pet = bmesh.new()
        for k in range(6):
            ang = (k / 6.0) * math.tau
            px = cx + math.sin(ang) * 0.0145
            py = -math.cos(ang) * 0.0145
            _add_ellipsoid(bm_pet, (px, py, z0 + 0.064), (0.0065, 0.0045, 0.011),
                           rot=(-0.35 * math.cos(ang), -0.35 * math.sin(ang), ang), u_seg=10, v_seg=8)
        objs.append(new_mesh_obj(f"G110Petals_{side}", bm_pet, mat=mats["gold_antique"], smooth=True))

        # Middle cylindrical Hebrew-inscribed collar ('שבת' / 'קודש') cleanly ABOVE petals!
        objs.append(make_lathe(f"G110CollarCore_{side}", [(0.0142, 0), (0.0142, 0.022)],
                               segments=24, center=(cx, 0, z0 + 0.072), mat=mats["gold_antique"]))
        w_mat = make_hebrew_banner_material(f"FM_G110_{side}", word, bg_rgb=(36, 26, 14), ink_rgb=(242, 204, 96), font_size=118)
        objs.append(make_textured_quad(f"G110Med_{side}", 0.022, 0.015, center=(cx, -0.0148, z0 + 0.083),
                                       mat=w_mat, thickness=0.0020))

        # Flared 4-cornered lotus-petal golden candle bobeche rim on top (matches G110/00.jpg!)
        objs.append(make_beveled_box(f"G110LotusRim_{side}", (0.038, 0.038, 0.007), (cx, 0, z0 + 0.098),
                                     bevel=0.0022, mat=mats["gold_polished"]))
        objs.append(make_candle_cup(f"G110Cup_{side}", 0.018, 0.012, (cx, 0, z0 + 0.094), mats["gold"]))
        objs.extend(make_taper_candle(f"G110Cand_{side}", 0.0072, 0.100, (cx, 0, z0 + 0.104), mats))
    return objs


# =====================================================================
# 9. G120 — INSERT FOR "LIONS OF JUDAH"
# =====================================================================
def build_g120_lions_insert(mats):
    objs = []
    bar_w = 0.280
    bar_z = 0.036
    for side in (-1, 1):
        objs.append(make_lathe(
            f"G120Peg_{side}",
            [(0.0095, 0.0), (0.0105, 0.004), (0.0095, 0.026), (0.012, 0.030)],
            segments=20, center=(side * 0.025, 0.0, 0.0), mat=mats["gold_antique"]
        ))
    objs.append(make_beveled_box("G120Bar", (bar_w, 0.024, 0.015), (0, 0, bar_z), bevel=0.0018, mat=mats["silver"]))
    objs.append(make_beveled_box("G120BarTrim", (bar_w * 0.99, 0.026, 0.004), (0, 0, bar_z + 0.0075),
                                 bevel=0.0008, mat=mats["gold"]))
    he_mat = make_hebrew_banner_material("FM_G120Heb", "חג האורים", bg_rgb=(28, 22, 14), ink_rgb=(242, 202, 92), font_size=102)
    objs.append(make_textured_quad("G120Banner", 0.094, 0.016, center=(0, -0.0132, bar_z - 0.001),
                                   mat=he_mat, thickness=0.0022))

    for idx in range(9):
        cx = ((idx - 4) / 4.0) * (bar_w * 0.45)
        if idx == 4:
            objs.append(make_oil_juglet_turret(f"G120Jug_{idx}", 0.012, 0.028, (cx, 0, bar_z + 0.009), mats["gold"]))
        elif idx in (2, 3, 5, 6):
            h_jug = 0.022 if idx in (3, 5) else 0.019
            objs.append(make_oil_juglet_turret(f"G120Jug_{idx}", 0.010, h_jug, (cx, 0, bar_z + 0.009), mats["gold"]))
        else:
            objs.append(make_candle_cup(f"G120Cup_{idx}", 0.011, 0.012, (cx, 0, bar_z + 0.009), mats["gold_polished"]))
            objs.extend(make_taper_candle(f"G120Cand_{idx}", 0.0044, 0.088, (cx, 0, bar_z + 0.018), mats))
    return objs


# =====================================================================
# 10. G140 — JERUSALEM CANDLESTICKS (Curved Jerusalem Relief & Priestly Blessing!)
# =====================================================================
def build_g140_jerusalem(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G140Base", w=0.195, d=0.125, h=0.022, mats=mats,
        stone_key="beige_marble", feet=True, stepped=False, hebrew_text="זכור את יום השבת לקדשו"
    )
    objs.extend(objs_p)

    col_mat = make_filigree_metal_material("FM_G140JerCol", base_rgb=(204, 196, 182), dark_rgb=(88, 76, 58), pattern="stone_vine")
    # Custom engraved Old City Jerusalem / Blessing silver-and-gold front relief medallions
    jer_relief = make_hebrew_banner_material("FM_G140MedL", "ירושלים", bg_rgb=(206, 168, 72), ink_rgb=(42, 28, 12), font_size=92)
    shin_relief = make_hebrew_banner_material("FM_G140MedR", "ש", bg_rgb=(206, 168, 72), ink_rgb=(42, 28, 12), font_size=110)

    for side in (-1, 1):
        cx = side * 0.044
        objs.append(make_lathe(
            f"G140Foot_{side}",
            [(0.036, 0.0), (0.034, 0.007), (0.026, 0.015), (0.020, 0.022)],
            segments=32, center=(cx, 0, z0), mat=mats["silver"], smooth=True
        ))
        objs.append(make_lathe(f"G140FootRim_{side}", [(0.0365, 0), (0.0375, 0.003), (0.0355, 0.006)],
                               segments=32, center=(cx, 0, z0 + 0.001), mat=mats["gold"]))
        objs.append(make_uv_cylinder(f"G140Col_{side}", radius=0.0205, height=0.102,
                                     center=(cx, 0, z0 + 0.072), segs=28, mat=col_mat, u_span=2.0, v_span=2.0))
        # Raised twin golden architectural framing rings & arched gold portal hugging the column!
        for zr in (0.024, 0.046, 0.114):
            objs.append(make_lathe(f"G140Ring_{side}_{zr:.2f}", [(0.0205, 0), (0.0230, 0.003), (0.0205, 0.006)],
                                   segments=28, center=(cx, 0, z0 + zr), mat=mats["gold_antique"]))
        for sx in (-0.012, 0.012):
            objs.append(make_lathe(f"G140Pil_{side}_{sx:.3f}", [(0.0028, 0), (0.0028, 0.068)],
                                   segments=12, center=(cx + sx, -0.0185, z0 + 0.048), mat=mats["gold"]))
        objs.append(make_dome(f"G140ArchCrown_{side}", 0.0145, 0.65, center=(cx, -0.014, z0 + 0.112), mat=mats["gold"]))
        # Sculpted Old City Jerusalem dome/arch silhouette (left) & Shin/blessing emblem (right)
        if side == -1:
            objs.append(make_dome("G140CityDomeC", 0.0075, 0.85, center=(cx, -0.021, z0 + 0.092), mat=mats["gold_polished"]))
            objs.append(make_beveled_box("G140CityWall", (0.022, 0.006, 0.030), (cx, -0.0205, z0 + 0.075), bevel=0.0008, mat=mats["silver"]))
            objs.append(make_textured_quad("G140LabelL", 0.022, 0.009, center=(cx, -0.0225, z0 + 0.056), mat=jer_relief, thickness=0.0018))
        else:
            objs.append(make_beveled_box("G140ArchBackR", (0.022, 0.005, 0.048), (cx, -0.020, z0 + 0.080), bevel=0.0008, mat=mats["silver"]))
            objs.append(make_textured_quad("G140ShinR", 0.018, 0.018, center=(cx, -0.0225, z0 + 0.090), mat=shin_relief, thickness=0.0020))
            for hs in (-0.006, 0.006):
                objs.append(make_beveled_box(f"G140Hand_{hs:.3f}", (0.007, 0.004, 0.018), (cx + hs, -0.0225, z0 + 0.066),
                                             bevel=0.0012, rot_euler=(0, hs * 30.0, 0), mat=mats["gold"]))

        objs.append(make_candle_cup(f"G140Cup_{side}", 0.023, 0.016, (cx, 0, z0 + 0.122), mats["gold_polished"]))
        objs.extend(make_taper_candle(f"G140Cand_{side}", 0.0072, 0.104, (cx, 0, z0 + 0.134), mats))
    return objs


# =====================================================================
# 11. G150 — TREE OF LIFE CANDLEHOLDERS (Unified split pear canopy — ZERO wide bean gap!)
# =====================================================================
def build_g150_tree_of_life(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G150Base", w=0.140, d=0.105, h=0.030, mats=mats,
        stone_key="black_granite", feet=True, stepped=False
    )
    objs.extend(objs_p)

    # ONE unified pear-shaped Tree canopy cleanly split by a razor-thin 2.5mm hairline vertical seam at X=0!
    fil_dark = make_filigree_metal_material("FM_G150Core", base_rgb=(172, 168, 162), dark_rgb=(28, 26, 24), pattern="arabesque")
    for side in (-1, 1):
        bm_core = bmesh.new()
        res = bmesh.ops.create_uvsphere(bm_core, u_segments=24, v_segments=16, radius=1.0)
        for v in res["verts"]:
            # True split hemisphere of a SINGLE unified pear-shaped tree crown (gap only 1.5mm on each side!)
            ux = v.co.x
            if side > 0:
                x = 0.0014 + max(0.0, ux) * 0.064
            else:
                x = -0.0014 + min(0.0, ux) * 0.064
            y = v.co.y * 0.048
            z = v.co.z * 0.066
            # Lush broad lower-middle pear curve tapering slightly toward top crown (matches G150/00.jpg!)
            taper = 1.08 - 0.24 * max(0.0, z / 0.066)
            x = (0.0014 * side) + (x - 0.0014 * side) * taper
            y *= taper
            v.co = Vector((x, y, z0 + 0.144 + z))
        objs.append(new_mesh_obj(f"G150Core_{side}", bm_core, mat=fil_dark, smooth=True, box_uv_scale=14.0))

    bm_tree = bmesh.new()
    bm_gold = bmesh.new()
    bm_turq = bmesh.new()

    for side in (-1, 1):
        s = float(side)
        # Compact unified split silver trunk (nearly touching along X=0!)
        _loft_tube(bm_tree, [
            ((s * 0.016, 0.0, z0 + 0.004), 0.013, 0.014),
            ((s * 0.009, 0.0, z0 + 0.022), 0.009, 0.012),
            ((s * 0.008, 0.0, z0 + 0.062), 0.0085, 0.011),
            ((s * 0.010, 0.0, z0 + 0.092), 0.011, 0.012),
        ], segs=12, smooth_spline=True)
        for rx, ry in [(0.032, -0.014), (0.030, 0.016), (0.018, -0.024), (0.018, 0.024)]:
            _loft_tube(bm_tree, [
                ((s * rx, ry, z0 + 0.003), 0.005, 0.0045),
                ((s * (rx * 0.50), ry * 0.5, z0 + 0.016), 0.006, 0.0055),
                ((s * 0.009, ry * 0.15, z0 + 0.044), 0.0065, 0.006),
            ], segs=8, smooth_spline=True)

        # Interwoven silver boughs wrapping snugly around the unified split pear canopy (including center seam ribs!)
        canopy_boughs = [
            [(0.009, -0.008, 0.088), (0.046, -0.028, 0.102), (0.066, -0.016, 0.140), (0.050, -0.022, 0.180), (0.010, -0.016, 0.210)],
            [(0.009,  0.008, 0.088), (0.046,  0.028, 0.104), (0.064,  0.018, 0.144), (0.046,  0.022, 0.184), (0.010,  0.016, 0.210)],
            [(0.008, -0.008, 0.092), (0.016, -0.046, 0.126), (0.024, -0.046, 0.164), (0.014, -0.030, 0.198), (0.005, -0.010, 0.212)],
            [(0.008,  0.008, 0.092), (0.016,  0.046, 0.126), (0.024,  0.046, 0.164), (0.014,  0.030, 0.198), (0.005,  0.010, 0.212)],
            [(0.008,  0.000, 0.094), (0.060,  0.000, 0.126), (0.068,  0.000, 0.160), (0.044,  0.000, 0.196), (0.006,  0.000, 0.214)],
            [(0.005, -0.010, 0.092), (0.005, -0.044, 0.132), (0.005, -0.042, 0.174), (0.005, -0.018, 0.210)],
        ]
        for path in canopy_boughs:
            pts_r = [((s * px, py, z0 + pz), 0.0055 - 0.0004 * idx, 0.0050 - 0.0004 * idx) for idx, (px, py, pz) in enumerate(path)]
            _loft_tube(bm_tree, pts_r, segs=8, smooth_spline=True)

        clusters = [
            (0.038, -0.042, 0.168), (0.054, -0.028, 0.136), (0.018, -0.048, 0.148),
            (0.022, -0.036, 0.190), (0.056, -0.012, 0.164), (0.036,  0.042, 0.162),
            (0.052,  0.026, 0.134), (0.020,  0.038, 0.188),
        ]
        for cx_g, cy_g, cz_g in clusters:
            for row, cnt in [(0, 3), (1, 2), (2, 1)]:
                for k in range(cnt):
                    ox = (k - (cnt - 1) * 0.5) * 0.0042
                    _add_ellipsoid(bm_gold, (s * (cx_g + ox), cy_g - 0.003 * (1 if cy_g < 0 else -1), z0 + cz_g - row * 0.0038),
                                   (0.0026, 0.0026, 0.0026), u_seg=6, v_seg=5)
            _add_ellipsoid(bm_turq, (s * (cx_g - 0.006), cy_g - 0.004 * (1 if cy_g < 0 else -1), z0 + cz_g + 0.005),
                           (0.0034, 0.0028, 0.0038), u_seg=8, v_seg=6)
            objs.append(make_vine_leaf(f"G150Leaf_{side}_{cx_g:.2f}_{cz_g:.2f}", scale=0.013,
                                       center=(s * cx_g, cy_g - 0.004 * (1 if cy_g < 0 else -1), z0 + cz_g + 0.009),
                                       rot_euler=(0.15, s * 0.3, 0.0 if cy_g < 0 else math.pi), mat=mats["silver"]))

    objs.append(new_mesh_obj("G150SilverTree", bm_tree, mat=mats["silver"], smooth=True))
    objs.append(new_mesh_obj("G150GoldGrapes", bm_gold, mat=mats["gold"], smooth=True))
    objs.append(new_mesh_obj("G150Turquoise", bm_turq, mat=mats["enamel_turquoise"], smooth=True))

    objs.append(make_dove("G150LowDove", 0.017, (-0.018, -0.014, z0 + 0.044), mats["gold_polished"], flip_x=False))
    objs.append(make_dove("G150TopDove", 0.018, (-0.036, -0.012, z0 + 0.210), mats["gold_polished"], flip_x=False))
    return objs


# =====================================================================
# 12. G160 — SMALL TEXTURED CANDLESTICKS (Ornate arabesque silver deck!)
# =====================================================================
def build_g160_textured(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "G160Base", w=0.195, d=0.095, h=0.030, mats=mats,
        stone_key="black_granite", feet=False, stepped=False, sig_text="Frank Meisler"
    )
    objs.extend(objs_p)

    fil_deck = make_filigree_metal_material("FM_G160Deck", base_rgb=(204, 198, 186), dark_rgb=(36, 30, 22), pattern="arabesque")
    objs.append(make_beveled_box("G160SilverPlinth", (0.164, 0.068, 0.014), (0, 0, z0 + 0.007),
                                 bevel=0.0022, mat=mats["silver"], uv_scale=6.0))
    objs.append(make_beveled_box("G160FiligreeDeck", (0.150, 0.056, 0.0045), (0, 0, z0 + 0.015),
                                 bevel=0.0008, mat=fil_deck, uv_scale=12.0))

    for side in (-1, 1):
        cx = side * 0.041
        bowl_prof = [
            (0.020, 0.0), (0.023, 0.004), (0.028, 0.018), (0.029, 0.022),
            (0.025, 0.022), (0.0205, 0.005), (0.0, 0.005)
        ]
        objs.append(make_lathe(f"G160GoldBowl_{side}", bowl_prof, segments=36,
                               center=(cx, 0, z0 + 0.016), mat=mats["gold_polished"], smooth=True))
    return objs


# =====================================================================
# 13. H170 — JERUSALEM SPHERE MENORAH (Fixed n_arches!)
# =====================================================================
def build_h170_sphere_menorah(mats):
    objs = []
    objs_p, z0 = make_plinth_with_feet(
        "H170Base", w=0.118, d=0.092, h=0.032, mats=mats,
        stone_key="black_granite", feet=False, stepped=True
    )
    objs.extend(objs_p)

    star_cz = z0 + 0.132
    star_r = 0.118
    objs.append(make_lathe(
        "H170Stem",
        [(0.020, 0.0), (0.016, 0.008), (0.007, 0.022), (0.006, 0.218), (0.010, 0.226)],
        segments=20, center=(0, 0, z0), mat=mats["silver"], smooth=True
    ))
    objs.append(make_star_of_david(
        "H170Star", radius=star_r, thickness=0.018, center=(0.0, 0.0, star_cz),
        mat=mats["silver"], ring=False, inner_ratio=0.72
    ))

    bar_z = star_cz + star_r * 0.90 * 0.50
    bar_half = star_r * 0.90 * math.cos(math.pi / 6.0) + 0.018
    objs.append(make_beveled_box(
        "H170CandleBar", (bar_half * 2.0, 0.022, 0.009), (0, 0, bar_z + 0.006),
        bevel=0.0014, mat=mats["silver_satin"]
    ))
    he_mat = make_hebrew_banner_material("FM_H170Heb", "כי מציון תצא תורה", bg_rgb=(210, 168, 66), ink_rgb=(32, 18, 8), font_size=64)
    for side in (-1, 1):
        objs.append(make_textured_quad(f"H170Heb_{side}", 0.064, 0.009,
                                       center=(side * 0.056, -0.012, bar_z + 0.005),
                                       mat=he_mat, thickness=0.0018))

    for side in (-1, 1):
        for k in range(4):
            cx = side * (0.036 + k * 0.0215)
            objs.append(make_candle_cup(f"H170Cup_{side}_{k}", 0.0085, 0.012, (cx, 0, bar_z + 0.010), mats["gold_polished"]))

    apex_z = star_cz + star_r * 0.90 + 0.002
    objs.append(make_candle_cup("H170Shamash", 0.0105, 0.014, (0, 0, apex_z), mats["gold_polished"]))
    objs.append(make_dove("H170ApexDove", 0.032, (0.0, 0.0, apex_z + 0.026), mats["gold"], flip_x=False))

    join_objects(objs, name="H170_StaticStand")

    r_sph = 0.036
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=20, v_segments=14, radius=r_sph * 0.85)
    # Sculpted filigree silver lower hemisphere bowl so bottom of sphere looks ornate cast silver (not bare black!)
    lower_bowl = make_lathe(
        "H170SphLower",
        [(0.004, -r_sph * 0.94), (r_sph * 0.48, -r_sph * 0.82), (r_sph * 0.82, -r_sph * 0.52),
         (r_sph * 0.98, -r_sph * 0.16), (r_sph * 1.00, 0.0)],
        segments=28, center=(0, 0, 0),
        mat=make_filigree_metal_material("FM_H170SphLow", base_rgb=(196, 192, 186), dark_rgb=(36, 32, 28), pattern="arabesque"),
        smooth=True
    )
    for ring_z, n_b, sc in [(-0.010, 10, 0.92), (0.006, 10, 1.0), (0.020, 6, 0.78)]:
        rr = math.sqrt(max(r_sph * r_sph - ring_z * ring_z, 0.0001)) * 0.88
        for i in range(n_b):
            ang = (i / n_b) * math.tau + (0.3 if ring_z > 0 else 0.0)
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, ring_z))
            rot_m = Matrix.Rotation(ang, 4, "Z")
            m_off = Matrix.Translation(pos) @ rot_m
            make_arch_building_bm(bm_s, bm_d, bm_g, width=0.014 * sc, height=0.018 * sc, depth=0.010 * sc,
                                  mat_offset_matrix=m_off, n_arches=2, roof_style="dome" if (i % 2 == 0) else "flat")
    sph_objs = [
        lower_bowl,
        new_mesh_obj("H170SphS", bm_s, mat=mats["silver"], smooth=False),
        new_mesh_obj("H170SphD", bm_d, mat=mats["cavity_dark"], smooth=True),
        new_mesh_obj("H170SphG", bm_g, mat=mats["gold"], smooth=True),
        make_lathe("H170SphBand", [(r_sph * 1.02, -0.002), (r_sph * 1.06, 0.0), (r_sph * 1.02, 0.002)],
                   segments=28, center=(0, 0, 0), mat=mats["gold_antique"]),
    ]
    globe = join_objects(sph_objs, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, star_cz))
    return [globe]


SPECS = {
    "B035": {"dims": {"height": 54.0, "width": 60.0, "length": 14.0}, "fn": lambda m: build_lions_menorah(m, False, None)},
    "B040": {"dims": {"height": 36.0, "width": 44.0, "length": 18.0}, "fn": lambda m: build_lions_menorah(m, True, "חג - האורים")},
    "G010": {"dims": {"height": 20.0, "width": 30.0, "length": 12.0}, "fn": build_g010_lions_candlesticks},
    "G070": {"dims": {"height": 20.0, "width": 22.0, "length": 12.0}, "fn": build_g070_shabat},
    "G080": {"dims": {"height": 11.0, "width": 24.0, "length": 5.5},  "fn": build_g080_insert},
    "G090": {"dims": {"height": 17.0, "width": 19.5, "length": 12.5}, "fn": build_g090_grape},
    "G1":   {"dims": {"height": 5.0,  "width": 6.5,  "length": 3.5},  "fn": build_g1_glass_inserts},
    "G110": {"dims": {"height": 21.0, "width": 16.0, "length": 11.0}, "fn": build_g110_flower},
    "G120": {"dims": {"height": 12.0, "width": 28.0, "length": 6.0},  "fn": build_g120_lions_insert},
    "G140": {"dims": {"height": 20.0, "width": 19.5, "length": 12.5}, "fn": build_g140_jerusalem},
    "G150": {"dims": {"height": 24.0, "width": 14.0, "length": 10.0}, "fn": build_g150_tree_of_life},
    "G160": {"dims": {"height": 7.8,  "width": 19.5, "length": 9.5},  "fn": build_g160_textured, "alt_az": 38.0, "alt_el": 28.0},
    "H170": {"dims": {"height": 28.0, "width": 25.5, "length": 17.0}, "fn": build_h170_sphere_menorah, "revolve": "RevolveGlobe"},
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
    revolve_name = spec.get("revolve")
    objs = spec["fn"](mats)
    if not revolve_name:
        join_objects(objs, name=f"Candlestick_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=spec.get("alt_az", 34.0), alt_elev_deg=spec.get("alt_el", 16.0),
        samples=28, res=448, dist_mult=2.40
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True, revolve_obj_name=revolve_name
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
