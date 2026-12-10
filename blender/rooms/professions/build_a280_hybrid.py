#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuild for `professions/A280` (Skier on White Carrara Marble):
  - Preserves the crisp sculpted silver & gold Skier, skis, ski poles, goggles & backpack
    cleanly above z >= 0.0254 (retaining the cleaner upright silhouette over distorted AI seeds).
  - Replaces the mirror-metallic glossy chrome slab with diagonal crease (z < 0.0254) with a
    razor-crisp CAD beveled veined white Carrara marble plinth (true dielectric stone!) and
    crisp floating 24K gold 'Frank Meisler' front signature!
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

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/professions")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/professions")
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


def build_a280():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/professions/A280.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove mirror-metallic creased chrome plinth cleanly (z < 0.0254), keeping Skier & skis 100% intact!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0254]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Authentic veined Italian White Carrara Marble (true dielectric stone, soft blue-grey mineral veins!)
    mat_carrara = make_veined_marble_mat(
        "FM_A280_CarraraMarble",
        base_rgb=(0.91, 0.90, 0.88),
        vein_dark_rgb=(0.70, 0.71, 0.73),
        vein_white_rgb=(0.97, 0.96, 0.95),
        seed=280,
        white_vein_gain=0.22,
    )
    parts = [sculpt]
    cx, cy = -0.0088, -0.0012
    # Crisp beveled Carrara marble rectangular slab matching A280-enhanced_photo.png!
    parts.append(make_beveled_box(
        "A280_CarraraPlinth", (0.116, 0.182, 0.0260), (cx, cy, 0.0130), bevel=0.0016, mat=mat_carrara
    ))
    # Crisp floating 24K gold Frank Meisler cursive signature on front marble edge (y = -0.0922)!
    parts.append(make_crisp_gold_sig_quad("A280", width=0.034, cx=cx, cz=0.0128, y_front=-0.0934))

    unify_uvs(parts)
    join_objects(parts, name="FM_A280")

    render_verification_views(
        "A280", os.path.join(NB3_DIR, "A280-enhanced_photo.png"),
        os.path.join(OUT_CMP, "A280_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=36.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "A280.glb"),
        {"height": 24.0, "width": 13.0, "length": 20.0},
        preserve_aspect=True,
    )
    print("[A280] Skier Carrara marble plinth + gold signature hybrid DONE!", flush=True)


if __name__ == "__main__":
    build_a280()
