"""
Shared high-craft organic & architectural sculpting utilities for Frank Meisler 3D Gallery.
Provides Catmull-Rom smooth lofted tubes, filigree cast metal materials, museum stone plinths,
sculpted doves, vine leaves, lapis cabochons, expressive figurative humanoids, and quadrupeds.
"""

import math
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont

from blender.lib.materials import (
    FONT_SANS_BOLD,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    make_hebrew_banner_material,
    make_signature_plaque_material,
)
from blender.lib.mesh_utils import (
    new_mesh_obj,
    make_beveled_box,
    make_lathe,
    make_dome,
    make_extruded_poly,
    make_textured_quad,
)


def catmull_rom(pts, samples_per_seg=4):
    """Smooth Catmull-Rom interpolation of [(Vector, rx, ry), ...] for organic limbs, drapery & tails."""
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
            rx = max(0.0004, _cr(p0[1], p1[1], p2[1], p3[1]))
            ry = max(0.0004, _cr(p0[2], p1[2], p2[2], p3[2]))
            out.append((pos, rx, ry))
    return out


def loft_tube(bm, pts_radii, segs=12, cap_start=True, cap_end=True, smooth_spline=True):
    """Loft a smooth organic tube along [(pos, rx, ry), ...] directly into bmesh `bm`."""
    pts = [(Vector(p), rx, ry) for (p, rx, ry) in pts_radii]
    if smooth_spline and len(pts) >= 3:
        pts = catmull_rom(pts, samples_per_seg=4)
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
        ref = Vector((0, 1, 0))
        if abs(tang.dot(ref)) > 0.92:
            ref = Vector((1, 0, 0))
        side = tang.cross(ref).normalized()
        up = side.cross(tang).normalized()
        ring = []
        for j in range(segs):
            a = (j / segs) * math.tau
            ring.append(bm.verts.new(p + side * (math.cos(a) * rx) + up * (math.sin(a) * ry)))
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


def add_ellipsoid(bm, center, radii, rot=(0, 0, 0), u_seg=14, v_seg=10):
    res = bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    bmesh.ops.scale(bm, vec=radii, verts=res["verts"])
    if rot != (0, 0, 0):
        bmesh.ops.rotate(bm, matrix=Euler(rot).to_matrix(), verts=res["verts"])
    bmesh.ops.translate(bm, verts=res["verts"], vec=Vector(center))
    return res["verts"]


def make_uv_cylinder(name, radius, height, center=(0, 0, 0), segs=28, mat=None,
                     u_span=2.0, v_span=1.0, u_offset=0.0, rot_euler=(0, 0, 0)):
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
        u0 = u_offset + (i / segs) * u_span
        u1 = u_offset + ((i + 1) / segs) * u_span
        for loop, uvco in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, v_span), (u0, v_span)]):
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


def make_filigree_metal_material(name="FM_Filigree", base_rgb=(198, 194, 186),
                                 dark_rgb=(36, 32, 26), metallic=0.88, roughness=0.30,
                                 pattern="arabesque"):
    """Normal-mapped antique cast metal filigree / lattice / Islamic geometric / stonework."""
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
    elif pattern == "islamic":
        # Rich golden Islamic 8-pointed star geometric lattice (for Gulf / Moorish arches!)
        step = 64
        for y in range(0, h + step, step):
            for x in range(0, w + step, step):
                r = 24
                pts1 = [(x + math.cos(i * math.pi / 2) * r, y + math.sin(i * math.pi / 2) * r) for i in range(4)]
                pts2 = [(x + math.cos(i * math.pi / 2 + math.pi / 4) * r, y + math.sin(i * math.pi / 2 + math.pi / 4) * r) for i in range(4)]
                d.polygon(pts1, outline=base_rgb, width=4)
                d.polygon(pts2, outline=base_rgb, width=4)
                d.ellipse([x - 8, y - 8, x + 8, y + 8], outline=base_rgb, width=3)
    elif pattern == "stone":
        img = Image.new("RGB", (w, h), (118, 108, 92))
        d = ImageDraw.Draw(img)
        for row in range(16):
            y0 = row * 24
            off = (row % 2) * 18
            for col in range(-1, 12):
                x0 = col * 36 + off
                sh = 184 + ((row * 7 + col * 13) % 28)
                d.rectangle([x0 + 2, y0 + 2, x0 + 34, y0 + 22], fill=(sh, sh - 4, sh - 10),
                            outline=(98, 86, 68), width=2)
    else:
        step = 48
        for y in range(0, h + step, step):
            for x in range(0, w + step, step):
                d.ellipse([x - 20, y - 20, x + 20, y + 20], outline=base_rgb, width=4)
                d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=base_rgb, width=3)
                d.arc([x, y, x + step, y + step], 0, 270, fill=base_rgb, width=4)
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=2.0)
    return _make_bsdf_mat(name, metallic=metallic, roughness=roughness,
                          color_img=c_img, normal_img=n_img, normal_strength=0.60)


