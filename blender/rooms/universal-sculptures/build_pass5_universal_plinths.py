#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuilds for `universal-sculptures` (3 Remaining Plinth Heroes):
  1. B320 (Vladimir Vysotsky): Replaces pale blurry grey slab + garbled strip with crisp beveled
     emerald Verde-Alpi veined marble plinth + English cast-brass plaque ("VLADIMIR VYSOTSKY").
  2. A070 (The Concerto - Bronze Cellist): Replaces blurry grey-top slab + smeared signature with
     crisp beveled Nero Assoluto granite plinth + floating 24K gold signature (preserving the
     sculpted draped brass sheet music along the front bevel!).
  3. A060 (The Concerto - Silver/Gold Cellist): Replaces blurry grey-top slab + smeared signature
     with crisp beveled Nero Assoluto granite plinth on dark turntable base + floating 24K gold
     signature (preserving the sculpted draped brass sheet music!).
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

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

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


def import_and_dims(sku):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/universal-sculptures/{sku}.glb")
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
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 5 universal-sculptures plinth DONE!", flush=True)


def build_B320():
    sku = "B320"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Remove blurry old stone slab while keeping boots, silver scroll, and gold chain cleanly intact
    del_v = [v for v in bm.verts if v.co.z < 0.0415]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_verde = make_veined_marble_mat(
        "FM_B320_VerdeAlpi",
        base_rgb=(0.072, 0.195, 0.142),
        vein_dark_rgb=(0.022, 0.072, 0.052),
        vein_white_rgb=(0.56, 0.66, 0.60),
        seed=320,
        white_vein_gain=0.34,
    )
    box_w, box_d, box_h = 0.334, 0.316, 0.0422
    cx, cy = 0.066, 0.030
    parts = [
        sculpt,
        make_beveled_box("B320_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0030, mat=mat_verde),
        make_english_cartouche_plaque(
            sku, "VLADIMIR VYSOTSKY",
            width_m=0.175, height_m=0.022,
            cx=cx, y_front=cy - box_d * 0.5 - 0.0020, cz=box_h * 0.50,
        ),
    ]
    finish(sku, parts, dims_cm)


def build_A070():
    sku = "A070"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Remove blurry black slab while preserving sculpted draped gold sheet music at front (trimming dark lower stone lip)
    del_v = [
        v for v in bm.verts
        if v.co.z < 0.0332 and not (v.co.y < -0.0645 and v.co.x > 0.006 and v.co.z > 0.0095)
    ]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_A070_NeroAssoluto")
    box_w, box_d, box_h = 0.135, 0.141, 0.0338
    cx, cy = -0.0030, 0.0075
    parts = [
        sculpt,
        make_beveled_box("A070_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0016, mat=mat_nero),
        make_crisp_gold_sig_quad(sku, width=0.034, cx=-0.040, cz=box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0014),
    ]
    finish(sku, parts, dims_cm)


def build_A060():
    sku = "A060"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Remove blurry black slab while preserving sculpted draped gold sheet music at front (y < -0.061, x > -0.004)
    del_v = [
        v for v in bm.verts
        if v.co.z < 0.0392 and not (v.co.y < -0.0610 and v.co.x > -0.004 and v.co.z > 0.006)
    ]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_A060_NeroAssoluto")
    box_w, box_d, box_h = 0.127, 0.136, 0.0342
    cx, cy = -0.0063, 0.0070
    z_slab0 = 0.0056
    parts = [
        sculpt,
        make_lathe("A060_Turntable", [(0.0, 0.0), (0.048, 0.0), (0.048, 0.0062), (0.0, 0.0062)], segments=48, center=(cx, cy, 0.0), mat=mat_nero),
        make_beveled_box("A060_Plinth", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=0.0016, mat=mat_nero),
        make_crisp_gold_sig_quad(sku, width=0.032, cx=-0.040, cz=z_slab0 + box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0014),
    ]
    finish(sku, parts, dims_cm)


BUILDERS = {"B320": build_B320, "A070": build_A070, "A060": build_A060}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
