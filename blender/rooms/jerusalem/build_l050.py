"""
Blender model builder for L050: SMALL JERUSALEM MEDALLION
Catalog dimensions: H 15.0 x W 8.0 x L 7.5 cm.
Matches L050/00.jpg..04.jpg:
- Black polished granite rectangular block base + gold Frank Meisler signature
- Compact turned gold pedestal cushion directly under the central gate
- Vertical oval double-sided satin silver disc with raised beveled silver outer rim
- Sculpted gold fleur-de-lis / winged lotus crown crest at top
- Front high-relief: wide crenellated gold Old City walls, central gold gate with silver arch,
  dark filigree lattice gate, openwork gold Star of David, stepped silver & gold houses,
  prominent silver bastion with 3 gold merlons on right, rolling golden Judean hills behind
- Back relief: matte silver reverse with twin rampant gold Lions of Judah flanking crowned emblem & scripture
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from blender.lib.materials import get_material_palette, make_inscribed_silver_back_material
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_dome,
    make_extruded_poly,
    make_granite_block_base,
    make_star_of_david,
    make_lion_relief,
    make_fleur_de_lis,
    make_arch_building_bm,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/L050"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem/L050.png"
OUT_GLB = "/workspace/models/jerusalem/L050.glb"
DIMS_CM = {"height": 15.0, "width": 8.0, "length": 7.5}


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

    objs = []

    # 1. Black granite rectangular block base (W=6.6cm, H=2.6cm, D=5.5cm)
    base_objs, top_base_z = make_granite_block_base(mats, width=0.066, height=0.026, depth=0.055)
    objs.extend(base_objs)

    # 2. Compact turned gold cushion foot supporting the medallion
    foot_prof = [
        (0.0068, 0.0),
        (0.0080, 0.0018),
        (0.0084, 0.0040),
        (0.0065, 0.0062),
        (0.0052, 0.0074),
    ]
    objs.append(make_lathe("MedallionFoot", foot_prof, segments=28, center=(0, 0, top_base_z), mat=gold_pol, smooth=True))

    # 3. Vertical oval silver medallion disc + raised oval silver rim
    rx = 0.0395   # W = 7.9 cm
    rz = 0.0510   # H = 10.2 cm
    cz = top_base_z + 0.0062 + rz
    disc_t = 0.0096

    oval_pts = [(math.cos(i / 48.0 * math.tau) * rx, cz + math.sin(i / 48.0 * math.tau) * rz) for i in range(48)]
    objs.append(make_extruded_poly("MedallionDisc", oval_pts, disc_t, plane="XZ", offset_axis=0.0, bevel=0.0014, mat=silver_satin, smooth=True))

    # Raised oval silver perimeter bead-rim
    bm_rim = bmesh.new()
    n_u, n_v = 56, 12
    tube_r = 0.0026
    rings = []
    for i in range(n_u):
        a = (i / n_u) * math.tau
        px, pz = math.cos(a) * (rx - 0.0006), cz + math.sin(a) * (rz - 0.0006)
        nx, nz = math.cos(a) / rx, math.sin(a) / rz
        nl = math.hypot(nx, nz)
        nx, nz = nx / nl, nz / nl
        ring = []
        for j in range(n_v):
            b = (j / n_v) * math.tau
            vx = px + nx * math.cos(b) * tube_r
            vy = -disc_t * 0.44 + math.sin(b) * tube_r * 0.85
            vz = pz + nz * math.cos(b) * tube_r
            ring.append(bm_rim.verts.new((vx, vy, vz)))
        rings.append(ring)
    for i in range(n_u):
        ni = (i + 1) % n_u
        for j in range(n_v):
            nj = (j + 1) % n_v
            bm_rim.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    objs.append(new_mesh_obj("OvalRim", bm_rim, mat=silver, smooth=True))

    # 4. Sculpted Gold Fleur-de-lis / Winged Lotus Crest cleanly atop the oval rim
    objs.append(make_fleur_de_lis(
        "TopFleurCrest", width=0.036, height=0.022, depth=0.0082,
        center=(0.0, -disc_t * 0.36, cz + rz + 0.0010), mat=gold
    ))

    # 5. Continuous Sculpted Low-Relief Golden Judean Hills nested cleanly INSIDE the silver oval rim!
    y_front = -disc_t * 0.5
    bm_mh = bmesh.new()
    nx_m, nz_m = 36, 10
    m_grid = []
    for iz in range(nz_m + 1):
        vz = iz / nz_m
        row = []
        for ix in range(nx_m + 1):
            ux = ix / nx_m
            x = (ux - 0.5) * (rx * 1.66)
            # Clamp ridge strictly inside the inner oval boundary (rx*0.86, rz*0.84)
            oval_z_max = cz + rz * 0.80 * math.sqrt(max(0.0, 1.0 - (x / (rx * 0.88)) ** 2))
            ridge_z = min(
                oval_z_max,
                cz + 0.022
                + 0.015 * math.exp(-((x + 0.002) / 0.014) ** 2)
                + 0.011 * math.exp(-((x - 0.016) / 0.012) ** 2)
                + 0.009 * math.exp(-((x + 0.020) / 0.011) ** 2)
            )
            base_z = cz + 0.008
            z = base_z + vz * max(0.001, ridge_z - base_z)
            env = math.sin(vz * math.pi) * max(0.0, 1.0 - (x / (rx * 0.86)) ** 2)
            y = y_front - 0.0008 - 0.0034 * env * (0.7 + 0.3 * math.cos(x * 160.0))
            row.append(bm_mh.verts.new((x, y, z)))
        m_grid.append(row)
    for iz in range(nz_m):
        for ix in range(nx_m):
            bm_mh.faces.new((m_grid[iz][ix], m_grid[iz][ix + 1], m_grid[iz + 1][ix + 1], m_grid[iz + 1][ix]))
    objs.append(new_mesh_obj("JudeanHillsMedallion", bm_mh, mat=gold_ant, smooth=True))

    # 6. Foreground Lower Curved Gold Fortified Old City Walls (matches L050/00.jpg exactly!)
    # Follow the lower elliptical contour cleanly with crenellated battlements!
    wall_pts = []
    # Lower oval arc from -168 deg to -12 deg
    for i in range(29):
        a = math.radians(-168 + i * (156.0 / 28.0))
        wx = math.cos(a) * (rx * 1.01)
        wz = cz + math.sin(a) * (rz * 1.00)
        wall_pts.append((wx, wz))
    # Top crenellated parapet line stepping across right -> center -> left
    parapet = [
        (rx * 1.01, cz - 0.004),
        (0.036, cz - 0.004), (0.034, cz - 0.008), (0.031, cz - 0.004),
        (0.028, cz - 0.008), (0.025, cz - 0.004), (0.023, cz - 0.012),
        (0.018, cz - 0.012), (0.016, cz - 0.016), (0.012, cz - 0.016),
        (-0.012, cz - 0.016), (-0.016, cz - 0.016), (-0.018, cz - 0.010),
        (-0.024, cz - 0.010), (-0.026, cz - 0.004), (-0.029, cz - 0.008),
        (-0.032, cz - 0.004), (-0.035, cz - 0.008), (-rx * 1.01, cz - 0.004),
    ]
    wall_pts.extend(parapet)
    objs.append(make_extruded_poly("GoldLowerWalls", wall_pts, 0.0072, plane="XZ",
                                   offset_axis=y_front - 0.0032, bevel=0.0007, mat=gold_city, smooth=False))

    # Projecting Central Gold Gate Tower with crenellated ears, silver arch & dark filigree portal!
    gt_w = 0.0295
    gt_bot = cz - rz + 0.0025
    gt_top = cz - 0.0035
    gt_pts = [
        (-gt_w * 0.5, gt_bot),
        (gt_w * 0.5, gt_bot),
        (gt_w * 0.5, gt_top),
        (gt_w * 0.36, gt_top - 0.005),
        (gt_w * 0.28, gt_top + 0.003),
        (-gt_w * 0.28, gt_top + 0.003),
        (-gt_w * 0.36, gt_top - 0.005),
        (-gt_w * 0.5, gt_top),
    ]
    objs.append(make_extruded_poly("CentralGateTower", gt_pts, 0.0094, plane="XZ",
                                   offset_axis=y_front - 0.0052, bevel=0.0008, mat=gold_city, smooth=False))

    # Silver raised semicircular arch band over the central gateway (clean outward normals facing -Y!)
    arch_r_in = 0.0068
    arch_r_out = 0.0096
    arch_cz = gt_bot + 0.0145
    bm_arch = bmesh.new()
    segs = 22
    y0a, y1a = y_front - 0.0114, y_front - 0.0086
    fi, fo, bi, bo = [], [], [], []
    for i in range(segs + 1):
        a = (i / segs) * math.pi
        ca, sa = math.cos(a), math.sin(a)
        fi.append(bm_arch.verts.new((ca * arch_r_in, y0a, arch_cz + sa * arch_r_in)))
        fo.append(bm_arch.verts.new((ca * arch_r_out, y0a, arch_cz + sa * arch_r_out)))
        bi.append(bm_arch.verts.new((ca * arch_r_in, y1a, arch_cz + sa * arch_r_in)))
        bo.append(bm_arch.verts.new((ca * arch_r_out, y1a, arch_cz + sa * arch_r_out)))
    for i in range(segs):
        bm_arch.faces.new((fi[i], fo[i], fo[i + 1], fi[i + 1]))
        bm_arch.faces.new((bo[i], bi[i], bi[i + 1], bo[i + 1]))
        bm_arch.faces.new((fo[i], bo[i], bo[i + 1], fo[i + 1]))
        bm_arch.faces.new((bi[i], fi[i], fi[i + 1], bi[i + 1]))
    bm_arch.faces.new((bi[0], bo[0], fo[0], fi[0]))
    bm_arch.faces.new((fi[-1], fo[-1], bo[-1], bi[-1]))
    objs.append(new_mesh_obj("GateSilverArch", bm_arch, mat=silver, smooth=True))

    # Small recessed silver arch window on right gold wall + silver stone detail on left wall (L050/00.jpg!)
    objs.append(make_beveled_box("RightSilverArchTrim", (0.0085, 0.0032, 0.0105),
                                 (0.029, y_front - 0.0068, gt_bot + 0.032), bevel=0.0005, mat=silver))
    objs.append(make_beveled_box("RightSilverArchDark", (0.0046, 0.0032, 0.0068),
                                 (0.029, y_front - 0.0076, gt_bot + 0.030), bevel=0.0002, mat=dark))
    # Subtle silver boss bead centered directly under Star of David (exact L050/00.jpg detail!)
    bm_sb = bmesh.new()
    bmesh.ops.create_uvsphere(bm_sb, u_segments=12, v_segments=8, radius=0.0022)
    bmesh.ops.translate(bm_sb, verts=bm_sb.verts, vec=Vector((0.0, y_front - 0.0102, gt_bot + 0.032)))
    objs.append(new_mesh_obj("GateSilverBoss", bm_sb, mat=silver, smooth=True))

    # Deep dark recessed arched gate doorway + gold filigree lattice inside!
    door_w, door_h = 0.0092, 0.0170
    door_pts = [(-door_w * 0.5, gt_bot + 0.001), (door_w * 0.5, gt_bot + 0.001), (door_w * 0.5, gt_bot + 0.0135)]
    for i in range(1, 10):
        a = (i / 10.0) * math.pi
        door_pts.append((math.cos(a) * door_w * 0.5, gt_bot + 0.0135 + math.sin(a) * door_w * 0.5))
    door_pts.append((-door_w * 0.5, gt_bot + 0.0135))
    objs.append(make_extruded_poly("GatePortalDark", door_pts, 0.0030, plane="XZ", offset_axis=y_front - 0.0092, mat=dark))
    for k in range(3):
        objs.append(make_star_of_david(
            f"GateFiligree_{k}", radius=0.0034, thickness=0.0016,
            center=(0.0, y_front - 0.0102, gt_bot + 0.0042 + k * 0.0046), mat=gold, ring=False
        ))

    # Dark loophole slits flanking the gate & on side walls
    for lx, lz, lw, lh in [(-0.0115, gt_bot + 0.029, 0.0018, 0.0052), (0.0115, gt_bot + 0.029, 0.0018, 0.0052),
                           (0.020, gt_bot + 0.022, 0.0020, 0.0055), (-0.023, gt_bot + 0.026, 0.0022, 0.0052)]:
        objs.append(make_beveled_box(f"Slit_{lx:.3f}", (lw, 0.0024, lh), (lx, y_front - 0.0094, lz), bevel=0.0002, mat=dark))

    # Openwork Gold Star of David centered directly above gate arch!
    objs.append(make_star_of_david(
        "MedallionStarOfDavid", radius=0.0066, thickness=0.0026,
        center=(0.0, y_front - 0.0112, gt_top + 0.0032), mat=gold, ring=True
    ))
    # Dark round backing behind Star of David so openwork pops crisply
    objs.append(make_lathe(
        "StarDarkBack", [(0.0, 0.0), (0.0058, 0.0), (0.0058, 0.0016), (0.0, 0.0016)],
        segments=20, center=(0.0, y_front - 0.0095, gt_top + 0.0032),
        rot_euler=(math.pi / 2.0, 0, 0), mat=dark, smooth=True
    ))

    # 7. Layered Silver & Gold Jerusalem Cityscape Relief behind walls (L050/00.jpg)
    bm_silv = bmesh.new()
    bm_cav = bmesh.new()
    bm_gold = bmesh.new()

    # Signature tall silver bastion tower on right with 3 gold merlons standing on twin arches!
    m_bastion = Matrix.Translation((0.0195, y_front - 0.0052, cz + 0.0015))
    make_arch_building_bm(bm_silv, bm_cav, bm_gold, 0.0145, 0.0175, 0.0085, m_bastion,
                          n_arches=2, roof_style="flat", add_merlons=True, arch_w_ratio=0.45, arch_h_ratio=0.38)

    # Multi-tier sculpted Old City houses filling the upper oval cleanly
    city_specs = [
        # (x, z_off, w, h, d, arches, roof, merlons)
        (-0.024, -0.002, 0.011, 0.011, 0.007, 1, "dome", False),
        (-0.014, 0.002, 0.012, 0.012, 0.007, 2, "dome", True),
        (-0.003, 0.002, 0.012, 0.010, 0.007, 2, "dome", False),
        (0.031, 0.001, 0.009, 0.012, 0.006, 1, "dome", False),
        # Second tier
        (-0.028, 0.008, 0.010, 0.011, 0.006, 1, "dome", False),
        (-0.018, 0.011, 0.011, 0.012, 0.006, 2, "flat", True),
        (-0.007, 0.012, 0.012, 0.013, 0.0065, 2, "dome", False),
        (0.005, 0.011, 0.011, 0.012, 0.0065, 1, "dome", False),
        (0.024, 0.014, 0.008, 0.011, 0.006, 1, "minaret", False),
        # Third / Apex citadel tier
        (-0.016, 0.020, 0.010, 0.010, 0.0055, 1, "dome", False),
        (-0.004, 0.022, 0.013, 0.012, 0.006, 2, "dome", False),
        (0.010, 0.021, 0.011, 0.010, 0.0055, 1, "pediment", False),
    ]
    for (bx, bz, bw, bh, bd, na, rf, mer) in city_specs:
        mat_xform = Matrix.Translation((bx, y_front - 0.0035, cz + bz))
        make_arch_building_bm(bm_silv, bm_cav, bm_gold, bw, bh, bd, mat_xform,
                              n_arches=na, roof_style=rf, add_merlons=mer,
                              arch_w_ratio=0.46, arch_h_ratio=0.52)

    # Prominent rounded golden domes & arched silver roofs on Old City skyline (matching L050/00.jpg!)
    extra_domes = [
        (-0.019, cz + 0.007, 0.0062, gold),
        (-0.003, cz + 0.009, 0.0056, gold_ant),
        (-0.027, cz + 0.016, 0.0050, gold),
        (-0.008, cz + 0.022, 0.0060, gold),
        (-0.002, cz + 0.032, 0.0068, gold),
        (0.029, cz + 0.012, 0.0048, gold_ant),
    ]
    for idx, (dx, dz, dr, dm) in enumerate(extra_domes):
        objs.append(make_dome(f"CityRichDome_{idx}", radius=dr, height_scale=0.88, segments=18, rings=8,
                              center=(dx, y_front - 0.0056, dz), mat=dm))
    # Sculpted vertical masonry buttress pilasters on lower gold rampart walls (breaks up flat gold!)
    for px, pz, ph in [(-0.022, cz - 0.024, 0.030), (-0.015, cz - 0.026, 0.032),
                       (0.015, cz - 0.026, 0.032), (0.022, cz - 0.022, 0.028)]:
        objs.append(make_beveled_box(f"GoldPil_{px:.3f}", (0.0030, 0.0050, ph),
                                     (px, y_front - 0.0068, pz), bevel=0.0005, mat=gold))

    objs.append(new_mesh_obj("CityBuildingsSilver", bm_silv, mat=silver_city, smooth=False))
    objs.append(new_mesh_obj("CityWindowsDark", bm_cav, mat=dark, smooth=False))
    objs.append(new_mesh_obj("CityAccentsGold", bm_gold, mat=gold, smooth=True))

    # 8. Authentic Back Reverse Relief (matching L050/02.jpg!)
    back_y = disc_t * 0.5 + 0.0005
    back_mat = make_inscribed_silver_back_material(
        "FM_L050_BackText",
        ["Look upon Zion,", "let your eyes look", "on Jerusalem", "a land of comfort,", "a tent that shall never", "be shifted."],
        size=(512, 512)
    )
    # Subtle inscribed reverse oval plate
    bm_bp = bmesh.new()
    b_verts = [bm_bp.verts.new((math.cos(i / 40.0 * math.tau) * rx * 0.88, back_y + 0.0004, cz + math.sin(i / 40.0 * math.tau) * rz * 0.88)) for i in range(40)]
    fb = bm_bp.faces.new(list(reversed(b_verts)))
    uv = bm_bp.loops.layers.uv.verify()
    for loop in fb.loops:
        co = loop.vert.co
        u = 1.0 - (co.x / (rx * 1.85) + 0.5)
        v = (co.z - cz) / (rz * 1.85) + 0.5
        loop[uv].uv = (u, v)
    objs.append(new_mesh_obj("BackTextPlate", bm_bp, mat=back_mat, smooth=False, box_uv_scale=None))

    # Twin rampant gold Lions of Judah facing central gold crowned shield on back!
    objs.append(make_lion_relief("BackLionL", 0.017, 0.018, 0.0028, facing=1, center=(-0.016, back_y + 0.0014, cz + 0.002), mat=gold_ant))
    objs.append(make_lion_relief("BackLionR", 0.017, 0.018, 0.0028, facing=-1, center=(0.016, back_y + 0.0014, cz + 0.002), mat=gold_ant))
    objs.append(make_lathe(
        "BackCrest", [(0.0, 0.0), (0.0068, 0.0), (0.0068, 0.0024), (0.0, 0.0024)],
        segments=20, center=(0.0, back_y + 0.0006, cz + 0.003),
        rot_euler=(-math.pi / 2.0, 0, 0), mat=gold, smooth=True
    ))

    join_objects(objs, name="L050_SmallJerusalemMedallion")

    render_verification_views(
        "L050", os.path.join(REF_DIR, "00.jpg"), OUT_CMP,
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=155.0, alt_elev_deg=12.0,
        samples=32, res=512, dist_mult=2.35
    )
    normalize_and_export_glb(OUT_GLB, DIMS_CM, preserve_aspect=True)


if __name__ == "__main__":
    build()
