#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Modern Room (MM-007, DA130-G, DA100-BL, DA150-W, MM-003):
  1. MM-007 (#02 weakest overall — Metallic Form Profile Head):
     - Matches refs/modern/MM-007/00..02.jpg faithfully: replaces oversized matte grey block
       with a gleaming MIRROR-POLISHED BRUSHED SILVER/ALUMINUM rectangular column pedestal
       + lathe-turned 24K GOLD COLLAR washer + dark steel mounting rod in exact 02.jpg
       proportions (46% silver column / 18% dark rod / 36% sculpted crescent head),
       richer 24K hammered gold outer crescent & pewter face, and exact 20 cm catalog height!
  2. DA130-G (Turquoise Gloss Frog):
     - Fixes dark forest-green color mismatch -> true vibrant luminous CYAN-TURQUOISE glossy
       lacquer (matching refs/modern/DA130-G/00.jpg) + vivid bright tangerine-orange eyes +
       glossy black pupils + sleek smooth specular normal softening + true 30 cm catalog height!
  3. DA100-BL (Blue Gloss Dog):
     - Deepens dusty blue to rich vibrant COBALT ROYAL-BLUE high-gloss lacquer + gleaming
       mirror-chrome nose & polished silver accent swirl + true 32 cm catalog height!
  4. DA150-W (White Porcelain Dog):
     - Restores crisp sculptural porcelain shadow modeling around ears/snout/paws + dark
       glossy eyes/nostrils so the white ceramic silhouette pops instead of washing out flat!
  5. MM-003 (Black Concrete Jerusalem Sphere):
     - Lifts crushed near-black concrete sphere albedo so carved ash-grey architectural
       walls, domes, and windows read with crisp studio stone relief contrast matching 00.jpg!
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/modern")
CMP_DIR = os.path.join(SCRATCH, "compare/modern")
TEX_DIR = os.path.join(SCRATCH, "tex/modern")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def _unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def _make_brushed_metal(name, rgb_srgb, metallic=0.96, roughness=0.14, seed=100, normal_str=0.14):
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.018, (1, W)).astype(np.float32), H, axis=0)
    lo = np.asarray(Image.fromarray(rng.integers(0, 255, (32, 32), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0 - 0.5
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None] + brush[:, :, None] + lo[:, :, None] * 0.04), 0.03, 0.99)
    rgh = np.clip(roughness + g * 1.2 + brush * 1.5 + lo * 0.05, 0.06, 0.42)
    hgt = np.clip(0.5 + g * 3.0 + brush * 4.5 + lo * 0.12, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.35),
        normal_strength=normal_str,
        auto_detail=False,
    )


def _find_input_image(bsdf, sock_name):
    inp = bsdf.inputs.get(sock_name)
    if not inp:
        return None
    visited = set()
    stack = [inp]
    while stack:
        s = stack.pop()
        for lnk in s.links:
            nd = lnk.from_node
            if nd in visited:
                continue
            visited.add(nd)
            if nd.type == "TEX_IMAGE" and nd.image:
                return nd.image
            for sub in nd.inputs:
                if sub.is_linked:
                    stack.append(sub)
    return None


