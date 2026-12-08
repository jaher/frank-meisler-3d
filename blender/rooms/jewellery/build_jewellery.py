"""
Bespoke Blender model builders for ALL 56 unique SKUs in Room 13: JEWELLERY (108 catalog pieces).

Modeled directly from frank-meisler.com photography:
  - 34 Oval Jerusalem-Frame Zodiac & Symbol Pendants / Key Holders:
      C001..C012 (12 Zodiacs), C005A (Matt Black Taurus), C014 (Menorah),
      C026 (Onyx Star of David), C027 (Onyx Chai), C028 (Cross), C029 (Orthodox Cross),
      CK01..CK12 (12 Zodiac Key Holders), CK014, CK026, CK027, CK28, CK029
  - 6 Miniature Jerusalem Sphere Pendants / Key Chains:
      C015 (2-tone), C015-G (gold), C015-S (silver), CK015, CK015-G, CK015-S
  - 6 Miniature Mezuzah Pendants / Key Holders:
      C018, C019, C021, C023, C024, CK19
  - 5 Hamsa & Grape Pendants / Key Holders:
      C100, C100A (Matt Black Gold), C100B (Matt Black Silver), C022 (Hamsa Key Holder), C120 (Grape)
  - 2 Sterling Silver Chains:
      C521-1 (Thin), C522-1-1 (Thick)
  - 2 Zodiac Gem Astrolabe Medallions:
      X200 (Silver/Rose-Gold Ruby), X210 (Triple-Layer Gold/Enamel Sapphire)
"""

import math
import os
import sys
import json
from collections import deque

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from PIL import Image

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_filigree_metal_material,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewellery"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jewellery"
GLB_BASE = "/workspace/models/jewellery"


def _open_ref_rgb(sku):
    d = os.path.join(REF_BASE, sku)
    files = sorted(f for f in os.listdir(d) if not f.startswith("_"))
    p = os.path.join(d, files[0])
    im = Image.open(p)
    if im.format == "GIF":
        im.seek(0)
    if im.mode == "P":
        im = im.convert("RGBA")
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[3])
        return p, bg
    return p, im.convert("RGB")


