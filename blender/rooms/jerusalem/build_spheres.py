"""
Blender model builders for ALL SIX Revolving Jerusalem Spheres:
  - K020   : LARGE JERUSALEM SPHERE (H45 x W35 x L35 cm) — 4-tier hex granite, silver & 24k gold
  - K020-2 : LARGE BRONZE JERUSALEM SPHERE (H45 x W35 x L35 cm) — 4-tier hex granite, chocolate bronze
  - K010   : MEDIUM JERUSALEM SPHERE (H32 x W23 x L23 cm) — 3-tier hex granite, silver & 24k gold
  - K150   : THATCHER JERUSALEM SPHERE (H26 x W15 x L14 cm) — 3-tier hex granite, silver & 24k gold
  - K200   : MINI JERUSALEM SPHERE (H22 x W14 x L12 cm) — 3-tier hex granite, silver & 24k gold
  - K200-2 : MINI JERUSALEM SPHERE – BRONZE (H22 x W14 x L12 cm) — 3-tier hex granite, antique golden bronze

Exports `build_jerusalem_globe(...)` for reuse by M03A & M03B Jerusalem Trophies.
Preserves named child `RevolveGlobe` so Three.js slowly revolves the city sphere independently of the base!
"""

import math
import os
import random
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import get_material_palette
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_dome,
    make_stepped_hex_base,
    make_arch_building_bm,
    make_star_of_david,
    make_menorah_relief,
    make_lion_relief,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem"
GLB_BASE = "/workspace/models/jerusalem"


