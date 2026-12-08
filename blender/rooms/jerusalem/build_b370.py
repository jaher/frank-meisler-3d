"""
Blender model builder for B370: JERUSALEM WALL PANEL
Catalog dimensions: H 49.0 x W 64.5 x L 25.0 cm (wall-mounted).
Matches B370/00.jpg:
- Arch-topped black obsidian backboard resting on projecting beveled obsidian bottom shelf
- Curved golden Hebrew scroll banner ('כי מציון תצא תורה ודבר ה׳ מירושלים') following upper arch
- Rolling luminous sculpted golden Judean hills across upper skyline
- Panoramic dense 4-tier silver & gold Jerusalem cityscape (overhanging edges, classical pediment upper-left,
  golden-capped minaret far-right, hollowed dark arched windows & golden domes throughout)
- Dramatic stepped high-relief silver rampart walls (ascending diagonal underside on right,
  gold sawtooth merlons left, gold merlon caps & gold double-window + gold oriel bay on right)
- Monumental projecting central Lion's Gate pavilion: twin fluted gold columns per side, gold-studded dark arch,
  latticed silver gate with gold filigree tympanum, twin obsidian plaques with rampant gold Lions of Judah
  flanking a crenellated silver oriel balcony, crowned directly behind by a large golden Dome of the Rock!
"""

