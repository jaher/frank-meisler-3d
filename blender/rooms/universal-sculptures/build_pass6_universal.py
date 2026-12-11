#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Plinth Rebuilds for `universal-sculptures` (6 Weakest Remaining Pieces):
  1. B700 (Salvador Dali): Crisp 2-tier beveled emerald Verde-Alpi veined marble plinth!
  2. B300 (Marc Chagall): Crisp beveled emerald Verde-Alpi veined marble plinth!
  3. B390 (Sigmund Freud in Armchair): Crisp beveled Nero Assoluto granite plinth + English
     cast-brass plaque ("SIGMUND FREUD")!
  4. B380 (Churchill with Dogs): Crisp beveled Nero Assoluto granite plinth!
  5. P030 (Baby in Oyster) & P035 (Mermaid in Oyster): Crisp beveled Nero Assoluto granite
     plinths + floating 24K gold Frank Meisler signatures!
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


def import_cut(sku, z_cut):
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
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < z_cut], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()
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
    print(f"[{sku}] Pass 6 universal-sculptures DONE!", flush=True)


def build_B700():
    sculpt, dims_cm = import_cut("B700", 0.0395)
    mat_verde = make_veined_marble_mat(
        "FM_B700_VerdeAlpi",
        base_rgb=(0.072, 0.195, 0.142),
        vein_dark_rgb=(0.022, 0.072, 0.052),
        vein_white_rgb=(0.58, 0.68, 0.62),
        seed=700, white_vein_gain=0.36,
    )
    parts = [
        sculpt,
        make_beveled_box("B700_Lower", (0.430, 0.323, 0.022), (-0.007, 0.000, 0.011), bevel=0.0024, mat=mat_verde),
        make_beveled_box("B700_Upper", (0.412, 0.300, 0.020), (-0.004, 0.000, 0.021 + 0.010), bevel=0.0022, mat=mat_verde),
    ]
    finish("B700", parts, dims_cm)


def build_single(sku, z_cut, box_w, box_d, box_h, cx, cy, stone="nero", sig_w=0.0, sig_cx=0.0, plaque=None, bevel=0.0016, seed=300):
    sculpt, dims_cm = import_cut(sku, z_cut)
    if stone == "verde":
        mat = make_veined_marble_mat(
            f"FM_{sku}_VerdeAlpi",
            base_rgb=(0.072, 0.195, 0.142),
            vein_dark_rgb=(0.022, 0.072, 0.052),
            vein_white_rgb=(0.56, 0.66, 0.60),
            seed=seed, white_vein_gain=0.35,
        )
    else:
        mat = make_black_granite_mat(f"FM_{sku}_NeroAssoluto")
    parts = [
        sculpt,
        make_beveled_box(f"{sku}_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=bevel, mat=mat),
    ]
    if sig_w > 0.0:
        parts.append(make_crisp_gold_sig_quad(sku, width=sig_w, cx=sig_cx, cz=box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0012))
    if plaque is not None:
        lbl, pw, ph, pcx = plaque
        parts.append(make_english_cartouche_plaque(sku, lbl, pw, ph, pcx, cy - box_d * 0.5 - 0.0015, box_h * 0.50))
    finish(sku, parts, dims_cm)


SPECS = {
    "B700": build_B700,
    "B300": lambda: build_single("B300", 0.0365, 0.312, 0.312, 0.0375, 0.0688, 0.0285, stone="verde", bevel=0.0030, seed=300),
    "B390": lambda: build_single("B390", 0.0292, 0.208, 0.218, 0.0298, 0.0050, 0.0002, stone="nero", plaque=("SIGMUND FREUD", 0.068, 0.017, 0.005), bevel=0.0018),
    "B380": lambda: build_single("B380", 0.0325, 0.142, 0.152, 0.0332, 0.0000, 0.0012, stone="nero", bevel=0.0016),
    "P030": lambda: build_single("P030", 0.0180, 0.075, 0.079, 0.0186, -0.0044, -0.0003, stone="nero", sig_w=0.026, sig_cx=-0.0044, bevel=0.0011),
    "P035": lambda: build_single("P035", 0.0172, 0.073, 0.072, 0.0178, 0.0062, 0.0015, stone="nero", sig_w=0.025, sig_cx=0.0062, bevel=0.0011),
}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in SPECS.items():
        if not only or sku in only:
            fn()
