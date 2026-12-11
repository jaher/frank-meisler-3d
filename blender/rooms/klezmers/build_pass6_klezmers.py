#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Upgrades for `klezmers` (6 Weakest Remaining Pieces):
  1. S09A-1 (Klezmer Clarinetist): Fixes backwards ~130-deg orientation -> faces front cleanly +
     crisp beveled Nero Assoluto granite plinth over turntable disc + floating 24K gold signature!
  2. B280-1 (Acrobat Trumpeter Bronze): Replaces blurry grey-edged green marble 2-tier base with
     crisp 2-tier beveled emerald Verde-Alpi veined marble plinth!
  3. B280   (Acrobat Duo): Replaces blurry grey-edged green marble 2-tier base with crisp 2-tier
     beveled emerald Verde-Alpi veined marble plinth!
  4. S11A   (Trombone Player) & S12A (Violinist): Replaces blurry pale-grey round bases with
     sleek beveled circular Nero Assoluto granite plinths matching the real product photos!
  5. S15A   (Klezmer Drummer): Replaces pale chalky grey slab + smeared signature with crisp
     beveled Nero Assoluto granite plinth over turntable disc + floating 24K gold signature!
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

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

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


def import_and_dims(sku, rot_z_deg=0.0):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/klezmers/{sku}.glb")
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
    print(f"[{sku}] Pass 6 klezmers DONE!", flush=True)


def build_S09A_1():
    # Rotate +118 deg around Z via bmesh so Clarinetist's face & golden vest point cleanly forward-left matching real photo!
    sculpt, dims_cm = import_and_dims("S09A-1", rot_z_deg=118.0)
    cut_below(sculpt, 0.0328)
    xs = [v.co.x for v in sculpt.data.vertices if v.co.z < 0.048]
    ys = [v.co.y for v in sculpt.data.vertices if v.co.z < 0.048]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    mat_nero = make_black_granite_mat("FM_S09A_1_NeroAssoluto")
    box_w, box_d, box_h = 0.075, 0.080, 0.0255
    z_slab0 = 0.0078
    parts = [
        sculpt,
        make_lathe("S09A_1_Turntable", [(0.0, 0.0), (0.028, 0.0), (0.028, 0.0082), (0.0, 0.0082)], segments=48, center=(cx, cy, 0.0), mat=mat_nero),
        make_beveled_box("S09A_1_Plinth", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=0.0013, mat=mat_nero),
        make_crisp_gold_sig_quad("S09A-1", width=0.026, cx=cx, cz=z_slab0 + box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0012),
    ]
    finish("S09A-1", parts, dims_cm)


def build_B280_1():
    sculpt, dims_cm = import_and_dims("B280-1")
    cut_below(sculpt, 0.1080)
    mat_verde = make_veined_marble_mat(
        "FM_B280_1_VerdeAlpi",
        base_rgb=(0.070, 0.195, 0.140),
        vein_dark_rgb=(0.022, 0.072, 0.052),
        vein_white_rgb=(0.56, 0.66, 0.60),
        seed=281, white_vein_gain=0.36,
    )
    parts = [
        sculpt,
        make_beveled_box("B280_1_LowerTier", (0.394, 0.360, 0.042), (0.028, 0.049, 0.021), bevel=0.0036, mat=mat_verde),
        make_beveled_box("B280_1_UpperTier", (0.320, 0.276, 0.068), (0.030, 0.046, 0.041 + 0.034), bevel=0.0030, mat=mat_verde),
    ]
    finish("B280-1", parts, dims_cm)


def build_B280():
    sculpt, dims_cm = import_and_dims("B280")
    cut_below(sculpt, 0.0755)
    mat_verde = make_veined_marble_mat(
        "FM_B280_VerdeAlpi",
        base_rgb=(0.070, 0.195, 0.140),
        vein_dark_rgb=(0.022, 0.072, 0.052),
        vein_white_rgb=(0.56, 0.66, 0.60),
        seed=280, white_vein_gain=0.36,
    )
    parts = [
        sculpt,
        make_beveled_box("B280_LowerTier", (0.234, 0.228, 0.033), (0.020, 0.025, 0.0165), bevel=0.0024, mat=mat_verde),
        make_beveled_box("B280_UpperTier", (0.190, 0.162, 0.045), (0.020, 0.028, 0.032 + 0.0225), bevel=0.0020, mat=mat_verde),
    ]
    finish("B280", parts, dims_cm)


def build_round_klezmer(sku, z_cut, r_plinth, h_plinth, cx, cy):
    sculpt, dims_cm = import_and_dims(sku)
    cut_below(sculpt, z_cut)
    mat_nero = make_black_granite_mat(f"FM_{sku}_NeroAssoluto")
    b = 0.0016
    # Sleek beveled circular Nero Assoluto granite disc over thin recessed turntable pad
    prof = [
        (0.0, 0.0), (r_plinth * 0.80, 0.0), (r_plinth * 0.80, 0.0042),
        (r_plinth - b, 0.0042), (r_plinth, 0.0042 + b),
        (r_plinth, h_plinth - b), (r_plinth - b, h_plinth), (0.0, h_plinth),
    ]
    parts = [
        sculpt,
        make_lathe(f"{sku}_RoundPlinth", prof, segments=64, center=(cx, cy, 0.0), mat=mat_nero),
    ]
    finish(sku, parts, dims_cm)


def build_S15A():
    sculpt, dims_cm = import_and_dims("S15A")
    cut_below(sculpt, 0.0322)
    mat_nero = make_black_granite_mat("FM_S15A_NeroAssoluto")
    cx, cy = 0.0020, 0.0005
    box_w, box_d, box_h = 0.111, 0.134, 0.0268
    z_slab0 = 0.0060
    parts = [
        sculpt,
        make_lathe("S15A_Turntable", [(0.0, 0.0), (0.042, 0.0), (0.042, 0.0064), (0.0, 0.0064)], segments=48, center=(cx, cy, 0.0), mat=mat_nero),
        make_beveled_box("S15A_Plinth", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=0.0015, mat=mat_nero),
        make_crisp_gold_sig_quad("S15A", width=0.032, cx=cx, cz=z_slab0 + box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0013),
    ]
    finish("S15A", parts, dims_cm)


BUILDERS = {
    "S09A-1": build_S09A_1,
    "B280-1": build_B280_1,
    "B280": build_B280,
    "S11A": lambda: build_round_klezmer("S11A", 0.0258, 0.0505, 0.0264, 0.0062, 0.0000),
    "S12A": lambda: build_round_klezmer("S12A", 0.0258, 0.0472, 0.0264, 0.0024, 0.0001),
    "S15A": build_S15A,
}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
