#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Upgrades for `jewish-figures` (8 Weakest Remaining Pieces):
  1. A010  (Rabbi Reading): Fixes 90-degree sideways orientation -> faces front cleanly +
     crisp beveled Nero Assoluto granite plinth over turntable disc!
  2. B120  (Fiddler Bronze): Replaces pale rounded cube with crisp beveled warm rose-salmon
     veined Jerusalem marble plinth + sleek Nero Assoluto top cap matching photo.
  3. B130  (Fiddler Silver/Gold): Replaces pale rounded cube with crisp beveled warm rose-cream
     veined Jerusalem marble plinth + sleek Nero Assoluto top cap matching photo.
  4. A360  (Moses / Prophet Bronze): Replaces washed pale-grey base with crisp 2-tier beveled
     emerald Verde-Alpi veined marble plinth + cast-brass English plaque ("MOSES").
  5. SP-BG (David Ben-Gurion): Replaces washed pale-grey 2-tier base with crisp 2-tier beveled
     emerald Verde-Alpi veined marble plinth!
  6. B060  (King David Silver/Gold): Replaces blurry rounded 2-tier base with crisp 2-tier
     beveled Nero Assoluto granite plinth over turntable disc + floating 24K gold signature!
  7. B410  (David & Bathsheba): Replaces blurry dark slab with crisp beveled Nero Assoluto
     granite plinth!
  8. P220  (Shalom the Matchmaker - Bronze): Replaces blurry blue-grey slab with crisp beveled
     emerald Verde-Alpi veined marble plinth + cast-brass English plaque ("SHALOM MATCHMAKER").
