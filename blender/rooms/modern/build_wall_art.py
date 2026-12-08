"""
Pure Photo-Heightfield Wall Relief Builder for Modern Room Wall Art (WA-001, WA-002, WA-006, WA-007).
Zero procedural geometry: 3D relief depth, albedo, roughness, and normal maps are derived directly
from the real frank-meisler.com product photographs.
"""

import os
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
    _load_normal_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/modern"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare_v2/modern"
GLB_BASE = "/workspace/models/modern"


def _load_cropped_photo(img_path, crop_box=None, max_sz=1024):
    im = Image.open(img_path).convert("RGB")
    if crop_box is not None:
        W, H = im.size
        im = im.crop((int(W * crop_box[0]), int(H * crop_box[1]), int(W * crop_box[2]), int(H * crop_box[3])))
    if max(im.size) > max_sz:
        im.thumbnail((max_sz, max_sz), Image.LANCZOS)
    return im


def _make_photo_metal_mat(name, im, metallic=0.84, roughness=0.30, normal_strength=0.88, sobel_strength=2.6):
    gray = im.convert("L")
    g_arr = np.asarray(gray.resize((512, 512), Image.LANCZOS), dtype=np.float32) / 255.0
    r_arr = np.clip(0.14 + (1.0 - g_arr) * 0.46, 0.10, 0.70)
    r_pil = Image.fromarray(np.clip(r_arr * 255.0, 0, 255).astype(np.uint8), "L")
    c_img = _load_packed_image(f"tex_{name}_col", im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray.resize((512, 512), Image.LANCZOS), strength=sobel_strength)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=normal_strength,
        auto_detail=False,
    )


def _photo_heightfield(im, nx, ny, relief_m, invert_dark=False):
    """Derive smooth physical 3D relief height purely from real photograph luminance & local contrast."""
    gray = im.convert("L")
    smooth = np.asarray(gray.filter(ImageFilter.GaussianBlur(radius=6.0)).resize((nx + 1, ny + 1), Image.LANCZOS), dtype=np.float32) / 255.0
    detail = np.asarray(gray.filter(ImageFilter.GaussianBlur(radius=1.5)).resize((nx + 1, ny + 1), Image.LANCZOS), dtype=np.float32) / 255.0
    # Cast-metal foreground sculpture carries stronger cohesive tonal mass vs pitted background
    rgb = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=4.0)).resize((nx + 1, ny + 1), Image.LANCZOS), dtype=np.float32) / 255.0
    # Foreground metallic tone contrast relative to background median
    bg_rgb = np.median(np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0), axis=0)
    color_dist = np.linalg.norm(rgb - bg_rgb[None, None, :], axis=-1)
    color_dist = np.clip(color_dist / max(float(np.percentile(color_dist, 96)), 0.12), 0.0, 1.0)
    h = 0.60 * color_dist + 0.25 * (1.0 - smooth if invert_dark else smooth) + 0.15 * np.clip(detail - smooth + 0.5, 0.0, 1.0)
    h = np.clip((h - np.percentile(h, 8)) / max(np.percentile(h, 98) - np.percentile(h, 8), 1e-3), 0.0, 1.0)
    return h * relief_m


def _make_photo_relief_panel(name, w, h, depth, mat_front, mat_side, hgrid=None, nx=96, ny=96, uv_bounds=(0.0, 0.0, 1.0, 1.0), z_base=0.0):
    objs = []
    objs.append(make_beveled_box(f"{name}_Backing", (w, depth, h), (0, 0, z_base + h * 0.5), bevel=min(w, h) * 0.010, mat=mat_side))
    bm = bmesh.new()
    u0, v0, u1, v1 = uv_bounds
    grid = []
    y_front = -depth * 0.5 - 0.0005
    for iy in range(ny + 1):
        v = iy / ny
        z = z_base + v * h
        img_row = ny - iy  # image row 0 is top (v=1)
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
    objs.append(new_mesh_obj(f"{name}_Front", bm, mat=mat_front, smooth=True, box_uv_scale=None))
    return objs


