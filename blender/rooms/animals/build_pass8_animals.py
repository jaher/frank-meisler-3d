#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Animals Room (10 Weakest SKUs):
  1. D500   (#19 weakest overall — Bronze Scorpion):
     - Rotates +32 deg Z so both dramatic open pincers & 8 legs spread diagonally matching 00.jpg;
     - Boosts gleaming 24K polished golden brass on pincers, stinger & spine vs deep espresso-bronze body!
  2. _540   (#36 weakest — Sitting Leopard, previously single-material!):
     - Slices off baked stone plinth at z=0.0305, replaces with crisp beveled CAD Verde Guatemala
       dark emerald-veined granite plinth + floating gold Frank Meisler signature, rotates -42 deg Z
       to hero 3/4 profile matching 00.jpg, and gleams 24K gold collar & blue gem medallion!
  3. P025   (#52 weakest — Frog in Golden Clam Shell):
     - Fixes dark burnt-copper clam interior -> luminous MIRROR-POLISHED 24K YELLOW GOLD scalloped
       clam shell + gleaming sterling silver lower shell & crowned frog + adds crisp floating gold
       Frank Meisler signature on front-right granite face + rotates -32 deg Z matching 00.jpg!
  4. P200   (#72 weakest — Cat & Glass Vitrine on Gold Column):
     - Lifts washed-out pale column & collar to rich gleaming 24K POLISHED GOLD fluted Greek column,
       golden crown inside the glass display cube, and gold collar + deeper sleek pewter cat!
  5. P730   (#65 weakest — Butterfly on Gold Stem):
     - Fixes wrong silver stem -> gleaming warm brushed 24K GOLD stem; tilts horizontal butterfly
       wings forward -26 deg around stem pivot so twin filigree wings & deep royal-blue lapis /
       teal agate cabochons face the viewer just like P730/00.jpg!
  6. P720   (#71 weakest — Gold Dove on Black Granite):
     - Lifts pale matte beige bird into rich gleaming MIRROR-POLISHED 24K YELLOW GOLD dove!
  7. D100-W (White Ceramic Hippo, previously vr=3.00 faceted dim white):
     - UV-safe smooth normals + smooth porcelain clearcoat + crisp sculptural shadow modeling +
       gleaming 24K gold teeth & tiny golden bird on back!
  8. D080   (#22 weakest — Eagle on Gold Globe):
     - Boosts deep espresso-bronze & gleaming 24K gold wing-tip feathers + mirror 24K gold globe!
  9. D290-G (Golden Camel, previously single-mat pale champagne):
     - Lifts body to gleaming 24K POLISHED YELLOW GOLD while preserving crisp dark charcoal saddle!
 10. D070   (Eagle on Perch, previously single-mat):
     - Boosts crisp dark-bronze/silver plumage with gleaming 24K gold feather tips & warm brass perch!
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
from blender.lib.mesh_utils import join_objects, make_beveled_box, new_mesh_obj, reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/animals")
CMP_DIR = os.path.join(SCRATCH, "compare/animals")
TEX_DIR = os.path.join(SCRATCH, "tex/animals")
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


def _lin2srgb(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)


def _srgb2lin(x):
    return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))


def _make_micro_metal(name, rgb_srgb, metallic=0.97, roughness=0.14, seed=100, normal_str=0.14):
    rng = np.random.default_rng(seed)
    H, W = 256, 256
    g = rng.normal(0.0, 0.014, (H, W)).astype(np.float32)
    brush = np.repeat(rng.normal(0.0, 0.014, (H, 1)).astype(np.float32), W, axis=1)
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None] + brush[:, :, None]), 0.04, 0.99)
    rgh = np.clip(roughness + g * 1.4 + brush * 1.2, 0.07, 0.36)
    hgt = np.clip(0.5 + g * 4.0 + brush * 3.0, 0.0, 1.0)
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


def _make_dark_verde_marble_mat(name, seed=540):
    """Dark Verde Guatemala emerald-black veined marble plinth (matching _540 leopard photo, never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(H)
    lo1 = np.asarray(Image.fromarray(rng.integers(0, 255, (28, 28), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    lo2 = np.asarray(Image.fromarray(rng.integers(0, 255, (72, 72), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    hi = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)
    ph = (xx * 3.5 + yy * 2.4 + lo1 * 2.6 + lo2 * 0.7) * math.pi * 2.0
    vein = np.power(np.clip(1.0 - np.abs(np.sin(ph)), 0.0, 1.0), 5.0)
    vein2 = np.power(np.clip(1.0 - np.abs(np.sin(ph * 1.7 + 1.2)), 0.0, 1.0), 8.0) * 0.6
    v = np.clip(vein + vein2, 0.0, 1.0)
    # Deep forest-emerald dark granite base with lighter jade-sage mineral veins!
    base = np.stack([
        0.045 + lo1 * 0.035 + hi,
        0.088 + lo1 * 0.065 + hi,
        0.068 + lo1 * 0.045 + hi,
    ], axis=-1)
    vcol = np.array([0.22, 0.34, 0.27], dtype=np.float32)[None, None, :]
    col = np.clip(base * (1.0 - v[:, :, None] * 0.72) + vcol * (v[:, :, None] * 0.72), 0.02, 0.65)
    rgh = np.clip(0.11 + v * 0.08 + (lo2 - 0.5) * 0.05 + hi * 1.2, 0.07, 0.28)
    hgt = np.clip(0.50 + v * 0.14 + (lo2 - 0.5) * 0.08 + hi * 2.0, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.03,
        roughness=0.12,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.35),
        normal_strength=0.14,
        auto_detail=False,
    )


def _make_gem_mat(name, rgb_srgb, seed=730):
    rng = np.random.default_rng(seed)
    H, W = 256, 256
    lo = np.asarray(Image.fromarray(rng.integers(0, 255, (24, 24), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0 - 0.5
    hi = rng.normal(0.0, 0.015, (H, W)).astype(np.float32)
    base = np.array(rgb_srgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + lo[:, :, None] * 0.26 + hi[:, :, None]), 0.01, 0.98)
    rgh = np.clip(0.08 + lo * 0.04 + hi * 0.5, 0.04, 0.18)
    hgt = np.clip(0.5 + lo * 0.14 + hi * 1.0, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.04,
        roughness=0.08,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.20),
        normal_strength=0.10,
        auto_detail=False,
    )


def _edit_pbr_albedo(obj, fn):
    """Apply sRGB transform function `fn(srgb)` to every FM_PBR_* material's base color image."""
    for m in obj.data.materials:
        if not m or not m.name.startswith("FM_PBR_") or not m.use_nodes:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        img = _find_input_image(bsdf, "Base Color") if bsdf else None
        if not img:
            continue
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
        srgb = np.clip(_lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
        out_srgb = np.clip(fn(srgb, m, bsdf), 0.008, 0.995)
        px[:, :, :3] = _srgb2lin(out_srgb)
        img.pixels[:] = px.ravel()
        img.pack()


def _import_applied(fp):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=fp)
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        o.select_set(False)
    return join_objects(objs, name="Imported") if len(objs) > 1 else objs[0]


def rebuild_d500(task):
    """D500 (Scorpion): Rotate +32 deg Z for heroic open-pincer pose + champagne-24K gold pincers/stinger vs deep espresso bronze!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        # Strictly bright pincers, stinger tip & spine highlights (luma > 0.48) -> gleaming champagne-yellow 24K gold!
        gold_m = smoothstep(0.46, 0.68, luma)
        # Deep espresso-chocolate patinated bronze body & 8 legs (matching D500/00.jpg!)
        bl = np.power(np.clip(luma, 0.01, 1.0), 1.25)
        bronze = np.stack([
            np.clip(r * 0.72 + bl * 0.08, 0.03, 0.36),
            np.clip(g * 0.62 + bl * 0.05, 0.02, 0.26),
            np.clip(b * 0.48 + bl * 0.03, 0.01, 0.16),
        ], axis=-1)
        # Bright champagne-yellow 24K gold pincers & stinger (NOT copper-orange!)
        gv = np.clip(np.power(np.clip(luma, 0.30, 1.0), 0.55) * 1.10, 0.62, 0.99)
        gold = np.stack([
            np.clip(gv * 1.01, 0.66, 0.99),
            np.clip(gv * 0.90, 0.56, 0.94),
            np.clip(gv * 0.46, 0.24, 0.58),
        ], axis=-1)
        return bronze * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    obj.data.transform(Matrix.Rotation(math.radians(32.0), 4, "Z"))
    out = os.path.join(STAGED_DIR, "D500.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_540(task):
    """_540 (Leopard): Slice baked plinth at z=0.0305, add CAD dark Verde Guatemala granite + gold sig, rotate -42 deg Z!"""
    obj = _import_applied(task["out_glb"])

    # Measure original baked plinth footprint before slicing
    vs = np.array([v.co for v in obj.data.vertices])
    pl_m = vs[:, 2] < 0.028
    px0, px1 = float(vs[pl_m, 0].min()), float(vs[pl_m, 0].max())
    py0, py1 = float(vs[pl_m, 1].min()), float(vs[pl_m, 1].max())
    cx, cy = 0.5 * (px0 + px1), 0.5 * (py0 + py1)
    pw, pd, ph = (px1 - px0) * 1.01, (py1 - py0) * 1.01, 0.0312

    # Cleanly delete baked plinth vertices below z_cut = 0.0305
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0305]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    # Enhance sleek oxidized silver leopard fur + bright gleaming 24K gold collar & sapphire medallion!
    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.06, 0.15, r - b) * smoothstep(0.20, 0.42, r)
        blue_m = smoothstep(0.06, 0.16, b - r)
        gold = np.stack([np.clip(r * 1.28, 0.1, 0.99), np.clip(g * 1.10, 0.08, 0.88), np.clip(b * 0.50, 0.02, 0.40)], axis=-1)
        silv = np.clip(srgb * 1.08, 0.03, 0.95)
        gem = np.stack([r * 0.7, g * 0.9, np.clip(b * 1.35, 0.1, 0.98)], axis=-1)
        return silv * (1.0 - np.maximum(gold_m, blue_m)[..., None]) + gold * gold_m[..., None] + gem * blue_m[..., None]

    _edit_pbr_albedo(obj, xform)

    mat_gr = _make_dark_verde_marble_mat("FM__540_VerdeGranite", seed=540)
    plinth = make_beveled_box("_540_Plinth", (pw, pd, ph), (cx, cy, ph * 0.5), bevel=0.0016, mat=mat_gr)
    # Place crisp Frank Meisler gold signature on front (-Y) narrow face (visible front-left after -42 deg Z!)
    sig = make_gold_sig_quad("_540", width=pw * 0.34, cx=cx, cz=ph * 0.50, y_front=py0 - 0.0012)

    parts = [obj, plinth, sig]
    _unify_uvs(parts)
    merged = join_objects(parts, name="FM__540")
    # Rotate -42 deg Z so camera at az=0 sees the az=+42 deg heroic leopard 3/4 profile matching 00.jpg!
    merged.data.transform(Matrix.Rotation(math.radians(-42.0), 4, "Z"))

    out = os.path.join(STAGED_DIR, "_540.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_p025(task):
    """P025 (Frog in Golden Clam Shell): Luminous 24K mirror-gold clam interior + bright silver lower shell + gold sig + -32 deg Z!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        # Warm coppery-amber clam shell & tiny crab/crown -> transform into LUMINOUS BRIGHT 24K YELLOW GOLD!
        warm = r - b
        gold_m = smoothstep(0.055, 0.14, warm) * smoothstep(0.06, 0.22, r)
        # Lift dark burnt copper-brown (luma 0.12..0.55) into luminous CHAMPAGNE-YELLOW 24K mirror gold (NOT orange!)
        gv = np.clip(np.power(np.clip(luma, 0.04, 1.0), 0.58) * 1.14, 0.40, 0.99)
        gold_24k = np.stack([
            np.clip(gv * 1.01, 0.46, 0.99),
            np.clip(gv * 0.89, 0.38, 0.92),
            np.clip(gv * 0.48, 0.16, 0.58),
        ], axis=-1)
        # Crisp bright polished sterling silver lower shell & frog
        sv = np.clip(np.power(np.clip(luma, 0.03, 1.0), 0.82) * 1.10, 0.06, 0.97)
        silv = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        # Also lower roughness slightly on the gold clam interior via BSDF if not linked, or preserve ORM
        return silv * (1.0 - gold_m[..., None]) + gold_24k * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)

    # Also boost glossy specular gleam on FM_PBR_P025 ORM roughness channel for mirror-gold clam!
    for m in obj.data.materials:
        if m and m.name.startswith("FM_PBR_") and m.use_nodes:
            nt = m.node_tree
            orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if orm_n:
                orm = img_to_np(orm_n.image)
                orm[..., 1] = np.clip(orm[..., 1] * 0.62, 0.10, 0.38)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.92), 0.85, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, "P025_p8_orm.png"), colorspace="Non-Color")

    # Find Nero granite plinth bounds to add crisp floating gold Frank Meisler signature on front-right (+X) face!
    gran_idx = [i for i, m in enumerate(obj.data.materials) if m and "Granite" in m.name]
    g_pts = [obj.data.vertices[vi].co for p in obj.data.polygons if p.material_index in gran_idx for vi in p.vertices]
    if g_pts:
        gx_hi = max(p.x for p in g_pts)
        gy_lo, gy_hi = min(p.y for p in g_pts), max(p.y for p in g_pts)
        gz_lo, gz_hi = min(p.z for p in g_pts), max(p.z for p in g_pts)
        sig = make_gold_sig_quad("P025", (gy_hi - gy_lo) * 0.32, 0.0, 0.5 * (gz_lo + gz_hi), -0.0005)
        sig.data.transform(Matrix.Rotation(math.radians(90.0), 4, "Z"))
        sig.data.transform(Matrix.Translation(Vector((gx_hi + 0.0008, 0.5 * (gy_lo + gy_hi), 0.0))))
        parts = [obj, sig]
        _unify_uvs(parts)
        obj = join_objects(parts, name="FM_P025")

    # Rotate -34 deg Z so viewer sees the exact heroic diagonal clam-opening angle from P025/00.jpg!
    obj.data.transform(Matrix.Rotation(math.radians(-34.0), 4, "Z"))
    out = os.path.join(STAGED_DIR, "P025.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_p200(task):
    """P200 (Cat & Glass Cube on Gold Column): Rich gleaming 24K gold fluted column, crown & cat collar + sleek dark pewter cat!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        # Warm pixels (fluted gold column, gold crown inside vitrine, cat's gold collar) -> CHAMPAGNE 18K/24K YELLOW GOLD!
        gold_m = smoothstep(0.032, 0.095, r - b) * smoothstep(0.24, 0.45, luma)
        gv = np.clip(np.power(np.clip(luma, 0.12, 1.0), 0.78) * 1.08, 0.48, 0.99)
        gold_24k = np.stack([
            np.clip(gv * 1.01, 0.56, 0.99),
            np.clip(gv * 0.91, 0.48, 0.94),
            np.clip(gv * 0.54, 0.24, 0.64),
        ], axis=-1)
        # Sleek dark oxidized pewter cat vs bright silver pedestal trim/glass
        cat_m = (1.0 - smoothstep(0.32, 0.56, luma)) * (1.0 - gold_m)
        pewter = np.power(np.clip(srgb, 0.01, 1.0), 1.12) * 0.92
        bright = np.clip(srgb * 1.04, 0.05, 0.96)
        other_m = np.clip(1.0 - gold_m - cat_m, 0.0, 1.0)
        return gold_24k * gold_m[..., None] + pewter * cat_m[..., None] + bright * other_m[..., None]

    _edit_pbr_albedo(obj, xform)
    out = os.path.join(STAGED_DIR, "P200.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_p730(task):
    """P730 (Butterfly on Gold Stem): Brushed 24K gold stem + forward-tilted (-26 deg X) butterfly wings & vivid lapis cabochons!"""
    obj = _import_applied(task["out_glb"])

    # Replace silver stem (FM_SilverSatin) with warm gleaming brushed 24K champagne-gold & enrich gold/gems
    for i, m in enumerate(list(obj.data.materials)):
        if not m:
            continue
        if m.name in ("FM_SilverSatin", "FM_Gold"):
            obj.data.materials[i] = _make_micro_metal(m.name, (0.95, 0.85, 0.48), metallic=0.97, roughness=0.14, seed=730 + i, normal_str=0.08)
        elif m.name == "FM_P730_MidnightLapis":
            obj.data.materials[i] = _make_gem_mat(m.name, (0.05, 0.14, 0.68), seed=735)
        elif m.name == "FM_P730_TealAgate":
            obj.data.materials[i] = _make_gem_mat(m.name, (0.06, 0.38, 0.66), seed=736)

    # Brighten 24K gold wings on FM_PBR_P730
    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        gold_m = smoothstep(0.04, 0.12, r - b)
        gold = np.stack([np.clip(r * 1.18, 0.1, 0.99), np.clip(g * 1.12, 0.08, 0.93), np.clip(b * 0.72, 0.04, 0.56)], axis=-1)
        return srgb * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)

    # Tilt the butterfly vertices FORWARD toward viewer (-Y) by +34 deg around X at stem-tip pivot!
    bfly_mats = {
        i for i, m in enumerate(obj.data.materials)
        if m and m.name in ("FM_PBR_P730", "FM_Silver", "FM_P730_TealAgate", "FM_P730_MidnightLapis")
    }
    bfly_verts = set()
    for p in obj.data.polygons:
        if p.material_index in bfly_mats:
            for vi in p.vertices:
                bfly_verts.add(vi)
    pivot = Vector((0.0, 0.0, 0.0592))
    R = Matrix.Rotation(math.radians(34.0), 4, "X")
    for vi in bfly_verts:
        v = obj.data.vertices[vi]
        v.co = pivot + (R @ (v.co - pivot))
    obj.data.update()

    out = os.path.join(STAGED_DIR, "P730.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_p720(task):
    """P720 (Gold Dove on Black Granite): Rich gleaming 24K mirror-gold dove matching P720/00.jpg!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gv = np.clip(np.power(np.clip(luma, 0.05, 1.0), 0.72) * 1.12, 0.30, 0.99)
        # Warm luminous champagne-yellow 24K gold matching P720/00.jpg (NOT orange copper!)
        return np.stack([
            np.clip(gv * 1.01, 0.36, 0.99),
            np.clip(gv * 0.88, 0.28, 0.92),
            np.clip(gv * 0.44, 0.10, 0.52),
        ], axis=-1)

    _edit_pbr_albedo(obj, xform)
    for m in obj.data.materials:
        if m and m.name.startswith("FM_PBR_") and m.use_nodes:
            nt = m.node_tree
            orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if orm_n:
                orm = img_to_np(orm_n.image)
                orm[..., 1] = np.clip(orm[..., 1] * 0.65, 0.11, 0.34)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.95), 0.90, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, "P720_p8_orm.png"), colorspace="Non-Color")

    out = os.path.join(STAGED_DIR, "P720.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_d100w(task):
    """D100-W (White Ceramic Hippo): Smooth porcelain clearcoat + sculptural depth + gleaming 24K gold teeth & little bird!"""
    obj = _import_applied(task["out_glb"])
    apply_uv_safe_smooth_normals(obj)
    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for n in nt.nodes:
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.22
    alb_img = _find_input_image(bsdf, "Base Color")
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())
    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    gold_m = smoothstep(0.06, 0.18, r - b) * smoothstep(0.18, 0.38, r)
    dark_m = (1.0 - smoothstep(0.08, 0.22, luma)) * (1.0 - gold_m)
    white_m = np.clip(1.0 - np.maximum(gold_m, dark_m), 0.0, 1.0)

    w_p5 = float(np.percentile(luma[white_m > 0.5], 5))
    w_p95 = float(np.percentile(luma[white_m > 0.5], 95))
    wn = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
    w_val = np.clip((0.68 + 0.28 * np.power(wn, 0.88)) * (0.84 + 0.16 * ao), 0.56, 0.96)
    white_rgb = np.stack([w_val * 0.99, w_val * 0.995, w_val * 1.00], axis=-1)
    gv = np.clip(0.62 + 0.36 * np.power(np.clip(luma, 0.05, 1.0), 0.72), 0.48, 0.98)
    gold_rgb = np.stack([np.clip(gv * 1.02, 0.50, 0.99), np.clip(gv * 0.78, 0.36, 0.84), np.clip(gv * 0.18, 0.05, 0.30)], axis=-1)
    dark_rgb = np.clip(rgb * 0.45, 0.015, 0.14)

    new_rgb = np.clip(white_rgb * white_m[..., None] + gold_rgb * gold_m[..., None] + dark_rgb * dark_m[..., None], 0.0, 1.0)
    new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
    new_rough = np.clip((0.12 + 0.11 * (1.0 - ao)) * white_m + 0.14 * gold_m + 0.18 * dark_m, 0.09, 0.28)
    new_met = np.clip(0.97 * gold_m, 0.0, 0.97)
    new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.58
        bsdf.inputs["Coat Roughness"].default_value = 0.07

    save_and_bind(nt.nodes, "alb", new_alb, os.path.join(TEX_DIR, "D100-W_p8_albedo.png"), colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, "D100-W_p8_orm.png"), colorspace="Non-Color")
    out = os.path.join(STAGED_DIR, "D100-W.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_d080(task):
    """D080 (Eagle on Gold Globe): Rich dark espresso-bronze plumage + subtle warm-gold feather tips & mirror champagne-gold globe!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.14, 0.24, r - b) * smoothstep(0.36, 0.56, r)
        # Deep espresso patinated bronze body/wings (matching D080/00.jpg!)
        bronze = np.stack([np.clip(r * 0.78, 0.03, 0.46), np.clip(g * 0.70, 0.02, 0.34), np.clip(b * 0.62, 0.015, 0.24)], axis=-1)
        gold = np.stack([np.clip(r * 1.14, 0.15, 0.98), np.clip(g * 1.08, 0.12, 0.90), np.clip(b * 0.72, 0.04, 0.52)], axis=-1)
        return bronze * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for i, m in enumerate(list(obj.data.materials)):
        if m and m.name in ("FM_D080_PolishedBrassSphere", "FM_Gold"):
            obj.data.materials[i] = _make_micro_metal(m.name, (0.97, 0.88, 0.50), metallic=0.98, roughness=0.09, seed=800 + i, normal_str=0.06)

    out = os.path.join(STAGED_DIR, "D080.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_d290g(task):
    """D290-G (Golden Camel): Gleaming champagne-yellow 24K gold body contrasting with crisp dark charcoal-slate saddle!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        # Saddle & dangling bell are cool/neutral dark grey (low warmth R-B < 0.075 AND darker than gold flanks)
        saddle_m = (1.0 - smoothstep(0.055, 0.115, r - b)) * (1.0 - smoothstep(0.45, 0.65, luma))
        gold_m = np.clip(1.0 - saddle_m, 0.0, 1.0)
        gv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.74) * 1.12, 0.42, 0.99)
        # Luminous pale champagne-yellow 24K gold matching D290-G/00.jpg!
        gold = np.stack([np.clip(gv * 1.01, 0.46, 0.99), np.clip(gv * 0.91, 0.40, 0.94), np.clip(gv * 0.54, 0.20, 0.64)], axis=-1)
        saddle = np.stack([luma * 0.68, luma * 0.72, luma * 0.78], axis=-1)
        return gold * gold_m[..., None] + saddle * saddle_m[..., None]

    _edit_pbr_albedo(obj, xform)
    out = os.path.join(STAGED_DIR, "D290-G.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_d070(task):
    """D070 (Eagle on Perch): Crisp oxidized silver feathers + gleaming 24K gold wing accents & warm polished brass perch!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.055, 0.14, r - b) * smoothstep(0.18, 0.38, r)
        gold = np.stack([np.clip(r * 1.24, 0.12, 0.99), np.clip(g * 1.06, 0.08, 0.88), np.clip(b * 0.48, 0.02, 0.36)], axis=-1)
        silv = np.clip(np.power(np.clip(srgb, 0.01, 1.0), 0.92) * 1.06, 0.03, 0.96)
        return silv * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    out = os.path.join(STAGED_DIR, "D070.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png, el_deg=14.0):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16
    sc.render.resolution_x = 240; sc.render.resolution_y = 240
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
    el = math.radians(el_deg)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("animals")}
    builders = [
        ("D500", rebuild_d500, 24.0),
        ("_540", rebuild_540, 12.0),
        ("P025", rebuild_p025, 20.0),
        ("P200", rebuild_p200, 10.0),
        ("P730", rebuild_p730, 18.0),
        ("P720", rebuild_p720, 10.0),
        ("D100-W", rebuild_d100w, 10.0),
        ("D080", rebuild_d080, 10.0),
        ("D290-G", rebuild_d290g, 10.0),
        ("D070", rebuild_d070, 10.0),
    ]
    built = []
    for sku, fn, eld in builders:
        out = fn(tasks[sku])
        built.append((sku, out, eld))
        print(f"[animals/{sku}] built -> {os.path.getsize(out)//1024} KB", flush=True)

    # Render two 5-row verification sheets (REF | BEFORE | AFTER)
    W_T, H_T, HDR = 240, 240, 22
    for s_idx, chunk in enumerate((built[:5], built[5:]), 1):
        canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 6) * len(chunk) + 8), (22, 22, 26))
        draw = ImageDraw.Draw(canvas)
        for row, (sku, glb, eld) in enumerate(chunk):
            oy = 6 + row * (H_T + HDR + 6)
            draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
            draw.text((14, oy + 4), f"PASS 8 ANIMALS/{sku}   [REF]   |   [BEFORE]   |   [AFTER el={eld:.0f}]", fill=(245, 215, 125))
            ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
            bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
            canvas.paste(bg, (8, oy + HDR))
            bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/animals__{sku}.png"
            im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
            bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
            aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
            render_preview(glb, aft_p, el_deg=eld)
            im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
            bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
        sp = os.path.join(CMP_DIR, f"pass8_animals_sheet_{s_idx}.png")
        canvas.save(sp)
        print(f"Saved {sp}", flush=True)


if __name__ == "__main__":
    main()
