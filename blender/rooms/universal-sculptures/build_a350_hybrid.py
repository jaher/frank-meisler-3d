#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuild for `universal-sculptures/A350` (Film Director, H=48 cm):
  - Upgrades from the broken spindly Pass-1 mesh (IoU=0.255) to our newly generated high-res
    multi-seed Hunyuan3D-2 sculpture (IoU=0.834) with the authentic spiral film-strip tripod
    column, twin-reel vintage cinema camera, megaphone, raised fist, and film reel/clapboard!
  - Rotates the sculpture by -42° around Z so the director faces the gallery viewer straight-on
    matching A350-enhanced_photo.png.
  - Replaces the AI green base (z < 0.0425) with a razor-crisp CAD 2-tier beveled emerald
    Verde-Alpi veined marble plinth lifted on 4 turned 24K gold stepped bun feet!
"""

import importlib.util
import math
import os
import shutil
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
from mathutils import Matrix

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, make_beveled_box, reset_scene
from blender.lib.studio import render_verification_views

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_veined_marble_mat = _mod_rs.make_veined_marble_mat

_spec_jr = importlib.util.spec_from_file_location(
    "build_jerusalem_spheres_hybrid",
    "/workspace/blender/rooms/jerusalem/build_jerusalem_spheres_hybrid.py",
)
_mod_jr = importlib.util.module_from_spec(_spec_jr)
_spec_jr.loader.exec_module(_mod_jr)
make_brass_mat = _mod_jr.make_brass_mat
make_turned_foot = _mod_jr.make_turned_foot

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/universal-sculptures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/universal-sculptures")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def build_a350():
    reset_scene()
    hy3d_src = os.path.join(OUT_STG, "A350.glb")
    raw_copy = os.path.join(OUT_STG, "A350_hy3d_raw.glb")
    if not os.path.exists(raw_copy):
        shutil.copy2(hy3d_src, raw_copy)
    bpy.ops.import_scene.gltf(filepath=raw_copy)
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # 1. Trim entire old AI green base slab & top skin cleanly (z < 0.0535), keeping director, tripod legs, spiral film strip, reel & clapboard!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0535]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    # Rotate around Z so director & camera match A350-enhanced_photo.png front angle!
    bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.radians(-40.0), 4, "Z"), verts=bm.verts)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx_s, cy_s = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    for v in bm.verts:
        v.co.x -= cx_s
        v.co.y -= cy_s
    foot_pts = [v.co for v in bm.verts if v.co.z < 0.080]
    fx_min, fx_max = min(p.x for p in foot_pts), max(p.x for p in foot_pts)
    fy_min, fy_max = min(p.y for p in foot_pts), max(p.y for p in foot_pts)
    print(f"[A350] Rotated clean footprint X:[{fx_min:.4f},{fx_max:.4f}] Y:[{fy_min:.4f},{fy_max:.4f}]", flush=True)
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Rich deep forest-emerald Verde-Alpi veined marble plinth matching A350 studio photo!
    mat_verde = make_veined_marble_mat(
        "FM_A350_VerdeAlpiMarble",
        base_rgb=(0.068, 0.235, 0.160),
        vein_dark_rgb=(0.018, 0.080, 0.052),
        vein_white_rgb=(0.60, 0.70, 0.64),
        seed=350,
        white_vein_gain=0.34,
    )
    mat_brass = make_brass_mat("FM_A350_BrassFeet", rgb=(0.82, 0.65, 0.26), roughness=0.22, seed=351)

    px_c = 0.5 * (fx_min + fx_max)
    py_c = 0.5 * (fy_min + fy_max)
    w_top = min(0.280, max(0.240, (fx_max - fx_min) + 0.044))
    d_top = min(0.240, max(0.205, (fy_max - fy_min) + 0.044))
    w_bot = w_top + 0.020
    d_bot = d_top + 0.020

    parts = [sculpt]
    # 2. Crisp 2-tier beveled emerald Verde-Alpi marble plinth sitting atop 4 turned 24K brass bun feet!
    #    Bottom wide tier: z=[0.012, 0.036]; Upper bevel tier: z=[0.034, 0.0545]
    parts.append(make_beveled_box("A350_VerdeLower", (w_bot, d_bot, 0.0245), (px_c, py_c, 0.02425), bevel=0.0022, mat=mat_verde))
    parts.append(make_beveled_box("A350_VerdeUpper", (w_top, d_top, 0.0205), (px_c, py_c, 0.04425), bevel=0.0020, mat=mat_verde))
    # 4 turned 24K brass bun feet at corners (z=[0.000, 0.012])!
    dx_f = w_bot * 0.5 - 0.024
    dy_f = d_bot * 0.5 - 0.024
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"A350_Foot_{idx}", px_c + sx * dx_f, py_c + sy * dy_f, 0.000,
            r_top=0.0115, r_bot=0.0130, h=0.0125, mat=mat_brass, stepped=False,
        ))

    unify_uvs(parts)
    join_objects(parts, name="FM_A350")

    render_verification_views(
        "A350", os.path.join(NB3_DIR, "A350-enhanced_photo.png"),
        os.path.join(OUT_CMP, "A350_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=36.0, alt_elev_deg=17.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "A350.glb"),
        {"height": 48.0, "width": 28.0, "length": 26.0},
        preserve_aspect=True,
    )
    print("[A350] Film Director HY3D + rotated front + Verde-Alpi plinth + 4 brass feet DONE!", flush=True)


if __name__ == "__main__":
    build_a350()