def _detect_bg_mask(rgb_arr, thresh=24.0):
    """Return boolean mask of TRUE background pixels (connected to border OR large near-bg holes)."""
    H, W = rgb_arr.shape[:2]
    corners = np.vstack([rgb_arr[0, :6], rgb_arr[-1, :6], rgb_arr[0, -6:], rgb_arr[-1, -6:]])
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb_arr.astype(np.float32) - bg[None, None, :], axis=2)
    is_bg_cand = dist < thresh

    # 1) Border flood-fill gives exterior background cleanly
    visited = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        if is_bg_cand[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if is_bg_cand[H - 1, x]:
            visited[H - 1, x] = True
            q.append((H - 1, x))
    for y in range(H):
        if is_bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if is_bg_cand[y, W - 1] and not visited[y, W - 1]:
            visited[y, W - 1] = True
            q.append((y, W - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < H and 0 <= nx < W and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # 2) Also pierce genuine interior openwork cutouts (connected components of strict-bg pixels with area >= 10)
    strict_bg = (dist < min(18.0, thresh * 0.78)) & (~visited)
    comp_vis = np.zeros((H, W), dtype=bool)
    min_hole_area = max(8, int((H * W) * 0.0011))
    ys_s, xs_s = np.where(strict_bg)
    for sy, sx in zip(ys_s.tolist(), xs_s.tolist()):
        if comp_vis[sy, sx]:
            continue
        comp = []
        cq = deque([(sy, sx)])
        comp_vis[sy, sx] = True
        while cq:
            cy, cx = cq.popleft()
            comp.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < H and 0 <= nx < W and not comp_vis[ny, nx] and strict_bg[ny, nx]:
                    comp_vis[ny, nx] = True
                    cq.append((ny, nx))
        if len(comp) >= min_hole_area:
            for cy, cx in comp:
                visited[cy, cx] = True

    return ~visited  # True = foreground metal/jewelry!


def _auto_medallion_crop(sku, im, is_mezuzah=False, full_image=False):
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
    return im.crop((x0, y0, x1, y1))


def _chamfer_distance(fg_grid):
    """Fast 2D distance transform inside foreground grid (values in grid cells from nearest bg)."""
    ny, nx = fg_grid.shape
    INF = 1e6
    d = np.where(fg_grid, INF, 0.0).astype(np.float32)
    # Forward pass
    for y in range(ny):
        for x in range(nx):
            if d[y, x] == 0.0:
                continue
            v = d[y, x]
            if y > 0:
                v = min(v, d[y - 1, x] + 1.0)
                if x > 0:
                    v = min(v, d[y - 1, x - 1] + 1.414)
                if x + 1 < nx:
                    v = min(v, d[y - 1, x + 1] + 1.414)
            if x > 0:
                v = min(v, d[y, x - 1] + 1.0)
            d[y, x] = v
    # Backward pass
    for y in range(ny - 1, -1, -1):
        for x in range(nx - 1, -1, -1):
            if d[y, x] == 0.0:
                continue
            v = d[y, x]
            if y + 1 < ny:
                v = min(v, d[y + 1, x] + 1.0)
                if x > 0:
                    v = min(v, d[y + 1, x - 1] + 1.414)
                if x + 1 < nx:
                    v = min(v, d[y + 1, x + 1] + 1.414)
            if x + 1 < nx:
                v = min(v, d[y, x + 1] + 1.0)
            d[y, x] = v
    return d


def make_openwork_jewel_relief(name, crop_im, width, height, depth, z0, mats,
                               side_mat_key="silver", nx=68, ny=84,
                               metallic=0.62, roughness=0.28, bg_thresh=28.0,
                               albedo_gain=0.84):
    """
    Build a watertight, boundary-smoothed 3D sculpted openwork relief mesh directly from the real jewelry photo!
    - Pierces exterior AND interior openwork voids cleanly (zero white background boxes!)
    - Applies 3-pass Laplacian smoothing on boundary contour vertices to eliminate grid stair-stepping!
    - Rounds front & back sculptural relief depth using chamfer distance + luminance micro-relief
    - Adds solid cast metallic side walls along every pierced contour edge
    - Maps crisp 512px sRGB photo + Sobel normal map to front and back
    """
    # Prepare packed PBR texture (clean cropped photo with rich museum metal contrast, max 512px)
    tex_im = crop_im.copy()
    tex_im.thumbnail((512, 512), Image.LANCZOS)
    if albedo_gain != 1.0:
        t_arr = np.clip(np.array(tex_im, dtype=np.float32) * albedo_gain, 0, 255).astype(np.uint8)
        tex_im_col = Image.fromarray(t_arr, "RGB")
    else:
        tex_im_col = tex_im
    c_img = _load_packed_image(f"tex_{name}_col", tex_im_col, "sRGB", use_jpeg=True)
    gray_l = tex_im.convert("L")
    n_img = _load_normal_image(f"tex_{name}_nrm", gray_l, strength=2.7)
    g_arr = np.asarray(gray_l, dtype=np.float32) / 255.0
    r_lo = max(0.10, roughness - 0.14)
    r_hi = min(0.74, roughness + 0.28)
    r_arr = np.clip(r_hi - g_arr * (r_hi - r_lo), 0.08, 0.82)
    r_pil = Image.fromarray((r_arr * 255.0).astype(np.uint8), mode="L").resize((256, 256), Image.LANCZOS)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    m_face = _make_bsdf_mat(f"FM_{name}_Face", metallic=metallic, roughness=roughness,
                            color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.86)
    m_side = mats[side_mat_key]

    # Sample crop onto (nx, ny) cell grid for geometry silhouette & relief height
    small = crop_im.resize((nx, ny), Image.BILINEAR)
    arr = np.array(small)
    fg = _detect_bg_mask(arr, thresh=bg_thresh)

    # 1-pass morphological safety close on single-pixel pinholes inside metal
    fg_pad = np.pad(fg, 1, mode="constant", constant_values=False)
    nbrs = (fg_pad[:-2, 1:-1].astype(int) + fg_pad[2:, 1:-1].astype(int)
            + fg_pad[1:-1, :-2].astype(int) + fg_pad[1:-1, 2:].astype(int))
    fg = fg | (nbrs >= 3)

    # Smooth distance-field sculptural bulge (in image coords: row 0 = top -> Z = z0 + height)
    dist = _chamfer_distance(fg)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    half_t = depth * 0.5
    bulge_cell = np.clip(np.sqrt(np.clip(dist / 3.8, 0.0, 1.0)), 0.18, 1.0) * half_t * (0.76 + 0.24 * lum)
    bulge_cell = np.where(fg, bulge_cell, 0.0)

    # Average cell bulge onto (ny+1, nx+1) corner vertices
    v_sum = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    v_cnt = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            v_sum[dy:dy + ny, dx:dx + nx] += bulge_cell
            v_cnt[dy:dy + ny, dx:dx + nx] += fg.astype(np.float32)
    v_bulge = np.where(v_cnt > 0, v_sum / np.maximum(v_cnt, 1.0), 0.0)
    v_bulge = np.where(v_cnt < 4.0, v_bulge * 0.58, v_bulge)

    # Compute smooth (x, z) vertex positions with 3-pass Laplacian smoothing on boundary contour vertices!
    vx = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    vz = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for iy in range(ny + 1):
        v_img = iy / float(ny)
        vz[iy, :] = z0 + (1.0 - v_img) * height
    for ix in range(nx + 1):
        u = ix / float(nx)
        vx[:, ix] = (u - 0.5) * width

    # Collect boundary contour adjacency for razor-smooth curved cast rims (zero grid stair-stepping!)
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
            # UV derived from actual smoothed vertex positions so photo stays locked with zero stretch!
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


def _make_torus_loop(name, radius, tube_r, center, rot_euler, mat, major_seg=24, minor_seg=10):
    bm = bmesh.new()
    pts = []
    for i in range(major_seg + 1):
        a = (i / major_seg) * math.tau
        pts.append(((math.cos(a) * radius, 0.0, math.sin(a) * radius), tube_r, tube_r))
    loft_tube(bm, pts, segs=minor_seg, cap_start=False, cap_end=False)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler(rot_euler).to_matrix(), verts=bm.verts)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def _make_bail(prefix, z_top, mats, mat_key="gold", r=0.0036):
    return [_make_torus_loop(f"{prefix}Bail", r, r * 0.28, (0, 0, z_top + r * 0.72), (0, 0, 0), mats[mat_key])]


def _make_key_holder_hardware(prefix, z_attach, mats, mat_key="silver"):
    """Frank Meisler signature sterling silver horseshoe carabiner key ring + 3 interlocking oval chain links!"""
    objs = []
    m = mats[mat_key]
    # 3 alternating oval chain links rising cleanly from z_attach
    z = z_attach + 0.002
    for i in range(3):
        bm = bmesh.new()
        pts = []
        for k in range(17):
            a = (k / 16.0) * math.tau
            pts.append(((math.cos(a) * 0.0032, 0.0, math.sin(a) * 0.0052), 0.0010, 0.0010))
        loft_tube(bm, pts, segs=8, cap_start=False, cap_end=False)
        if i % 2 == 1:
            bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Euler((0, 0, math.pi / 2)).to_matrix(), verts=bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0, 0, z + 0.0045)))
        objs.append(new_mesh_obj(f"{prefix}Lk_{i}", bm, mat=m, smooth=True))
        z += 0.0080

    # Signature cast silver horseshoe key-holder collar + arched loop (matches exact Frank Meisler key ring!)
    objs.append(make_beveled_box(f"{prefix}KeyPlate", (0.0145, 0.0032, 0.0085), (0, 0, z + 0.005), bevel=0.0008, mat=m))
    # Horseshoe arch rising from plate shoulders
    bm_a = bmesh.new()
    arch_pts = []
    for k in range(25):
        t = k / 24.0
        a = -0.28 * math.pi + t * 1.56 * math.pi
        ax = math.cos(a) * 0.0128
        az = z + 0.0205 + math.sin(a) * 0.0145
        arch_pts.append(((ax, 0.0, az), 0.0022, 0.0018))
    loft_tube(bm_a, arch_pts, segs=10)
    objs.append(new_mesh_obj(f"{prefix}KeyArch", bm_a, mat=m, smooth=True))
    return objs