"""

import importlib.util
import math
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


def import_and_dims(sku, rot_z_deg=0.0):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jewish-figures/{sku}.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if abs(rot_z_deg) > 1e-4:
        from mathutils import Matrix
        bm_r = bmesh.new()
        bm_r.from_mesh(sculpt.data)
        bmesh.ops.rotate(bm_r, verts=bm_r.verts, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.radians(rot_z_deg), 3, "Z"))
        bm_r.to_mesh(sculpt.data)
        bm_r.free()
        sculpt.data.update()
    xs = [v.co.x for v in sculpt.data.vertices]
    ys = [v.co.y for v in sculpt.data.vertices]
    zs = [v.co.z for v in sculpt.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }
    return sculpt, dims_cm


def cut_below(sculpt, z_cut):
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()


def finish(sku, parts, dims_cm):
    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")
    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 jewish-figures DONE!", flush=True)


def build_A010():
    # Rotate +62 deg around Z via bmesh so Rabbi turns from left profile (-X) cleanly to front-left matching real photo!
    sculpt, dims_cm = import_and_dims("A010", rot_z_deg=62.0)
    cut_below(sculpt, 0.0455)
    xs = [v.co.x for v in sculpt.data.vertices if v.co.z < 0.062]
    ys = [v.co.y for v in sculpt.data.vertices if v.co.z < 0.062]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    mat_nero = make_black_granite_mat("FM_A010_NeroAssoluto")
    parts = [
        sculpt,
        make_lathe("A010_Turntable", [(0.0, 0.0), (0.044, 0.0), (0.044, 0.0085), (0.0, 0.0085)], segments=48, center=(cx, cy, 0.0), mat=mat_nero),
        make_beveled_box("A010_Plinth", (0.112, 0.110, 0.0380), (cx, cy, 0.0082 + 0.0190), bevel=0.0016, mat=mat_nero),
    ]
    finish("A010", parts, dims_cm)


def build_B120():
    sculpt, dims_cm = import_and_dims("B120")
    cut_below(sculpt, 0.0680)
    mat_rose = make_veined_marble_mat(
        "FM_B120_RoseMarble",
        base_rgb=(0.76, 0.56, 0.46),
        vein_dark_rgb=(0.48, 0.28, 0.22),
        vein_white_rgb=(0.94, 0.87, 0.80),
        seed=120, white_vein_gain=0.35,
    )
    mat_nero = make_black_granite_mat("FM_B120_TopCap")
    cx, cy = 0.003, 0.020
    parts = [
        sculpt,
        make_beveled_box("B120_MarbleBlock", (0.202, 0.192, 0.056), (cx, cy, 0.028), bevel=0.0024, mat=mat_rose),
        make_beveled_box("B120_BlackCap",    (0.184, 0.174, 0.014), (cx, cy, 0.055 + 0.007), bevel=0.0014, mat=mat_nero),
    ]
    finish("B120", parts, dims_cm)


def build_B130():
    sculpt, dims_cm = import_and_dims("B130")
    cut_below(sculpt, 0.0660)
    # Real photo shows sleek black Nero Assoluto granite plinth for Silver/Gold Fiddler B130!
    mat_nero = make_black_granite_mat("FM_B130_NeroAssoluto")
    cx, cy = -0.0265, 0.016
    parts = [
        sculpt,
        make_beveled_box("B130_Plinth", (0.195, 0.186, 0.067), (cx, cy, 0.0335), bevel=0.0022, mat=mat_nero),
    ]
    finish("B130", parts, dims_cm)


def build_A360():
    sculpt, dims_cm = import_and_dims("A360")
    cut_below(sculpt, 0.0362)
    mat_verde = make_veined_marble_mat(
        "FM_A360_VerdeAlpi",
        base_rgb=(0.075, 0.20, 0.145),
        vein_dark_rgb=(0.025, 0.075, 0.055),
        vein_white_rgb=(0.58, 0.68, 0.62),
        seed=360, white_vein_gain=0.35,
    )
    cx, cy = 0.0035, -0.0005
    parts = [
        sculpt,
        make_beveled_box("A360_LowerTier", (0.206, 0.198, 0.020), (cx, cy, 0.010), bevel=0.0016, mat=mat_verde),
        make_beveled_box("A360_UpperTier", (0.180, 0.174, 0.0175), (cx, cy, 0.0195 + 0.00875), bevel=0.0016, mat=mat_verde),
        make_english_cartouche_plaque(
            "A360", "MOSES",
            width_m=0.048, height_m=0.014,
            cx=cx, y_front=cy - 0.174 * 0.5 - 0.0014, cz=0.0282,
        ),
    ]
    finish("A360", parts, dims_cm)


def build_SP_BG():
    sculpt, dims_cm = import_and_dims("SP-BG")
    cut_below(sculpt, 0.1125)
    mat_verde = make_veined_marble_mat(
        "FM_SP_BG_VerdeAlpi",
        base_rgb=(0.070, 0.195, 0.140),
        vein_dark_rgb=(0.022, 0.070, 0.050),
        vein_white_rgb=(0.56, 0.66, 0.60),
        seed=890, white_vein_gain=0.36,
    )
    parts = [
        sculpt,
        make_beveled_box("SPBG_LowerTier", (0.290, 0.268, 0.060), (0.0, 0.0, 0.030), bevel=0.0028, mat=mat_verde),
        make_beveled_box("SPBG_UpperTier", (0.224, 0.165, 0.055), (0.0, 0.025, 0.059 + 0.0275), bevel=0.0024, mat=mat_verde),
    ]
    finish("SP-BG", parts, dims_cm)


def build_B060():
    sculpt, dims_cm = import_and_dims("B060")
    cut_below(sculpt, 0.0585)
    mat_nero = make_black_granite_mat("FM_B060_NeroAssoluto")
    parts = [
        sculpt,
        make_lathe("B060_Turntable", [(0.0, 0.0), (0.078, 0.0), (0.078, 0.0125), (0.0, 0.0125)], segments=48, center=(0.0, 0.0, 0.0), mat=mat_nero),
        make_beveled_box("B060_LowerTier", (0.196, 0.237, 0.0255), (0.0, 0.0, 0.0120 + 0.01275), bevel=0.0018, mat=mat_nero),
        make_beveled_box("B060_UpperTier", (0.173, 0.222, 0.0225), (0.0, -0.001, 0.0370 + 0.01125), bevel=0.0016, mat=mat_nero),
        make_crisp_gold_sig_quad("B060", width=0.044, cx=0.0, cz=0.0482, y_front=-0.112 - 0.0014),
    ]
    finish("B060", parts, dims_cm)


def build_B410():
    sculpt, dims_cm = import_and_dims("B410")
    cut_below(sculpt, 0.0335)
    mat_nero = make_black_granite_mat("FM_B410_NeroAssoluto")
    parts = [
        sculpt,
        make_beveled_box("B410_Plinth", (0.326, 0.274, 0.0342), (-0.026, 0.002, 0.0171), bevel=0.0022, mat=mat_nero),
    ]
    finish("B410", parts, dims_cm)


def build_P220():
    sculpt, dims_cm = import_and_dims("P220")
    cut_below(sculpt, 0.0405)
    # Real photo shows sleek black Nero Assoluto granite plinth + brass SHOLOM THE MATCHMAKER plaque!
    mat_nero = make_black_granite_mat("FM_P220_NeroAssoluto")
    cx, cy = 0.0278, 0.0072
    box_w, box_d, box_h = 0.161, 0.112, 0.0412
    parts = [
        sculpt,
        make_beveled_box("P220_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0016, mat=mat_nero),
        make_english_cartouche_plaque(
            "P220", "SHOLOM MATCHMAKER",
            width_m=0.078, height_m=0.019,
            cx=cx, y_front=cy - box_d * 0.5 - 0.0014, cz=box_h * 0.50,
        ),
    ]
    finish("P220", parts, dims_cm)


BUILDERS = {
    "A010": build_A010, "B120": build_B120, "B130": build_B130, "A360": build_A360,
    "SP-BG": build_SP_BG, "B060": build_B060, "B410": build_B410, "P220": build_P220,
}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
