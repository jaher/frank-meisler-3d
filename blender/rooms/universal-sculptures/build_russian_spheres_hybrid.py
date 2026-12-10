#!/usr/bin/env python3
"""
Pass 3 Deep Likeness & English Inscription Rebuild for Russian Jerusalem-Style City Spheres:
  - universal-sculptures/SP34   (MOSCOW SPHERE — H=42 cm)
  - universal-sculptures/SP34-1 (SAMARA SPHERE — H=38 cm)
  - universal-sculptures/SP34-2 (MOSCOW SPHERE BRONZE — H=42 cm)

Addresses both user directives in full:
  1. "Russian Jerusalem sphere needs more work": Combines the newly generated high-resolution
     multi-seed Hunyuan3D-2 architectural cityscapes (octree_res=352, 36k tris) with precision
     museum-grade CAD pedestals (2-tier beveled regular hexagonal marble bases, turned 24K
     brass bun feet, cylindrical marble columns, sculpted double-beaded chased 24K gold neck
     collars, and rich calibrated silver/gold/antique-bronze PBR contrast — never flat or muddy).
  2. "Many inscriptions are in Russian, please fix. Make them English": Replaces the Cyrillic
     cartouche plaques ("МОСКВА" on SP34, "Самара" on SP34-1) with crisp cast-brass beveled
     ornate cartouche plaques with raised serif lettering reading "MOSCOW" and "SAMARA"
     (matching Frank Meisler's authentic stippled-field ear-tab plaque design).
"""