def _make_jewel_extra_mats(mats):
    mats["matt_black"] = _make_bsdf_mat(
        "FM_MattBlackMetal", base_color=(0.045, 0.046, 0.050, 1.0),
        metallic=0.45, roughness=0.56, coat=0.05
    )
    mats["eilat_gem"] = _make_bsdf_mat(
        "FM_EilatEmerald", base_color=(0.012, 0.22, 0.15, 1.0),
        metallic=0.04, roughness=0.10, coat=1.0, coat_roughness=0.06
    )
    mats["sapphire_gem"] = _make_bsdf_mat(
        "FM_SapphireGem", base_color=(0.018, 0.065, 0.36, 1.0),
        metallic=0.05, roughness=0.10, coat=1.0, coat_roughness=0.05
    )
    return mats


# =====================================================================
# FAMILY A: 34 OVAL JERUSALEM-FRAME PENDANTS & KEY HOLDERS
# =====================================================================
def _build_oval_jerusalem_jewel(sku, mats, is_key=False, is_matt_black=False):
    _, im = _open_ref_rgb(sku)
    crop = _auto_medallion_crop(sku, im, is_mezuzah=False, full_image=is_matt_black)
    cw, ch = crop.size
    h_med = 0.048
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief(
        f"J_{sku}", crop, width=w_med, height=h_med, depth=0.0068, z0=0.0, mats=mats,
        side_mat_key="matt_black" if is_matt_black else "silver_satin",
        nx=76, ny=92,
        metallic=0.42 if is_matt_black else 0.54,
        roughness=0.54 if is_matt_black else 0.28,
        bg_thresh=30.0 if is_matt_black else 28.0,
        albedo_gain=0.52 if is_matt_black else 0.76,
    )
    # 3D gleaming top cabochon gemstone (deep Eilat emerald-teal or black onyx for C005A)
    gem_mat = mats["black_granite"] if is_matt_black else mats["eilat_gem"]
    bm_g = bmesh.new()
    add_ellipsoid(bm_g, (0.0, -0.0033, h_med * 0.845), (0.0026, 0.0016, 0.0026))
    objs.append(new_mesh_obj(f"{sku}Gem", bm_g, mat=gem_mat, smooth=True))

    if is_key:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0032))
        objs.extend(_make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
    else:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="matt_black" if is_matt_black else "gold", r=0.0038))
    return objs


