#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuilds for `jewish-figures` (B080 King David & A080-1 Chassidic Dancer):
  1. B080 (King David - Bronze): Replaces soft rounded cream base with razor-crisp 2-tier beveled
     warm honey-cream veined Jerusalem marble plinth over sleek dark turntable foot + cast-brass
     English front plaque ("KING DAVID").
  2. A080-1 (Chassidic Dancer - Bronze): Replaces blurry rounded dark slab with crisp beveled
     Nero Assoluto black granite plinth.
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, make_beveled_box, make_lathe, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_veined_marble_mat = _mod_rs.make_veined_marble_mat
make_english_cartouche_plaque = _mod_rs.make_english_cartouche_plaque

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-figures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-figures")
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
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jewish-figures/{sku}.glb")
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
    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 5 jewish-figures plinth DONE!", flush=True)


def build_B080():
    sku = "B080"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Remove soft 2-tier base cleanly while preserving King David's throne, feet, and bronze book
    del_v = [v for v in bm.verts if v.co.z < 0.0522]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_cream = make_veined_marble_mat(
        "FM_B080_JerusalemCreamMarble",
        base_rgb=(0.82, 0.72, 0.59),
        vein_dark_rgb=(0.56, 0.44, 0.32),
        vein_white_rgb=(0.95, 0.91, 0.84),
        seed=80,
        white_vein_gain=0.35,
    )
    mat_foot = make_black_granite_mat("FM_B080_Turntable")

    # Sleek turntable disc (z=0..0.0115) + lower step (z=0.011..0.0335) + upper step (z=0.033..0.0528)
    parts = [
        sculpt,
        make_lathe("B080_Turntable", [(0.0, 0.0), (0.074, 0.0), (0.074, 0.0118), (0.0, 0.0118)], segments=48, center=(0.0, 0.0, 0.0), mat=mat_foot),
        make_beveled_box("B080_LowerTier", (0.202, 0.216, 0.0228), (0.0, 0.0, 0.0110 + 0.0114), bevel=0.0018, mat=mat_cream),
        make_beveled_box("B080_UpperTier", (0.183, 0.201, 0.0198), (0.0, 0.0, 0.0332 + 0.0099), bevel=0.0016, mat=mat_cream),
        make_english_cartouche_plaque(
            sku, "KING DAVID",
            width_m=0.056, height_m=0.0155,
            cx=0.0, y_front=-0.1005 - 0.0015, cz=0.0431,
        ),
    ]
    finish(sku, parts, dims_cm)


def build_A080_1():
    sku = "A080-1"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0258]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_A080_1_NeroAssoluto")
    box_w, box_d, box_h = 0.123, 0.126, 0.0264
    cx, cy = 0.0053, 0.0359
    parts = [
        sculpt,
        make_beveled_box("A080_1_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0015, mat=mat_nero),
    ]
    finish(sku, parts, dims_cm)


BUILDERS = {"B080": build_B080, "A080-1": build_A080_1}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
