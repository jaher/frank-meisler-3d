#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Plinth Rebuilds for `candlesticks` (G150 Tree of Life & B035 Lions Menorah):
  1. G150 (Tree of Life Candlesticks): Replaces blurry pale-grey square block with crisp beveled
     Nero Assoluto granite plinth + 4 turned 24K brass bun feet!
  2. B035 (Lions Menorah/Candlestick): Replaces soft rounded dark base + blurry feet with crisp
     2-tier beveled Nero Assoluto granite plinth + 4 turned 24K brass bun feet!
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
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat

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


def import_and_dims(sku):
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
    return sculpt, dims_cm


def finish(sku, parts, dims_cm):
    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")
    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 candlesticks DONE!", flush=True)


def build_G150():
    sku = "G150"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0392], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_G150_NeroAssoluto")
    mat_brass = make_brass_mat("FM_G150_BrassFeet", rgb=(0.86, 0.68, 0.24), roughness=0.18, seed=150)
    cx, cy = -0.0010, 0.0
    box_w, box_d, box_h = 0.123, 0.108, 0.0332
    feet_h = 0.0070
    parts = [
        sculpt,
        make_beveled_box("G150_Plinth", (box_w, box_d, box_h), (cx, cy, feet_h - 0.0005 + box_h * 0.5), bevel=0.0016, mat=mat_nero),
    ]
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"G150_Foot_{idx}", cx + sx * (box_w * 0.5 - 0.013), cy + sy * (box_d * 0.5 - 0.013),
            0.0, r_top=0.0056, r_bot=0.0062, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
        ))
    finish(sku, parts, dims_cm)


def build_B035():
    sku = "B035"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.1085], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_B035_NeroAssoluto")
    mat_brass = make_brass_mat("FM_B035_BrassFeet", rgb=(0.86, 0.68, 0.24), roughness=0.20, seed=35)
    cx, cy = -0.0055, -0.0006
    feet_h = 0.018
    parts = [
        sculpt,
        make_beveled_box("B035_Lower", (0.468, 0.130, 0.048), (cx, cy, feet_h - 0.001 + 0.024), bevel=0.0028, mat=mat_nero),
        make_beveled_box("B035_Upper", (0.452, 0.120, 0.048), (cx, cy, 0.064 + 0.024), bevel=0.0024, mat=mat_nero),
    ]
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"B035_Foot_{idx}", cx + sx * 0.206, cy + sy * 0.044,
            0.0, r_top=0.013, r_bot=0.015, h=feet_h + 0.001, mat=mat_brass, stepped=False,
        ))
    finish(sku, parts, dims_cm)


BUILDERS = {"G150": build_G150, "B035": build_B035}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
