#!/usr/bin/env python3
"""
Pass 7 Flagship Sphere Overhaul — ALL 8 Jerusalem Spheres & Trophies:
  K020 ($21,900), K020-2 ($28,300), K010 ($11,600), K150 ($7,230),
  K200 ($5,000), K200-2 ($6,100), M03A ($1,595), M03B ($1,595).

Every single sphere uses `build_unified_jerusalem_globe`:
  1. ONE unified 2048x2048 metallic PBR + 1024x1024 UV-registered POM material (`FM_<SKU>_PhotoSphere`
     or `FM_PBR_<SKU>_PhotoSphere` for M03A/M03B) across BOTH bottom wall bowl AND entire upper
     architectural Old City cityscape, minarets, bridges, stairways, towers, domes & apex acropolis —
     so top and bottom halves share 100% continuous sand-cast patina, ORM, normal & 64-step POM!
  2. Rich organic 12-archetype Old City Jerusalem structure variety (open colonnade bridges, diagonal
     stepped stone stairways, flared chalice towers, embossed filigree sanctuaries, ribbed & conical
     rotundas, vaulted barrel-roof bazaars, sawtooth ramparts, square belfries, domed courtyards,
     asymmetric pitched gables, 10 slender minarets, hero Mary Magdalene / Menorah / Lion / Temple
     Pediment landmarks & dense terraced top-down Apex Acropolis + Dome of the Rock).
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
from mathutils import Matrix, Vector

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_jerusalem_sphere_engine import build_unified_jerusalem_globe
from blender.rooms.jerusalem.build_k020_masterpiece import (
    make_beveled_hex_tier,
    make_champagne_gold_mat,
    make_k020_2line_plaque,
    make_nero_granite_mat,
    unify_uvs,
)
from blender.rooms.jerusalem.build_m03_trophies_masterpiece import (
    _compute_helix_arclengths,
    build_helical_gold_ribbon,
    make_basketweave_jerusalem_plaque,
    make_beveled_box,
    make_charcoal_granite_mat,
    make_helical_gold_ribbon_mat,
    make_rose_jerusalem_marble_mat,
    make_turned_foot,
)
from blender.rooms.jerusalem.build_pass7_jerusalem import make_antique_bronze_mat

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem"
PANO_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/sphere_photo_work"
NB3_DIR = "/workspace/meisler-nanobanana"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7_spheres_v2"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jerusalem")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jerusalem")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def build_sphere_v2(cfg):
    sku = cfg["sku"]
    reset_scene()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    if cfg["mode"] == "warm_bronze":
        mat_collar = make_antique_bronze_mat(f"FM_{sku}_CollarBronze", base_rgb=(0.74, 0.57, 0.31), metallic=0.94, roughness=0.22, seed=cfg["seed"] + 5, polished=True)
    else:
        mat_collar = make_champagne_gold_mat(f"FM_{sku}_CollarGold", polished=True, seed=cfg["seed"] + 5)

    # 1. Exact 3-tier or 4-tier Nero Assoluto granite hex pedestal + turned swivel collar + plaque/sig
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

    rc0, z0_0, z1_0, _ = cfg["hex_tiers"][0]
    y_front = -(rc0 * math.cos(math.radians(30.0))) - 0.00055
    if cfg.get("use_k020_plaque"):
        ped_parts.append(make_k020_2line_plaque(cx=0.0, y_front=y_front + 0.00055, cz=0.5 * (z0_0 + z1_0), width_m=0.059, height_m=0.0175))
    else:
        sig_w = rc0 * cfg.get("sig_w_ratio", 0.36)
        ped_parts.append(make_gold_sig_quad(sku, width=sig_w, cx=0.0, cz=0.5 * (z0_0 + z1_0), y_front=y_front))

    unify_uvs(ped_parts)
    join_objects(ped_parts, name=f"{sku}_Pedestal")

    # 2. Unified Full-Sphere PBR + POM Revolving Globe (Bottom + Equator + 12-Archetype Upper Old City + Apex!)
    pano_path = os.path.join(PANO_BASE, sku, "pano_2048.png")
    hmap_out = os.path.join(OUT_STG, f"{sku}-height.webp")
    globe_obj = build_unified_jerusalem_globe(
        sku=sku,
        pano_path=pano_path,
        y_top=cfg["y_top"],
        y_bot=cfg["y_bot"],
        roll_frac=cfg["roll_frac"],
        mode=cfg["mode"],
        seed=cfg["seed"] + 15,
        out_hmap_path=hmap_out,
        mat_name=f"FM_{sku}_PhotoSphere",
        n_tiers=cfg["n_tiers"],
        n_merlons=cfg["n_merlons"],
        merlon_scale=cfg.get("merlon_scale", 1.0),
        gold_wall_ratio=cfg.get("gold_wall_ratio", 0.18),
        front_menorah=cfg.get("front_menorah", False),
        finial_scale=cfg.get("finial_scale", 1.08),
        mini_mode=cfg.get("mini_mode", False),
    )

    bpy.context.view_layer.objects.active = globe_obj
    z_target_bot = c_z1 - 0.0020
    z_target_top = cfg["dims_cm"]["height"] / 100.0
    s_z = (z_target_top - z_target_bot) / (0.4535 - 0.1375)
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

    ref_img = os.path.join(REF_BASE, sku, cfg["ref_file"])
    render_verification_views(
        sku, ref_img,
        os.path.join(OUT_CMP, f"{sku}_v2_front.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=42.0, alt_elev_deg=20.0,
        samples=28, res=580, dist_mult=2.40,
    )
    # Extra high-angle + TOP-DOWN (+74 deg!) verification view so top-half textures & apex variety are inspected directly!
    render_verification_views(
        f"{sku}_TOP", os.path.join(REF_BASE, "K020", "01.jpg"),
        os.path.join(OUT_CMP, f"{sku}_v2_topdown.png"),
        front_az_deg=-25.0, front_elev_deg=48.0, alt_az_deg=20.0, alt_elev_deg=74.0,
        samples=24, res=540, dist_mult=2.20,
    )

    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True, revolve_obj_name="RevolveGlobe")
    print(f"[{sku}] Unified Full-Sphere V2 DONE -> {out_glb}", flush=True)


def build_trophy_v2(sku, is_rose_marble=False):
    """Rebuild M03A / M03B Jerusalem Trophy with unified full-sphere PBR/POM architectural mini-globe!"""
    reset_scene()
    mat_gold_pol = make_champagne_gold_mat(f"FM_{sku}_ChampagneGold_Pol", polished=True, seed=305)
    mat_stone = make_rose_jerusalem_marble_mat(f"FM_{sku}_RoseMarble", seed=320) if is_rose_marble else make_charcoal_granite_mat(f"FM_{sku}_CharcoalGranite", seed=310)
    pts_rib, us_rib, total_rib = _compute_helix_arclengths(n_seg=160)
    ribbon_h = 0.0124
    mat_ribbon = make_helical_gold_ribbon_mat(sku, pts_rib, us_rib, total_rib, ribbon_h=ribbon_h)

    # 1. Exact slanted stone base + square column + 4 brass feet + basketweave JERUSALEM plaque + helical gold ribbon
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

    dy_sl, dz_sl = y_f1 - y_f0, z_f1 - z_f0
    tilt_rad = math.atan2(dy_sl, dz_sl)
    cy_p = 0.5 * (y_f0 + y_f1) - 0.0012 * math.cos(tilt_rad)
    cz_p = 0.5 * (z_f0 + z_f1) + 0.0012 * math.sin(tilt_rad)

    ribbon_obj = build_helical_gold_ribbon(sku, pts_rib, us_rib, mat_ribbon, mat_gold_pol, ribbon_h=ribbon_h)
    # Record every ribbon vertex's (r, z) for exact 360-degree axisymmetric clearance proof against RevolveGlobe!
    rib_rz = [(math.hypot(v.co.x, v.co.y), v.co.z) for v in ribbon_obj.data.vertices]

    static_parts = [
        new_mesh_obj(f"{sku}_SlantedBase", bm_b, mat=mat_stone, smooth=False, box_uv_scale=7.5),
        make_beveled_box(f"{sku}_SquareColumn", (0.051, 0.051, 0.068), (0.0, 0.0, 0.0795), bevel=0.0014, mat=mat_stone),
        make_turned_foot(f"{sku}_SwivelStem", 0.0, 0.0, 0.1130, r_top=0.0072, r_bot=0.0140, h=0.0285, mat=mat_gold_pol, stepped=True),
        make_basketweave_jerusalem_plaque(sku, width_m=0.068, height_m=0.024, cx=0.0, cy=cy_p, cz=cz_p, tilt_x_rad=tilt_rad),
        ribbon_obj,
    ]
    foot_h = 0.0132 if not is_rose_marble else 0.0104
    for idx, (fx, fy) in enumerate([(-0.038, -0.058), (+0.038, -0.058), (-0.038, +0.043), (+0.038, +0.043)]):
        static_parts.append(
            make_turned_foot(f"{sku}_Foot_{idx}", fx, fy, 0.000, r_top=0.0068, r_bot=0.0078, h=foot_h, mat=mat_gold_pol, stepped=(not is_rose_marble))
        )
    unify_uvs(static_parts)
    join_objects(static_parts, name=f"{sku}_PedestalAndRibbon")

    # 2. Unified Full-Sphere PBR + POM Revolving Mini-Jerusalem Sphere inside the golden spiral ribbon!
    pano_path = os.path.join(PANO_BASE, "K020", "pano_2048.png")
    hmap_out = os.path.join(OUT_STG, f"{sku}-height.webp")
    globe_obj = build_unified_jerusalem_globe(
        sku=sku,
        pano_path=pano_path,
        y_top=0.560, y_bot=0.945, roll_frac=0.036,
        mode="silver_gold",
        seed=385 if not is_rose_marble else 389,
        out_hmap_path=hmap_out,
        mat_name=f"FM_PBR_{sku}_PhotoSphere",  # Matches POM_PRESETS.sculpt `/^FM_PBR_/i` across BOTH halves!
        n_tiers=6, n_merlons=50, merlon_scale=1.18,
        gold_wall_ratio=0.14, front_menorah=True, finial_scale=1.18, mini_mode=True,
    )
    bpy.context.view_layer.objects.active = globe_obj
    # Fit cleanly above lower coil (z_bot = 0.1395m > lower coil top 0.1297m) and well inside upper halo (r_in = 0.0537m)!
    z_bot, z_top = 0.1395, 0.2300
    s_z = (z_top - z_bot) / (0.4535 - 0.1375)
    s_xy = 0.264  # 0.158 * 0.264 = 0.0417m (max bastion turret 0.0445m vs ribbon r_in = 0.0537m -> >9mm clearance!)
    for v in globe_obj.data.vertices:
        v.co.x *= s_xy
        v.co.y *= s_xy
        v.co.z = z_bot + (v.co.z - 0.1375) * s_z

    # Exact 360° axisymmetric clearance verification: prove NO ribbon vertex can EVER touch ANY rotated sphere vertex!
    # For every sphere vertex (r_s, z_s) and every ribbon vertex (r_r, z_r), the minimum 3D distance across ALL
    # rotation angles around Z is sqrt((r_r - r_s)^2 + (z_r - z_s)^2) if r_r >= r_s, or NEGATIVE if inside the revolution hull!
    z_bins = {}
    for v in globe_obj.data.vertices:
        rs = math.hypot(v.co.x, v.co.y)
        zb = int(round(v.co.z * 500))  # 2mm vertical bins
        if rs > z_bins.get(zb, 0.0):
            z_bins[zb] = rs
    sphere_hull = [(zb / 500.0, rm) for zb, rm in z_bins.items()]
    min_clear_m = 1e9
    penetrations = 0
    for rr, zr in rib_rz:
        # Check if (rr, zr) lies inside the axisymmetric revolution hull at height zr
        local_rmax = max((rm for zs, rm in sphere_hull if abs(zs - zr) <= 0.0025), default=0.0)
        if local_rmax > 0.0 and rr <= local_rmax:
            penetrations += 1
        d_min = min(math.hypot(max(0.0, rr - rm), zr - zs) for zs, rm in sphere_hull)
        if d_min < min_clear_m:
            min_clear_m = d_min
    print(f"[{sku}] 360-DEG RIBBON CLEARANCE AUDIT: penetrations={penetrations}, min_clearance={min_clear_m * 1000:.2f} mm", flush=True)
    assert penetrations == 0 and min_clear_m >= 0.0040, f"[{sku}] RIBBON PENETRATION OR TIGHT CLEARANCE: pen={penetrations}, min={min_clear_m*1000:.2f}mm"

    pivot = Vector((0.0, 0.0, 0.184))
    for v in globe_obj.data.vertices:
        v.co -= pivot
    globe_obj.data.update()
    globe_obj.location = pivot

    ref_p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    render_verification_views(
        sku, ref_p,
        os.path.join(OUT_CMP, f"{sku}_v2_front.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=24.0,
        samples=28, res=560, dist_mult=2.40,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, {"height": 23.0, "width": 10.0, "length": 13.0}, preserve_aspect=True, revolve_obj_name="RevolveGlobe")
    print(f"[{sku}] Unified Trophy V2 DONE -> {out_glb}", flush=True)


SPHERE_SPECS = [
    {
        "sku": "K020", "mode": "silver_gold", "seed": 201, "ref_file": "00.png",
        "use_k020_plaque": True,
        "dims_cm": {"height": 45.0, "width": 35.0, "length": 35.0},
        "hex_tiers": [
            (0.1455, 0.0000, 0.0300, 0.0020),
            (0.1210, 0.0285, 0.0535, 0.0018),
            (0.0940, 0.0520, 0.0755, 0.0016),
            (0.0445, 0.0740, 0.1275, 0.0014),
        ],
        "collar": (0.0245, 0.0235, 0.1265, 0.1400),
        "y_top": 0.560, "y_bot": 0.945, "roll_frac": 0.036,
        "n_tiers": 8, "n_merlons": 76, "gold_wall_ratio": 0.14, "finial_scale": 1.06,
    },
    {
        "sku": "K020-2", "mode": "dark_bronze", "seed": 310, "ref_file": "00.jpg",
        "dims_cm": {"height": 45.0, "width": 35.0, "length": 35.0},
        "hex_tiers": [
            (0.1455, 0.0000, 0.0295, 0.0020),
            (0.1205, 0.0280, 0.0525, 0.0018),
            (0.0935, 0.0510, 0.0745, 0.0016),
            (0.0450, 0.0730, 0.1200, 0.0014),
        ],
        "collar": (0.0245, 0.0235, 0.1190, 0.1335),
        "sig_w_ratio": 0.34,
        "y_top": 0.545, "y_bot": 0.955, "roll_frac": 0.0,
        "n_tiers": 8, "n_merlons": 76, "gold_wall_ratio": 0.18, "finial_scale": 1.06,
    },
    {
        "sku": "K010", "mode": "silver_gold", "seed": 320, "ref_file": "00.png",
        "dims_cm": {"height": 32.0, "width": 23.0, "length": 23.0},
        "hex_tiers": [
            (0.0980, 0.0000, 0.0245, 0.0016),
            (0.0745, 0.0235, 0.0475, 0.0015),
            (0.0355, 0.0465, 0.0885, 0.0013),
        ],
        "collar": (0.0180, 0.0172, 0.0875, 0.0995),
        "sig_w_ratio": 0.37,
        "y_top": 0.565, "y_bot": 0.945, "roll_frac": 0.0,
        "n_tiers": 8, "n_merlons": 68, "merlon_scale": 1.05, "gold_wall_ratio": 0.22, "finial_scale": 1.12,
    },
    {
        "sku": "K150", "mode": "silver_gold", "seed": 330, "ref_file": "00.jpg",
        "dims_cm": {"height": 26.0, "width": 15.0, "length": 14.0},
        "hex_tiers": [
            (0.0680, 0.0000, 0.0255, 0.0014),
            (0.0500, 0.0245, 0.0485, 0.0013),
            (0.0230, 0.0475, 0.0885, 0.0011),
        ],
        "collar": (0.0145, 0.0138, 0.0875, 0.0990),
        "sig_w_ratio": 0.42,
        "y_top": 0.595, "y_bot": 0.945, "roll_frac": 0.0,
        "n_tiers": 7, "n_merlons": 60, "merlon_scale": 1.12, "gold_wall_ratio": 0.20,
        "front_menorah": True, "finial_scale": 1.18, "mini_mode": True,
    },
    {
        "sku": "K200", "mode": "silver_gold", "seed": 340, "ref_file": "00.jpg",
        "dims_cm": {"height": 22.0, "width": 14.0, "length": 12.0},
        "hex_tiers": [
            (0.0660, 0.0000, 0.0240, 0.0013),
            (0.0485, 0.0230, 0.0445, 0.0012),
            (0.0218, 0.0435, 0.0825, 0.0010),
        ],
        "collar": (0.0132, 0.0126, 0.0815, 0.0920),
        "sig_w_ratio": 0.42,
        "y_top": 0.615, "y_bot": 0.955, "roll_frac": 0.02,
        "n_tiers": 6, "n_merlons": 52, "merlon_scale": 1.18, "gold_wall_ratio": 0.20,
        "finial_scale": 1.24, "mini_mode": True,
    },
    {
        "sku": "K200-2", "mode": "warm_bronze", "seed": 350, "ref_file": "00.jpg",
        "dims_cm": {"height": 22.0, "width": 14.0, "length": 12.0},
        "hex_tiers": [
            (0.0660, 0.0000, 0.0240, 0.0013),
            (0.0485, 0.0230, 0.0445, 0.0012),
            (0.0218, 0.0435, 0.0825, 0.0010),
        ],
        "collar": (0.0132, 0.0126, 0.0815, 0.0920),
        "sig_w_ratio": 0.42,
        "y_top": 0.610, "y_bot": 0.955, "roll_frac": 0.025,
        "n_tiers": 6, "n_merlons": 52, "merlon_scale": 1.18, "gold_wall_ratio": 0.24,
        "finial_scale": 1.24, "mini_mode": True,
    },
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
    for cfg in SPHERE_SPECS:
        if only and cfg["sku"] not in only:
            continue
        build_sphere_v2(cfg)
    if not only or "M03A" in only:
        build_trophy_v2("M03A", is_rose_marble=False)
    if not only or "M03B" in only:
        build_trophy_v2("M03B", is_rose_marble=True)
    print("ALL 8 JERUSALEM SPHERES & TROPHIES V2 COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
