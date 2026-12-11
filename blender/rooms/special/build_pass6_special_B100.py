#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Plinth Rebuild for `special` (B100 Fiddler Bronze on Cream Marble):
  Replaces the washed-out pale-grey marble block with a crisp beveled warm cream-honey
  veined Jerusalem marble plinth + sleek dark cap matching the real product photo!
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
make_veined_marble_mat = _mod_rs.make_veined_marble_mat

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/special")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/special")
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


def build_B100():
    sku = "B100"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/special/{sku}.glb")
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
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0805], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_cream = make_veined_marble_mat(
        "FM_B100_JerusalemCream",
        base_rgb=(0.82, 0.72, 0.58),
        vein_dark_rgb=(0.54, 0.42, 0.30),
        vein_white_rgb=(0.95, 0.90, 0.82),
        seed=1001, white_vein_gain=0.35,
    )
    mat_cap = make_black_granite_mat("FM_B100_Cap")
    cx, cy = -0.062, 0.045
    parts = [
        sculpt,
        make_beveled_box("B100_MarbleBlock", (0.208, 0.244, 0.068), (cx, cy, 0.034), bevel=0.0028, mat=mat_cream),
        make_beveled_box("B100_TopCap",      (0.194, 0.228, 0.015), (cx, cy, 0.067 + 0.0075), bevel=0.0016, mat=mat_cap),
    ]
    unify_uvs(parts)
    join_objects(parts, name="FM_B100")

    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print("[B100] Pass 6 special DONE!", flush=True)


if __name__ == "__main__":
    build_B100()