def build_jerusalem_globe(radius, center_z, mats, style="silver_gold",
                          density=1.0, seed=100, trophy_mode=False):
    """
    Build Frank Meisler's iconic Revolving Jerusalem Sphere globe centered at (0, 0, center_z).
    Returns a single joined mesh object named 'RevolveGlobe' whose origin sits at (0, 0, center_z)
    so rotating around Z in Blender (= Y in Three.js) revolves the sphere smoothly on its brass pivot!
    """
    rng = random.Random(seed)
    dark = mats["cavity_dark"]

    if style == "bronze_rich":
        m_main = mats["bronze_rich"]
        m_city = mats["bronze_chased_city"]
        m_city_gold = mats["bronze_chased_city"]
        m_satin = mats["bronze_dark"]
        m_accent = mats["bronze_highlight"]
        m_gold_hi = mats["bronze_chased_city"]
        m_core = mats["bronze_dark"]
        gold_wall_prob = 0.24
        gold_panel_mod = 4
    elif style == "bronze_gold":
        m_main = mats["bronze_gold"]
        m_city = mats["bronze_gold_chased_city"]
        m_city_gold = mats["bronze_gold_chased_city"]
        m_satin = mats["bronze_rich"]
        m_accent = mats["bronze_gold_hi"]
        m_gold_hi = mats["bronze_gold_chased_city"]
        m_core = mats["bronze_dark"]
        gold_wall_prob = 0.30
        gold_panel_mod = 3
    elif style == "silver_dominant":
        # M03A & M03B Trophy Sphere: ~85% bright chased silver with selective gold accents & domes!
        m_main = mats["silver"]
        m_city = mats["silver_chased_city"]
        m_city_gold = mats["gold_chased_city"]
        m_satin = mats["silver_satin"]
        m_accent = mats["gold"]
        m_gold_hi = mats["gold_chased_city"]
        m_core = dark
        gold_wall_prob = 0.12
        gold_panel_mod = 6
    else:
        m_main = mats["silver"]
        m_city = mats["silver_chased_city"]
        m_city_gold = mats["gold_chased_city"]
        m_satin = mats["silver_satin"]
        m_accent = mats["gold"]
        m_gold_hi = mats["gold_chased_city"]
        m_core = dark
        gold_wall_prob = 0.24
        gold_panel_mod = 3

    parts = []
    R = radius

    # 1. Inner Dark Oxidized Architectural Core Sphere (guarantees deep black alleys & window voids!)
    bm_core = bmesh.new()
    bmesh.ops.create_uvsphere(bm_core, u_segments=32, v_segments=20, radius=R * 0.87)
    parts.append(new_mesh_obj("_G_Core", bm_core, mat=m_core, smooth=True))

    # 2. Lower Sculpted Organic Judean Hills / Olive-Leaf Relief Cup (lat -90 deg to -30 deg)
    # Continuous flowing carved relief ridges (NO separate jellybean ovals!)
    bm_cup = bmesh.new()
    u_seg = 56
    v_seg = 16
    rings = []
    for iv in range(v_seg + 1):
        t = iv / v_seg
        lat = -math.pi * 0.48 + t * (math.pi * 0.32)  # -86 deg to -28 deg
        z_v = math.sin(lat) * R * 0.94
        r_base = math.cos(lat) * R * 0.96
        ring = []
        for iu in range(u_seg):
            az = (iu / u_seg) * math.tau
            # Crisp flowing rocky Judean hillside ridges & carved olive branches
            env = math.sin(t * math.pi)
            wave = 1.0 + 0.068 * math.sin(az * 7.0 + t * 8.0) * env
            wave += 0.042 * abs(math.cos(az * 13.0 - t * 5.2)) * env
            wave += 0.022 * math.sin(az * 21.0 + t * 11.0) * env
            rr = r_base * wave
            ring.append(bm_cup.verts.new((math.sin(az) * rr, -math.cos(az) * rr, z_v)))
        rings.append(ring)
    for iv in range(v_seg):
        for iu in range(u_seg):
            niu = (iu + 1) % u_seg
            bm_cup.faces.new((rings[iv][iu], rings[iv][niu], rings[iv + 1][niu], rings[iv + 1][iu]))
    pole_v = bm_cup.verts.new((0.0, 0.0, -R * 0.95))
    for iu in range(u_seg):
        niu = (iu + 1) % u_seg
        bm_cup.faces.new((pole_v, rings[0][niu], rings[0][iu]))
    parts.append(new_mesh_obj("_G_LowerBowl", bm_cup, mat=m_main, smooth=True))

    # 3. Continuous Curved Equatorial Fortified Old City Rampart Wall Belt (lat -33 deg to +5 deg!)
    # Sculpted projecting corner bastions, horizontal string-courses, arched city gates & Lion's Gate!
    n_panels = 18
    bm_wall_main = bmesh.new()
    bm_wall_gold = bmesh.new()
    bm_wall_dark = bmesh.new()
    bm_beads = bmesh.new()

    lat_bot = math.radians(-32)
    lat_top = math.radians(5)
    v_steps = 5

    for p in range(n_panels):
        az0 = (p / n_panels) * math.tau
        az1 = ((p + 1) / n_panels) * math.tau
        az_mid = (az0 + az1) * 0.5
        is_bastion = (p % 3 == 0)
        is_gold_panel = (p % gold_panel_mod == 1)
        bm_tgt = bm_wall_gold if is_gold_panel else bm_wall_main

        r_out_mult = 1.055 if is_bastion else 0.990
        r_in_mult = 0.87
        top_lift = math.radians(10.0) if is_bastion else lat_top

        # Curved panel shell
        u_sub = 3
        outer_grid, inner_grid = [], []
        for iv in range(v_steps + 1):
            tv = iv / v_steps
            lat = lat_bot + tv * (top_lift - lat_bot)
            flare = 0.95 + 0.08 * (tv ** 1.3)
            r_o = math.cos(lat) * R * r_out_mult * flare
            r_i = math.cos(lat) * R * r_in_mult
            zv = math.sin(lat) * R * 0.98
            o_row, i_row = [], []
            for iu in range(u_sub + 1):
                tu = iu / u_sub
                az = az0 + tu * (az1 - az0)
                o_row.append(bm_tgt.verts.new((math.sin(az) * r_o, -math.cos(az) * r_o, zv)))
                i_row.append(bm_tgt.verts.new((math.sin(az) * r_i, -math.cos(az) * r_i, zv)))
            outer_grid.append(o_row)
            inner_grid.append(i_row)

        for iv in range(v_steps):
            for iu in range(u_sub):
                bm_tgt.faces.new((outer_grid[iv][iu], outer_grid[iv][iu + 1], outer_grid[iv + 1][iu + 1], outer_grid[iv + 1][iu]))
                bm_tgt.faces.new((inner_grid[iv][iu + 1], inner_grid[iv][iu], inner_grid[iv + 1][iu], inner_grid[iv + 1][iu + 1]))
        for iu in range(u_sub):
            bm_tgt.faces.new((outer_grid[-1][iu], outer_grid[-1][iu + 1], inner_grid[-1][iu + 1], inner_grid[-1][iu]))
            bm_tgt.faces.new((inner_grid[0][iu], inner_grid[0][iu + 1], outer_grid[0][iu + 1], outer_grid[0][iu]))
        for iv in range(v_steps):
            bm_tgt.faces.new((inner_grid[iv][0], outer_grid[iv][0], outer_grid[iv + 1][0], inner_grid[iv + 1][0]))
            bm_tgt.faces.new((outer_grid[iv][-1], inner_grid[iv][-1], inner_grid[iv + 1][-1], outer_grid[iv + 1][-1]))

        # Raised vertical corner pilasters + horizontal parapet cornice trim breaking up flat wall panels!
        r_par = math.cos(top_lift) * R * r_out_mult * 1.02
        z_par = math.sin(top_lift) * R * 0.98
        arc_w = (az1 - az0) * r_par
        if is_bastion and p not in (0, 9):
            res_pil = bmesh.ops.create_cube(bm_wall_gold if style == "silver_gold" else bm_wall_main, size=1.0)
            bmesh.ops.scale(bm_wall_gold if style == "silver_gold" else bm_wall_main,
                            vec=(arc_w * 0.32, R * 0.08, R * 0.44), verts=res_pil["verts"])
            bmesh.ops.rotate(bm_wall_gold if style == "silver_gold" else bm_wall_main,
                             matrix=Matrix.Rotation(math.radians(-14), 3, "X"), verts=res_pil["verts"])
            bmesh.ops.rotate(bm_wall_gold if style == "silver_gold" else bm_wall_main,
                             matrix=Matrix.Rotation(az0, 3, "Z"), verts=res_pil["verts"])
            bmesh.ops.translate(bm_wall_gold if style == "silver_gold" else bm_wall_main,
                                vec=Vector((math.sin(az0) * R * 1.02, -math.cos(az0) * R * 1.02, -R * 0.16)),
                                verts=res_pil["verts"])

        # Crenellation Merlons + Pearled Machicolation Beads along top parapet edge!
        n_mer = 3 if is_bastion else 2
        bm_mer = bm_wall_gold if (is_bastion or p % 2 == 0) else bm_wall_main
        for m in range(n_mer):
            am = az0 + ((m + 0.5) / n_mer) * (az1 - az0)
            mw = (arc_w / n_mer) * 0.54
            mh = R * (0.072 if is_bastion else 0.054)
            md = R * 0.058
            res = bmesh.ops.create_cube(bm_mer, size=1.0)
            bmesh.ops.scale(bm_mer, vec=(mw, md, mh), verts=res["verts"])
            bmesh.ops.rotate(bm_mer, matrix=Matrix.Rotation(am, 3, "Z"), verts=res["verts"])
            bmesh.ops.translate(bm_mer, vec=Vector((math.sin(am) * r_par, -math.cos(am) * r_par, z_par + mh * 0.45)), verts=res["verts"])

        for b in range(4):
            ab = az0 + ((b + 0.5) / 4.0) * (az1 - az0)
            res_b = bmesh.ops.create_uvsphere(bm_beads, u_segments=6, v_segments=4, radius=R * 0.021)
            bmesh.ops.translate(bm_beads, vec=Vector((
                math.sin(ab) * (r_par + R * 0.015),
                -math.cos(ab) * (r_par + R * 0.015),
                z_par - R * 0.028
            )), verts=res_b["verts"])

        # Wall Openings & Landmarks: Arched Gates with steps, Oriel Bay Windows, Arrow-Slits!
        lat_mid = math.radians(-14)
        r_mid = math.cos(lat_mid) * R * r_out_mult * 1.01
        z_mid = math.sin(lat_mid) * R * 0.98
        panel_mat = Matrix.Translation((math.sin(az_mid) * r_mid, -math.cos(az_mid) * r_mid, z_mid)) @ Matrix.Rotation(az_mid, 4, "Z") @ Matrix.Rotation(math.radians(-14), 4, "X")

        if p in (2, 8, 14):
            # Recessed Arched City Gate with arched stone frame + stepped stairs!
            res_g = bmesh.ops.create_cube(bm_wall_gold, size=1.0)
            bmesh.ops.scale(bm_wall_gold, vec=(R * 0.21, R * 0.065, R * 0.25), verts=res_g["verts"])
            bmesh.ops.transform(bm_wall_gold, matrix=panel_mat, verts=res_g["verts"])
            res_d = bmesh.ops.create_cube(bm_wall_dark, size=1.0)
            bmesh.ops.scale(bm_wall_dark, vec=(R * 0.125, R * 0.078, R * 0.185), verts=res_d["verts"])
            bmesh.ops.translate(bm_wall_dark, vec=Vector((0, -R * 0.008, -R * 0.02)), verts=res_d["verts"])
            bmesh.ops.transform(bm_wall_dark, matrix=panel_mat, verts=res_d["verts"])
            for st in range(4):
                res_s = bmesh.ops.create_cube(bm_wall_gold, size=1.0)
                bmesh.ops.scale(bm_wall_gold, vec=(R * (0.15 + st * 0.015), R * (0.04 + st * 0.012), R * 0.022), verts=res_s["verts"])
                bmesh.ops.translate(bm_wall_gold, vec=Vector((0, -R * (0.018 + st * 0.006), -R * (0.115 + st * 0.022))), verts=res_s["verts"])
                bmesh.ops.transform(bm_wall_gold, matrix=panel_mat, verts=res_s["verts"])
        elif p in (0, 6, 12):
            res_o = bmesh.ops.create_cube(bm_wall_gold, size=1.0)
            bmesh.ops.scale(bm_wall_gold, vec=(R * 0.13, R * 0.07, R * 0.13), verts=res_o["verts"])
            bmesh.ops.translate(bm_wall_gold, vec=Vector((0, -R * 0.014, R * 0.04)), verts=res_o["verts"])
            bmesh.ops.transform(bm_wall_gold, matrix=panel_mat, verts=res_o["verts"])
            res_od = bmesh.ops.create_cube(bm_wall_dark, size=1.0)
            bmesh.ops.scale(bm_wall_dark, vec=(R * 0.055, R * 0.082, R * 0.068), verts=res_od["verts"])
            bmesh.ops.translate(bm_wall_dark, vec=Vector((0, -R * 0.020, R * 0.04)), verts=res_od["verts"])
            bmesh.ops.transform(bm_wall_dark, matrix=panel_mat, verts=res_od["verts"])
        else:
            # Arched window hood + dark embrasure slit
            res_hd = bmesh.ops.create_cube(bm_wall_gold, size=1.0)
            bmesh.ops.scale(bm_wall_gold, vec=(R * 0.09, R * 0.05, R * 0.032), verts=res_hd["verts"])
            bmesh.ops.translate(bm_wall_gold, vec=Vector((0, -R * 0.010, R * 0.075)), verts=res_hd["verts"])
            bmesh.ops.transform(bm_wall_gold, matrix=panel_mat, verts=res_hd["verts"])
            res_sl = bmesh.ops.create_cube(bm_wall_dark, size=1.0)
            bmesh.ops.scale(bm_wall_dark, vec=(R * 0.042, R * 0.052, R * 0.090), verts=res_sl["verts"])
            bmesh.ops.translate(bm_wall_dark, vec=Vector((0, -R * 0.008, R * 0.015)), verts=res_sl["verts"])
            bmesh.ops.transform(bm_wall_dark, matrix=panel_mat, verts=res_sl["verts"])

    parts.append(new_mesh_obj("_G_WallMain", bm_wall_main, mat=m_city, smooth=False))
    parts.append(new_mesh_obj("_G_WallGold", bm_wall_gold, mat=m_gold_hi, smooth=False))
    parts.append(new_mesh_obj("_G_WallDark", bm_wall_dark, mat=dark, smooth=False))
    parts.append(new_mesh_obj("_G_Beads", bm_beads, mat=m_main, smooth=True))

    # Signature Prominent Arched Hinged Lion's Gate Plaque facing front (az = 0 deg & 180 deg)!
    for lion_az in (0.0, math.pi):
        lat_l = math.radians(-14)
        rl = math.cos(lat_l) * R * 1.075
        zl = math.sin(lat_l) * R * 0.98
        pl_loc = Vector((math.sin(lion_az) * rl, -math.cos(lion_az) * rl, zl))
        frame = make_beveled_box(
            f"_G_LionFrame_{lion_az:.1f}", (R * 0.24, R * 0.055, R * 0.30),
            center=pl_loc, bevel=R * 0.010,
            rot_euler=(math.radians(-14), 0.0, lion_az), mat=m_main
        )
        parts.append(frame)
        lion_pos = Vector((math.sin(lion_az) * (rl + R * 0.030), -math.cos(lion_az) * (rl + R * 0.030), zl))
        lion = make_lion_relief(
            f"_G_Lion_{lion_az:.1f}", width=R * 0.19, height=R * 0.23, depth=R * 0.032,
            facing=1, center=lion_pos, rot_euler=(math.radians(-14), 0.0, lion_az), mat=m_accent
        )
        parts.append(lion)

    # 4. DENSE INTERLOCKED UPPER HEMISPHERE — TRUE CONICAL-DOME JERUSALEM SILHOUETTE!
    # Smoothly tapers inward to a rounded-conical apex crowned by the stepped citadel & golden dome
    # (eliminating the flat wedding-cake step look completely!).
    bm_city_main = bmesh.new()
    bm_city_gold = bmesh.new()
    bm_city_cav = bmesh.new()
    bm_city_domes = bmesh.new()

    tier_defs = [
        # (lat_deg, base_count, h_mult, d_mult, ring_r_factor, z_factor)
        (9.0,  int(round(22 * density)), 0.195, 0.140, 0.89, 0.15),
        (22.0, int(round(20 * density)), 0.190, 0.135, 0.82, 0.35),
        (36.0, int(round(17 * density)), 0.180, 0.128, 0.71, 0.54),
        (50.0, int(round(14 * density)), 0.170, 0.120, 0.56, 0.71),
        (63.0, int(round(10 * density)), 0.155, 0.112, 0.40, 0.84),
        (75.0, int(round(6 * density)),  0.135, 0.102, 0.24, 0.94),
    ]

    for t_idx, (lat_deg, cnt, h_mult, d_mult, r_fac, z_fac) in enumerate(tier_defs):
        ring_r = R * r_fac
        z_base = R * z_fac
        circ = math.tau * ring_r

        for i in range(cnt):
            az = (i / cnt) * math.tau + t_idx * 0.37 + rng.uniform(-0.08, 0.08)
            bw = (circ / cnt) * rng.uniform(0.92, 1.24)
            # Strong height & elevation irregularity breaks up concentric ring lines completely!
            bh = R * h_mult * rng.uniform(0.80, 1.38)
            bd = R * d_mult * rng.uniform(0.88, 1.18)
            z_jit = R * rng.uniform(-0.045, 0.045)
            r_jit = R * rng.uniform(-0.025, 0.025)
            na = 2 if (bw > R * 0.16 and rng.random() < 0.72) else 1

            r_pick = rng.random()
            if t_idx == 2 and i == 0:
                roof = "pediment"
                mer = False
            elif t_idx <= 2 and (i % 7 == 3):
                roof = "minaret"
                mer = False
            elif r_pick < 0.68:
                roof = "dome"
                mer = False
            elif r_pick < 0.86:
                roof = "arch_roof"
                mer = (rng.random() < 0.40)
            else:
                roof = "flat"
                mer = True

            rr = ring_r + r_jit
            px = math.sin(az) * rr
            py = -math.cos(az) * rr
            mat_b = Matrix.Translation((px, py, z_base + z_jit)) @ Matrix.Rotation(az, 4, "Z")

            is_gold_wall = (rng.random() < gold_wall_prob)
            bm_wall_t = bm_city_gold if is_gold_wall else bm_city_main
            bm_acc_t = bm_city_domes if (roof in ("dome", "pediment") or rng.random() < 0.60) else bm_city_main

            make_arch_building_bm(
                bm_wall_t, bm_city_cav, bm_acc_t,
                width=bw, height=bh, depth=bd,
                mat_offset_matrix=mat_b,
                n_arches=na, roof_style=roof, add_merlons=mer,
                arch_w_ratio=0.47, arch_h_ratio=0.55
            )

    parts.append(new_mesh_obj("_G_CityMain", bm_city_main, mat=m_city, smooth=False))
    parts.append(new_mesh_obj("_G_CityGold", bm_city_gold, mat=m_city_gold, smooth=False))
    parts.append(new_mesh_obj("_G_CityDark", bm_city_cav, mat=dark, smooth=False))
    parts.append(new_mesh_obj("_G_CityDomes", bm_city_domes, mat=m_accent, smooth=True))

    # Signature Upper-Hemisphere Relief Landmarks facing front!
    az_m = math.radians(8 if not trophy_mode else 16)
    rm = R * 0.84
    zm = R * 0.42
    m_pos = Vector((math.sin(az_m) * rm, -math.cos(az_m) * rm, zm))
    parts.append(make_beveled_box("_G_MenBack", (R * 0.17, R * 0.03, R * 0.16), m_pos, bevel=R * 0.004,
                                  rot_euler=(math.radians(22), 0, az_m), mat=dark))
    m_pos2 = Vector((math.sin(az_m) * (rm + R * 0.018), -math.cos(az_m) * (rm + R * 0.018), zm))
    parts.append(make_menorah_relief("_G_Menorah", R * 0.155, R * 0.138, R * 0.025,
                                     center=m_pos2, rot_euler=(math.radians(22), 0, az_m), mat=m_accent))

    az_s = math.radians(-22)
    rs = R * 0.57
    zs = R * 0.78
    s_pos = Vector((math.sin(az_s) * rs, -math.cos(az_s) * rs, zs))
    parts.append(make_beveled_box("_G_StarBack", (R * 0.13, R * 0.03, R * 0.13), s_pos, bevel=R * 0.004,
                                  rot_euler=(math.radians(40), 0, az_s), mat=dark))
    s_pos2 = Vector((math.sin(az_s) * (rs + R * 0.020), -math.cos(az_s) * (rs + R * 0.020), zs + R * 0.008))
    parts.append(make_star_of_david("_G_StarOfDavid", R * 0.062, R * 0.024,
                                    center=s_pos2, rot_euler=(math.radians(40), 0, az_s), mat=m_accent, ring=True))

    # 5. Stepped Citadel Apex Platform & Refined Compact Crowning Golden Dome (tapered conical apex!)
    cit1 = make_beveled_box("_G_Citadel1", (R * 0.36, R * 0.36, R * 0.12), (0, 0, R * 0.99), bevel=R * 0.008, mat=m_city)
    cit2 = make_beveled_box("_G_Citadel2", (R * 0.24, R * 0.24, R * 0.10), (0, 0, R * 1.09), bevel=R * 0.006, mat=m_city)
    parts.extend([cit1, cit2])
    for ang_d in (0, 90, 180, 270):
        ar = math.radians(ang_d)
        parts.append(make_beveled_box(
            f"_G_CitWin_{ang_d}", (R * 0.055, R * 0.028, R * 0.068),
            (math.sin(ar) * R * 0.125, -math.cos(ar) * R * 0.125, R * 1.09),
            bevel=R * 0.002, rot_euler=(0, 0, ar), mat=dark
        ))
    parts.append(make_dome("_G_CrownDome", radius=R * 0.088, height_scale=0.95, segments=22, rings=10,
                           center=(0.0, 0.0, R * 1.135), mat=m_accent, finial=True))
    for side in (-1, 1):
        parts.append(make_dome(f"_G_CrownSide_{side}", radius=R * 0.048, height_scale=0.82, segments=14, rings=6,
                               center=(side * R * 0.138, R * 0.03, R * 1.050), mat=m_accent, finial=False))

    globe = join_objects(parts, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, center_z))
    return globe


