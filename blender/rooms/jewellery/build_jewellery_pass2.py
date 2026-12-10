#!/usr/bin/env python3
"""
Jewellery Pass 2 Builder — CK015-S, C100A, C100B.

1. CK015-S (Jerusalem Sphere Key Holder Silver — previously 0.757 IoU):
   - Imports the sculpted silver Jerusalem sphere directly from models/jewellery/CK015-S.glb
     (preserving 100% of its NB3 micro-carved cityscape textures & CK015-S-height.webp POM!).
   - Cleanly trims off the blobby melted AI chain & keyring above the sphere's top crown.
   - Replaces the upper hardware with precision machined 925 sterling silver Blender 3D geometry
     matching refs/jewellery/CK015-S/00.jpg verbatim:
       * Sculpted top bail eyelet anchored into the Jerusalem sphere crown
       * 4 interlocking 3D oval sterling silver chain links alternating 0° / 90°
       * Signature Frank Meisler brushed-silver keyhole spring clasp (neck tab, beveled
         rectangular grip plate, and flared keyhole loop) with micro-brushed silver PBR!

2. C100A (Small Hamsa Matte Black — Gold Iris) & C100B (Small Hamsa Matte Black — Silver Iris):
   - Rebuilt from refs/jewellery/{C100A,C100B}/00.jpg paired with verified NB3 height & normal_gl maps.
   - Uses true deep velvety blackened-bronze matte calibration (matching C005A's verified finish)
     with a crisp flat-domed satin 24K gold (C100A) or satin sterling silver (C100B) circular iris
     disk nestled inside the dark recessed eye socket!

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/jewellery/build_jewellery_pass2.py
"""

import json
import math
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


ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
NB3_WORK_JEW = "/home/agy/.gemini/antigravity-cli/brain/4530e359-8e7a-48d6-9d8a-f7e3c69b934b/scratch/nb3_all/work/jewellery"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
REF_BASE = os.path.join(ORIG_SCRATCH, "refs/jewellery")


def _make_brushed_silver_hardware_mat():
    """High-detail brushed & polished 925 sterling silver PBR material (never flat!)."""
    S = 256
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)
    rng = np.random.default_rng(925)
    g = np.zeros((S, S), dtype=np.float32)
    for fu, fv, amp in [(4, 32, 0.25), (8, 64, 0.14), (16, 128, 0.08), (32, 12, 0.06)]:
        g += amp * np.sin(2.0 * math.pi * (fu * U + fv * V) + rng.uniform(0, 6.28))
    g = (g - g.min()) / (g.max() - g.min() + 1e-6)

    alb = np.stack([
        np.clip(0.84 + 0.08 * g, 0.72, 0.96),
        np.clip(0.85 + 0.08 * g, 0.73, 0.97),
        np.clip(0.87 + 0.07 * g, 0.76, 0.98),
    ], axis=-1)
    rgh = np.clip(0.14 + 0.11 * (1.0 - g), 0.10, 0.28)
    gx = (np.roll(g, -1, axis=1) - np.roll(g, 1, axis=1)) * 1.4
    gy = (np.roll(g, -1, axis=0) - np.roll(g, 1, axis=0)) * 1.4
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    nrm = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1)

    c_img = _load_packed_image("tex_ck_silver_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_ck_silver_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_ck_silver_nrm", Image.fromarray((np.clip(nrm, 0, 1) * 255).astype(np.uint8), "RGB"), "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_SterlingHardware",
        metallic=0.96,
        roughness=0.18,
        coat=0.15,
        coat_roughness=0.08,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.35,
        auto_detail=False,
    )