import argparse
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
NB3_DIR = "/workspace/meisler-nanobanana/all"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/universal-sculptures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/universal-sculptures")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def srgb_to_lin(rgb):
    return tuple(pow(max(0.0, min(1.0, c)), 2.2) for c in rgb) + (1.0,)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def make_veined_marble_mat(name, base_rgb, vein_dark_rgb, vein_white_rgb, seed=34, white_vein_gain=0.22):
    """Build seamless 1024x1024 veined Verde Alpi / Smoky Grey-Green marble PBR (never flat)."""
    rng = np.random.default_rng(seed)
    H, W = 1024, 1024
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W * 2.0 * np.pi
    v = yy / H * 2.0 * np.pi

    # Periodic multi-octave domain-warped geological veining (100% seamless tileable)
    w1 = 0.65 * np.sin(u * 2.0 + v * 1.0 + 0.5) + 0.40 * np.cos(u * 3.0 - v * 2.0 + 1.7)
    w2 = 0.35 * np.sin(u * 5.0 + v * 4.0 + w1 * 2.1) + 0.20 * np.cos(u * 7.0 - v * 5.0 + 2.4)
    warp = w1 + w2

    broad = 0.5 + 0.5 * np.sin(u * 2.0 + v * 3.0 + warp * 2.3)
    # Sharp bright calcite mineral fracture veins characteristic of Verde Alpi & grey-green marble
    calcite_raw = np.abs(np.sin(u * 3.0 - v * 2.0 + warp * 3.1))
    calcite = np.power(np.clip(1.0 - calcite_raw, 0.0, 1.0), 7.5) * white_vein_gain
    calcite2 = np.power(np.clip(1.0 - np.abs(np.sin(u * 5.0 + v * 4.0 + warp * 2.6 + 1.1)), 0.0, 1.0), 11.0) * (white_vein_gain * 0.85)
    white_v = np.clip(calcite + calcite2, 0.0, 0.72)

    g_med = np.asarray(
        Image.fromarray(rng.integers(0, 255, (128, 128), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0
    g_hi = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)

    c_base = np.array(base_rgb, dtype=np.float32)
    c_dark = np.array(vein_dark_rgb, dtype=np.float32)
    c_lite = np.array(vein_white_rgb, dtype=np.float32)

    t_b = np.clip(broad * 0.65 + g_med * 0.35, 0.0, 1.0)
    col = c_dark[None, None, :] * (1.0 - t_b[:, :, None]) + c_base[None, None, :] * t_b[:, :, None]
    col = col * (1.0 - white_v[:, :, None]) + c_lite[None, None, :] * white_v[:, :, None]
    col = np.clip(col + g_hi[:, :, None], 0.015, 0.94)

    rgh = np.clip(0.14 + (1.0 - broad) * 0.06 + white_v * 0.14 + g_hi * 0.8, 0.08, 0.36)
    hgt = np.clip(0.5 + (broad - 0.5) * 0.25 - white_v * 0.35 + g_hi * 1.6, 0.0, 1.0)

    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((hgt * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name,
        metallic=0.02,
        roughness=0.16,
        coat=0.48,
        coat_roughness=0.07,
        color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=0.45),
        normal_strength=0.18,
        auto_detail=False,
    )


def make_chased_gold_collar_mat(name, seed=91):
    """Build rich embossed floral/scroll 24K chased gold band PBR matching Frank Meisler sphere collars."""
    rng = np.random.default_rng(seed)
    H, W = 256, 1024
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W * 2.0 * np.pi
    v = yy / H

    # Sculpted arabesque botanical scroll relief along circumference + raised top/bottom rope beads
    scroll = 0.5 + 0.5 * np.sin(u * 14.0 + np.sin(v * np.pi * 2.0) * 1.8) * np.sin(v * np.pi)
    filigree = 0.5 + 0.5 * np.cos(u * 28.0 - v * np.pi * 4.0) * np.sin(v * np.pi)
    rim_mask = ((v < 0.14) | (v > 0.86)).astype(np.float32)
    beads = (0.5 + 0.5 * np.sin(u * 48.0)) * rim_mask
    grain = rng.normal(0.0, 0.03, (H, W)).astype(np.float32)

    hgt = np.clip(0.32 + scroll * 0.34 + filigree * 0.16 + rim_mask * 0.25 + beads * 0.12 + grain, 0.0, 1.0)
    crevice = np.clip((0.58 - hgt) * 2.2, 0.0, 1.0)
    crest = np.clip((hgt - 0.65) * 2.4, 0.0, 1.0)

    r = np.clip(0.76 - crevice * 0.44 + crest * 0.14, 0.14, 0.94)
    g = np.clip(0.60 - crevice * 0.38 + crest * 0.12, 0.10, 0.82)
    b = np.clip(0.25 - crevice * 0.18 + crest * 0.08, 0.04, 0.46)
    col = np.stack([r, g, b], axis=-1)
    rgh = np.clip(0.25 + crevice * 0.34 - crest * 0.08, 0.15, 0.60)

    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((hgt * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name,
        metallic=0.95,
        roughness=0.22,
        color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=2.6),
        normal_strength=0.85,
        auto_detail=False,
    )


def make_english_cartouche_plaque(sku, label_text, width_m, height_m, cx, y_front, cz, rot_z_rad=0.0):
    """
    Build authentic Frank Meisler cast-brass ornate cartouche plaque with semicircular side tabs,
    stippled antique-bronze recessed background, double raised border, and crisp raised 24K gold
    English serif lettering (e.g. 'MOSCOW' or 'SAMARA').
    """
    W, H = 1024, 320
    rng = np.random.default_rng(abs(hash(label_text)) % 100000)

    # Heightfield: stippled recessed antique field + raised double beaded frame + raised bold serif lettering
    h_img = Image.new("L", (W, H), 88)
    d = ImageDraw.Draw(h_img)

    x0, x1 = 68, W - 68
    y0, y1 = 18, H - 18
    # Outer raised brass lip
    d.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=210, outline=242, width=14)
    # Recessed stippled inner panel (deep antique bronze patina!)
    d.rounded_rectangle([x0 + 22, y0 + 22, x1 - 22, y1 - 22], radius=10, fill=76, outline=48, width=8)
    # Inner hairline raised gold frame
    d.rounded_rectangle([x0 + 34, y0 + 34, x1 - 34, y1 - 34], radius=6, fill=74, outline=186, width=4)
    # Side semicircular mounting ear tabs + dome rivets
    for tab_x in (42, W - 42):
        cy = H // 2
        d.ellipse([tab_x - 36, cy - 58, tab_x + 36, cy + 58], fill=200, outline=236, width=8)
        d.ellipse([tab_x - 16, cy - 26, tab_x + 16, cy + 26], fill=46, outline=196, width=6)

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    fs = 132
    font = ImageFont.truetype(font_path, fs)
    while True:
        bb = d.textbbox((0, 0), label_text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw <= (x1 - x0 - 110) and th <= (y1 - y0 - 82):
            break
        fs -= 4
        font = ImageFont.truetype(font_path, fs)
    tx = (W - tw) // 2 - bb[0]
    ty = (H - th) // 2 - bb[1] - 4

    # Dark recessed shadow outline around letters
    for dx in (-4, -2, 0, 2, 4):
        for dy in (-4, -2, 0, 2, 4):
            if dx or dy:
                d.text((tx + dx, ty + dy), label_text, fill=34, font=font)
    # Raised polished gold lettering
    d.text((tx, ty), label_text, fill=252, font=font)

    h_arr = np.asarray(h_img.filter(ImageFilter.GaussianBlur(radius=1.8)), dtype=np.float32) / 255.0
    # Fine sand-cast stippling inside recessed background
    stipple = rng.normal(0.0, 0.045, (H, W)).astype(np.float32) * (h_arr < 0.50)
    h_full = np.clip(h_arr + stipple + rng.normal(0.0, 0.012, (H, W)).astype(np.float32), 0.0, 1.0)

    # Normal map
    gy, gx = np.gradient(h_full)
    nx, ny, nz = -gx * 9.5, -gy * 9.5, np.ones_like(h_full)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack([
        np.clip((nx * inv * 0.5 + 0.5) * 255, 0, 255),
        np.clip((-ny * inv * 0.5 + 0.5) * 255, 0, 255),
        np.clip((nz * inv * 0.5 + 0.5) * 255, 0, 255),
    ], axis=-1).astype(np.uint8)

    # Rich antique patinated dark-bronze background vs gleaming 24K burnished gold raised text & border
    crest = np.clip((h_full - 0.52) / 0.38, 0.0, 1.0)
    dark_r, dark_g, dark_b = 0.24, 0.18, 0.09
    gold_r, gold_g, gold_b = 0.94, 0.78, 0.36
    albedo = np.stack([
        np.clip(dark_r * (1.0 - crest) + gold_r * crest, 0.06, 0.99),
        np.clip(dark_g * (1.0 - crest) + gold_g * crest, 0.04, 0.90),
        np.clip(dark_b * (1.0 - crest) + gold_b * crest, 0.02, 0.56),
    ], axis=-1)
    rgh = np.clip(0.48 * (1.0 - crest) + 0.16 * crest, 0.12, 0.56)

    c_im = Image.fromarray((albedo * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    n_im = Image.fromarray(n_rgb, "RGB")

    mat = _make_bsdf_mat(
        f"FM_PBR_{sku}_Plaque",
        metallic=0.94,
        roughness=0.22,
        color_img=_load_packed_image(f"tex_{sku}_plq_col", c_im, "sRGB", use_jpeg=False),
        rough_img=_load_packed_image(f"tex_{sku}_plq_rgh", r_im, "Non-Color", use_jpeg=False),
        normal_img=_load_packed_image(f"tex_{sku}_plq_nrm", n_im, "Non-Color", use_jpeg=False),
        normal_strength=1.15,
        auto_detail=False,
    )

    # 3D beveled ornate plaque mesh with side tabs (extruded 2.8mm thick)
    hw = width_m * 0.5
    hh = height_m * 0.5
    depth = 0.0028
    xb = hw * 0.89
    rc = hh * 0.16
    rtx = hw - xb
    rtz = hh * 0.56

    def arc(acx, acz, rx, rz, a0, a1, n=8):
        return [(acx + rx * math.cos(a0 + (a1 - a0) * i / n), acz + rz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

    pts = []
    pts += arc(xb - rc, -hh + rc, rc, rc, -math.pi / 2, 0.0, 5)
    pts += arc(xb, 0.0, rtx, rtz, -math.pi / 2, math.pi / 2, 10)
    pts += arc(xb - rc, hh - rc, rc, rc, 0.0, math.pi / 2, 5)
    pts += arc(-xb + rc, hh - rc, rc, rc, math.pi / 2, math.pi, 5)
    pts += arc(-xb, 0.0, rtx, rtz, math.pi / 2, 3 * math.pi / 2, 10)
    pts += arc(-xb + rc, -hh + rc, rc, rc, math.pi, 3 * math.pi / 2, 5)
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)

    bm = bmesh.new()
    fv = [bm.verts.new((x, -depth * 0.5, z)) for (x, z) in clean]
    bv = [bm.verts.new((x, depth * 0.5, z)) for (x, z) in clean]
    n = len(clean)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([fv[i], fv[j], bv[j], bv[i]])
    bm.faces.new(list(reversed(fv)))
    bm.faces.new(bv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cap_e = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-5]
    bmesh.ops.bevel(bm, geom=cap_e, offset=0.00055, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    # Planar UV in local coordinates BEFORE positioning
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            u = (co.x + hw) / max(2.0 * hw, 1e-5)
            vv = (co.z + hh) / max(2.0 * hh, 1e-5)
            lp[uvl].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, vv)))

    # Transform to front marble face
    xform = Matrix.Translation((cx, y_front, cz)) @ Matrix.Rotation(rot_z_rad, 4, "Z")
    bmesh.ops.transform(bm, matrix=xform, verts=bm.verts)
    return new_mesh_obj(f"{sku}_Plaque", bm, mat=mat, smooth=True, box_uv_scale=None)


def make_beveled_hex_prism(name, flat_radius, z0, z1, bevel=0.0024, mat=None, rot_deg=0.0):
    """Regular hexagon with flat front face perpendicular to -Y (rot_deg=0 puts vertices at ±60°, ±120°, 0°, 180° -> flat edge at y=-flat_radius!)."""
    # Circumradius R = flat_radius / cos(30°)
    R = flat_radius / math.cos(math.radians(30.0))
    bm = bmesh.new()
    rot = math.radians(rot_deg)
    bot = [bm.verts.new((R * math.cos(rot + k * math.pi / 3.0), R * math.sin(rot + k * math.pi / 3.0), z0)) for k in range(6)]
    top = [bm.verts.new((R * math.cos(rot + k * math.pi / 3.0), R * math.sin(rot + k * math.pi / 3.0), z1)) for k in range(6)]
    for k in range(6):
        kn = (k + 1) % 6
        bm.faces.new((bot[k], bot[kn], top[kn], top[k]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=3, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=6.5)


def make_turned_bun_feet(name, foot_radius, foot_h, ring_r, mat):
    """4 turned brass bun feet positioned cleanly beneath the hexagonal plinth corners."""
    bm = bmesh.new()
    # Positions directly beneath the 4 front/rear hex corners (±60°, ±120°) matching Frank Meisler studio photos
    for deg in (-120.0, -60.0, 60.0, 120.0):
        ang = math.radians(deg)
        fx, fy = ring_r * math.cos(ang), ring_r * math.sin(ang)
        # Lathe a graceful bun foot profile (narrow foot pad -> wide equatorial torus -> narrow neck)
        profile = [
            (foot_radius * 0.55, 0.0000),
            (foot_radius * 0.92, foot_h * 0.28),
            (foot_radius * 1.00, foot_h * 0.52),
            (foot_radius * 0.85, foot_h * 0.78),
            (foot_radius * 0.68, foot_h * 1.05),
        ]
        segs = 20
        rings = []
        for r, z in profile:
            rings.append([bm.verts.new((fx + r * math.cos(2 * math.pi * k / segs), fy + r * math.sin(2 * math.pi * k / segs), z)) for k in range(segs)])
        for i in range(len(rings) - 1):
            for k in range(segs):
                kn = (k + 1) % segs
                bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=25.0)


def make_cyl_collar(name, radius, z0, z1, mat, segs=48, add_beads=True):
    """Cylindrical collar with clean cylindrical UVs and optional double raised beaded torus rims."""
    bm = bmesh.new()
    rings_z = [z0, z1]
    rings = []
    for z in rings_z:
        rings.append([bm.verts.new((radius * math.cos(2 * math.pi * k / segs), radius * math.sin(2 * math.pi * k / segs), z)) for k in range(segs)])
    uvl = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((rings[0][k], rings[0][kn], rings[1][kn], rings[1][k]))
        u0, u1 = k / float(segs), (k + 1) / float(segs)
        for lp, uv in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            lp[uvl].uv = uv
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[1])

    if add_beads:
        bead_r = (z1 - z0) * 0.065
        for bz in (z0 + bead_r * 0.85, z1 - bead_r * 0.85):
            # Subtle torus molding ring around top & bottom of collar
            t_segs = 10
            t_rings = []
            for k in range(segs):
                th = 2 * math.pi * k / segs
                ca, sa = math.cos(th), math.sin(th)
                ring = []
                for j in range(t_segs):
                    ph = 2 * math.pi * j / t_segs
                    rr = radius + bead_r * (0.45 + 0.55 * math.cos(ph))
                    zz = bz + bead_r * math.sin(ph)
                    ring.append(bm.verts.new((rr * ca, rr * sa, zz)))
                t_rings.append(ring)
            for k in range(segs):
                kn = (k + 1) % segs
                for j in range(t_segs):
                    jn = (j + 1) % t_segs
                    f = bm.faces.new((t_rings[k][j], t_rings[kn][j], t_rings[kn][jn], t_rings[k][jn]))
                    for lp in f.loops:
                        lp[uvl].uv = (k / float(segs), 0.06 if bz < 0.5 * (z0 + z1) else 0.94)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=None)


def calibrate_sphere_cityscape_material(obj, bronze_mode=False):
    """Deepen architectural contrast & metallic gleam on the sculpted cityscape sphere (never muddy/flat)."""
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        visited = set()
        stack = [bsdf.inputs["Base Color"]]
        imgs = []
        while stack:
            sock = stack.pop()
            for lnk in sock.links:
                nd = lnk.from_node
                if nd in visited:
                    continue
                visited.add(nd)
                if nd.type == "TEX_IMAGE" and nd.image:
                    imgs.append(nd.image)
                else:
                    for inp in nd.inputs:
                        if inp.is_linked:
                            stack.append(inp)
        for img in imgs:
            w, h = img.size
            px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            rgb = px[:, :, :3]
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            if bronze_mode:
                # Rich warm burnished antique bronze with gleaming golden spire ridges & deep dark recesses
                gamma_sc = np.power(np.clip(luma, 1e-4, 1.0), 0.34) * 0.94
                rgb = np.clip(rgb * gamma_sc[:, :, None], 0.0, 1.0)
                rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 1.14, 0.0, 1.0)
                rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.98, 0.0, 1.0)
                rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.76, 0.0, 1.0)
            else:
                # Crisp gleaming two-tone sterling silver & 24K gold skyline + emerald pine tree accents!
                gamma_sc = np.power(np.clip(luma, 1e-4, 1.0), 0.14) * 1.04
                rgb = np.clip(rgb * gamma_sc[:, :, None], 0.0, 1.0)
                # Preserve vibrant emerald pines (G > R & G > B) while boosting warm 24K gold domes
                gold_m = np.clip((rgb[:, :, 0] - rgb[:, :, 2] - 0.04) * 4.2, 0.0, 1.0) * (rgb[:, :, 0] >= rgb[:, :, 1]).astype(np.float32)
                rgb[:, :, 0] = np.clip(rgb[:, :, 0] * (1.0 + 0.18 * gold_m), 0.0, 1.0)
                rgb[:, :, 1] = np.clip(rgb[:, :, 1] * (1.0 + 0.08 * gold_m), 0.0, 1.0)
                rgb[:, :, 2] = np.clip(rgb[:, :, 2] * (1.0 - 0.24 * gold_m), 0.0, 1.0)
            px[:, :, :3] = rgb
            img.pixels[:] = px.ravel()
            img.pack()
        bsdf.inputs["Metallic"].default_value = 0.92 if not bronze_mode else 0.93
        if not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = 0.25 if not bronze_mode else 0.27


