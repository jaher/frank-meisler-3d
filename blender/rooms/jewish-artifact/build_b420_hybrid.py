#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuild for `jewish-artifact/B420` (Burning Bush):
  - Preserves the intricate dark-patinated bronze Burning Bush & twin golden doves (z >= 0.0452).
  - Replaces the pale blurry slab, stubby white feet & unreadable smeared gold blob (z < 0.0452)
    with a razor-crisp CAD beveled warm honey-veined Jerusalem marble rectangular plinth lifted
    on 4 turned 24K brass bun feet + crisp floating 24K gold 'Frank Meisler' front signature!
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

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-artifact")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-artifact")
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


def build_b420():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-artifact/B420.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove pale blurry slab & stubby white feet cleanly (z < 0.0458), preserving the Burning Bush & bronze trunk!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0458]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_marble = make_veined_marble_mat(
        "FM_B420_JerusalemMarble",
        base_rgb=(0.87, 0.73, 0.57),
        vein_dark_rgb=(0.68, 0.50, 0.34),
        vein_white_rgb=(0.96, 0.90, 0.81),
        seed=420,
        white_vein_gain=0.40,
    )
    mat_brass = make_brass_mat("FM_B420_BrassFeet", rgb=(0.82, 0.65, 0.26), roughness=0.22, seed=420)

    parts = [sculpt]
    cx, cy = -0.0200, -0.0005
    w_p, d_p = 0.146, 0.078
    # Crisp beveled honey-veined Jerusalem marble rectangular plinth sitting on 4 turned 24K brass bun feet!
    parts.append(make_beveled_box("B420_MarblePlinth", (w_p, d_p, 0.0365), (cx, cy, 0.0095 + 0.01825), bevel=0.0020, mat=mat_marble))
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"B420_Foot_{idx}", cx + sx * (w_p * 0.5 - 0.016), cy + sy * (d_p * 0.5 - 0.014),
            0.000, r_top=0.0068, r_bot=0.0076, h=0.0102, mat=mat_brass, stepped=False,
        ))
    # Crisp floating 24K gold Frank Meisler cursive signature centered on the front marble face!
    parts.append(make_crisp_gold_sig_quad("B420", width=0.036, cx=cx, cz=0.0275, y_front=cy - d_p * 0.5 - 0.0012))

    unify_uvs(parts)
    join_objects(parts, name="FM_B420")

    render_verification_views(
        "B420", os.path.join(NB3_DIR, "B420-enhanced_photo.png"),
        os.path.join(OUT_CMP, "B420_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "B420.glb"),
        {"height": 21.0, "width": 20.8, "length": 10.0},
        preserve_aspect=True,
    )
    print("[B420] Burning Bush Jerusalem marble plinth + 4 brass feet + gold sig DONE!", flush=True)


if __name__ == "__main__":
    build_b420()