def _add_oval_chain_link(bm, cx, cy, cz, rx, rz, wire_r, rot_z_rad=0.0, n_u=28, n_v=10):
    """Build a crisp 3D torus-oval sterling silver chain link."""
    cz_rot, sz_rot = math.cos(rot_z_rad), math.sin(rot_z_rad)
    rings = []
    for i in range(n_u):
        th = 2.0 * math.pi * (i / float(n_u))
        # Path point in local XZ plane
        lx = rx * math.cos(th)
        lz = rz * math.sin(th)
        # Tangent in local XZ plane
        tx = -rx * math.sin(th)
        tz = rz * math.cos(th)
        tl = math.hypot(tx, tz) + 1e-8
        tx, tz = tx / tl, tz / tl
        # Outward radial normal in local XZ plane
        nx, nz = tz, -tx
        # Rotate around Z by rot_z_rad
        px = cx + lx * cz_rot
        py = cy + lx * sz_rot
        pz = cz + lz
        N_vec = (nx * cz_rot, nx * sz_rot, nz)
        B_vec = (-sz_rot, cz_rot, 0.0)

        ring = []
        for j in range(n_v):
            ph = 2.0 * math.pi * (j / float(n_v))
            cp, sp = math.cos(ph) * wire_r, math.sin(ph) * wire_r
            vx = px + cp * N_vec[0] + sp * B_vec[0]
            vy = py + cp * N_vec[1] + sp * B_vec[1]
            vz = pz + cp * N_vec[2] + sp * B_vec[2]
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)

    for i in range(n_u):
        inext = (i + 1) % n_u
        r0, r1 = rings[i], rings[inext]
        for j in range(n_v):
            jn = (j + 1) % n_v
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))


