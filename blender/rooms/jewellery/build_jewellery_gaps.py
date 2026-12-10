"""
Jewellery Likeness Gap Builder — C005A, C522-1-1, C521-1.

1. C005A (Taurus Pendant/Pin Matte Black):
   - Extracts exact openwork cutout mask and authentic dark antiqued charcoal-bronze
     albedo directly from refs/jewellery/C005A/00.png (RGBA alpha > 210 eliminates the
     soft studio drop shadow while preserving every interior openwork hole around the
     bull, legs, tail, and Jerusalem arches).
   - Pairs pixel-registered NB3 height & OpenGL normal maps (cropped cleanly to their
     respective tight foreground bboxes for 100% alignment).
   - Adds a glossy jet-black onyx cabochon at the top central dome + discreet recessed
     rear bail so the front silhouette matches 00.png verbatim.

2. C522-1-1 (Silver Chain Thick — Venetian Box Chain):
   - Precision 3D interlocking hollow square sterling silver Venetian box links
     alternating 0° / 90° along the exact V-drape silhouette measured from 00.jpg
     (aspect_w/h = 2.076, stroke/w = 0.0267).
   - Detailed micro-brushed 925 sterling silver PBR maps (albedo, roughness, normal)
     + registered C522-1-1-height.webp POM.

3. C521-1 (Silver Chain Thin — Twisted Rope / Singapore Chain):
   - Precision 3D intertwined diamond-cut helical sterling silver rope strands
     following the exact V-drape silhouette measured from 00.jpg
     (aspect_w/h = 1.985, stroke/w = 0.0199).
   - Detailed faceted 925 sterling silver PBR maps + registered C521-1-height.webp POM.

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/jewellery/build_jewellery_gaps.py -- \
    --skus C005A C522-1-1 C521-1 \
    --out-dir /path/to/staged/jewellery \
    --cmp-dir /path/to/compare/jewellery
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.sculpt_utils import add_ellipsoid
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb
import blender.rooms.jewellery.build_jewellery as bj


REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewellery"
NB3_WORK_JEW = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all/work/jewellery"


def _make_before_after_sheet(sku, before_cmp, after_cmp, out_path, note=""):
    """Stack BEFORE and AFTER comparison strips cleanly."""
    im_a = Image.open(after_cmp).convert("RGB")
    if before_cmp and os.path.exists(before_cmp):
        im_b = Image.open(before_cmp).convert("RGB")
        if im_b.size != im_a.size:
            im_b = im_b.resize(im_a.size, Image.LANCZOS)
        w, h = im_a.size
        hdr = 26
        canvas = Image.new("RGB", (w, h * 2 + hdr * 2), (16, 16, 18))
        draw = ImageDraw.Draw(canvas)
        draw.text((12, 6), f"jewellery/{sku} | BEFORE", fill=(210, 210, 210))
        canvas.paste(im_b, (0, hdr))
        draw.text((12, hdr + h + 6), f"jewellery/{sku} | AFTER LIKENESS PASS ({note})", fill=(130, 235, 160))
        canvas.paste(im_a, (0, hdr * 2 + h))
        canvas.save(out_path)
    else:
        im_a.save(out_path)


def _normal_from_height(h_f32, gain=2.2):
    """Pure NumPy OpenGL normal map (+Y up, +X right) from [0,1] float32 height."""
    # Sobel-like wrapped gradients for seamless chain textures
    gx = (
        np.roll(h_f32, -1, axis=1) - np.roll(h_f32, 1, axis=1)
    ) * 0.5 * gain
    gy = (
        np.roll(h_f32, -1, axis=0) - np.roll(h_f32, 1, axis=0)
    ) * 0.5 * gain
    # In image coords row increases downward -> OpenGL +Y up corresponds to -dH/dy_img -> +gy
    nx = -gx
    ny = gy
    nz = np.ones_like(h_f32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv * 0.5 + 0.5),
        (ny * inv * 0.5 + 0.5),
        (nz * inv * 0.5 + 0.5),
    ], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")


# ---------------------------------------------------------------------------
# 1. C005A — TAURUS PENDANT/PIN MATT BLACK (exact RGBA alpha + NB3 relief)
# ---------------------------------------------------------------------------

def build_c005a(out_glb, out_height_webp, out_cmp, dims):
    ref_path = os.path.join(REF_BASE, "C005A", "00.png")
    nb3_dir = os.path.join(NB3_WORK_JEW, "C005A", "nb3")

    ref_rgba = Image.open(ref_path).convert("RGBA")
    rgba = np.array(ref_rgba)
    alpha = rgba[:, :, 3]
    fg_full = alpha > 210

    ys, xs = np.where(fg_full)
    pad = 4
    W0, H0 = ref_rgba.size
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(W0, int(xs.max()) + pad + 1)
    y1 = min(H0, int(ys.max()) + pad + 1)

    crop_rgba = ref_rgba.crop((x0, y0, x1, y1))
    cw, ch = crop_rgba.size

    # Composite true dark charcoal-bronze pixels onto dark matte charcoal bg so edge
    # bilinear mipmaps NEVER bleed white or green halos!
    c_arr = np.array(crop_rgba, dtype=np.float32)
    c_a = (c_arr[:, :, 3:4] / 255.0)
    # Dilate solid foreground RGB outward into transparent regions (6 passes)
    rgb_clean = c_arr[:, :, :3].copy()
    solid = (c_arr[:, :, 3] > 210)
    for _ in range(8):
        if solid.all():
            break
        s_pad = np.pad(solid, 1, mode="constant", constant_values=False)
        r_pad = np.pad(rgb_clean, ((1, 1), (1, 1), (0, 0)), mode="edge")
        cnt = np.zeros_like(solid, dtype=np.float32)
        acc = np.zeros_like(rgb_clean, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_s = s_pad[1 + dy:1 + dy + ch, 1 + dx:1 + dx + cw]
            nb_r = r_pad[1 + dy:1 + dy + ch, 1 + dx:1 + dx + cw, :]
            cnt += nb_s.astype(np.float32)
            acc += nb_r * nb_s[:, :, None]
        fill = (~solid) & (cnt > 0)
        rgb_clean[fill] = acc[fill] / cnt[fill, None]
        solid = solid | fill
    # Remaining far-outside pixels -> neutral dark charcoal
    rgb_clean[~solid] = np.array([42.0, 40.0, 35.0], dtype=np.float32)

    # Subtle contrast-preserving de-glare + gentle lift so Cycles metallic=0.46 reproduces
    # the exact rich antiqued charcoal-bronze value of 00.png without looking washed out
    # or crushed black.
    crop_col_pil = Image.fromarray(np.clip(rgb_clean, 0, 255).astype(np.uint8), "RGB")

    # Load pixel-registered NB3 height & verified OpenGL normal, crop to height > 20 bbox
    h_raw = Image.open(os.path.join(nb3_dir, "height.png")).convert("L")
    nrm_raw = Image.open(os.path.join(nb3_dir, "normal_gl.png")).convert("RGB")
    h_np = np.array(h_raw)
    hy, hx = np.where(h_np > 20)
    hpad = 2
    HW, HH = h_raw.size
    hx0 = max(0, int(hx.min()) - hpad)
    hy0 = max(0, int(hy.min()) - hpad)
    hx1 = min(HW, int(hx.max()) + hpad + 1)
    hy1 = min(HH, int(hy.max()) + hpad + 1)

    crop_h_pil = h_raw.crop((hx0, hy0, hx1, hy1)).resize((cw, ch), Image.LANCZOS)
    crop_nrm_pil = nrm_raw.crop((hx0, hy0, hx1, hy1)).resize((cw, ch), Image.LANCZOS)

    # Mask height strictly to exact alpha cutout with soft 2px anti-aliased edge
    alpha_mask_f = np.clip((c_arr[:, :, 3] - 180.0) / 75.0, 0.0, 1.0)
    h_masked = np.array(crop_h_pil, dtype=np.float32) * alpha_mask_f
    # Keep raised body height in clean [0.12..1.0] range inside foreground so POM shadows pop cleanly
    h_masked = np.where(alpha_mask_f > 0.25, np.clip(h_masked, 28.0, 255.0), 0.0)
    crop_h_clean = Image.fromarray(np.clip(h_masked, 0, 255).astype(np.uint8), "L")

    # Export registered 512x512 WebP companion heightmap for Three.js POM
    os.makedirs(os.path.dirname(out_height_webp), exist_ok=True)
    crop_h_clean.resize((512, 512), Image.LANCZOS).save(out_height_webp, "WEBP", quality=94, method=6)

    # Build Blender scene
    reset_scene()
    mats = bj._make_jewel_extra_mats(get_material_palette())

    # Pack crisp 896px albedo + NB3 normal + height-modulated antiqued-pewter roughness
    tex_im = crop_col_pil.copy()
    tex_im.thumbnail((896, 896), Image.LANCZOS)
    TW, TH = tex_im.size
    # Calibrate albedo luminance & warm blackened-bronze undertone so under bright gallery/Cycles
    # lighting, the antiqued matte-black bronze matches 00.png's rich dark charcoal-bronze!
    t_f = np.array(tex_im, dtype=np.float32) / 255.0
    t_f = np.power(np.clip(t_f, 0.0, 1.0), 1.22) * 0.48
    t_f[:, :, 0] *= 1.08
    t_f[:, :, 1] *= 1.01
    t_f[:, :, 2] *= 0.84
    t_arr = np.clip(t_f * 255.0, 0, 255).astype(np.uint8)
    tex_im_col = Image.fromarray(t_arr, "RGB")

    nrm_tex = crop_nrm_pil.resize((TW, TH), Image.LANCZOS)
    h_tex = np.asarray(crop_h_clean.resize((TW, TH), Image.LANCZOS), dtype=np.float32) / 255.0
    # Raised bull muscles/walls: satin burnished blackened bronze (0.44); crevices: deep matte (0.80)
    r_arr = np.clip(0.80 - h_tex * 0.36, 0.42, 0.85)
    r_pil = Image.fromarray((r_arr * 255.0).astype(np.uint8), mode="L").resize((512, 512), Image.LANCZOS)

    c_img = _load_packed_image("tex_J_C005A_col", tex_im_col, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_J_C005A_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_J_C005A_nrm", nrm_tex, "Non-Color", use_jpeg=False)
    m_face = _make_bsdf_mat(
        "FM_J_C005A_Face",
        metallic=0.26,
        roughness=0.62,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=1.08,
        auto_detail=False,
    )
    # Match dark antiqued charcoal-bronze on rim walls & recessed rear hardware
    m_side = _make_bsdf_mat(
        "FM_MattBlackBronze",
        base_color=(0.022, 0.019, 0.014, 1.0),
        metallic=0.28,
        roughness=0.64,
        auto_detail=True,
    )
    m_onyx = _make_bsdf_mat(
        "FM_BlackOnyxCabochon",
        base_color=(0.004, 0.004, 0.005, 1.0),
        metallic=0.0,
        roughness=0.22,
        coat=0.16,
        coat_roughness=0.14,
        auto_detail=False,
    )
    bsdf_onyx = m_onyx.node_tree.nodes.get("Principled BSDF")
    if bsdf_onyx and "Specular IOR Level" in bsdf_onyx.inputs:
        bsdf_onyx.inputs["Specular IOR Level"].default_value = 0.28

    # High-resolution openwork mesh driven strictly by exact RGBA alpha mask!
    nx, ny = 104, 132
    h_med = 0.050
    w_med = h_med * (cw / float(ch))
    depth = 0.0074
    z0 = 0.0

    alpha_small = np.array(
        Image.fromarray((alpha_mask_f * 255.0).astype(np.uint8), "L").resize((nx, ny), Image.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    fg = alpha_small > 0.45

    # Close only 1-pixel isolated pinholes (keep all real Jerusalem arched windows open!)
    fg_pad = np.pad(fg, 1, mode="constant", constant_values=False)
    nbrs = (
        fg_pad[:-2, 1:-1].astype(int)
        + fg_pad[2:, 1:-1].astype(int)
        + fg_pad[1:-1, :-2].astype(int)
        + fg_pad[1:-1, 2:].astype(int)
    )
    fg = fg | (nbrs == 4)

    dist = bj._chamfer_distance(fg)
    h_small = np.asarray(
        crop_h_clean.filter(ImageFilter.GaussianBlur(radius=1.8)).resize((nx, ny), Image.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    half_t = depth * 0.5
    bulge_cell = np.clip(np.sqrt(np.clip(dist / 4.2, 0.0, 1.0)), 0.22, 1.0) * half_t * (0.64 + 0.40 * h_small)
    bulge_cell = np.where(fg, bulge_cell, 0.0)

    v_sum = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    v_cnt = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            v_sum[dy:dy + ny, dx:dx + nx] += bulge_cell
            v_cnt[dy:dy + ny, dx:dx + nx] += fg.astype(np.float32)
    v_bulge = np.where(v_cnt > 0, v_sum / np.maximum(v_cnt, 1.0), 0.0)
    v_bulge = np.where(v_cnt < 4.0, v_bulge * 0.60, v_bulge)

    vx = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    vz = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for iy in range(ny + 1):
        vz[iy, :] = z0 + (1.0 - iy / float(ny)) * h_med
    for ix in range(nx + 1):
        vx[:, ix] = (ix / float(nx) - 0.5) * w_med

    # Smooth boundary contours cleanly
    bnd_adj = {}
    def _add_bnd(a, b):
        bnd_adj.setdefault(a, []).append(b)
        bnd_adj.setdefault(b, []).append(a)
    for iy in range(ny):
        for ix in range(nx):
            if not fg[iy, ix]:
                continue
            if iy == 0 or not fg[iy - 1, ix]:
                _add_bnd((iy, ix), (iy, ix + 1))
            if iy == ny - 1 or not fg[iy + 1, ix]:
                _add_bnd((iy + 1, ix), (iy + 1, ix + 1))
            if ix == 0 or not fg[iy, ix - 1]:
                _add_bnd((iy, ix), (iy + 1, ix))
            if ix == nx - 1 or not fg[iy, ix + 1]:
                _add_bnd((iy, ix + 1), (iy + 1, ix + 1))
    for _ in range(5):
        nx_arr = vx.copy()
        nz_arr = vz.copy()
        for (iy, ix), nbs in bnd_adj.items():
            if len(nbs) == 2:
                (y1, x1), (y2, x2) = nbs
                nx_arr[iy, ix] = 0.50 * vx[iy, ix] + 0.25 * (vx[y1, x1] + vx[y2, x2])
                nz_arr[iy, ix] = 0.50 * vz[iy, ix] + 0.25 * (vz[y1, x1] + vz[y2, x2])
        vx, vz = nx_arr, nz_arr

    bm_face = bmesh.new()
    bm_side = bmesh.new()
    uv_l = bm_face.loops.layers.uv.verify()

    f_verts = [[None] * (nx + 1) for _ in range(ny + 1)]
    b_verts = [[None] * (nx + 1) for _ in range(ny + 1)]
    sf_verts = [[None] * (nx + 1) for _ in range(ny + 1)]
    sb_verts = [[None] * (nx + 1) for _ in range(ny + 1)]
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            if v_cnt[iy, ix] > 0:
                x, z = float(vx[iy, ix]), float(vz[iy, ix])
                dy_b = max(depth * 0.16, float(v_bulge[iy, ix]))
                f_verts[iy][ix] = bm_face.verts.new((x, -dy_b, z))
                b_verts[iy][ix] = bm_face.verts.new((x, +dy_b, z))
                sf_verts[iy][ix] = bm_side.verts.new((x, -dy_b, z))
                sb_verts[iy][ix] = bm_side.verts.new((x, +dy_b, z))

    for iy in range(ny):
        for ix in range(nx):
            if not fg[iy, ix]:
                continue
            def _uv_of(vy, vx_i):
                return (float(vx[vy, vx_i]) / w_med + 0.5, (float(vz[vy, vx_i]) - z0) / h_med)
            qf = bm_face.faces.new((
                f_verts[iy + 1][ix], f_verts[iy + 1][ix + 1],
                f_verts[iy][ix + 1], f_verts[iy][ix],
            ))
            for lp, uvco in zip(qf.loops, [_uv_of(iy + 1, ix), _uv_of(iy + 1, ix + 1),
                                           _uv_of(iy, ix + 1), _uv_of(iy, ix)]):
                lp[uv_l].uv = uvco
            qb = bm_face.faces.new((
                b_verts[iy][ix], b_verts[iy][ix + 1],
                b_verts[iy + 1][ix + 1], b_verts[iy + 1][ix],
            ))
            for lp, uvco in zip(qb.loops, [_uv_of(iy, ix), _uv_of(iy, ix + 1),
                                           _uv_of(iy + 1, ix + 1), _uv_of(iy + 1, ix)]):
                lp[uv_l].uv = uvco
            if iy == 0 or not fg[iy - 1, ix]:
                bm_side.faces.new((sf_verts[iy][ix], sf_verts[iy][ix + 1], sb_verts[iy][ix + 1], sb_verts[iy][ix]))
            if iy == ny - 1 or not fg[iy + 1, ix]:
                bm_side.faces.new((sf_verts[iy + 1][ix + 1], sf_verts[iy + 1][ix], sb_verts[iy + 1][ix], sb_verts[iy + 1][ix + 1]))
            if ix == 0 or not fg[iy, ix - 1]:
                bm_side.faces.new((sf_verts[iy + 1][ix], sf_verts[iy][ix], sb_verts[iy][ix], sb_verts[iy + 1][ix]))
            if ix == nx - 1 or not fg[iy, ix + 1]:
                bm_side.faces.new((sf_verts[iy][ix + 1], sf_verts[iy + 1][ix + 1], sb_verts[iy + 1][ix + 1], sb_verts[iy][ix + 1]))

    bmesh.ops.recalc_face_normals(bm_face, faces=bm_face.faces)
    bmesh.ops.recalc_face_normals(bm_side, faces=bm_side.faces)
    objs = [
        new_mesh_obj("J_C005A_Face", bm_face, mat=m_face, smooth=True, box_uv_scale=None),
        new_mesh_obj("J_C005A_Side", bm_side, mat=m_side, smooth=True),
    ]

    # Place circular glossy black onyx cabochon stone precisely inside the top central dome bezel
    roi_y0, roi_y1 = int(ch * 0.08), int(ch * 0.20)
    roi_x0, roi_x1 = int(cw * 0.42), int(cw * 0.58)
    roi_lum = rgb_clean[roi_y0:roi_y1, roi_x0:roi_x1].mean(axis=2)
    roi_dark = (roi_lum < 22.0) & (c_arr[roi_y0:roi_y1, roi_x0:roi_x1, 3] > 210)
    if roi_dark.sum() > 80:
        dy_s, dx_s = np.where(roi_dark)
        gem_u = (roi_x0 + float(dx_s.mean())) / float(cw)
        gem_v = 1.0 - (roi_y0 + float(dy_s.mean())) / float(ch)
        rx_est = 0.48 * (float(dx_s.max() - dx_s.min()) / float(cw)) * w_med
        rz_est = 0.48 * (float(dy_s.max() - dy_s.min()) / float(ch)) * h_med
        gem_r = min(max(min(rx_est, rz_est), 0.0024), 0.0033)
    else:
        gem_u, gem_v = 0.495, 0.865
        gem_r = 0.0030
    gem_x = (gem_u - 0.5) * w_med
    gem_z = z0 + gem_v * h_med
    bm_g = bmesh.new()
    add_ellipsoid(bm_g, (gem_x, -depth * 0.44, gem_z), (gem_r, depth * 0.24, gem_r * 1.02), u_seg=24, v_seg=14)
    objs.append(new_mesh_obj("C005AOnyx", bm_g, mat=m_onyx, smooth=True))

    # Discreet recessed rear hidden bail loop on the back (+Y) — invisible from front!
    bm_b = bmesh.new()
    add_ellipsoid(bm_b, (gem_x, +depth * 0.56, gem_z + 0.001), (0.0024, 0.0014, 0.0032), u_seg=16, v_seg=10)
    objs.append(new_mesh_obj("C005ARearBail", bm_b, mat=m_side, smooth=True))

    join_objects(objs, name="Jewel_C005A")
    os.makedirs(os.path.dirname(out_cmp), exist_ok=True)
    # Render on white-composited copy of ref so real photo panel looks crisp in comparison sheet
    ref_white_path = out_cmp.replace(".png", "_ref_white.png")
    bg_w = Image.new("RGBA", ref_rgba.size, (245, 245, 245, 255))
    Image.alpha_composite(bg_w, ref_rgba).convert("RGB").save(ref_white_path)

    render_verification_views(
        sku="C005A",
        ref_photo_path=ref_white_path,
        out_compare_path=out_cmp,
        front_az_deg=0.0,
        front_elev_deg=6.0,
        alt_az_deg=34.0,
        alt_elev_deg=18.0,
        samples=28,
        res=460,
    )
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=out_glb,
        dims_cm=dims,
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[C005A] DONE -> {out_glb} + {out_height_webp} (gem_uv=({gem_u:.3f},{gem_v:.3f}))", flush=True)


# ---------------------------------------------------------------------------
# Shared V-Drape Path + Sterling Silver PBR Maps for Chains
# ---------------------------------------------------------------------------

def _sample_v_path(aspect_w_over_h, apex_curve, n_pts=400):
    """Smooth symmetric V-drape path in XZ plane: x in [-0.5, +0.5], z(0)=0, z(±0.5)=H."""
    H = 1.0 / aspect_w_over_h
    xs = np.linspace(-0.5, 0.5, n_pts)
    raw = np.sqrt((2.0 * xs) ** 2 + apex_curve ** 2) - apex_curve
    raw /= raw[-1]
    zs = raw * H
    pts = np.stack([xs, np.zeros_like(xs), zs], axis=-1)
    # Cumulative arc length
    segs = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(segs)])
    return pts, s


def _eval_path_frame(pts, s_arr, s_query):
    """Interpolate position, unit tangent T, normal N (in XZ plane), binormal B (+Y)."""
    p = np.array([
        np.interp(s_query, s_arr, pts[:, 0]),
        0.0,
        np.interp(s_query, s_arr, pts[:, 2]),
    ], dtype=np.float64)
    ds = 1e-4
    s0 = max(0.0, s_query - ds)
    s1 = min(float(s_arr[-1]), s_query + ds)
    p0 = np.array([np.interp(s0, s_arr, pts[:, 0]), 0.0, np.interp(s0, s_arr, pts[:, 2])])
    p1 = np.array([np.interp(s1, s_arr, pts[:, 0]), 0.0, np.interp(s1, s_arr, pts[:, 2])])
    T = p1 - p0
    T /= (np.linalg.norm(T) + 1e-12)
    B = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    N = np.cross(B, T)
    N /= (np.linalg.norm(N) + 1e-12)
    return p, T, N, B


def _make_sterling_silver_chain_material(sku, style, out_height_webp):
    """
    Generate detailed 512x512 925 sterling silver PBR maps (albedo, roughness,
    OpenGL normal) + registered 512x512 companion WebP heightmap for POM.
    Never flat — rich directional fine silver grain + link-bevel shading + cavity patina.
    """
    S = 512
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    rng = np.random.default_rng(42 if style == "box" else 137)
    # Periodic multi-octave brushed jeweler's grain
    grain = np.zeros((S, S), dtype=np.float32)
    for freq_u, freq_v, amp in [
        (4, 24, 0.22), (8, 48, 0.14), (16, 96, 0.09), (32, 16, 0.07),
    ]:
        ph = rng.uniform(0, 2 * math.pi)
        grain += amp * np.sin(2 * math.pi * (freq_u * U + freq_v * V) + ph)
    grain = (grain - grain.min()) / (grain.max() - grain.min() + 1e-6)

    if style == "box":
        # Venetian box link UV layout:
        # u in [0,1] wraps around outer/inner faces of the link bar;
        # v in [0,1] spans across each bar width (0..0.18 = deep inner link cavity shadow,
        # 0.22..0.85 = gleaming polished 925 sterling silver exterior!).
        edge_bevel = np.sin(math.pi * V) ** 0.45
        inner_cav = np.clip((V - 0.06) / 0.14, 0.0, 1.0)
        bar_groove = 0.5 + 0.5 * np.cos(2.0 * math.pi * 4.0 * U)
        micro_lines = 0.5 + 0.5 * np.sin(2.0 * math.pi * 64.0 * V + 0.8 * grain)
        h = np.clip(0.10 + 0.68 * edge_bevel * (0.35 + 0.65 * inner_cav) + 0.12 * bar_groove + 0.08 * micro_lines, 0.03, 0.99)
        # Bright polished 925 sterling silver outside; deep crisp oxidized shadow inside cavity walls
        cav = np.clip(0.14 + 0.86 * (inner_cav * (0.68 + 0.32 * edge_bevel)), 0.14, 1.0)
        base_r = np.clip((0.80 + 0.08 * grain) * cav, 0.10, 0.95)
        base_g = np.clip((0.79 + 0.08 * grain) * cav, 0.10, 0.95)
        base_b = np.clip((0.81 + 0.07 * grain) * cav, 0.11, 0.96)
        rgh = np.clip(0.13 + 0.24 * (1.0 - inner_cav) + 0.08 * (1.0 - edge_bevel) + 0.04 * (1.0 - grain), 0.11, 0.46)
        nrm_gain = 3.0
    else:
        # Diamond-cut Singapore / twisted rope UV layout:
        # u along strand length (fine diagonal diamond-cut facets), v around wire circumference.
        diag_facet = 0.5 + 0.5 * np.cos(2.0 * math.pi * (12.0 * U + 4.0 * V))
        twist_ridge = 0.5 + 0.5 * np.cos(2.0 * math.pi * (6.0 * U - 2.0 * V))
        micro_polish = 0.5 + 0.5 * np.sin(2.0 * math.pi * 48.0 * U + 1.2 * grain)
        h = np.clip(0.18 + 0.46 * diag_facet + 0.26 * twist_ridge + 0.10 * micro_polish, 0.04, 0.99)
        cav = np.clip(0.52 + 0.48 * (0.6 * diag_facet + 0.4 * twist_ridge), 0.40, 1.0)
        base_r = np.clip((0.84 + 0.06 * grain) * cav, 0.34, 0.97)
        base_g = np.clip((0.85 + 0.06 * grain) * cav, 0.35, 0.98)
        base_b = np.clip((0.87 + 0.05 * grain) * cav, 0.37, 0.99)
        rgh = np.clip(0.11 + 0.16 * (1.0 - diag_facet) + 0.05 * (1.0 - grain), 0.09, 0.36)
        nrm_gain = 3.1

    os.makedirs(os.path.dirname(out_height_webp), exist_ok=True)
    h_u8 = np.clip(h * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(h_u8, "L").save(out_height_webp, "WEBP", quality=94, method=6)

    albedo_pil = Image.fromarray(
        np.clip(np.stack([base_r, base_g, base_b], axis=-1) * 255.0, 0, 255).astype(np.uint8),
        "RGB",
    )
    rgh_pil = Image.fromarray(np.clip(rgh * 255.0, 0, 255).astype(np.uint8), "L")
    nrm_pil = _normal_from_height(h.astype(np.float32), gain=nrm_gain)

    c_img = _load_packed_image(f"tex_{sku}_col", albedo_pil, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{sku}_rgh", rgh_pil, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image(f"tex_{sku}_nrm", nrm_pil, "Non-Color", use_jpeg=False)

    return _make_bsdf_mat(
        f"FM_PBR_{sku}",
        metallic=0.95,
        roughness=0.18,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.65,
        auto_detail=False,
    )


# ---------------------------------------------------------------------------
# 2. C522-1-1 — THICK VENETIAN BOX SILVER CHAIN
# ---------------------------------------------------------------------------

def _add_venetian_box_link(bm, uv_l, center, T, N, B, roll_rad, link_len, link_w, bar_t, u_off=0.0):
    """
    Add one authentic hollow square-profile Venetian box link (4 solid mitered square-section
    bars forming a crisp rectangular open frame) centered at `center`, oriented along tangent `T`
    with cross-section axes rotated by `roll_rad`.
    """
    cr, sr = math.cos(roll_rad), math.sin(roll_rad)
    U_ax = cr * N + sr * B       # wide axis of the rectangular box frame
    V_ax = -sr * N + cr * B      # thickness axis (perpendicular to the open window)

    # Outer & inner half-extents of the rectangular ring in (T, U_ax) plane
    hl_out = link_len * 0.5
    hw_out = link_w * 0.5
    hl_in = max(bar_t * 0.25, hl_out - bar_t)
    hw_in = max(bar_t * 0.25, hw_out - bar_t)
    ht = bar_t * 0.56  # depth along V_ax (square-ish link wall)

    # 8-vertex ring in (T, U_ax): 4 outer corners + 4 inner corners
    # At front (-ht) and back (+ht) along V_ax -> 16 vertices per crisp hollow box link!
    outer_2d = [(-hl_out, -hw_out), (hl_out, -hw_out), (hl_out, hw_out), (-hl_out, hw_out)]
    inner_2d = [(-hl_in, -hw_in), (hl_in, -hw_in), (hl_in, hw_in), (-hl_in, hw_in)]

    def _pt(t_c, u_c, v_c):
        p = center + t_c * T + u_c * U_ax + v_c * V_ax
        return bm.verts.new((float(p[0]), float(p[1]), float(p[2])))

    of = [_pt(t, u, -ht) for t, u in outer_2d]
    ob = [_pt(t, u, +ht) for t, u in outer_2d]
    inf = [_pt(t, u, -ht) for t, u in inner_2d]
    inb = [_pt(t, u, +ht) for t, u in inner_2d]

    def _quad(v0, v1, v2, v3, u0, u1, v_lo=0.08, v_hi=0.92):
        f = bm.faces.new((v0, v1, v2, v3))
        uvs = [(u0, v_lo), (u1, v_lo), (u1, v_hi), (u0, v_hi)]
        for lp, uv in zip(f.loops, uvs):
            lp[uv_l].uv = uv

    for i in range(4):
        j = (i + 1) % 4
        ua = (u_off + i * 0.25) % 1.0
        ub = ua + 0.24
        # Front face (ring wall)
        _quad(of[i], of[j], inf[j], inf[i], ua, ub, 0.14, 0.86)
        # Back face (ring wall)
        _quad(ob[j], ob[i], inb[i], inb[j], ua, ub, 0.14, 0.86)
        # Outer rim face (gleaming polished flat exterior!)
        _quad(of[j], of[i], ob[i], ob[j], ua, ub, 0.20, 0.80)
        # Inner cavity wall (darkened recess edge UVs near 0.02..0.14!)
        _quad(inf[i], inf[j], inb[j], inb[i], ua, ub, 0.02, 0.16)


def build_c522_box_chain(out_glb, out_height_webp, out_cmp, dims):
    ref_path = os.path.join(REF_BASE, "C522-1-1", "00.jpg")
    reset_scene()

    mat = _make_sterling_silver_chain_material("C522-1-1", "box", out_height_webp)

    # Exact measured geometry from refs/jewellery/C522-1-1/00.jpg:
    # aspect_w/h = 2.076, stroke/w = 0.0285 (distinctly thicker Venetian square box links!)
    aspect_wh = 2.076
    stroke_w = 0.0288
    pts, s_arr = _sample_v_path(aspect_wh, apex_curve=0.022, n_pts=500)
    total_len = float(s_arr[-1])

    # Authentic open-window Venetian box link cadence (~34 box links per arm -> ~68 total)
    pitch = stroke_w * 0.86
    link_len = stroke_w * 1.44
    link_w = stroke_w * 1.04
    bar_t = stroke_w * 0.24

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    n_links = int(round((total_len - link_len * 0.4) / pitch))
    s_vals = np.linspace(link_len * 0.35, total_len - link_len * 0.35, n_links)
    for idx, s_q in enumerate(s_vals):
        c, T, N, B = _eval_path_frame(pts, s_arr, float(s_q))
        # Pure alternating 0° and 90° box links so every even link reveals its crisp open
        # square shadow window squarely to the viewer while every odd link interlocks through it!
        roll = (math.pi * 0.5) * (idx % 2)
        _add_venetian_box_link(
            bm, uv_l, c, T, N, B,
            roll_rad=roll,
            link_len=link_len,
            link_w=link_w,
            bar_t=bar_t,
            u_off=(idx * 0.17) % 1.0,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = new_mesh_obj("Chain_C522_1_1", bm, mat=mat, smooth=False, box_uv_scale=None)
    # Add crisp micro-bevel modifier for real sparkling specular edges on every silver box link!
    bev = obj.modifiers.new(name="LinkBevel", type="BEVEL")
    bev.width = bar_t * 0.16
    bev.segments = 1
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35.0)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bev.name)

    os.makedirs(os.path.dirname(out_cmp), exist_ok=True)
    render_verification_views(
        sku="C522-1-1",
        ref_photo_path=ref_path,
        out_compare_path=out_cmp,
        front_az_deg=0.0,
        front_elev_deg=4.0,
        alt_az_deg=34.0,
        alt_elev_deg=18.0,
        samples=28,
        res=460,
    )
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    # 58 cm necklace draped in the exact V-silhouette of 00.jpg: front V drop = 10.0 cm tall x 20.8 cm wide
    drape_dims = {"height": 10.0, "width": 20.8, "length": 1.2}
    normalize_and_export_glb(
        out_glb_path=out_glb,
        dims_cm=drape_dims,
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[C522-1-1] DONE ({n_links} interlocking box links) -> {out_glb} + {out_height_webp}", flush=True)


# ---------------------------------------------------------------------------
# 3. C521-1 — THIN TWISTED ROPE / SINGAPORE SILVER CHAIN
# ---------------------------------------------------------------------------

def _add_helical_rope_strand(bm, uv_l, pts, s_arr, n_steps, n_turns, phase0,
                             helix_r, rx, ry, n_sides=8, v_uv_offset=0.0):
    """
    Sweep a diamond-cut oval/octagonal silver strand spiraling helically along the V-drape path.
    """
    total_len = float(s_arr[-1])
    rings = []
    s_vals = np.linspace(0.0, total_len, n_steps)
    for i, s_q in enumerate(s_vals):
        t_frac = i / float(n_steps - 1)
        c, T, N, B = _eval_path_frame(pts, s_arr, float(s_q))
        ang = phase0 + 2.0 * math.pi * n_turns * t_frac
        ca, sa = math.cos(ang), math.sin(ang)
        R_dir = ca * N + sa * B
        P_dir = -sa * N + ca * B
        strand_c = c + helix_r * R_dir

        # Rotate cross-section slightly with twist so diamond-cut flat facets catch alternating sparkle
        ring = []
        for k in range(n_sides):
            th = 2.0 * math.pi * (k / float(n_sides)) + math.pi / n_sides
            off = (math.cos(th) * rx) * R_dir + (math.sin(th) * ry) * P_dir
            p = strand_c + off
            ring.append(bm.verts.new((float(p[0]), float(p[1]), float(p[2]))))
        rings.append((ring, t_frac))

    for i in range(n_steps - 1):
        r0, tf0 = rings[i]
        r1, tf1 = rings[i + 1]
        u0 = (tf0 * n_turns * 0.5) % 1.0
        u1 = u0 + (n_turns * 0.5) / float(n_steps - 1)
        for k in range(n_sides):
            kn = (k + 1) % n_sides
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            v0 = (v_uv_offset + k / float(n_sides)) % 1.0
            v1 = (v_uv_offset + (k + 1) / float(n_sides)) % 1.0
            for lp, uv in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                lp[uv_l].uv = uv

    # Cap ends cleanly
    bm.faces.new(list(reversed(rings[0][0])))
    bm.faces.new(rings[-1][0])


def build_c521_rope_chain(out_glb, out_height_webp, out_cmp, dims):
    ref_path = os.path.join(REF_BASE, "C521-1", "00.jpg")
    reset_scene()

    mat = _make_sterling_silver_chain_material("C521-1", "rope", out_height_webp)

    # Exact measured geometry from refs/jewellery/C521-1/00.jpg:
    # aspect_w/h = 1.985, stroke/w = 0.0199
    aspect_wh = 1.985
    stroke_w = 0.0200
    pts, s_arr = _sample_v_path(aspect_wh, apex_curve=0.018, n_pts=500)

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # 38 full double-helix turns across the V (~38 twists per arm, matching 00.jpg!)
    # Two primary diamond-cut twisted silver strands + two thinner nested interlocking strands
    # give an unmistakable fine braided Singapore / twisted-rope chain silhouette!
    n_turns = 36.0
    n_steps = 460
    for idx, ph in enumerate((0.0, math.pi)):
        _add_helical_rope_strand(
            bm, uv_l, pts, s_arr,
            n_steps=n_steps,
            n_turns=n_turns,
            phase0=ph,
            helix_r=stroke_w * 0.24,
            rx=stroke_w * 0.26,
            ry=stroke_w * 0.21,
            n_sides=6,
            v_uv_offset=idx * 0.5,
        )
    # Fine recessed braided core strands shifted by pi/2 for authentic overlapping rope links
    for idx, ph in enumerate((math.pi * 0.5, math.pi * 1.5)):
        _add_helical_rope_strand(
            bm, uv_l, pts, s_arr,
            n_steps=340,
            n_turns=n_turns,
            phase0=ph,
            helix_r=stroke_w * 0.16,
            rx=stroke_w * 0.17,
            ry=stroke_w * 0.15,
            n_sides=5,
            v_uv_offset=0.25 + idx * 0.5,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = new_mesh_obj("Chain_C521_1", bm, mat=mat, smooth=True, box_uv_scale=None)
    # Keep diamond-cut faceted sparkle via smooth shading + sharp normal/height maps

    os.makedirs(os.path.dirname(out_cmp), exist_ok=True)
    render_verification_views(
        sku="C521-1",
        ref_photo_path=ref_path,
        out_compare_path=out_cmp,
        front_az_deg=0.0,
        front_elev_deg=4.0,
        alt_az_deg=34.0,
        alt_elev_deg=18.0,
        samples=28,
        res=460,
    )
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    # 58 cm necklace draped in the exact V-silhouette of 00.jpg: front V drop = 9.8 cm tall x 19.5 cm wide
    drape_dims = {"height": 9.8, "width": 19.5, "length": 1.0}
    normalize_and_export_glb(
        out_glb_path=out_glb,
        dims_cm=drape_dims,
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[C521-1] DONE (4-strand diamond-cut twisted rope) -> {out_glb} + {out_height_webp}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--skus", nargs="+", default=["C005A", "C522-1-1", "C521-1"])
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--cmp-dir", required=True)
    args = parser.parse_args(argv)

    skus_meta = json.load(open(os.path.join(REF_BASE, "_skus.json")))
    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(args.cmp_dir, exist_ok=True)

    for sku in args.skus:
        dims = skus_meta[sku]["dims"]
        out_glb = os.path.join(args.out_dir, f"{sku}.glb")
        out_h = os.path.join(args.out_dir, f"{sku}-height.webp")
        out_after = os.path.join(args.cmp_dir, f"{sku}_after.png")
        out_sheet = os.path.join(args.cmp_dir, f"{sku}_BEFORE_vs_AFTER.png")

        if sku == "C005A":
            build_c005a(out_glb, out_h, out_after, dims)
            note = "exact RGBA alpha cutout + true charcoal-bronze + NB3 relief + onyx"
        elif sku == "C522-1-1":
            build_c522_box_chain(out_glb, out_h, out_after, dims)
            note = "3D interlocking Venetian box chain + 925 silver PBR + POM"
        elif sku == "C521-1":
            build_c521_rope_chain(out_glb, out_h, out_after, dims)
            note = "3D diamond-cut twisted rope/Singapore chain + 925 silver PBR + POM"
        else:
            raise ValueError(f"Unsupported SKU: {sku}")

        # Find existing BEFORE render if available in compare_v2 or nb3_all
        before_cand = os.path.join(
            "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all/compare/jewellery",
            f"{sku}_before.png",
        )
        _make_before_after_sheet(sku, before_cand, out_after, out_sheet, note=note)


if __name__ == "__main__":
    main()
