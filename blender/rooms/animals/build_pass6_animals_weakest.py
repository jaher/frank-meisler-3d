#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Upgrades for `animals` (10 Weakest Remaining Pieces):
  1. D100-W (White Porcelain Hippo): UV-safe smooth normals eliminating 65,981 split-vert
     faceting + crisp luminous glazed porcelain white + gleaming 24K gold bird & teeth.
  2. D400 (Cat on Stool & Mouse): Replaces giant chalky grey slab with crisp Nero Assoluto
     granite plinth + floating 24K gold signature.
  3. D090 (Pelican on Pedestal): Replaces blurry pale-edged block with crisp 2-tier beveled
     dark walnut hardwood pedestal matching the real photo.
  4. D310 & D320 (Gold & Bronze Rearing Horses): Replaces blurry grey slabs with crisp beveled
     Nero Assoluto granite plinths over sleek black turntable discs.
  5. D303, D305, D330, D331, D437 (Bulls, Lions, Rhino with torn corner): Replaces blurry/torn
     dark slabs with razor-crisp beveled Nero Assoluto granite plinths + 4 turned 24K brass bun
     feet + floating 24K gold Frank Meisler signatures.
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, make_beveled_box, make_lathe, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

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

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/animals")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals")
TEX_DIR = os.path.join(PASS_SCRATCH, "tex/animals")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def import_and_dims(sku):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/animals/{sku}.glb")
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
    return sculpt, dims_cm