# =====================================================================
# FAMILY B: 6 MINIATURE JERUSALEM SPHERE PENDANTS & KEY CHAINS
# =====================================================================
def _build_mini_jerusalem_sphere_jewel(sku, mats, finish="two_tone", is_key=False):
    R = 0.0165
    cz = R
    objs = []
    if finish == "gold":
        m_low = make_filigree_metal_material(f"FM_{sku}Low", (212, 162, 56), (72, 48, 14), pattern="stone", roughness=0.25)
        m_wall = make_filigree_metal_material(f"FM_{sku}Wall", (220, 172, 64), (82, 56, 18), pattern="stone", roughness=0.24)
        m_roof, m_cav = mats["gold_polished"], mats["bronze_dark"]
        bail_k, key_k = "gold", "gold"
    elif finish == "silver":
        m_low = make_filigree_metal_material(f"FM_{sku}Low", (196, 198, 204), (48, 50, 56), pattern="stone", roughness=0.28)
        m_wall = make_filigree_metal_material(f"FM_{sku}Wall", (202, 204, 210), (58, 60, 66), pattern="stone", roughness=0.26)
        m_roof, m_cav = mats["silver"], mats["cavity_dark"]
        bail_k, key_k = "silver", "silver"
    else:
        m_low = make_filigree_metal_material(f"FM_{sku}Low", (190, 184, 176), (44, 40, 36), pattern="stone", roughness=0.28)
        m_wall = make_filigree_metal_material(f"FM_{sku}Wall", (200, 196, 190), (54, 50, 46), pattern="stone", roughness=0.26)
        m_roof, m_cav = mats["gold"], mats["cavity_dark"]
        bail_k, key_k = "gold", "silver"

    # Stone-engraved lower hemisphere bowl
    bm_l = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm_l, u_segments=28, v_segments=16, radius=R * 0.96)
    for v in res["verts"]:
        if v.co.z > 0.0005:
            v.co.z = 0.0005
    bmesh.ops.translate(bm_l, verts=bm_l.verts, vec=Vector((0, 0, cz)))
    objs.append(new_mesh_obj(f"{sku}Low", bm_l, mat=m_low, smooth=True))

    # Richly clustered stepped Jerusalem Old City rings crowning the upper hemisphere!
    bm_s, bm_d, bm_g = bmesh.new(), bmesh.new(), bmesh.new()
    for rz, nb, rf, bh, bw in [
        (cz - 0.001, 16, 0.92, 0.0076, 0.0052),
        (cz + 0.0055, 11, 0.65, 0.0072, 0.0048),
        (cz + 0.0110, 6, 0.34, 0.0060, 0.0042),
    ]:
        rr = R * rf
        for i in range(nb):
            ang = (i / nb) * math.tau + rz * 40.0
            h_var = bh * (0.85 + 0.32 * ((i * 7) % 3) / 2.0)
            pos = Vector((math.sin(ang) * rr, -math.cos(ang) * rr, rz))
            m_off = Matrix.Translation(pos) @ Matrix.Rotation(ang, 4, "Z")
            make_arch_building_bm(bm_s, bm_d, bm_g, width=bw, height=h_var, depth=0.0044,
                                  mat_offset_matrix=m_off, n_arches=1,
                                  roof_style="dome" if (i % 3 != 2) else "flat")
    # Prominent central Dome of the Rock finial atop crown
    res_c = bmesh.ops.create_uvsphere(bm_g, u_segments=16, v_segments=10, radius=0.0048)
    for v in res_c["verts"]:
        v.co.z += cz + R * 0.94
    objs.append(new_mesh_obj(f"{sku}CityS", bm_s, mat=m_wall, smooth=False))
    objs.append(new_mesh_obj(f"{sku}CityD", bm_d, mat=m_cav, smooth=False))
    objs.append(new_mesh_obj(f"{sku}CityG", bm_g, mat=m_roof, smooth=True))

    z_top = cz + R + 0.0025
    if is_key:
        objs.extend(_make_bail(sku, z_top, mats, mat_key=bail_k, r=0.0032))
        objs.extend(_make_key_holder_hardware(sku, z_top + 0.005, mats, mat_key=key_k))
    else:
        objs.extend(_make_bail(sku, z_top, mats, mat_key=bail_k, r=0.0042))
    return objs