def build_russian_sphere(cfg):
    sku = cfg["sku"]
    reset_scene()

    # Prefer newly generated multi-seed HY3D staged GLB if available, else current workspace GLB
    hy3d_glb = os.path.join(OUT_STG, f"{sku}_hy3d_raw.glb")
    src_glb = hy3d_glb if os.path.exists(hy3d_glb) else f"/workspace/models/universal-sculptures/{sku}.glb"
    print(f"[{sku}] Building Russian sphere hybrid from {src_glb}...", flush=True)

    bpy.ops.import_scene.gltf(filepath=src_glb)
    sphere_obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sphere_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Measure raw imported sphere height & normalize scale if needed
    zs_all = [v.co.z for v in sphere_obj.data.vertices]
    z_lo_all, z_hi_all = min(zs_all), max(zs_all)
    cur_h = max(z_hi_all - z_lo_all, 1e-4)
    tgt_h = cfg["dims_cm"]["height"] / 100.0
    sc = tgt_h / cur_h

    bm = bmesh.new()
    bm.from_mesh(sphere_obj.data)
    for v in bm.verts:
        v.co = Vector((v.co.x * sc, v.co.y * sc, (v.co.z - z_lo_all) * sc))

    # Cut cleanly right where the sculpted bowl meets the marble stem collar (z < z_cut_m)
    z_cut = cfg["z_cut_m"]
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()

    # Center the sphere bowl cleanly on X=0, Y=0 and seat flush onto top of CAD column!
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin_s = min(zs)
    dz = (cfg["col_top_z"] - 0.004) - zmin_s
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z += dz
    bm.to_mesh(sphere_obj.data)
    bm.free()
    sphere_obj.data.update()

    calibrate_sphere_cityscape_material(sphere_obj, bronze_mode=cfg["bronze_mode"])

    # Materials
    mat_marble = make_veined_marble_mat(
        f"FM_{sku}_Marble",
        base_rgb=cfg["marble_base"],
        vein_dark_rgb=cfg["marble_dark"],
        vein_white_rgb=cfg["marble_white"],
        seed=cfg["seed"],
        white_vein_gain=cfg["white_vein_gain"],
    )
    mat_gold_collar = make_chased_gold_collar_mat(f"FM_{sku}_GoldCollar", seed=cfg["seed"] + 7)
    mat_brass_feet = _make_bsdf_mat(
        f"FM_{sku}_BrassHardware",
        base_color=srgb_to_lin((0.88, 0.72, 0.30)),
        metallic=0.96,
        roughness=0.18,
        auto_detail=False,
    )
    mat_cup_metal = _make_bsdf_mat(
        f"FM_{sku}_CupFerrule",
        base_color=srgb_to_lin((0.46, 0.36, 0.25) if cfg["bronze_mode"] else (0.76, 0.77, 0.79)),
        metallic=0.94,
        roughness=0.26,
        auto_detail=False,
    )

    parts = [sphere_obj]

    # 1. Turned 24K brass bun feet (SP34 & SP34-1; SP34-2 rests flat on its grey-green hex marble base)
    z_base_bot = 0.0
    if cfg["has_feet"]:
        parts.append(make_turned_bun_feet(f"{sku}_BunFeet", foot_radius=0.0085, foot_h=0.0105, ring_r=cfg["hex1_r"] * 0.84, mat=mat_brass_feet))
        z_base_bot = 0.0095

    # 2. Lower beveled regular hexagonal marble plinth
    z_hex1_top = z_base_bot + cfg["hex1_h"]
    parts.append(make_beveled_hex_prism(f"{sku}_HexTier1", flat_radius=cfg["hex1_r"], z0=z_base_bot, z1=z_hex1_top, bevel=0.0024, mat=mat_marble))

    # 3. Upper stepped beveled regular hexagonal marble tier
    z_hex2_top = z_hex1_top + cfg["hex2_h"]
    parts.append(make_beveled_hex_prism(f"{sku}_HexTier2", flat_radius=cfg["hex2_r"], z0=z_hex1_top - 0.001, z1=z_hex2_top, bevel=0.0020, mat=mat_marble))

    # 4. Cylindrical marble stem column
    bm_col = bmesh.new()
    bmesh.ops.create_cone(
        bm_col,
        cap_ends=True,
        segments=40,
        radius1=cfg["col_r"],
        radius2=cfg["col_r"] * 0.98,
        depth=cfg["col_top_z"] - z_hex2_top + 0.003,
        matrix=Matrix.Translation((0.0, 0.0, 0.5 * (z_hex2_top + cfg["col_top_z"]) - 0.001)),
    )
    parts.append(new_mesh_obj(f"{sku}_MarbleColumn", bm_col, mat=mat_marble, smooth=True, box_uv_scale=7.0))

    # 5. Sculpted double-beaded chased 24K gold neck band collar encircling column
    col_mid = cfg["collar_z"]
    parts.append(
        make_cyl_collar(
            f"{sku}_GoldCollar",
            radius=cfg["col_r"] + 0.0018,
            z0=col_mid - cfg["collar_h"] * 0.5,
            z1=col_mid + cfg["collar_h"] * 0.5,
            mat=mat_gold_collar,
            segs=48,
            add_beads=True,
        )
    )

    # 6. Turned metallic bowl ferrule cup cleanly joining top of marble stem to lower hemisphere
    bm_cup = bmesh.new()
    bmesh.ops.create_cone(
        bm_cup,
        cap_ends=True,
        segments=40,
        radius1=cfg["col_r"] * 1.06,
        radius2=cfg["col_r"] * 1.38,
        depth=0.012,
        matrix=Matrix.Translation((0.0, 0.0, cfg["col_top_z"] + 0.001)),
    )
    parts.append(new_mesh_obj(f"{sku}_StemCup", bm_cup, mat=mat_cup_metal, smooth=True, box_uv_scale=20.0))

    # 7. Engraved English Cartouche Plaque ('MOSCOW' / 'SAMARA') on front hex face!
    if cfg.get("plaque_text"):
        parts.append(
            make_english_cartouche_plaque(
                sku=sku,
                label_text=cfg["plaque_text"],
                width_m=cfg["hex1_r"] * 0.86,
                height_m=cfg["hex1_h"] * 0.46,
                cx=0.0,
                y_front=-(cfg["hex1_r"] + 0.0013),
                cz=z_base_bot + cfg["hex1_h"] * 0.48,
                rot_z_rad=0.0,
            )
        )

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    # Copy/preserve high-detail NB3 heightmap so POM remains crisp across cityscape spires
    h_nb3 = os.path.join(NB3_DIR, f"{sku}-height.png")
    if os.path.exists(h_nb3):
        Image.open(h_nb3).convert("L").resize((512, 512), Image.Resampling.LANCZOS).save(
            os.path.join(OUT_STG, f"{sku}-height.webp"), "WEBP", quality=90
        )

    ref_img = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    render_verification_views(
        sku,
        ref_img,
        os.path.join(OUT_CMP, f"{sku}_russian_hybrid_after.png"),
        front_az_deg=0.0,
        front_elev_deg=cfg["elev_deg"],
        alt_az_deg=36.0,
        alt_elev_deg=cfg["elev_deg"] + 12.0,
        samples=36,
        res=576,
        dist_mult=2.40,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, f"{sku}.glb"),
        cfg["dims_cm"],
        preserve_aspect=True,
    )
    print(f"[{sku}] Russian sphere English hybrid DONE!", flush=True)


