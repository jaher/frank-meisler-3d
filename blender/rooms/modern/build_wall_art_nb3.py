"""
Group A Nano Banana 3 Wall-Art Relief Builder (WA-001, WA-002, WA-003, WA-006, WA-007).

Rebuilds planar Frank Meisler wall-art GLBs using Muse's pixel-registered Nano Banana 3
albedo, height, and OpenGL-verified tangent-space normal maps (replacing raw Sobel normals
and luminance height proxies), and exports companion 1024x1024 WebP heightmaps at
models/<room>/<SKU>-height.webp for 64-step + binary-refined POM in Three.js.

Run via Blender:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/modern/build_wall_art_nb3.py -- --skus WA-001 WA-002 WA-003 WA-006 WA-007
"""

import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from PIL import Image, ImageFilter

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb
from blender.photo_reconstruct.nb3_qc import inspect_and_normalize_nb3_set

NB3_DIR = "/workspace/meisler-nanobanana"
SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
WORK_BASE = os.path.join(SCRATCH, "nb3_group_a_work")
BACKUP_DIR = os.path.join(SCRATCH, "nb3_backups")
CMP_DIR = os.path.join(SCRATCH, "nb3_compare")

GROUP_A_SPECS = {
    "WA-001": {
        "room": "modern",
        "mat_name": "FM_WA-001",
        "dims": {"height": 47.0, "width": 47.0, "length": 4.0},
        "crop": (0.0, 0.0, 1.0, 1.0),
        "albedo_mode": "composite_fg",  # Preserve real hammered bronze backplate + NB3 crisp lioness
        "metallic": 0.80,
        "roughness": 0.34,
        "normal_strength": 0.95,
        "side": "bronze_rich",
        "macro_relief_m": 0.008,  # Low-freq real silhouette depth; POM carries crisp inner relief
        "grid_res": 72,
        "tiles": 1,
        "flat_plate": False,
        "ref": os.path.join(SCRATCH, "refs/modern/WA-001/00.jpg"),
    },
    "WA-002": {
        "room": "modern",
        "mat_name": "FM_WA-002",
        "dims": {"height": 37.0, "width": 37.0, "length": 4.0},
        "crop": (0.0, 0.0, 1.0, 1.0),
        "albedo_mode": "enhanced_photo",  # Kept 100% authentic bronze backplate (albedo had whiteout)
        "metallic": 0.84,
        "roughness": 0.30,
        "normal_strength": 0.95,
        "side": "silver_satin",
        "macro_relief_m": 0.007,
        "grid_res": 72,
        "tiles": 1,
        "flat_plate": False,
        "ref": os.path.join(SCRATCH, "refs/modern/WA-002/00.jpg"),
    },
    "WA-003": {
        "room": "jerusalem",
        "mat_name": "FM_WA003_Print",
        "dims": {"height": 47.0, "width": 47.0, "length": 4.0},
        "crop": (0.0, 0.0, 1.0, 1.0),
        "albedo_mode": "composite_fg",  # Preserve real pitted concrete backplate + NB3 crisp sphere
        "metallic": 0.52,
        "roughness": 0.36,
        "normal_strength": 0.95,
        "side": "aluminum",
        "macro_relief_m": 0.0,
        "grid_res": 1,
        "tiles": 1,
        "flat_plate": True,
        "ref": os.path.join(SCRATCH, "refs/jerusalem/WA-003/00.jpg"),
    },
    "WA-006": {
        "room": "modern",
        "mat_name": "FM_WA-006",
        "dims": {"height": 66.0, "width": 66.0, "length": 3.0},
        "crop": (0.022, 0.018, 0.972, 0.972),
        "albedo_mode": "enhanced_photo",  # Preserves authentic dark 3x3 tile joints cleanly
        "metallic": 0.84,
        "roughness": 0.28,
        "normal_strength": 0.90,
        "side": "silver_satin",
        "macro_relief_m": 0.0025,
        "grid_res": 24,
        "tiles": 3,
        "flat_plate": False,
        "ref": os.path.join(SCRATCH, "refs/modern/WA-006/00.png"),
    },
    "WA-007": {
        "room": "modern",
        "mat_name": "FM_WA-007",
        "dims": {"height": 21.5, "width": 21.5, "length": 2.5},
        "crop": (0.052, 0.062, 0.946, 0.948),
        "albedo_mode": "albedo",
        "metallic": 0.86,
        "roughness": 0.26,
        "normal_strength": 0.92,
        "side": "silver_satin",
        "macro_relief_m": 0.003,
        "grid_res": 48,
        "tiles": 1,
        "flat_plate": False,
        "ref": os.path.join(SCRATCH, "refs/modern/WA-007/00.jpg"),
    },
}