# =====================================================================
# FAMILY C: 6 MINIATURE MEZUZAH PENDANTS & KEY HOLDERS
# =====================================================================
def _build_mezuzah_jewel(sku, mats, is_key=False, full_image=False):
    _, im = _open_ref_rgb(sku)
    crop = _auto_medallion_crop(sku, im, is_mezuzah=True, full_image=full_image)
    cw, ch = crop.size
    h_med = 0.050
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief(
        f"J_{sku}", crop, width=w_med, height=h_med, depth=0.0095, z0=0.0, mats=mats,
        side_mat_key="silver_satin", nx=48, ny=104, metallic=0.56, roughness=0.28,
        bg_thresh=26.0, albedo_gain=0.78
    )
    # Deep sapphire/turquoise top cabochon jewel
    bm_g = bmesh.new()
    add_ellipsoid(bm_g, (0.0, -0.0048, h_med * 0.87), (0.0022, 0.0016, 0.0022))
    objs.append(new_mesh_obj(f"{sku}Gem", bm_g, mat=mats["sapphire_gem"], smooth=True))

    if is_key:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0028))
        objs.extend(_make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
    else:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="gold", r=0.0034))
    return objs


# =====================================================================
# FAMILY D: 4 SCULPTED HAMSAS (C100, C100A, C100B, C022) + C120 GRAPE PENDANT
# =====================================================================
def _build_hamsa_jewel(sku, mats, is_matt_black=False, iris_key="sapphire_gem", is_key=False, full_image=False):
    _, im = _open_ref_rgb(sku)
    crop = _auto_medallion_crop(sku, im, is_mezuzah=False, full_image=full_image)
    cw, ch = crop.size
    h_med = 0.046
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief(
        f"J_{sku}", crop, width=w_med, height=h_med, depth=0.0110, z0=0.0, mats=mats,
        side_mat_key="matt_black" if is_matt_black else "silver_satin",
        nx=68, ny=88,
        metallic=0.42 if is_matt_black else 0.58,
        roughness=0.54 if is_matt_black else 0.25,
        bg_thresh=30.0 if is_matt_black else 26.0,
        albedo_gain=0.60 if is_matt_black else 0.78,
    )
    # 3D protruding gold/silver eye cabochon for Matt Black Hamsas (C100/C022 already have crisp embossed lapis eye!)
    if is_matt_black:
        bm_i = bmesh.new()
        add_ellipsoid(bm_i, (0.0, -0.0054, h_med * 0.515), (0.0030, 0.0020, 0.0030))
        objs.append(new_mesh_obj(f"{sku}EyeIris", bm_i, mat=mats[iris_key], smooth=True))

    if is_key:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="silver", r=0.0032))
        objs.extend(_make_key_holder_hardware(sku, h_med + 0.004, mats, mat_key="silver"))
    elif not full_image:
        objs.extend(_make_bail(sku, h_med - 0.001, mats, mat_key="silver", r=0.0034))
    return objs