CONFIGS = {
    "SP34": {
        "sku": "SP34",
        "plaque_text": "MOSCOW",
        "dims_cm": {"height": 42.0, "width": 32.0, "length": 32.0},
        "bronze_mode": False,
        "has_feet": True,
        "marble_base": (0.11, 0.21, 0.16),
        "marble_dark": (0.03, 0.07, 0.055),
        "marble_white": (0.48, 0.56, 0.52),
        "white_vein_gain": 0.24,
        "hex1_r": 0.070,
        "hex1_h": 0.042,
        "hex2_r": 0.049,
        "hex2_h": 0.024,
        "col_r": 0.0235,
        "col_top_z": 0.146,
        "collar_z": 0.112,
        "collar_h": 0.017,
        "z_cut_m": 0.146,
        "elev_deg": 7.0,
        "seed": 340,
    },
    "SP34-1": {
        "sku": "SP34-1",
        "plaque_text": "SAMARA",
        "dims_cm": {"height": 38.0, "width": 28.0, "length": 28.0},
        "bronze_mode": False,
        "has_feet": True,
        "marble_base": (0.09, 0.18, 0.135),
        "marble_dark": (0.025, 0.055, 0.045),
        "marble_white": (0.42, 0.50, 0.46),
        "white_vein_gain": 0.20,
        "hex1_r": 0.064,
        "hex1_h": 0.038,
        "hex2_r": 0.045,
        "hex2_h": 0.021,
        "col_r": 0.0215,
        "col_top_z": 0.132,
        "collar_z": 0.104,
        "collar_h": 0.015,
        "z_cut_m": 0.134,
        "elev_deg": 14.0,
        "seed": 341,
    },
    "SP34-2": {
        "sku": "SP34-2",
        "plaque_text": None,  # Real studio photo SP34-2 has pure veined grey-green marble + gold neck band
        "dims_cm": {"height": 42.0, "width": 32.0, "length": 32.0},
        "bronze_mode": True,
        "has_feet": False,
        "marble_base": (0.28, 0.34, 0.33),
        "marble_dark": (0.10, 0.14, 0.14),
        "marble_white": (0.74, 0.78, 0.77),
        "white_vein_gain": 0.48,
        "hex1_r": 0.068,
        "hex1_h": 0.038,
        "hex2_r": 0.048,
        "hex2_h": 0.024,
        "col_r": 0.024,
        "col_top_z": 0.142,
        "collar_z": 0.112,
        "collar_h": 0.020,
        "z_cut_m": 0.142,
        "elev_deg": 7.0,
        "seed": 342,
    },
}


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--skus", nargs="+", default=["SP34", "SP34-1", "SP34-2"])
    args = p.parse_args(argv)
    for s in args.skus:
        build_russian_sphere(CONFIGS[s])