SPECS = {
    "K020": {
        "dims": {"height": 45.0, "width": 35.0, "length": 35.0},
        "style": "silver_gold",
        "ref": "K020/00.png",
        "radii_heights": [
            (0.145, 0.028),
            (0.120, 0.024),
            (0.096, 0.022),
            (0.048, 0.046),
        ],
        "collar_r": 0.025,
        "collar_h": 0.014,
        "sphere_r": 0.158,
        "density": 1.32,
        "sig_mode": "plaque",
        "sig_facet": 0,
        "seed": 20,
        "front_az": 0.0,
        "front_el": 10.0,
    },
    "K020-2": {
        "dims": {"height": 45.0, "width": 35.0, "length": 35.0},
        "style": "bronze_rich",
        "ref": "K020-2/00.jpg",
        "radii_heights": [
            (0.145, 0.028),
            (0.120, 0.024),
            (0.096, 0.022),
            (0.048, 0.046),
        ],
        "collar_r": 0.025,
        "collar_h": 0.014,
        "sphere_r": 0.158,
        "density": 1.32,
        "sig_mode": "script",
        "sig_facet": 0,
        "seed": 22,
        "front_az": -20.0,
        "front_el": 12.0,
    },
    "K010": {
        "dims": {"height": 32.0, "width": 23.0, "length": 23.0},
        "style": "silver_gold",
        "ref": "K010/00.png",
        "radii_heights": [
            (0.094, 0.025),
            (0.068, 0.024),
            (0.036, 0.038),
        ],
        "collar_r": 0.020,
        "collar_h": 0.012,
        "sphere_r": 0.112,
        "density": 1.15,
        "sig_mode": "script",
        "sig_facet": 0,
        "seed": 10,
        "front_az": 0.0,
        "front_el": 10.0,
    },
    "K150": {
        "dims": {"height": 26.0, "width": 15.0, "length": 14.0},
        "style": "silver_gold",
        "ref": "K150/00.jpg",
        "radii_heights": [
            (0.072, 0.027),
            (0.051, 0.023),
            (0.023, 0.040),
        ],
        "collar_r": 0.016,
        "collar_h": 0.011,
        "sphere_r": 0.072,
        "density": 1.02,
        "sig_mode": "script",
        "sig_facet": 0,
        "seed": 150,
        "front_az": 8.0,
        "front_el": 12.0,
    },
    "K200": {
        "dims": {"height": 22.0, "width": 14.0, "length": 12.0},
        "style": "silver_gold",
        "ref": "K200/00.jpg",
        "radii_heights": [
            (0.068, 0.021),
            (0.048, 0.020),
            (0.022, 0.033),
        ],
        "collar_r": 0.015,
        "collar_h": 0.009,
        "sphere_r": 0.068,
        "density": 0.94,
        "sig_mode": "script",
        "sig_facet": 0,
        "seed": 200,
        "front_az": -12.0,
        "front_el": 14.0,
    },
    "K200-2": {
        "dims": {"height": 22.0, "width": 14.0, "length": 12.0},
        "style": "bronze_gold",
        "ref": "K200-2/00.jpg",
        "radii_heights": [
            (0.068, 0.021),
            (0.048, 0.020),
            (0.022, 0.033),
        ],
        "collar_r": 0.015,
        "collar_h": 0.009,
        "sphere_r": 0.068,
        "density": 0.94,
        "sig_mode": "script",
        "sig_facet": 0,
        "seed": 202,
        "front_az": -12.0,
        "front_el": 14.0,
    },
}


