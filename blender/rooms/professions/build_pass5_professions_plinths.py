#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuilds for `professions` (5 Remaining Plinth Heroes):
  1. A255 (Fisherman): Crisp beveled emerald Verde-Alpi veined marble plinth + floating
     24K gold Frank Meisler signature (preserving boots, silver flask & gold fish).
  2. A250 (Tennis Player): Crisp beveled Nero Assoluto granite plinth + cast-brass English
     front plaque ("GAME, SET & MATCH" / "FRANK MEISLER").
  3. A380 (The Lucky Fisherman with Dog): Crisp beveled emerald Verde-Alpi veined marble
     plinth + front-left floating 24K gold signature (preserving sculpted silver stream plate).
  4. A400 (Basketball Players): Crisp beveled emerald Verde-Alpi veined marble plinth +
     front-left floating 24K gold signature.
  5. A260 (Le Chef): Crisp beveled deep dark-emerald Nero-Verde marble plinth + cast-brass
     English front plaque ("LE CHEF" / "FRANK MEISLER").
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


def rebuild_professions_sku(
    sku, z_cut, box_w, box_d, box_h, cx, cy, stone="verde",
    sig_w=0.0, sig_cx=0.0, plaque=None, bevel=0.0016, seed=255
):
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
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    if stone == "verde":
        mat_stone = make_veined_marble_mat(
            f"FM_{sku}_VerdeAlpi",
            base_rgb=(0.075, 0.20, 0.145),
            vein_dark_rgb=(0.025, 0.075, 0.055),
            vein_white_rgb=(0.56, 0.66, 0.60),
            seed=seed,
            white_vein_gain=0.34,
        )
    elif stone == "dark_verde":
        mat_stone = make_veined_marble_mat(
            f"FM_{sku}_NeroVerde",
            base_rgb=(0.045, 0.085, 0.070),
            vein_dark_rgb=(0.015, 0.030, 0.025),
            vein_white_rgb=(0.30, 0.38, 0.34),
            seed=seed,
            white_vein_gain=0.26,
        )
    else:
        mat_stone = make_black_granite_mat(f"FM_{sku}_NeroAssoluto")

    parts = [sculpt]
    parts.append(make_beveled_box(
        f"{sku}_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=bevel, mat=mat_stone
    ))

    y_front = cy - box_d * 0.5 - 0.0012
    if sig_w > 0.0:
        parts.append(make_crisp_gold_sig_quad(sku, width=sig_w, cx=sig_cx, cz=box_h * 0.50, y_front=y_front))

    if plaque is not None:
        label, pw, ph, pcx = plaque
        parts.append(make_english_cartouche_plaque(
            sku, label,
            width_m=pw, height_m=ph,
            cx=pcx, y_front=cy - box_d * 0.5 - 0.0014, cz=box_h * 0.50,
        ))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 5 professions plinth DONE!", flush=True)


SPECS = [
    ("A255", dict(z_cut=0.0288, box_w=0.122, box_d=0.126, box_h=0.0294, cx=-0.0188, cy=0.0005, stone="verde",      sig_w=0.036, sig_cx=-0.0188, plaque=None, bevel=0.0016, seed=255)),
    ("A250", dict(z_cut=0.0222, box_w=0.088, box_d=0.096, box_h=0.0228, cx=+0.0213, cy=0.0022, stone="nero",       sig_w=0.0,   sig_cx=0.0,     plaque=("GAME SET MATCH", 0.046, 0.0155, +0.0213), bevel=0.0014, seed=250)),
    ("A380", dict(z_cut=0.0235, box_w=0.126, box_d=0.101, box_h=0.0242, cx=+0.0080, cy=0.0001, stone="verde",      sig_w=0.032, sig_cx=-0.022,  plaque=None, bevel=0.0016, seed=380)),
    ("A400", dict(z_cut=0.0365, box_w=0.163, box_d=0.167, box_h=0.0372, cx=+0.0011, cy=-0.0074,stone="verde",      sig_w=0.038, sig_cx=-0.042,  plaque=None, bevel=0.0020, seed=400)),
    ("A260", dict(z_cut=0.0282, box_w=0.117, box_d=0.102, box_h=0.0288, cx=+0.0034, cy=+0.0155,stone="dark_verde", sig_w=0.0,   sig_cx=0.0,     plaque=("LE CHEF", 0.038, 0.0150, +0.0034), bevel=0.0015, seed=260)),
]


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, kw in SPECS:
        if not only or sku in only:
            rebuild_professions_sku(sku, **kw)
