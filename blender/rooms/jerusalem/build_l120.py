"""
Blender model builder for L120: JERUSALEM HAMSA
Catalog dimensions: H 17.0 x W 9.5 x L 7.0 cm.
Matches L120/00.png..07.png (front, hinged door, calligraphic Chai, cobalt lapis eye,
5-turret Jerusalem crown, 3 downward fingers + 2 curved upturned thumbs, flared brass foot,
black granite base with Frank Meisler signature, and gold Hebrew medallion + Star of David on back).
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
    make_round_hebrew_medallion_material,
)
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
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/L120"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem/L120.png"
OUT_GLB = "/workspace/models/jerusalem/L120.glb"
DIMS_CM = {"height": 17.0, "width": 9.5, "length": 7.0}


def make_capsule_finger(name, radius, cyl_h, center, scale_y=0.76, mat=None):
    """Smooth rounded vertical finger with hemispherical lower tip."""
    profile = []
    # Lower hemisphere (10 rings)
    for i in range(11):
        a = -math.pi * 0.5 + (i / 10.0) * (math.pi * 0.5)
        profile.append((math.cos(a) * radius, radius + math.sin(a) * radius))
    # Upper cylindrical shaft tapering slightly into palm
    profile.append((radius * 0.98, radius + cyl_h * 0.55))
    profile.append((radius * 0.94, radius + cyl_h))
    profile.append((0.0, radius + cyl_h + 0.001))
    obj = make_lathe(name, profile, segments=28, center=center, mat=mat, smooth=True)
    # Apply subtle front-back flattening in vertex space
    for v in obj.data.vertices:
        v.co.y *= scale_y
    obj.data.update()
    return obj


def make_curved_thumb(name, side, base_x, base_z, mat):
    """Sweeping outward-and-upward curving Hamsa thumb matching L120/00.png."""
    bm = bmesh.new()
    steps = 16
    segs = 18
    rings = []
    for i in range(steps + 1):
        t = i / steps
        # Smooth sweeping curve: slightly down then gracefully curling outward & upward!
        x = base_x + side * (0.0225 * t)
        z = base_z - 0.0085 * math.sin(t * math.pi * 0.78) + 0.0055 * (t ** 2.4)
        rx = 0.0074 * (1.0 - 0.72 * (t ** 1.6))
        ry = 0.0056 * (1.0 - 0.68 * (t ** 1.6))
        # Tangent along curve for clean perpendicular ring
        dt = 0.01
        t2 = min(1.0, t + dt)
        tx = side * 0.0225
        tz = -0.0085 * math.pi * 0.78 * math.cos(t * math.pi * 0.78) + 0.0055 * 2.4 * (t ** 1.4)
        tang = Vector((tx, 0.0, tz)).normalized()
        normal_xz = Vector((-tang.z, 0.0, tang.x)).normalized()
        if i == steps:
            v = bm.verts.new((x, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for j in range(segs):
                a = (j / segs) * math.tau
                p = Vector((x, 0.0, z)) + normal_xz * (math.cos(a) * rx) + Vector((0.0, math.sin(a) * ry, 0.0))
                ring.append(bm.verts.new(p))
            rings.append(ring)

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r1) == 1:
            for j in range(segs):
                bm.faces.new((r0[j], r0[(j + 1) % segs], r1[0]))
        else:
            for j in range(segs):
                nj = (j + 1) % segs
                bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
    bm.faces.new(list(reversed(rings[0])))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_calligraphic_chai(name, center_x, front_y, center_z, scale, mat):
    """
    Smooth sculpted gold calligraphic Hebrew 'חי' (Chai) matching L120/03.png:
    Built with smooth swept cylindrical strokes (zero overlapping-box shading glitches!).
    """
    bm = bmesh.new()
    s = scale

    def _tube_path(pts, r=0.0013 * s, segs=10):
        rings = []
        for i, (px, pz) in enumerate(pts):
            if i == 0:
                tx, tz = pts[1][0] - px, pts[1][1] - pz
            elif i == len(pts) - 1:
                tx, tz = px - pts[-2][0], pz - pts[-2][1]
            else:
                tx, tz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            ln = math.hypot(tx, tz) or 1.0
            nx, nz = -tz / ln, tx / ln
            ring = []
            for j in range(segs):
                a = (j / segs) * math.tau
                vx = px + nx * math.cos(a) * r
                vy = math.sin(a) * r * 0.85
                vz = pz + nz * math.cos(a) * r
                ring.append(bm.verts.new((vx, vy, vz)))
            rings.append(ring)
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for j in range(segs):
                nj = (j + 1) % segs
                bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    def _bead(x, z, rx, rz=None):
        if rz is None:
            rz = rx
        res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=1.0)
        bmesh.ops.scale(bm, vec=(rx, min(rx, rz) * 0.85, rz), verts=res["verts"])
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((x, 0.0, z)))

    # Letter Chet (right side, +X): arched top crossbar + two slender legs with diamond feet
    _tube_path([
        (0.0014 * s, 0.0072 * s), (0.0055 * s, 0.0078 * s),
        (0.0102 * s, 0.0074 * s), (0.0120 * s, 0.0058 * s),
    ], r=0.00155 * s)
    _tube_path([(0.0114 * s, 0.0064 * s), (0.0114 * s, -0.0082 * s)], r=0.00115 * s)
    _tube_path([(0.0018 * s, 0.0158 * s), (0.0018 * s, -0.0082 * s)], r=0.00115 * s)
    _bead(0.0114 * s, -0.0102 * s, 0.0017 * s, 0.0029 * s)
    _bead(0.0018 * s, -0.0102 * s, 0.0017 * s, 0.0029 * s)

    # Ornate trefoil finial curls atop Chet
    _tube_path([(-0.0026 * s, 0.0124 * s), (-0.0005 * s, 0.0142 * s), (0.0018 * s, 0.0144 * s),
                (0.0042 * s, 0.0142 * s), (0.0062 * s, 0.0124 * s)], r=0.00095 * s)
    _bead(0.0018 * s, 0.0172 * s, 0.0015 * s)
    _bead(-0.0028 * s, 0.0122 * s, 0.0013 * s)
    _bead(0.0064 * s, 0.0122 * s, 0.0013 * s)

    # Letter Yud (left side, -X): graceful sweeping calligraphy curl
    _tube_path([
        (-0.0126 * s, 0.0094 * s), (-0.0084 * s, 0.0076 * s),
        (-0.0044 * s, 0.0060 * s), (-0.0032 * s, 0.0018 * s),
        (-0.0040 * s, -0.0042 * s), (-0.0074 * s, -0.0068 * s),
        (-0.0106 * s, -0.0052 * s), (-0.0102 * s, -0.0020 * s),
        (-0.0072 * s, -0.0016 * s),
    ], r=0.00125 * s)
    _tube_path([(-0.0108 * s, 0.0078 * s), (-0.0098 * s, 0.0032 * s), (-0.0066 * s, 0.0028 * s)], r=0.00105 * s)

    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((center_x, front_y, center_z)))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_filigree_window(name, w, h, depth, center, mat_dark, mat_gold):
    """Dark recessed arched window with delicate golden lattice bars inside."""
    objs = []
    # Dark cavity arch
    pts = []
    hw = w * 0.5
    rect_h = h * 0.58
    pts.append((-hw, -h * 0.5))
    pts.append((hw, -h * 0.5))
    pts.append((hw, -h * 0.5 + rect_h))
    for i in range(1, 10):
        a = (i / 10.0) * math.pi
        pts.append((math.cos(a) * hw, -h * 0.5 + rect_h + math.sin(a) * (h - rect_h)))
    pts.append((-hw, -h * 0.5 + rect_h))
    cav = make_extruded_poly(f"{name}_cav", pts, depth, plane="XZ", offset_axis=center[1], mat=mat_dark)
    cav.location = Vector((center[0], 0.0, center[2]))
    objs.append(cav)

    # Gold filigree bars & micro Star-of-David motif inside window
    bar_y = center[1] - depth * 0.42
    objs.append(make_beveled_box(f"{name}_v1", (w * 0.14, depth * 0.35, h * 0.80), (center[0], bar_y, center[2]), bevel=0.0002, mat=mat_gold))
    for dz in (-h * 0.18, h * 0.08):
        objs.append(make_beveled_box(f"{name}_h{dz:.3f}", (w * 0.80, depth * 0.35, h * 0.10), (center[0], bar_y, center[2] + dz), bevel=0.0002, mat=mat_gold))
    objs.append(make_star_of_david(f"{name}_st", min(w, h) * 0.28, depth * 0.35, center=(center[0], bar_y - 0.0003, center[2] + h * 0.04), mat=mat_gold, ring=False))
    return objs


def build():
    reset_scene()
    mats = get_material_palette()
    silver = mats["silver_satin"]
    silver_city = mats["silver_chased_city"]
    silver_satin = mats["silver_satin"]
    gold = mats["gold"]
    gold_ant = mats["gold_antique"]
    gold_pol = mats["gold_polished"]
    dark = mats["cavity_dark"]
    lapis = mats["lapis"]

    objs = []

    # 1. Black granite rectangular block base (W=6.4cm, H=2.85cm, D=5.2cm) + Frank Meisler gold signature
    base_objs, top_base_z = make_granite_block_base(mats, width=0.064, height=0.0285, depth=0.052)
    objs.extend(base_objs)

    # 2. Flared turned brass/gold circular pedestal foot matching L120/00.png
    foot_profile = [
        (0.0112, 0.0),
        (0.0115, 0.0014),
        (0.0098, 0.0024),
        (0.0056, 0.0054),
        (0.0046, 0.0080),
        (0.0064, 0.0095),
        (0.0058, 0.0112),
    ]
    foot = make_lathe("BrassPedestalFoot", foot_profile, segments=32, center=(0, 0, top_base_z), mat=gold_pol, smooth=True)
    objs.append(foot)
    z_finger_tip = top_base_z + 0.0102  # bottom of middle finger rests snugly in the brass cup

    # 3. Three downward-pointing rounded cylindrical silver fingers
    # Middle finger: longest, centered at x=0
    objs.append(make_capsule_finger("FingerMid", radius=0.0084, cyl_h=0.044, center=(0.0, 0.0, z_finger_tip), scale_y=0.82, mat=silver))
    # Left & Right fingers: slightly shorter, tucked cleanly against middle finger + dark oxidized crease lines
    for side in (-1, 1):
        objs.append(make_capsule_finger(
            f"FingerSide_{side}", radius=0.0076, cyl_h=0.0365,
            center=(side * 0.0154, 0.0, z_finger_tip + 0.0076), scale_y=0.82, mat=silver
        ))
        # Subtle recessed satin shadow crease between fingers (never harsh black!)
        objs.append(make_beveled_box(
            f"FingerGroove_{side}", (0.0007, 0.0075, 0.0320),
            center=(side * 0.0078, -0.0012, z_finger_tip + 0.0305), bevel=0.0001, mat=mats["silver_dark"]
        ))

    # 4. Sculpted Palm Body (flat bottom seam where fingers join -> gracefully arched upper rim)
    z_palm_bot = z_finger_tip + 0.0445
    palm_w = 0.0475
    palm_arch_r = palm_w * 0.50
    palm_straight_h = 0.0175
    palm_d = 0.0155

    palm_pts = [(-palm_w * 0.5, z_palm_bot), (palm_w * 0.5, z_palm_bot), (palm_w * 0.5, z_palm_bot + palm_straight_h)]
    for i in range(1, 20):
        a = (i / 20.0) * math.pi
        palm_pts.append((math.cos(a) * palm_arch_r, z_palm_bot + palm_straight_h + math.sin(a) * palm_arch_r * 0.96))
    palm_pts.append((-palm_w * 0.5, z_palm_bot + palm_straight_h))

    palm = make_extruded_poly("HamsaPalm", palm_pts, palm_d, plane="XZ", offset_axis=0.0, bevel=0.0022, mat=silver, smooth=True)
    objs.append(palm)

    # Raised arched Hinged Door on front of palm (L120/00.png, 03.png, 05.png)
    door_w = 0.0365
    door_r = door_w * 0.5
    door_sh = 0.0148
    door_pts = [(-door_r, z_palm_bot + 0.0012), (door_r, z_palm_bot + 0.0012), (door_r, z_palm_bot + 0.0012 + door_sh)]
    for i in range(1, 18):
        a = (i / 18.0) * math.pi
        door_pts.append((math.cos(a) * door_r, z_palm_bot + 0.0012 + door_sh + math.sin(a) * door_r * 0.92))
    door_pts.append((-door_r, z_palm_bot + 0.0012 + door_sh))
    # Dark oxidized outline groove framing the hinged door cleanly (matches L120/00.png!)
    door_seam_pts = [(px * 1.045, z_palm_bot + 0.0004 + (pz - (z_palm_bot + 0.0012)) * 1.035) for (px, pz) in door_pts]
    objs.append(make_extruded_poly("HamsaDoorSeam", door_seam_pts, 0.0034, plane="XZ",
                                   offset_axis=-palm_d * 0.5 - 0.0005, bevel=0.0, mat=dark, smooth=False))
    door = make_extruded_poly("HamsaDoor", door_pts, 0.0048, plane="XZ", offset_axis=-palm_d * 0.5 - 0.0014, bevel=0.0009, mat=silver_satin, smooth=True)
    objs.append(door)

    # 3-knuckle vertical barrel hinge on left side of door (x = -door_r - 0.002)
    hinge_x = -door_r - 0.0018
    hinge_y = -palm_d * 0.5 - 0.0018
    for k in range(3):
        hz = z_palm_bot + 0.0045 + k * 0.0068
        objs.append(make_lathe(
            f"DoorHinge_{k}",
            [(0.0028, 0.0), (0.0032, 0.0008), (0.0032, 0.0052), (0.0028, 0.0060)],
            segments=18, center=(hinge_x, hinge_y, hz), mat=silver, smooth=True
        ))

    # Right door latch knob + tiny brass pin
    latch_x = door_r + 0.0022
    latch_y = -palm_d * 0.5 - 0.0020
    objs.append(make_lathe(
        "DoorLatch",
        [(0.0022, 0.0), (0.0026, 0.002), (0.0026, 0.0095), (0.0018, 0.0115)],
        segments=14, center=(latch_x, latch_y, z_palm_bot + 0.0072), mat=silver, smooth=True
    ))
    bm_pin = bmesh.new()
    bmesh.ops.create_uvsphere(bm_pin, u_segments=10, v_segments=8, radius=0.0017)
    bmesh.ops.translate(bm_pin, verts=bm_pin.verts, vec=Vector((latch_x, latch_y - 0.0014, z_palm_bot + 0.0162)))
    objs.append(new_mesh_obj("LatchPin", bm_pin, mat=gold_ant, smooth=True))

    # Raised ornate calligraphic gold Chai ('חי') on front of hinged door
    objs.append(make_calligraphic_chai(
        "GoldChai", center_x=0.0, front_y=-palm_d * 0.5 - 0.0042,
        center_z=z_palm_bot + 0.0172, scale=0.86, mat=gold
    ))

    # 5. Two graceful outward-flaring upturned silver thumbs
    for side in (-1, 1):
        objs.append(make_curved_thumb(f"Thumb_{side}", side, side * 0.0205, z_palm_bot + 0.0092, mat=silver))

    # 6. Five-Turret Jerusalem Crown atop the Hamsa (L120/00.png & 05.png)
    z_crown_base = z_palm_bot + palm_straight_h + palm_arch_r * 0.60

    # Central prominent antique-gold tower with recessed almond Lapis Lazuli eye & golden dome!
    ct_w, ct_h, ct_d = 0.0195, 0.0255, 0.0185
    # Shaped slightly notched bottom matching L120/05.png
    ct_pts = [
        (-ct_w * 0.5, z_crown_base),
        (-ct_w * 0.28, z_crown_base),
        (-ct_w * 0.18, z_crown_base + 0.0032),
        (ct_w * 0.18, z_crown_base + 0.0032),
        (ct_w * 0.28, z_crown_base),
        (ct_w * 0.5, z_crown_base),
        (ct_w * 0.5, z_crown_base + ct_h),
        (-ct_w * 0.5, z_crown_base + ct_h),
    ]
    objs.append(make_extruded_poly("CenterGoldTower", ct_pts, ct_d, plane="XZ", offset_axis=0.0, bevel=0.0010, mat=gold_ant, smooth=False))

    # Raised almond-shaped eye bezel on front of central gold tower
    eye_z = z_crown_base + ct_h * 0.54
    eye_y = -ct_d * 0.5 - 0.0008
    eye_pts = []
    for i in range(20):
        t = i / 20.0
        a = t * math.tau
        ex = math.cos(a) * 0.0086
        ez = math.sin(a) * 0.0052 * (1.0 - 0.22 * abs(math.cos(a)))
        eye_pts.append((ex, eye_z + ez))
    objs.append(make_extruded_poly("EyeAlmondRim", eye_pts, 0.0022, plane="XZ", offset_axis=eye_y, bevel=0.0005, mat=gold, smooth=True))
    # Dark inner almond shadow recess
    eye_in = [(px * 0.80, eye_z + (pz - eye_z) * 0.78) for (px, pz) in eye_pts]
    objs.append(make_extruded_poly("EyeAlmondRecess", eye_in, 0.0026, plane="XZ", offset_axis=eye_y - 0.0004, mat=dark, smooth=True))

    # Glossy cobalt-blue Lapis Lazuli oval cabochon eye + dark brow crease above eye (L120/05.png)
    objs.append(make_beveled_box("EyeBrowCrease", (ct_w * 0.86, 0.0018, 0.0014),
                                 (0.0, eye_y - 0.0002, eye_z + 0.0064), bevel=0.0002, mat=dark))
    bm_lap = bmesh.new()
    bmesh.ops.create_uvsphere(bm_lap, u_segments=24, v_segments=16, radius=0.0048)
    bmesh.ops.scale(bm_lap, vec=(1.04, 0.65, 0.94), verts=bm_lap.verts)
    bmesh.ops.translate(bm_lap, verts=bm_lap.verts, vec=Vector((0.0, eye_y - 0.0016, eye_z)))
    objs.append(new_mesh_obj("LapisCabochonEye", bm_lap, mat=lapis, smooth=True))

    # Crowning central smooth hemispherical antique-gold dome
    objs.append(make_dome("CenterTopDome", radius=0.0086, height_scale=0.95, segments=24, rings=10,
                          center=(0.0, 0.0, z_crown_base + ct_h - 0.0006), mat=gold_ant))

    # Inner flanking slender silver turrets + gold filigree windows + small gold domes
    for side in (-1, 1):
        ix = side * 0.0156
        ih = 0.0225
        iw = 0.0082
        id_ = 0.0135
        objs.append(make_beveled_box(
            f"InnerTurret_{side}", (iw, id_, ih),
            center=(ix, 0.0, z_crown_base + ih * 0.5 - 0.001),
            bevel=0.0007, mat=silver_city
        ))
        # Dark recessed gold-filigree arched window on upper facade + slit below
        objs.extend(make_filigree_window(
            f"InnerWin_{side}", w=0.0044, h=0.0072, depth=0.0016,
            center=(ix, -id_ * 0.5 - 0.0002, z_crown_base + ih * 0.64),
            mat_dark=dark, mat_gold=gold
        ))
        objs.append(make_beveled_box(
            f"InnerSlit_{side}", (0.0018, 0.0016, 0.0038),
            center=(ix, -id_ * 0.5 - 0.0002, z_crown_base + ih * 0.25),
            bevel=0.0001, mat=dark
        ))
        objs.append(make_dome(
            f"InnerDome_{side}", radius=0.0033, height_scale=1.1, segments=16, rings=7,
            center=(ix, 0.0, z_crown_base + ih - 0.0012), mat=gold_ant
        ))

    # Outer shoulder silver corner turrets + larger filigree windows + curved gold quarter-domes
    for side in (-1, 1):
        ox = side * 0.0242
        oh = 0.0172
        ow = 0.0094
        od = 0.0130
        objs.append(make_beveled_box(
            f"OuterTurret_{side}", (ow, od, oh),
            center=(ox, 0.0, z_crown_base + oh * 0.5 - 0.0055),
            bevel=0.0007, mat=silver_city
        ))
        # Stepped bracket supporting outer turret onto palm shoulder
        objs.append(make_beveled_box(
            f"OuterCorbel_{side}", (ow * 0.72, od * 0.85, 0.0052),
            center=(ox - side * 0.0014, 0.0, z_crown_base - 0.0076),
            bevel=0.0005, mat=silver_satin
        ))
        objs.extend(make_filigree_window(
            f"OuterWin_{side}", w=0.0056, h=0.0096, depth=0.0018,
            center=(ox, -od * 0.5 - 0.0002, z_crown_base + 0.0028),
            mat_dark=dark, mat_gold=gold
        ))
        # Sloping gold quarter-dome roof hugging inward against the inner turret (exact L120/00.png!)
        bm_qd = bmesh.new()
        bmesh.ops.create_uvsphere(bm_qd, u_segments=16, v_segments=10, radius=1.0)
        for v in bm_qd.verts:
            if v.co.z < 0:
                v.co.z *= 0.15
            if v.co.x * side < 0:
                v.co.x *= 0.28
        bmesh.ops.scale(bm_qd, vec=(0.0068, 0.0056, 0.0056), verts=bm_qd.verts)
        bmesh.ops.translate(bm_qd, verts=bm_qd.verts, vec=Vector((ox - side * 0.0036, 0.0, z_crown_base + oh - 0.0058)))
        objs.append(new_mesh_obj(f"OuterDome_{side}", bm_qd, mat=gold_ant, smooth=True))

    # 7. Back Reverse Medallion & Star of David (matching L120/02.png & 06.png!)
    back_y = palm_d * 0.5 + 0.0010
    med_mat = make_round_hebrew_medallion_material(
        "FM_L120_BackMed", ["אם", "אשכחך", "ירושלים", "תשכח", "ימיני"]
    )
    back_rim = make_lathe(
        "BackGoldRim",
        [(0.0124, 0.0), (0.0148, 0.0), (0.0148, 0.0028), (0.0124, 0.0028), (0.0124, 0.0)],
        segments=32, center=(0, back_y, z_palm_bot + 0.020),
        rot_euler=(-math.pi / 2.0, 0, 0), mat=gold_ant, smooth=True,
        cap_bottom=False, cap_top=False
    )
    objs.append(back_rim)
    # Planar UV-mapped Hebrew disc cleanly visible inside the open gold ring (matching L120/06.png!)
    bm_bd = bmesh.new()
    r_d = 0.0126
    cz_d = z_palm_bot + 0.020
    dv = [bm_bd.verts.new((math.cos(i / 32.0 * math.tau) * r_d, back_y + 0.0022, cz_d + math.sin(i / 32.0 * math.tau) * r_d)) for i in range(32)]
    fd = bm_bd.faces.new(list(reversed(dv)))
    uv_bd = bm_bd.loops.layers.uv.verify()
    for loop in fd.loops:
        co = loop.vert.co
        u = 1.0 - (co.x / (2.0 * r_d) + 0.5)
        v = (co.z - cz_d) / (2.0 * r_d) + 0.5
        loop[uv_bd].uv = (u, v)
    objs.append(new_mesh_obj("BackGoldDisc", bm_bd, mat=med_mat, smooth=False, box_uv_scale=None))
    # Small gold Star of David on reverse of central tower
    objs.append(make_star_of_david(
        "BackStar", radius=0.0056, thickness=0.0022,
        center=(0.0, ct_d * 0.5 + 0.0010, eye_z), mat=gold, ring=True
    ))

    join_objects(objs, name="L120_JerusalemHamsa")

    render_verification_views(
        "L120", os.path.join(REF_DIR, "00.png"), OUT_CMP,
        front_az_deg=0.0, front_elev_deg=6.0,
        alt_az_deg=150.0, alt_elev_deg=14.0,
        samples=32, res=512, dist_mult=2.35
    )
    normalize_and_export_glb(OUT_GLB, DIMS_CM, preserve_aspect=True)


if __name__ == "__main__":
    build()