SPECS = {
    "WA-001": {
        "file": "WA-001/00.jpg",
        "dims": {"height": 47.0, "width": 47.0, "length": 4.0},
        "crop": (0.0, 0.0, 1.0, 1.0),
        "metallic": 0.80,
        "roughness": 0.34,
        "side": "bronze_rich",
        "relief_m": 0.022,
        "grid_res": 96,
        "tiles": 1,
    },
    "WA-002": {
        "file": "WA-002/00.jpg",
        "dims": {"height": 37.0, "width": 37.0, "length": 4.0},
        "crop": (0.0, 0.0, 1.0, 1.0),
        "metallic": 0.84,
        "roughness": 0.30,
        "side": "silver_satin",
        "relief_m": 0.020,
        "grid_res": 96,
        "tiles": 1,
    },
    "WA-006": {
        "file": "WA-006/00.png",
        "dims": {"height": 66.0, "width": 66.0, "length": 3.0},
        "crop": (0.022, 0.018, 0.972, 0.972),
        "metallic": 0.84,
        "roughness": 0.28,
        "side": "silver_satin",
        "relief_m": 0.005,
        "grid_res": 24,
        "tiles": 3,
    },
    "WA-007": {
        "file": "WA-007/00.jpg",
        "dims": {"height": 21.5, "width": 21.5, "length": 2.5},
        "crop": (0.052, 0.062, 0.946, 0.948),
        "metallic": 0.86,
        "roughness": 0.26,
        "side": "silver_satin",
        "relief_m": 0.007,
        "grid_res": 64,
        "tiles": 1,
    },
}


def build_sku(sku):
    spec = SPECS[sku]
    reset_scene()
    mats = get_material_palette()
    ref_path = os.path.join(REF_BASE, spec["file"])
    im = _load_cropped_photo(ref_path, crop_box=spec["crop"], max_sz=1024)
    mat_front = _make_photo_metal_mat(f"FM_{sku}", im, metallic=spec["metallic"], roughness=spec["roughness"])
    W = spec["dims"]["width"] / 100.0
    H = spec["dims"]["height"] / 100.0
    D = spec["dims"]["length"] / 100.0

    objs = []
    if spec["tiles"] == 3:
        objs.append(make_beveled_box(f"{sku}_BackFrame", (W * 0.97, 0.010, H * 0.97), (0, 0.008, H * 0.5), bevel=0.002, mat=mats["cavity_dark"]))
        gap = 0.010
        tw = (W - 2 * gap) / 3.0
        for row in range(3):
            for col in range(3):
                cx = -W * 0.5 + tw * 0.5 + col * (tw + gap)
                cz_base = row * (tw + gap)
                pad = 0.008
                u0, u1 = col / 3.0 + pad, (col + 1) / 3.0 - pad
                v0, v1 = row / 3.0 + pad, (row + 1) / 3.0 - pad
                # Crop matching tile for pure photo heightfield
                IW, IH = im.size
                tile_im = im.crop((int(u0 * IW), int((1.0 - v1) * IH), int(u1 * IW), int((1.0 - v0) * IH)))
                hg = _photo_heightfield(tile_im, spec["grid_res"], spec["grid_res"], spec["relief_m"])
                tile_objs = _make_photo_relief_panel(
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
        hg = _photo_heightfield(im, spec["grid_res"], spec["grid_res"], spec["relief_m"])
        objs = _make_photo_relief_panel(
            sku, w=W, h=H, depth=max(0.016, D - spec["relief_m"]),
            mat_front=mat_front, mat_side=mats[spec["side"]],
            hgrid=hg, nx=spec["grid_res"], ny=spec["grid_res"], z_base=0.0,
        )

    join_objects(objs, name=f"ModernWall_{sku}")
    os.makedirs(CMP_BASE, exist_ok=True)
    render_verification_views(
        sku, ref_path, os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=3.0, alt_az_deg=34.0, alt_elev_deg=14.0,
        samples=24, res=448, dist_mult=2.35,
    )
    normalize_and_export_glb(os.path.join(GLB_BASE, f"{sku}.glb"), spec["dims"], preserve_aspect=True, is_wall=True)


if __name__ == "__main__":
    for sku in SPECS:
        build_sku(sku)
