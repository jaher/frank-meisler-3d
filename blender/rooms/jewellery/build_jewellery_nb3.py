"""
Nano Banana 3 Openwork Jewellery Relief Builder (48 non-v3_sculpt Jewellery SKUs).

Upgrades frank-meisler.com medallions, pendants, mezuzah pendants, hamsas, and astrolabes
using Muse's pixel-registered Nano Banana 3 enhanced_photo, height, and OpenGL-verified normal maps:
  - Computes the exact medallion crop box (x0, y0, x1, y1) on enhanced_photo and applies the
    IDENTICAL crop box to height and normal_gl for 100.0% pixel registration.
  - Exports companion 512x512 WebP heightmap (<out_dir>/<SKU>-height.webp) aligned verbatim
    with FM_J_<SKU>_Face UVs for 512-layer POM in Three.js.
  - Uses NB3 OpenGL normal map (replacing Sobel luminance) + NB3 height-guided 3D bulge
    + 768px crisp sRGB albedo.

Usage (called by integrate_nb3_all.py via Blender):
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/jewellery/build_jewellery_nb3.py -- \
    --sku X200 --nb3-work /path/to/nb3_work --out-glb /path/to/X200.glb \
    --out-height /path/to/X200-height.webp --out-cmp /path/to/X200_cmp.png
"""

import argparse
import json
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from PIL import Image, ImageFilter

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


def _compute_medallion_crop_box(im, is_mezuzah=False, full_image=False, trim_bottom_frac=0.0):
    rgb = np.array(im)
    H, W = rgb.shape[:2]
    corners = np.vstack([rgb[0, :6], rgb[-1, :6], rgb[0, -6:], rgb[-1, -6:]])
    bg = np.median(corners, axis=0)
    raw_fg = np.linalg.norm(rgb.astype(np.float32) - bg[None, None, :], axis=2) > 26.0
    rc = raw_fg.sum(axis=1) / float(W)
    ys_all = np.where(rc > 0.01)[0]
    y_bot = int(ys_all[-1]) if len(ys_all) else H - 1

    if full_image:
        y_top = int(ys_all[0]) if len(ys_all) else 0
    else:
        neck_thr = 0.052 if is_mezuzah else 0.078
        y_lo = int(H * 0.44)
        y_peak = y_lo + int(np.argmax(rc[y_lo:y_bot + 1]))
        y_top = y_peak
        while y_top > 0 and rc[y_top] > neck_thr:
            y_top -= 1
        y_top = max(0, y_top - int(H * 0.010))

    sub = raw_fg[y_top:y_bot + 1, :]
    xs = np.where(sub.any(axis=0))[0]
    x0 = max(0, int(xs[0]) - 2) if len(xs) else 0
    x1 = min(W, int(xs[-1]) + 3) if len(xs) else W
    y0 = max(0, y_top - 2)
    y1 = min(H, y_bot + 3)
    if trim_bottom_frac > 0.0:
        ch = y1 - y0
        y1 = y0 + max(16, int(round(ch * (1.0 - trim_bottom_frac))))
    return (x0, y0, x1, y1)


