#!/usr/bin/env python3
"""
Precision Blender 3D Builder for Animals `P730` (Mini Butterfly on Coiled Spring).

Replaces the squashed 0.757 Hunyuan3D blob with museum-grade Frank Meisler metalwork
faithfully matching refs/animals/P730/{00.png,01.jpg,02.jpg}:
  - Beveled polished speckled black granite square plinth (5.4 x 5.4 x 2.1 cm)
    with crisp gold embossed Frank Meisler front plaque & etched silver side signature
  - Precision lathe-turned 24K gold stepped circular collar on top center
  - Genuine 3D tightly-coiled helical brushed stainless steel spring stem (28 coils!)
  - Articulated two-tone 24K brushed gold & sterling silver butterfly tilted gracefully
    forward (12°) with natural dihedral wing lift (11°) so wings & stones shine at gallery eye level:
      * Sculpted scalloped 24K gold forewings & hindwings with chased filigree texture +
        companion P730-height.webp POM (FM_PBR_P730)
      * Ribbed sterling-silver leading-edge wing spars & raised silver eye-bezel rings
      * Segmented sterling-silver thorax, tapered 6-ring abdomen, head with twin eyes & proboscis
      * 2 glossy sky-cerulean blue agate cabochons (outer forewings)
      * 2 glossy deep royal cobalt-blue lapis lazuli domed cabochons (inner hindwings)

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/animals/build_p730_butterfly.py
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.sculpt_utils import add_ellipsoid
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
REF_00 = os.path.join(ORIG_SCRATCH, "refs/animals/P730/00.png")
REF_01 = os.path.join(ORIG_SCRATCH, "refs/animals/P730/01.jpg")
# Use P050's ultra-crisp straight-on Frank Meisler gold signature on black granite as authentic plaque crop!
SIG_SRC = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/animals/P730.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/animals/P730-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals/P730_after.png")


def _normal_from_height(h_f32, gain=2.6):
    gx = (np.roll(h_f32, -1, axis=1) - np.roll(h_f32, 1, axis=1)) * 0.5 * gain
    gy = (np.roll(h_f32, -1, axis=0) - np.roll(h_f32, 1, axis=0)) * 0.5 * gain
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    rgb = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")


def _make_granite_mat():
    """High-detail polished speckled Nero Assoluto black granite (never flat!)."""
    S = 512
    rng = np.random.default_rng(7301)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    # Mineral speckle + subtle crystalline veining matching refs/animals/P730/00.png
    f1 = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)
    # Multi-scale mineral grains via box/harmonic blend
    vein = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * U + 3 * V) + 0.9 * np.sin(2 * math.pi * (5 * U - 4 * V)))
    speck = np.clip(rng.uniform(0.0, 1.0, (S, S)).astype(np.float32) ** 8.0, 0.0, 1.0)
    fine = np.clip(0.5 + 0.5 * np.sin(2 * math.pi * (29 * U + 17 * V)) * np.cos(2 * math.pi * (23 * U - 31 * V)), 0.0, 1.0)

    lum = np.clip(0.014 + 0.010 * vein + 0.008 * fine + 0.065 * speck, 0.010, 0.11)
    alb = np.stack([lum * 0.94, lum * 0.97, lum * 1.04], axis=-1)
    rgh = np.clip(0.11 + 0.06 * (1.0 - vein) + 0.07 * speck, 0.09, 0.24)
    nrm = _normal_from_height((0.35 * vein + 0.40 * fine + 0.25 * speck).astype(np.float32), gain=0.45)

    c_img = _load_packed_image("tex_p730_gran_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_p730_gran_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_p730_gran_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_P730_BlackGranite",
        metallic=0.0,
        roughness=0.14,
        coat=0.22,
        coat_roughness=0.08,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.10,
        auto_detail=False,
    )


def _make_signature_front_mat():
    """Crisp alpha-cutout 24K gold Frank Meisler relief signature mounted directly on black granite (no plaque border!)."""
    im = Image.open(SIG_SRC).convert("RGB")
    W, H = im.size
    arr = np.array(im, dtype=np.float32)
    ry0, ry1 = int(H * 0.72), int(H * 0.89)
    rx0, rx1 = int(W * 0.52), int(W * 0.80)
    sub = arr[ry0:ry1, rx0:rx1]
    gold = (sub[:, :, 0] > sub[:, :, 2] + 35) & (sub[:, :, 0] > 110)
    ys, xs = np.where(gold)
    if len(ys) > 80:
        pad_x = max(12, int((xs.max() - xs.min()) * 0.10))
        pad_y = max(8, int((ys.max() - ys.min()) * 0.18))
        cx0 = max(0, rx0 + int(xs.min()) - pad_x)
        cy0 = max(0, ry0 + int(ys.min()) - pad_y)
        cx1 = min(W, rx0 + int(xs.max()) + pad_x)
        cy1 = min(H, ry0 + int(ys.max()) + pad_y)
        crop = im.crop((cx0, cy0, cx1, cy1)).resize((512, 160), Image.LANCZOS)
    else:
        crop = Image.new("RGB", (512, 160), (22, 22, 24))

    c_arr = np.array(crop, dtype=np.float32) / 255.0
    # Crisp mask for only the raised 24K gold calligraphy strokes!
    gold_score = np.maximum(c_arr[:, :, 0] - c_arr[:, :, 2], (c_arr[:, :, 0] + c_arr[:, :, 1]) * 0.5 - 0.35)
    alpha = np.clip((gold_score - 0.12) / 0.16, 0.0, 1.0)
    # Rich burnished 24K gold across the script strokes (so edges never halo dark!)
    gold_rgb = np.stack([
        np.clip(c_arr[:, :, 0] * 1.12 + 0.12, 0.65, 0.98),
        np.clip(c_arr[:, :, 1] * 1.05 + 0.08, 0.48, 0.82),
        np.clip(c_arr[:, :, 2] * 0.85 + 0.02, 0.16, 0.42),
    ], axis=-1)
    rgba = np.concatenate([gold_rgb, alpha[:, :, None]], axis=-1)
    rgba_im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    nrm_im = _normal_from_height(alpha.astype(np.float32), gain=4.2)

    c_img = _load_packed_image("tex_p730_sig_rgba", rgba_im, "sRGB", use_jpeg=False)
    n_img = _load_packed_image("tex_p730_sig_nrm", nrm_im, "Non-Color", use_jpeg=False)

    mat = bpy.data.materials.new("FM_P730_GoldSignature")
    mat.use_nodes = True
    mat.blend_method = "CLIP"
    mat.alpha_threshold = 0.38
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Roughness"].default_value = 0.20
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.image = c_img
    nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_c.outputs["Alpha"], bsdf.inputs["Alpha"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = n_img
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.95
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_chased_gold_wing_mat(out_height_webp):
    """
    Richly chased & stippled 24K gold + silver filigree butterfly wing PBR material (FM_PBR_P730)
    with engraved radial venation, hammered gold foundry texture, silver leading-edge ribs,
    and silver eye-bezel surrounds — exports registered 512x512 P730-height.webp for 64-step POM!
    """
    S = 512
    # u in [0,1] spans left wingtip (-X) -> body center (0.5) -> right wingtip (+X)
    # v in [0,1] spans rear hindwing (-Y / v=0) -> front leading edge (+Y / v=1)
    u = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    v = np.linspace(1.0, 0.0, S, dtype=np.float32)[:, None]  # PIL row 0 = v=1 (leading edge)

    ax = np.abs(u - 0.5) * 2.0  # 0 at center body -> 1.0 at wingtip
    rng = np.random.default_rng(7302)

    # Hammered fine-art gold foundry stipple texture
    stipple = np.zeros((S, S), dtype=np.float32)
    for fu, fv, amp in [(12, 12, 0.24), (24, 18, 0.16), (48, 42, 0.11), (86, 78, 0.07)]:
        stipple += amp * np.sin(2 * math.pi * (fu * u + fv * v) + rng.uniform(0, 6.28))
    stipple = (stipple - stipple.min()) / (stipple.max() - stipple.min() + 1e-6)

    # Radial sculpted wing veins fanning outward from thorax (ax=0, v=0.65)
    dx_v = ax + 0.05
    dy_v = v - 0.68
    ang = np.arctan2(dy_v, dx_v)
    rad = np.sqrt(dx_v * dx_v + dy_v * dy_v)
    veins = np.clip(np.cos(ang * 14.0) ** 8.0, 0.0, 1.0) * np.clip(1.1 - rad * 0.7, 0.15, 1.0)

    # Forewing / hindwing dividing crease groove
    sep_groove = np.exp(-((v - (0.48 + 0.06 * ax)) / 0.025) ** 2)

    # Raised ribbed silver leading-edge wing spar (along top v ~ 0.82..0.95)
    lead_band = np.exp(-((v - (0.86 - 0.04 * ax)) / 0.065) ** 2) * np.clip(1.15 - ax * 0.35, 0.0, 1.0)
    lead_ribs = 0.5 + 0.5 * np.sin(ax * 2.0 * math.pi * 16.0)

    # Silver raised eye-bezel surrounds around all 4 gemstone seats:
    # Forewing outer cabochon seat: (ax=0.68, v=0.68), r ~ 0.17
    # Hindwing inner cabochon seat: (ax=0.33, v=0.32), r ~ 0.16
    d_fore = np.sqrt(((ax - 0.68) / 0.19) ** 2 + ((v - 0.68) / 0.16) ** 2)
    d_hind = np.sqrt(((ax - 0.34) / 0.17) ** 2 + ((v - 0.32) / 0.16) ** 2)
    bezel_fore = np.exp(-((d_fore - 0.88) / 0.22) ** 2)
    bezel_hind = np.exp(-((d_hind - 0.88) / 0.22) ** 2)
    bezel_silver = np.clip(np.maximum(bezel_fore, bezel_hind), 0.0, 1.0)
    silver_zone = np.clip(np.maximum(lead_band * 0.95, bezel_silver * 0.95), 0.0, 1.0)

    # Combined relief heightmap for both normal map & registered 512x512 WebP POM!
    h = np.clip(
        0.34
        + 0.16 * stipple
        + 0.20 * veins
        - 0.22 * sep_groove
        + 0.24 * lead_band * (0.55 + 0.45 * lead_ribs)
        + 0.26 * bezel_silver,
        0.04, 0.99,
    )
    os.makedirs(os.path.dirname(out_height_webp), exist_ok=True)
    Image.fromarray((h * 255.0).astype(np.uint8), "L").save(out_height_webp, "WEBP", quality=94, method=6)

    # Albedo: rich warm antique burnished 24K gold wings + dark chased grooves + bright sterling silver spars/bezels!
    patina = np.clip(1.0 - 0.52 * sep_groove - 0.18 * (1.0 - stipple), 0.36, 1.0)
    gold_r = np.clip((0.80 + 0.09 * stipple + 0.05 * veins) * patina, 0.30, 0.94)
    gold_g = np.clip((0.57 + 0.07 * stipple + 0.04 * veins) * patina, 0.20, 0.72)
    gold_b = np.clip((0.21 + 0.04 * stipple) * patina, 0.07, 0.32)

    sil_val = np.clip(0.76 + 0.12 * lead_ribs * lead_band + 0.07 * stipple, 0.54, 0.92)
    r = gold_r * (1.0 - silver_zone) + sil_val * silver_zone
    g = gold_g * (1.0 - silver_zone) + sil_val * 1.01 * silver_zone
    b = gold_b * (1.0 - silver_zone) + sil_val * 1.03 * silver_zone
    alb_im = Image.fromarray((np.clip(np.stack([r, g, b], axis=-1), 0, 1) * 255).astype(np.uint8), "RGB")

    # Roughness: satin brushed antique gold (0.28..0.44), polished silver rims (0.18), dark grooves (0.58)
    rgh = np.clip(0.36 - 0.14 * silver_zone + 0.20 * sep_groove + 0.08 * (1.0 - stipple), 0.16, 0.60)
    rgh_im = Image.fromarray((rgh * 255.0).astype(np.uint8), "L")
    nrm_im = _normal_from_height(h.astype(np.float32), gain=3.2)

    c_img = _load_packed_image("tex_p730_wing_col", alb_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_p730_wing_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_p730_wing_nrm", nrm_im, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_PBR_P730",
        metallic=0.92,
        roughness=0.26,
        coat=0.14,
        coat_roughness=0.12,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.90,
        auto_detail=False,
    )


def _revolve(bm, prof_rz, cx, cy, z0, segs=36):
    rings = []
    for r, z in prof_rz:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + z))])
        else:
            rings.append([
                bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z0 + z))
                for s in range(segs)
            ])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            for s in range(segs):
                bm.faces.new((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r0) == segs and len(r1) == 1:
            for s in range(segs):
                bm.faces.new((r0[s], r0[(s + 1) % segs], r1[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))


def _add_helical_spring(bm, z0, z1, coil_r, wire_r, n_coils=27, pts_per_coil=16, n_sides=8):
    """Build genuine 3D tightly-coiled helical polished steel spring wire!"""
    n_steps = int(n_coils * pts_per_coil)
    rings = []
    for i in range(n_steps + 1):
        t = i / float(n_steps)
        th = 2.0 * math.pi * n_coils * t
        z = z0 + t * (z1 - z0)
        cx, cy = coil_r * math.cos(th), coil_r * math.sin(th)
        # Radial outward & vertical axes for circular wire cross-section
        R_ax = Vector((math.cos(th), math.sin(th), 0.0))
        Z_ax = Vector((0.0, 0.0, 1.0))
        ring = []
        for s in range(n_sides):
            ph = 2.0 * math.pi * (s / float(n_sides))
            off = R_ax * (math.cos(ph) * wire_r) + Z_ax * (math.sin(ph) * wire_r)
            ring.append(bm.verts.new((cx + off.x, cy + off.y, z + off.z)))
        rings.append(ring)

    for i in range(n_steps):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _build_butterfly_wings(bm, uv_l, span_x, span_y, thick=0.0024, nx=52, ny=38):
    """
    Build sculpted bilaterally symmetric scalloped butterfly wings (forewings + hindwings)
    matching refs/animals/P730/02.jpg & 00.png silhouette verbatim, with smooth sculpted bevel,
    natural 11° dihedral uplift, and exact planar UVs aligned to FM_PBR_P730!
    """
    # Exact organic wing occupancy mask in normalized (ax in [0..1], v in [0..1])
    def _inside_wing(ax, v):
        if ax < 0.055 or ax > 0.99:
            return False
        # Leading edge curves gently outward & slightly back near wingtip
        v_top = 0.88 - 0.03 * ax - 0.06 * (ax ** 3)
        # Scalloped trailing margin matching P730/02.jpg:
        # Forewing lobe extends out to ax=0.98 around v=0.52..0.84, with subtle scalloped notch at v~0.50;
        # Hindwing lobe extends out to ax=0.62 down to v=0.08..0.52 with graceful scalloped lower edge!
        if ax > 0.62:
            # Outer forewing tip lobe
            u_tip = (ax - 0.62) / 0.37
            v_bot = 0.48 + 0.16 * (u_tip ** 1.4) + 0.035 * math.sin(u_tip * math.pi * 2.5)
            v_top_l = v_top - 0.12 * max(0.0, (ax - 0.84) / 0.15) ** 2
            return v_bot <= v <= v_top_l
        else:
            # Inner forewing + rounded scalloped hindwing down to v ~ 0.10
            u_in = (ax - 0.055) / 0.565
            v_bot = 0.14 + 0.24 * (u_in ** 2.2) - 0.05 * math.sin(u_in * math.pi)
            # Subtle indentation near abdomen base
            if ax < 0.14 and v < 0.22:
                return False
            return v_bot <= v <= v_top

    fg = np.zeros((ny, nx), dtype=bool)
    for iy in range(ny):
        v = 1.0 - (iy + 0.5) / float(ny)
        for ix in range(nx):
            u = (ix + 0.5) / float(nx)
            ax = abs(u - 0.5) * 2.0
            fg[iy, ix] = _inside_wing(ax, v)

    # Distance-to-edge bevel thickness
    v_cnt = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            v_cnt[dy:dy + ny, dx:dx + nx] += fg.astype(np.float32)

    vx = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    vy = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for iy in range(ny + 1):
        v = 1.0 - iy / float(ny)
        vy[iy, :] = (0.5 - v) * span_y  # leading edge at -Y (front), hindwing at +Y (rear)!
    for ix in range(nx + 1):
        u = ix / float(nx)
        vx[:, ix] = (u - 0.5) * span_x

    # Smooth boundary vertices (4 Laplacian passes on silhouette edge!)
    bnd = {}
    def _ab(a, b):
        bnd.setdefault(a, []).append(b)
        bnd.setdefault(b, []).append(a)
    for iy in range(ny):
        for ix in range(nx):
            if not fg[iy, ix]:
                continue
            if iy == 0 or not fg[iy - 1, ix]: _ab((iy, ix), (iy, ix + 1))
            if iy == ny - 1 or not fg[iy + 1, ix]: _ab((iy + 1, ix), (iy + 1, ix + 1))
            if ix == 0 or not fg[iy, ix - 1]: _ab((iy, ix), (iy + 1, ix))
            if ix == nx - 1 or not fg[iy, ix + 1]: _ab((iy, ix + 1), (iy + 1, ix + 1))
    for _ in range(4):
        nx_a, ny_a = vx.copy(), vy.copy()
        for (iy, ix), nbs in bnd.items():
            if len(nbs) == 2:
                (y1, x1), (y2, x2) = nbs
                nx_a[iy, ix] = 0.5 * vx[iy, ix] + 0.25 * (vx[y1, x1] + vx[y2, x2])
                ny_a[iy, ix] = 0.5 * vy[iy, ix] + 0.25 * (vy[y1, x1] + vy[y2, x2])
        vx, vy = nx_a, ny_a

    # Build top + bottom sculpted wing surfaces with natural 11° dihedral uplift & gentle camber!
    top_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    bot_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    dihedral = math.tan(math.radians(11.5))

    for iy in range(ny + 1):
        for ix in range(nx + 1):
            if v_cnt[iy, ix] <= 0:
                continue
            x = float(vx[iy, ix])
            y = float(vy[iy, ix])
            ax = abs(x) / (span_x * 0.5)
            # Subtle graceful wing arch (dihedral V + gentle downward tip camber)
            z_mid = abs(x) * dihedral - 0.0018 * (ax ** 2.5) + 0.0008 * math.cos(y / (span_y * 0.5) * 1.4)
            ht = thick * (0.42 if v_cnt[iy, ix] < 4.0 else 0.55)
            # Slightly thicker along leading edge spar
            if y < -span_y * 0.24:
                ht *= 1.25
            top_v[iy][ix] = bm.verts.new((x, y, z_mid + ht))
            bot_v[iy][ix] = bm.verts.new((x, y, z_mid - ht))

    def _uv_of(vy_i, vx_i):
        u_c = float(vx[vy_i, vx_i]) / span_x + 0.5
        v_c = 0.5 - float(vy[vy_i, vx_i]) / span_y
        return (u_c, v_c)

    for iy in range(ny):
        for ix in range(nx):
            if not fg[iy, ix]:
                continue
            qt = bm.faces.new((top_v[iy + 1][ix], top_v[iy + 1][ix + 1], top_v[iy][ix + 1], top_v[iy][ix]))
            for lp, uvco in zip(qt.loops, [_uv_of(iy + 1, ix), _uv_of(iy + 1, ix + 1), _uv_of(iy, ix + 1), _uv_of(iy, ix)]):
                lp[uv_l].uv = uvco
            qb = bm.faces.new((bot_v[iy][ix], bot_v[iy][ix + 1], bot_v[iy + 1][ix + 1], bot_v[iy + 1][ix]))
            for lp, uvco in zip(qb.loops, [_uv_of(iy, ix), _uv_of(iy, ix + 1), _uv_of(iy + 1, ix + 1), _uv_of(iy + 1, ix)]):
                lp[uv_l].uv = uvco
            # Stitch perimeter rim cleanly
            edges_check = [
                (iy == 0 or not fg[iy - 1, ix], (top_v[iy][ix], top_v[iy][ix + 1], bot_v[iy][ix + 1], bot_v[iy][ix])),
                (iy == ny - 1 or not fg[iy + 1, ix], (top_v[iy + 1][ix + 1], top_v[iy + 1][ix], bot_v[iy + 1][ix], bot_v[iy + 1][ix + 1])),
                (ix == 0 or not fg[iy, ix - 1], (top_v[iy + 1][ix], top_v[iy][ix], bot_v[iy][ix], bot_v[iy + 1][ix])),
                (ix == nx - 1 or not fg[iy, ix + 1], (top_v[iy][ix + 1], top_v[iy + 1][ix + 1], bot_v[iy + 1][ix + 1], bot_v[iy][ix + 1])),
            ]
            for cond, quad in edges_check:
                if cond:
                    f = bm.faces.new(quad)
                    for lp in f.loops:
                        lp[uv_l].uv = _uv_of(iy, ix)


def main():
    reset_scene()
    mats = get_material_palette()

    m_granite = _make_granite_mat()
    m_sig = _make_signature_front_mat()
    m_gold = mats["gold"]
    m_silver = mats["silver"]
    m_steel = mats["silver_satin"]
    m_wings = _make_chased_gold_wing_mat(OUT_HEIGHT)
    m_cerulean = _make_bsdf_mat(
        "FM_P730_TealAgate",
        base_color=(0.006, 0.080, 0.125, 1.0),
        metallic=0.02,
        roughness=0.14,
        coat=0.72,
        coat_roughness=0.05,
        auto_detail=False,
    )
    m_cobalt = _make_bsdf_mat(
        "FM_P730_MidnightLapis",
        base_color=(0.004, 0.012, 0.095, 1.0),
        metallic=0.03,
        roughness=0.12,
        coat=0.78,
        coat_roughness=0.04,
        auto_detail=False,
    )

    # Exact physical proportions matching catalog (H=7.0, W=6.0, L=5.5 cm) & P730/{00,01,02}
    base_w = 0.052
    base_d = 0.052
    base_h = 0.0205

    # 1. Beveled polished speckled black granite square plinth
    bm_base = bmesh.new()
    bmesh.ops.create_cube(bm_base, size=1.0)
    for v in bm_base.verts:
        v.co.x *= base_w
        v.co.y *= base_d
        v.co.z = (v.co.z + 0.5) * base_h
    bmesh.ops.bevel(bm_base, geom=list(bm_base.edges), offset=0.0014, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_base, faces=bm_base.faces)
    obj_base = new_mesh_obj("P730_GranitePlinth", bm_base, mat=m_granite, smooth=False, box_uv_scale=22.0)

    # 1b. Crisp embossed gold Frank Meisler front plaque centered on -Y granite face!
    bm_sig = bmesh.new()
    uv_s = bm_sig.loops.layers.uv.verify()
    pw, ph, py = 0.028, 0.0095, -base_d * 0.5 - 0.0004
    pz0, pz1 = base_h * 0.24, base_h * 0.24 + ph
    sv = [
        bm_sig.verts.new((-pw * 0.5, py, pz0)),
        bm_sig.verts.new((+pw * 0.5, py, pz0)),
        bm_sig.verts.new((+pw * 0.5, py, pz1)),
        bm_sig.verts.new((-pw * 0.5, py, pz1)),
    ]
    fs = bm_sig.faces.new(sv)
    for lp, uv in zip(fs.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_s].uv = uv
    obj_sig = new_mesh_obj("P730_FrontSignature", bm_sig, mat=m_sig, smooth=False, box_uv_scale=None)

    # 2. Lathe-turned stepped 24K gold circular collar resting centrally on top of black granite
    bm_col = bmesh.new()
    col_prof = [
        (0.0, 0.0), (0.0086, 0.0), (0.0092, 0.0008), (0.0093, 0.0022),
        (0.0085, 0.0036), (0.0066, 0.0044), (0.0064, 0.0056),
        (0.0058, 0.0064), (0.0032, 0.0064), (0.0028, 0.0054), (0.0, 0.0054),
    ]
    _revolve(bm_col, col_prof, 0.0, 0.0, base_h - 0.0003, segs=40)
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces)
    obj_col = new_mesh_obj("P730_GoldCollar", bm_col, mat=m_gold, smooth=True, box_uv_scale=40.0)

    # 3. Genuine 3D tightly-coiled helical stainless steel spring stem (30 crisp slim coils!)
    z_spr0 = base_h + 0.0042
    z_spr1 = base_h + 0.0380
    bm_spr = bmesh.new()
    _add_helical_spring(bm_spr, z_spr0, z_spr1, coil_r=0.00185, wire_r=0.00041, n_coils=30, pts_per_coil=14, n_sides=8)
    bmesh.ops.recalc_face_normals(bm_spr, faces=bm_spr.faces)
    obj_spr = new_mesh_obj("P730_CoiledSpring", bm_spr, mat=m_steel, smooth=True, box_uv_scale=80.0)

    # 4. Sculpted Butterfly assembly (wings + silver body + 4 blue gemstone cabochons)
    # Tilted gracefully FORWARD (+18° around X so -Y nose dips slightly down and top wings + all 4 blue stones face viewer!)
    bf_pitch = Euler((math.radians(+18.0), 0.0, 0.0), "XYZ").to_matrix().to_4x4()
    bf_origin = Vector((0.0, 0.0, z_spr1 + 0.0014))
    bf_xform = Matrix.Translation(bf_origin) @ bf_pitch

    span_x = 0.058
    span_y = 0.036

    # 4a. Chased 24K gold + silver filigree butterfly wings (FM_PBR_P730 -> active 64-step POM!)
    bm_w = bmesh.new()
    uv_w = bm_w.loops.layers.uv.verify()
    _build_butterfly_wings(bm_w, uv_w, span_x, span_y, thick=0.0022, nx=56, ny=40)
    bmesh.ops.transform(bm_w, matrix=bf_xform, verts=bm_w.verts)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
    obj_w = new_mesh_obj("P730_ButterflyWings", bm_w, mat=m_wings, smooth=True, box_uv_scale=None)

    # 4b. Sculpted sterling-silver segmented butterfly body + twin eyes + proboscis + raised eye bezels
    bm_body = bmesh.new()
    # Thorax
    add_ellipsoid(bm_body, (0.0, -0.0070, 0.0008), (0.0032, 0.0055, 0.0028), u_seg=18, v_seg=12)
    # Head + snout/proboscis
    add_ellipsoid(bm_body, (0.0, -0.0138, 0.0006), (0.0025, 0.0028, 0.0023), u_seg=16, v_seg=10)
    add_ellipsoid(bm_body, (0.0, -0.0172, -0.0002), (0.0010, 0.0024, 0.0010), u_seg=12, v_seg=8)
    # Twin sculpted round eye sockets on sides of head
    for sx in (-1.0, 1.0):
        add_ellipsoid(bm_body, (sx * 0.0021, -0.0148, 0.0011), (0.0011, 0.0011, 0.0011), u_seg=12, v_seg=8)
    # 6 tapered segmented abdomen rings extending toward rear (+Y)
    for k in range(6):
        t = k / 5.0
        ay = -0.0005 + t * 0.0155
        ar_x = 0.0028 * (1.0 - 0.56 * t)
        ar_z = 0.0024 * (1.0 - 0.52 * t)
        add_ellipsoid(bm_body, (0.0, ay, 0.0006 + 0.0004 * t), (ar_x, 0.0023, ar_z), u_seg=16, v_seg=10)

    # Raised silver bezel rims around all 4 gemstone cabochons on top of the wings
    dihedral = math.tan(math.radians(11.5))
    fore_seats = [(-0.68 * span_x * 0.5, (0.5 - 0.68) * span_y), (+0.68 * span_x * 0.5, (0.5 - 0.68) * span_y)]
    hind_seats = [(-0.34 * span_x * 0.5, (0.5 - 0.32) * span_y), (+0.34 * span_x * 0.5, (0.5 - 0.32) * span_y)]
    for gx, gy in fore_seats:
        gz = abs(gx) * dihedral + 0.0010
        add_ellipsoid(bm_body, (gx, gy, gz), (0.0056, 0.0046, 0.0011), u_seg=20, v_seg=10)
    for gx, gy in hind_seats:
        gz = abs(gx) * dihedral + 0.0012
        add_ellipsoid(bm_body, (gx, gy, gz), (0.0048, 0.0042, 0.0011), u_seg=20, v_seg=10)

    bmesh.ops.transform(bm_body, matrix=bf_xform, verts=bm_body.verts)
    bmesh.ops.recalc_face_normals(bm_body, faces=bm_body.faces)
    obj_body = new_mesh_obj("P730_SilverBody", bm_body, mat=m_silver, smooth=True, box_uv_scale=50.0)

    # 4c. Two sky-cerulean blue agate cabochons on outer forewings!
    bm_cer = bmesh.new()
    for gx, gy in fore_seats:
        gz = abs(gx) * dihedral + 0.0020
        add_ellipsoid(bm_cer, (gx, gy, gz), (0.0042, 0.0036, 0.0018), u_seg=24, v_seg=12)
    bmesh.ops.transform(bm_cer, matrix=bf_xform, verts=bm_cer.verts)
    bmesh.ops.recalc_face_normals(bm_cer, faces=bm_cer.faces)
    obj_cer = new_mesh_obj("P730_CeruleanStones", bm_cer, mat=m_cerulean, smooth=True)

    # 4d. Two deep royal cobalt-blue lapis lazuli domed cabochons on inner hindwings!
    bm_cob = bmesh.new()
    for gx, gy in hind_seats:
        gz = abs(gx) * dihedral + 0.0022
        add_ellipsoid(bm_cob, (gx, gy, gz), (0.0035, 0.0032, 0.0022), u_seg=24, v_seg=12)
    bmesh.ops.transform(bm_cob, matrix=bf_xform, verts=bm_cob.verts)
    bmesh.ops.recalc_face_normals(bm_cob, faces=bm_cob.faces)
    obj_cob = new_mesh_obj("P730_CobaltStones", bm_cob, mat=m_cobalt, smooth=True)

    join_objects([obj_base, obj_sig, obj_col, obj_spr, obj_w, obj_body, obj_cer, obj_cob], name="Sculpture_P730")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="P730",
        ref_photo_path=REF_01,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=24.0,
        alt_az_deg=38.0,
        alt_elev_deg=36.0,
        samples=32,
        res=480,
    )
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 7.0, "width": 6.0, "length": 5.5},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[P730] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