def build_sku(sku):
    spec = SPECS[sku]
    reset_scene()
    mats = get_material_palette()
    if spec["style"] == "bronze_rich":
        mats["collar_mat"] = mats["gold_polished"]
    elif spec["style"] == "bronze_gold":
        mats["collar_mat"] = mats["gold_polished"]
    else:
        mats["collar_mat"] = mats["gold_polished"]

    base_objs, top_z = make_stepped_hex_base(
        mats, spec["radii_heights"], spec["collar_r"], spec["collar_h"] * 1.25,
        sig_mode=spec["sig_mode"], sig_facet_idx=spec["sig_facet"]
    )
    join_objects(base_objs, name=f"{sku}_Base")

    R = spec["sphere_r"]
    globe_cz = top_z + R * 0.91
    build_jerusalem_globe(
        radius=R, center_z=globe_cz, mats=mats,
        style=spec["style"], density=spec["density"], seed=spec["seed"]
    )

    render_verification_views(
        sku,
        os.path.join(REF_BASE, spec["ref"]),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=spec["front_az"], front_elev_deg=spec["front_el"],
        alt_az_deg=spec["front_az"] + 135.0, alt_elev_deg=22.0,
        samples=32, res=512, dist_mult=2.68
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True, revolve_obj_name="RevolveGlobe"
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