import math
import os
import random
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import (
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
    make_lion_relief,
    make_arch_building_bm,
    make_textured_quad,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/B370"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem/B370.png"
OUT_GLB = "/workspace/models/jerusalem/B370.glb"
DIMS_CM = {"height": 49.0, "width": 64.5, "length": 25.0}


def make_curved_scroll_banner(name, span_x, z_edge, z_peak, ribbon_h, y_front, depth, mat):
    """Curved golden Hebrew scroll banner with rolled scroll ends hugging top arch."""
    bm = bmesh.new()
    segs = 32
    y0 = y_front - depth
    y1 = y_front
    f_bot, f_top, b_bot, b_top = [], [], [], []
    for i in range(segs + 1):
        u = i / segs
        x = (u - 0.5) * span_x
        par = 1.0 - ((u - 0.5) * 2.0) ** 2
        zc = z_edge + (z_peak - z_edge) * par
        f_bot.append(bm.verts.new((x, y0, zc - ribbon_h * 0.5)))
        f_top.append(bm.verts.new((x, y0, zc + ribbon_h * 0.5)))
        b_bot.append(bm.verts.new((x, y1, zc - ribbon_h * 0.5)))
        b_top.append(bm.verts.new((x, y1, zc + ribbon_h * 0.5)))

    uv = bm.loops.layers.uv.verify()
    for i in range(segs):
        u0, u1 = i / segs, (i + 1) / segs
        ff = bm.faces.new((f_bot[i], f_bot[i + 1], f_top[i + 1], f_top[i]))
        for loop, uvco in zip(ff.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            loop[uv].uv = uvco
        bm.faces.new((b_bot[i + 1], b_bot[i], b_top[i], b_top[i + 1]))
        bm.faces.new((f_top[i], f_top[i + 1], b_top[i + 1], b_top[i]))
        bm.faces.new((b_bot[i], b_bot[i + 1], f_bot[i + 1], f_bot[i]))
    bm.faces.new((b_bot[0], f_bot[0], f_top[0], b_top[0]))
    bm.faces.new((f_bot[-1], b_bot[-1], b_top[-1], f_top[-1]))
    return new_mesh_obj(name, bm, mat=mat, smooth=False, box_uv_scale=None)


def build():
    reset_scene()
    mats = get_material_palette()
    silver = mats["silver"]
    silver_city = mats["silver_chased_city"]
    silver_satin = mats["silver_chased_city"]
    silver_dark = mats["silver_dark"]
    gold = mats["gold"]
    gold_ant = mats["gold_antique"]
    gold_pol = mats["gold_polished"]
    dark = mats["cavity_dark"]
    obs = mats["black_granite"]

    rng = random.Random(370)
    objs = []

    W = 0.610  # obsidian backboard width (buildings slightly overhang to 0.645 m!)
    H = 0.490
    back_t = 0.022
    y_back = 0.0  # front surface of black backboard sits at y = 0, extending toward +y (wall)

    # 1. Arch-topped Matte Black Obsidian Backboard + Projecting Beveled Bottom Plinth Ledge
    arch_pts = [(-W * 0.5, 0.020), (W * 0.5, 0.020), (W * 0.5, 0.378)]
    for i in range(1, 32):
        t = i / 32.0
        x = W * 0.5 - t * W
        par = 1.0 - (x / (W * 0.5)) ** 2
        z = 0.378 + (H - 0.378) * par
        arch_pts.append((x, z))
    arch_pts.append((-W * 0.5, 0.378))
    objs.append(make_extruded_poly("ObsidianBackboard", arch_pts, back_t, plane="XZ",
                                   offset_axis=y_back + back_t * 0.5, bevel=0.002, mat=obs, smooth=True))

    # Projecting beveled black obsidian bottom ledge shelf (matches B370/00.jpg!)
    ledge_d = 0.145
    objs.append(make_beveled_box("BottomLedge", (W + 0.024, ledge_d, 0.024),
                                 (0.0, y_back + back_t - ledge_d * 0.5, 0.012), bevel=0.0025, mat=obs))

    # 2. Curved Golden Hebrew Banner hugging top arch ('כי מציון תצא תורה ודבר ה׳ מירושלים')
    banner_mat = make_hebrew_banner_material(
        "FM_B370_Banner", "כי מציון תצא תורה ודבר ה' מירושלים",
        bg_rgb=(232, 192, 92), ink_rgb=(64, 42, 12), font_size=48
    )
    objs.append(make_curved_scroll_banner(
        "TopHebrewBanner", span_x=0.345, z_edge=0.436, z_peak=0.470,
        ribbon_h=0.022, y_front=y_back - 0.003, depth=0.010, mat=banner_mat
    ))

    # 3. Continuous Organically Sculpted Golden Judean Mountain Range (ONE flowing sculpted relief mesh!)
    bm_hills = bmesh.new()
    nx_h, nz_h = 64, 14
    h_grid = []
    for iz in range(nz_h + 1):
        vz = iz / nz_h
        row = []
        for ix in range(nx_h + 1):
            ux = ix / nx_h
            x = (ux - 0.5) * 0.54
            # Flowing multi-peak Judean mountain silhouette matching B370/00.jpg!
            ridge_z = (
                0.358
                + 0.072 * math.exp(-((x - 0.005) / 0.115) ** 2)
                + 0.036 * math.exp(-((x + 0.120) / 0.068) ** 2)
                + 0.032 * math.exp(-((x - 0.135) / 0.065) ** 2)
                + 0.020 * math.exp(-((x + 0.215) / 0.048) ** 2)
                + 0.018 * math.exp(-((x - 0.220) / 0.048) ** 2)
                + 0.014 * math.sin(x * 38.0) * math.exp(-(x / 0.22) ** 2)
            )
            base_z = 0.305
            z = base_z + vz * (ridge_z - base_z)
            # Bulge forward smoothly in middle of mountain slope, tapering flat to backboard at top edge!
            envelope = math.sin(vz * math.pi) * (1.0 - (abs(x) / 0.29) ** 2.4)
            envelope = max(0.0, envelope)
            undul = 0.65 + 0.35 * math.cos(x * 26.0 + vz * 3.0)
            y = y_back - 0.004 - 0.036 * envelope * undul
            row.append(bm_hills.verts.new((x, y, z)))
        h_grid.append(row)
    for iz in range(nz_h):
        for ix in range(nx_h):
            bm_hills.faces.new((h_grid[iz][ix], h_grid[iz][ix + 1], h_grid[iz + 1][ix + 1], h_grid[iz + 1][ix]))
    objs.append(new_mesh_obj("JudeanMountainRange", bm_hills, mat=gold_ant, smooth=True))

    # 4. Dense Panoramic 5-Tier Silver & Gold Old City Skyline climbing right into the golden hills!
    bm_silv = bmesh.new()
    bm_cav = bmesh.new()
    bm_gold = bmesh.new()

    # Tucked dark recessed backing strictly BELOW the topmost houses (never peeks out above!)
    sub_pts = [
        (-0.300, 0.220), (0.300, 0.220), (0.300, 0.305),
        (0.200, 0.328), (0.095, 0.352), (0.0, 0.362),
        (-0.095, 0.352), (-0.200, 0.328), (-0.300, 0.305),
    ]
    objs.append(make_extruded_poly("SkylineCore", sub_pts, 0.032, plane="XZ",
                                   offset_axis=y_back - 0.018, mat=dark))

    tiers = [
        # (z_base, y_pos, n_bldgs, span_x, bldg_h_range, depth)
        (0.224, y_back - 0.088, 19, 0.618, (0.042, 0.058), 0.036),
        (0.262, y_back - 0.072, 18, 0.602, (0.040, 0.056), 0.034),
        (0.298, y_back - 0.056, 17, 0.562, (0.036, 0.052), 0.030),
        (0.332, y_back - 0.042, 14, 0.455, (0.032, 0.046), 0.026),
        (0.362, y_back - 0.028, 10, 0.290, (0.026, 0.038), 0.022),
    ]
    for t_idx, (zb, yp, cnt, span, h_rng, bd) in enumerate(tiers):
        step = span / cnt
        for i in range(cnt):
            bx = -span * 0.5 + (i + 0.5) * step + rng.uniform(-step * 0.18, step * 0.18)
            edge_drop = ((bx / 0.32) ** 2) * (0.032 if t_idx >= 2 else 0.014)
            bw = step * rng.uniform(0.88, 1.16)
            bh = rng.uniform(h_rng[0], h_rng[1])
            na = 2 if bw > 0.032 else 1

            if t_idx == 2 and i == 3:
                rf = "pediment"  # Classical Temple pediment upper-left!
                mer = False
            elif t_idx == 1 and i == cnt - 1:
                rf = "minaret"
                mer = False
            else:
                r_pick = rng.random()
                rf = "dome" if r_pick < 0.68 else ("arch_roof" if r_pick < 0.84 else "flat")
                mer = (r_pick >= 0.80)

            m = Matrix.Translation((bx, yp + rng.uniform(-0.006, 0.006), zb - edge_drop + rng.uniform(-0.005, 0.005)))
            make_arch_building_bm(bm_silv, bm_cav, bm_gold, bw, bh, bd, m,
                                  n_arches=na, roof_style=rf, add_merlons=mer,
                                  arch_w_ratio=0.46, arch_h_ratio=0.52)

    objs.append(new_mesh_obj("PanelSkylineSilver", bm_silv, mat=silver_city, smooth=False))
    objs.append(new_mesh_obj("PanelSkylineDark", bm_cav, mat=dark, smooth=False))
    objs.append(new_mesh_obj("PanelSkylineGold", bm_gold, mat=gold, smooth=True))

    # Extra prominent golden-capped cylindrical minaret at far right (B370/00.jpg far right!)
    objs.append(make_lathe(
        "FarRightMinaret",
        [(0.013, 0.0), (0.013, 0.032), (0.015, 0.034), (0.015, 0.042),
         (0.011, 0.044), (0.011, 0.068), (0.013, 0.072), (0.010, 0.076)],
        segments=18, center=(0.285, y_back - 0.078, 0.278), mat=silver, smooth=True
    ))
    objs.append(make_dome("FarRightMinaretDome", radius=0.011, height_scale=1.35, segments=16, rings=8,
                          center=(0.285, y_back - 0.078, 0.352), mat=gold, finial=True))

    # 5. Stepped High-Relief Flanking Silver Rampart Walls (matching exact asymmetric silhouette!)
    # Far-left stepped multi-tier fortified watchtower bastion (x = -0.315..-0.248)
    objs.append(make_beveled_box("FarLeftTowerBase", (0.056, 0.095, 0.140), (-0.276, y_back - 0.056, 0.205), bevel=0.002, mat=silver_satin))
    objs.append(make_beveled_box("FarLeftTowerTop", (0.064, 0.105, 0.052), (-0.280, y_back - 0.062, 0.300), bevel=0.002, mat=silver))
    # Dark square machicolation cutouts on far-left tower
    for m in range(4):
        objs.append(make_beveled_box(f"FLMach_{m}", (0.008, 0.006, 0.014), (-0.302 + m * 0.014, y_back - 0.114, 0.306), bevel=0.0004, mat=dark))
    objs.append(make_beveled_box("FLWindow", (0.018, 0.008, 0.030), (-0.276, y_back - 0.105, 0.248), bevel=0.0005, mat=dark))

    # Left Rampart Wall (x = -0.258..-0.165, gold sawtooth battlements along top, twin lower portals + gold beads!)
    objs.append(make_beveled_box("LeftRampart", (0.098, 0.098, 0.168), (-0.212, y_back - 0.058, 0.172), bevel=0.002, mat=silver_satin))
    # Gold sawtooth battlements along left rampart parapet
    for m in range(6):
        mx = -0.254 + m * 0.016
        tri = [(mx - 0.007, 0.256), (mx + 0.007, 0.256), (mx, 0.270)]
        objs.append(make_extruded_poly(f"LeftTooth_{m}", tri, 0.012, plane="XZ", offset_axis=y_back - 0.102, mat=gold))
    # Twin dark portals at bottom of left rampart + 3 gold beads above
    for lx in (-0.232, -0.194):
        objs.append(make_beveled_box(f"LeftGate_{lx:.2f}", (0.026, 0.008, 0.042), (lx, y_back - 0.106, 0.108), bevel=0.0006, mat=dark))
    for rx in (-0.244, -0.212, -0.180):
        objs.append(make_lathe(f"LeftBead_{rx:.2f}", [(0.0, 0.0), (0.0045, 0.0), (0.0045, 0.004), (0.0, 0.005)],
                               segments=12, center=(rx, y_back - 0.108, 0.145), rot_euler=(math.pi / 2, 0, 0), mat=gold))
    # Circular gold medallion on upper left rampart
    objs.append(make_lathe("LeftGoldSeal", [(0.0, 0.0), (0.009, 0.0), (0.009, 0.005), (0.0, 0.006)],
                           segments=18, center=(-0.212, y_back - 0.108, 0.228), rot_euler=(math.pi / 2, 0, 0), mat=gold_ant))

    # Mid-left transitional silver bastion + recessed buttress sloping down to ledge (x = -0.168..-0.075)
    objs.append(make_beveled_box("MidLeftTower", (0.044, 0.115, 0.205), (-0.160, y_back - 0.066, 0.175), bevel=0.002, mat=silver))
    objs.append(make_beveled_box("MidLeftWall", (0.088, 0.112, 0.180), (-0.114, y_back - 0.068, 0.142), bevel=0.002, mat=silver_satin))
    # Gold Frank Meisler signature at lower mid-left buttress (exact photo detail!)
    sig_mat = make_signature_plaque_material("FM_B370_Sig", text="Frank Meisler", bg_mode="dark")
    objs.append(make_textured_quad("PanelSig", 0.036, 0.011, center=(-0.106, y_back - 0.126, 0.068), mat=sig_mat, thickness=0.002))

    # Right Rampart Wall with iconic ascending diagonal bottom silhouette (x = +0.078..+0.308)
    rw_pts = [
        (0.074, 0.056), (0.145, 0.082), (0.215, 0.118), (0.285, 0.158), (0.312, 0.220),
        (0.312, 0.290), (0.238, 0.290), (0.238, 0.260), (0.175, 0.260), (0.175, 0.242),
        (0.074, 0.242),
    ]
    objs.append(make_extruded_poly("RightRampart", rw_pts, 0.115, plane="XZ",
                                   offset_axis=y_back - 0.068, bevel=0.002, mat=silver_satin))
    # Gold merlon caps on right rampart wall (matching B370/00.jpg right side!)
    for mx, mz in [(0.132, 0.248), (0.146, 0.248), (0.160, 0.248),
                   (0.184, 0.268), (0.200, 0.268), (0.216, 0.268)]:
        objs.append(make_beveled_box(f"RMerlon_{mx:.2f}", (0.011, 0.018, 0.014), (mx, y_back - 0.120, mz), bevel=0.0005, mat=gold))
    # Gold double-window plaque on right bastion
    objs.append(make_beveled_box("RightGoldFrame", (0.032, 0.010, 0.038), (0.198, y_back - 0.124, 0.224), bevel=0.001, mat=gold_ant))
    for wx in (0.190, 0.206):
        objs.append(make_beveled_box(f"RightWin_{wx:.2f}", (0.009, 0.008, 0.024), (wx, y_back - 0.128, 0.224), bevel=0.0003, mat=dark))
    # Far-right projecting golden oriel bay window (x = +0.282, z = 0.222)
    objs.append(make_beveled_box("FarRightGoldOriel", (0.024, 0.024, 0.036), (0.280, y_back - 0.126, 0.224), bevel=0.0015, mat=gold))
    objs.append(make_beveled_box("FarRightOrielSlit", (0.007, 0.006, 0.018), (0.280, y_back - 0.138, 0.222), bevel=0.0003, mat=dark))
    # Dark arched recesses on right rampart
    for ax, az in [(0.098, 0.205), (0.140, 0.196), (0.166, 0.196)]:
        objs.append(make_beveled_box(f"RightArch_{ax:.2f}", (0.015, 0.008, 0.026), (ax, y_back - 0.126, az), bevel=0.0005, mat=dark))

    # 6. MONUMENTAL PROJECTING CENTRAL LION'S GATE PAVILION (projects all the way forward to y = -0.225 m!)
    gate_w = 0.158
    gate_h = 0.228
    gate_d = 0.210
    y_gate_front = y_back - gate_d
    objs.append(make_beveled_box("CentralGateMass", (gate_w, gate_d, gate_h),
                                 (0.0, y_back - gate_d * 0.5, 0.022 + gate_h * 0.5), bevel=0.0028, mat=silver_city))

    # LARGE Luminous Golden Dome of the Rock crowning directly behind the central gatehouse!
    objs.append(make_dome("CentralGoldenDome", radius=0.072, height_scale=0.82, segments=32, rings=14,
                          center=(0.0, y_back - gate_d * 0.62, 0.232), mat=gold_pol, finial=True))

    # Crenellated silver parapet along top of central gatehouse
    for side in (-1, 1):
        for m in range(3):
            mx = side * (0.036 + m * 0.020)
            objs.append(make_beveled_box(f"GateMerl_{side}_{m}", (0.014, 0.022, 0.018),
                                         (mx, y_gate_front + 0.012, 0.256), bevel=0.0008, mat=silver))

    # Projecting Central Silver Balcony / Oriel Turret atop center of gatehouse (with 3 crenellation merlons!)
    objs.append(make_beveled_box("GateCenterOriel", (0.044, 0.034, 0.072),
                                 (0.0, y_gate_front - 0.010, 0.238), bevel=0.0018, mat=silver))
    for k in (-1, 0, 1):
        objs.append(make_beveled_box(f"OrielMerl_{k}", (0.010, 0.018, 0.012),
                                     (k * 0.016, y_gate_front - 0.016, 0.278), bevel=0.0006, mat=silver))
    objs.append(make_beveled_box("GateOrielNiche", (0.022, 0.012, 0.034),
                                 (0.0, y_gate_front - 0.025, 0.232), bevel=0.0005, mat=dark))
    # Horizontal stone string-courses & stepped buttresses articulating left & right ramparts
    for bx, bz, bw, bh, by in [
        (-0.212, 0.205, 0.098, 0.008, y_back - 0.110),
        (-0.114, 0.228, 0.088, 0.010, y_back - 0.126),
        (0.130, 0.232, 0.105, 0.009, y_back - 0.128),
        (0.242, 0.254, 0.125, 0.009, y_back - 0.128),
    ]:
        objs.append(make_beveled_box(f"WallCourse_{bx:.2f}", (bw, 0.010, bh), (bx, by, bz), bevel=0.0008, mat=silver))
    for mx in (-0.145, -0.130, -0.115, -0.100, -0.085, 0.088, 0.102, 0.116):
        objs.append(make_beveled_box(f"MidMerl_{mx:.3f}", (0.009, 0.014, 0.012), (mx, y_back - 0.124, 0.244), bevel=0.0005, mat=silver))
    # 4 corbel dentils below center oriel
    for k in range(4):
        objs.append(make_beveled_box(f"OrielCorbel_{k}", (0.006, 0.014, 0.012),
                                     (-0.015 + k * 0.010, y_gate_front - 0.006, 0.196), bevel=0.0003, mat=silver_dark))

    # TWO Recessed Dark Obsidian Lion Plaques flanking center oriel + Rampant Gold Lions of Judah!
    for side in (-1, 1):
        lx = side * 0.052
        lz = 0.204
        objs.append(make_beveled_box(f"LionPlaque_{side}", (0.034, 0.010, 0.038),
                                     (lx, y_gate_front - 0.003, lz), bevel=0.001, mat=obs))
        objs.append(make_lion_relief(f"LionGold_{side}", width=0.024, height=0.028, depth=0.006,
                                     facing=-side, center=(lx, y_gate_front - 0.0085, lz), mat=gold))

    # Grand Recessed Semicircular Gate Archway + Ring of 15 Gleaming Gold Studs!
    arch_r = 0.056
    arch_cz = 0.114
    arch_pts = [(-arch_r, 0.024), (arch_r, 0.024), (arch_r, arch_cz)]
    for i in range(1, 20):
        a = (i / 20.0) * math.pi
        arch_pts.append((math.cos(a) * arch_r, arch_cz + math.sin(a) * arch_r))
    arch_pts.append((-arch_r, arch_cz))
    # Outer beveled silver-dark arch molding + recessed dark portal interior
    outer_pts = [(px * 1.16, pz if pz < 0.03 else arch_cz + (pz - arch_cz) * 1.16) for (px, pz) in arch_pts]
    objs.append(make_extruded_poly("GateArchMolding", outer_pts, 0.016, plane="XZ",
                                   offset_axis=y_gate_front - 0.006, bevel=0.002, mat=silver_dark, smooth=True))
    objs.append(make_extruded_poly("GateArchRecess", arch_pts, 0.012, plane="XZ",
                                   offset_axis=y_gate_front - 0.010, mat=dark, smooth=True))

    # 15 golden architectural stud-beads marching cleanly around the dark portal arch!
    for i in range(15):
        a = math.radians(12 + i * (156.0 / 14.0))
        bx = math.cos(a) * (arch_r * 0.90)
        bz = arch_cz + math.sin(a) * (arch_r * 0.90)
        bm_b = bmesh.new()
        bmesh.ops.create_uvsphere(bm_b, u_segments=8, v_segments=6, radius=0.0026)
        bmesh.ops.translate(bm_b, verts=bm_b.verts, vec=Vector((bx, y_gate_front - 0.0165, bz)))
        objs.append(new_mesh_obj(f"ArchStud_{i}", bm_b, mat=gold_pol, smooth=True))

    # TWO PAIRS of Fluted Golden Columns flanking the doorway!
    for side in (-1, 1):
        for off in (0.048, 0.062):
            cx = side * off
            col_prof = [
                (0.0062, 0.0), (0.0062, 0.008), (0.0052, 0.012),
                (0.0046, 0.016), (0.0044, 0.072), (0.0058, 0.078),
                (0.0066, 0.084), (0.0058, 0.088),
            ]
            objs.append(make_lathe(f"GateCol_{side}_{off:.3f}", col_prof, segments=14,
                                   center=(cx, y_gate_front - 0.014, 0.032), mat=gold_pol, smooth=True))

    # Silver Latticed Lion's Gate Door + Ornate Gold Filigree Tympanum + Threshold Step!
    objs.append(make_beveled_box("GateDoorFrame", (0.044, 0.010, 0.074),
                                 (0.0, y_gate_front - 0.014, 0.068), bevel=0.001, mat=silver))
    objs.append(make_beveled_box("GateDoorPanel", (0.034, 0.008, 0.064),
                                 (0.0, y_gate_front - 0.017, 0.066), bevel=0.0005, mat=silver_dark))
    # Crisp clipped horizontal & vertical silver lattice grillwork sitting neatly INSIDE the gate door!
    for k in range(-2, 3):
        objs.append(make_beveled_box(f"LatV_{k}", (0.0016, 0.003, 0.058), (k * 0.006, y_gate_front - 0.021, 0.066),
                                     bevel=0.0002, mat=silver))
    for k in range(-4, 5):
        objs.append(make_beveled_box(f"LatH_{k}", (0.030, 0.003, 0.0016), (0.0, y_gate_front - 0.021, 0.066 + k * 0.0068),
                                     bevel=0.0002, mat=silver))

    # Gold ornate arch tympanum directly above the silver door
    tym_pts = [(-0.026, 0.098), (0.026, 0.098), (0.026, 0.114)]
    for i in range(1, 14):
        a = (i / 14.0) * math.pi
        tym_pts.append((math.cos(a) * 0.026, 0.114 + math.sin(a) * 0.026))
    tym_pts.append((-0.026, 0.114))
    objs.append(make_extruded_poly("GateGoldTympanum", tym_pts, 0.008, plane="XZ",
                                   offset_axis=y_gate_front - 0.016, bevel=0.001, mat=gold_ant, smooth=True))

    # Curved projecting threshold step + gold filigree strip at bottom of gate
    objs.append(make_beveled_box("GateThreshold", (0.145, 0.026, 0.018),
                                 (0.0, y_gate_front - 0.012, 0.028), bevel=0.002, mat=silver_dark))
    objs.append(make_beveled_box("GateThresholdGold", (0.068, 0.008, 0.012),
                                 (0.0, y_gate_front - 0.024, 0.024), bevel=0.001, mat=gold_ant))

    join_objects(objs, name="B370_JerusalemWallPanel")

    render_verification_views(
        "B370", os.path.join(REF_DIR, "00.jpg"), OUT_CMP,
        front_az_deg=0.0, front_elev_deg=3.0,
        alt_az_deg=32.0, alt_elev_deg=12.0,
        samples=32, res=512, dist_mult=2.35
    )
    normalize_and_export_glb(OUT_GLB, DIMS_CM, preserve_aspect=True, is_wall=True)


if __name__ == "__main__":
    build()