def make_plinth(name, w, d, h, mats, stone_key="black_granite",
                feet=False, stepped=False, hebrew_text=None, sig_text="Frank Meisler",
                plaque_dark_flush=True, oval=False):
    """Build museum stone plinth (rectangular, stepped, or oval) with optional brass feet & signature."""
    objs = []
    foot_h = 0.008 if feet else 0.0
    if feet:
        for sx in (-1, 1):
            for sy in (-1, 1):
                objs.append(make_lathe(
                    f"{name}_Ft_{sx}_{sy}",
                    [(0.0045, 0.0), (0.0075, 0.0025), (0.0075, 0.0055), (0.0048, foot_h)],
                    segments=16, center=(sx * (w * 0.40), sy * (d * 0.35), 0.0), mat=mats["gold_antique"]
                ))
    stone = mats[stone_key]
    if oval:
        prof = [(w * 0.5, 0.0), (w * 0.5, h * 0.55), (w * 0.45, h * 0.62), (w * 0.45, h), (0.0, h)]
        obj = make_lathe(f"{name}_Oval", prof, segments=36, center=(0, 0, foot_h), mat=stone, smooth=True)
        obj.scale = Vector((1.0, d / max(w, 1e-4), 1.0))
        objs.append(obj)
    elif stepped:
        h1, h2 = h * 0.60, h * 0.40
        objs.append(make_beveled_box(f"{name}_Low", (w, d, h1), (0, 0, foot_h + h1 * 0.5),
                                     bevel=0.0018, mat=stone, uv_scale=3.0))
        objs.append(make_beveled_box(f"{name}_Top", (w * 0.90, d * 0.86, h2),
                                     (0, 0, foot_h + h1 + h2 * 0.5), bevel=0.0014, mat=stone, uv_scale=3.0))
    else:
        objs.append(make_beveled_box(f"{name}_Slab", (w, d, h), (0, 0, foot_h + h * 0.5),
                                     bevel=0.0016, mat=stone, uv_scale=3.0))

    top_z = foot_h + h
    plaque_z = foot_h + (h * 0.30 if stepped else h * 0.50)
    if hebrew_text:
        is_dark = (stone_key == "black_granite")
        he_mat = make_hebrew_banner_material(
            f"FM_{name}_Heb", hebrew_text,
            bg_rgb=(10, 10, 11) if is_dark else (196, 154, 62),
            ink_rgb=(242, 204, 96) if is_dark else (28, 16, 6),
            font_size=96 if len(hebrew_text) <= 12 else 68,
            border=(not plaque_dark_flush)
        )
        pw = min(w * 0.56, 0.14)
        ph = min(h * (0.52 if stepped else 0.66), 0.020)
        objs.append(make_textured_quad(f"{name}_HebPlaque", pw, ph,
                                       center=(0.0, -d * 0.5 - 0.0008, plaque_z),
                                       mat=he_mat, thickness=0.0014))
    elif sig_text and not oval:
        sig_mat = make_signature_plaque_material(f"FM_{name}_Sig", text=sig_text, bg_mode="dark")
        pw = min(w * 0.48, 0.088)
        ph = min(h * (0.50 if stepped else 0.64), 0.018)
        objs.append(make_textured_quad(f"{name}_SigPlaque", pw, ph,
                                       center=(0.0, -d * 0.5 - 0.0008, plaque_z),
                                       mat=sig_mat, thickness=0.0012))
    return objs, top_z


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