def make_openwork_jewel_relief_nb3(
    name,
    crop_col,
    crop_h,
    crop_nrm,
    out_height_webp,
    width,
    height,
    depth,
    z0,
    mats,
    side_mat_key="silver",
    nx=76,
    ny=92,
    metallic=0.60,
    roughness=0.28,
    bg_thresh=28.0,
    albedo_gain=0.80,
):
    # Export registered 512x512 companion heightmap for Three.js 512-layer POM
    os.makedirs(os.path.dirname(out_height_webp), exist_ok=True)
    crop_h.resize((512, 512), Image.LANCZOS).save(out_height_webp, "WEBP", quality=94, method=6)

    # Crisp 768px packed sRGB photo albedo + NB3 OpenGL normal + height-modulated roughness
    tex_im = crop_col.copy()
    tex_im.thumbnail((768, 768), Image.LANCZOS)
    TW, TH = tex_im.size
    if albedo_gain != 1.0:
        t_arr = np.clip(np.array(tex_im, dtype=np.float32) * albedo_gain, 0, 255).astype(np.uint8)
        tex_im_col = Image.fromarray(t_arr, "RGB")
    else:
        tex_im_col = tex_im

    nrm_im = crop_nrm.resize((TW, TH), Image.LANCZOS)
    h_tex = crop_h.resize((TW, TH), Image.LANCZOS)
    h_arr = np.asarray(h_tex, dtype=np.float32) / 255.0
    r_lo = max(0.10, roughness - 0.14)
    r_hi = min(0.74, roughness + 0.28)
    r_arr = np.clip(r_hi - h_arr * (r_hi - r_lo), 0.08, 0.82)
    r_pil = Image.fromarray((r_arr * 255.0).astype(np.uint8), mode="L").resize((384, 384), Image.LANCZOS)

    c_img = _load_packed_image(f"tex_{name}_col", tex_im_col, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image(f"tex_{name}_nrm", nrm_im, "Non-Color", use_jpeg=False)
    m_face = _make_bsdf_mat(
        f"FM_{name}_Face",
        metallic=metallic,
        roughness=roughness,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.90,
        auto_detail=False,
    )
    m_side = mats[side_mat_key]

    small = crop_col.resize((nx, ny), Image.BILINEAR)
    arr = np.array(small)
    fg = bj._detect_bg_mask(arr, thresh=bg_thresh)

    # 1-pass morphological close on single-pixel pinholes inside metal
    fg_pad = np.pad(fg, 1, mode="constant", constant_values=False)
    nbrs = (
        fg_pad[:-2, 1:-1].astype(int)
        + fg_pad[2:, 1:-1].astype(int)
        + fg_pad[1:-1, :-2].astype(int)
        + fg_pad[1:-1, 2:].astype(int)
    )
    fg = fg | (nbrs >= 3)

    # True NB3 height-guided 3D sculptural bulge blended with smooth chamfer rim rounding
    dist = bj._chamfer_distance(fg)
    h_small = np.asarray(
        crop_h.filter(ImageFilter.GaussianBlur(radius=1.5)).resize((nx, ny), Image.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    half_t = depth * 0.5
    bulge_cell = np.clip(np.sqrt(np.clip(dist / 3.8, 0.0, 1.0)), 0.18, 1.0) * half_t * (0.68 + 0.36 * h_small)
    bulge_cell = np.where(fg, bulge_cell, 0.0)

    v_sum = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    v_cnt = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            v_sum[dy:dy + ny, dx:dx + nx] += bulge_cell
            v_cnt[dy:dy + ny, dx:dx + nx] += fg.astype(np.float32)
    v_bulge = np.where(v_cnt > 0, v_sum / np.maximum(v_cnt, 1.0), 0.0)
    v_bulge = np.where(v_cnt < 4.0, v_bulge * 0.58, v_bulge)

    vx = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    vz = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for iy in range(ny + 1):
        v_img = iy / float(ny)
        vz[iy, :] = z0 + (1.0 - v_img) * height
    for ix in range(nx + 1):
        u = ix / float(nx)
        vx[:, ix] = (u - 0.5) * width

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

    for _ in range(4):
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
                dy_b = max(depth * 0.14, float(v_bulge[iy, ix]))
                f_verts[iy][ix] = bm_face.verts.new((x, -dy_b, z))
                b_verts[iy][ix] = bm_face.verts.new((x, +dy_b, z))
                sf_verts[iy][ix] = bm_side.verts.new((x, -dy_b, z))
                sb_verts[iy][ix] = bm_side.verts.new((x, +dy_b, z))

    for iy in range(ny):
        for ix in range(nx):
            if not fg[iy, ix]:
                continue
            def _uv_of(vy, vx_i):
                return (float(vx[vy, vx_i]) / width + 0.5, (float(vz[vy, vx_i]) - z0) / height)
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
    return [
        new_mesh_obj(f"{name}_Face", bm_face, mat=m_face, smooth=True, box_uv_scale=None),
        new_mesh_obj(f"{name}_Side", bm_side, mat=m_side, smooth=True),
    ]


def build_jewel_nb3(sku, enh_im, h_im, nrm_im, out_height_webp, mats):
    mats = bj._make_jewel_extra_mats(mats)

    def _crops(is_mezuzah=False, full_image=False, trim_bottom_frac=0.0):
        box = _compute_medallion_crop_box(enh_im, is_mezuzah=is_mezuzah, full_image=full_image, trim_bottom_frac=trim_bottom_frac)
        return enh_im.crop(box), h_im.crop(box), nrm_im.crop(box)

    if sku in ("X200", "X210"):
        is_triple = sku == "X210"
        c_col, c_h, c_nrm = _crops(is_mezuzah=False, full_image=True, trim_bottom_frac=0.054)
        cw, ch = c_col.size
        h_med = 0.035 if is_triple else 0.032
        w_med = h_med * (cw / float(ch))
        return make_openwork_jewel_relief_nb3(
            f"J_{sku}", c_col, c_h, c_nrm, out_height_webp,
            width=w_med, height=h_med, depth=0.0068 if is_triple else 0.0052, z0=0.0, mats=mats,
            side_mat_key="gold" if is_triple else "silver_satin",
            nx=84, ny=96, metallic=0.52, roughness=0.28, bg_thresh=38.0, albedo_gain=0.76,
        )

    if sku in ("C018", "C019", "C021", "C023", "C024", "CK19"):
        is_key = sku in ("C023", "C024", "CK19")
        full_img = sku == "C021"
        c_col, c_h, c_nrm = _crops(is_mezuzah=True, full_image=full_img)
        cw, ch = c_col.size
        h_med = 0.050
        w_med = h_med * (cw / float(ch))
        objs = make_openwork_jewel_relief_nb3(
            f"J_{sku}", c_col, c_h, c_nrm, out_height_webp,
            width=w_med, height=h_med, depth=0.0095, z0=0.0, mats=mats,
            side_mat_key="silver_satin", nx=48, ny=104, metallic=0.56, roughness=0.28,
            bg_thresh=26.0, albedo_gain=0.80,
        )
        bm_g = bmesh.new()
        add_ellipsoid(bm_g, (0.0, -0.0048, h_med * 0.87), (0.0022, 0.0016, 0.0022))
        objs.append(new_mesh_obj(f"{sku}Gem", bm_g, mat=mats["sapphire_gem"], smooth=True))
        if is_key:
            objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0028))
            objs.extend(bj._make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
        else:
            objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0034))
        return objs

    if sku in ("C100", "C100A", "C100B", "C022"):
        is_mb = sku in ("C100A", "C100B")
        is_key = sku == "C022"
        full_img = is_mb
        iris_key = "gold" if sku == "C100A" else ("silver" if sku == "C100B" else "sapphire_gem")
        c_col, c_h, c_nrm = _crops(is_mezuzah=False, full_image=full_img)
        cw, ch = c_col.size
        h_med = 0.046
        w_med = h_med * (cw / float(ch))
        objs = make_openwork_jewel_relief_nb3(
            f"J_{sku}", c_col, c_h, c_nrm, out_height_webp,
            width=w_med, height=h_med, depth=0.0110, z0=0.0, mats=mats,
            side_mat_key="matt_black" if is_mb else "silver_satin",
            nx=68, ny=88,
            metallic=0.42 if is_mb else 0.58,
            roughness=0.54 if is_mb else 0.25,
            bg_thresh=30.0 if is_mb else 26.0,
            albedo_gain=0.62 if is_mb else 0.80,
        )
        if is_mb:
            bm_i = bmesh.new()
            add_ellipsoid(bm_i, (0.0, -0.0054, h_med * 0.515), (0.0030, 0.0020, 0.0030))
            objs.append(new_mesh_obj(f"{sku}EyeIris", bm_i, mat=mats[iris_key], smooth=True))
        if is_key:
            objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="silver", r=0.0032))
            objs.extend(bj._make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
        elif not full_img:
            objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="silver", r=0.0034))
        return objs

    if sku == "C120":
        c_col, c_h, c_nrm = _crops(is_mezuzah=False, full_image=False)
        cw, ch = c_col.size
        h_med = 0.052
        w_med = h_med * (cw / float(ch))
        objs = make_openwork_jewel_relief_nb3(
            "J_C120", c_col, c_h, c_nrm, out_height_webp,
            width=w_med, height=h_med, depth=0.011, z0=0.0, mats=mats,
            side_mat_key="silver_satin", nx=68, ny=88, metallic=0.56, roughness=0.28,
            bg_thresh=26.0, albedo_gain=0.80,
        )
        bm_gr = bmesh.new()
        for gx, gz in [(-0.004, 0.022), (0.0, 0.022), (0.004, 0.022),
                       (-0.003, 0.017), (0.002, 0.017), (0.0, 0.012)]:
            add_ellipsoid(bm_gr, (gx, -0.0058, gz), (0.0022, 0.0022, 0.0022))
        objs.append(new_mesh_obj("C120Grapes", bm_gr, mat=mats["gold"], smooth=True))
        objs.extend(bj._make_bail("C120", h_med - 0.001, mats, mat_key="gold", r=0.0038))
        return objs

    # Oval Jerusalem-frame zodiac & symbol pendants / key holders
    is_mb = sku == "C005A"
    is_key = sku.startswith("CK")
    c_col, c_h, c_nrm = _crops(is_mezuzah=False, full_image=is_mb)
    cw, ch = c_col.size
    h_med = 0.048
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief_nb3(
        f"J_{sku}", c_col, c_h, c_nrm, out_height_webp,
        width=w_med, height=h_med, depth=0.0068, z0=0.0, mats=mats,
        side_mat_key="matt_black" if is_mb else "silver_satin",
        nx=76, ny=92,
        metallic=0.42 if is_mb else 0.56,
        roughness=0.54 if is_mb else 0.28,
        bg_thresh=30.0 if is_mb else 28.0,
        albedo_gain=0.55 if is_mb else 0.80,
    )
    gem_mat = mats["black_granite"] if is_mb else mats["eilat_gem"]
    bm_g = bmesh.new()
    add_ellipsoid(bm_g, (0.0, -0.0033, h_med * 0.845), (0.0026, 0.0016, 0.0026))
    objs.append(new_mesh_obj(f"{sku}Gem", bm_g, mat=gem_mat, smooth=True))
    if is_key:
        objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0032))
        objs.extend(bj._make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
    else:
        objs.extend(bj._make_bail(sku, h_med - 0.001, mats, mat_key="matt_black" if is_mb else "gold", r=0.0038))
    return objs


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--sku", required=True)
    parser.add_argument("--nb3-work", required=True)
    parser.add_argument("--out-glb", required=True)
    parser.add_argument("--out-height", required=True)
    parser.add_argument("--out-cmp", required=True)
    args = parser.parse_args(argv)

    skus_meta = json.load(open(os.path.join(bj.REF_BASE, "_skus.json")))
    dims = skus_meta[args.sku]["dims"]
    ref_path, _ = bj._open_ref_rgb(args.sku)

    enh_im = Image.open(os.path.join(args.nb3_work, "enhanced_photo.png")).convert("RGB")
    h_im = Image.open(os.path.join(args.nb3_work, "height.png")).convert("L").resize(enh_im.size, Image.LANCZOS)
    nrm_im = Image.open(os.path.join(args.nb3_work, "normal_gl.png")).convert("RGB").resize(enh_im.size, Image.LANCZOS)

    reset_scene()
    mats = get_material_palette()
    objs = build_jewel_nb3(args.sku, enh_im, h_im, nrm_im, args.out_height, mats)
    join_objects(objs, name=f"Jewel_{args.sku}")

    os.makedirs(os.path.dirname(args.out_cmp), exist_ok=True)
    render_verification_views(
        sku=args.sku,
        ref_photo_path=ref_path,
        out_compare_path=args.out_cmp,
        front_az_deg=0.0,
        front_elev_deg=6.0,
        alt_az_deg=34.0,
        alt_elev_deg=18.0,
        samples=24,
        res=460,
    )
    os.makedirs(os.path.dirname(args.out_glb), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=args.out_glb,
        dims_cm=dims,
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[{args.sku}] JEWELLERY NB3 OK -> {args.out_glb} + {args.out_height}", flush=True)


if __name__ == "__main__":
    main()