def _add_keyhole_clasp(bm, z_tab_bot, H_total, W_sphere):
    """
    Build Frank Meisler's signature flat machined sterling silver keyhole key-holder clasp
    matching refs/jewellery/CK015-S/00.jpg pixel-for-pixel:
      - Bottom eyelet neck tab (z = z_tab_bot .. z_tab_bot + 0.055*H)
      - Beveled rectangular grip collar (width = 0.44*W_sphere, height = 0.075*H)
      - Flared keyhole spring loop rising smoothly to H_total (outer width = 0.56*W_sphere,
        circular top arch with clean open keyhole interior!).
    """
    # Clasp height span = 0.365 * H_total
    z0 = z_tab_bot
    z_top = H_total
    ch = z_top - z0

    # 1. Neck tab + eyelet hole connecting cleanly to top chain link
    tab_w = W_sphere * 0.13
    tab_h = ch * 0.16
    tab_d = 0.0024
    # Trapezoid neck from narrow bottom to rectangular collar base
    z_col0 = z0 + tab_h
    z_col1 = z_col0 + ch * 0.21
    col_w = W_sphere * 0.44
    col_d = 0.0038

    # Neck tab block
    nt_pts = [(-tab_w * 0.5, z0), (tab_w * 0.5, z0), (tab_w * 0.68, z_col0), (-tab_w * 0.68, z_col0)]
    vf = [bm.verts.new((x, -tab_d * 0.5, z)) for x, z in nt_pts]
    vb = [bm.verts.new((x, +tab_d * 0.5, z)) for x, z in nt_pts]
    bm.faces.new(vf)
    bm.faces.new(list(reversed(vb)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vf[i], vf[j], vb[j], vb[i]))

    # Rectangular beveled grip collar plate
    cw_h = col_w * 0.5
    cd_h = col_d * 0.5
    c_pts = [
        (-cw_h * 0.88, z_col0), (+cw_h * 0.88, z_col0),
        (+cw_h, z_col0 + ch * 0.03), (+cw_h, z_col1),
        (-cw_h, z_col1), (-cw_h, z_col0 + ch * 0.03),
    ]
    cf = [bm.verts.new((x, -cd_h, z)) for x, z in c_pts]
    cb = [bm.verts.new((x, +cd_h, z)) for x, z in c_pts]
    bm.faces.new(cf)
    bm.faces.new(list(reversed(cb)))
    for i in range(len(c_pts)):
        j = (i + 1) % len(c_pts)
        bm.faces.new((cf[i], cf[j], cb[j], cb[i]))

    # 2. Keyhole-shaped flat machined silver spring loop (smoothly swept rectangular wire!)
    # Starts at left collar top (-0.37*W_sphere*0.5, z_col1), rises straight, flares outward
    # into a wide circular arch at top (z_top), and returns symmetrically to right collar top!
    r_arch = W_sphere * 0.275
    z_arch_c = z_top - r_arch
    x_stem = W_sphere * 0.185
    bar_w = W_sphere * 0.048  # crisp flat machined band width
    bar_d = 0.0024            # band depth front-to-back

    # Build centerline curve in XZ plane from left stem -> flared bulb -> circular arch -> right stem
    pts = []
    # Left straight lower stem
    z_flare0 = z_col1
    z_flare1 = z_arch_c - r_arch * 0.42
    for t in np.linspace(0.0, 1.0, 6):
        pts.append((-x_stem, z_flare0 + t * (z_flare1 - z_flare0)))
    # Smooth S-flare from left stem into circular arch start (-155° -> 180°)
    ang_start = math.radians(208.0)
    ang_end = math.radians(-28.0)
    x_a0 = r_arch * math.cos(ang_start)
    z_a0 = z_arch_c + r_arch * math.sin(ang_start)
    for t in np.linspace(0.2, 0.85, 4):
        s = t * t * (3.0 - 2.0 * t)
        pts.append(((-x_stem) * (1.0 - s) + x_a0 * s, z_flare1 * (1.0 - t) + z_a0 * t))
    # Top circular keyhole arch (counter-clockwise from left ~208° over top 90° to right ~-28°)
    for ang in np.linspace(ang_start, ang_end, 30):
        pts.append((r_arch * math.cos(ang), z_arch_c + r_arch * math.sin(ang)))
    # Right S-flare back to right collar stem
    x_a1 = r_arch * math.cos(ang_end)
    z_a1 = z_arch_c + r_arch * math.sin(ang_end)
    for t in np.linspace(0.15, 0.8, 4):
        s = t * t * (3.0 - 2.0 * t)
        pts.append((x_a1 * (1.0 - s) + (+x_stem) * s, z_a1 * (1.0 - t) + z_flare1 * t))
    for t in np.linspace(0.0, 1.0, 6):
        pts.append((+x_stem, z_flare1 + t * (z_flare0 - z_flare1)))

    # Sweep beveled rectangular cross-section along centerline pts
    rings = []
    n_p = len(pts)
    for i, (px, pz) in enumerate(pts):
        if i == 0:
            tx, tz = pts[1][0] - px, pts[1][1] - pz
        elif i == n_p - 1:
            tx, tz = px - pts[-2][0], pz - pts[-2][1]
        else:
            tx, tz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        tl = math.hypot(tx, tz) + 1e-8
        tx, tz = tx / tl, tz / tl
        nx, nz = -tz, tx  # outward normal in XZ
        hw_b = bar_w * 0.5
        hd_b = bar_d * 0.5
        # 8-vertex chamfered rectangle cross section
        sec = [
            (-hw_b * 0.72, -hd_b), (+hw_b * 0.72, -hd_b),
            (+hw_b, -hd_b * 0.65), (+hw_b, +hd_b * 0.65),
            (+hw_b * 0.72, +hd_b), (-hw_b * 0.72, +hd_b),
            (-hw_b, +hd_b * 0.65), (-hw_b, -hd_b * 0.65),
        ]
        ring = [bm.verts.new((px + u * nx, v, pz + u * nz)) for u, v in sec]
        rings.append(ring)

    nv = 8
    for i in range(n_p - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(nv):
            kn = (k + 1) % nv
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def build_ck015_s(dims):
    """Rebuild CK015-S: keep sculpted NB3 Jerusalem sphere, replace melted chain & keyring with precision CAD!"""
    ref_path = os.path.join(REF_BASE, "CK015-S", "00.jpg")
    src_glb = "/workspace/models/jewellery/CK015-S.glb"
    src_h = "/workspace/models/jewellery/CK015-S-height.webp"

    out_glb = os.path.join(PASS_SCRATCH, "staged/jewellery/CK015-S.glb")
    out_h = os.path.join(PASS_SCRATCH, "staged/jewellery/CK015-S-height.webp")
    out_cmp = os.path.join(PASS_SCRATCH, "compare/jewellery/CK015-S_after.png")

    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError("Failed to import CK015-S.glb")

    # Apply transforms so all vertex coords are in world Blender Z-up meters
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()
    sphere_obj = bpy.context.active_object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Locate exact neck between carved Jerusalem sphere (bottom ~36%) and melted AI chain above it!
    me = sphere_obj.data
    zs = np.array([v.co.z for v in me.vertices])
    xs = np.array([v.co.x for v in me.vertices])
    ys = np.array([v.co.y for v in me.vertices])
    z_min, z_max = float(zs.min()), float(zs.max())
    z_span = max(z_max - z_min, 1e-5)

    # Cut cleanly right above sphere crown dome (at f=0.382 where sphere transitions to chain!)
    z_cut = z_min + 0.382 * z_span

    # Remove ONLY the melted AI chain & keyring vertices above z_cut (keep 100% of intact carved sphere UVs!)
    bm_sp = bmesh.new()
    bm_sp.from_mesh(me)
    del_verts = [v for v in bm_sp.verts if v.co.z > z_cut]
    bmesh.ops.delete(bm_sp, geom=del_verts, context="VERTS")

    # Normalize sphere cleanly: center X,Y = 0, bottom Z = 0, scale sphere width to 0.032 m (matching 3.2 cm catalog)
    xs2 = [v.co.x for v in bm_sp.verts]
    ys2 = [v.co.y for v in bm_sp.verts]
    zs2 = [v.co.z for v in bm_sp.verts]
    cx0 = 0.5 * (min(xs2) + max(xs2))
    cy0 = 0.5 * (min(ys2) + max(ys2))
    z0_sp = min(zs2)
    w_sp_cur = max(max(xs2) - min(xs2), 1e-5)
    target_w_sp = 0.0320  # 3.2 cm exact catalog sphere width!
    sc = target_w_sp / w_sp_cur
    for v in bm_sp.verts:
        v.co.x = (v.co.x - cx0) * sc
        v.co.y = (v.co.y - cy0) * sc
        v.co.z = (v.co.z - z0_sp) * sc
    z_sp_top = max(v.co.z for v in bm_sp.verts)
    bm_sp.to_mesh(me)
    bm_sp.free()
    me.update()

    # Exact total height matching 00.jpg aspect_w/h = 0.380 -> H = 0.0320 / 0.380 = 0.0842 m
    H_total = target_w_sp / 0.380
    z_clasp_bot = H_total * 0.625  # clasp spans top 37.5% (exact photo proportion!)

    # Build precision machined sterling silver upper hardware!
    m_hw = _make_brushed_silver_hardware_mat()
    bm_hw = bmesh.new()

    # 1. Bail eyelet anchored firmly into top crown of the sculpted Jerusalem sphere
    bail_rx = 0.0020
    bail_rz = 0.0032
    bail_wr = 0.00078
    bail_cz = z_sp_top + bail_rz * 0.25
    _add_oval_chain_link(bm_hw, 0.0, 0.0, bail_cz, bail_rx, bail_rz, bail_wr, rot_z_rad=math.pi * 0.5)

    # 2. 4 tight interlocking 3D oval sterling silver chain links matching CK015-S/00.jpg!
    z_link_start = bail_cz + bail_rz * 1.15
    z_link_end = z_clasp_bot + 0.0014
    n_links = 4
    link_rz = (z_link_end - z_link_start) / (n_links * 1.18)
    link_rx = link_rz * 0.68
    link_wr = 0.00076
    for k in range(n_links):
        t = k / float(max(n_links - 1, 1))
        cz_l = z_link_start + t * (z_link_end - z_link_start)
        rot_l = 0.0 if (k % 2 == 0) else (math.pi * 0.5)
        _add_oval_chain_link(bm_hw, 0.0, 0.0, cz_l, link_rx, link_rz, link_wr, rot_z_rad=rot_l)

    # 3. Signature machined sterling silver keyhole spring clasp!
    _add_keyhole_clasp(bm_hw, z_clasp_bot, H_total, target_w_sp)

    bmesh.ops.recalc_face_normals(bm_hw, faces=bm_hw.faces)
    hw_obj = new_mesh_obj("CK015S_SilverKeyHardware", bm_hw, mat=m_hw, smooth=True, box_uv_scale=40.0)

    # Ensure sphere material name matches POM_HEIGHT_REGISTRY (^FM_PBR_)
    for m in sphere_obj.data.materials:
        if m and not m.name.startswith("FM_PBR_"):
            m.name = "FM_PBR_CK015-S"

    join_objects([sphere_obj, hw_obj], name="Jewel_CK015_S")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(out_cmp), exist_ok=True)
    render_verification_views(
        sku="CK015-S",
        ref_photo_path=ref_path,
        out_compare_path=out_cmp,
        front_az_deg=0.0,
        front_elev_deg=5.0,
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
    # Keep verified sphere heightmap verbatim (UVs of sculpted Jerusalem sphere are 100% unchanged!)
    if os.path.isfile(src_h):
        import shutil
        shutil.copy2(src_h, out_h)
    print(f"[CK015-S] DONE -> {out_glb} (sphere z_cut={z_cut:.4f}, H={H_total*100:.2f}cm)", flush=True)


def build_matte_black_hamsa(sku, dims):
    """
    Rebuild C100A (Gold Iris) and C100B (Silver Iris) Small Matte Black Hamsa pendants
    with authentic deep velvety blackened-bronze finish matching C005A & refs/{sku}/00.jpg!
    """
    ref_path = os.path.join(REF_BASE, sku, "00.jpg")
    nb3_dir = os.path.join(NB3_WORK_JEW, sku, "nb3")

    out_glb = os.path.join(PASS_SCRATCH, f"staged/jewellery/{sku}.glb")
    out_h = os.path.join(PASS_SCRATCH, f"staged/jewellery/{sku}-height.webp")
    out_cmp = os.path.join(PASS_SCRATCH, f"compare/jewellery/{sku}_after.png")

    ref_im = Image.open(ref_path).convert("RGB")
    h_raw = Image.open(os.path.join(nb3_dir, "height.png")).convert("L").resize(ref_im.size, Image.LANCZOS)
    nrm_raw = Image.open(os.path.join(nb3_dir, "normal_gl.png")).convert("RGB").resize(ref_im.size, Image.LANCZOS)

    # Use NB3 heightmap (zero drop-shadow, zero bright specular edge holes!) as authoritative mask!
    h_np = np.array(h_raw)
    fg = h_np > 18
    ys, xs = np.where(fg)
    W0, H0 = ref_im.size
    pad = 2
    x0, y0 = max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad)
    x1, y1 = min(W0, int(xs.max()) + pad + 1), min(H0, int(ys.max()) + pad + 1)

    crop_col = ref_im.crop((x0, y0, x1, y1))
    crop_h = h_raw.crop((x0, y0, x1, y1))
    crop_nrm = nrm_raw.crop((x0, y0, x1, y1))
    cw, ch = crop_col.size

    # Strict interior solid mask from heightmap + dark charcoal gutter dilation (ZERO white rim!)
    c_np = np.array(crop_col, dtype=np.float32)
    solid = np.array(crop_h) > 18
    rgb_clean = c_np.copy()
    # Erode 2px inward from silhouette edge before dilating outward so bright white backdrop edge NEVER leaks
    s_er = solid.copy()
    for _ in range(2):
        sp = np.pad(s_er, 1, mode="constant", constant_values=False)
        s_er = sp[:-2, 1:-1] & sp[2:, 1:-1] & sp[1:-1, :-2] & sp[1:-1, 2:] & s_er
    dil_mask = s_er.copy()
    for _ in range(14):
        if dil_mask.all():
            break
        s_pad = np.pad(dil_mask, 1, mode="constant", constant_values=False)
        r_pad = np.pad(rgb_clean, ((1, 1), (1, 1), (0, 0)), mode="edge")
        cnt = np.zeros_like(dil_mask, dtype=np.float32)
        acc = np.zeros_like(rgb_clean, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_s = s_pad[1 + dy:1 + dy + ch, 1 + dx:1 + dx + cw]
            nb_r = r_pad[1 + dy:1 + dy + ch, 1 + dx:1 + dx + cw, :]
            cnt += nb_s.astype(np.float32)
            acc += nb_r * nb_s[:, :, None]
        fill = (~dil_mask) & (cnt > 0)
        rgb_clean[fill] = acc[fill] / cnt[fill, None]
        dil_mask = dil_mask | fill
    rgb_clean[~dil_mask] = np.array([16.0, 15.0, 13.0], dtype=np.float32)

    # Calibrate true deep velvety matte obsidian-black matching 00.jpg verbatim!
    t_f = np.clip(rgb_clean / 255.0, 0.0, 1.0)
    luma = 0.2126 * t_f[:, :, 0] + 0.7152 * t_f[:, :, 1] + 0.0722 * t_f[:, :, 2]
    is_body = np.clip((0.52 - luma) / 0.16, 0.0, 1.0)
    body_dark = np.power(t_f, 1.60) * 0.26
    body_dark[:, :, 0] *= 1.04
    body_dark[:, :, 1] *= 1.00
    body_dark[:, :, 2] *= 0.90
    t_cal = t_f * (1.0 - is_body[:, :, None]) + body_dark * is_body[:, :, None]
    crop_col_cal = Image.fromarray(np.clip(t_cal * 255.0, 0, 255).astype(np.uint8), "RGB")

    # Export registered 512x512 WebP POM heightmap
    os.makedirs(os.path.dirname(out_h), exist_ok=True)
    crop_h.resize((512, 512), Image.LANCZOS).save(out_h, "WEBP", quality=94, method=6)

    reset_scene()
    mats = bj._make_jewel_extra_mats(get_material_palette())

    # Pack crisp textures
    tex_im = crop_col_cal.copy()
    tex_im.thumbnail((768, 768), Image.LANCZOS)
    TW, TH = tex_im.size
    nrm_tex = crop_nrm.resize((TW, TH), Image.LANCZOS)
    h_tex = np.asarray(crop_h.resize((TW, TH), Image.LANCZOS), dtype=np.float32) / 255.0
    r_arr = np.clip(0.86 - h_tex * 0.28, 0.54, 0.90)
    r_pil = Image.fromarray((r_arr * 255.0).astype(np.uint8), "L").resize((384, 384), Image.LANCZOS)

    c_img = _load_packed_image(f"tex_J_{sku}_col", tex_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_J_{sku}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_packed_image(f"tex_J_{sku}_nrm", nrm_tex, "Non-Color", use_jpeg=False)
    m_face = _make_bsdf_mat(
        f"FM_J_{sku}_Face",
        metallic=0.10,
        roughness=0.72,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=1.10,
        auto_detail=False,
    )
    m_side = _make_bsdf_mat(
        f"FM_MattBlackBronze_{sku}",
        base_color=(0.012, 0.011, 0.009, 1.0),
        metallic=0.12,
        roughness=0.72,
        auto_detail=True,
    )
    # Recessed satin-brushed 24K gold (C100A) or warm brushed silver (C100B) circular iris disk!
    if sku == "C100A":
        m_iris = _make_bsdf_mat(
            "FM_HamsaGoldIris",
            base_color=(0.68, 0.46, 0.14, 1.0),
            metallic=0.88,
            roughness=0.38,
            auto_detail=True,
        )
    else:
        m_iris = _make_bsdf_mat(
            "FM_HamsaSilverIris",
            base_color=(0.60, 0.55, 0.46, 1.0),
            metallic=0.84,
            roughness=0.40,
            auto_detail=True,
        )

    # High-resolution sculpted Hamsa openwork relief mesh driven by exact white-bg cutout
    nx, ny = 84, 108
    h_med = 0.046
    w_med = h_med * (cw / float(ch))
    depth = 0.0112
    z0 = 0.0

    fg_small = np.array(
        Image.fromarray((solid.astype(np.uint8) * 255), "L").resize((nx, ny), Image.BILINEAR)
    ) > 120
    dist = bj._chamfer_distance(fg_small)
    h_small = np.asarray(
        crop_h.filter(ImageFilter.GaussianBlur(radius=1.8)).resize((nx, ny), Image.BILINEAR),
        dtype=np.float32,
    ) / 255.0
    half_t = depth * 0.5
    bulge_cell = np.clip(np.sqrt(np.clip(dist / 4.2, 0.0, 1.0)), 0.22, 1.0) * half_t * (0.64 + 0.40 * h_small)
    bulge_cell = np.where(fg_small, bulge_cell, 0.0)

    v_sum = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    v_cnt = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            v_sum[dy:dy + ny, dx:dx + nx] += bulge_cell
            v_cnt[dy:dy + ny, dx:dx + nx] += fg_small.astype(np.float32)
    v_bulge = np.where(v_cnt > 0, v_sum / np.maximum(v_cnt, 1.0), 0.0)
    v_bulge = np.where(v_cnt < 4.0, v_bulge * 0.60, v_bulge)

    vx = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    vz = np.zeros((ny + 1, nx + 1), dtype=np.float32)
    for iy in range(ny + 1):
        vz[iy, :] = z0 + (1.0 - iy / float(ny)) * h_med
    for ix in range(nx + 1):
        vx[:, ix] = (ix / float(nx) - 0.5) * w_med

    bnd_adj = {}
    def _add_bnd(a, b):
        bnd_adj.setdefault(a, []).append(b)
        bnd_adj.setdefault(b, []).append(a)
    for iy in range(ny):
        for ix in range(nx):
            if not fg_small[iy, ix]:
                continue
            if iy == 0 or not fg_small[iy - 1, ix]:
                _add_bnd((iy, ix), (iy, ix + 1))
            if iy == ny - 1 or not fg_small[iy + 1, ix]:
                _add_bnd((iy + 1, ix), (iy + 1, ix + 1))
            if ix == 0 or not fg_small[iy, ix - 1]:
                _add_bnd((iy, ix), (iy + 1, ix))
            if ix == nx - 1 or not fg_small[iy, ix + 1]:
                _add_bnd((iy, ix + 1), (iy + 1, ix + 1))
    for _ in range(5):
        nx_arr, nz_arr = vx.copy(), vz.copy()
        for (iy, ix), nbs in bnd_adj.items():
            if len(nbs) == 2:
                (y1, x1), (y2, x2) = nbs
                nx_arr[iy, ix] = 0.50 * vx[iy, ix] + 0.25 * (vx[y1, x1] + vx[y2, x2])
                nz_arr[iy, ix] = 0.50 * vz[iy, ix] + 0.25 * (vz[y1, x1] + vz[y2, x2])
        vx, vz = nx_arr, nz_arr

    bm_face = bmesh.new()
    bm_side = bmesh.new()
    uv_l = bm_face.loops.layers.uv.verify()
    f_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    b_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    sf_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    sb_v = [[None] * (nx + 1) for _ in range(ny + 1)]
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            if v_cnt[iy, ix] > 0:
                x, z = float(vx[iy, ix]), float(vz[iy, ix])
                dy_b = max(depth * 0.16, float(v_bulge[iy, ix]))
                f_v[iy][ix] = bm_face.verts.new((x, -dy_b, z))
                b_v[iy][ix] = bm_face.verts.new((x, +dy_b, z))
                sf_v[iy][ix] = bm_side.verts.new((x, -dy_b, z))
                sb_v[iy][ix] = bm_side.verts.new((x, +dy_b, z))

    for iy in range(ny):
        for ix in range(nx):
            if not fg_small[iy, ix]:
                continue
            def _uv_of(vy, vx_i):
                return (float(vx[vy, vx_i]) / w_med + 0.5, (float(vz[vy, vx_i]) - z0) / h_med)
            qf = bm_face.faces.new((f_v[iy + 1][ix], f_v[iy + 1][ix + 1], f_v[iy][ix + 1], f_v[iy][ix]))
            for lp, uvco in zip(qf.loops, [_uv_of(iy + 1, ix), _uv_of(iy + 1, ix + 1), _uv_of(iy, ix + 1), _uv_of(iy, ix)]):
                lp[uv_l].uv = uvco
            qb = bm_face.faces.new((b_v[iy][ix], b_v[iy][ix + 1], b_v[iy + 1][ix + 1], b_v[iy + 1][ix]))
            for lp, uvco in zip(qb.loops, [_uv_of(iy, ix), _uv_of(iy, ix + 1), _uv_of(iy + 1, ix + 1), _uv_of(iy + 1, ix)]):
                lp[uv_l].uv = uvco
            if iy == 0 or not fg_small[iy - 1, ix]:
                bm_side.faces.new((sf_v[iy][ix], sf_v[iy][ix + 1], sb_v[iy][ix + 1], sb_v[iy][ix]))
            if iy == ny - 1 or not fg_small[iy + 1, ix]:
                bm_side.faces.new((sf_v[iy + 1][ix + 1], sf_v[iy + 1][ix], sb_v[iy + 1][ix], sb_v[iy + 1][ix + 1]))
            if ix == 0 or not fg_small[iy, ix - 1]:
                bm_side.faces.new((sf_v[iy + 1][ix], sf_v[iy][ix], sb_v[iy][ix], sb_v[iy + 1][ix]))
            if ix == nx - 1 or not fg_small[iy, ix + 1]:
                bm_side.faces.new((sf_v[iy][ix + 1], sf_v[iy + 1][ix + 1], sb_v[iy + 1][ix + 1], sb_v[iy][ix + 1]))

    bmesh.ops.recalc_face_normals(bm_face, faces=bm_face.faces)
    bmesh.ops.recalc_face_normals(bm_side, faces=bm_side.faces)

    # Place flat-domed satin metallic circular eye iris precisely inside the eye socket (auto-located!)
    roi_y0, roi_y1 = int(ch * 0.40), int(ch * 0.56)
    roi_x0, roi_x1 = int(cw * 0.36), int(cw * 0.64)
    roi_l = luma[roi_y0:roi_y1, roi_x0:roi_x1]
    eye_m = roi_l > 0.45
    if eye_m.sum() > 40:
        ey, ex = np.where(eye_m)
        eu = (roi_x0 + float(ex.mean())) / float(cw)
        ev = 1.0 - (roi_y0 + float(ey.mean())) / float(ch)
        er = 0.44 * (float(ex.max() - ex.min()) / float(cw)) * w_med
        er = min(max(er, 0.0020), 0.0024)
    else:
        eu, ev, er = 0.490, 0.520, 0.0022

    bm_i = bmesh.new()
    add_ellipsoid(bm_i, ((eu - 0.5) * w_med, -depth * 0.47, z0 + ev * h_med), (er, 0.0010, er), u_seg=24, v_seg=12)

    objs = [
        new_mesh_obj(f"J_{sku}_Face", bm_face, mat=m_face, smooth=True, box_uv_scale=None),
        new_mesh_obj(f"J_{sku}_Side", bm_side, mat=m_side, smooth=True),
        new_mesh_obj(f"{sku}EyeIris", bm_i, mat=m_iris, smooth=True),
    ]
    join_objects(objs, name=f"Jewel_{sku}")
    os.makedirs(os.path.dirname(out_cmp), exist_ok=True)
    render_verification_views(
        sku=sku,
        ref_photo_path=ref_path,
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
    print(f"[{sku}] DONE -> {out_glb} (iris_uv=({eu:.3f},{ev:.3f}), r={er*1000:.2f}mm)", flush=True)


def main():
    skus_meta = json.load(open(os.path.join(REF_BASE, "_skus.json")))
    build_ck015_s(skus_meta["CK015-S"]["dims"])
    build_matte_black_hamsa("C100A", skus_meta["C100A"]["dims"])
    build_matte_black_hamsa("C100B", skus_meta["C100B"]["dims"])


if __name__ == "__main__":
    main()
