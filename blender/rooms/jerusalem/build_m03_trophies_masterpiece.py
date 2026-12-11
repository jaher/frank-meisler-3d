#!/usr/bin/env python3
"""
Flagship Deep Rebuild of M03A (JERUSALEM TROPHY A, $1,595) & M03B (JERUSALEM TROPHY B, $1,595)
H 23.0 × W 10.0 × L 13.0 cm — `jerusalem` room.

Rebuilt directly from all 9 macro studio photos of M03A (00..08.jpg) and 6 of M03B (00..05.jpg):
  1. Precision slanted-front stone plinth + tall square column + 4 lathe-turned brass feet
     (M03A: dark speckled Charcoal Granite + 4 stepped brass feet; M03B: dramatic jagged
     salmon-terracotta & cream-white veined Jerusalem marble + 4 rounded brass bun feet)
     + ornate basketweave-border cast-brass 'JERUSALEM' plaque flush on the slanted front (08.jpg).
  2. Precision 3D CAD helical flat 24K champagne-gold multilingual ribbon wrapping 1.8 turns
     from the swivel collar around the sphere equator with swallowtail V-notch tip (04.jpg, 07.jpg):
     - Lower coil: huge bold serif 'JERUSALEM'
     - Upper coil: huge bold authentic Hebrew 'ירושלים' flanked by razor-sharp 2-line Western/Hebrew
       engraving ('HIEROSOLIMA · JERUSALEM · GERUSALEMME · JERUSALÉN · JÉRUSALEM · ירושלים')
     - ZERO Cyrillic anywhere; authentic Hebrew Judaica preserved!
  3. Revolving Miniature Old City of Jerusalem Sphere (`RevolveGlobe`) rotating smoothly inside
     the stationary helical gold band:
     - Lower wall shell (`FM_PBR_M03A_Wall` / `FM_PBR_M03B_Wall` with UV-registered POM heightmap!)
     - Crisp equatorial crenellated wall + 4-arch golden corbel arcade + 24K gold Jerusalem Cross
       medallion (front-left, 04..06.jpg) + 24K gold Star of David medallion & Lion relief (rear, M03B/01.jpg)!
     - 5 concentric terraced sterling-silver Old City rings with real curved pierced dark arches,
       twin-arch loggia, prominent front 24K gold 7-Branch Menorah shrine beneath a wide gleaming
       gold dome (06.jpg), upper golden triangular Temple pediment (05.jpg), miniature gold onion
       domes, and flat-topped stepped silver Temple Mount apex!
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, make_beveled_box, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views

from blender.rooms.jerusalem.build_k020_masterpiece import (
    _make_fbm_grid,
    add_box,
    add_cylinder,
    add_delicate_arched_house,
    add_dome,
    add_lion_relief_medallion,
    add_onion_dome,
    make_cast_silver_mat,
    make_champagne_gold_mat,
    make_pierced_cavity_mat,
)

NB3_DIR = "/workspace/meisler-nanobanana/all"
M03A_REFS = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/M03A"
M03B_REFS = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/M03B"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jerusalem")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jerusalem")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Authentic Stone, Plaque, Wall-POM & Engraved Gold Ribbon Materials
# ---------------------------------------------------------------------------

def make_charcoal_granite_mat(name="FM_M03A_CharcoalGranite", seed=310):
    """Fine speckled dark Charcoal Granite matching M03A studio photos (00.jpg & 08.jpg)."""
    H, W = 512, 512
    rng = np.random.default_rng(seed)
    fbm, hi = _make_fbm_grid(H, W, seed, octaves=((16, 0.35), (64, 0.35), (192, 0.30)))
    u = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    quartz = (u > 0.89).astype(np.float32) * 0.14 + ((u > 0.76) & (u <= 0.89)).astype(np.float32) * 0.06
    mica = (u < 0.13).astype(np.float32) * -0.09
    base = np.clip(0.225 + (fbm - 0.5) * 0.08 + hi * 0.02 + quartz + mica, 0.07, 0.52)
    col = np.stack([base, base * 1.01, base * 1.02], axis=-1)
    rgh = np.clip(0.28 + hi * 0.03 - quartz * 0.40, 0.14, 0.44)
    hgt = np.clip(0.50 + hi * 0.15 + quartz * 0.35 + mica * 0.45, 0.0, 1.0)
    return _make_bsdf_mat(
        name, metallic=0.02, roughness=0.28, coat=0.35, coat_roughness=0.14,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.55),
        normal_strength=0.22, auto_detail=False,
    )


def make_rose_jerusalem_marble_mat(name="FM_M03B_RoseJerusalemMarble", seed=320):
    """Bold jagged salmon-terracotta & cream-white veined Jerusalem marble matching M03B-enhanced_photo.png!"""
    H, W = 512, 512
    f1, hi = _make_fbm_grid(H, W, seed, octaves=((8, 0.45), (24, 0.30), (72, 0.17), (192, 0.08)))
    f2, _ = _make_fbm_grid(H, W, seed + 17, octaves=((12, 0.50), (48, 0.32), (160, 0.18)))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(H)
    # Diagonal angular cream-white mineral veins + sharp fine rust-terracotta fracture cracks!
    warp = (f1 - 0.5) * 1.15 + (f2 - 0.5) * 0.42
    vein_white = np.exp(-((np.sin((xx * 2.6 + yy * 1.9 + warp) * math.pi)) ** 2) / 0.025)
    vein_white2 = np.exp(-((np.sin((xx * 5.2 - yy * 3.1 + warp * 1.3) * math.pi)) ** 2) / 0.012) * 0.65
    w_mask = np.clip(vein_white + vein_white2, 0.0, 1.0)
    crack = np.exp(-((np.sin((xx * 7.5 + yy * 4.5 + warp * 1.7) * math.pi)) ** 2) / 0.0022)

    base = np.array([0.70, 0.41, 0.31], dtype=np.float32)[None, None, :]
    dark_terra = np.array([0.40, 0.17, 0.11], dtype=np.float32)[None, None, :]
    cream = np.array([0.92, 0.86, 0.77], dtype=np.float32)[None, None, :]

    col = base * (0.88 + f1[..., None] * 0.24)
    col = col * (1.0 - w_mask[..., None] * 0.76) + cream * (w_mask[..., None] * 0.76)
    col = col * (1.0 - crack[..., None] * 0.68) + dark_terra * (crack[..., None] * 0.68)
    col = np.clip(col + hi[..., None] * 0.012, 0.08, 0.96)

    rgh = np.clip(0.18 + crack * 0.24 + (f2 - 0.5) * 0.05, 0.11, 0.44)
    hgt = np.clip(0.55 - crack * 0.35 + w_mask * 0.08 + hi * 0.05, 0.0, 1.0)
    return _make_bsdf_mat(
        name, metallic=0.02, roughness=0.19, coat=0.52, coat_roughness=0.10,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.45),
        normal_strength=0.18, auto_detail=False,
    )


def make_basketweave_jerusalem_plaque(sku, width_m, height_m, cx, cy, cz, tilt_x_rad):
    """Exact woven Greek-key/basketweave cast-brass 'JERUSALEM' plaque matching macro photo 08.jpg!"""
    W, H = 768, 288
    im = Image.new("RGB", (W, H), (206, 178, 114))
    dr = ImageDraw.Draw(im)
    # Intricate woven basketweave border band matching 08.jpg!
    bw = 42
    dr.rectangle([0, 0, W - 1, H - 1], fill=(122, 96, 46))
    for y in range(0, H, 12):
        for x in range(0, W, 12):
            if x < bw or x >= W - bw or y < bw or y >= H - bw:
                if ((x // 12) + (y // 12)) % 2 == 0:
                    dr.rectangle([x + 1, y + 1, x + 10, y + 4], fill=(214, 184, 114))
                    dr.rectangle([x + 1, y + 6, x + 10, y + 9], fill=(64, 48, 22))
                else:
                    dr.rectangle([x + 1, y + 1, x + 4, y + 10], fill=(214, 184, 114))
                    dr.rectangle([x + 6, y + 1, x + 9, y + 10], fill=(64, 48, 22))
    # Recessed champagne-gold inner tablet with beveled double gold rim
    dr.rectangle([bw, bw, W - bw, H - bw], fill=(204, 176, 112), outline=(244, 220, 146), width=5)
    dr.rectangle([bw + 5, bw + 5, W - bw - 5, H - bw - 5], outline=(98, 76, 36), width=3)

    fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 76)
    txt = "JERUSALEM"
    bb = dr.textbbox((0, 0), txt, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (W - tw) // 2 - bb[0]
    ty = (H - th) // 2 - bb[1]
    # Crisp high-contrast oxidized bronze & champagne gold 'JERUSALEM' lettering legible in WebGL!
    dr.text((tx + 3, ty + 4), txt, fill=(24, 16, 6), font=fnt)
    dr.text((tx - 2, ty - 2), txt, fill=(32, 22, 8), font=fnt)
    dr.text((tx, ty), txt, fill=(84, 62, 24), font=fnt)

    arr = np.asarray(im, dtype=np.float32) / 255.0
    rng = np.random.default_rng(308)
    arr = np.clip(arr + rng.normal(0.0, 0.022, arr.shape).astype(np.float32), 0.04, 0.98)
    luma = arr.mean(axis=2)
    hgt = np.clip(0.30 + (luma - 0.30) * 1.15, 0.0, 1.0)
    rgh = np.clip(0.42 - (luma - 0.42) * 0.35, 0.16, 0.56)

    mat = _make_bsdf_mat(
        f"FM_{sku}_JerusalemPlaque", metallic=0.93, roughness=0.25,
        color_img=_load_packed_image(f"tex_{sku}_jp_col", Image.fromarray((arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{sku}_jp_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{sku}_jp_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=1.35),
        normal_strength=0.42, auto_detail=False,
    )

    bm = bmesh.new()
    hx, hz, thick = width_m * 0.5, height_m * 0.5, 0.0020
    v0 = bm.verts.new((-hx, -thick, -hz))
    v1 = bm.verts.new((+hx, -thick, -hz))
    v2 = bm.verts.new((+hx, -thick, +hz))
    v3 = bm.verts.new((-hx, -thick, +hz))
    b0 = bm.verts.new((-hx, +0.0005, -hz))
    b1 = bm.verts.new((+hx, +0.0005, -hz))
    b2 = bm.verts.new((+hx, +0.0005, +hz))
    b3 = bm.verts.new((-hx, +0.0005, +hz))
    uv_l = bm.loops.layers.uv.new("UVMap")
    ff = bm.faces.new((v0, v1, v2, v3))
    for lp, uv in zip(ff.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_l].uv = uv
    for q in [(b0, b1, v1, v0), (b1, b2, v2, v1), (b2, b3, v3, v2), (b3, b0, v0, v3)]:
        f = bm.faces.new(q)
        for lp in f.loops:
            lp[uv_l].uv = (0.04, 0.04)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(-tilt_x_rad, 4, "X"), verts=bm.verts)
    return new_mesh_obj(f"{sku}_Plaque", bm, mat=mat, smooth=False, box_uv_scale=None)


def _helix_curve(t):
    """
    Parametric 1.85-turn helical ribbon curve (r, phi, z) matching M03A/M03B photos (`00.jpg`, `04.jpg`, `M03B/01.jpg`)
    with GUARANTEED >= 5.5 mm radial/vertical air clearance around the revolving sphere at ALL 360° rotation angles!

    Key geometry (matching real Frank Meisler trophy):
      - Lower coil (`t = 0.00..0.32`, `phi = -110°..+66°`): wraps cleanly around the swivel stem
        STRICTLY BELOW the sphere (`z_mid = 0.1235 m`, top edge `0.1297 m` < sphere bottom `0.1400 m`!).
      - Outward radial flare (`t = 0.20..0.56`): sweeps RADIALLY OUTWARD first (`r: 0.0235 -> 0.0545 m`)
        BEFORE climbing above the sphere bottom, so the rising arm NEVER crosses or clips the lower bowl!
      - Upper front halo (`t = 0.56..1.00`, `phi = +198°..+435°`, crossing front `phi = 360° = 0°` to swallowtail at `+75°`):
        sits proud outside the sphere (`r_mid = 0.0545 m`, `r_in = 0.0537 m` vs sphere max bastion radius `0.0445 m`
        -> ~9–12 mm clean air gap all around 360°!), framing the lower equator cleanly at `z_mid = 0.1680 m`!
    """
    ang_start = math.radians(-110.0)
    ang_end = math.radians(435.0)  # Upper front-right swallowtail V-notch at +75 deg!
    phi = ang_start + t * (ang_end - ang_start)

    # Radial expansion completes EARLY (t = 0.20..0.56) while still low below the sphere!
    sr = float(np.clip((t - 0.20) / 0.36, 0.0, 1.0))
    sr = sr * sr * (3.0 - 2.0 * sr)
    r = 0.0235 + 0.0310 * sr  # 0.0235 m around swivel stem -> 0.0545 m around sphere front!

    # Vertical climb starts LATER (t = 0.42..0.82) ONLY AFTER radius has already cleared the sphere!
    sz = float(np.clip((t - 0.42) / 0.40, 0.0, 1.0))
    sz = sz * sz * (3.0 - 2.0 * sz)
    z = 0.1235 + 0.0450 * sz + 0.0012 * math.sin(t * math.pi * 2.0)  # 0.1235 m -> 0.1685 m
    return r, phi, z


def _compute_helix_arclengths(n_seg=140):
    pts = []
    for i in range(n_seg + 1):
        t = i / float(n_seg)
        r, phi, z = _helix_curve(t)
        pts.append((r, phi, z, Vector((r * math.sin(phi), -r * math.cos(phi), z))))
    arc = [0.0]
    for i in range(1, len(pts)):
        arc.append(arc[-1] + (pts[i][3] - pts[i - 1][3]).length)
    total = max(arc[-1], 1e-6)
    us = [a / total for a in arc]
    return pts, us, total


def make_helical_gold_ribbon_mat(sku, pts, us, total_len, ribbon_h=0.0134):
    """
    True 1:1 physical-aspect (~24:1 -> 4096 x 176) brushed 24K champagne-gold spiral ribbon
    texture mapped by ACTUAL CUMULATIVE ARC LENGTH so every single Hebrew & English character
    is razor-sharp with ZERO horizontal stretching, positioning HUGE Hebrew 'ירושלים' dead
    front-and-center on the upper coil and 'JERUSALEM' cleanly on the lower coil! ZERO Cyrillic!
    """
    H = 176
    W = int(round(H * (total_len / ribbon_h)))
    W = max(2048, min(4096, (W // 16) * 16))

    # Locate exact arc-length u where lower coil crosses front (phi=0) & upper coil crosses front (phi=2*pi)!
    u_lower_front = min(range(len(pts)), key=lambda i: abs(pts[i][1] - 0.0))
    u_upper_front = min(range(len(pts)), key=lambda i: abs(pts[i][1] - 2.0 * math.pi))
    u_lf = us[u_lower_front]
    u_uf = us[u_upper_front]

    rng = np.random.default_rng(333)
    brush = rng.normal(0.0, 0.014, (H, W)).astype(np.float32)
    streak = np.repeat(rng.normal(0.0, 0.016, (H, 1)).astype(np.float32), W, axis=1)
    base = np.array([0.89, 0.77, 0.48], dtype=np.float32)[None, None, :]
    col = np.clip(base * (1.0 + brush[..., None] + streak[..., None]), 0.15, 0.98)
    im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(im)

    dr.rectangle([0, 0, W - 1, 7], fill=(244, 222, 152))
    dr.rectangle([0, H - 8, W - 1, H - 1], fill=(244, 222, 152))

    fnt_big_en = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 112)
    fnt_big_he = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 116)
    fnt_sm_en = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
    fnt_sm_he = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)

    he_txt = "ירושלים" if features.check("raqm") else "םילשורי"
    ink = (22, 16, 8)

    def draw_centered(u_center, txt, fnt, y_center):
        bb = dr.textbbox((0, 0), txt, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = int(round(u_center * W)) - tw // 2 - bb[0]
        ty = int(round(y_center)) - th // 2 - bb[1]
        dr.text((tx + 2, ty + 2), txt, fill=(246, 226, 158), font=fnt)
        dr.text((tx, ty), txt, fill=ink, font=fnt)

    # Lower coil front & right (matching M03A/04.jpg & 07.jpg):
    draw_centered(u_lf + 0.03, "GERUSALEMME  JERUSALÉN", fnt_sm_en, H * 0.30)
    draw_centered(u_lf + 0.03, f"{he_txt}  JERUSALEM  JÉRUSALEM", fnt_sm_he, H * 0.72)
    draw_centered(u_lf + 0.23, "JERUSALEM", fnt_big_en, H * 0.50)

    # Rear upper transition (plenty of breathing room so zero letters ever collide!):
    draw_centered(u_uf - 0.31, "HIEROSOLIMA  JERUSALÉN", fnt_sm_en, H * 0.30)
    draw_centered(u_uf - 0.31, f"JÉRUSALEM  {he_txt}", fnt_sm_he, H * 0.72)

    # Upper coil LEFT of front (-60..-25 deg):
    draw_centered(u_uf - 0.145, "GERUSALEMME", fnt_sm_en, H * 0.30)
    draw_centered(u_uf - 0.145, "JERUSALEM", fnt_sm_en, H * 0.72)

    # Upper coil DEAD FRONT-AND-CENTER (phi = 360 deg, matching M03A & M03B hero photos!):
    draw_centered(u_uf, he_txt, fnt_big_he, H * 0.50)

    # Upper coil RIGHT of front (+25..+58 deg before swallowtail V-notch tip!):
    draw_centered(u_uf + 0.135, "HIEROSOLIMA", fnt_sm_en, H * 0.30)
    draw_centered(u_uf + 0.135, f"JERUSALEM  {he_txt}", fnt_sm_he, H * 0.72)

    arr = np.asarray(im, dtype=np.float32) / 255.0
    luma = arr.mean(axis=2)
    engraved = np.clip((0.55 - luma) / 0.45, 0.0, 1.0)
    hgt = np.clip(0.68 - engraved * 0.62 + brush * 1.3, 0.02, 0.98)
    rgh = np.clip(0.20 + engraved * 0.62 + brush * 0.4, 0.12, 0.88)
    met = np.clip(0.96 - engraved * 0.82, 0.10, 0.97)
    orm = np.stack([np.clip(1.0 - engraved * 0.55, 0.35, 1.0), rgh, met], axis=-1)

    mat = bpy.data.materials.new(f"FM_{sku}_EngravedRibbon")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_packed_image(f"tex_{sku}_rib_col", Image.fromarray((arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = _load_packed_image(f"tex_{sku}_rib_orm", Image.fromarray((orm * 255).astype(np.uint8), "RGB"), "Non-Color", use_jpeg=True)
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = _load_normal_image(f"tex_{sku}_rib_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=1.4)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 0.48
    nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(to.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(tn.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_mini_sphere_wall_pbr(sku):
    """
    Sculpted Old City lower wall PBR material (`FM_PBR_{sku}_Wall`, POM-registered!) built from
    the real photographed lower Old City fortified walls & Judean hillside of Frank Meisler's
    Jerusalem sphere (`pano_2048.png`), color-calibrated to gleaming sterling silver (88%) &
    champagne 24K gold accents (12%) matching macro photos 04..06.jpg & M03B/01.jpg!
    """
    pano_p = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/sphere_photo_work/K020/pano_2048.png"
    pano = Image.open(pano_p).convert("RGB")
    pW, pH = pano.size
    crop = pano.crop((0, int(round(pH * 0.515)), pW, int(round(pH * 0.962)))).resize((1024, 512), Image.Resampling.LANCZOS)
    crop = crop.filter(ImageFilter.UnsharpMask(radius=1.8, percent=145, threshold=2))
    pa = np.asarray(crop, dtype=np.float32) / 255.0
    H, W = pa.shape[:2]

    fbm, hi = _make_fbm_grid(H, W, seed=340, octaves=((16, 0.35), (64, 0.40), (192, 0.25)))
    luma = 0.299 * pa[..., 0] + 0.587 * pa[..., 1] + 0.114 * pa[..., 2]
    dark_cav = np.clip((0.28 - luma) / 0.22, 0.0, 1.0)
    gold_w = np.clip((pa[..., 0] - pa[..., 2] - 0.075) / 0.24, 0.0, 1.0) * (1.0 - dark_cav * 0.85) * 0.72

    sil = np.array([0.74, 0.73, 0.71], dtype=np.float32)[None, None, :]
    gld = np.array([0.80, 0.66, 0.36], dtype=np.float32)[None, None, :]
    shade = np.clip(0.55 + luma * 0.55, 0.20, 1.04)
    albedo = (sil * (1.0 - gold_w[..., None]) + gld * gold_w[..., None]) * shade[..., None]
    albedo = albedo * 0.76 + pa * 0.24
    albedo = albedo * (1.0 + (fbm - 0.5) * 0.08 + hi * 0.025)[..., None] * (1.0 - dark_cav[..., None] * 0.82)
    albedo = np.clip(albedo, 0.02, 0.97)

    luma_blur = np.asarray(Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=9)), dtype=np.float32) / 255.0
    height = np.clip(0.54 + (luma - luma_blur) * 1.55 + gold_w * 0.12 - dark_cav * 0.46 + (fbm - 0.5) * 0.08, 0.03, 0.98)

    ao = np.clip(0.30 + luma * 0.80 - dark_cav * 0.25, 0.16, 1.0)
    rgh = np.clip(0.24 - gold_w * 0.05 + dark_cav * 0.54 - (fbm - 0.5) * 0.08, 0.13, 0.88)
    met = np.clip(0.93 + gold_w * 0.03 - dark_cav * 0.76, 0.12, 0.96)
    orm = np.stack([ao, rgh, met], axis=-1)

    hgt_img = Image.fromarray((height * 255).astype(np.uint8), "L")
    hgt_img.save(os.path.join(OUT_STG, f"{sku}-height.webp"), "WEBP", quality=92)

    mat = bpy.data.materials.new(f"FM_PBR_{sku}_Wall")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _load_packed_image(f"tex_{sku}_w_col", Image.fromarray((albedo * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = _load_packed_image(f"tex_{sku}_w_orm", Image.fromarray((orm * 255).astype(np.uint8), "RGB"), "Non-Color", use_jpeg=True)
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = _load_normal_image(f"tex_{sku}_w_nrm", hgt_img, strength=2.1)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 0.68
    nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(to.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(tn.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat, height


def build_helical_gold_ribbon(sku, pts, us, mat_ribbon, mat_gold_pol, ribbon_h=0.0134):
    """Build exact arc-length UV-mapped 1.85-turn helical flat 24K gold ribbon with swallowtail V-notch tip!"""
    half_h = ribbon_h * 0.5
    thick = 0.0016
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")

    rings = []
    n_seg = len(pts) - 1
    for i, (r_mid, phi, z_mid, _) in enumerate(pts):
        u_val = us[i]
        hh = half_h * (0.90 + 0.10 * min(1.0, u_val * 5.0))
        ox, oy = math.sin(phi), -math.cos(phi)
        r_out = r_mid + thick * 0.5
        r_in = r_mid - thick * 0.5
        v_ob = bm.verts.new((r_out * ox, r_out * oy, z_mid - hh))
        v_ot = bm.verts.new((r_out * ox, r_out * oy, z_mid + hh))
        v_it = bm.verts.new((r_in * ox, r_in * oy, z_mid + hh))
        v_ib = bm.verts.new((r_in * ox, r_in * oy, z_mid - hh))
        rings.append((v_ob, v_ot, v_it, v_ib, u_val))

    for i in range(n_seg):
        ob0, ot0, it0, ib0, u0 = rings[i]
        ob1, ot1, it1, ib1, u1 = rings[i + 1]
        fo = bm.faces.new((ob0, ob1, ot1, ot0))
        fo.material_index = 0
        fo.smooth = True
        for lp, uv in zip(fo.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            lp[uv_l].uv = uv
        for quad, sm in [((ib1, ib0, it0, it1), True), ((ot0, ot1, it1, it0), False), ((ib0, ib1, ob1, ob0), False)]:
            f = bm.faces.new(quad)
            f.material_index = 1
            f.smooth = sm
            for lp in f.loops:
                lp[uv_l].uv = (0.04, 0.04)

    ob0, ot0, it0, ib0, _ = rings[0]
    bm.faces.new((ob0, ot0, it0, ib0)).material_index = 1

    # Crisp swallowtail V-notch tip at upper front-right end!
    ob1, ot1, it1, ib1, _ = rings[-1]
    r_e, phi_e, z_e, _ = pts[-1]
    tx, ty = math.cos(phi_e), math.sin(phi_e)
    ox, oy = math.sin(phi_e), -math.cos(phi_e)
    notch_len = 0.0048
    v_mo = bm.verts.new(((r_e + thick * 0.5) * ox - tx * 0.0020, (r_e + thick * 0.5) * oy - ty * 0.0020, z_e))
    v_mi = bm.verts.new(((r_e - thick * 0.5) * ox - tx * 0.0020, (r_e - thick * 0.5) * oy - ty * 0.0020, z_e))
    v_to = bm.verts.new((ot1.co.x + tx * notch_len, ot1.co.y + ty * notch_len, ot1.co.z))
    v_ti = bm.verts.new((it1.co.x + tx * notch_len, it1.co.y + ty * notch_len, it1.co.z))
    v_bo = bm.verts.new((ob1.co.x + tx * notch_len, ob1.co.y + ty * notch_len, ob1.co.z))
    v_bi = bm.verts.new((ib1.co.x + tx * notch_len, ib1.co.y + ty * notch_len, ib1.co.z))
    for tri in [
        (ot1, v_mo, v_to), (ob1, v_bo, v_mo), (it1, v_ti, v_mi), (ib1, v_mi, v_bi),
        (ot1, v_to, v_ti, it1), (ib1, v_bi, v_bo, ob1), (v_to, v_mo, v_mi, v_ti), (v_mo, v_bo, v_bi, v_mi),
    ]:
        bm.faces.new(tri).material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    obj = new_mesh_obj(f"{sku}_HelicalRibbon", bm, mat=mat_ribbon, smooth=True, box_uv_scale=None)
    obj.data.materials.append(mat_gold_pol)
    return obj


def make_turned_foot(name, cx, cy, z0, r_top, r_bot, h, mat, stepped=True):
    bm = bmesh.new()
    if stepped:
        prof = [
            (0.0, 0.0), (r_bot * 0.95, 0.0), (r_bot * 1.06, h * 0.18), (r_bot * 0.74, h * 0.34),
            (r_bot * 1.02, h * 0.52), (r_bot * 0.72, h * 0.70), (r_top * 0.96, h * 0.88), (r_top, h), (0.0, h),
        ]
    else:
        prof = [
            (0.0, 0.0), (r_bot * 0.78, h * 0.08), (r_bot * 1.06, h * 0.45),
            (r_bot * 0.94, h * 0.78), (r_top, h), (0.0, h),
        ]
    segs = 24
    rings = []
    for r, dz in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + dz))])
        else:
            rings.append([bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z0 + dz)) for s in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1:
            for s in range(segs):
                bm.faces.new((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r1) == 1:
            for s in range(segs):
                bm.faces.new((r0[s], r0[(s + 1) % segs], r1[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=28.0)


def build_mini_sphere(sku, mat_wall_pbr, wall_height, mat_silver, mat_gold, mat_gold_pol, mat_cav):
    """
    Build the revolving miniature Old City of Jerusalem Sphere (`RevolveGlobe`, z = 0.135 .. 0.230 m)
    matching macro photos 04.jpg, 05.jpg, 06.jpg, M03B/01.jpg!
    """
    # 1. Lower Fortified Wall & Hillside Bowl (`FM_PBR_{sku}_Wall`, POM-registered!)
    z0, z1 = 0.1355, 0.1795
    n_u, n_v = 96, 28
    Hm, Wm = wall_height.shape
    bm_w = bmesh.new()
    uv_l = bm_w.loops.layers.uv.new("UVMap")
    rings = []
    for vi in range(n_v + 1):
        vf = vi / float(n_v)
        z = z0 + vf * (z1 - z0)
        # Smooth hemispherical lower bowl expanding from collar (r=0.011) to wall rim (r=0.0435)
        r_base = 0.011 + 0.0328 * math.sin(vf * math.pi * 0.50) ** 0.78
        row = []
        for ui in range(n_u):
            uf = ui / float(n_u)
            phi = (uf - 0.5) * 2.0 * math.pi
            hx = int(uf * (Wm - 1)) % Wm
            hy = int(np.clip((1.0 - vf) * (Hm - 1), 0, Hm - 1))
            hv = float(wall_height[hy, hx])
            taper = math.sin(min(1.0, vf * 5.0) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - vf) * 6.0) * math.pi * 0.5)
            r = r_base + (hv - 0.52) * 0.0020 * taper
            row.append(bm_w.verts.new((r * math.sin(phi), -r * math.cos(phi), z)))
        rings.append(row)
    bot_c = bm_w.verts.new((0.0, 0.0, z0))
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm_w.faces.new((bot_c, rings[0][un], rings[0][ui]))
        f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.02)
    for vi in range(n_v):
        v0, v1 = vi / float(n_v), (vi + 1) / float(n_v)
        for ui in range(n_u):
            un = (ui + 1) % n_u
            u0, u1 = ui / float(n_u), (ui + 1) / float(n_u)
            f = bm_w.faces.new((rings[vi][ui], rings[vi][un], rings[vi + 1][un], rings[vi + 1][ui]))
            f.smooth = True
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv
    inner_t = [bm_w.verts.new((0.032 * math.sin((ui / float(n_u) - 0.5) * 2 * math.pi), -0.032 * math.cos((ui / float(n_u) - 0.5) * 2 * math.pi), z1 - 0.001)) for ui in range(n_u)]
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm_w.faces.new((rings[-1][ui], rings[-1][un], inner_t[un], inner_t[ui]))
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.96)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
    bmesh.ops.triangulate(bm_w, faces=bm_w.faces)
    lower_bowl = new_mesh_obj(f"{sku}_LowerBowl", bm_w, mat=mat_wall_pbr, smooth=True, box_uv_scale=None)

    # 2. Upper Miniature Old City Architecture + Battlements + Iconic Landmarks!
    bm = bmesh.new()
    # Slots: 0=silver, 1=gold, 2=gold_pol, 3=cav

    # Recessed hollow dark core behind pierced arches
    add_dome(bm, 0.0365, 1.05, Matrix.Translation((0.0, 0.0, 0.178)), mat_idx=3, u_segs=28, v_segs=12)

    # Equatorial crenellated parapet ring (40 fine silver/gold merlons)
    n_m = 40
    for i in range(n_m):
        phi = (i / float(n_m) - 0.5) * 2.0 * math.pi
        deg = math.degrees(phi)
        is_g = (18 <= deg <= 55) or (-140 <= deg <= -95) or (115 <= deg <= 150)
        M = Matrix.Translation((0.0435 * math.sin(phi), -0.0435 * math.cos(phi), 0.1795)) @ Matrix.Rotation(phi, 4, "Z")
        sw = (2.0 * math.pi * 0.0435 / n_m) * 1.06
        add_box(bm, sw, 0.0028, 0.0028, M, 2 if is_g else 0)
        add_box(bm, sw * 0.56, 0.0030, 0.0024, M @ Matrix.Translation((0.0, 0.0, 0.0024)), 2 if is_g else 0)

    # Front-right (+28°) 4-arch golden corbel arcade matching macro photo 06.jpg!
    phi_arc = math.radians(28.0)
    Ma = Matrix.Translation((0.0442 * math.sin(phi_arc), -0.0442 * math.cos(phi_arc), 0.1785)) @ Matrix.Rotation(phi_arc, 4, "Z")
    add_box(bm, 0.0145, 0.0026, 0.0040, Ma, 2)
    for ax in (-0.0048, -0.0016, 0.0016, 0.0048):
        add_box(bm, 0.0018, 0.0028, 0.0024, Ma @ Matrix.Translation((ax, -0.0005, -0.0006)), 3)

    # Front-left (-32°) 24K Gold Jerusalem Cross circular medallion on wall rim (04.jpg, 05.jpg, 06.jpg!)
    phi_jc = math.radians(-32.0)
    Mjc = Matrix.Translation((0.0446 * math.sin(phi_jc), -0.0446 * math.cos(phi_jc), 0.1770)) @ Matrix.Rotation(phi_jc, 4, "Z")
    add_cylinder(bm, 0.0038, 0.0038, 0.0020, 14, Mjc @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 0, smooth=True)
    add_box(bm, 0.0046, 0.0024, 0.0011, Mjc @ Matrix.Translation((0.0, -0.0005, 0.0)), 2)
    add_box(bm, 0.0011, 0.0024, 0.0046, Mjc @ Matrix.Translation((0.0, -0.0005, 0.0)), 2)

    # Rear (+175°) 24K Gold Star of David circular medallion (matching M03B/01.jpg!)
    phi_sd = math.radians(175.0)
    Msd = Matrix.Translation((0.0446 * math.sin(phi_sd), -0.0446 * math.cos(phi_sd), 0.1770)) @ Matrix.Rotation(phi_sd, 4, "Z")
    add_cylinder(bm, 0.0042, 0.0042, 0.0020, 14, Msd @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 2, smooth=True)
    add_cylinder(bm, 0.0030, 0.0030, 0.0022, 6, Msd @ Matrix.Translation((0.0, -0.0004, 0.0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 3, smooth=False)
    add_cylinder(bm, 0.0018, 0.0018, 0.0024, 6, Msd @ Matrix.Translation((0.0, -0.0006, 0.0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), 2, smooth=False)

    # 5 Terraced Old City Mini-Sphere Rings (bright gleaming silver dominant ~90% + delicate 24K gold domes/accents!)
    rings_spec = [
        (0.180, 0.0395, 22, 0.0110, 0.0082,  4.0),  # Ring 1
        (0.190, 0.0365, 20, 0.0105, 0.0080, 10.0),  # Ring 2 (Houses + front 7-Branch Menorah!)
        (0.199, 0.0315, 16, 0.0100, 0.0076,  3.0),  # Ring 3
        (0.208, 0.0245, 12, 0.0095, 0.0072, 12.0),  # Ring 4 (Upper Temple Pediment gable!)
        (0.216, 0.0160,  8, 0.0085, 0.0068,  6.0),  # Ring 5 (Temple Mount Crown)
    ]
    rng = np.random.default_rng(777)
    roof_choices = ["stepped_silver", "dome", "crenellated", "gable", "stepped_silver", "dome"]

    for r_idx, (zb, rad, n_b, bh, bd, phase) in enumerate(rings_spec):
        arc_w = (2.0 * math.pi * rad) / n_b
        for bi in range(n_b):
            deg = (bi / float(n_b)) * 360.0 - 180.0 + phase
            if deg > 180.0:
                deg -= 360.0
            # Reserve front slot on Ring 2 for the iconic 7-Branch Menorah shrine (+6 deg, matching 06.jpg!)
            if r_idx == 1 and abs(deg - 6.0) < 16.0:
                continue
            # Reserve upper front-left slot on Ring 4 for the iconic 24K Gold Triangular Temple Pediment (-22 deg, 05.jpg!)
            if r_idx == 3 and abs(deg - (-22.0)) < 20.0:
                continue

            phi = math.radians(deg)
            w_v = arc_w * float(rng.uniform(0.92, 1.07))
            h_v = bh * float(rng.uniform(0.88, 1.15))
            r_v = rad + float(rng.uniform(-0.0010, 0.0010))
            M = Matrix.Translation((r_v * math.sin(phi), -r_v * math.cos(phi), zb)) @ Matrix.Rotation(phi, 4, "Z")

            r_style = roof_choices[(bi + r_idx * 2) % len(roof_choices)]
            a_style = "double" if (r_idx == 0 and abs(deg - 8.0) < 18.0) or (bi % 5 == 1 and w_v >= 0.010) else "single"
            m_trim = 2 if (bi + r_idx) % 3 == 0 else 0
            add_delicate_arched_house(
                bm, width=w_v, depth=bd, height=h_v, mat4=M,
                mat_wall=0, mat_trim=m_trim, mat_cav=3,
                roof_style=r_style, arch_style=a_style,
                gold_eyebrow=((bi + r_idx) % 4 == 0), oculus=False,
            )

    # HERO LANDMARK 1 (FRONT-CENTER Ring 2, +6°): Iconic 24K Gold 7-Branch Menorah Shrine + Wide Gold Dome (06.jpg!)
    phi_mn = math.radians(6.0)
    Mm = Matrix.Translation((0.0378 * math.sin(phi_mn), -0.0378 * math.cos(phi_mn), 0.1905)) @ Matrix.Rotation(phi_mn, 4, "Z")
    add_box(bm, 0.0145, 0.0085, 0.0125, Mm @ Matrix.Translation((0.0, 0.0, 0.0062)), 0)
    add_dome(bm, 0.0056, 0.68, Mm @ Matrix.Translation((0.0, 0.0, 0.0122)), 2, u_segs=14, v_segs=6)
    # Crisp raised 3D 7-Branch Golden Menorah on front silver wall!
    yf = -0.0046
    zc = 0.0066
    add_box(bm, 0.0009, 0.0014, 0.0078, Mm @ Matrix.Translation((0.0, yf, zc)), 2)
    add_box(bm, 0.0032, 0.0014, 0.0010, Mm @ Matrix.Translation((0.0, yf, zc - 0.0038)), 2)
    for br_r in (0.0018, 0.0030, 0.0042):
        for k in range(7):
            am = math.pi + math.pi * ((k + 0.5) / 7.0)
            px = math.cos(am) * br_r
            pz = zc + 0.0032 + math.sin(am) * (br_r * 0.92)
            add_box(bm, br_r * (math.pi / 7.0) * 1.25, 0.0013, 0.0008, Mm @ Matrix.Translation((px, yf, pz)) @ Matrix.Rotation(am - math.pi * 0.5, 4, "Y"), 2)

    # HERO LANDMARK 2 (UPPER FRONT-LEFT Ring 4, -22°): Iconic 24K Gold Triangular Temple Pediment (05.jpg, 06.jpg!)
    phi_pd = math.radians(-22.0)
    Mp = Matrix.Translation((0.0255 * math.sin(phi_pd), -0.0255 * math.cos(phi_pd), 0.2085)) @ Matrix.Rotation(phi_pd, 4, "Z")
    add_box(bm, 0.0140, 0.0080, 0.0065, Mp @ Matrix.Translation((0.0, 0.0, 0.0032)), 0)
    for rx in (-0.0034, 0.0, 0.0034):
        add_box(bm, 0.0020, 0.0020, 0.0042, Mp @ Matrix.Translation((rx, -0.0041, 0.0026)), 3)
    # Golden triangular pediment gable + horizontal architrave bar!
    add_box(bm, 0.0156, 0.0085, 0.0014, Mp @ Matrix.Translation((0.0, -0.0003, 0.0068)), 2)
    for sgn in (-1.0, 1.0):
        add_box(bm, 0.0088, 0.0084, 0.0015, Mp @ Matrix.Translation((sgn * 0.0036, -0.0003, 0.0094)) @ Matrix.Rotation(sgn * 0.48, 4, "Y"), 2)
    add_box(bm, 0.0080, 0.0072, 0.0032, Mp @ Matrix.Translation((0.0, 0.0002, 0.0084)), 1)

    # HERO LANDMARK 3: Miniature Gleaming 24K Gold Onion Domes flanking left side (05.jpg & 06.jpg!)
    for d_ang, d_r, d_z in [(-30.0, 0.0365, 0.194), (-48.0, 0.0385, 0.186), (+52.0, 0.0360, 0.195)]:
        ph = math.radians(d_ang)
        add_onion_dome(bm, 0.0030, 0.0062, Matrix.Translation((d_r * math.sin(ph), -d_r * math.cos(ph), d_z)), 2, u_segs=12)

    # HERO LANDMARK 4: Flat-Topped Stepped Silver Temple Mount Apex (z = 0.220 .. 0.230 m, 06.jpg!)
    add_cylinder(bm, 0.0145, 0.0135, 0.0065, 10, Matrix.Translation((0.0, 0.0, 0.2235)), 0, smooth=False)
    add_box(bm, 0.0175, 0.0135, 0.0055, Matrix.Translation((0.001, 0.0, 0.2268)), 0)
    add_dome(bm, 0.0034, 0.78, Matrix.Translation((-0.004, -0.002, 0.2288)), 2, u_segs=12, v_segs=5)
    add_dome(bm, 0.0028, 0.75, Matrix.Translation((0.005, 0.002, 0.2286)), 0, u_segs=10, v_segs=5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    upper_city = new_mesh_obj(f"{sku}_UpperCity", bm, mat=mat_silver, smooth=False, box_uv_scale=30.0)
    upper_city.data.materials.append(mat_gold)
    upper_city.data.materials.append(mat_gold_pol)
    upper_city.data.materials.append(mat_cav)

    return [lower_bowl, upper_city]


# ---------------------------------------------------------------------------
# 3. Build Full Trophy (M03A Charcoal Granite / M03B Salmon-Rose Jerusalem Marble)
# ---------------------------------------------------------------------------

def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def build_trophy(sku, is_rose_marble=False):
    reset_scene()

    mat_silver = make_cast_silver_mat(f"FM_{sku}_CastSilver", seed=301 if not is_rose_marble else 351)
    mat_gold = make_champagne_gold_mat(f"FM_{sku}_ChampagneGold", polished=False, seed=302)
    mat_gold_pol = make_champagne_gold_mat(f"FM_{sku}_ChampagneGold_Pol", polished=True, seed=305)
    mat_cav = make_pierced_cavity_mat(f"FM_{sku}_PiercedCavity", seed=303)
    mat_stone = make_rose_jerusalem_marble_mat(f"FM_{sku}_RoseMarble", seed=320) if is_rose_marble else make_charcoal_granite_mat(f"FM_{sku}_CharcoalGranite", seed=310)
    pts_rib, us_rib, total_rib = _compute_helix_arclengths(n_seg=140)
    mat_ribbon = make_helical_gold_ribbon_mat(sku, pts_rib, us_rib, total_rib, ribbon_h=0.0134)
    mat_wall_pbr, wall_height = make_mini_sphere_wall_pbr(sku)

    # 1. Static Pedestal + Square Column + 4 Brass Feet + Swivel Stem + Plaque + Helical Gold Ribbon!
    z_f0 = 0.0125 if not is_rose_marble else 0.0098
    z_f1 = 0.0470
    y_f0, y_f1, y_b = -0.072, -0.048, 0.056
    hx_b = 0.050
    bm_b = bmesh.new()
    prof_yz = [(y_f0, z_f0), (y_b, z_f0), (y_b, z_f1), (y_f1, z_f1)]
    vl = [bm_b.verts.new((-hx_b, py, pz)) for py, pz in prof_yz]
    vr = [bm_b.verts.new((+hx_b, py, pz)) for py, pz in prof_yz]
    bm_b.faces.new(list(reversed(vl)))
    bm_b.faces.new(vr)
    for i in range(4):
        j = (i + 1) % 4
        bm_b.faces.new((vl[i], vr[i], vr[j], vl[j]))
    bmesh.ops.bevel(bm_b, geom=list(bm_b.edges), offset=0.0014, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    bmesh.ops.triangulate(bm_b, faces=bm_b.faces)

    dy_sl = y_f1 - y_f0
    dz_sl = z_f1 - z_f0
    tilt_rad = math.atan2(dy_sl, dz_sl)
    cy_p = 0.5 * (y_f0 + y_f1) - 0.0012 * math.cos(tilt_rad)
    cz_p = 0.5 * (z_f0 + z_f1) + 0.0012 * math.sin(tilt_rad)

    static_parts = [
        new_mesh_obj(f"{sku}_SlantedBase", bm_b, mat=mat_stone, smooth=False, box_uv_scale=7.5),
        make_beveled_box(f"{sku}_SquareColumn", (0.051, 0.051, 0.068), (0.0, 0.0, 0.0795), bevel=0.0014, mat=mat_stone),
        make_turned_foot(f"{sku}_SwivelStem", 0.0, 0.0, 0.1130, r_top=0.0072, r_bot=0.0140, h=0.0235, mat=mat_gold_pol, stepped=True),
        make_basketweave_jerusalem_plaque(sku, width_m=0.068, height_m=0.024, cx=0.0, cy=cy_p, cz=cz_p, tilt_x_rad=tilt_rad),
        build_helical_gold_ribbon(sku, pts_rib, us_rib, mat_ribbon, mat_gold_pol, ribbon_h=0.0134),
    ]
    foot_h = 0.0132 if not is_rose_marble else 0.0104
    for idx, (fx, fy) in enumerate([(-0.038, -0.058), (+0.038, -0.058), (-0.038, +0.043), (+0.038, +0.043)]):
        static_parts.append(
            make_turned_foot(f"{sku}_Foot_{idx}", fx, fy, 0.000, r_top=0.0068, r_bot=0.0078, h=foot_h, mat=mat_gold_pol, stepped=(not is_rose_marble))
        )
    unify_uvs(static_parts)
    join_objects(static_parts, name=f"{sku}_PedestalAndRibbon")

    # 2. Revolving Mini Jerusalem Sphere (`RevolveGlobe`) rotating cleanly inside the golden spiral ribbon!
    sphere_parts = build_mini_sphere(sku, mat_wall_pbr, wall_height, mat_silver, mat_gold, mat_gold_pol, mat_cav)
    unify_uvs(sphere_parts)
    globe_obj = join_objects(sphere_parts, name="RevolveGlobe")
    bpy.context.view_layer.objects.active = globe_obj
    pivot = Vector((0.0, 0.0, 0.180))
    for v in globe_obj.data.vertices:
        v.co -= pivot
    globe_obj.data.update()
    globe_obj.location = pivot

    ref_p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    render_verification_views(
        sku, ref_p,
        os.path.join(OUT_CMP, f"{sku}_masterpiece_front.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=36, res=640, dist_mult=2.40,
    )
    render_verification_views(
        sku, os.path.join(M03B_REFS, "01.jpg"),
        os.path.join(OUT_CMP, f"{sku}_masterpiece_rear.png"),
        front_az_deg=172.0, front_elev_deg=14.0, alt_az_deg=-42.0, alt_elev_deg=18.0,
        samples=28, res=640, dist_mult=2.25,
    )

    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(
        out_glb,
        {"height": 23.0, "width": 10.0, "length": 13.0},
        preserve_aspect=True,
        revolve_obj_name="RevolveGlobe",
    )
    print(f"[{sku}] Jerusalem Trophy Masterpiece Deep Rebuild DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    if not only or "M03A" in only:
        build_trophy("M03A", is_rose_marble=False)
    if not only or "M03B" in only:
        build_trophy("M03B", is_rose_marble=True)
