#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Smooth-Normal & Gloss Lacquer + Plinth Rebuilds for `color`:
  1. D512-O (Orange Horse): Eliminates severe split-vertex faceting (62,301 verts / 22k tris) via
     UV-safe smooth normals and transforms dull brownish-tan into vibrant glossy amber-orange lacquer.
  2. D304 (Red Charging Bull): Eliminates split-vertex faceting (62,869 verts / 22k tris) via
     UV-safe smooth normals and deepens washed maroon-grey into sleek glossy crimson-ruby enamel
     with bright polished silver horns, hooves, and tail tip!
  3. A060-R (Red Cellist): Eliminates split-vertex faceting (58,352 verts / 22k tris) via UV-safe
     smooth normals, enriches glossy ruby-crimson cello lacquer, and replaces the blurry grey-edged
     base with a crisp beveled Nero Assoluto granite plinth + floating 24K gold signature (preserving
     the sculpted draped silver sheet music!).
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, make_beveled_box, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/color")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/color")
TEX_DIR = os.path.join(PASS_SCRATCH, "tex/color")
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


def rebuild_color_sku(sku):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/color/{sku}.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }

    if sku == "A060-R":
        # Remove blurry grey-edged stone base BEFORE computing smooth normals on remaining sculpture
        # Preserve draped sheet music along front bevel (y < -0.075, x > 0.000, z > 0.012)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        del_v = [
            v for v in bm.verts
            if v.co.z < 0.0472 and not (v.co.y < -0.0740 and v.co.x > 0.002 and v.co.z > 0.014)
        ]
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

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
    r_orig = np.clip(orm[..., 1], 0.0, 1.0)
    m_orig = np.clip(orm[..., 2], 0.0, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    if sku == "D512-O":
        # Vibrant glossy amber-orange lacquer matching the real product photo (preserving sculpted muscle shading)
        p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
        norm = np.clip((luma - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
        shade = 0.58 + 0.52 * np.power(norm, 0.85)
        new_rgb = np.clip(np.stack([0.96 * shade, 0.48 * shade, 0.025 * shade], axis=-1), 0.0, 1.0)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
        new_rough = np.clip(0.14 + 0.09 * (1.0 - ao), 0.12, 0.28)
        new_met = np.full_like(ao, 0.02)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.52
            bsdf.inputs["Coat Roughness"].default_value = 0.08
        print(f"[D512-O] Smooth amber-orange gloss calibrated: mean={new_rgb.mean(axis=(0,1)).round(3)}", flush=True)

    elif sku == "D304":
        # Sleek deep metallic ruby-burgundy lacquer + polished silver horns, nose-ring, hooves
        redness = r - np.maximum(g, b)
        red_mask = smoothstep(0.06, 0.18, redness) * (1.0 - smoothstep(0.40, 0.70, m_orig))
        metal_mask = np.clip(1.0 - red_mask, 0.0, 1.0)

        shade_r = np.clip(r / max(1e-4, float(np.percentile(r[red_mask > 0.5], 70))), 0.30, 1.22)
        crimson_rgb = np.stack([0.40 * shade_r, 0.022 * shade_r, 0.028 * shade_r], axis=-1)
        metal_rgb = np.clip(rgb * 1.08, 0.06, 0.88)

        new_rgb = np.clip(crimson_rgb * red_mask[..., None] + metal_rgb * metal_mask[..., None], 0.0, 1.0)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
        new_rough = np.clip(0.16 * red_mask + np.clip(r_orig, 0.18, 0.32) * metal_mask + 0.09 * (1.0 - ao), 0.13, 0.38)
        new_met = np.clip(0.22 * red_mask + np.maximum(m_orig, 0.72) * metal_mask, 0.0, 0.96)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.42
            bsdf.inputs["Coat Roughness"].default_value = 0.11
        print(f"[D304] Smooth deep ruby-burgundy gloss calibrated: red={100*red_mask.mean():.1f}%", flush=True)

    elif sku == "A060-R":
        # Enrich deep cherry-ruby cello lacquer while keeping oxidized silver musician & bow intact
        redness = r - np.maximum(g, b)
        red_mask = smoothstep(0.08, 0.20, redness)
        shade_r = np.clip(r / max(1e-4, float(np.percentile(r[red_mask > 0.5], 70))), 0.32, 1.22)
        crimson_rgb = np.stack([0.44 * shade_r, 0.024 * shade_r, 0.030 * shade_r], axis=-1)
        new_rgb = np.clip(crimson_rgb * red_mask[..., None] + rgb * (1.0 - red_mask[..., None]), 0.0, 1.0)
        new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
        new_rough = np.clip(0.16 * red_mask + r_orig * (1.0 - red_mask), 0.13, 0.38)
        new_met = np.clip(0.15 * red_mask + m_orig * (1.0 - red_mask), 0.0, 0.96)
        new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.28
            bsdf.inputs["Coat Roughness"].default_value = 0.14
        print(f"[A060-R] Smooth deep cherry-ruby cello + CAD plinth calibrated: red={100*red_mask.mean():.1f}%", flush=True)

    alb_fp = os.path.join(TEX_DIR, f"{sku}_pass6_albedo.png")
    orm_fp = os.path.join(TEX_DIR, f"{sku}_pass6_orm.png")
    save_and_bind(nt.nodes, "albedo", new_alb, alb_fp, colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, orm_fp, colorspace="Non-Color")

    if sku == "A060-R":
        mat_nero = make_black_granite_mat("FM_A060_R_NeroAssoluto")
        box_w, box_d, box_h = 0.138, 0.160, 0.0478
        cx, cy = 0.0075, 0.0075
        parts = [
            obj,
            make_beveled_box("A060_R_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0018, mat=mat_nero),
            make_crisp_gold_sig_quad(sku, width=0.036, cx=-0.032, cz=box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0014),
        ]
        unify_uvs(parts)
        join_objects(parts, name="FM_A060-R")

    ref_fp = f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png"
    render_verification_views(
        sku, ref_fp, os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=10.0, alt_az_deg=34.0, alt_elev_deg=18.0,
        samples=30, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 color DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku in ["D512-O", "D304", "A060-R"]:
        if not only or sku in only:
            rebuild_color_sku(sku)