def _make_nb3_wall_material(mat_name, albedo_im, height_im, normal_gl_im, metallic, roughness, normal_strength):
    # Physically modulate roughness from true height (burnished raised ridges smoother, deep recesses matte)
    h_arr = np.asarray(height_im.resize((512, 512), Image.LANCZOS), dtype=np.float32) / 255.0
    r_arr = np.clip(roughness * 0.62 + (1.0 - h_arr) * 0.34, 0.12, 0.72)
    r_pil = Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L")

    c_img = _load_packed_image(f"tex_{mat_name}_col", albedo_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{mat_name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image(f"tex_{mat_name}_nrm", normal_gl_im, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        mat_name,
        metallic=metallic,
        roughness=roughness,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=normal_strength,
        auto_detail=False,
    )


def _macro_height_grid(height_im, nx, ny, relief_m, uv_bounds=(0.0, 0.0, 1.0, 1.0)):
    if relief_m <= 1e-6:
        return None
    u0, v0, u1, v1 = uv_bounds
    IW, IH = height_im.size
    crop = height_im.crop((int(u0 * IW), int((1.0 - v1) * IH), int(u1 * IW), int((1.0 - v0) * IH)))
    # Smooth macro volume so geometry holds silhouette without fighting 64-step POM micro-relief
    smooth = crop.filter(ImageFilter.GaussianBlur(radius=4.5)).resize((nx + 1, ny + 1), Image.LANCZOS)
    return (np.asarray(smooth, dtype=np.float32) / 255.0) * relief_m


def _make_relief_panel(name, w, h, depth, mat_front, mat_side, hgrid=None, nx=64, ny=64, uv_bounds=(0.0, 0.0, 1.0, 1.0), z_base=0.0):
    objs = [
        make_beveled_box(
            f"{name}_Backing", (w, depth, h), (0, 0, z_base + h * 0.5),
            bevel=min(w, h) * 0.010, mat=mat_side,
        )
    ]
    bm = bmesh.new()
    u0, v0, u1, v1 = uv_bounds
    grid = []
    y_front = -depth * 0.5 - 0.0005
    for iy in range(ny + 1):
        v = iy / ny
        z = z_base + v * h
        img_row = ny - iy
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = -w * 0.5 + u * w
            edge_m = min(u, 1.0 - u, v, 1.0 - v)
            fade = min(1.0, edge_m / 0.03)
            dy = float(hgrid[img_row, ix]) * fade if hgrid is not None else 0.0
            row.append(bm.verts.new((x, y_front - dy, z)))
        grid.append(row)

    uv_layer = bm.loops.layers.uv.verify()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            ua = u0 + (ix / nx) * (u1 - u0)
            ub = u0 + ((ix + 1) / nx) * (u1 - u0)
            va = v0 + (iy / ny) * (v1 - v0)
            vb = v0 + ((iy + 1) / ny) * (v1 - v0)
            for loop, uvco in zip(f.loops, [(ua, va), (ub, va), (ub, vb), (ua, vb)]):
                loop[uv_layer].uv = uvco
    objs.append(new_mesh_obj(f"{name}_Front", bm, mat=mat_front, smooth=(hgrid is not None), box_uv_scale=None))
    return objs


def _build_wa003_plate(mat_front, mat_alu, W, H):
    plate_t = 0.004
    frame_d = 0.036
    objs = []
    bm = bmesh.new()
    hw = W * 0.5
    y_front = -0.020
    y_back = y_front + plate_t
    v0 = bm.verts.new((-hw, y_front, 0.0))
    v1 = bm.verts.new((hw, y_front, 0.0))
    v2 = bm.verts.new((hw, y_front, H))
    v3 = bm.verts.new((-hw, y_front, H))
    v4 = bm.verts.new((-hw, y_back, 0.0))
    v5 = bm.verts.new((hw, y_back, 0.0))
    v6 = bm.verts.new((hw, y_back, H))
    v7 = bm.verts.new((-hw, y_back, H))

    f_front = bm.faces.new((v0, v1, v2, v3))
    f_front.material_index = 0
    for verts in [(v5, v4, v7, v6), (v4, v0, v3, v7), (v1, v5, v6, v2), (v3, v2, v6, v7), (v4, v5, v1, v0)]:
        f = bm.faces.new(verts)
        f.material_index = 1

    uv = bm.loops.layers.uv.verify()
    for loop, uv_co in zip(f_front.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv].uv = uv_co
    for f in bm.faces:
        if f != f_front:
            for loop in f.loops:
                loop[uv].uv = (0.1, 0.1)

    objs.append(new_mesh_obj("WA003_Plate", bm, mat=[mat_front, mat_alu], smooth=False, box_uv_scale=None))
    sub_w, sub_h, rail_t = 0.27, 0.35, 0.022
    sub_cy, sub_cz = y_back + frame_d * 0.5, H * 0.5
    objs.append(make_beveled_box("SubTop", (sub_w, frame_d, rail_t), (0, sub_cy, sub_cz + sub_h * 0.5 - rail_t * 0.5), bevel=0.001, mat=mat_alu))
    objs.append(make_beveled_box("SubBot", (sub_w, frame_d, rail_t), (0, sub_cy, sub_cz - sub_h * 0.5 + rail_t * 0.5), bevel=0.001, mat=mat_alu))
    objs.append(make_beveled_box("SubL", (rail_t, frame_d, sub_h - rail_t * 2), (-sub_w * 0.5 + rail_t * 0.5, sub_cy, sub_cz), bevel=0.001, mat=mat_alu))
    objs.append(make_beveled_box("SubR", (rail_t, frame_d, sub_h - rail_t * 2), (sub_w * 0.5 - rail_t * 0.5, sub_cy, sub_cz), bevel=0.001, mat=mat_alu))
    return objs


def build_group_a_sku(sku):
    spec = GROUP_A_SPECS[sku]
    work_dir = os.path.join(WORK_BASE, sku)
    qc = inspect_and_normalize_nb3_set(NB3_DIR, sku, out_dir=work_dir, crop_box=spec["crop"], max_sz=1024)
    needed = {"albedo", "height", "normal"}
    if not needed.issubset(set(qc.get("found", []))):
        print(f"[{sku}] SKIP: missing required NB3 maps (found={qc.get('found')}, need={sorted(needed)})")
        return qc

    # Backup original GLB once for instant rollback if needed
    out_glb = f"/workspace/models/{spec['room']}/{sku}.glb"
    out_height_webp = f"/workspace/models/{spec['room']}/{sku}-height.webp"
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bak_glb = os.path.join(BACKUP_DIR, f"{spec['room']}_{sku}_BEFORE.glb")
    if os.path.isfile(out_glb) and not os.path.isfile(bak_glb):
        shutil.copy2(out_glb, bak_glb)

    height_im = Image.open(os.path.join(work_dir, "height.png")).convert("L")
    normal_gl_im = Image.open(os.path.join(work_dir, "normal_gl.png")).convert("RGB")
    mode = spec.get("albedo_mode", "albedo")
    if mode == "enhanced_photo":
        albedo_im = Image.open(os.path.join(work_dir, "enhanced_photo.png")).convert("RGB")
    elif mode == "composite_fg":
        # Preserve 100% authentic hammered-metal / pitted concrete backplate from real source photo
        # while compositing Nano Banana 3's crisp 2K foreground sculpture + blending subtle backplate micro-normals
        enh_im = Image.open(os.path.join(work_dir, "enhanced_photo.png")).convert("RGB")
        src_im = Image.open(spec["ref"]).convert("RGB")
        cbox = spec["crop"]
        SW, SH = src_im.size
        src_im = src_im.crop((int(SW * cbox[0]), int(SH * cbox[1]), int(SW * cbox[2]), int(SH * cbox[3]))).resize(enh_im.size, Image.LANCZOS)
        h_f = np.asarray(height_im.resize(enh_im.size, Image.LANCZOS), dtype=np.float32) / 255.0
        # Soft foreground mask where sculpted relief rises above the flat backplate (height > 0.05)
        fg_m = np.clip((h_f - 0.04) / 0.10, 0.0, 1.0)
        fg_m_im = Image.fromarray((fg_m * 255.0).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=1.2))
        fg_w = np.asarray(fg_m_im, dtype=np.float32) / 255.0
        comp = np.clip(
            np.asarray(enh_im, dtype=np.float32) * fg_w[:, :, None]
            + np.asarray(src_im, dtype=np.float32) * (1.0 - fg_w[:, :, None]),
            0, 255,
        ).astype(np.uint8)
        albedo_im = Image.fromarray(comp, "RGB")
        # Also blend subtle backplate hammered/concrete micro-normal onto flat background (where fg_w == 0)
        src_g = np.asarray(src_im.convert("L").filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=np.float32) / 255.0
        gx = np.zeros_like(src_g); gy = np.zeros_like(src_g)
        gx[:, 1:-1] = (src_g[:, 2:] - src_g[:, :-2]) * 2.2
        gy[1:-1, :] = (src_g[2:, :] - src_g[:-2, :]) * 2.2
        nz = np.ones_like(src_g)
        invl = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
        bg_nrm = np.stack([(-gx * invl) * 0.5 + 0.5, (gy * invl) * 0.5 + 0.5, (nz * invl) * 0.5 + 0.5], axis=-1)
        nb_nrm = np.asarray(normal_gl_im.resize(enh_im.size, Image.LANCZOS), dtype=np.float32) / 255.0
        n_comp = np.clip(nb_nrm * fg_w[:, :, None] + bg_nrm * (1.0 - fg_w[:, :, None]), 0.0, 1.0)
        normal_gl_im = Image.fromarray((n_comp * 255.0).astype(np.uint8), "RGB")
        # Add subtle 0.06 micro-texture on backplate height so background concrete/bronze stays tactile
        h_comp = np.clip(h_f * 0.92 + (1.0 - fg_w) * src_g * 0.08 + fg_w * 0.08, 0.0, 1.0)
        height_im = Image.fromarray((h_comp * 255.0).astype(np.uint8), "L")
        albedo_im.save(os.path.join(work_dir, "albedo_composited.png"))
    else:
        albedo_im = Image.open(os.path.join(work_dir, "albedo.png")).convert("RGB")

    # Export clean registered companion heightmap for Three.js 64-step POM
    height_im.save(out_height_webp, "WEBP", quality=96, method=6)

    reset_scene()
    mats = get_material_palette()
    mat_front = _make_nb3_wall_material(
        spec["mat_name"], albedo_im, height_im, normal_gl_im,
        metallic=spec["metallic"], roughness=spec["roughness"], normal_strength=spec["normal_strength"],
    )
    W = spec["dims"]["width"] / 100.0
    H = spec["dims"]["height"] / 100.0
    D = spec["dims"]["length"] / 100.0

    if spec["flat_plate"]:
        objs = _build_wa003_plate(mat_front, mats[spec["side"]], W, H)
    elif spec["tiles"] == 3:
        objs = [make_beveled_box(f"{sku}_BackFrame", (W * 0.97, 0.010, H * 0.97), (0, 0.008, H * 0.5), bevel=0.002, mat=mats["cavity_dark"])]
        gap = 0.010
        tw = (W - 2 * gap) / 3.0
        for row in range(3):
            for col in range(3):
                cx = -W * 0.5 + tw * 0.5 + col * (tw + gap)
                cz_base = row * (tw + gap)
                pad = 0.008
                u0, u1 = col / 3.0 + pad, (col + 1) / 3.0 - pad
                v0, v1 = row / 3.0 + pad, (row + 1) / 3.0 - pad
                hg = _macro_height_grid(height_im, spec["grid_res"], spec["grid_res"], spec["macro_relief_m"], (u0, v0, u1, v1))
                tile_objs = _make_relief_panel(
                    f"{sku}_T{row}_{col}", w=tw, h=tw, depth=0.016,
                    mat_front=mat_front, mat_side=mats[spec["side"]],
                    hgrid=hg, nx=spec["grid_res"], ny=spec["grid_res"],
                    uv_bounds=(u0, v0, u1, v1), z_base=cz_base,
                )
                for to in tile_objs:
                    bm_t = bmesh.new()
                    bm_t.from_mesh(to.data)
                    bmesh.ops.translate(bm_t, verts=bm_t.verts, vec=Vector((cx, -0.004, 0.0)))
                    bm_t.to_mesh(to.data)
                    bm_t.free()
                    objs.append(to)
    else:
        hg = _macro_height_grid(height_im, spec["grid_res"], spec["grid_res"], spec["macro_relief_m"])
        objs = _make_relief_panel(
            sku, w=W, h=H, depth=max(0.016, D - spec["macro_relief_m"]),
            mat_front=mat_front, mat_side=mats[spec["side"]],
            hgrid=hg, nx=spec["grid_res"], ny=spec["grid_res"], z_base=0.0,
        )

    join_objects(objs, name=f"WallNB3_{sku}")
    os.makedirs(CMP_DIR, exist_ok=True)
    render_verification_views(
        f"{sku}_NB3", spec["ref"], os.path.join(CMP_DIR, f"group_a_{sku}_cycles.png"),
        front_az_deg=0.0, front_elev_deg=2.0, alt_az_deg=38.0, alt_elev_deg=12.0,
        samples=24, res=512, dist_mult=2.25,
    )
    normalize_and_export_glb(out_glb, spec["dims"], preserve_aspect=True, is_wall=True)
    qc["exported_glb"] = out_glb
    qc["exported_height_webp"] = out_height_webp
    print(f"[{sku}] GROUP A NB3 OK -> {out_glb} + {out_height_webp} | QC={json.dumps(qc)}")
    return qc


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--skus", nargs="*", default=list(GROUP_A_SPECS.keys()))
    args = parser.parse_args(argv)
    results = {}
    for sku in args.skus:
        if sku in GROUP_A_SPECS:
            results[sku] = build_group_a_sku(sku)
    os.makedirs(WORK_BASE, exist_ok=True)
    with open(os.path.join(WORK_BASE, "group_a_report.json"), "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
