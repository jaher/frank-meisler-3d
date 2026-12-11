#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Jerusalem Room (8 pieces):
  Part A — 5 Remaining Flagship Jerusalem Spheres (Revolving `RevolveGlobe` + Photo-Calibrated POM Lower Walls
           + Multi-Ring Architectural Old City Upper Hemisphere + Exact Nero Assoluto Hex Pedestals):
    1. K020-2  LARGE BRONZE JERUSALEM SPHERE ($28,300, 45x35x35 cm) — 4-tier hex Nero Assoluto granite,
               9-ring dark chestnut antique bronze Old City dome + burnished bronze highlights, floating gold sig.
    2. K010    MEDIUM JERUSALEM SPHERE ($11,600, 32x23x23 cm) — 3-tier hex Nero Assoluto granite,
               8-ring sterling silver & champagne 24K gold Old City dome, floating gold sig.
    3. K150    THATCHER JERUSALEM SPHERE ($7,230, 26x15x14 cm) — 3-tier tall-neck hex Nero Assoluto granite,
               7-ring silver & gold Old City dome with front 7-Branch Menorah & Triangular Temple Pediment, floating gold sig.
    4. K200    MINI JERUSALEM SPHERE ($5,000, 22x14x12 cm) — 3-tier tall-neck hex Nero Assoluto granite,
               6-ring intimate sterling silver & champagne gold Old City dome + flanking minarets, floating gold sig.
    5. K200-2  MINI JERUSALEM SPHERE – BRONZE ($6,100, 22x14x12 cm) — 3-tier tall-neck hex Nero Assoluto granite,
               6-ring warm burnished golden-bronze Old City dome + flanking minarets, floating gold sig.
  Part B — 3 Jerusalem Relief Sculptures on Precision CAD Nero Assoluto Granite Plinths + Turned 24K Gold Hardware:
    6. L020    JERUSALEM PLAQUE ($2,350, 21x15x8.5 cm) — Beveled Nero granite + 2 turned 24K gold bun-feet + gold sig.
    7. L050    SMALL JERUSALEM MEDALLION ($990, 15x8x7.5 cm) — Beveled Nero granite + 1 turned 24K gold bun-foot + gold sig.
    8. L120    JERUSALEM HAMSA ($1,355, 17x9.5x7 cm) — Beveled Nero granite + 1 turned 24K gold flanged pedestal foot + gold sig.
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageFilter

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad as make_crisp_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import (
    _make_fbm_grid,
    add_box,
    add_cylinder,
    add_delicate_arched_house,
    add_dome,
    add_lion_relief_medallion,
    add_mary_magdalene_church,
    add_menorah_sanctuary,
    add_minaret,
    make_beveled_hex_tier,
    make_cast_silver_mat,
    make_champagne_gold_mat,
    make_nero_granite_mat,
    make_pierced_cavity_mat,
    unify_uvs,
)

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem"
PANO_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/sphere_photo_work"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jerusalem")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jerusalem")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Three.js-HDRI-Calibrated Antique Bronze Materials (K020-2 & K200-2)
# ---------------------------------------------------------------------------

def make_antique_bronze_mat(name, base_rgb=(0.36, 0.24, 0.16), metallic=0.90, roughness=0.33, seed=301, polished=False):
    """Hand-patinated antique bronze calibrated for Three.js warm gallery HDRI."""
    H, W = 512, 512
    fbm, hi = _make_fbm_grid(H, W, seed)
    pits = np.clip((fbm - 0.50) * (0.95 if polished else 1.55) + hi * (0.10 if polished else 0.19), -0.5, 0.5)
    rgb = np.array(base_rgb, dtype=np.float32)
    col = np.clip(rgb[None, None, :] * (1.0 + pits[:, :, None] * 0.42), 0.08, 0.85)
    rgh = np.clip(roughness - pits * 0.24, 0.14, 0.58)
    hgt = np.clip(0.50 + pits * (0.45 if polished else 0.82), 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.85 if polished else 1.50),
        normal_strength=0.28 if polished else 0.52,
        auto_detail=False,
    )


def make_beveled_rect_plinth(name, w, d, z0, z1, mat, bevel=0.0016):
    bm = bmesh.new()
    hx, hy = w * 0.5, d * 0.5
    vb = [bm.verts.new((-hx, -hy, z0)), bm.verts.new((hx, -hy, z0)), bm.verts.new((hx, hy, z0)), bm.verts.new((-hx, hy, z0))]
    vt = [bm.verts.new((-hx, -hy, z1)), bm.verts.new((hx, -hy, z1)), bm.verts.new((hx, hy, z1)), bm.verts.new((-hx, hy, z1))]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=False, box_uv_scale=8.0)


