"""
Blender model builder for L020: JERUSALEM PLAQUE
Catalog dimensions: H 21.0 x W 15.0 x L 8.5 cm.
Matches L020/00.png, 01.gif, 02.gif:
- Black polished granite rectangular base + gold Frank Meisler signature
- TWO glossy turned brass bun/ball feet supporting the plaque
- Rounded-corner upright silver tablet crowned by twin arched silver turrets + central dark cobalt Lapis cabochon
- Grand golden semicircular rising sun disc behind the upper crest
- Triple golden ornamental arches (central Hebrew-inscribed arch + two sweeping side arches) framing golden Judean hills
- Foreground gold fortified Old City walls, silver mosaic-framed central gate with filigree portal & openwork gold Star of David
- Dense silver & gold Old City houses with dark arched windows, golden Menorah (left), golden pediment (right), golden olive/cypress trees on lower rocky silver slopes
- Reverse relief: twin rampant gold Lions of Judah flanking crowned gold emblem + raised silver Psalm 137 verse
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import (
    get_material_palette,
    make_hebrew_banner_material,
    make_inscribed_silver_back_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_extruded_poly,
    make_granite_block_base,
    make_star_of_david,
    make_menorah_relief,
    make_lion_relief,
    make_arch_building_bm,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/L020"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem/L020.png"
OUT_GLB = "/workspace/models/jerusalem/L020.glb"
DIMS_CM = {"height": 21.0, "width": 15.0, "length": 8.5}


def make_curved_arch_band(name, center_x, center_z, r_in, r_out, depth, y_offset,
                          a_start=0.0, a_end=math.pi, segs=28, mat=None, with_uv=False):
    """Flat-faced semicircular gold arch band facing -Y (supports optional clean UV text)."""
    bm = bmesh.new()
    y0 = y_offset - depth * 0.5
    y1 = y_offset + depth * 0.5
    f_in, f_out, b_in, b_out = [], [], [], []
    for i in range(segs + 1):
        a = a_start + (i / segs) * (a_end - a_start)
        ca, sa = math.cos(a), math.sin(a)
        f_in.append(bm.verts.new((center_x + ca * r_in, y0, center_z + sa * r_in)))
        f_out.append(bm.verts.new((center_x + ca * r_out, y0, center_z + sa * r_out)))
        b_in.append(bm.verts.new((center_x + ca * r_in, y1, center_z + sa * r_in)))
        b_out.append(bm.verts.new((center_x + ca * r_out, y1, center_z + sa * r_out)))

    uv = bm.loops.layers.uv.verify() if with_uv else None
    for i in range(segs):
        # Front face (-Y)
        ff = bm.faces.new((f_in[i], f_out[i], f_out[i + 1], f_in[i + 1]))
        if with_uv:
            u0 = 1.0 - (i / segs)
            u1 = 1.0 - ((i + 1) / segs)
            for loop, uvco in zip(ff.loops, [(u0, 0.0), (u0, 1.0), (u1, 1.0), (u1, 0.0)]):
                loop[uv].uv = uvco
        # Back, outer, inner
        bm.faces.new((b_out[i], b_in[i], b_in[i + 1], b_out[i + 1]))
        bm.faces.new((f_out[i], b_out[i], b_out[i + 1], f_out[i + 1]))
        bm.faces.new((b_in[i], f_in[i], f_in[i + 1], b_in[i + 1]))
    # End caps
    bm.faces.new((b_in[0], b_out[0], f_out[0], f_in[0]))
    bm.faces.new((f_in[-1], f_out[-1], b_out[-1], b_in[-1]))

    return new_mesh_obj(name, bm, mat=mat, smooth=False if with_uv else True, box_uv_scale=None if with_uv else 8.0)


def build():
    reset_scene()
    mats = get_material_palette()
    silver = mats["silver"]
    silver_city = mats["silver_chased_city"]
    silver_satin = mats["silver_satin"]
    gold = mats["gold"]
    gold_city = mats["gold_chased_city"]
    gold_ant = mats["gold_antique"]
    gold_pol = mats["gold_polished"]
    dark = mats["cavity_dark"]
    lapis = mats["lapis"]

    objs = []

    # 1. Black granite rectangular base (W=10.6cm, H=3.3cm, D=6.8cm)
    base_objs, top_base_z = make_granite_block_base(mats, width=0.106, height=0.033, depth=0.068)
    objs.extend(base_objs)

    # 2. TWO glossy turned brass flattened ball/bun feet at x = +-3.05 cm
    foot_prof = [
        (0.0068, 0.0),
        (0.0088, 0.0022),
        (0.0094, 0.0046),
        (0.0084, 0.0070),
        (0.0062, 0.0088),
    ]
    for side in (-1, 1):
        objs.append(make_lathe(f"BrassFoot_{side}", foot_prof, segments=28,
                               center=(side * 0.0305, 0.0, top_base_z), mat=gold_pol, smooth=True))

    z0 = top_base_z + 0.0080  # bottom of silver plaque
    W = 0.146
    H_body = 0.130  # main rounded square silver tablet height
    thick = 0.0155
    y_front = -thick * 0.5

    # 3. Main Rounded-Corner Silver Plaque Tablet
    r_cor = 0.014
    hw = W * 0.5
    tab_pts = []
    # Bottom-left -> bottom-right -> top-right -> top-left rounded corners
    corners = [
        (hw - r_cor, z0 + r_cor, -math.pi / 2, 0.0),
        (hw - r_cor, z0 + H_body - r_cor, 0.0, math.pi / 2),
        (-hw + r_cor, z0 + H_body - r_cor, math.pi / 2, math.pi),
        (-hw + r_cor, z0 + r_cor, math.pi, 1.5 * math.pi),
    ]
    for (cx, cz, a0, a1) in corners:
        for i in range(8):
            a = a0 + (i / 7.0) * (a1 - a0)
            tab_pts.append((cx + math.cos(a) * r_cor, cz + math.sin(a) * r_cor))
    objs.append(make_extruded_poly("SilverTablet", tab_pts, thick, plane="XZ", offset_axis=0.0,
                                   bevel=0.0022, mat=silver_satin, smooth=True))

    # 4. Grand Rising Golden Sun Disc behind upper crest (L020/00.png)
    sun_r = 0.0475
    sun_cz = z0 + H_body - 0.012
    sun_pts = [(math.cos(i / 40.0 * math.tau) * sun_r, sun_cz + math.sin(i / 40.0 * math.tau) * sun_r) for i in range(40)]
    objs.append(make_extruded_poly("RisingGoldSun", sun_pts, 0.0110, plane="XZ", offset_axis=0.0018,
                                   bevel=0.0016, mat=gold, smooth=True))

    # 5. Stepped Silver Triple-Turret Crest rising into the golden sun + central Lapis Lazuli cabochon!
    for side in (-1, 1):
        tx = side * 0.0305
        tw, th = 0.021, 0.025
        t_pts = [(-tw * 0.5 + tx, z0 + H_body - 0.012), (tw * 0.5 + tx, z0 + H_body - 0.012),
                 (tw * 0.5 + tx, z0 + H_body + th * 0.45)]
        for i in range(1, 10):
            a = (i / 10.0) * math.pi
            t_pts.append((tx + math.cos(a) * tw * 0.5, z0 + H_body + th * 0.45 + math.sin(a) * tw * 0.52))
        t_pts.append((-tw * 0.5 + tx, z0 + H_body + th * 0.45))
        objs.append(make_extruded_poly(f"TopTurret_{side}", t_pts, thick * 0.90, plane="XZ", offset_axis=-0.0005,
                                       bevel=0.0014, mat=silver, smooth=True))
        # Dark arched loophole slit on each upper silver turret
        objs.append(make_beveled_box(f"TopTurretSlit_{side}", (0.0036, 0.0030, 0.0095),
                                     (tx, y_front - 0.0005, z0 + H_body + 0.007), bevel=0.0004, mat=dark))

    # Central HOLLOW silver bezel ring + prominently visible glossy midnight-blue Lapis Lazuli cabochon!
    lap_z = z0 + H_body + 0.0155
    bm_bez = bmesh.new()
    r_bi, r_bo = 0.0094, 0.0132
    y_b0, y_b1 = y_front - 0.0022, y_front + 0.012
    segs_b = 28
    fi, fo, bi, bo = [], [], [], []
    for i in range(segs_b):
        a = (i / segs_b) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        fi.append(bm_bez.verts.new((ca * r_bi, y_b0, lap_z + sa * r_bi)))
        fo.append(bm_bez.verts.new((ca * r_bo, y_b0, lap_z + sa * r_bo)))
        bi.append(bm_bez.verts.new((ca * r_bi, y_b1, lap_z + sa * r_bi)))
        bo.append(bm_bez.verts.new((ca * r_bo, y_b1, lap_z + sa * r_bo)))
    for i in range(segs_b):
        ni = (i + 1) % segs_b
        bm_bez.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
        bm_bez.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
        bm_bez.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
        bm_bez.faces.new((bi[i], fi[i], fi[ni], bi[ni]))
    objs.append(new_mesh_obj("LapisSilverBezel", bm_bez, mat=silver, smooth=True))

    bm_lap = bmesh.new()
    bmesh.ops.create_uvsphere(bm_lap, u_segments=24, v_segments=16, radius=0.0096)
    bmesh.ops.scale(bm_lap, vec=(1.0, 0.62, 1.0), verts=bm_lap.verts)
    bmesh.ops.translate(bm_lap, verts=bm_lap.verts, vec=Vector((0.0, y_front - 0.0020, lap_z)))
    objs.append(new_mesh_obj("TopLapisCabochon", bm_lap, mat=lapis, smooth=True))

    # 6. Triple Golden Arches (proud in front of the Judean hills, central Hebrew-inscribed arch!)
    arch_mat = make_hebrew_banner_material(
        "FM_L020_HebrewArch", "אם אשכחך ירושלים תשכח ימיני",
        bg_rgb=(218, 168, 56), ink_rgb=(42, 26, 8), font_size=62
    )
    objs.append(make_curved_arch_band(
        "CenterGoldArch", center_x=0.0, center_z=z0 + 0.095,
        r_in=0.0285, r_out=0.0395, depth=0.0076, y_offset=y_front - 0.0056,
        a_start=math.radians(-6), a_end=math.radians(186), segs=36, mat=arch_mat, with_uv=True
    ))
    for side in (-1, 1):
        objs.append(make_curved_arch_band(
            f"SideGoldArch_{side}", center_x=side * 0.0475, center_z=z0 + 0.091,
            r_in=0.0140, r_out=0.0218, depth=0.0072, y_offset=y_front - 0.0054,
            a_start=math.radians(-14), a_end=math.radians(194), segs=28, mat=gold
        ))

    # Dark recessed sky backdrop behind the arches + sculpted triangular ridged Golden Judean Mountain Peaks!
    for (sx, sz, srx, srz) in [(0.0, z0 + 0.104, 0.029, 0.024), (-0.0475, z0 + 0.096, 0.015, 0.014), (0.0475, z0 + 0.096, 0.015, 0.014)]:
        bm_sky = bmesh.new()
        bmesh.ops.create_uvsphere(bm_sky, u_segments=16, v_segments=10, radius=1.0)
        bmesh.ops.scale(bm_sky, vec=(srx, 0.0014, srz), verts=bm_sky.verts)
        bmesh.ops.translate(bm_sky, verts=bm_sky.verts, vec=Vector((sx, y_front - 0.0004, sz)))
        objs.append(new_mesh_obj(f"ArchShadow_{sx:.2f}", bm_sky, mat=mats["silver_dark"], smooth=True))

    # Sculpted ridged golden mountains tucked cleanly behind the golden arches (not puffy spheres!)
    peaks = [
        # (left_x, peak_x, right_x, base_z, peak_z)
        (-0.068, -0.049, -0.030, z0 + 0.076, z0 + 0.103),
        (-0.032, -0.012, 0.008, z0 + 0.088, z0 + 0.114),
        (-0.008, 0.012, 0.032, z0 + 0.088, z0 + 0.118),
        (0.030, 0.049, 0.068, z0 + 0.076, z0 + 0.103),
    ]
    for idx, (lx, px, rx, bz, pz) in enumerate(peaks):
        bm_p = bmesh.new()
        # 3D sculpted mountain ridge pyramid with smooth sloped crest!
        v_bl = bm_p.verts.new((lx, y_front, bz))
        v_br = bm_p.verts.new((rx, y_front, bz))
        v_tp = bm_p.verts.new((px, y_front, pz))
        v_fr = bm_p.verts.new((px, y_front - 0.0038, bz + (pz - bz) * 0.72))
        v_fl = bm_p.verts.new((lx + (px - lx) * 0.45, y_front - 0.0028, bz + (pz - bz) * 0.25))
        v_fr2 = bm_p.verts.new((rx - (rx - px) * 0.45, y_front - 0.0028, bz + (pz - bz) * 0.25))
        bm_p.faces.new((v_bl, v_fl, v_fr, v_tp))
        bm_p.faces.new((v_tp, v_fr, v_fr2, v_br))
        bm_p.faces.new((v_bl, v_br, v_fr2, v_fr, v_fl))
        objs.append(new_mesh_obj(f"JudeanPeak_{idx}", bm_p, mat=gold_ant, smooth=True))

    # 7. Foreground Gold Fortified Old City Walls + Monumental Central Gate with Silver Mosaic Panel & Star of David!
    # Lower sculpted silver rocky foothills + small golden olive/cypress trees at left & right bottom
    for side in (-1, 1):
        for tx, tz, tr, th in [(side * 0.064, z0 + 0.024, 0.0038, 0.014),
                               (side * 0.051, z0 + 0.014, 0.0034, 0.012),
                               (side * 0.036, z0 + 0.010, 0.0028, 0.009)]:
            bm_t = bmesh.new()
            bmesh.ops.create_uvsphere(bm_t, u_segments=10, v_segments=8, radius=1.0)
            bmesh.ops.scale(bm_t, vec=(tr, 0.0035, th * 0.55), verts=bm_t.verts)
            bmesh.ops.translate(bm_t, verts=bm_t.verts, vec=Vector((tx, y_front - 0.0045, tz)))
            objs.append(new_mesh_obj(f"Cypress_{tx:.3f}", bm_t, mat=gold, smooth=True))

    # Stepped gold rampart walls flanking central gate
    wall_pts = [
        (-0.068, z0 + 0.030), (-0.052, z0 + 0.022), (-0.024, z0 + 0.010),
        (0.024, z0 + 0.010), (0.052, z0 + 0.022), (0.068, z0 + 0.030),
        (0.068, z0 + 0.064), (0.054, z0 + 0.058), (0.042, z0 + 0.054),
        (0.022, z0 + 0.052), (-0.022, z0 + 0.052), (-0.042, z0 + 0.056),
        (-0.056, z0 + 0.064), (-0.068, z0 + 0.064),
    ]
    objs.append(make_extruded_poly("GoldRamparts", wall_pts, 0.0095, plane="XZ",
                                   offset_axis=y_front - 0.0045, bevel=0.0008, mat=gold_city))

    # Central projecting Golden Gate Tower
    gt_w, gt_h = 0.044, 0.055
    gt_z0 = z0 + 0.008
    objs.append(make_beveled_box("GateTowerBody", (gt_w, 0.0135, gt_h),
                                 (0.0, y_front - 0.0068, gt_z0 + gt_h * 0.5), bevel=0.0009, mat=gold_city))

    # Recessed silver filigree mosaic rectangular surround around arched doorway (dark recessed pattern + silver frame!)
    objs.append(make_beveled_box("GateSilverMosaicFrame", (0.031, 0.0045, 0.030),
                                 (0.0, y_front - 0.0124, gt_z0 + 0.0185), bevel=0.0006, mat=silver))
    objs.append(make_beveled_box("GateSilverMosaicInnerDark", (0.027, 0.0038, 0.026),
                                 (0.0, y_front - 0.0132, gt_z0 + 0.0185), bevel=0.0003, mat=mats["silver_dark"]))
    # Subtle silver mosaic filigree dots in the upper corners of the mosaic frame
    for mx in (-0.010, -0.006, 0.006, 0.010):
        for mz in (0.026, 0.029):
            objs.append(make_beveled_box(f"MosDot_{mx:.3f}_{mz:.3f}", (0.0020, 0.0024, 0.0020),
                                         (mx, y_front - 0.0144, gt_z0 + mz), bevel=0.0002, mat=silver))
    # Sculpted silver rocky slope ridges at lower left & right corners behind golden cypress trees
    for side in (-1, 1):
        objs.append(make_beveled_box(f"RockRidge_{side}", (0.034, 0.0065, 0.014),
                                     (side * 0.046, y_front - 0.0025, z0 + 0.012),
                                     bevel=0.0018, rot_euler=(0, side * -0.32, 0), mat=silver_satin))
    # Dark arched portal & golden lattice filigree door
    pw, ph = 0.019, 0.024
    p_pts = [(-pw * 0.5, gt_z0 + 0.002), (pw * 0.5, gt_z0 + 0.002), (pw * 0.5, gt_z0 + 0.017)]
    for i in range(1, 12):
        a = (i / 12.0) * math.pi
        p_pts.append((math.cos(a) * pw * 0.5, gt_z0 + 0.017 + math.sin(a) * pw * 0.52))
    p_pts.append((-pw * 0.5, gt_z0 + 0.017))
    objs.append(make_extruded_poly("GatePortalDark", p_pts, 0.0036, plane="XZ", offset_axis=y_front - 0.0138, mat=dark))
    for k in range(3):
        objs.append(make_star_of_david(f"GateLat_{k}", 0.0052, 0.0020, center=(0.0, y_front - 0.0150, gt_z0 + 0.006 + k * 0.0065), mat=gold, ring=False))

    # Small dark arch window above mosaic + crowning Openwork Gold Star of David!
    objs.append(make_beveled_box("GateUpperSlit", (0.0055, 0.0030, 0.0085),
                                 (0.0, y_front - 0.0132, gt_z0 + 0.041), bevel=0.0004, mat=dark))
    objs.append(make_lathe(
        "GateStarBack", [(0.0, 0.0), (0.0078, 0.0), (0.0078, 0.0025), (0.0, 0.0025)],
        segments=20, center=(0.0, y_front - 0.0122, gt_z0 + gt_h + 0.001),
        rot_euler=(math.pi / 2.0, 0, 0), mat=dark, smooth=True
    ))
    objs.append(make_star_of_david("PlaqueStarOfDavid", 0.0086, 0.0032,
                                   center=(0.0, y_front - 0.0144, gt_z0 + gt_h + 0.001), mat=gold, ring=True))

    # Side bastion dark arch gates
    for sx, sz in [(-0.048, z0 + 0.036), (0.027, z0 + 0.022), (0.056, z0 + 0.040)]:
        objs.append(make_beveled_box(f"SideGate_{sx:.3f}", (0.0075, 0.0032, 0.013), (sx, y_front - 0.0092, sz), bevel=0.0004, mat=dark))

    # 8. Multi-Tier Silver & Gold Old City Skyline (with Golden Menorah on left & Golden Pediment on right!)
    bm_silv = bmesh.new()
    bm_cav = bmesh.new()
    bm_gold = bmesh.new()

    city_specs = [
        # Lower-mid tier right behind ramparts
        (-0.056, 0.062, 0.017, 0.018, 0.010, 2, "dome", True),
        (-0.038, 0.058, 0.018, 0.020, 0.011, 2, "dome", False),
        (-0.018, 0.058, 0.017, 0.019, 0.010, 2, "dome", True),
        (0.018, 0.058, 0.018, 0.019, 0.010, 2, "dome", False),
        (0.038, 0.056, 0.019, 0.018, 0.011, 2, "pediment", False),
        (0.056, 0.060, 0.016, 0.017, 0.010, 1, "dome", True),
        # Upper-mid tier
        (-0.046, 0.074, 0.017, 0.017, 0.009, 2, "dome", False),
        (-0.026, 0.076, 0.018, 0.018, 0.0095, 2, "dome", False),
        (-0.006, 0.076, 0.018, 0.020, 0.0095, 2, "dome", True),
        (0.014, 0.075, 0.018, 0.019, 0.0095, 2, "dome", False),
        (0.034, 0.074, 0.017, 0.018, 0.009, 2, "minaret", False),
        # Top citadel tier beneath central golden arch
        (-0.022, 0.090, 0.016, 0.015, 0.0085, 2, "dome", False),
        (-0.006, 0.092, 0.019, 0.018, 0.009, 2, "dome", False),
        (0.012, 0.091, 0.017, 0.016, 0.0085, 2, "dome", True),
    ]
    for (bx, bz, bw, bh, bd, na, rf, mer) in city_specs:
        m = Matrix.Translation((bx, y_front - 0.0046, z0 + bz))
        make_arch_building_bm(bm_silv, bm_cav, bm_gold, bw, bh, bd, m,
                              n_arches=na, roof_style=rf, add_merlons=mer,
                              arch_w_ratio=0.45, arch_h_ratio=0.50)

    # Crenellated gold battlements & vertical buttresses along foreground gold walls (breaks up flat surface!)
    for mx in (-0.062, -0.050, -0.036, -0.024, 0.024, 0.036, 0.050, 0.062):
        objs.append(make_beveled_box(f"WallMerl_{mx:.3f}", (0.0068, 0.0085, 0.0068),
                                     (mx, y_front - 0.0052, z0 + 0.059 + (0.006 if abs(mx) > 0.052 else 0.0)),
                                     bevel=0.0005, mat=gold))
    for px, pz, ph in [(-0.056, z0 + 0.044, 0.038), (-0.034, z0 + 0.036, 0.038),
                       (0.034, z0 + 0.036, 0.038), (0.056, z0 + 0.044, 0.038)]:
        objs.append(make_beveled_box(f"WallPil_{px:.3f}", (0.0055, 0.0072, ph),
                                     (px, y_front - 0.0088, pz), bevel=0.0007, mat=gold))
    # Prominent rounded golden domes crowning the plaque cityscape (matches L020/00.png!)
    from blender.lib.mesh_utils import make_dome
    for idx, (dx, dz, dr) in enumerate([
        (-0.048, z0 + 0.080, 0.0065), (-0.022, z0 + 0.076, 0.0072),
        (-0.012, z0 + 0.104, 0.0082), (0.016, z0 + 0.078, 0.0068),
        (0.038, z0 + 0.072, 0.0062), (0.052, z0 + 0.076, 0.0058),
    ]):
        objs.append(make_dome(f"PlaqueDome_{idx}", radius=dr, height_scale=0.88, segments=18, rings=8,
                              center=(dx, y_front - 0.0088, dz), mat=gold))

    objs.append(new_mesh_obj("PlaqueCitySilver", bm_silv, mat=silver_city, smooth=False))
    objs.append(new_mesh_obj("PlaqueCityDark", bm_cav, mat=dark, smooth=False))
    objs.append(new_mesh_obj("PlaqueCityGold", bm_gold, mat=gold, smooth=True))

    # Signature Golden 7-branched Menorah plaque on left side (clearly visible in L020/00.png!)
    objs.append(make_beveled_box("MenorahDarkBack", (0.018, 0.0028, 0.016),
                                 (-0.036, y_front - 0.0102, z0 + 0.066), bevel=0.0003, mat=dark))
    objs.append(make_menorah_relief("PlaqueMenorah", 0.016, 0.014, 0.0032,
                                    center=(-0.036, y_front - 0.0122, z0 + 0.066), mat=gold))

    # 9. Authentic Reverse Face (matching L020/02.gif!)
    back_y = thick * 0.5 + 0.0005
    back_mat = make_inscribed_silver_back_material(
        "FM_L020_BackPsalm",
        [
            "If I forget you, O Jerusalem,",
            "let my right hand wither away;",
            "let my tongue cling to the roof of my mouth,",
            "if I do not remember you, if I do not set",
            "Jerusalem above my highest joy.",
            "                                   Psalm 137",
        ],
        size=(640, 512)
    )
    bm_bp = bmesh.new()
    bw_p, bh_p = W * 0.88, H_body * 0.84
    v0 = bm_bp.verts.new((bw_p * 0.5, back_y + 0.0004, z0 + 0.008))
    v1 = bm_bp.verts.new((-bw_p * 0.5, back_y + 0.0004, z0 + 0.008))
    v2 = bm_bp.verts.new((-bw_p * 0.5, back_y + 0.0004, z0 + 0.008 + bh_p))
    v3 = bm_bp.verts.new((bw_p * 0.5, back_y + 0.0004, z0 + 0.008 + bh_p))
    fb = bm_bp.faces.new((v0, v1, v2, v3))
    uv = bm_bp.loops.layers.uv.verify()
    for loop, uvco in zip(fb.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv].uv = uvco
    objs.append(new_mesh_obj("PlaqueBackVerse", bm_bp, mat=back_mat, smooth=False, box_uv_scale=None))

    # Twin rampant gold Lions of Judah flanking crowned gold medallion on back!
    objs.append(make_lion_relief("BackLionL", 0.028, 0.030, 0.0040, facing=1,
                                 center=(-0.034, back_y + 0.0022, z0 + 0.088), mat=gold_ant))
    objs.append(make_lion_relief("BackLionR", 0.028, 0.030, 0.0040, facing=-1,
                                 center=(0.034, back_y + 0.0022, z0 + 0.088), mat=gold_ant))
    objs.append(make_lathe(
        "BackEmblem", [(0.0, 0.0), (0.014, 0.0), (0.014, 0.0036), (0.0, 0.0036)],
        segments=24, center=(0.0, back_y + 0.0010, z0 + 0.088),
        rot_euler=(-math.pi / 2.0, 0, 0), mat=gold, smooth=True
    ))

    join_objects(objs, name="L020_JerusalemPlaque")

    render_verification_views(
        "L020", os.path.join(REF_DIR, "00.png"), OUT_CMP,
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=155.0, alt_elev_deg=12.0,
        samples=32, res=512, dist_mult=2.35
    )
    normalize_and_export_glb(OUT_GLB, DIMS_CM, preserve_aspect=True)


if __name__ == "__main__":
    build()
