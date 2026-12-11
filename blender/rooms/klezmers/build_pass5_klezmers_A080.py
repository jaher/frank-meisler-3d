#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuild for `klezmers` (A080 Chassidic Dancer - Silver/Gold):
  Replaces the blurry rounded dark slab & smeared gold blob with a razor-crisp beveled
  Nero Assoluto black granite plinth + cast-brass English front plaque ("CHASSIDIC DANCER").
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

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_english_cartouche_plaque = _mod_rs.make_english_cartouche_plaque

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/klezmers")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/klezmers")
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


def build_A080():
    sku = "A080"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/klezmers/{sku}.glb")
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
    del_v = [v for v in bm.verts if v.co.z < 0.0392]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_A080_NeroAssoluto")
    box_w, box_d, box_h = 0.127, 0.126, 0.0398
    cx, cy = -0.0191, 0.0385

    parts = [
        sculpt,
        make_beveled_box("A080_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0016, mat=mat_nero),
        make_english_cartouche_plaque(
            sku, "CHASSIDIC DANCER",
            width_m=0.058, height_m=0.0175,
            cx=cx - 0.012, y_front=cy - box_d * 0.5 - 0.0015, cz=box_h * 0.50,
        ),
    ]
    unify_uvs(parts)
    join_objects(parts, name="FM_A080")

    ref_fp = "/workspace/meisler-nanobanana/all/A080-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print("[A080] Pass 5 klezmers plinth DONE!", flush=True)


if __name__ == "__main__":
    build_A080()
