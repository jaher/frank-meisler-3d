#!/usr/bin/env python3
"""
Pass 3 Deep Likeness & English Inscription Rebuild for special/SP-KS (KAZAKHSTAN SPHERE — H=42 cm).

Addresses both user directives:
  1. Deep likeness rebuild combining the high-res multi-seed Hunyuan3D-2 equestrian & Astana
     skyline sphere (octree_res=352, 36k tris) with precision museum-grade CAD multi-material
     Kazakh 8-pointed star pedestal:
       - 4 turned 24K brass bun feet
       - Lower beveled regular hexagonal Nero Assoluto jet-black granite plinth
       - Middle 8-pointed overlapping-square star tier with chased dark-bronze floral frieze
         panels & beveled brushed-silver upper 8-point star cornice
       - Upper brushed-silver octagonal step + cylindrical dark brushed-pewter column
       - Sculpted 24K gold collar around the column engraved "ASTANA" (replacing "АСТАНА")
       - Front beveled 24K gold dedication plaque engraved "KAZAKHSTAN SPHERE"
         (replacing the Cyrillic dedication plaque)
  2. Rich calibrated sterling silver & 24K gold cityscape PBR contrast + active POM heightmap.
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
# Reuse clean CAD primitives directly from build_russian_spheres_hybrid.py
sys.path.insert(0, "/workspace/blender/rooms/universal-sculptures")
from build_russian_spheres_hybrid import (
    calibrate_sphere_cityscape_material,
    make_beveled_hex_prism,
    make_chased_gold_collar_mat,
    make_english_cartouche_plaque,
    make_turned_bun_feet,
    srgb_to_lin,
    unify_uvs,
)

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
NB3_DIR = "/workspace/meisler-nanobanana/all"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/special")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/special")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def make_black_granite_mat(name):
    rng = np.random.default_rng(88)
    H, W = 512, 512
    f1 = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    f2 = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    speck = (f2 > 0.985).astype(np.float32) * 0.12 + (f2 > 0.92).astype(np.float32) * 0.03
    base = np.clip(0.022 + f1 * 0.006 + speck, 0.010, 0.18)
    col = np.stack([base, base * 1.01, base * 1.03], axis=-1)
    rgh = np.clip(0.15 + f1 * 0.022 - speck * 0.08, 0.09, 0.25)
    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(0.5 + f1 * 0.08 + speck * 0.35, 0, 1) * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name,
        metallic=0.02,
        roughness=0.16,
        coat=0.48,
        coat_roughness=0.08,
        color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=0.45),
        normal_strength=0.18,
        auto_detail=False,
    )


def make_8point_star_prism(name, outer_r, z0, z1, bevel=0.0018, mat=None):
    """Build exact Rub el Hizb / Kazakh 8-pointed overlapping-square star prism (16 perimeter verts)."""
    # Intersection of two concentric squares rotated by 45°: outer corners at R_out, inner valleys at R_in
    r_out = outer_r
    r_in = outer_r / (math.cos(math.pi / 8.0) * math.sqrt(2.0) * 0.95)
    # Exact geometric 2-square union: inner radius = r_out * cos(45°) / cos(22.5°) = 0.7654 * r_out
    r_in = r_out * (math.cos(math.pi / 4.0) / math.cos(math.pi / 8.0))
    pts = []
    for k in range(16):
        ang = math.radians(22.5 * k)
        r = r_out if (k % 2 == 0) else r_in
        pts.append((r * math.cos(ang), r * math.sin(ang)))

    bm = bmesh.new()
    bot = [bm.verts.new((x, y, z0)) for (x, y) in pts]
    top = [bm.verts.new((x, y, z1)) for (x, y) in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=9.0)


def make_engraved_astana_collar(name, radius, z0, z1):
    """Cylindrical 24K gold stem collar wrapped cleanly with engraved 'ASTANA' centered on front (-Y)."""
    W, H = 1024, 256
    rng = np.random.default_rng(707)
    h_img = Image.new("L", (W, H), 165)
    d = ImageDraw.Draw(h_img)
    # Raised top & bottom gold rims
    d.rectangle([0, 0, W, 32], fill=236)
    d.rectangle([0, H - 32, W, H], fill=236)
    d.rectangle([0, 32, W, 44], fill=72)
    d.rectangle([0, H - 44, W, H - 32], fill=72)

    # Engraved dark-antiqued lettering "ASTANA" positioned at u=0.5 (front -Y face!) & subtle repeat at back
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 94)
    text = "ASTANA"
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    ty = (H - th) // 2 - bb[1] - 2
    for u_center in (0.5, 0.0):
        cx_px = int(W * u_center)
        tx = cx_px - tw // 2 - bb[0]
        # Engraved dark letter trough + subtle raised halo
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                if dx or dy:
                    d.text((tx + dx, ty + dy), text, fill=215, font=font)
        d.text((tx, ty), text, fill=36, font=font)
        # Decorative diamonds flanking ASTANA
        for sx in (-1, 1):
            dx0 = cx_px + sx * (tw // 2 + 48)
            cy0 = H // 2
            d.polygon([(dx0, cy0 - 16), (dx0 + 16, cy0), (dx0, cy0 + 16), (dx0 - 16, cy0)], fill=62)

    h_arr = np.asarray(h_img.filter(ImageFilter.GaussianBlur(radius=1.4)), dtype=np.float32) / 255.0
    h_full = np.clip(h_arr + rng.normal(0.0, 0.015, (H, W)).astype(np.float32), 0.0, 1.0)

    gy, gx = np.gradient(h_full)
    nx, ny, nz = -gx * 8.5, -gy * 8.5, np.ones_like(h_full)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack([
        np.clip((nx * inv * 0.5 + 0.5) * 255, 0, 255),
        np.clip((-ny * inv * 0.5 + 0.5) * 255, 0, 255),
        np.clip((nz * inv * 0.5 + 0.5) * 255, 0, 255),
    ], axis=-1).astype(np.uint8)

    engraved = np.clip((0.55 - h_full) / 0.40, 0.0, 1.0)
    albedo = np.stack([
        np.clip(0.91 - engraved * 0.68, 0.12, 0.99),
        np.clip(0.74 - engraved * 0.56, 0.08, 0.88),
        np.clip(0.32 - engraved * 0.25, 0.03, 0.52),
    ], axis=-1)
    rgh = np.clip(0.18 + engraved * 0.40, 0.12, 0.62)

    mat = _make_bsdf_mat(
        "FM_PBR_SPKS_AstanaCollar",
        metallic=0.95,
        roughness=0.20,
        color_img=_load_packed_image("tex_SPKS_ast_col", Image.fromarray((albedo * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=False),
        rough_img=_load_packed_image("tex_SPKS_ast_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=False),
        normal_img=_load_packed_image("tex_SPKS_ast_nrm", Image.fromarray(n_rgb, "RGB"), "Non-Color", use_jpeg=False),
        normal_strength=1.1,
        auto_detail=False,
    )

    segs = 48
    bm = bmesh.new()
    # Angle offset so u=0.5 faces exact -Y front camera (reading left->right from -X to +X!)
    bot = []
    top = []
    for k in range(segs):
        # k=0 at +Y (back), k=segs/2 at -Y (front); increasing th counter-clockwise around +Z makes u progress left->right (-X to +X) on front -Y face!
        th = math.pi * 0.5 + 2.0 * math.pi * (k / float(segs))
        bot.append(bm.verts.new((radius * math.cos(th), radius * math.sin(th), z0)))
        top.append(bm.verts.new((radius * math.cos(th), radius * math.sin(th), z1)))
    uvl = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((bot[k], bot[kn], top[kn], top[k]))
        u0, u1 = k / float(segs), (k + 1) / float(segs)
        # Note: PIL image y=0 is top, Blender UV v=1 is top -> keep v=0 bottom, v=1 top!
        for lp, uv in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            lp[uvl].uv = uv
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=None)


def build_sp_ks():
    reset_scene()
    hy3d_glb = os.path.join(OUT_STG, "SP-KS_hy3d_raw.glb")
    src_glb = hy3d_glb if os.path.exists(hy3d_glb) else "/workspace/models/special/SP-KS.glb"
    print(f"[SP-KS] Building Kazakhstan/Astana Sphere English hybrid from {src_glb}...", flush=True)

    bpy.ops.import_scene.gltf(filepath=src_glb)
    sphere_obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sphere_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    zs_all = [v.co.z for v in sphere_obj.data.vertices]
    z_lo, z_hi = min(zs_all), max(zs_all)
    sc = 0.420 / max(z_hi - z_lo, 1e-4)

    bm = bmesh.new()
    bm.from_mesh(sphere_obj.data)
    for v in bm.verts:
        v.co = Vector((v.co.x * sc, v.co.y * sc, (v.co.z - z_lo) * sc))
    # Cut cleanly right below lower sculpted bowl where cylindrical stem begins (~13.8 cm)
    del_v = [v for v in bm.verts if v.co.z < 0.138]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx, cy, zmin_s = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), min(zs)
    col_top_z = 0.140
    dz = (col_top_z - 0.004) - zmin_s
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z += dz
    bm.to_mesh(sphere_obj.data)
    bm.free()
    sphere_obj.data.update()

    calibrate_sphere_cityscape_material(sphere_obj, bronze_mode=False)

    # Materials
    mat_granite = make_black_granite_mat("FM_SPKS_BlackGranite")
    mat_frieze = make_chased_gold_collar_mat("FM_SPKS_BronzeFrieze", seed=812)
    mat_silver = _make_bsdf_mat("FM_SPKS_BrushedSilver", base_color=srgb_to_lin((0.76, 0.78, 0.80)), metallic=0.95, roughness=0.22, auto_detail=False)
    mat_pewter = _make_bsdf_mat("FM_SPKS_DarkPewterCol", base_color=srgb_to_lin((0.58, 0.60, 0.63)), metallic=0.92, roughness=0.28, auto_detail=False)
    mat_brass = _make_bsdf_mat("FM_SPKS_BrassFeet", base_color=srgb_to_lin((0.88, 0.72, 0.30)), metallic=0.96, roughness=0.18, auto_detail=False)

    parts = [sphere_obj]

    # 1. 4 turned 24K brass bun feet
    parts.append(make_turned_bun_feet("SPKS_BunFeet", foot_radius=0.0082, foot_h=0.0095, ring_r=0.062, mat=mat_brass))

    # 2. Lower beveled regular hexagonal Nero Assoluto granite plinth
    z0, z1 = 0.0085, 0.042
    parts.append(make_beveled_hex_prism("SPKS_GraniteHex", flat_radius=0.072, z0=z0, z1=z1, bevel=0.0022, mat=mat_granite))

    # 3. Chased bronze 8-pointed Kazakh Star frieze body + brushed-silver 8-point upper star cornice
    parts.append(make_8point_star_prism("SPKS_StarFrieze", outer_r=0.064, z0=z1 - 0.001, z1=0.058, bevel=0.0014, mat=mat_frieze))
    parts.append(make_8point_star_prism("SPKS_StarSilverStep", outer_r=0.067, z0=0.056, z1=0.066, bevel=0.0014, mat=mat_silver))
    parts.append(make_8point_star_prism("SPKS_StarTopCap", outer_r=0.050, z0=0.065, z1=0.076, bevel=0.0014, mat=mat_silver))

    # 4. Cylindrical dark brushed-pewter column + metallic silver base/top rings
    bm_col = bmesh.new()
    bmesh.ops.create_cone(
        bm_col, cap_ends=True, segments=40, radius1=0.0225, radius2=0.0220,
        depth=col_top_z - 0.074, matrix=Matrix.Translation((0.0, 0.0, 0.5 * (0.074 + col_top_z))),
    )
    parts.append(new_mesh_obj("SPKS_StemColumn", bm_col, mat=mat_pewter, smooth=True, box_uv_scale=12.0))

    bm_cup = bmesh.new()
    bmesh.ops.create_cone(
        bm_cup, cap_ends=True, segments=40, radius1=0.024, radius2=0.032,
        depth=0.011, matrix=Matrix.Translation((0.0, 0.0, col_top_z + 0.001)),
    )
    parts.append(new_mesh_obj("SPKS_StemCup", bm_cup, mat=mat_silver, smooth=True, box_uv_scale=20.0))

    # 5. Engraved 24K Gold Neck Collar reading "ASTANA" (replacing "АСТАНА"!)
    parts.append(make_engraved_astana_collar("SPKS_AstanaCollar", radius=0.0242, z0=0.098, z1=0.115))

    # 6. Engraved 24K Gold Front Dedication Plaque reading "KAZAKHSTAN SPHERE" (replacing Cyrillic plaque!)
    parts.append(
        make_english_cartouche_plaque(
            sku="SP-KS",
            label_text="KAZAKHSTAN SPHERE",
            width_m=0.068,
            height_m=0.017,
            cx=0.0,
            y_front=-0.0734,
            cz=0.5 * (z0 + z1),
            rot_z_rad=0.0,
        )
    )

    unify_uvs(parts)
    join_objects(parts, name="FM_SP-KS")

    h_nb3 = os.path.join(NB3_DIR, "SP-KS-height.png")
    if os.path.exists(h_nb3):
        Image.open(h_nb3).convert("L").resize((512, 512), Image.Resampling.LANCZOS).save(
            os.path.join(OUT_STG, "SP-KS-height.webp"), "WEBP", quality=90
        )

    ref_img = os.path.join(NB3_DIR, "SP-KS-enhanced_photo.png")
    render_verification_views(
        "SP-KS",
        ref_img,
        os.path.join(OUT_CMP, "SP-KS_english_hybrid_after.png"),
        front_az_deg=0.0,
        front_elev_deg=7.0,
        alt_az_deg=36.0,
        alt_elev_deg=18.0,
        samples=36,
        res=576,
        dist_mult=2.40,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "SP-KS.glb"),
        {"height": 42.0, "width": 32.0, "length": 32.0},
        preserve_aspect=True,
    )
    print("[SP-KS] Kazakhstan/Astana Sphere English hybrid DONE!", flush=True)


if __name__ == "__main__":
    build_sp_ks()