def make_lathe_part(name, profile_rz, mat, segs=40, cx=0.0, cy=0.0):
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = [bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
    bot = bm.verts.new((cx, cy, profile_rz[0][1]))
    top = bm.verts.new((cx, cy, profile_rz[-1][1]))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((bot, rings[0][sn], rings[0][s]))
        bm.faces.new((top, rings[-1][s], rings[-1][sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=30.0)


# ---------------------------------------------------------------------------
# 2. Parameterized Jerusalem Sphere Lower Wall Bowl + POM Heightmap
# ---------------------------------------------------------------------------

def build_lower_bowl_textures_sku(sku, pano_path, y_top, y_bot, roll_frac, mode="silver_gold", seed=220):
    """
    Build photo-calibrated metallic PBR maps (albedo, ORM, normal) + UV-registered `<SKU>-height.webp`
    POM map from each sphere's real studio panorama (`pano_2048.png`).
    mode: 'silver_gold' | 'dark_bronze' | 'warm_bronze'
    """
    pano = Image.open(pano_path).convert("RGB")
    pW, pH = pano.size
    crop = pano.crop((0, int(round(pH * y_top)), pW, int(round(pH * y_bot))))
    arr_raw = np.asarray(crop.resize((2048, 1024), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    if abs(roll_frac) > 1e-4:
        arr_raw = np.roll(arr_raw, shift=int(2048 * roll_frac), axis=1)

    H, W = arr_raw.shape[:2]
    im_sharp = Image.fromarray((arr_raw * 255).astype(np.uint8), "RGB").filter(
        ImageFilter.UnsharpMask(radius=2.0, percent=140, threshold=2)
    )
    pa = np.asarray(im_sharp, dtype=np.float32) / 255.0
    luma = 0.299 * pa[..., 0] + 0.587 * pa[..., 1] + 0.114 * pa[..., 2]
    fbm, hi = _make_fbm_grid(H, W, seed=seed, octaves=((32, 0.35), (128, 0.40), (384, 0.25)))

    if mode == "silver_gold":
        goldness = np.clip((pa[..., 0] - pa[..., 2] - 0.055) / 0.22, 0.0, 1.0)
        dark_cav = np.clip((0.25 - luma) / 0.19, 0.0, 1.0)
        gold_w = goldness * (1.0 - dark_cav * 0.85)
        silver_rgb = np.array([0.74, 0.73, 0.71], dtype=np.float32)[None, None, :]
        gold_rgb = np.array([0.81, 0.66, 0.35], dtype=np.float32)[None, None, :]
        shade_mod = np.clip(0.54 + luma * 0.54, 0.18, 1.02)
        albedo = (silver_rgb * (1.0 - gold_w[..., None]) + gold_rgb * gold_w[..., None]) * shade_mod[..., None]
        albedo = albedo * 0.70 + pa * 0.30
        albedo = albedo * (1.0 + (fbm - 0.5) * 0.07 + hi * 0.020)[..., None]
        albedo = albedo * (1.0 - dark_cav[..., None] * 0.80)
        albedo = np.clip(albedo, 0.02, 0.94)
        ao = np.clip(0.32 + luma * 0.76 - dark_cav * 0.25, 0.16, 1.0)
        rough = np.clip(0.28 - gold_w * 0.06 + dark_cav * 0.52 - (fbm - 0.5) * 0.08, 0.14, 0.88)
        metal = np.clip(0.92 + gold_w * 0.04 - dark_cav * 0.75, 0.12, 0.96)
        highlight_w = gold_w
    elif mode == "dark_bronze":
        # Rich warm chestnut antique bronze calibrated for Three.js WebGL so lower walls match upper bronze dome!
        dark_cav = np.clip((0.15 - luma) / 0.14, 0.0, 1.0)
        burnish = np.clip((luma - 0.36) / 0.40, 0.0, 1.0)
        # Preserve neutral silvered highlight where saturation is very low & bright (e.g. silver Lion medallion)
        chroma = np.max(pa, axis=2) - np.min(pa, axis=2)
        silver_spot = np.clip((0.09 - chroma) / 0.07, 0.0, 1.0) * np.clip((luma - 0.50) / 0.22, 0.0, 1.0)
        base_b = np.array([0.52, 0.36, 0.23], dtype=np.float32)[None, None, :]
        burn_b = np.array([0.78, 0.60, 0.38], dtype=np.float32)[None, None, :]
        silv_b = np.array([0.78, 0.76, 0.73], dtype=np.float32)[None, None, :]
        shade_mod = np.clip(0.60 + luma * 0.58, 0.26, 1.10)
        br_col = (base_b * (1.0 - burnish[..., None]) + burn_b * burnish[..., None]) * shade_mod[..., None]
        albedo = br_col * (1.0 - silver_spot[..., None] * 0.75) + silv_b * (silver_spot[..., None] * 0.75)
        albedo = albedo * 0.76 + pa * 0.24
        albedo = albedo * (1.0 + (fbm - 0.5) * 0.08 + hi * 0.022)[..., None]
        albedo = albedo * (1.0 - dark_cav[..., None] * 0.68)
        albedo = np.clip(albedo, 0.05, 0.92)
        ao = np.clip(0.45 + luma * 0.65 - dark_cav * 0.20, 0.24, 1.0)
        rough = np.clip(0.32 - burnish * 0.10 + dark_cav * 0.40 - (fbm - 0.5) * 0.08, 0.16, 0.84)
        metal = np.clip(0.88 + burnish * 0.04 - dark_cav * 0.65, 0.18, 0.94)
        highlight_w = burnish
    else:  # warm_bronze (K200-2)
        dark_cav = np.clip((0.20 - luma) / 0.17, 0.0, 1.0)
        burnish = np.clip((luma - 0.38) / 0.38, 0.0, 1.0)
        base_b = np.array([0.46, 0.32, 0.18], dtype=np.float32)[None, None, :]
        burn_b = np.array([0.75, 0.58, 0.32], dtype=np.float32)[None, None, :]
        shade_mod = np.clip(0.46 + luma * 0.76, 0.14, 1.06)
        albedo = (base_b * (1.0 - burnish[..., None]) + burn_b * burnish[..., None]) * shade_mod[..., None]
        albedo = albedo * 0.68 + pa * 0.32
        albedo = albedo * (1.0 + (fbm - 0.5) * 0.08 + hi * 0.022)[..., None]
        albedo = albedo * (1.0 - dark_cav[..., None] * 0.78)
        albedo = np.clip(albedo, 0.02, 0.90)
        ao = np.clip(0.30 + luma * 0.78 - dark_cav * 0.24, 0.15, 1.0)
        rough = np.clip(0.31 - burnish * 0.11 + dark_cav * 0.46 - (fbm - 0.5) * 0.08, 0.15, 0.88)
        metal = np.clip(0.92 + burnish * 0.03 - dark_cav * 0.70, 0.14, 0.96)
        highlight_w = burnish

    luma_blur = np.asarray(
        Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=14)),
        dtype=np.float32,
    ) / 255.0
    hp = luma - luma_blur
    height = np.clip(0.54 + hp * 1.45 + highlight_w * 0.13 - dark_cav * 0.46 + (fbm - 0.5) * 0.08, 0.03, 0.98)
    orm = np.stack([ao, rough, metal], axis=-1)

    alb_img = Image.fromarray((albedo * 255).astype(np.uint8), "RGB")
    hgt_img = Image.fromarray((height * 255).astype(np.uint8), "L")
    orm_img = Image.fromarray((orm * 255).astype(np.uint8), "RGB")

    # Save UV-registered POM heightmap
    hgt_webp = os.path.join(OUT_STG, f"{sku}-height.webp")
    hgt_img.resize((1024, 512), Image.Resampling.LANCZOS).save(hgt_webp, "WEBP", quality=92)

    mat = bpy.data.materials.new(f"FM_{sku}_PhotoSphere")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = _load_packed_image(f"{sku}_sphere_albedo", alb_img, "sRGB", use_jpeg=True)
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = _load_packed_image(f"{sku}_sphere_orm", orm_img, "Non-Color", use_jpeg=True)
    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.image = _load_normal_image(f"{sku}_sphere_normal", hgt_img, strength=2.2)

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.72

    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    gltf_ao = bpy.data.node_groups.get("glTF Material Output")
    if gltf_ao is None:
        gltf_ao = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        gltf_ao.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    ao_node = nt.nodes.new("ShaderNodeGroup")
    ao_node.node_tree = gltf_ao
    nt.links.new(sep.outputs["Red"], ao_node.inputs["Occlusion"])

    return mat, height


def add_temple_pediment_house(bm, pos, yaw_rad, s, mat_primary, mat_accent, mat_cav):
    """Triangular golden classical Temple Pediment landmark (seen upper-left on K150 Thatcher Sphere!)."""
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw_rad, 4, "Z")
    w, d, h = 0.025 * s, 0.016 * s, 0.021 * s
    add_box(bm, w, d, h, M @ Matrix.Translation((0.0, 0.0, h * 0.5)), mat_primary)
    add_box(bm, w * 0.68, 0.0016 * s, h * 0.72, M @ Matrix.Translation((0.0, -d * 0.5 + 0.0022 * s, h * 0.42)), mat_cav)
    # 4 delicate columns across front porch
    for cx in (-0.34 * w, -0.11 * w, 0.11 * w, 0.34 * w):
        add_cylinder(bm, 0.0015 * s, 0.0014 * s, h * 0.85, 8, M @ Matrix.Translation((cx, -d * 0.5 - 0.0005 * s, h * 0.44)), mat_accent, smooth=True)
    # Classical triangular golden pediment gable
    gh = 0.0095 * s
    add_box(bm, w * 1.12, d * 0.96, 0.0024 * s, M @ Matrix.Translation((0.0, -0.0004 * s, h + 0.0010 * s)), mat_accent)
    for sgn in (-1.0, 1.0):
        slen = math.hypot(w * 0.58, gh)
        ang = math.atan2(gh, w * 0.58)
        add_box(
            bm, slen, d * 0.94, 0.0022 * s,
            M @ Matrix.Translation((sgn * w * 0.28, -0.0004 * s, h + gh * 0.52)) @ Matrix.Rotation(sgn * ang, 4, "Y"),
            mat_accent,
        )
    add_box(bm, w * 0.62, d * 0.80, gh * 0.56, M @ Matrix.Translation((0.0, 0.0006 * s, h + gh * 0.30)), mat_primary)


def build_jerusalem_sphere_sku(cfg):
    """
    Build a complete museum-grade revolving Jerusalem Sphere from config `cfg`, all in K020 canonical
    units for the sphere (R=0.158m) scaled cleanly by `sphere_scale` and placed atop exact photo-matched
    3-tier or 4-tier Nero Assoluto granite hex pedestal!
    """
    sku = cfg["sku"]
    reset_scene()

    # Materials
    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    mat_cav = make_pierced_cavity_mat(f"FM_{sku}_PiercedCavity", seed=cfg["seed"] + 3)

    if cfg["mode"] == "silver_gold":
        mat_prim = make_cast_silver_mat(f"FM_{sku}_CastSilver", seed=cfg["seed"] + 1)
        mat_sec = make_champagne_gold_mat(f"FM_{sku}_ChampagneGold", polished=False, seed=cfg["seed"] + 2)
        mat_sec_pol = make_champagne_gold_mat(f"FM_{sku}_ChampagneGold_Pol", polished=True, seed=cfg["seed"] + 5)
        mat_collar = mat_sec_pol
    elif cfg["mode"] == "dark_bronze":
        mat_prim = make_antique_bronze_mat(f"FM_{sku}_AntiqueBronze", base_rgb=(0.35, 0.23, 0.15), metallic=0.90, roughness=0.35, seed=cfg["seed"] + 1)
        mat_sec = make_antique_bronze_mat(f"FM_{sku}_BronzeAccent", base_rgb=(0.48, 0.34, 0.21), metallic=0.91, roughness=0.31, seed=cfg["seed"] + 2)
        mat_sec_pol = make_antique_bronze_mat(f"FM_{sku}_BronzeBurnished", base_rgb=(0.62, 0.46, 0.27), metallic=0.93, roughness=0.24, seed=cfg["seed"] + 5, polished=True)
        mat_collar = make_champagne_gold_mat(f"FM_{sku}_BrassCollar", polished=True, seed=cfg["seed"] + 6)
    else:  # warm_bronze
        mat_prim = make_antique_bronze_mat(f"FM_{sku}_WarmBronze", base_rgb=(0.44, 0.30, 0.17), metallic=0.91, roughness=0.32, seed=cfg["seed"] + 1)
        mat_sec = make_antique_bronze_mat(f"FM_{sku}_GoldBronze", base_rgb=(0.62, 0.46, 0.25), metallic=0.92, roughness=0.28, seed=cfg["seed"] + 2)
        mat_sec_pol = make_antique_bronze_mat(f"FM_{sku}_GoldBronze_Pol", base_rgb=(0.74, 0.57, 0.31), metallic=0.94, roughness=0.22, seed=cfg["seed"] + 5, polished=True)
        mat_collar = mat_sec_pol

    # Pedestal (exact 3-tier or 4-tier hex + turned gold swivel collar + floating 24K gold script sig)
    ped_parts = []
    for idx, (rc, z0, z1, bev) in enumerate(cfg["hex_tiers"]):
        ped_parts.append(make_beveled_hex_tier(f"{sku}_Hex{idx + 1}", rc, z0, z1, mat_granite, bevel=bev))

    c_r1, c_r2, c_z0, c_z1 = cfg["collar"]
    bm_c = bmesh.new()
    bmesh.ops.create_cone(
        bm_c, cap_ends=True, segments=48, radius1=c_r1, radius2=c_r2, depth=(c_z1 - c_z0),
        matrix=Matrix.Translation((0.0, 0.0, 0.5 * (c_z0 + c_z1))),
    )
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=min(0.0014, (c_z1 - c_z0) * 0.14), segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    ped_parts.append(new_mesh_obj(f"{sku}_Collar", bm_c, mat=mat_collar, smooth=True, box_uv_scale=24.0))

    # Flat front facet of hex tier 1 is at y = -rc * cos(30 deg)
    rc0, z0_0, z1_0, _ = cfg["hex_tiers"][0]
    y_front = -(rc0 * math.cos(math.radians(30.0))) - 0.00055
    sig_w = rc0 * cfg.get("sig_w_ratio", 0.34)
    ped_parts.append(make_crisp_gold_sig_quad(sku, cx=0.0, y_front=y_front, cz=0.5 * (z0_0 + z1_0), width=sig_w))

    unify_uvs(ped_parts)
    join_objects(ped_parts, name=f"{sku}_Pedestal")

    # Sphere geometry built in canonical K020 frame (z=0.138..0.450, eq=0.293, R=0.158) then scaled/placed cleanly!
    pano_path = os.path.join(PANO_BASE, sku, "pano_2048.png")
    mat_photo_sphere, lower_height = build_lower_bowl_textures_sku(
        sku, pano_path, cfg["y_top"], cfg["y_bot"], cfg["roll_frac"], mode=cfg["mode"], seed=cfg["seed"] + 15
    )

    # 1) Lower Photo-Displaced Wall Bowl
    n_u, n_v = 160, 56
    H_map, W_map = lower_height.shape
    z_b0, z_b1 = 0.1375, 0.2935
    zs_prof = np.array([0.138, 0.146, 0.158, 0.172, 0.188, 0.207, 0.228, 0.252, 0.275, 0.294])
    rs_prof = np.array([0.026, 0.062, 0.094, 0.112, 0.124, 0.136, 0.146, 0.153, 0.157, 0.158])

    bm_lo = bmesh.new()
    uv_l = bm_lo.loops.layers.uv.new("UVMap")
    rings_lo = []
    for vi in range(n_v + 1):
        v_frac = vi / float(n_v)
        z = z_b0 + v_frac * (z_b1 - z_b0)
        r_base = float(np.interp(z, zs_prof, rs_prof))
        row = []
        for ui in range(n_u):
            u_frac = ui / float(n_u)
            phi = (u_frac - 0.5) * 2.0 * math.pi
            hx = int(u_frac * (W_map - 1)) % W_map
            hy = int(np.clip((1.0 - v_frac) * (H_map - 1), 0, H_map - 1))
            h_val = float(lower_height[hy, hx])
            edge_taper = math.sin(min(1.0, v_frac * 5.0) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - v_frac) * 7.0) * math.pi * 0.5)
            disp = (h_val - 0.52) * 0.0068 * edge_taper
            r = r_base + disp
            row.append(bm_lo.verts.new((r * math.sin(phi), -r * math.cos(phi), z)))
        rings_lo.append(row)

    bot_c = bm_lo.verts.new((0.0, 0.0, z_b0))
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm_lo.faces.new((bot_c, rings_lo[0][un], rings_lo[0][ui]))
        f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.02)
    for vi in range(n_v):
        v0 = vi / float(n_v)
        v1 = (vi + 1) / float(n_v)
        for ui in range(n_u):
            un = (ui + 1) % n_u
            u0 = ui / float(n_u)
            u1 = (ui + 1) / float(n_u)
            f = bm_lo.faces.new((rings_lo[vi][ui], rings_lo[vi][un], rings_lo[vi + 1][un], rings_lo[vi + 1][ui]))
            f.smooth = True
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv
    inner_top = [bm_lo.verts.new((0.120 * math.sin((ui / float(n_u) - 0.5) * 2.0 * math.pi), -0.120 * math.cos((ui / float(n_u) - 0.5) * 2.0 * math.pi), z_b1 - 0.002)) for ui in range(n_u)]
    for ui in range(n_u):
        un = (ui + 1) % n_u
        f = bm_lo.faces.new((rings_lo[-1][ui], rings_lo[-1][un], inner_top[un], inner_top[ui]))
        f.smooth = False
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.96)
    bmesh.ops.recalc_face_normals(bm_lo, faces=bm_lo.faces)
    bmesh.ops.triangulate(bm_lo, faces=bm_lo.faces)
    lower_bowl = new_mesh_obj(f"{sku}_LowerWallBowl", bm_lo, mat=mat_photo_sphere, smooth=True, box_uv_scale=None)

    # 2) Equatorial 360° Crenellated Parapet & Turret Crowns
    bm_eq = bmesh.new()
    z_rim = 0.2925
    r_rim = 0.1578
    n_merlons = cfg["n_merlons"]
    for i in range(n_merlons):
        phi = (i / float(n_merlons) - 0.5) * 2.0 * math.pi
        deg = math.degrees(phi)
        is_acc = ((-54 <= deg <= -14) or (16 <= deg <= 94) or (150 <= deg) or (deg <= -152) or (-118 <= deg <= -86))
        m_par = 1 if is_acc else 0
        pos_m = Vector((r_rim * math.sin(phi), -r_rim * math.cos(phi), z_rim))
        M = Matrix.Translation(pos_m) @ Matrix.Rotation(phi, 4, "Z")
        seg_w = (2.0 * math.pi * r_rim / n_merlons) * 1.07
        mh_scale = cfg.get("merlon_scale", 1.0)
        add_box(bm_eq, seg_w, 0.0076, 0.0066 * mh_scale, M @ Matrix.Translation((0.0, 0.0, 0.0018 * mh_scale)), m_par)
        add_box(bm_eq, seg_w * 0.58, 0.0078, 0.0058 * mh_scale, M @ Matrix.Translation((0.0, -0.0002, 0.0074 * mh_scale)), 2 if is_acc else 0)
        add_box(bm_eq, seg_w * 0.96, 0.0044, 0.0022, M @ Matrix.Translation((0.0, -0.0020, -0.0018)), m_par)
        add_cylinder(
            bm_eq, 0.0016, 0.0012, 0.0018, 8,
            M @ Matrix.Translation((0.0, -0.0042, -0.0046)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"),
            2 if (i % 2 == 0 or is_acc) else 0, smooth=True,
        )
    # 6 rim turret crowns around equator matching silhouette flares
    for deg_t, hang, prot, m_t, m_top, nm in [
        (  0.0, 6.4, 0.0048, 0, 0, 4),
        (-36.0, 5.0, 0.0054, 1, 2, 3),
        (+88.0, 5.4, 0.0075, 1, 2, 3),
        (-88.0, 5.4, 0.0072, 0, 0, 3),
        (+142.0, 5.2, 0.0050, 0, 0, 3),
        (-142.0, 5.2, 0.0050, 1, 2, 3),
    ]:
        phi_c = math.radians(deg_t)
        r_c = r_rim + prot
        for mi in range(nm):
            af = ((mi + 0.5) / nm) * 2.0 - 1.0
            ph = phi_c + af * math.radians(hang) * 0.85
            M = Matrix.Translation((r_c * math.sin(ph), -r_c * math.cos(ph), 0.3015)) @ Matrix.Rotation(ph, 4, "Z")
            mw = (2.0 * math.radians(hang) * r_c / nm) * 0.56
            add_box(bm_eq, mw, 0.0085, 0.0074, M, m_top)
        add_box(bm_eq, 2.0 * math.radians(hang) * r_c, 0.011, 0.011,
                Matrix.Translation(((r_rim + prot * 0.55) * math.sin(phi_c), -(r_rim + prot * 0.55) * math.cos(phi_c), 0.2935)) @ Matrix.Rotation(phi_c, 4, "Z"),
                m_t)

    bmesh.ops.recalc_face_normals(bm_eq, faces=bm_eq.faces)
    bmesh.ops.triangulate(bm_eq, faces=bm_eq.faces)
    eq_walls = new_mesh_obj(f"{sku}_EquatorialWalls", bm_eq, mat=mat_prim, smooth=False, box_uv_scale=20.0)
    eq_walls.data.materials.append(mat_sec)
    eq_walls.data.materials.append(mat_sec_pol)
    eq_walls.data.materials.append(mat_cav)

    # 3) Upper Hemisphere Multi-Ring Architectural Old City of Jerusalem
    bm_up = bmesh.new()
    add_dome(bm_up, 0.132, 0.96, Matrix.Translation((0.0, 0.0, 0.292)), mat_idx=3, u_segs=36, v_segs=16)

    rng = np.random.default_rng(cfg["seed"] * 100 + 7)
    roof_choices = ["dome", "dome", "stepped_silver", "crenellated", "gable", "dome", "stepped_silver"]
    landmark_zones = cfg.get("landmark_zones", [])
    gold_wall_ratio = cfg.get("gold_wall_ratio", 0.14)

    for r_idx, (zb, rad, n_b, bh, bd, phase) in enumerate(cfg["rings_spec"]):
        arc_w = (2.0 * math.pi * rad) / n_b
        for bi in range(n_b):
            deg = (bi / float(n_b)) * 360.0 - 180.0 + phase
            if deg > 180.0:
                deg -= 360.0
            if any(lz_r == r_idx and abs(((deg - lz_d + 180.0) % 360.0) - 180.0) < lz_span for lz_r, lz_d, lz_span in landmark_zones):
                continue
            phi = math.radians(deg)
            w_var = arc_w * float(rng.uniform(0.92, 1.07))
            h_var = bh * float(rng.uniform(0.86, 1.18))
            r_var = rad + float(rng.uniform(-0.0022, 0.0022))
            z_var = zb + float(rng.uniform(-0.0014, 0.0016))
            pos = Vector((r_var * math.sin(phi), -r_var * math.cos(phi), z_var))
            M = Matrix.Translation(pos) @ Matrix.Rotation(phi, 4, "Z")

            wall_is_acc = (rng.random() < gold_wall_ratio)
            m_wall = 1 if wall_is_acc else 0
            m_trim = 0 if wall_is_acc else (2 if (bi + r_idx) % 2 == 0 else 0)
            r_style = roof_choices[(bi + r_idx * 3) % len(roof_choices)]
            a_style = "double" if (bi % 5 == 1 and w_var >= 0.017) else "single"
            add_delicate_arched_house(
                bm_up, width=w_var, depth=bd, height=h_var, mat4=M,
                mat_wall=m_wall, mat_trim=m_trim, mat_cav=3,
                roof_style=r_style, arch_style=a_style,
                gold_eyebrow=((bi + r_idx) % 3 == 0), oculus=(bi % 2 == 0),
            )

    # Signature Landmarks per SKU
    if cfg.get("front_menorah"):
        # Thatcher Sphere (K150): prominent front-center 7-Branch Menorah + front-left Temple Pediment!
        add_menorah_sanctuary(bm_up, Vector((0.0, -0.132, 0.312)), 0.0, mat_silver=0, mat_gold=2, mat_cav=3)
        phi_tp = math.radians(-38.0)
        add_temple_pediment_house(bm_up, Vector((0.120 * math.sin(phi_tp), -0.120 * math.cos(phi_tp), 0.344)), phi_tp, 1.15, mat_primary=0, mat_accent=2, mat_cav=3)
        phi_ch = math.radians(62.0)
        add_mary_magdalene_church(bm_up, Vector((0.132 * math.sin(phi_ch), -0.132 * math.cos(phi_ch), 0.310)), phi_ch, mat_silver=0, mat_gold=2, mat_cav=3)
    else:
        phi_ch = math.radians(54.0)
        add_mary_magdalene_church(bm_up, Vector((0.132 * math.sin(phi_ch), -0.132 * math.cos(phi_ch), 0.310)), phi_ch, mat_silver=0, mat_gold=2, mat_cav=3)
        phi_mn = math.radians(-124.0)
        add_menorah_sanctuary(bm_up, Vector((0.132 * math.sin(phi_mn), -0.132 * math.cos(phi_mn), 0.310)), phi_mn, mat_silver=0, mat_gold=2, mat_cav=3)

    # Slender turned minarets
    for m_deg, m_rad, m_z, m_h, m_r in cfg["minarets"]:
        mph = math.radians(m_deg)
        add_minaret(bm_up, Vector((m_rad * math.sin(mph), -m_rad * math.cos(mph), m_z)), m_h, m_r, mat_silver=0, mat_gold=2, mat_cav=3)

    # Stepped Apex Citadel + Petite Crowning Dome of the Rock Finial
    add_cylinder(bm_up, 0.036, 0.034, 0.011, 12, Matrix.Translation((0.0, 0.0, 0.425)), 0, smooth=False)
    add_box(bm_up, 0.048, 0.028, 0.012, Matrix.Translation((0.004, 0.0, 0.431)), 0)
    add_box(bm_up, 0.030, 0.036, 0.011, Matrix.Translation((-0.004, 0.003, 0.430)), 0)
    for k in range(8):
        ang = k * math.pi * 0.25
        add_box(bm_up, 0.0045, 0.0032, 0.0062, Matrix.Translation((0.030 * math.sin(ang), -0.030 * math.cos(ang), 0.427)) @ Matrix.Rotation(ang, 4, "Z"), 3)
    M_apex = Matrix.Translation((-0.002, -0.001, 0.436))
    fin_s = cfg.get("finial_scale", 1.0)
    add_cylinder(bm_up, 0.0108 * fin_s, 0.0102 * fin_s, 0.0056 * fin_s, 8, M_apex @ Matrix.Translation((0.0, 0.0, 0.0028 * fin_s)), 0, smooth=False)
    add_cylinder(bm_up, 0.0088 * fin_s, 0.0085 * fin_s, 0.0022 * fin_s, 16, M_apex @ Matrix.Translation((0.0, 0.0, 0.0060 * fin_s)), 2, smooth=True)
    add_dome(bm_up, 0.0086 * fin_s, 0.90, M_apex @ Matrix.Translation((0.0, 0.0, 0.0068 * fin_s)), 2, u_segs=18, v_segs=8)
    add_cylinder(bm_up, 0.0015 * fin_s, 0.0006 * fin_s, 0.0028 * fin_s, 10, M_apex @ Matrix.Translation((0.0, 0.0, 0.0152 * fin_s)), 2, smooth=True)
    add_dome(bm_up, 0.0050 * fin_s, 0.78, Matrix.Translation((0.016, -0.003, 0.436)), 2, u_segs=12, v_segs=5)
    add_dome(bm_up, 0.0046 * fin_s, 0.76, Matrix.Translation((-0.016, 0.006, 0.435)), 0, u_segs=12, v_segs=5)

    bmesh.ops.recalc_face_normals(bm_up, faces=bm_up.faces)
    bmesh.ops.triangulate(bm_up, faces=bm_up.faces)
    upper_city = new_mesh_obj(f"{sku}_UpperCityscape", bm_up, mat=mat_prim, smooth=False, box_uv_scale=26.0)
    upper_city.data.materials.append(mat_sec)
    upper_city.data.materials.append(mat_sec_pol)
    upper_city.data.materials.append(mat_cav)

    # Join sphere parts -> scale cleanly from canonical (z_bot=0.138, h=0.312) to target (z_attach..z_top)
    sphere_parts = [lower_bowl, eq_walls, upper_city]
    unify_uvs(sphere_parts)
    globe_obj = join_objects(sphere_parts, name="RevolveGlobe")
    bpy.context.view_layer.objects.active = globe_obj

    z_target_bot = c_z1 - 0.0020
    z_target_top = cfg["dims_cm"]["height"] / 100.0
    s_z = (z_target_top - z_target_bot) / (0.4515 - 0.1375)
    s_xy = cfg.get("sphere_xy_scale", s_z)

    for v in globe_obj.data.vertices:
        v.co.x *= s_xy
        v.co.y *= s_xy
        v.co.z = z_target_bot + (v.co.z - 0.1375) * s_z
    pivot = Vector((0.0, 0.0, z_target_bot + (0.290 - 0.1375) * s_z))
    for v in globe_obj.data.vertices:
        v.co -= pivot
    globe_obj.data.update()
    globe_obj.location = pivot

    # Render side-by-side Cycles verification against real product photo!
    ref_img = os.path.join(REF_BASE, sku, cfg["ref_file"])
    render_verification_views(
        sku, ref_img,
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=38.0, alt_elev_deg=19.0,
        samples=30, res=560, dist_mult=2.38,
    )

    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(
        out_glb, cfg["dims_cm"], preserve_aspect=True, revolve_obj_name="RevolveGlobe"
    )
    print(f"[{sku}] Pass 7 Jerusalem Sphere DONE -> {out_glb}", flush=True)


# ---------------------------------------------------------------------------
# 3. Jerusalem Relief Plaques / Hamsa (L020, L050, L120) on CAD Granite + Turned Gold Feet
# ---------------------------------------------------------------------------

def build_plaque_sku(sku, src_glb, z_cut, plinth_w, plinth_d, plinth_h, feet_spec, dims_cm, ref_file, seed):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim old rough granite plinth & melted feet, keep original FM_PBR_<SKU> relief intact (preserves POM!)
    bm = bmesh.new()
    bm.from_mesh(fig.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zmin = min(v.co.z for v in bm.verts)
    cx_f = 0.5 * (min(xs) + max(xs))
    cy_f = 0.5 * (min(ys) + max(ys))
    # Position relief bottom cleanly onto the turned 24K gold foot/feet top!
    foot_top_z = feet_spec["foot_top_z"]
    dz = (foot_top_z - 0.0012) - zmin
    for v in bm.verts:
        v.co.x -= cx_f
        v.co.y -= cy_f
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=seed)
    mat_gold = make_champagne_gold_mat(f"FM_{sku}_GoldHardware", polished=True, seed=seed + 1)

    parts = [fig]
    parts.append(make_beveled_rect_plinth(f"{sku}_Plinth", plinth_w, plinth_d, 0.0, plinth_h, mat_granite, bevel=0.0014))

    # Lathe-turned 24K gold bun-feet or flanged pedestal foot
    for idx, (fx, prof) in enumerate(feet_spec["feet"]):
        parts.append(make_lathe_part(f"{sku}_GoldFoot{idx}", prof, mat_gold, segs=36, cx=fx, cy=0.0))

    # Floating 24K gold Frank Meisler cursive signature on front granite face
    sig_w = plinth_w * feet_spec.get("sig_w_ratio", 0.34)
    parts.append(make_crisp_gold_sig_quad(sku, cx=0.0, y_front=-plinth_d * 0.5 - 0.0005, cz=plinth_h * 0.50, width=sig_w))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_img = os.path.join(REF_BASE, sku, ref_file)
    render_verification_views(
        sku, ref_img,
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=28, res=540, dist_mult=2.35,
    )

    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 7 Jerusalem Plaque DONE -> {out_glb}", flush=True)


# ---------------------------------------------------------------------------
# 4. Exact Photo-Calibrated Specs for All 8 Jerusalem Pieces
# ---------------------------------------------------------------------------

RINGS_9 = [
    (0.293, 0.141, 44, 0.019, 0.017,  2.0),
    (0.308, 0.137, 42, 0.019, 0.017,  6.5),
    (0.323, 0.131, 38, 0.018, 0.016,  1.5),
    (0.338, 0.123, 34, 0.018, 0.016,  8.0),
    (0.353, 0.112, 30, 0.018, 0.015,  3.5),
    (0.368, 0.099, 26, 0.017, 0.015,  9.5),
    (0.383, 0.083, 21, 0.017, 0.014,  4.0),
    (0.398, 0.064, 16, 0.016, 0.014, 11.0),
    (0.412, 0.043, 11, 0.016, 0.013,  5.0),
]

RINGS_8 = [
    (0.293, 0.141, 38, 0.021, 0.018,  2.5),
    (0.310, 0.136, 36, 0.021, 0.018,  7.5),
    (0.327, 0.129, 32, 0.020, 0.017,  2.0),
    (0.344, 0.119, 28, 0.020, 0.017,  8.5),
    (0.361, 0.106, 24, 0.019, 0.016,  4.0),
    (0.378, 0.090, 19, 0.019, 0.015, 10.5),
    (0.395, 0.070, 15, 0.018, 0.015,  4.5),
    (0.411, 0.046, 10, 0.017, 0.014, 11.5),
]

RINGS_7 = [
    (0.293, 0.141, 34, 0.023, 0.019,  3.0),
    (0.313, 0.135, 31, 0.023, 0.019,  8.5),
    (0.333, 0.126, 27, 0.022, 0.018,  2.5),
    (0.353, 0.113, 23, 0.021, 0.017,  9.5),
    (0.373, 0.096, 18, 0.021, 0.016,  4.5),
    (0.392, 0.075, 14, 0.020, 0.015, 11.5),
    (0.410, 0.049, 10, 0.019, 0.014,  5.5),
]

RINGS_6 = [
    (0.293, 0.141, 28, 0.027, 0.021,  3.5),
    (0.317, 0.134, 26, 0.026, 0.020, 10.0),
    (0.341, 0.122, 22, 0.025, 0.019,  4.0),
    (0.365, 0.105, 18, 0.024, 0.018, 11.5),
    (0.388, 0.082, 14, 0.023, 0.017,  5.0),
    (0.409, 0.052, 10, 0.022, 0.016, 12.0),
]

MINARETS_FULL = [
    (+40.0, 0.140, 0.306, 0.056, 0.0036),
    (+76.0, 0.130, 0.326, 0.054, 0.0034),
    (-28.0, 0.138, 0.312, 0.052, 0.0034),
    (-74.0, 0.128, 0.328, 0.052, 0.0033),
    (-138.0, 0.126, 0.330, 0.052, 0.0034),
    (+136.0, 0.128, 0.326, 0.050, 0.0033),
    (+14.0, 0.104, 0.362, 0.044, 0.0029),
    (-52.0, 0.098, 0.368, 0.042, 0.0028),
]

MINARETS_MINI = [
    (-78.0, 0.134, 0.316, 0.058, 0.0042),
    (+68.0, 0.132, 0.318, 0.056, 0.0040),
    (-144.0, 0.128, 0.324, 0.052, 0.0038),
    (+142.0, 0.128, 0.324, 0.052, 0.0038),
    (+26.0, 0.102, 0.364, 0.048, 0.0034),
]

SPHERE_CONFIGS = [
    {
        "sku": "K020-2",
        "mode": "dark_bronze",
        "seed": 310,
        "ref_file": "00.jpg",
        "dims_cm": {"height": 45.0, "width": 35.0, "length": 35.0},
        # 4-tier Nero Assoluto granite hex pedestal (identical majesty to K020!)
        "hex_tiers": [
            (0.1455, 0.0000, 0.0295, 0.0020),
            (0.1205, 0.0280, 0.0525, 0.0018),
            (0.0935, 0.0510, 0.0745, 0.0016),
            (0.0450, 0.0730, 0.1200, 0.0014),
        ],
        "collar": (0.0245, 0.0235, 0.1190, 0.1335),
        "sig_w_ratio": 0.34,
        "y_top": 0.505, "y_bot": 0.960, "roll_frac": 0.0,
        "n_merlons": 76, "merlon_scale": 1.0,
        "rings_spec": RINGS_9,
        "landmark_zones": [(1, +54.0, 13.0), (2, +54.0, 13.0), (1, -124.0, 13.0), (2, -124.0, 13.0)],
        "minarets": MINARETS_FULL,
        "gold_wall_ratio": 0.16,
        "finial_scale": 1.05,
    },
    {
        "sku": "K010",
        "mode": "silver_gold",
        "seed": 320,
        "ref_file": "00.png",
        "dims_cm": {"height": 32.0, "width": 23.0, "length": 23.0},
        # 3-tier Nero Assoluto granite hex pedestal (pedestal ~31% of 0.32m height!)
        "hex_tiers": [
            (0.0980, 0.0000, 0.0245, 0.0016),
            (0.0745, 0.0235, 0.0475, 0.0015),
            (0.0355, 0.0465, 0.0885, 0.0013),
        ],
        "collar": (0.0180, 0.0172, 0.0875, 0.0995),
        "sig_w_ratio": 0.37,
        "y_top": 0.560, "y_bot": 0.970, "roll_frac": 0.0,
        "n_merlons": 68, "merlon_scale": 1.05,
        "rings_spec": RINGS_8,
        "landmark_zones": [(1, +54.0, 14.0), (2, +54.0, 14.0), (1, -124.0, 14.0), (2, -124.0, 14.0)],
        "minarets": MINARETS_FULL,
        "gold_wall_ratio": 0.24,
        "finial_scale": 1.12,
    },
    {
        "sku": "K150",
        "mode": "silver_gold",
        "seed": 330,
        "ref_file": "00.jpg",
        "dims_cm": {"height": 26.0, "width": 15.0, "length": 14.0},
        # 3-tier tall-neck hex pedestal (pedestal ~38% of 0.26m height matching K150/00.jpg!)
        "hex_tiers": [
            (0.0680, 0.0000, 0.0255, 0.0014),
            (0.0500, 0.0245, 0.0485, 0.0013),
            (0.0230, 0.0475, 0.0885, 0.0011),
        ],
        "collar": (0.0145, 0.0138, 0.0875, 0.0990),
        "sig_w_ratio": 0.42,
        "y_top": 0.565, "y_bot": 0.960, "roll_frac": 0.0,
        "n_merlons": 60, "merlon_scale": 1.12,
        "rings_spec": RINGS_7,
        "front_menorah": True,
        "landmark_zones": [(1, 0.0, 16.0), (2, 0.0, 16.0), (2, -38.0, 15.0), (3, -38.0, 15.0), (1, +62.0, 14.0)],
        "minarets": MINARETS_MINI,
        "gold_wall_ratio": 0.22,
        "finial_scale": 1.18,
    },
    {
        "sku": "K200",
        "mode": "silver_gold",
        "seed": 340,
        "ref_file": "00.jpg",
        "dims_cm": {"height": 22.0, "width": 14.0, "length": 12.0},
        # 3-tier tall-neck hex pedestal (pedestal ~42% of 0.22m height matching K200/00.jpg!)
        "hex_tiers": [
            (0.0660, 0.0000, 0.0240, 0.0013),
            (0.0485, 0.0230, 0.0445, 0.0012),
            (0.0218, 0.0435, 0.0825, 0.0010),
        ],
        "collar": (0.0132, 0.0126, 0.0815, 0.0920),
        "sig_w_ratio": 0.42,
        "y_top": 0.565, "y_bot": 0.965, "roll_frac": 0.02,
        "n_merlons": 52, "merlon_scale": 1.18,
        "rings_spec": RINGS_6,
        "landmark_zones": [(1, +54.0, 15.0), (1, -124.0, 15.0)],
        "minarets": MINARETS_MINI,
        "gold_wall_ratio": 0.22,
        "finial_scale": 1.24,
    },
    {
        "sku": "K200-2",
        "mode": "warm_bronze",
        "seed": 350,
        "ref_file": "00.jpg",
        "dims_cm": {"height": 22.0, "width": 14.0, "length": 12.0},
        "hex_tiers": [
            (0.0660, 0.0000, 0.0240, 0.0013),
            (0.0485, 0.0230, 0.0445, 0.0012),
            (0.0218, 0.0435, 0.0825, 0.0010),
        ],
        "collar": (0.0132, 0.0126, 0.0815, 0.0920),
        "sig_w_ratio": 0.42,
        "y_top": 0.565, "y_bot": 0.965, "roll_frac": 0.025,
        "n_merlons": 52, "merlon_scale": 1.18,
        "rings_spec": RINGS_6,
        "landmark_zones": [(1, +54.0, 15.0), (1, -124.0, 15.0)],
        "minarets": MINARETS_MINI,
        "gold_wall_ratio": 0.25,
        "finial_scale": 1.24,
    },
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None

    for cfg in SPHERE_CONFIGS:
        if only and cfg["sku"] not in only:
            continue
        build_jerusalem_sphere_sku(cfg)

    # L020 — Jerusalem Plaque (2 turned gold bun-feet on beveled Nero granite plinth)
    if not only or "L020" in only:
        z_p = 0.0295
        bun_prof = [(0.0062, z_p - 0.0005), (0.0076, z_p + 0.0020), (0.0080, z_p + 0.0046), (0.0068, z_p + 0.0072), (0.0052, z_p + 0.0092)]
        build_plaque_sku(
            "L020", "/workspace/models/jerusalem/L020.glb",
            z_cut=0.0365, plinth_w=0.107, plinth_d=0.042, plinth_h=z_p,
            feet_spec={"foot_top_z": z_p + 0.0084, "feet": [(-0.032, bun_prof), (+0.032, bun_prof)], "sig_w_ratio": 0.34},
            dims_cm={"height": 21.0, "width": 15.0, "length": 8.5},
            ref_file="00.png", seed=361,
        )

    # L050 — Small Jerusalem Medallion (1 turned gold bun-foot on beveled Nero granite plinth)
    if not only or "L050" in only:
        z_p = 0.0275
        bun_prof = [(0.0055, z_p - 0.0005), (0.0074, z_p + 0.0022), (0.0076, z_p + 0.0048), (0.0062, z_p + 0.0072), (0.0045, z_p + 0.0088)]
        build_plaque_sku(
            "L050", "/workspace/models/jerusalem/L050.glb",
            z_cut=0.0345, plinth_w=0.068, plinth_d=0.040, plinth_h=z_p,
            feet_spec={"foot_top_z": z_p + 0.0080, "feet": [(0.0, bun_prof)], "sig_w_ratio": 0.42},
            dims_cm={"height": 15.0, "width": 8.0, "length": 7.5},
            ref_file="00.jpg", seed=362,
        )

    # L120 — Jerusalem Hamsa (1 sleek flanged 24K gold pedestal foot on beveled Nero granite plinth)
    if not only or "L120" in only:
        z_p = 0.0315
        flange_prof = [
            (0.0112, z_p - 0.0004), (0.0112, z_p + 0.0012), (0.0098, z_p + 0.0024),
            (0.0062, z_p + 0.0044), (0.0052, z_p + 0.0068), (0.0064, z_p + 0.0096), (0.0068, z_p + 0.0114),
        ]
        build_plaque_sku(
            "L120", "/workspace/models/jerusalem/L120.glb",
            z_cut=0.0405, plinth_w=0.073, plinth_d=0.042, plinth_h=z_p,
            feet_spec={"foot_top_z": z_p + 0.0104, "feet": [(0.0, flange_prof)], "sig_w_ratio": 0.40},
            dims_cm={"height": 17.0, "width": 9.5, "length": 7.0},
            ref_file="00.png", seed=363,
        )

    print("ALL 8 JERUSALEM PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