def build_c120_grape(mats):
    _, im = _open_ref_rgb("C120")
    crop = _auto_medallion_crop("C120", im, is_mezuzah=False, full_image=False)
    cw, ch = crop.size
    h_med = 0.052
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief(
        "J_C120", crop, width=w_med, height=h_med, depth=0.011, z0=0.0, mats=mats,
        side_mat_key="silver_satin", nx=68, ny=88, metallic=0.56, roughness=0.28,
        bg_thresh=26.0, albedo_gain=0.78
    )
    # 3D protruding golden grape berry cluster in lower center recess!
    bm_gr = bmesh.new()
    for gx, gz in [(-0.004, 0.022), (0.0, 0.022), (0.004, 0.022),
                   (-0.003, 0.017), (0.002, 0.017), (0.0, 0.012)]:
        add_ellipsoid(bm_gr, (gx, -0.0058, gz), (0.0022, 0.0022, 0.0022))
    objs.append(new_mesh_obj("C120Grapes", bm_gr, mat=mats["gold"], smooth=True))
    objs.extend(_make_bail("C120", h_med - 0.001, mats, mat_key="gold", r=0.0038))
    return objs


# =====================================================================
# FAMILY E: 2 STERLING SILVER CHAINS (C521-1 Thin, C522-1-1 Thick)
# =====================================================================
def _build_silver_chain(sku, mats, thick=False):
    """
    True-scale 58cm sterling silver curb/box necklace chain resting gracefully on the plinth
    in a horizontal draped necklace oval/V loop (height ~ 1.0–1.2 cm matching catalog H=1.0/1.2!).
    """
    bm = bmesh.new()
    link_r = 0.0026 if thick else 0.0015
    link_w = 0.0038 if thick else 0.0024
    # Graceful teardrop/V necklace curve resting flat at Z = link_w (total height ~ 1.0–1.2 cm!)
    n_links = 110 if thick else 140
    for i in range(n_links):
        t = (i / float(n_links)) * math.tau
        # Necklace teardrop: rounded clasp back (+Y) tapering to crisp V-point front (-Y)!
        px = 0.088 * math.sin(t) * (1.0 - 0.22 * max(0.0, -math.cos(t)))
        py = 0.098 * math.cos(t)
        # Tangent direction
        t2 = ((i + 1) / float(n_links)) * math.tau
        qx = 0.088 * math.sin(t2) * (1.0 - 0.22 * max(0.0, -math.cos(t2)))
        qy = 0.098 * math.cos(t2)
        ang = math.atan2(qy - py, qx - px)
        # Alternating flat / tilted interlocking sterling silver links
        tilt = 0.42 if (i % 2 == 0) else -0.42
        l_bm = bmesh.new()
        l_pts = []
        for k in range(13):
            a = (k / 12.0) * math.tau
            l_pts.append(((math.cos(a) * link_w, math.sin(a) * link_w * 0.65, 0.0), link_r * 0.52, link_r * 0.52))
        loft_tube(l_bm, l_pts, segs=6, cap_start=False, cap_end=False)
        m_xform = (Matrix.Translation(Vector((px, py, link_w * 1.15)))
                   @ Euler((tilt, 0.0, ang)).to_matrix().to_4x4())
        bmesh.ops.transform(l_bm, matrix=m_xform, verts=l_bm.verts)
        # Merge into chain bm
        v_map = {v: bm.verts.new(v.co) for v in l_bm.verts}
        for f in l_bm.faces:
            try:
                bm.faces.new([v_map[v] for v in f.verts])
            except ValueError:
                pass
        l_bm.free()

    # Lobster clasp at top-back (+Y)
    add_ellipsoid(bm, (0.0, 0.098, link_w * 1.25), (0.0045, 0.0075, 0.0042))
    return [new_mesh_obj(f"{sku}Chain", bm, mat=mats["silver"], smooth=True)]


