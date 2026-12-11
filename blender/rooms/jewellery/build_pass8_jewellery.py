#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Jewellery Room (45 SKUs):
  1. 19 Pendants (C001-C004, C006-C012, C014, C018, C019, C026-C029, C120):
     - Restores authentic bright 24K polished gold & bright rhodium sterling silver PBR
       on FM_J_<SKU>_Face (undoing NB3's 0.80 darkening & 0.60 dull metallic) while
       preserving 100% pixel-registered UVs, NB3 OpenGL normal map, and companion POM heightmap!
     - Deepens black onyx enamel (C026-C029) & boosts emerald/turquoise/sapphire cabochons.
     - Adds delicate braided sterling-silver V-chain rising cleanly from top bail eyelet
       matching the real frank-meisler.com studio photos!
  2. 22 Keychains + C021 Mezuzah Pendant (C021, C022, C023, C024, CK19, CK01-CK12,
     CK014, CK026, CK027, CK28, CK029):
     - Same authentic 24K gold / rhodium silver / black onyx / cabochon PBR recalibration
       on FM_J_<SKU>_Face (100% POM-locked).
     - Upgrades dull flat grey keyring & link chain hardware (FM_Silver, FM_SilverSatin)
       and gold bail (FM_Gold) to gleaming micro-brushed rhodium silver & 24K gold!
  3. 2 Gold-Sphere Pendants/Keychains (C015-G, CK015-G):
     - Lifts darkened lower gold hemisphere so the entire Jerusalem sphere gleams warm 24K gold.
  4. 2 Sterling Silver Chains (C521-1, C522-1-1):
     - Welds split vertices on C522-1-1 (v_ratio 2.17 -> ~0.55) and polishes both chains to
       luminous gleaming rhodium-sterling silver with fine micro-brushed variation.
"""
import json
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.jewellery.build_pass3_chains_clasps import build_rope_chain

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/jewellery")
CMP_DIR = os.path.join(SCRATCH, "compare/jewellery")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)

# 19 Pendants that need sterling silver V-chain + bright 24K gold / sterling PBR
PENDANTS_OVAL = [
    "C001", "C002", "C003", "C004", "C006", "C007",
    "C008", "C009", "C010", "C011", "C012", "C014",
]
PENDANTS_ONYX = ["C026", "C027", "C028", "C029"]
PENDANTS_OTHER_CHAIN = {
    "C018": (0.76, 0.54, 0.00048),   # Menorah mezuzah pendant
    "C019": (0.36, 0.44, 0.00045),   # Scroll mezuzah pendant (shorter cropped V-chain in photo)
    "C120": (0.94, 0.64, 0.00050),   # Grapes pendant (tall V-chain in photo)
}

# 22 NB3 Keychains + C021 (no chain in photo!)
KEYCHAINS_NB3 = [
    "C021", "C022", "C023", "C024", "CK19",
    "CK01", "CK02", "CK03", "CK04", "CK05", "CK06",
    "CK07", "CK08", "CK09", "CK10", "CK11", "CK12",
    "CK014", "CK026", "CK027", "CK28", "CK029",
]
ONYX_SKUS = set(PENDANTS_ONYX) | {"CK026", "CK027", "CK28", "CK029"}
GOLD_SPHERE_JEWELS = ["C015-G", "CK015-G"]
CHAINS_ONLY = ["C521-1", "C522-1-1"]


def _unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def _make_micro_metal(name, rgb_srgb, metallic=0.96, roughness=0.15, seed=100, normal_str=0.14):
    """Micro-brushed precious metal PBR (never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 256, 256
    g = rng.normal(0.0, 0.014, (H, W)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.012, (H, 1)).astype(np.float32), W, axis=1)
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None] + brush[:, :, None]), 0.05, 0.99)
    rgh = np.clip(roughness + g * 1.4 + brush * 1.0, 0.08, 0.36)
    hgt = np.clip(0.5 + g * 4.0 + brush * 2.5, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.40),
        normal_strength=normal_str,
        auto_detail=False,
    )