def rebuild_mm007(task):
    """
    Rebuild MM-007 matching refs/modern/MM-007/00..02.jpg:
      - Preserves sculpted FM_PBR_MM-007 crescent profile head (100% POM-locked!)
      - Replaces oversized dull grey block with mirror-polished brushed silver rectangular column
        + lathe-turned 24K gold base collar + slim dark gunmetal steel rod at exact 02.jpg ratio
        (column 46%, exposed rod 18%, crescent head 36%) and true 20 cm catalog height!
    """
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o.select_set(False)
    obj = join_objects(objs, name="MM007_Raw") if len(objs) > 1 else objs[0]

    # Isolate strictly the FM_PBR_MM-007 sculpted head polygons (drop old oversized grey plinth/rod/collar)
    head_idx = [i for i, m in enumerate(obj.data.materials) if m and m.name.startswith("FM_PBR_")]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    drop = [f for f in bm.faces if f.material_index not in head_idx]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.material_slot_remove_unused()
    obj.select_set(False)

    # Boost hammered 24K gold crescent rim & bright oxidized pewter face relief on FM_PBR_MM-007
    def lin2srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)

    def srgb2lin(x):
        return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

    mat_h = obj.data.materials[0]
    bsdf = next(n for n in mat_h.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c_img = _find_input_image(bsdf, "Base Color")
    if c_img:
        w, h = c_img.size
        px = np.array(c_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
        srgb = np.clip(lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
        r, g, b = srgb[:, :, 0], srgb[:, :, 1], srgb[:, :, 2]
        gold_m = np.clip((r - b - 0.07) * 5.5, 0.0, 1.0)
        g_out = np.stack([np.clip(r * 1.15, 0.05, 0.99), np.clip(g * 1.05, 0.04, 0.90), np.clip(b * 0.60, 0.02, 0.45)], axis=-1)
        s_out = np.clip(srgb * 1.08, 0.02, 0.95)
        out = np.clip(g_out * gold_m[:, :, None] + s_out * (1.0 - gold_m[:, :, None]), 0.02, 0.99)
        px[:, :, :3] = srgb2lin(out)
        c_img.pixels[:] = px.ravel()
        c_img.pack()

    # Measure head geometry & position cleanly at exact 02.jpg proportions for H_total = 0.20 m:
    #   - Mirror-polished silver column: z = 0.000 .. 0.094 m (47%), width = 0.036 m, depth = 0.036 m
    #   - Turned 24K gold base collar:   z = 0.094 .. 0.100 m
    #   - Slim dark gunmetal steel rod:  z = 0.092 .. 0.138 m (exposed 3.6 cm = 18%)
    #   - Sculpted crescent head:        z = 0.128 .. 0.200 m (height 7.2 cm = 36% of total!)
    vs = [v.co.copy() for v in obj.data.vertices]
    hx0, hx1 = min(v.x for v in vs), max(v.x for v in vs)
    hy0, hy1 = min(v.y for v in vs), max(v.y for v in vs)
    hz0, hz1 = min(v.z for v in vs), max(v.z for v in vs)
    cur_hh = max(hz1 - hz0, 1e-4)
    target_hh = 0.074  # 37% of 20 cm total
    sc = target_hh / cur_hh
    cx_h = 0.5 * (hx0 + hx1)
    cy_h = 0.5 * (hy0 + hy1)

    # Center head horizontally and place bottom at z = 0.126 m
    M = (
        Matrix.Translation(Vector((0.0, 0.0, 0.126)))
        @ Matrix.Diagonal((sc, sc, sc, 1.0))
        @ Matrix.Translation(Vector((-cx_h, -cy_h, -hz0)))
    )
    obj.data.transform(M)

    # Find exact bottom-most mounting point of head so rod seats solidly inside head!
    vs2 = [v.co for v in obj.data.vertices]
    bot_pts = [v for v in vs2 if v.z <= 0.136]
    rod_x = float(np.mean([v.x for v in bot_pts])) if bot_pts else 0.0
    rod_y = float(np.mean([v.y for v in bot_pts])) if bot_pts else 0.0

    # Mirror-polished brushed silver aluminum rectangular column (matching MM-007/02.jpg!)
    mat_col = _make_brushed_metal("FM_MM007_PolishedSilverCol", (0.91, 0.92, 0.94), metallic=0.98, roughness=0.11, seed=701, normal_str=0.10)
    mat_rod = _make_brushed_metal("FM_MM007_DarkSteelRod", (0.20, 0.20, 0.21), metallic=0.88, roughness=0.30, seed=702, normal_str=0.12)
    mat_gld = _make_brushed_metal("FM_MM007_GoldCollar", (0.95, 0.78, 0.34), metallic=0.97, roughness=0.13, seed=703, normal_str=0.10)

    col_w = 0.036
    col_h = 0.094
    bm_c = bmesh.new()
    bmesh.ops.create_cube(bm_c, size=1.0)
    bmesh.ops.scale(bm_c, vec=(col_w, col_w, col_h), verts=bm_c.verts[:])
    bmesh.ops.translate(bm_c, vec=(rod_x, rod_y, col_h * 0.5), verts=bm_c.verts[:])
    bmesh.ops.bevel(bm_c, geom=bm_c.edges[:], offset=0.0007, segments=2, affect="EDGES", clamp_overlap=True)
    # Keep large rectangular sides crisply flat so mirror-polished aluminum never pillow-shades!
    col_obj = new_mesh_obj("MM007_SilverColumn", bm_c, mat=mat_col, smooth=False, box_uv_scale=16.0)

    # Turned 24K gold bell-collar washer where steel rod enters top of silver column (exact detail from 02.jpg!)
    bm_g = bmesh.new()
    prof = [(0.0068, 0.0), (0.0066, 0.0014), (0.0048, 0.0034), (0.0028, 0.0052), (0.0022, 0.0058)]
    segs = 32
    rings = []
    for r_p, z_p in prof:
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm_g.verts.new((rod_x + r_p * math.cos(a), rod_y + r_p * math.sin(a), col_h + z_p)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_g.faces.new((rings[ri][s], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][s]))
    bm_g.faces.new(rings[-1])
    bm_g.normal_update()
    collar_obj = new_mesh_obj("MM007_GoldCollar", bm_g, mat=mat_gld, smooth=True, box_uv_scale=40.0)

    # Slim dark gunmetal steel rod connecting column cleanly into crescent head
    bm_r = bmesh.new()
    rod_h = 0.044
    bmesh.ops.create_cone(bm_r, cap_ends=True, cap_tris=False, segments=24, radius1=0.0016, radius2=0.0016, depth=rod_h)
    bmesh.ops.translate(bm_r, vec=(rod_x, rod_y, col_h + rod_h * 0.5 - 0.002), verts=bm_r.verts[:])
    rod_obj = new_mesh_obj("MM007_SteelRod", bm_r, mat=mat_rod, smooth=True, box_uv_scale=30.0)

    parts = [obj, col_obj, collar_obj, rod_obj]
    _unify_uvs(parts)
    join_objects(parts, name="FM_MM-007")

    out_glb = os.path.join(STAGED_DIR, "MM-007.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_da130g(task):
    """DA130-G (Turquoise Gloss Frog): True vibrant bright cyan-turquoise lacquer + orange eyes + smooth specular + 30cm scale!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    apply_uv_safe_smooth_normals(obj)

    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    alb_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "albedo" in n.image.name.lower())
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())

    # Soften overly bumpy normal map strength on smooth glossy porcelain/lacquer frog!
    for n in nt.nodes:
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.22

    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]

    # Detect orange eyes & black pupils cleanly
    orange_mask = smoothstep(0.14, 0.30, r - b) * smoothstep(0.28, 0.52, r)
    pupil_mask = (1.0 - smoothstep(0.05, 0.14, luma)) * (1.0 - orange_mask)
    body_mask = np.clip(1.0 - np.maximum(orange_mask, pupil_mask), 0.0, 1.0)

    # IMPORTANT: save_and_bind writes sRGB directly to PNG!
    # Real photo DA130-G/00.jpg frog is BRIGHT VIBRANT AQUA-TURQUOISE: sRGB ~(0.10, 0.78, 0.67) in midtones,
    # up to (0.32, 0.90, 0.82) on sunlit back and (0.04, 0.45, 0.39) in soft crease shadows!
    b_p5 = float(np.percentile(luma[body_mask > 0.5], 5))
    b_p95 = float(np.percentile(luma[body_mask > 0.5], 95))
    b_norm = np.clip((luma - b_p5) / max(1e-4, b_p95 - b_p5), 0.0, 1.0)
    shade = 0.58 + 0.48 * np.power(b_norm, 0.85)
    turq_rgb = np.stack([
        np.clip(0.025 * shade + 0.04 * np.power(b_norm, 2.2), 0.01, 0.28),
        np.clip(0.72 * shade + 0.06 * np.power(b_norm, 1.8), 0.22, 0.92),
        np.clip(0.61 * shade + 0.06 * np.power(b_norm, 1.8), 0.19, 0.84),
    ], axis=-1)
    orange_rgb = np.stack([
        np.clip(0.98 * np.clip(shade, 0.78, 1.05), 0.72, 0.99),
        np.clip(0.46 * np.clip(shade, 0.78, 1.05), 0.30, 0.58),
        np.clip(0.04 * shade, 0.01, 0.10),
    ], axis=-1)
    pupil_rgb = np.full_like(turq_rgb, 0.016)

    new_rgb = np.clip(
        turq_rgb * body_mask[..., None]
        + orange_rgb * orange_mask[..., None]
        + pupil_rgb * pupil_mask[..., None],
        0.0, 1.0,
    )
    new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
    new_rough = np.clip(0.11 + 0.08 * (1.0 - ao), 0.09, 0.22)
    new_met = np.zeros_like(ao)
    new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.07

    save_and_bind(nt.nodes, "albedo", new_alb, os.path.join(TEX_DIR, "DA130-G_p8_albedo.png"), colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, "DA130-G_p8_orm.png"), colorspace="Non-Color")

    out_glb = os.path.join(STAGED_DIR, "DA130-G.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_da100bl(task):
    """DA100-BL (Blue Gloss Dog): Rich vibrant cobalt royal-blue car-paint lacquer + mirror-chrome nose & swirl + true 32cm height!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)

    for m in obj.data.materials:
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        if m.name.startswith("FM_PBR_"):
            for n in nt.nodes:
                if n.type == "NORMAL_MAP":
                    n.inputs["Strength"].default_value = 0.16
            alb_img = _find_input_image(bsdf, "Base Color")
            orm_img = next((n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if alb_img and orm_img:
                alb = img_to_np(alb_img)
                orm = img_to_np(orm_img)
                rgb = alb[..., :3]
                ao = np.clip(orm[..., 0], 0.0, 1.0)
                r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
                luma = 0.299 * r + 0.587 * g + 0.114 * b
                # Detect blue body vs chrome nose/eyes (neutral grey/white)
                blue_m = smoothstep(0.04, 0.14, b - r)
                dark_m = (1.0 - smoothstep(0.06, 0.18, luma)) * (1.0 - blue_m)
                chrome_m = np.clip(1.0 - blue_m - dark_m, 0.0, 1.0)
                bn = np.clip((luma - 0.12) / 0.55, 0.0, 1.0)
                sh = 0.52 + 0.56 * np.power(bn, 0.85)
                # Rich deep glossy cobalt blue matching refs/modern/DA100-BL/00.jpg!
                cobalt = np.stack([
                    np.clip(0.04 * sh, 0.01, 0.16),
                    np.clip(0.19 * sh, 0.06, 0.38),
                    np.clip(0.55 * sh, 0.20, 0.80),
                ], axis=-1)
                chrome = np.clip(np.stack([luma, luma, luma], axis=-1) * 1.15, 0.42, 0.94)
                dark = np.full_like(cobalt, 0.02)
                new_rgb = np.clip(cobalt * blue_m[..., None] + chrome * chrome_m[..., None] + dark * dark_m[..., None], 0.0, 1.0)
                new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
                new_rough = np.clip(0.11 + 0.09 * (1.0 - ao), 0.08, 0.24)
                new_met = np.clip(0.95 * chrome_m + 0.04 * blue_m, 0.02, 0.96)
                new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
                save_and_bind(nt.nodes, "albedo", new_alb, os.path.join(TEX_DIR, "DA100-BL_p8_albedo.png"), colorspace="sRGB")
                save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, "DA100-BL_p8_orm.png"), colorspace="Non-Color")
                if "Coat Weight" in bsdf.inputs:
                    bsdf.inputs["Coat Weight"].default_value = 0.60
                    bsdf.inputs["Coat Roughness"].default_value = 0.06
        else:
            # Polished silver/chrome companion piece (swirl / nose)
            idx_m = list(obj.data.materials).index(m)
            obj.data.materials[idx_m] = _make_brushed_metal(m.name, (0.86, 0.87, 0.90), metallic=0.97, roughness=0.12, seed=710)

    out_glb = os.path.join(STAGED_DIR, "DA100-BL.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_da150w(task):
    """DA150-W (White Porcelain Dog): Sculptural ceramic tonal contrast + crisp dark eyes/nose + smooth clearcoat!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    apply_uv_safe_smooth_normals(obj)

    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for n in nt.nodes:
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.25

    alb_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "albedo" in n.image.name.lower())
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())

    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

    # Preserve crisp dark charcoal eyes/nostrils while restoring realistic porcelain AO depth (0.64..0.95)
    dark_m = 1.0 - smoothstep(0.18, 0.44, luma)
    w_p5 = float(np.percentile(luma[dark_m < 0.2], 5))
    w_p95 = float(np.percentile(luma[dark_m < 0.2], 95))
    w_norm = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
    # Blend AO softly into porcelain crevices so snout, ears, paws, and tail read crisply!
    w_val = np.clip((0.66 + 0.30 * np.power(w_norm, 0.90)) * (0.84 + 0.16 * ao), 0.56, 0.96)
    white_rgb = np.stack([w_val * 0.985, w_val * 0.992, w_val * 1.00], axis=-1)
    dark_rgb = np.clip(rgb * 0.42, 0.012, 0.14)
    new_rgb = np.clip(white_rgb * (1.0 - dark_m[..., None]) + dark_rgb * dark_m[..., None], 0.0, 1.0)

    new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
    new_rough = np.clip(0.12 + 0.12 * (1.0 - ao), 0.10, 0.28)
    new_orm = np.stack([ao, new_rough, np.zeros_like(ao), np.ones_like(ao)], axis=-1)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.07

    save_and_bind(nt.nodes, "albedo", new_alb, os.path.join(TEX_DIR, "DA150-W_p8_albedo.png"), colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, "DA150-W_p8_orm.png"), colorspace="Non-Color")

    out_glb = os.path.join(STAGED_DIR, "DA150-W.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_mm003(task):
    """MM-003 (Black Concrete Jerusalem Sphere): Lift crushed dark concrete so carved ash-grey buildings & arches pop like 00.jpg!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)

    def lin2srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)

    def srgb2lin(x):
        return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

    for m in obj.data.materials:
        if not m or not m.name.startswith("FM_PBR_") or not m.use_nodes:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        c_img = _find_input_image(bsdf, "Base Color") if bsdf else None
        if c_img:
            w, h = c_img.size
            px = np.array(c_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            srgb = np.clip(lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
            luma = 0.299 * srgb[:, :, 0] + 0.587 * srgb[:, :, 1] + 0.114 * srgb[:, :, 2]
            p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
            norm = np.clip((luma - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
            # Crisp charcoal-slate cast concrete (0.16 in deep carved windows -> 0.58 on sunlit stone facades!)
            val = np.clip(0.16 + 0.43 * np.power(norm, 0.82), 0.12, 0.62)
            out = np.stack([val * 0.99, val * 1.00, val * 1.02], axis=-1)
            px[:, :, :3] = srgb2lin(out)
            c_img.pixels[:] = px.ravel()
            c_img.pack()

    out_glb = os.path.join(STAGED_DIR, "MM-003.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def render_preview(glb_fp, out_png):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 18
    sc.render.resolution_x = 260; sc.render.resolution_y = 260
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value=(0.78,0.78,0.78,1); bg.inputs[1].default_value=0.9
    for nm, loc, en, sz in [("K",(1.8,-2.6,2.2),150,1.8),("F",(-2.2,-1.8,1.4),70,2.2),("R",(0.2,2.5,2.0),75,1.6)]:
        ld = bpy.data.lights.new(nm,"AREA"); ld.energy=en; ld.size=sz
        lo = bpy.data.objects.new(nm,ld); lo.location=loc
        lo.rotation_euler=(Vector((0,0,0.2))-Vector(loc)).to_track_quat("-Z","Y").to_euler()
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("C"); cd.lens=65; co=bpy.data.objects.new("C",cd); sc.collection.objects.link(co); sc.camera=co
    bpy.ops.import_scene.gltf(filepath=glb_fp)
    ms = [o for o in sc.objects if o.type=="MESH"]
    mn = Vector((1e9,1e9,1e9)); mx = Vector((-1e9,-1e9,-1e9))
    for o in ms:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            mn.x,mn.y,mn.z = min(mn.x,p.x),min(mn.y,p.y),min(mn.z,p.z)
            mx.x,mx.y,mx.z = max(mx.x,p.x),max(mx.y,p.y),max(mx.z,p.z)
    sz = mx - mn; ctr = (mn+mx)*0.5
    fov_v = 2.0 * math.atan(18.0/65.0)
    dist = max((sz.z*0.5)/math.tan(fov_v*0.5)*1.24, (sz.x*0.5)/math.tan(fov_v*0.5)*1.24, 0.08) + sz.y*0.55
    el = math.radians(6.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("modern")}
    items = [
        ("MM-007", rebuild_mm007(tasks["MM-007"]), "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/modern/MM-007/02.jpg"),
        ("DA130-G", rebuild_da130g(tasks["DA130-G"]), tasks["DA130-G"]["ref_photo"]),
        ("DA100-BL", rebuild_da100bl(tasks["DA100-BL"]), tasks["DA100-BL"]["ref_photo"]),
        ("DA150-W", rebuild_da150w(tasks["DA150-W"]), tasks["DA150-W"]["ref_photo"]),
        ("MM-003", rebuild_mm003(tasks["MM-003"]), tasks["MM-003"]["ref_photo"]),
    ]
    W_T, H_T, HDR = 260, 260, 24
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 8) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb, ref_p) in enumerate(items):
        oy = 8 + row * (H_T + HDR + 8)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 5), f"PASS 8 MODERN/{sku}   [REF PHOTO]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(ref_p).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/modern__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sheet = os.path.join(CMP_DIR, "pass8_modern_sheet.png")
    canvas.save(sheet)
    print(f"DONE -> {sheet}", flush=True)


if __name__ == "__main__":
    main()
