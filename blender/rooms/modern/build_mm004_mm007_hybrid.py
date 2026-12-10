"""
Pass 3 Hybrid Rebuilds for Modern Room:
  1. MM-004 (Concrete Quarter-Head): Replaces giant extruded back-cube with exact 9mm dark cast-bronze
     embossed scroll plaque (photo-sampled from MM-004/00.jpg with seamless band continuation behind
     the head) while preserving the sculpted porous concrete quarter-head (FM_PBR_MM-004 + POM).
  2. MM-007 (Golden Quarter-Mold): Adds the full real brushed-silver square column pedestal, turned
     24K brass conical collar, and matte-black steel support rod matching MM-007/02..04.jpg (36x8x8 cm),
     supporting the sculpted golden/silver quarter-mold (FM_PBR_MM-007 + POM).
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageFilter

from blender.lib.materials import (
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/modern"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass/compare/modern"
OUT_GLB = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass/staged/modern"
os.makedirs(OUT_CMP, exist_ok=True)
os.makedirs(OUT_GLB, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        # Always KEEP uv_layers[0] (glTF TEXCOORD_0) and remove any secondary layers!
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def srgb_to_lin(rgb):
    return tuple(pow(max(0.0, min(1.0, c)), 2.2) for c in rgb) + (1.0,)


def make_mm004_bronze_plaque_tex():
    """Crop MM-004/00.jpg bronze square plaque and cleanly fill the center occluded by the concrete head."""
    im = Image.open(os.path.join(REF_DIR, "MM-004/00.jpg")).convert("RGB")
    arr = np.asarray(im)
    # Find bounding box of dark square plaque against white background
    non_white = (arr.mean(axis=2) < 235)
    ys, xs = np.where(non_white)
    y0, y1 = int(ys.min()) + 4, int(ys.max()) - 4
    x0, x1 = int(xs.min()) + 4, int(xs.max()) - 4
    sq = im.crop((x0, y0, x1, y1)).resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(sq).copy()
    # The concrete half-face sits in columns ~35%..72%; clone matching horizontal bronze scroll bands
    # from the clean left strip (cols 100..350) & right strip (cols 740..920) smoothly across 355..735.
    left_band = a[:, 90:345, :]     # 255 px wide of clean filigree bands + horizontal dividers
    right_band = a[:, 755:935, :]   # 180 px wide
    # Stitch mirrored clean scroll texture into the occluded center region (345..755 = 410 px)
    patch = np.concatenate([left_band[:, ::-1, :], left_band[:, :155, :]], axis=1)  # 410 px
    # Smoothly cross-fade edges over 18 px
    blend = np.ones((1024, 410, 1), dtype=np.float32)
    blend[:, :18, 0] = np.linspace(0.0, 1.0, 18)
    blend[:, -18:, 0] = np.linspace(1.0, 0.0, 18)
    orig_mid = a[:, 345:755, :].astype(np.float32)
    a[:, 345:755, :] = np.clip(orig_mid * (1.0 - blend) + patch.astype(np.float32) * blend, 0, 255).astype(np.uint8)
    # Ensure border frame stays crisp dark bronze (top/bottom 5% untouched since patch copied same rows)
    clean_im = Image.fromarray(a, "RGB")
    gray = clean_im.convert("L")
    g = np.asarray(gray.resize((512, 512), Image.LANCZOS), dtype=np.float32) / 255.0
    # Dark oxidized recesses = rougher (0.58), raised golden-bronze scrollwork = satin-bright (0.24)
    rgh = np.clip(0.60 - g * 0.38, 0.20, 0.68)
    rgh_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    c_img = _load_packed_image("tex_mm004_plaque_col", clean_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_mm004_plaque_rgh", rgh_im, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image("tex_mm004_plaque_nrm", gray.resize((512, 512), Image.LANCZOS), strength=3.4)
    mat_front = _make_bsdf_mat(
        "FM_MM004_BronzePlaque",
        metallic=0.82,
        roughness=0.36,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=1.05,
        auto_detail=False,
    )
    mat_edge = _make_bsdf_mat(
        "FM_MM004_BronzeEdge",
        base_color=srgb_to_lin((0.16, 0.14, 0.11)),
        metallic=0.86,
        roughness=0.34,
        auto_detail=True,
    )
    return mat_front, mat_edge


def build_mm004():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/modern/MM-004.glb")
    head = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = head
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Extract strictly the protruding porous-concrete half-face (front of plate at y = -0.0512)
    y_cut = -0.0512
    bm = bmesh.new()
    bm.from_mesh(head.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    # Keep faces where at least 2 verts are strictly protruding in front of bronze plate & within head X-zone
    del_faces = []
    for f in bm.faces:
        front_cnt = sum(1 for v in f.verts if v.co.y < y_cut and -0.044 < v.co.x < 0.052)
        if front_cnt < 2:
            del_faces.append(f)
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    # Remove loose verts
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    # Slight relief amplification (1.55x forward projection from plate plane) to match MM-004/01.jpg deep concrete relief
    # and anchor back rim cleanly at y = -0.003 (embedded 1.5mm inside the bronze plaque front face at y = -0.0045)
    for v in bm.verts:
        proj = max(0.0, y_cut - v.co.y)
        v.co.y = -0.0030 - proj * 1.65
        # Scale concrete head slightly to match exact proportion inside the 16x16 cm bronze square (00.jpg: head is ~88% of plaque height)
        v.co.x = (v.co.x - 0.004) * 0.90 + 0.008
        v.co.z = (v.co.z - 0.080) * 0.90 + 0.080
    bm.to_mesh(head.data)
    bm.free()
    head.data.update()

    # Build exact 9 mm thin beveled dark cast-bronze square plaque (16.0 x 0.9 x 16.0 cm)
    mat_front, mat_edge = make_mm004_bronze_plaque_tex()
    W = 0.160
    H = 0.160
    D = 0.009
    backing = make_beveled_box("MM004_BronzeBody", (W, D, H), (0.0, 0.0, H * 0.5), bevel=0.0014, mat=mat_edge)

    # Crisp UV-mapped embossed front bronze face sitting flush at y = -D/2 - 0.0002
    bm_f = bmesh.new()
    y_f = -D * 0.5 - 0.0002
    inset = 0.0014
    v0 = bm_f.verts.new((-W * 0.5 + inset, y_f, inset))
    v1 = bm_f.verts.new(( W * 0.5 - inset, y_f, inset))
    v2 = bm_f.verts.new(( W * 0.5 - inset, y_f, H - inset))
    v3 = bm_f.verts.new((-W * 0.5 + inset, y_f, H - inset))
    face = bm_f.faces.new((v0, v1, v2, v3))
    uvl = bm_f.loops.layers.uv.verify()
    for lp, uv in zip(face.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uvl].uv = uv
    front_plate = new_mesh_obj("MM004_BronzeFront", bm_f, mat=mat_front, smooth=False, box_uv_scale=None)

    parts = [head, backing, front_plate]
    unify_uvs(parts)
    joined = join_objects(parts, name="FM_MM-004")

    ref_img = os.path.join(REF_DIR, "MM-004/00.jpg")
    render_verification_views(
        "MM-004", ref_img, os.path.join(OUT_CMP, "MM-004_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=5.0, alt_az_deg=44.0, alt_elev_deg=14.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_GLB, "MM-004.glb"),
        {"height": 16.0, "width": 16.0, "length": 6.0},
        preserve_aspect=True,
    )
    print("MM-004 hybrid built!")


def make_brushed_silver_mat():
    """Satin brushed anodized aluminum / sterling silver pedestal matching MM-007/02..04.jpg."""
    rng = np.random.default_rng(707)
    H, W = 512, 512
    # Vertical fine brushed micro-grain with subtle subtle studio sheen variation
    streaks = rng.normal(0.0, 1.0, (1, W)).astype(np.float32)
    fine = rng.normal(0.0, 0.35, (H, W)).astype(np.float32)
    grain = np.clip(0.5 + streaks * 0.09 + fine * 0.05, 0.0, 1.0)
    col = np.stack([
        np.clip(0.84 + (grain - 0.5) * 0.08, 0.72, 0.94),
        np.clip(0.85 + (grain - 0.5) * 0.08, 0.73, 0.95),
        np.clip(0.87 + (grain - 0.5) * 0.08, 0.75, 0.96),
    ], axis=-1)
    rgh = np.clip(0.22 + (grain - 0.5) * 0.14, 0.14, 0.34)
    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((grain * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.6))
    c_img = _load_packed_image("tex_mm007_ped_col", c_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_mm007_ped_rgh", r_im, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image("tex_mm007_ped_nrm", h_im, strength=0.65)
    return _make_bsdf_mat(
        "FM_MM007_BrushedSilverPedestal",
        metallic=0.92,
        roughness=0.23,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.35,
        auto_detail=False,
    )


def build_mm007():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/modern/MM-007.glb")
    mask = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = mask
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove old severed stubby stick (z < 0.0295) while preserving full golden/silver quarter-mold & FM_PBR_MM-007 UVs
    bm = bmesh.new()
    bm.from_mesh(mask.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0295]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zmin, zmax = min(zs), max(zs)
    h_cur = zmax - zmin
    # In MM-007/04.jpg (36 cm tall):
    #   pedestal = 18.6 cm (0.000..0.186)
    #   brass collar = 1.0 cm (0.186..0.196)
    #   black steel rod exposed = 5.8 cm (0.196..0.254)
    #   sculpted quarter-mold = 10.6 cm (0.254..0.360)
    target_mask_h = 0.124
    sc = target_mask_h / max(h_cur, 1e-4)
    # Socket where original rod entered bottom of mask was around x = +0.0175, y = 0.000
    x_rod = 0.0165
    y_rod = 0.000
    for v in bm.verts:
        v.co.x = (v.co.x - x_rod) * sc
        v.co.y = (v.co.y - y_rod) * sc
        v.co.z = 0.242 + (v.co.z - zmin) * sc
    bm.to_mesh(mask.data)
    bm.free()
    mask.data.update()

    # Pedestal: 7.4 x 7.4 x 18.6 cm crisp brushed silver square column
    mat_ped = make_brushed_silver_mat()
    mat_brass = _make_bsdf_mat(
        "FM_MM007_TurnedBrassCollar",
        base_color=srgb_to_lin((0.88, 0.72, 0.34)),
        metallic=0.96,
        roughness=0.18,
        auto_detail=True,
    )
    mat_rod = _make_bsdf_mat(
        "FM_MM007_BlackSteelRod",
        base_color=srgb_to_lin((0.12, 0.12, 0.13)),
        metallic=0.85,
        roughness=0.38,
        auto_detail=True,
    )

    ped = make_beveled_box("MM007_Pedestal", (0.074, 0.074, 0.186), (0.0, 0.0, 0.093), bevel=0.0014, mat=mat_ped)

    # Turned brass conical collar (lathe profile matching MM-007/04.jpg)
    bm_c = bmesh.new()
    prof = [
        (0.0135, 0.1855),
        (0.0135, 0.1872),
        (0.0115, 0.1885),
        (0.0082, 0.1930),
        (0.0052, 0.1960),
        (0.0032, 0.1965),
        (0.0024, 0.1965),
    ]
    segs = 32
    rings = []
    for r, z in prof:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm_c.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            bm_c.faces.new((rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]))
    collar = new_mesh_obj("MM007_BrassCollar", bm_c, mat=mat_brass, smooth=True, box_uv_scale=0.1)

    # Slender vertical black oxidized steel rod (piercing 1.2 cm solidly into bottom socket of quarter-mold)
    bm_r = bmesh.new()
    bmesh.ops.create_cone(
        bm_r, cap_ends=True, cap_tris=False, segments=24,
        radius1=0.0023, radius2=0.0023, depth=0.070,
        matrix=Matrix.Translation((0.0, 0.0, 0.194 + 0.035)),
    )
    rod = new_mesh_obj("MM007_SteelRod", bm_r, mat=mat_rod, smooth=True, box_uv_scale=0.1)

    parts = [mask, ped, collar, rod]
    unify_uvs(parts)
    joined = join_objects(parts, name="FM_MM-007")

    ref_img = os.path.join(REF_DIR, "MM-007/04.jpg")
    render_verification_views(
        "MM-007", ref_img, os.path.join(OUT_CMP, "MM-007_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=42.0, alt_elev_deg=14.0,
        samples=32, res=512, dist_mult=2.35,
    )
    normalize_and_export_glb(
        os.path.join(OUT_GLB, "MM-007.glb"),
        {"height": 36.0, "width": 8.0, "length": 8.0},
        preserve_aspect=True,
    )
    print("MM-007 hybrid built!")


if __name__ == "__main__":
    build_mm004()
    build_mm007()
