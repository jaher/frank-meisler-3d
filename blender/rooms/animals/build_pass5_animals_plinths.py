#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Plinth Rebuilds for `animals` (8 Remaining Plinth & Signature Heroes):
  1. P050  (Gold Lion on Black Granite): Replaces blurry rounded grey base + smeared signature
     with crisp beveled Nero Assoluto granite plinth + floating 24K gold signature.
  2. P050A (Oxidized Silver Lion on Black Granite): Eliminates white sawtooth bottom edge &
     blurry grey slab with crisp Nero Assoluto granite plinth + floating 24K gold signature.
  3. P060A (Silver Dog & Ball on Black Granite): Replaces blurry rounded slab + smeared signature
     with crisp Nero Assoluto granite plinth + floating 24K gold signature.
  4. D301  (Twin Jumping Dolphins): Replaces washed-out pale grey slab with rich dark-veined
     chocolate-brown marble plinth lifted on 4 tiny turned 24K brass feet!
  5. D530  (Winged Dragon on Black Granite): Replaces soft grey-edged slab with crisp beveled
     Nero Assoluto granite plinth!
  6. P190  (Owl on Branch & Black Granite): Replaces blurry grey-top slab + smeared signature
     with crisp beveled Nero Assoluto granite plinth + floating 24K gold signature!
  7. D302  (Charging Bull on Black Granite): Replaces blurry slab + missing feet with crisp
     beveled Nero Assoluto granite plinth + 4 tiny turned 24K brass feet + gold signature!
  8. D435  (Snowboarding Bear on White Marble): Replaces pale grey blurry slab with crisp
     beveled veined white Carrara marble plinth + floating 24K gold signature!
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
get_ref = _mod_an.get_ref

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/animals")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals")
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


