#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuild for `candlesticks` (G090 Grapevine Candlesticks):
  Replaces the washed-out pale-grey marble tray with a crisp beveled warm rose-salmon veined
  Jerusalem marble rectangular tray lifted on 4 gleaming turned 24K brass bun feet, while
  preserving BOTH sculpted silver/gold grapevine column candlesticks AND the intact authentic
  Hebrew front plaque ("הנרות הללו קדש הם") proud on the front face!
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy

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

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/candlesticks")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks")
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


def build_G090():
    sku = "G090"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/candlesticks/{sku}.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    xs = [v.co.x for v in sculpt.data.vertices]
    ys = [v.co.y for v in sculpt.data.vertices]
    zs = [v.co.z for v in sculpt.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Keep both grapevine candlesticks (z >= 0.0338) AND crisp authentic Hebrew front plaque (trimming surrounding pale grey stone halo!)
    del_v = [
        v for v in bm.verts
        if v.co.z < 0.0338 and not (v.co.y < -0.0620 and abs(v.co.x) < 0.0445 and 0.0150 < v.co.z < 0.0235)
    ]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Warm rose-salmon veined Jerusalem marble matching the real product photo
    mat_rose = make_veined_marble_mat(
        "FM_G090_RoseJerusalemMarble",
        base_rgb=(0.76, 0.56, 0.49),
        vein_dark_rgb=(0.50, 0.30, 0.25),
        vein_white_rgb=(0.94, 0.87, 0.82),
        seed=90,
        white_vein_gain=0.38,
    )
    mat_brass = make_brass_mat("FM_G090_BrassFeet", rgb=(0.85, 0.67, 0.25), roughness=0.20, seed=91)

    box_w, box_d, box_h = 0.1895, 0.1234, 0.0268
    feet_h = 0.0078
    z_slab0 = feet_h - 0.0005

    parts = [
        sculpt,
        make_beveled_box("G090_MarbleTray", (box_w, box_d, box_h), (0.0, 0.0, z_slab0 + box_h * 0.5), bevel=0.0018, mat=mat_rose),
        # Crisp antique-brass backing plate tucked neatly BEHIND the raised sculpted Hebrew relief (front=-0.0621 vs relief=-0.0630)!
        make_beveled_box("G090_HebrewPlaqueBack", (0.088, 0.0014, 0.0096), (0.0, -box_d * 0.5 + 0.0003, 0.0192), bevel=0.0004, mat=mat_brass),
    ]
    r_f = 0.0068
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"G090_Foot_{idx}", sx * (box_w * 0.5 - 0.016), sy * (box_d * 0.5 - 0.014),
            0.000, r_top=r_f * 0.90, r_bot=r_f, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
        ))

    unify_uvs(parts)
    join_objects(parts, name="FM_G090")

    ref_fp = "/workspace/meisler-nanobanana/all/G090-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=12.0, alt_az_deg=34.0, alt_elev_deg=20.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print("[G090] Pass 5 candlesticks marble tray DONE!", flush=True)


if __name__ == "__main__":
    build_G090()