def make_dove(name, scale, center, mat, flip_x=False, raised_wings=True):
    bm = bmesh.new()
    s = scale
    fx = -1.0 if flip_x else 1.0
    add_ellipsoid(bm, (0.0, 0.0, 0.0), (s * 0.44, s * 0.22, s * 0.26), (0, fx * 0.15, 0))
    add_ellipsoid(bm, (-fx * s * 0.28, 0.0, s * 0.24), (s * 0.17, s * 0.15, s * 0.18))
    add_ellipsoid(bm, (-fx * s * 0.44, 0.0, s * 0.26), (s * 0.11, s * 0.055, s * 0.045))
    add_ellipsoid(bm, (fx * s * 0.46, 0.0, -s * 0.08), (s * 0.30, s * 0.14, s * 0.10), (0, -fx * 0.30, 0))
    if raised_wings:
        for wy in (-1, 1):
            add_ellipsoid(bm, (fx * s * 0.16, wy * s * 0.15, s * 0.32),
                          (s * 0.34, s * 0.075, s * 0.26), (wy * 0.30, -fx * 0.55, 0))
    else:
        for wy in (-1, 1):
            add_ellipsoid(bm, (fx * s * 0.08, wy * s * 0.16, s * 0.08),
                          (s * 0.34, s * 0.08, s * 0.18), (0, -fx * 0.18, 0))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_sculpted_figure(name, height, base_center, mats,
                         coat_mat_key="silver", accent_mat_key="gold", face_mat_key="silver_satin",
                         hat_style="fedora", beard=False, robe=False, pose="standing",
                         left_arm_pts=None, right_arm_pts=None, rot_z=0.0):
    """
    Expressive sculpted Frank Meisler cast-metal human figure (Rabbi, Klezmer, Bride/Groom, Executive, etc.).
    Uses smooth Catmull-Rom lofted limbs, tailored coat/robe silhouette, sculpted head/nose/hat/beard.
    """
    H = height
    bm_coat = bmesh.new()
    bm_acc = bmesh.new()
    bm_face = bmesh.new()

    # Shoes & Legs
    leg_top = H * (0.42 if pose != "seated" else 0.32)
    if pose == "seated":
        for sx in (-1, 1):
            loft_tube(bm_coat, [
                ((sx * H * 0.075, 0.0, H * 0.36), H * 0.050, H * 0.050),
                ((sx * H * 0.085, -H * 0.14, H * 0.34), H * 0.044, H * 0.044),
                ((sx * H * 0.085, -H * 0.15, H * 0.05), H * 0.036, H * 0.036),
            ], segs=12)
            add_ellipsoid(bm_acc, (sx * H * 0.085, -H * 0.19, H * 0.025), (H * 0.038, H * 0.068, H * 0.026))
    elif robe:
        # Flowing pleated robe / caftan / wedding gown down to feet!
        loft_tube(bm_coat, [
            ((0, 0, H * 0.02), H * 0.17, H * 0.13),
            ((0, 0, H * 0.24), H * 0.14, H * 0.11),
            ((0, 0, H * 0.46), H * 0.115, H * 0.095),
            ((0, 0, H * 0.64), H * 0.145, H * 0.105),
            ((0, 0, H * 0.74), H * 0.115, H * 0.085),
        ], segs=18)
        for sx in (-1, 1):
            add_ellipsoid(bm_acc, (sx * H * 0.065, -H * 0.05, H * 0.018), (H * 0.034, H * 0.058, H * 0.020))
    else:
        stride = H * 0.045 if pose == "dancing" else 0.0
        for sx in (-1, 1):
            loft_tube(bm_coat, [
                ((sx * H * 0.068, -sx * stride * 0.4, H * 0.03), H * 0.036, H * 0.038),
                ((sx * H * 0.072, -sx * stride * 0.2, H * 0.24), H * 0.044, H * 0.046),
                ((sx * H * 0.065, 0.0, H * 0.44), H * 0.055, H * 0.055),
            ], segs=12)
            add_ellipsoid(bm_acc, (sx * H * 0.070, -H * 0.035 - sx * stride * 0.4, H * 0.020), (H * 0.036, H * 0.065, H * 0.022))

    # Tailored coat / jacket torso + lapels / vest / tallit accent
    if not robe:
        loft_tube(bm_coat, [
            ((0, 0, H * 0.36), H * 0.132, H * 0.098),
            ((0, 0, H * 0.50), H * 0.115, H * 0.088),
            ((0, 0, H * 0.66), H * 0.148, H * 0.102),
            ((0, 0, H * 0.75), H * 0.118, H * 0.082),
        ], segs=16)
        # Golden vest / tie / collar lapel trim on front chest
        add_ellipsoid(bm_acc, (0, -H * 0.078, H * 0.62), (H * 0.052, H * 0.036, H * 0.105))

    # Neck & Expressive Sculpted Head (cranium, nose bridge, brow, ears)
    loft_tube(bm_face, [((0, 0, H * 0.74), H * 0.044, H * 0.044), ((0, 0, H * 0.80), H * 0.042, H * 0.042)], segs=12)
    head_z = H * 0.855
    add_ellipsoid(bm_face, (0, -H * 0.008, head_z), (H * 0.074, H * 0.082, H * 0.092))
    add_ellipsoid(bm_face, (0, -H * 0.088, head_z - H * 0.004), (H * 0.018, H * 0.032, H * 0.024))  # prominent sculpted nose
    for ex in (-1, 1):
        add_ellipsoid(bm_face, (ex * H * 0.072, 0.0, head_z), (H * 0.016, H * 0.022, H * 0.028))
        add_ellipsoid(bm_acc, (ex * H * 0.028, -H * 0.078, head_z + H * 0.024), (H * 0.020, H * 0.010, H * 0.008))  # brow ridge

    if beard:
        # Flowing sculpted Frank Meisler patriarch/rabbi beard & mustache
        loft_tube(bm_acc, [
            ((0, -H * 0.068, head_z - H * 0.035), H * 0.064, H * 0.042),
            ((0, -H * 0.082, head_z - H * 0.095), H * 0.056, H * 0.038),
            ((0, -H * 0.078, head_z - H * 0.145), H * 0.032, H * 0.022),
        ], segs=12)

    # Headwear (fedora, shtreimel, kippah, crown, cap, bob_hair, veil)
    if hat_style == "fedora":
        add_ellipsoid(bm_acc, (0, -H * 0.008, head_z + H * 0.068), (H * 0.125, H * 0.132, H * 0.016))
        add_ellipsoid(bm_acc, (0, -H * 0.005, head_z + H * 0.105), (H * 0.078, H * 0.084, H * 0.052))
    elif hat_style == "shtreimel":
        add_ellipsoid(bm_acc, (0, -H * 0.005, head_z + H * 0.078), (H * 0.118, H * 0.118, H * 0.052))
    elif hat_style == "kippah":
        add_ellipsoid(bm_acc, (0, H * 0.010, head_z + H * 0.074), (H * 0.056, H * 0.056, H * 0.028))
    elif hat_style == "crown":
        add_ellipsoid(bm_acc, (0, -H * 0.004, head_z + H * 0.085), (H * 0.082, H * 0.082, H * 0.048))
    elif hat_style == "cap":
        add_ellipsoid(bm_acc, (0, -H * 0.008, head_z + H * 0.072), (H * 0.086, H * 0.094, H * 0.036))
        add_ellipsoid(bm_acc, (0, -H * 0.082, head_z + H * 0.055), (H * 0.074, H * 0.052, H * 0.014))
    elif hat_style == "hair_bob":
        add_ellipsoid(bm_acc, (0, H * 0.012, head_z + H * 0.025), (H * 0.090, H * 0.092, H * 0.096))

    # Arms (custom pose paths or expressive default)
    if left_arm_pts is None:
        left_arm_pts = [
            ((-H * 0.135, 0.0, H * 0.69), H * 0.042, H * 0.042),
            ((-H * 0.175, -H * 0.04, H * 0.56), H * 0.034, H * 0.034),
            ((-H * 0.125, -H * 0.11, H * 0.48), H * 0.030, H * 0.030),
        ]
    if right_arm_pts is None:
        right_arm_pts = [
            ((H * 0.135, 0.0, H * 0.69), H * 0.042, H * 0.042),
            ((H * 0.175, -H * 0.04, H * 0.56), H * 0.034, H * 0.034),
            ((H * 0.125, -H * 0.11, H * 0.48), H * 0.030, H * 0.030),
        ]
    loft_tube(bm_coat, left_arm_pts, segs=10)
    loft_tube(bm_coat, right_arm_pts, segs=10)
    add_ellipsoid(bm_face, left_arm_pts[-1][0], (H * 0.030, H * 0.030, H * 0.026))
    add_ellipsoid(bm_face, right_arm_pts[-1][0], (H * 0.030, H * 0.030, H * 0.026))

    # Transform to world pose
    mat_t = Matrix.Translation(Vector(base_center)) @ Matrix.Rotation(rot_z, 4, "Z")
    objs = []
    for suffix, bm, mkey in [("_Coat", bm_coat, coat_mat_key), ("_Acc", bm_acc, accent_mat_key), ("_Face", bm_face, face_mat_key)]:
        if len(bm.verts) > 0:
            bmesh.ops.transform(bm, matrix=mat_t, verts=bm.verts)
            objs.append(new_mesh_obj(f"{name}{suffix}", bm, mat=mats[mkey], smooth=True))
        else:
            bm.free()
    return objs
