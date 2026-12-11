#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Plinth Rebuilds for `professions` (6 Weakest Remaining Pieces):
  1. A430 (Hockey Player): 2-tier beveled veined white Carrara marble plinth!
  2. A410 (Soccer Players) & A420 (Chess Players): Crisp beveled emerald Verde-Alpi marble plinths!
  3. A050 (Superwoman), A200 (Dentist), A300 (Lawyer/Judge): Crisp beveled Nero Assoluto granite
     plinths + floating 24K gold signatures (A050/A300) and English cast-brass plaque (A200)!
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


def import_cut(sku, z_cut):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/professions/{sku}.glb")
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
    print(f"[{sku}] Pass 6 professions DONE!", flush=True)


def build_A430():
    sculpt, dims_cm = import_cut("A430", 0.0455)
    mat_carrara = make_veined_marble_mat(
        "FM_A430_CarraraMarble",
        base_rgb=(0.91, 0.91, 0.90),
        vein_dark_rgb=(0.68, 0.70, 0.73),
        vein_white_rgb=(0.97, 0.97, 0.97),
        seed=430, white_vein_gain=0.25,
    )
    parts = [
        sculpt,
        make_beveled_box("A430_Lower", (0.152, 0.161, 0.027), (0.009, 0.001, 0.0135), bevel=0.0018, mat=mat_carrara),
        make_beveled_box("A430_Upper", (0.128, 0.128, 0.020), (0.005, 0.0025, 0.0265 + 0.010), bevel=0.0016, mat=mat_carrara),
    ]
    finish("A430", parts, dims_cm)


def build_single(sku, z_cut, box_w, box_d, box_h, cx, cy, stone="nero", sig_w=0.0, sig_cx=0.0, plaque=None, seed=100):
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
        make_beveled_box(f"{sku}_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0016, mat=mat),
    ]
    if sig_w > 0.0:
        parts.append(make_crisp_gold_sig_quad(sku, width=sig_w, cx=sig_cx, cz=box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0014))
    if plaque is not None:
        lbl, pw, ph, pcx = plaque
        parts.append(make_english_cartouche_plaque(sku, lbl, pw, ph, pcx, cy - box_d * 0.5 - 0.0014, box_h * 0.50))
    finish(sku, parts, dims_cm)


SPECS = {
    "A430": build_A430,
    "A410": lambda: build_single("A410", 0.0325, 0.180, 0.126, 0.0332, 0.0055, 0.0078, stone="verde", seed=410),
    "A420": lambda: build_single("A420", 0.0315, 0.161, 0.162, 0.0322, 0.0006, 0.0088, stone="verde", sig_w=0.036, sig_cx=0.0006, seed=420),
    "A050": lambda: build_single("A050", 0.0285, 0.130, 0.084, 0.0292, -0.0085, 0.0235, stone="nero", sig_w=0.030, sig_cx=-0.0085),
    "A200": lambda: build_single("A200", 0.0365, 0.187, 0.168, 0.0372, 0.0000, 0.0002, stone="nero", plaque=("FRANK MEISLER", 0.068, 0.017, 0.0)),
    "A300": lambda: build_single("A300", 0.0445, 0.200, 0.170, 0.0452, 0.0226, 0.0005, stone="nero", sig_w=0.038, sig_cx=0.0226),
}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in SPECS.items():
        if not only or sku in only:
            fn()