def build_D100_W():
    sku = "D100-W"
    obj, dims_cm = import_and_dims(sku)
    apply_uv_safe_smooth_normals(obj)
    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    alb_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "albedo" in n.image.name.lower())
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())

    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    m_orig = np.clip(orm[..., 2], 0.0, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Separate 24K gold bird & teeth, dark mouth interior/eyes, and luminous porcelain white body
    warm = (r - b) + 0.35 * np.maximum(0.0, g - b)
    gold_mask = np.clip(np.maximum(smoothstep(0.08, 0.20, warm) * smoothstep(0.20, 0.45, r), smoothstep(0.40, 0.72, m_orig) * smoothstep(0.04, 0.14, warm)), 0.0, 1.0)
    dark_mask = (1.0 - smoothstep(0.10, 0.28, luma)) * (1.0 - gold_mask)
    white_mask = np.clip(1.0 - np.maximum(gold_mask, dark_mask), 0.0, 1.0)

    w_p5 = float(np.percentile(luma[white_mask > 0.5], 5))
    w_p95 = float(np.percentile(luma[white_mask > 0.5], 95))
    w_norm = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
    w_val = 0.74 + 0.22 * np.power(w_norm, 0.85)
    white_rgb = np.stack([w_val * 0.995, w_val * 0.997, w_val * 1.00], axis=-1)
    g_shade = 0.75 + 0.30 * np.clip(luma / max(1e-4, float(np.percentile(luma, 75))), 0.0, 1.15)
    gold_rgb = np.stack([0.94 * g_shade, 0.72 * g_shade, 0.22 * g_shade], axis=-1)
    dark_rgb = np.clip(rgb * 0.65, 0.02, 0.22)

    new_rgb = np.clip(
        white_rgb * white_mask[..., None] + gold_rgb * gold_mask[..., None] + dark_rgb * dark_mask[..., None],
        0.0, 1.0,
    )
    new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
    new_rough = np.clip(0.16 * white_mask + 0.15 * gold_mask + 0.30 * dark_mask + 0.10 * (1.0 - ao), 0.13, 0.40)
    new_met = np.clip(0.95 * gold_mask, 0.0, 1.0)
    new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.36
        bsdf.inputs["Coat Roughness"].default_value = 0.11

    save_and_bind(nt.nodes, "albedo", new_alb, os.path.join(TEX_DIR, f"{sku}_p6_alb.png"), "sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, f"{sku}_p6_orm.png"), "Non-Color")

    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=30, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 smooth porcelain + 24K DONE! gold={100*gold_mask.mean():.1f}%", flush=True)


def build_D090():
    sku = "D090"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.1945]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Rich dark satin walnut/mahogany hardwood pedestal matching the real product photo
    mat_walnut = make_veined_marble_mat(
        "FM_D090_DarkWalnut",
        base_rgb=(0.16, 0.085, 0.055),
        vein_dark_rgb=(0.06, 0.030, 0.018),
        vein_white_rgb=(0.28, 0.16, 0.10),
        seed=909,
        white_vein_gain=0.18,
    )
    # Tune walnut slightly more satin than mirror marble
    bsdf = next(n for n in mat_walnut.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.28

    parts = [
        sculpt,
        make_beveled_box("D090_PedestalFoot", (0.276, 0.328, 0.044), (0.024, 0.054, 0.022), bevel=0.0040, mat=mat_walnut),
        make_beveled_box("D090_PedestalCol",  (0.222, 0.218, 0.154), (0.024, 0.070, 0.042 + 0.077), bevel=0.0035, mat=mat_walnut),
    ]
    unify_uvs(parts)
    join_objects(parts, name="FM_D090")
    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 walnut pedestal DONE!", flush=True)


def rebuild_granite_animal(sku, z_cut, box_w, box_d, box_h, cx, cy, feet_h=0.0, tt_r=0.0, sig_w=0.0, sig_cx=0.0, bevel=0.0016):
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat(f"FM_{sku}_NeroAssoluto")
    parts = [sculpt]
    z_slab0 = 0.0
    if tt_r > 0.0:
        tt_h = 0.0056
        parts.append(make_lathe(f"{sku}_Turntable", [(0.0, 0.0), (tt_r, 0.0), (tt_r, tt_h + 0.0005), (0.0, tt_h + 0.0005)], segments=48, center=(cx, cy, 0.0), mat=mat_nero))
        z_slab0 = tt_h
    elif feet_h > 0.0:
        mat_brass = make_brass_mat(f"FM_{sku}_BrassFeet", rgb=(0.86, 0.68, 0.24), roughness=0.18, seed=601)
        r_f = max(0.0065, feet_h * 0.94)
        ins_x = max(0.014, box_w * 0.06)
        ins_y = max(0.012, box_d * 0.11)
        for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
            parts.append(make_turned_foot(
                f"{sku}_Foot_{idx}", cx + sx * (box_w * 0.5 - ins_x), cy + sy * (box_d * 0.5 - ins_y),
                0.000, r_top=r_f * 0.90, r_bot=r_f, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
            ))
        z_slab0 = feet_h - 0.0005

    parts.append(make_beveled_box(
        f"{sku}_Plinth", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=bevel, mat=mat_nero
    ))

    if sig_w > 0.0:
        parts.append(make_crisp_gold_sig_quad(sku, width=sig_w, cx=sig_cx, cz=z_slab0 + box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0014))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")
    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 animal plinth DONE!", flush=True)


GRANITE_SPECS = [
    ("D400", dict(z_cut=0.0252, box_w=0.155, box_d=0.200, box_h=0.0258, cx=-0.0150, cy=0.0000, feet_h=0.0,    tt_r=0.0,   sig_w=0.036, sig_cx=-0.050, bevel=0.0016)),
    ("D310", dict(z_cut=0.0385, box_w=0.187, box_d=0.097, box_h=0.0336, cx=-0.0160, cy=0.0000, feet_h=0.0,    tt_r=0.042, sig_w=0.0,   sig_cx=0.0,    bevel=0.0016)),
    ("D320", dict(z_cut=0.0425, box_w=0.185, box_d=0.098, box_h=0.0376, cx=-0.0202, cy=0.0000, feet_h=0.0,    tt_r=0.046, sig_w=0.0,   sig_cx=0.0,    bevel=0.0016)),
    ("D303", dict(z_cut=0.0345, box_w=0.276, box_d=0.148, box_h=0.0268, cx=+0.0053, cy=0.0228, feet_h=0.0085, tt_r=0.0,   sig_w=0.040, sig_cx=+0.005, bevel=0.0018)),
    ("D305", dict(z_cut=0.0345, box_w=0.292, box_d=0.124, box_h=0.0268, cx=+0.0093, cy=0.0395, feet_h=0.0085, tt_r=0.0,   sig_w=0.040, sig_cx=+0.009, bevel=0.0018)),
    ("D330", dict(z_cut=0.0405, box_w=0.346, box_d=0.166, box_h=0.0315, cx=-0.0280, cy=0.0085, feet_h=0.0100, tt_r=0.0,   sig_w=0.046, sig_cx=-0.028, bevel=0.0020)),
    ("D331", dict(z_cut=0.0265, box_w=0.285, box_d=0.168, box_h=0.0272, cx=+0.0065, cy=0.0000, feet_h=0.0,    tt_r=0.0,   sig_w=0.042, sig_cx=-0.088, bevel=0.0018)),
    ("D437", dict(z_cut=0.0372, box_w=0.300, box_d=0.155, box_h=0.0290, cx=+0.0180, cy=0.0000, feet_h=0.0090, tt_r=0.0,   sig_w=0.042, sig_cx=+0.018, bevel=0.0018)),
]


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    if not only or "D100-W" in only:
        build_D100_W()
    if not only or "D090" in only:
        build_D090()
    for sku, kw in GRANITE_SPECS:
        if not only or sku in only:
            rebuild_granite_animal(sku, **kw)
