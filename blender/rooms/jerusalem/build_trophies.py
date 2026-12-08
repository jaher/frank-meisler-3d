"""
Blender model builders for M03A & M03B: JERUSALEM TROPHY (A) & JERUSALEM TROPHY (B)
Catalog dimensions: H 23.0 x W 10.0 x L 13.0 cm.
Matches M03A/00..08 & M03B/00..05:
- M03A: Dark grey/charcoal speckled polished granite plinth & upright column
- M03B: Warm salmon-pink / rose veined Jerusalem marble plinth & upright column
- 4 stepped turned brass bun feet under the 4 corners of the base
- 45-degree sloped front bevel on lower stone plinth bearing a rectangular stippled-border gold 'JERUSALEM' plaque
- Tall square upright stone column topped by a turned brass swivel collar
- Miniature revolving silver & gold Jerusalem Sphere ('RevolveGlobe')
- Signature wide FLAT helical gold ribbon spiraling ~1.85 turns around lower & equatorial sphere,
  crisp UV-mapped & embossed in dark lettering: 'ירושלים · JERUSALEM · HIEROSOLIMA · ИЕРУСАЛИМ · GERUSALEMME'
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
    make_signature_plaque_material,
    make_trophy_ribbon_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_textured_quad,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb
from blender.rooms.jerusalem.build_spheres import build_jerusalem_globe

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem"
GLB_BASE = "/workspace/models/jerusalem"
DIMS_CM = {"height": 23.0, "width": 10.0, "length": 13.0}


def make_sloped_stone_plinth(name, width, length, height, slope_run, z_bot, mat):
    """
    Rectangular stone base whose front face (-Y) slopes cleanly backward at ~45 deg!
    """
    bm = bmesh.new()
    hw = width * 0.5
    y_front_bot = -length * 0.5
    y_front_top = y_front_bot + slope_run
    y_back = length * 0.5
    z0, z1 = z_bot, z_bot + height

    # Left profile (x = -hw) & Right profile (x = +hw)
    l0 = bm.verts.new((-hw, y_front_bot, z0))
    l1 = bm.verts.new((-hw, y_back, z0))
    l2 = bm.verts.new((-hw, y_back, z1))
    l3 = bm.verts.new((-hw, y_front_top, z1))

    r0 = bm.verts.new((hw, y_front_bot, z0))
    r1 = bm.verts.new((hw, y_back, z0))
    r2 = bm.verts.new((hw, y_back, z1))
    r3 = bm.verts.new((hw, y_front_top, z1))

    bm.faces.new((l0, l1, l2, l3))  # left
    bm.faces.new((r1, r0, r3, r2))  # right
    bm.faces.new((r0, l0, l3, r3))  # sloped front (-Y)
    bm.faces.new((l1, r1, r2, l2))  # back (+Y)
    bm.faces.new((l3, l2, r2, r3))  # top
    bm.faces.new((l0, r0, r1, l1))  # bottom

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0010, segments=2,
                    profile=0.5, affect="EDGES", clamp_overlap=True)
    return new_mesh_obj(name, bm, mat=mat, smooth=False, box_uv_scale=6.5)


def make_helical_flat_ribbon(name, center_y, z_bot, z_top, r_bot, r_top,
                             band_h, band_t, turns, mat):
    """
    Wide, crisp FLAT rectangular-section helical gold metal band spiraling around
    the lower stem and equator of the Jerusalem Trophy sphere — with clean [0..1]
    outer-face UVs so the multilingual 'ירושלים / JERUSALEM / GERUSALEMME' lettering reads crisply!
    """
    bm = bmesh.new()
    segs = 110
    o_bot, o_top, i_bot, i_top = [], [], [], []

    # Start angle chosen so 'ירושלים' sits prominently centered on the front (-Y) upper loop!
    az_start = math.radians(-115)
    az_total = turns * math.tau

    for k in range(segs + 1):
        t = k / segs
        az = az_start + t * az_total
        # Smooth spiral radius: tight lower coil around brass stem -> flares cleanly outside sphere equator!
        r_mid = r_bot + (r_top - r_bot) * (t ** 0.72)
        # Keep lower coil snug and upper coil slightly proud of the sphere walls
        zc = z_bot + (z_top - z_bot) * (t ** 0.88)
        r_out = r_mid + band_t * 0.5
        r_in = r_mid - band_t * 0.5
        sx, cy = math.sin(az), -math.cos(az)

        o_bot.append(bm.verts.new((sx * r_out, center_y + cy * r_out, zc - band_h * 0.5)))
        o_top.append(bm.verts.new((sx * r_out, center_y + cy * r_out, zc + band_h * 0.5)))
        i_bot.append(bm.verts.new((sx * r_in, center_y + cy * r_in, zc - band_h * 0.5)))
        i_top.append(bm.verts.new((sx * r_in, center_y + cy * r_in, zc + band_h * 0.5)))

    uv = bm.loops.layers.uv.verify()
    # Align bold 'ירושלים' dead-center on the front (-Y) upper loop!
    u_shift = 0.08
    for k in range(segs):
        u0 = u_shift + (k / segs) * 1.45
        u1 = u_shift + ((k + 1) / segs) * 1.45
        # Outer inscribed face
        f_out = bm.faces.new((o_bot[k], o_bot[k + 1], o_top[k + 1], o_top[k]))
        for loop, uvco in zip(f_out.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            loop[uv].uv = uvco
        # Inner gold face & top/bottom edges
        for verts in [
            (i_bot[k + 1], i_bot[k], i_top[k], i_top[k + 1]),
            (o_top[k], o_top[k + 1], i_top[k + 1], i_top[k]),
            (i_bot[k], i_bot[k + 1], o_bot[k + 1], o_bot[k]),
        ]:
            f = bm.faces.new(verts)
            for loop in f.loops:
                loop[uv].uv = (0.02, 0.02)

    # End caps
    for verts in [(i_bot[0], o_bot[0], o_top[0], i_top[0]), (o_bot[-1], i_bot[-1], i_top[-1], o_top[-1])]:
        f = bm.faces.new(verts)
        for loop in f.loops:
            loop[uv].uv = (0.02, 0.02)

    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=None)


def build_trophy(sku):
    reset_scene()
    mats = get_material_palette()
    is_b = (sku == "M03B")
    stone_mat = mats["pink_marble"] if is_b else mats["grey_granite"]
    gold_pol = mats["gold_polished"]

    base_parts = []

    # 1. Four stepped turned brass bun feet prominently supporting the 4 corners (M03A/00.jpg & M03B/00.jpg)
    foot_h = 0.0145
    foot_prof = [
        (0.0062, 0.0),
        (0.0088, 0.0022),
        (0.0090, 0.0046),
        (0.0064, 0.0070),
        (0.0080, 0.0098),
        (0.0076, 0.0128),
        (0.0060, foot_h),
    ]
    for fx in (-0.037, 0.037):
        for fy in (-0.048, 0.046):
            base_parts.append(make_lathe(f"Foot_{fx:.2f}_{fy:.2f}", foot_prof, segments=24,
                                         center=(fx, fy, 0.0), mat=gold_pol, smooth=True))

    # 2. Sloped-front rectangular stone plinth (W=10.0cm, L=12.6cm, H=2.7cm)
    plinth_h = 0.027
    slope_run = 0.026
    base_parts.append(make_sloped_stone_plinth(
        "StonePlinth", width=0.098, length=0.126, height=plinth_h,
        slope_run=slope_run, z_bot=foot_h, mat=stone_mat
    ))

    # 3. Rectangular textured gold 'JERUSALEM' plaque resting 100% FLUSH on the 45-degree sloped front!
    plaque_mat = make_signature_plaque_material("FM_TrophyPlate", text="JERUSALEM", bg_mode="gold_plaque")
    slope_ang = math.atan2(slope_run, plinth_h)
    y_mid_slope = -0.126 * 0.5 + slope_run * 0.5
    z_mid_slope = foot_h + plinth_h * 0.5
    # Normal of sloped front face pointing outward & upward: (0, -cos(slope_ang), +sin(slope_ang))
    ny = -math.cos(slope_ang)
    nz = math.sin(slope_ang)
    # Rotating around +X by -slope_ang tilts the vertical -Y front normal UPWARD to match (0, -cos, +sin)!
    base_parts.append(make_textured_quad(
        "JerusalemNameplate", width=0.064, height=0.024,
        center=(0.0, y_mid_slope + ny * 0.0014, z_mid_slope + nz * 0.0014),
        rot_euler=(-slope_ang, 0.0, 0.0), mat=plaque_mat, thickness=0.0024
    ))

    # 4. Tall upright square stone column rising from top of plinth (centered slightly aft of sloped front)
    col_y = 0.010
    col_h = 0.088
    col_w = 0.056
    z_col_bot = foot_h + plinth_h
    base_parts.append(make_beveled_box(
        "StoneColumn", (col_w, col_w, col_h),
        center=(0.0, col_y, z_col_bot + col_h * 0.5),
        bevel=0.0012, segments=2, mat=stone_mat, uv_scale=6.5
    ))

    # 5. Turned brass spindle & swivel collar on top of stone column
    z_col_top = z_col_bot + col_h
    collar_h = 0.011
    c_prof = [
        (0.0145, 0.0), (0.0155, 0.002), (0.0120, 0.004),
        (0.0120, 0.008), (0.0140, 0.010), (0.0115, collar_h),
    ]
    base_parts.append(make_lathe("TrophyCollar", c_prof, segments=28,
                                 center=(0.0, col_y, z_col_top), mat=gold_pol, smooth=True))

    join_objects(base_parts, name=f"{sku}_Base")

    # 6. Miniature Revolving Silver-Dominant Jerusalem Sphere + Flat Helical Multilingual Gold Ribbon!
    R = 0.0445
    globe_cz = z_col_top + collar_h + R * 0.90
    globe = build_jerusalem_globe(
        radius=R, center_z=globe_cz, mats=mats,
        style="silver_dominant", density=0.92, seed=301 if not is_b else 302,
        trophy_mode=True
    )
    globe.location = Vector((0.0, col_y, globe_cz))

    ribbon_mat = make_trophy_ribbon_material("FM_TrophyRibbon")
    ribbon = make_helical_flat_ribbon(
        "HelicalGoldRibbon", center_y=col_y,
        z_bot=z_col_top + 0.011, z_top=globe_cz - R * 0.14,
        r_bot=0.0255, r_top=R * 1.25,
        band_h=0.0118, band_t=0.0018, turns=1.78, mat=ribbon_mat
    )
    ribbon.name = f"{sku}_Ribbon"

    ref_file = "M03B/00.jpg" if is_b else "M03A/00.jpg"
    render_verification_views(
        sku,
        os.path.join(REF_BASE, ref_file),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=-22.0, front_elev_deg=11.0,
        alt_az_deg=145.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.55
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        DIMS_CM, preserve_aspect=True, revolve_obj_name="RevolveGlobe"
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in ("M03A", "M03B")]
    if not targets:
        targets = ["M03A", "M03B"]
    for sku in targets:
        build_trophy(sku)
