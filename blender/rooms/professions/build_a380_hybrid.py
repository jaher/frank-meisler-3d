#!/usr/bin/env python3
"""
Hybrid Sculpt + Precision 3D Fishing Rod & Continuous Line Arch for Professions `A380`
(Lucky Fisherman with Dog).

Fixes the disconnected/floating AI fishing line visible in oblique 3D views by preserving
100% of the sculpted fisherman, gold reel, golden fish, dog, and honed green marble plinth
(with exact UVs & registered A380-height.webp POM), while replacing only the broken upper
rod tip & floating arch with:
  - Precision tapered 24K gold upper fishing rod with 3 tiny gold line-guide rings
  - Continuous, unbroken graceful 3D fine silver wire fishing line arch curving smoothly
    from the exact rod tip directly into the lifted golden fish!

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/professions/build_a380_hybrid.py
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector

from blender.lib.materials import get_material_palette
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
SRC_GLB = os.path.join(PASS_SCRATCH, "staged/professions/A380.glb")
REF_00 = os.path.join(ORIG_SCRATCH, "refs/professions/A380/00.jpg")

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/professions/A380.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/professions/A380-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/professions/A380_hybrid_after.png")


def _add_tube(bm, pts, radius, n_sides=10, cap_start=True, cap_end=True):
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        ring = []
        for s in range(n_sides):
            ang = 2.0 * math.pi * s / n_sides
            ring.append(bm.verts.new(p + (u * math.cos(ang) + v * math.sin(ang)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])


def _cubic_bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        u = 1.0 - t
        pts.append(u**3 * p0 + 3 * u**2 * t * p1 + 3 * u * t**2 * p2 + t**3 * p3)
    return pts


def main():
    reset_scene()
    mats = get_material_palette()

    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    fig_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig_obj
    fig_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Probe exact rod shaft join point at z in [0.150, 0.160] and fish top at z in [0.162, 0.172]
    co = np.array([list(v.co) for v in fig_obj.data.vertices])
    m_rod = (co[:, 2] >= 0.148) & (co[:, 2] <= 0.158) & (co[:, 0] < -0.044)
    m_fish = (co[:, 2] >= 0.162) & (co[:, 2] <= 0.172) & (co[:, 0] > -0.006) & (co[:, 0] < 0.015)
    rod_base = Vector(co[m_rod].mean(axis=0)) if m_rod.sum() else Vector((-0.052, -0.012, 0.153))
    fish_top = Vector(co[m_fish].mean(axis=0)) if m_fish.sum() else Vector((0.004, 0.006, 0.167))
    print(f"[A380] Measured rod_base={tuple(round(x,4) for x in rod_base)} fish_top={tuple(round(x,4) for x in fish_top)}", flush=True)

    # Trim ONLY the broken floating fishing line arch (z > 0.173) and bumpy upper rod tip (z > 0.157 & x < -0.045)
    bm_f = bmesh.new()
    bm_f.from_mesh(fig_obj.data)
    bm_f.verts.ensure_lookup_table()
    to_del = []
    for v in bm_f.verts:
        if v.co.z > 0.1735:
            to_del.append(v)
        elif v.co.z > 0.1565 and v.co.x < -0.045:
            to_del.append(v)
    bmesh.ops.delete(bm_f, geom=to_del, context="VERTS")
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    bm_f.to_mesh(fig_obj.data)
    bm_f.free()
    fig_obj.name = "A380_FishermanSculpture"
    for p in fig_obj.data.polygons:
        p.use_smooth = True
    if fig_obj.data.materials:
        fig_obj.data.materials[0].name = "FM_PBR_A380"

    # 2. Sleek precision tapered 24K gold upper fishing rod (curving gracefully upward-left matching refs/A380/00.jpg!)
    p_rod0 = rod_base + Vector((0.001, 0.0, -0.004))
    p_rod1 = rod_base + Vector((-0.008, -0.001, 0.015))
    p_rod2 = rod_base + Vector((-0.015, -0.002, 0.030))
    p_rod_tip = rod_base + Vector((-0.0185, -0.002, 0.041))
    rod_pts = _cubic_bezier(p_rod0, p_rod1, p_rod2, p_rod_tip, n=18)
    rod_radii = [0.00155 * (1.0 - 0.58 * (i / 18.0)) for i in range(19)]

    bm_r = bmesh.new()
    _add_tube(bm_r, rod_pts, rod_radii, n_sides=10)
    # 3 tiny brass line-guide rings along the upper rod
    for idx_g in (6, 12, 18):
        gp = rod_pts[idx_g]
        ring_pts = [gp + Vector((0.0018 + 0.0014 * math.cos(a), 0.0014 * math.sin(a), 0.0)) for a in np.linspace(0, 2 * math.pi, 13)]
        _add_tube(bm_r, ring_pts, 0.00042, n_sides=6, cap_start=False, cap_end=False)
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    obj_rod = new_mesh_obj("A380_GoldFishingRod", bm_r, mat=mats["gold"], smooth=True, box_uv_scale=40.0)

    # 3. Continuous, UNBROKEN graceful 3D fine sterling-silver fishing line arch: exact rod tip -> high arc -> lifted golden fish!
    p_line0 = p_rod_tip
    p_line1 = Vector((p_rod_tip.x - 0.002, p_rod_tip.y + 0.002, 0.228))
    p_line2 = Vector((fish_top.x - 0.012, fish_top.y - 0.001, 0.226))
    p_line3 = fish_top + Vector((0.0, 0.0, -0.003))
    line_pts = _cubic_bezier(p_line0, p_line1, p_line2, p_line3, n=40)

    bm_l = bmesh.new()
    _add_tube(bm_l, line_pts, 0.00058, n_sides=8)
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    obj_line = new_mesh_obj("A380_SilverFishingLine", bm_l, mat=mats["silver"], smooth=True, box_uv_scale=60.0)

    # Unify single UVMap before join_objects()
    for part in (fig_obj, obj_rod, obj_line):
        while len(part.data.uv_layers) > 1:
            part.data.uv_layers.remove(part.data.uv_layers[0])
        if part.data.uv_layers:
            part.data.uv_layers[0].name = "UVMap"

    join_objects([fig_obj, obj_rod, obj_line], name="Sculpture_A380")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="A380",
        ref_photo_path=REF_00,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=7.0,
        alt_az_deg=38.0,
        alt_elev_deg=18.0,
        samples=32,
        res=480,
    )
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 22.0, "width": 14.0, "length": 10.0},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[A380] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