# =====================================================================
# FAMILY F: 2 ZODIAC GEM ASTROLABE MEDALLIONS (X200, X210)
# =====================================================================
def _build_zodiac_gem(sku, mats, is_triple_gold=False):
    _, im = _open_ref_rgb(sku)
    crop = _auto_medallion_crop(sku, im, is_mezuzah=False, full_image=True)
    # Trim faint studio floor drop-shadow at bottom 5% of X200/X210 photos so outer ring is crisp circular!
    cw, ch = crop.size
    crop = crop.crop((0, 0, cw, int(ch * 0.946)))
    cw, ch = crop.size
    h_med = 0.035 if is_triple_gold else 0.032
    w_med = h_med * (cw / float(ch))
    objs = make_openwork_jewel_relief(
        f"J_{sku}", crop, width=w_med, height=h_med,
        depth=0.0068 if is_triple_gold else 0.0052, z0=0.0, mats=mats,
        side_mat_key="gold" if is_triple_gold else "silver_satin",
        nx=84, ny=96, metallic=0.52, roughness=0.28, bg_thresh=38.0, albedo_gain=0.72
    )
    return objs


# =====================================================================
# MASTER DISPATCH FOR ALL 56 UNIQUE JEWELLERY SKUs
# =====================================================================
def build_sku(sku, mats):
    mats = _make_jewel_extra_mats(mats)
    # Family F: Astrolabe Zodiac Gems
    if sku == "X200":
        return _build_zodiac_gem(sku, mats, is_triple_gold=False)
    if sku == "X210":
        return _build_zodiac_gem(sku, mats, is_triple_gold=True)
    # Family E: Silver Chains
    if sku == "C521-1":
        return _build_silver_chain(sku, mats, thick=False)
    if sku == "C522-1-1":
        return _build_silver_chain(sku, mats, thick=True)
    # Family B: Miniature Jerusalem Spheres
    if sku == "C015":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="two_tone", is_key=False)
    if sku == "C015-G":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="gold", is_key=False)
    if sku == "C015-S":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="silver", is_key=False)
    if sku == "CK015":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="two_tone", is_key=True)
    if sku == "CK015-G":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="gold", is_key=True)
    if sku == "CK015-S":
        return _build_mini_jerusalem_sphere_jewel(sku, mats, finish="silver", is_key=True)
    # Family C: Mezuzah Pendants & Key Holders
    if sku in ("C018", "C019"):
        return _build_mezuzah_jewel(sku, mats, is_key=False, full_image=False)
    if sku == "C021":
        return _build_mezuzah_jewel(sku, mats, is_key=False, full_image=True)
    if sku in ("C023", "C024", "CK19"):
        return _build_mezuzah_jewel(sku, mats, is_key=True, full_image=False)
    # Family D: Hamsas & Grape Pendant
    if sku == "C100":
        return _build_hamsa_jewel(sku, mats, is_matt_black=False, iris_key="sapphire_gem", is_key=False, full_image=False)
    if sku == "C100A":
        return _build_hamsa_jewel(sku, mats, is_matt_black=True, iris_key="gold", is_key=False, full_image=True)
    if sku == "C100B":
        return _build_hamsa_jewel(sku, mats, is_matt_black=True, iris_key="silver", is_key=False, full_image=True)
    if sku == "C022":
        return _build_hamsa_jewel(sku, mats, is_matt_black=False, iris_key="sapphire_gem", is_key=True, full_image=False)
    if sku == "C120":
        return build_c120_grape(mats)
    # Family A: 34 Oval Jerusalem-Frame Zodiac & Symbol Pendants / Key Holders
    if sku == "C005A":
        return _build_oval_jerusalem_jewel(sku, mats, is_key=False, is_matt_black=True)
    if sku.startswith("CK"):
        return _build_oval_jerusalem_jewel(sku, mats, is_key=True, is_matt_black=False)
    return _build_oval_jerusalem_jewel(sku, mats, is_key=False, is_matt_black=False)