def _make_gem_mat(name, rgb_srgb, seed=300):
    """Lustrous translucent-feel cabochon gem PBR (never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 256, 256
    # Subtle internal mineral clouding
    lo = np.asarray(
        Image.fromarray(rng.integers(0, 255, (24, 24), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    hi = rng.normal(0.0, 0.015, (H, W)).astype(np.float32)
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + lo[:, :, None] * 0.24 + hi[:, :, None]), 0.02, 0.98)
    rgh = np.clip(0.09 + lo * 0.04 + hi * 0.5, 0.05, 0.18)
    hgt = np.clip(0.5 + lo * 0.12 + hi * 1.2, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.04,
        roughness=0.09,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.20),
        normal_strength=0.10,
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


def _recalibrate_jewel_face(mat, sku, is_onyx=False):
    """
    Recalibrate FM_J_<SKU>_Face to authentic gleaming 24K gold + bright rhodium silver
    + deep black onyx + vivid cabochon gems, while keeping exact UVs & NB3 OpenGL normal map!
    """
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    col_img = _find_input_image(bsdf, "Base Color")
    if not col_img:
        return

    w, h = col_img.size
    px = np.array(col_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    rgb = np.clip(px[:, :, :3], 0.0, 1.0)

    # Note: Blender stores image pixels in linear space if sRGB texture was unpacked by GLTF importer;
    # convert linear -> sRGB for clean perceptual metal classification, then back to linear!
    def lin2srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)

    def srgb2lin(x):
        return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

    srgb = np.clip(lin2srgb(rgb), 0.0, 1.0)

    # Undo NB3 build_jewellery_nb3.py's artificial albedo_gain=0.80 darkening cleanly!
    restored = np.clip(srgb / 0.80, 0.0, 1.0)
    r, g, b = restored[:, :, 0], restored[:, :, 1], restored[:, :, 2]
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)

    # 1. Gem masks (emerald/turquoise/malachite & cobalt sapphire)
    green_m = np.clip((g - r - 0.05) * 6.0, 0.0, 1.0) * np.clip((g - 0.20) * 5.0, 0.0, 1.0)
    blue_m = np.clip((b - r - 0.08) * 5.5, 0.0, 1.0) * np.clip((b - 0.18) * 4.0, 0.0, 1.0)
    gem_m = np.clip(np.maximum(green_m, blue_m), 0.0, 1.0)

    # 2. Black onyx mask (strictly dark low-chroma enamel on C026-C029 / CK026-CK029 / CK28)
    if is_onyx:
        onyx_m = np.clip((0.26 - luma) * 7.0, 0.0, 1.0) * np.clip((0.14 - chroma) * 9.0, 0.0, 1.0) * (1.0 - gem_m)
    else:
        onyx_m = np.zeros_like(luma)

    # 3. 24K Gold mask (warm golden/bronze-yellow pixels: R clearly above B, not onyx/gem)
    warmth = r - b
    gold_m = (
        np.clip((warmth - 0.055) * 7.5, 0.0, 1.0)
        * np.clip((r - 0.14) * 5.0, 0.0, 1.0)
        * np.clip((g - b - 0.02) * 7.5, 0.0, 1.0)
        * (1.0 - gem_m)
        * (1.0 - onyx_m)
    )

    # 4. Bright sterling silver mask (remaining non-dark non-gold non-gem pixels)
    silver_m = np.clip((luma - 0.28) * 5.0, 0.0, 1.0) * (1.0 - gold_m) * (1.0 - gem_m) * (1.0 - onyx_m)
    crevice_m = np.clip(1.0 - np.clip(gold_m + silver_m + gem_m + onyx_m, 0.0, 1.0), 0.0, 1.0)

    # Target lustrous sRGB colors (matching frank-meisler.com studio photos!)
    # Rich saturated 24K honey-gold preserving crisp dark cast-shadow crevices!
    gold_val = np.clip(np.power(np.clip(luma, 0.03, 1.0), 0.88) * 1.16, 0.12, 0.99)
    gold_srgb = np.stack([
        np.clip(gold_val * 1.04, 0.14, 0.99),
        np.clip(gold_val * 0.78, 0.09, 0.84),
        np.clip(gold_val * 0.24, 0.02, 0.36),
    ], axis=-1)
    gold_boost = np.stack([
        np.clip(r * 1.18, 0.04, 0.99),
        np.clip(g * 0.98, 0.03, 0.88),
        np.clip(b * 0.52, 0.01, 0.42),
    ], axis=-1)
    gold_out = gold_srgb * 0.55 + gold_boost * 0.45

    # Crisp sterling silver keeping sharp dark architectural crevice contrast!
    silv_val = np.clip(np.power(np.clip(luma, 0.04, 1.0), 0.92) * 1.05, 0.16, 0.96)
    silv_out = np.stack([silv_val * 0.99, silv_val * 0.995, np.clip(silv_val * 1.01, 0.0, 0.97)], axis=-1)

    # Vivid gemstone boost
    gem_out = np.stack([
        np.clip(r * 0.80, 0.02, 0.85),
        np.clip(g * (1.20 if green_m.mean() >= blue_m.mean() else 1.00), 0.04, 0.95),
        np.clip(b * 1.22, 0.06, 0.98),
    ], axis=-1)

    # Deep jet-black polished onyx enamel
    onyx_out = np.stack([
        np.clip(r * 0.22 + 0.015, 0.012, 0.07),
        np.clip(g * 0.22 + 0.015, 0.012, 0.07),
        np.clip(b * 0.24 + 0.016, 0.014, 0.08),
    ], axis=-1)

    # Deep oxidized antiqued silver/gold crevices (razor-sharp architectural dark lines!)
    crev_out = np.power(np.clip(restored, 0.01, 1.0), 1.35) * 0.72

    out_srgb = (
        gold_out * gold_m[:, :, None]
        + silv_out * silver_m[:, :, None]
        + gem_out * gem_m[:, :, None]
        + onyx_out * onyx_m[:, :, None]
        + crev_out * crevice_m[:, :, None]
    )
    out_srgb = np.clip(out_srgb, 0.01, 0.99)
    px[:, :, :3] = srgb2lin(out_srgb)
    col_img.pixels[:] = px.ravel()
    col_img.pack()

    # Build calibrated per-pixel Metallic & Roughness maps (gleaming 24K gold & sterling silver, glossy onyx & gems!)
    met_arr = (
        0.96 * gold_m
        + 0.94 * silver_m
        + 0.04 * gem_m
        + 0.06 * onyx_m
        + 0.78 * crevice_m
    )
    met_arr = np.clip(met_arr, 0.04, 0.97)

    # Roughness modulated by micro-luma so raised crests gleam mirror-bright and crevices stay softly satin
    rgh_gold = np.clip(0.24 - (luma - 0.35) * 0.16, 0.13, 0.26)
    rgh_silv = np.clip(0.26 - (luma - 0.35) * 0.18, 0.14, 0.28)
    rgh_arr = (
        rgh_gold * gold_m
        + rgh_silv * silver_m
        + 0.08 * gem_m
        + 0.10 * onyx_m
        + 0.42 * crevice_m
    )
    rgh_arr = np.clip(rgh_arr, 0.07, 0.52)

    # Replace Roughness & Metallic links with our crisp calibrated maps (preserving Normal Map & Base Color!)
    for sname in ("Metallic", "Roughness"):
        for lnk in list(bsdf.inputs[sname].links):
            nt.links.remove(lnk)

    # Pack as crisp 512x512 Non-Color maps
    tm = nt.nodes.new("ShaderNodeTexImage")
    tm.image = _load_packed_image(
        f"tex_p8_{sku}_met",
        Image.fromarray((met_arr * 255.0).astype(np.uint8), "L").resize((512, 512), Image.Resampling.LANCZOS),
        "Non-Color",
        use_jpeg=True,
    )
    nt.links.new(tm.outputs["Color"], bsdf.inputs["Metallic"])

    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = _load_packed_image(
        f"tex_p8_{sku}_rgh",
        Image.fromarray((rgh_arr * 255.0).astype(np.uint8), "L").resize((512, 512), Image.Resampling.LANCZOS),
        "Non-Color",
        use_jpeg=True,
    )
    nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])


def _upgrade_aux_materials(obj, sku_seed):
    """Upgrade companion hardware/bail/gem materials (FM_Gold, FM_Silver, FM_SilverSatin, gems) to gleaming micro-PBR."""
    mats = obj.data.materials
    for i, m in enumerate(list(mats)):
        if not m:
            continue
        nm = m.name
        if nm.startswith("FM_J_") and nm.endswith("_Face"):
            continue
        if "Gold" in nm:
            mats[i] = _make_micro_metal(nm, (0.95, 0.78, 0.34), metallic=0.97, roughness=0.14, seed=sku_seed + 11)
        elif "SilverSatin" in nm or "Silver" in nm:
            mats[i] = _make_micro_metal(nm, (0.91, 0.92, 0.94), metallic=0.97, roughness=0.14, seed=sku_seed + 23)
        elif "Emerald" in nm or "Malachite" in nm or "Turquoise" in nm:
            mats[i] = _make_gem_mat(nm, (0.08, 0.62, 0.52), seed=sku_seed + 37)
        elif "Sapphire" in nm:
            mats[i] = _make_gem_mat(nm, (0.08, 0.22, 0.78), seed=sku_seed + 41)


def rebuild_pendant_or_keychain(task, add_chain=False, chain_cfg=(0.90, 0.56, 0.00050), idx=0):
    sku = task["fname"]
    is_onyx = sku in ONYX_SKUS
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    main_obj = join_objects(objs, name=f"FM_{sku}_Body") if len(objs) > 1 else objs[0]

    # 1. Recalibrate FM_J_<SKU>_Face & companion hardware materials
    for m in main_obj.data.materials:
        if m and m.name.startswith("FM_J_") and m.name.endswith("_Face"):
            _recalibrate_jewel_face(m, sku, is_onyx=is_onyx)
    _upgrade_aux_materials(main_obj, 1000 + idx * 97)

    parts = [main_obj]

    # 2. Add fine braided sterling silver V-chain rising from top bail eyelet if pendant
    if add_chain:
        coords = [main_obj.matrix_world @ v.co for v in main_obj.data.vertices]
        xs = [c.x for c in coords]
        ys = [c.y for c in coords]
        zs = [c.z for c in coords]
        z_lo, z_hi = min(zs), max(zs)
        h_p = max(z_hi - z_lo, 1e-4)
        # Find exact top bail center (top 8% of vertices)
        top_pts = [c for c in coords if c.z >= z_hi - h_p * 0.08]
        cx = float(np.mean([c.x for c in top_pts])) if top_pts else 0.5 * (min(xs) + max(xs))
        cy = float(np.mean([c.y for c in top_pts])) if top_pts else 0.5 * (min(ys) + max(ys))
        # Bail eyelet sits ~3.5% below top apex
        z_eye = z_hi - h_p * 0.042

        ch_h_ratio, ch_w_ratio, ch_rad = chain_cfg
        ch_h = h_p * ch_h_ratio
        ch_half_w = h_p * ch_w_ratio * 0.5
        # Scale chain thickness proportionally to pendant height so it matches delicate real photo chain
        rad = max(0.00038, h_p * 0.0115)

        mat_ch = _make_micro_metal(
            f"FM_{sku}_SilverChain",
            (0.92, 0.93, 0.95),
            metallic=0.97,
            roughness=0.14,
            seed=2000 + idx * 31,
            normal_str=0.12,
        )
        bm_l = build_rope_chain((cx - rad * 1.1, cy, z_eye), (cx - ch_half_w, cy, z_eye + ch_h), radius=rad, turns=22, steps=88)
        bm_r = build_rope_chain((cx + rad * 1.1, cy, z_eye), (cx + ch_half_w, cy, z_eye + ch_h), radius=rad, turns=22, steps=88)
        ch_l = new_mesh_obj(f"{sku}_ChainL", bm_l, mat=mat_ch, smooth=True, box_uv_scale=45.0)
        ch_r = new_mesh_obj(f"{sku}_ChainR", bm_r, mat=mat_ch, smooth=True, box_uv_scale=45.0)
        parts.extend([ch_l, ch_r])

    _unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    out_glb = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_gold_sphere_jewel(task, idx=0):
    """Brighten darkened lower 24K gold hemisphere on C015-G and CK015-G."""
    sku = task["fname"]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj = join_objects(objs, name=f"FM_{sku}") if len(objs) > 1 else objs[0]

    def lin2srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)

    def srgb2lin(x):
        return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

    for m in obj.data.materials:
        if not m or not m.use_nodes:
            continue
        if m.name.startswith("FM_PBR_"):
            nt = m.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            col_img = _find_input_image(bsdf, "Base Color") if bsdf else None
            if col_img:
                w, h = col_img.size
                px = np.array(col_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
                srgb = np.clip(lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
                luma = 0.2126 * srgb[:, :, 0] + 0.7152 * srgb[:, :, 1] + 0.0722 * srgb[:, :, 2]
                # Lift dark lower bronze-gold into bright luminous champagne-24K yellow gold (not orange!)
                lift = np.clip(np.power(np.clip(luma, 0.05, 1.0), 0.68) / np.maximum(luma, 0.05), 1.0, 1.85)
                out = np.stack([
                    np.clip(srgb[:, :, 0] * lift * 1.02, 0.06, 0.98),
                    np.clip(srgb[:, :, 1] * lift * 1.08, 0.05, 0.95),
                    np.clip(srgb[:, :, 2] * lift * 0.96 + 0.04 * (luma > 0.20), 0.03, 0.72),
                ], axis=-1)
                px[:, :, :3] = srgb2lin(out)
                col_img.pixels[:] = px.ravel()
                col_img.pack()
        elif "Silver" in m.name or "Hardware" in m.name:
            idx_m = list(obj.data.materials).index(m)
            obj.data.materials[idx_m] = _make_micro_metal(m.name, (0.92, 0.93, 0.95), metallic=0.97, roughness=0.14, seed=4000 + idx)
        elif "Bail" in m.name or "Gold" in m.name:
            idx_m = list(obj.data.materials).index(m)
            obj.data.materials[idx_m] = _make_micro_metal(m.name, (0.95, 0.78, 0.34), metallic=0.97, roughness=0.14, seed=4100 + idx)

    out_glb = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_sterling_chain(task, idx=0):
    """Weld split vertices (C522-1-1) & polish C521-1 / C522-1-1 to gleaming bright sterling silver."""
    sku = task["fname"]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj = join_objects(objs, name=f"FM_{sku}") if len(objs) > 1 else objs[0]

    # Weld split vertices cleanly & ensure smooth normals
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.00012)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    for p in obj.data.polygons:
        p.use_smooth = True

    # Preserve exact live dimensions (chains are displayed as a 10cm hanging V-shape, not 1cm!)
    coords = [obj.matrix_world @ v.co for v in obj.data.vertices]
    zs = [c.z for c in coords]
    xs = [c.x for c in coords]
    ys = [c.y for c in coords]
    live_dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round(max((max(ys) - min(ys)) * 100.0, 0.5), 2),
    }

    mat_name = obj.data.materials[0].name if obj.data.materials else f"FM_PBR_{sku}"
    mat = _make_micro_metal(mat_name, (0.93, 0.94, 0.96), metallic=0.97, roughness=0.13, seed=5000 + idx * 17, normal_str=0.14)
    obj.data.materials.clear()
    obj.data.materials.append(mat)

    out_glb = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out_glb, live_dims_cm, preserve_aspect=True)
    return out_glb


def render_quick_preview(glb_fp, out_png):
    reset_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = 256
    scene.render.resolution_y = 256
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.78, 0.78, 0.78, 1.0)
    bg.inputs["Strength"].default_value = 0.90
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    for name, loc, energy, size in [
        ("Key", (1.8, -2.6, 2.2), 145.0, 1.8),
        ("Fill", (-2.2, -1.8, 1.4), 70.0, 2.2),
        ("Rim", (0.2, 2.5, 2.0), 75.0, 1.6),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 65
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co

    bpy.ops.import_scene.gltf(filepath=glb_fp)
    ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in ms:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
            mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)
    size = mx - mn
    ctr = (mn + mx) * 0.5
    fov_v = 2.0 * math.atan(18.0 / 65.0)
    dist = max((size.z * 0.5) / math.tan(fov_v * 0.5) * 1.24, (size.x * 0.5) / math.tan(fov_v * 0.5) * 1.24, 0.06) + size.y * 0.55
    el = math.radians(4.0)
    loc = ctr + Vector((0.0, -dist * math.cos(el), dist * math.sin(el)))
    co.location = loc
    co.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
    co.data.clip_start = max(0.001, dist * 0.02)
    co.data.clip_end = max(10.0, dist * 20.0)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("jewellery")}
    rebuilt = []

    idx = 0
    for sku in PENDANTS_OVAL + PENDANTS_ONYX:
        if sku in tasks:
            out = rebuild_pendant_or_keychain(tasks[sku], add_chain=True, chain_cfg=(0.90, 0.56, 0.00050), idx=idx)
            rebuilt.append((sku, tasks[sku]["ref_photo"], out))
            idx += 1
            print(f"[{idx:02d}] Pendant+Chain {sku} -> {os.path.getsize(out)//1024} KB", flush=True)

    for sku, cfg in PENDANTS_OTHER_CHAIN.items():
        if sku in tasks:
            out = rebuild_pendant_or_keychain(tasks[sku], add_chain=True, chain_cfg=cfg, idx=idx)
            rebuilt.append((sku, tasks[sku]["ref_photo"], out))
            idx += 1
            print(f"[{idx:02d}] Pendant+Chain {sku} -> {os.path.getsize(out)//1024} KB", flush=True)

    for sku in KEYCHAINS_NB3:
        if sku in tasks:
            out = rebuild_pendant_or_keychain(tasks[sku], add_chain=False, idx=idx)
            rebuilt.append((sku, tasks[sku]["ref_photo"], out))
            idx += 1
            print(f"[{idx:02d}] Keychain/NoChain {sku} -> {os.path.getsize(out)//1024} KB", flush=True)

    for sku in GOLD_SPHERE_JEWELS:
        if sku in tasks:
            out = rebuild_gold_sphere_jewel(tasks[sku], idx=idx)
            rebuilt.append((sku, tasks[sku]["ref_photo"], out))
            idx += 1
            print(f"[{idx:02d}] GoldSphere {sku} -> {os.path.getsize(out)//1024} KB", flush=True)

    for sku in CHAINS_ONLY:
        if sku in tasks:
            out = rebuild_sterling_chain(tasks[sku], idx=idx)
            rebuilt.append((sku, tasks[sku]["ref_photo"], out))
            idx += 1
            print(f"[{idx:02d}] SterlingChain {sku} -> {os.path.getsize(out)//1024} KB", flush=True)

    # Render representative visual verification sheet (16 diverse SKUs across all 4 groups!)
    sample_skus = [
        "C006", "C004", "C008", "C014",
        "C026", "C027", "C018", "C120",
        "C021", "C022", "C024", "CK014",
        "CK06", "CK026", "C015-G", "C522-1-1",
    ]
    by_sku = {s: (ref, glb) for s, ref, glb in rebuilt}
    W_T, H_T, HDR = 240, 240, 22
    COL_W, ROW_H = W_T * 2 + 6, H_T + HDR + 6
    canvas = Image.new("RGB", (COL_W * 2 + 12, ROW_H * ((len(sample_skus) + 1) // 2) + 12), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for j, sku in enumerate(sample_skus):
        ref, glb = by_sku[sku]
        png = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_quick_preview(glb, png)
        ox, oy = 6 + (j % 2) * (COL_W + 6), 6 + (j // 2) * ROW_H
        draw.rectangle([ox, oy, ox + COL_W - 2, oy + HDR], fill=(40, 36, 30))
        draw.text((ox + 5, oy + 4), f"PASS 8 AFTER: jewellery/{sku}", fill=(245, 215, 125))
        if ref and os.path.exists(ref):
            im_r = Image.open(ref).convert("RGB")
            im_r.thumbnail((W_T, H_T))
            bg = Image.new("RGB", (W_T, H_T), (242, 242, 242))
            bg.paste(im_r, ((W_T - im_r.width) // 2, (H_T - im_r.height) // 2))
            canvas.paste(bg, (ox, oy + HDR))
        im_g = Image.open(png).convert("RGBA")
        bg2 = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg2.alpha_composite(im_g.resize((W_T, H_T)))
        canvas.paste(bg2.convert("RGB"), (ox + W_T + 4, oy + HDR))
    sheet = os.path.join(CMP_DIR, "pass8_jewellery_sheet.png")
    canvas.save(sheet)
    print(f"DONE: Rebuilt {len(rebuilt)} jewellery SKUs! Verification sheet -> {sheet}", flush=True)


if __name__ == "__main__":
    main()