def rebuild_plinth_sku(sku, z_cut, box_w, box_d, box_h, cx, cy, stone="nero", feet_h=0.0, sig_w=0.0, sig_cx=0.0, dims_cm=None, bevel=0.0014):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/animals/{sku}.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    if stone == "nero":
        mat_stone = make_black_granite_mat(f"FM_{sku}_NeroAssoluto")
    elif stone == "carrara":
        mat_stone = make_veined_marble_mat(
            f"FM_{sku}_CarraraMarble",
            base_rgb=(0.91, 0.90, 0.88),
            vein_dark_rgb=(0.70, 0.71, 0.73),
            vein_white_rgb=(0.97, 0.96, 0.95),
            seed=435,
            white_vein_gain=0.22,
        )
    elif stone == "brown":
        mat_stone = make_veined_marble_mat(
            f"FM_{sku}_EmperadorMarble",
            base_rgb=(0.24, 0.17, 0.13),
            vein_dark_rgb=(0.09, 0.06, 0.045),
            vein_white_rgb=(0.56, 0.48, 0.40),
            seed=301,
            white_vein_gain=0.28,
        )

    parts = [sculpt]
    z_slab0 = max(0.0, feet_h - 0.0005)
    parts.append(make_beveled_box(
        f"{sku}_Plinth", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=bevel, mat=mat_stone
    ))

    if feet_h > 0.0:
        mat_brass = make_brass_mat(f"FM_{sku}_BrassFeet", rgb=(0.86, 0.68, 0.24), roughness=0.18, seed=501)
        r_f = max(0.0065, feet_h * 0.96)
        ins_x = max(0.012, box_w * 0.065)
        ins_y = max(0.012, box_d * 0.11)
        for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
            parts.append(make_turned_foot(
                f"{sku}_Foot_{idx}", cx + sx * (box_w * 0.5 - ins_x), cy + sy * (box_d * 0.5 - ins_y),
                0.000, r_top=r_f * 0.90, r_bot=r_f, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
            ))

    if sig_w > 0.0:
        y_front = cy - box_d * 0.5 - 0.0012
        cz_sig = z_slab0 + box_h * 0.50
        sig_obj = make_crisp_gold_sig_quad(sku, width=sig_w, cx=sig_cx, cz=cz_sig, y_front=y_front)
        if stone == "carrara":
            # Bake rich dark-bronze antique 24K contrast directly into the image texture so glTF exports natively cleanly
            import numpy as np
            from PIL import Image
            mat_s = sig_obj.data.materials[0]
            nt_s = mat_s.node_tree
            bsdf_s = next(n for n in nt_s.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf_s.inputs["Metallic"].default_value = 0.72
            bsdf_s.inputs["Roughness"].default_value = 0.28
            tex_n = next(n for n in nt_s.nodes if n.type == "TEX_IMAGE")
            src_fp = bpy.path.abspath(tex_n.image.filepath)
            im = Image.open(src_fp).convert("RGBA")
            arr = np.array(im, dtype=np.float32)
            # Deepen bright gold slightly into rich warm cast-gold contrast on white marble
            arr[..., 0] = np.clip(arr[..., 0] * 0.62, 0, 255)
            arr[..., 1] = np.clip(arr[..., 1] * 0.46, 0, 255)
            arr[..., 2] = np.clip(arr[..., 2] * 0.14, 0, 255)
            dark_fp = os.path.join(PASS_SCRATCH, "tex", f"{sku}_carrara_sig.png")
            os.makedirs(os.path.dirname(dark_fp), exist_ok=True)
            Image.fromarray(arr.astype(np.uint8), "RGBA").save(dark_fp)
            img_dark = bpy.data.images.load(dark_fp, check_existing=False)
            img_dark.pack()
            tex_n.image = img_dark
        parts.append(sig_obj)

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    render_verification_views(
        sku, get_ref(sku), os.path.join(OUT_CMP, f"{sku}_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 5 plinth hybrid DONE!", flush=True)


SPECS = [
    ("P050",  dict(z_cut=0.0252, box_w=0.096, box_d=0.068, box_h=0.0258, cx=-0.005,  cy=0.000,  stone="nero",    feet_h=0.0,    sig_w=0.030, sig_cx=0.000, dims_cm={"height": 8.0,  "width": 10.5, "length": 7.0},  bevel=0.0013)),
    ("P050A", dict(z_cut=0.0252, box_w=0.096, box_d=0.064, box_h=0.0258, cx=0.000,   cy=0.000,  stone="nero",    feet_h=0.0,    sig_w=0.030, sig_cx=0.000, dims_cm={"height": 8.0,  "width": 9.8,  "length": 6.4},  bevel=0.0013)),
    ("P060A", dict(z_cut=0.0252, box_w=0.090, box_d=0.048, box_h=0.0258, cx=-0.005,  cy=0.001,  stone="nero",    feet_h=0.0,    sig_w=0.028, sig_cx=-0.004,dims_cm={"height": 9.0,  "width": 9.9,  "length": 4.9},  bevel=0.0012)),
    ("D301",  dict(z_cut=0.0315, box_w=0.158, box_d=0.136, box_h=0.0238, cx=-0.0255, cy=0.000,  stone="brown",   feet_h=0.0088, sig_w=0.0,   sig_cx=0.0,   dims_cm={"height": 30.0, "width": 23.5, "length": 13.6}, bevel=0.0018)),
    ("D530",  dict(z_cut=0.0245, box_w=0.128, box_d=0.130, box_h=0.0252, cx=-0.0355, cy=0.000,  stone="nero",    feet_h=0.0,    sig_w=0.0,   sig_cx=0.0,   dims_cm={"height": 26.0, "width": 29.0, "length": 17.0}, bevel=0.0016)),
    ("P190",  dict(z_cut=0.0255, box_w=0.096, box_d=0.064, box_h=0.0262, cx=0.000,   cy=0.000,  stone="nero",    feet_h=0.0,    sig_w=0.030, sig_cx=0.000, dims_cm={"height": 14.0, "width": 9.6,  "length": 6.4},  bevel=0.0013)),
    ("D302",  dict(z_cut=0.0365, box_w=0.288, box_d=0.118, box_h=0.0285, cx=0.002,   cy=0.0365, stone="nero",    feet_h=0.0088, sig_w=0.038, sig_cx=0.002, dims_cm={"height": 21.0, "width": 29.0, "length": 19.0}, bevel=0.0016)),
    ("D435",  dict(z_cut=0.0275, box_w=0.238, box_d=0.120, box_h=0.0282, cx=0.000,   cy=0.0165, stone="carrara", feet_h=0.0,    sig_w=0.044, sig_cx=0.000, dims_cm={"height": 36.0, "width": 23.8, "length": 15.2}, bevel=0.0016)),
]


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, kw in SPECS:
        if not only or sku in only:
            rebuild_plinth_sku(sku, **kw)