def main():
    os.makedirs(CMP_BASE, exist_ok=True)
    os.makedirs(GLB_BASE, exist_ok=True)
    skus_meta = json.load(open(os.path.join(REF_BASE, "_skus.json")))

    only = None
    if "--only" in sys.argv:
        idx = sys.argv.index("--only")
        only = set(sys.argv[idx + 1:])

    for sku in sorted(skus_meta.keys()):
        if only and sku not in only:
            continue
        reset_scene()
        mats = get_material_palette()
        objs = build_sku(sku, mats)
        join_objects(objs, name=f"Jewel_{sku}")

        ref_path, _ = _open_ref_rgb(sku)
        # Render Cycles comparison PNGs
        is_chain = sku in ("C521-1", "C522-1-1")
        elev_front = 68.0 if is_chain else 6.0
        elev_alt = 42.0 if is_chain else 18.0
        render_verification_views(
            sku=sku,
            ref_photo_path=ref_path,
            out_compare_path=os.path.join(CMP_BASE, f"{sku}.png"),
            front_az_deg=0.0,
            front_elev_deg=elev_front,
            alt_az_deg=34.0,
            alt_elev_deg=elev_alt,
            samples=28,
            res=460,
        )
        dims = skus_meta[sku]["dims"]
        normalize_and_export_glb(
            out_glb_path=os.path.join(GLB_BASE, f"{sku}.glb"),
            dims_cm=dims,
            preserve_aspect=True,
            is_wall=False,
        )


if __name__ == "__main__":
    main()
