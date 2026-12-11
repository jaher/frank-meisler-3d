#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Candlesticks Room (G160):
  - Keep ornate cast-silver & gilded filigree tray (`FM_PBR_G160` between z=0.0265..0.0415, POM intact).
  - Replace warped chalky-grey granite block with precision CAD beveled Nero Assoluto mirror-polished
    black granite plinth (`14.0 x 6.4 x 2.65 cm`) + crisp floating 24K gold `Frank Meisler` signature.
  - Replace warped old candle sockets with TWO precision lathe-turned gleaming 24K spun-brass Shabbat
    candle cups with wide beveled drip saucers, fluted waists, base collar rings & deep turned candle
    wells matching `refs/candlesticks/G160/00.jpg`!
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
from mathutils import Vector

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import (
    make_champagne_gold_mat,
    make_nero_granite_mat,
    unify_uvs,
)
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth

REF_IMG = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/candlesticks/G160/00.jpg"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/candlesticks")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def make_open_candle_cup(name, cx, cy, z_base, mat, segs=56):
    """Precision hollow lathe-turned 24K spun-brass Shabbat candle drip cup matching G160/00.jpg."""
    # Closed outer-to-inner revolution profile (r, z)
    prof = [
        (0.0176, z_base + 0.0000),
        (0.0178, z_base + 0.0024),
        (0.0172, z_base + 0.0042),
        (0.0156, z_base + 0.0046),  # collar step
        (0.0144, z_base + 0.0056),  # concave waist
        (0.0148, z_base + 0.0082),
        (0.0175, z_base + 0.0110),  # saucer flare
        (0.0216, z_base + 0.0148),
        (0.0222, z_base + 0.0160),  # crisp outer drip lip
        (0.0212, z_base + 0.0168),  # top rim
        (0.0185, z_base + 0.0154),  # bevelled inner saucer slope
        (0.0138, z_base + 0.0124),  # socket mouth
        (0.0122, z_base + 0.0112),  # turned inner ring 1
        (0.0125, z_base + 0.0102),
        (0.0120, z_base + 0.0092),  # turned inner ring 2
        (0.0123, z_base + 0.0080),
        (0.0118, z_base + 0.0068),  # turned inner ring 3
        (0.0116, z_base + 0.0024),  # deep candle socket floor
    ]
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        rings.append([
            bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z))
            for s in range(segs)
        ])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
    bot_c = bm.verts.new((cx, cy, z_base))
    in_c = bm.verts.new((cx, cy, z_base + 0.0024))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((bot_c, rings[0][sn], rings[0][s]))
        bm.faces.new((in_c, rings[-1][s], rings[-1][sn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=30.0)


def main():
    sku = "G160"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/G160.glb")
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Keep ornate silver/gold filigree tray (0.0265..0.0418) intact (`FM_PBR_G160`, POM preserved!)
    bm = bmesh.new()
    bm.from_mesh(fig.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0265 or v.co.z > 0.0418]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zmin = min(v.co.z for v in bm.verts)
    zmax = max(v.co.z for v in bm.verts)
    cx_f = 0.5 * (min(xs) + max(xs))
    cy_f = 0.5 * (min(ys) + max(ys))
    plinth_h = 0.0265
    dz = (plinth_h - 0.0010) - zmin
    for v in bm.verts:
        v.co.x -= cx_f
        v.co.y -= cy_f
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    tray_top = zmax + dz
    mat_granite = make_nero_granite_mat("FM_G160_NeroGranite", seed=450)
    mat_brass = make_champagne_gold_mat("FM_G160_SpunBrass", polished=True, seed=451)

    plinth_w, plinth_d = 0.140, 0.064
    parts = [
        fig,
        make_beveled_rect_plinth("G160_Plinth", plinth_w, plinth_d, 0.0, plinth_h, mat_granite, bevel=0.0016),
        make_open_candle_cup("G160_CupL", -0.0295, 0.0, tray_top - 0.0032, mat_brass),
        make_open_candle_cup("G160_CupR", +0.0295, 0.0, tray_top - 0.0032, mat_brass),
        make_gold_sig_quad("G160", width=0.036, cx=0.0, cz=plinth_h * 0.50, y_front=-plinth_d * 0.5 - 0.0005),
    ]
    unify_uvs(parts)
    join_objects(parts, name="FM_G160")

    render_verification_views(
        sku, REF_IMG,
        os.path.join(OUT_CMP, "G160_pass7.png"),
        front_az_deg=14.0, front_elev_deg=24.0, alt_az_deg=-26.0, alt_elev_deg=28.0,
        samples=30, res=560, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, "G160.glb")
    normalize_and_export_glb(out_glb, {"height": 5.6, "width": 14.0, "length": 6.4}, preserve_aspect=True)
    print(f"[G160] Pass 7 Candlesticks DONE -> {out_glb}", flush=True)


if __name__ == "__main__":
    main()
