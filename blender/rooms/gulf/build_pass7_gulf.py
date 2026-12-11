#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Gulf Room Flagships (2 pieces, $97,000 combined!):
  1. UAE-1  SPHERE OF THE EMIRATES ($61,000, 35x25x25 cm) — Preserve sculpted Emirates sphere,
            Sheikh Zayed Grand Mosque interior, Arabic filigree dome & swirling gold collar (`FM_PBR_UAE-1`
            with POM intact); replace lumpy chalky-grey base with exact CAD 2-tier circular mirror-polished
            Nero Assoluto black granite pedestal + cylinder-curved floating 24K gold `Frank Meisler` signature
            on the upper circular tier matching `refs/gulf/UAE-1/00.jpg`.
  2. UAE-2  SHEIKH ZAYED WITH A FALCON ($36,000, 25x40x50 cm) — Preserve sculpted portrait & falcon
            relief frame (`FM_PBR_UAE-2` with POM intact); replace warped grey base (with painted white
            glare patch) & lumpy white posts with exact CAD 2-tier beveled rectangular Nero Assoluto
            granite plinth + 2 lathe-turned mirror-chrome steel pillars + 2 turned 24K gold flanged
            base collars + bottom-left floating sterling-silver `Frank Meisler` signature matching `UAE-2/00.jpg`.
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.jerusalem.build_k020_masterpiece import (
    _make_fbm_grid,
    make_champagne_gold_mat,
    make_nero_granite_mat,
    unify_uvs,
)
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth, make_lathe_part

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/gulf"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/gulf")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/gulf")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def make_mirror_chrome_mat(name="FM_UAE2_MirrorChrome", seed=410):
    """Turned mirror-polished stainless/chrome steel pillars matching UAE-2/00.jpg."""
    H, W = 256, 256
    fbm, hi = _make_fbm_grid(H, W, seed, octaves=((16, 0.5), (64, 0.5)))
    base = np.clip(0.82 + (fbm - 0.5) * 0.05 + hi * 0.01, 0.72, 0.90)
    col = np.stack([base * 0.99, base * 1.00, base * 1.02], axis=-1)
    rgh = np.clip(0.08 + (fbm - 0.5) * 0.03, 0.04, 0.14)
    hgt = np.clip(0.50 + hi * 0.05, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.98,
        roughness=0.08,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.18),
        normal_strength=0.08,
        auto_detail=False,
    )


def _extract_sig_rgba(metallic_tone="gold"):
    """Extract razor-sharp Frank Meisler cursive script RGBA mask from high-res reference."""
    sig_src = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"
    im = Image.open(sig_src).convert("RGB")
    W, H = im.size
    arr = np.array(im, dtype=np.float32)
    ry0, ry1 = int(H * 0.72), int(H * 0.89)
    rx0, rx1 = int(W * 0.52), int(W * 0.80)
    sub = arr[ry0:ry1, rx0:rx1]
    gold = (sub[:, :, 0] > sub[:, :, 2] + 35) & (sub[:, :, 0] > 110)
    ys, xs = np.where(gold)
    pad_x = max(12, int((xs.max() - xs.min()) * 0.10))
    pad_y = max(8, int((ys.max() - ys.min()) * 0.18))
    crop = im.crop((
        max(0, rx0 + int(xs.min()) - pad_x), max(0, ry0 + int(ys.min()) - pad_y),
        min(W, rx0 + int(xs.max()) + pad_x), min(H, ry0 + int(ys.max()) + pad_y),
    )).resize((512, 160), Image.LANCZOS)
    c_arr = np.array(crop, dtype=np.float32) / 255.0
    gold_score = np.maximum(c_arr[:, :, 0] - c_arr[:, :, 2], (c_arr[:, :, 0] + c_arr[:, :, 1]) * 0.5 - 0.35)
    alpha = np.clip((gold_score - 0.12) / 0.16, 0.0, 1.0)
    if metallic_tone == "silver":
        luma = np.clip(0.299 * c_arr[:, :, 0] + 0.587 * c_arr[:, :, 1] + 0.114 * c_arr[:, :, 2], 0.0, 1.0)
        s_val = np.clip(luma * 1.15 + 0.25, 0.68, 0.96)
        rgb = np.stack([s_val * 0.99, s_val * 1.00, s_val * 1.02], axis=-1)
    else:
        rgb = np.stack([
            np.clip(c_arr[:, :, 0] * 1.12 + 0.12, 0.65, 0.98),
            np.clip(c_arr[:, :, 1] * 1.05 + 0.08, 0.48, 0.82),
            np.clip(c_arr[:, :, 2] * 0.85 + 0.02, 0.16, 0.42),
        ], axis=-1)
    rgba = np.concatenate([rgb, alpha[:, :, None]], axis=-1)
    return Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")


def make_curved_cyl_sig(sku, radius, arc_width, cz, metallic_tone="gold", segs=16):
    """Curved floating Frank Meisler signature hugging a circular drum at `radius` facing `-Y`."""
    sig_im = _extract_sig_rgba(metallic_tone=metallic_tone)
    c_img = _load_packed_image(f"tex_{sku}_sig_rgba", sig_im, "sRGB", use_jpeg=False)
    mat = bpy.data.materials.new(name=f"FM_{sku}_Sig")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = c_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.18
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    if hasattr(mat, "alpha_threshold"):
        mat.alpha_threshold = 0.38

    h = arc_width * (160.0 / 512.0)
    total_ang = arc_width / radius
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    v_bot, v_top = [], []
    for i in range(segs + 1):
        u = i / float(segs)
        ang = (u - 0.5) * total_ang
        x = radius * math.sin(ang)
        y = -radius * math.cos(ang)
        v_bot.append(bm.verts.new((x, y, cz - h * 0.5)))
        v_top.append(bm.verts.new((x, y, cz + h * 0.5)))
    for i in range(segs):
        u0 = i / float(segs)
        u1 = (i + 1) / float(segs)
        f = bm.faces.new((v_bot[i], v_bot[i + 1], v_top[i + 1], v_top[i]))
        f.smooth = True
        for lp, uv in zip(f.loops, [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]):
            lp[uvl].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(f"{sku}_CurvedSig", bm, mat=mat, smooth=True, box_uv_scale=None)


def make_flat_sig(sku, width, cx, cz, y_front, metallic_tone="silver"):
    sig_im = _extract_sig_rgba(metallic_tone=metallic_tone)
    c_img = _load_packed_image(f"tex_{sku}_sig_rgba", sig_im, "sRGB", use_jpeg=False)
    mat = bpy.data.materials.new(name=f"FM_{sku}_Sig")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = c_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.18
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    if hasattr(mat, "alpha_threshold"):
        mat.alpha_threshold = 0.38

    h = width * (160.0 / 512.0)
    bm = bmesh.new()
    v0 = bm.verts.new((cx - width * 0.5, y_front, cz - h * 0.5))
    v1 = bm.verts.new((cx + width * 0.5, y_front, cz - h * 0.5))
    v2 = bm.verts.new((cx + width * 0.5, y_front, cz + h * 0.5))
    v3 = bm.verts.new((cx - width * 0.5, y_front, cz + h * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uvl].uv = uv
    return new_mesh_obj(f"{sku}_FlatSig", bm, mat=mat, smooth=False, box_uv_scale=None)


def make_beveled_drum(name, r, z0, z1, mat, segs=72, bevel=0.0018):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=(z1 - z0),
        matrix=Matrix.Translation((0.0, 0.0, 0.5 * (z0 + z1))),
    )
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=3, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=6.0)


def make_uae1_dune_swirl(name, z0, z1, mat, n_u=96, n_v=32):
    """
    Precision CAD brushed champagne-gold swirling desert-dune bell pedestal matching UAE-1/00.jpg & 01.jpg:
    Smoothly tapers from a gently scalloped 8-lobe base (r~0.084m on Tier 2 granite) with 3 dramatic
    helical swept sand-dune crests spiraling upward into the waist cradling the gunmetal Emirates sphere!
    """
    bm = bmesh.new()
    rings = []
    for vi in range(n_v + 1):
        t = vi / float(n_v)
        z = z0 + t * (z1 - z0)
        # Concave ogee bell curve from wide dune base (0.084m) to narrow waist (0.044m)
        r_base = 0.084 * (1.0 - t) ** 0.72 + 0.044 * (t ** 0.72)
        if t < 0.10:
            # Slight lip flare where swirl rests crisply on Tier 2 granite
            r_base += 0.0025 * (1.0 - t / 0.10)
        # Helical twist angle + smooth fade at very bottom & waist
        twist = t * 2.15
        env = math.sin(min(1.0, t * 4.5) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - t) * 2.6) * math.pi * 0.5)
        row = []
        for ui in range(n_u):
            phi = (ui / float(n_u)) * 2.0 * math.pi
            # 3 sweeping sand-dune ridges (sharp ridge crest + concave scooped trough like UAE-1/00.jpg!)
            wave = math.sin(3.0 * (phi - twist) + 0.65)
            # Sharpen ridge crest, broaden smooth scooped basin
            ridge = (0.5 * (wave + 1.0)) ** 1.65 - 0.38
            # Subtle 8-lobe architectural facet along very bottom flange (visible in UAE-1/00.jpg)
            flange = 0.0018 * math.cos(8.0 * phi) * max(0.0, 1.0 - t * 3.5)
            r = r_base + ridge * 0.0115 * env + flange
            row.append(bm.verts.new((r * math.cos(phi), r * math.sin(phi), z)))
        rings.append(row)

    for vi in range(n_v):
        r0, r1 = rings[vi], rings[vi + 1]
        for ui in range(n_u):
            un = (ui + 1) % n_u
            f = bm.faces.new((r0[ui], r0[un], r1[un], r1[ui]))
            f.smooth = True

    bot_c = bm.verts.new((0.0, 0.0, z0))
    top_c = bm.verts.new((0.0, 0.0, z1))
    for ui in range(n_u):
        un = (ui + 1) % n_u
        bm.faces.new((bot_c, rings[0][un], rings[0][ui]))
        bm.faces.new((top_c, rings[-1][ui], rings[-1][un]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=12.0)


def build_uae1():
    """UAE-1: Sphere of the Emirates ($61,000, 35x25x25 cm)."""
    sku = "UAE-1"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/gulf/UAE-1.glb")
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim rough 2-tier base AND lumpy pale swirl below narrow waist z=0.0975; keep gunmetal Emirates sphere + mosque + dome!
    z_cut = 0.0975
    bm = bmesh.new()
    bm.from_mesh(fig.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Center gunmetal sphere symmetrically on pedestal axis
    sphere_pts = [v.co for v in bm.verts if 0.12 <= v.co.z <= 0.24]
    cx_f = 0.5 * (min(p.x for p in sphere_pts) + max(p.x for p in sphere_pts))
    cy_f = 0.5 * (min(p.y for p in sphere_pts) + max(p.y for p in sphere_pts))
    zmin = min(v.co.z for v in bm.verts)
    tier2_top = 0.0520
    swirl_top = 0.1040
    dz = (swirl_top - 0.0040) - zmin
    for v in bm.verts:
        v.co.x -= cx_f
        v.co.y -= cy_f
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat("FM_UAE-1_NeroGranite", seed=401)
    mat_swirl_gold = make_champagne_gold_mat("FM_UAE-1_SwirlGold", polished=False, seed=408)
    parts = [
        fig,
        make_beveled_drum("UAE1_Tier1", 0.1230, 0.0000, 0.0250, mat_granite, segs=80, bevel=0.0018),
        make_beveled_drum("UAE1_Tier2", 0.1060, 0.0240, tier2_top, mat_granite, segs=80, bevel=0.0018),
        make_uae1_dune_swirl("UAE1_DuneSwirl", tier2_top - 0.0010, swirl_top + 0.0045, mat_swirl_gold),
        # Signature sits cleanly on upper circular Tier 2 front curve matching UAE-1/00.jpg!
        make_curved_cyl_sig(sku, radius=0.1066, arc_width=0.044, cz=0.0380, metallic_tone="gold", segs=18),
    ]
    unify_uvs(parts)
    join_objects(parts, name="FM_UAE-1")

    render_verification_views(
        sku, os.path.join(REF_BASE, sku, "00.jpg"),
        os.path.join(OUT_CMP, "UAE-1_pass7.png"),
        front_az_deg=0.0, front_elev_deg=15.0, alt_az_deg=42.0, alt_elev_deg=20.0,
        samples=32, res=580, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, "UAE-1.glb")
    normalize_and_export_glb(out_glb, {"height": 35.0, "width": 25.0, "length": 25.0}, preserve_aspect=True)
    print(f"[UAE-1] Pass 7 Gulf Flagship DONE -> {out_glb}", flush=True)


def build_uae2():
    """UAE-2: Sheikh Zayed with a Falcon ($36,000, 25x40x50 cm)."""
    sku = "UAE-2"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/gulf/UAE-2.glb")
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Probe exact symmetric pillar X position from existing frame before trimming
    bm = bmesh.new()
    bm.from_mesh(fig.data)
    frame_pts = [v.co for v in bm.verts if v.co.z > 0.060 and v.co.z < 0.220]
    # Frame sits slightly left of Falcon tail; center the frame (excluding protruding falcon tail on +X)
    # Using original X bounds of plinth (which centered the sculpture nicely under the frame)
    plinth_pts = [v.co for v in bm.verts if v.co.z < 0.025]
    cx_p = 0.5 * (min(p.x for p in plinth_pts) + max(p.x for p in plinth_pts))
    cy_p = 0.5 * (min(p.y for p in plinth_pts) + max(p.y for p in plinth_pts))
    pillar_pts = [v.co for v in bm.verts if 0.034 <= v.co.z <= 0.048]
    if pillar_pts:
        px_span = 0.5 * (max(p.x for p in pillar_pts) - min(p.x for p in pillar_pts))
        px_mid = 0.5 * (max(p.x for p in pillar_pts) + min(p.x for p in pillar_pts)) - cx_p
        px_half = max(0.036, min(0.052, px_span - 0.006))
    else:
        px_mid, px_half = -0.004, 0.044

    # Trim warped grey base + lumpy posts below z=0.0535, keep crisp Sheikh Zayed + Falcon frame (`FM_PBR_UAE-2`)
    z_cut = 0.0535
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Measure exact flat lower frame rail height (near pillar X) so chrome pillars embed solidly with zero air gap!
    rail_pts = [v.co for v in bm.verts if abs(v.co.x - cx_p) < 0.055 and v.co.z < 0.075]
    z_rail = min(p.z for p in rail_pts) if rail_pts else min(v.co.z for v in bm.verts)
    pillar_top = 0.0555
    dz = (pillar_top - 0.0020) - z_rail
    for v in bm.verts:
        v.co.x -= cx_p
        v.co.y -= cy_p
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat("FM_UAE-2_NeroGranite", seed=402)
    mat_chrome = make_mirror_chrome_mat("FM_UAE-2_MirrorChrome", seed=410)
    mat_gold = make_champagne_gold_mat("FM_UAE-2_GoldCollar", polished=True, seed=412)

    t1_w, t1_d, t1_h = 0.194, 0.088, 0.0155
    t2_w, t2_d, t2_h = 0.168, 0.052, 0.0295

    parts = [
        fig,
        make_beveled_rect_plinth("UAE2_Tier1", t1_w, t1_d, 0.0000, t1_h, mat_granite, bevel=0.0012),
        make_beveled_rect_plinth("UAE2_Tier2", t2_w, t2_d, t1_h - 0.0008, t2_h, mat_granite, bevel=0.0012),
    ]

    # Two mirror-chrome cylindrical pillars embedding solidly into frame rail + crisp thin 24K gold washers (UAE-2/00.jpg!)
    pillar_prof = [(0.0068, t2_h + 0.0008), (0.0068, pillar_top + 0.0045)]
    collar_prof = [
        (0.0108, t2_h - 0.0004), (0.0108, t2_h + 0.0012),
        (0.0092, t2_h + 0.0019), (0.0072, t2_h + 0.0024),
    ]
    for idx, sx in enumerate((-1.0, 1.0)):
        px = px_mid + sx * px_half
        parts.append(make_lathe_part(f"UAE2_ChromePillar{idx}", pillar_prof, mat_chrome, segs=40, cx=px, cy=0.0))
        parts.append(make_lathe_part(f"UAE2_GoldCollar{idx}", collar_prof, mat_gold, segs=40, cx=px, cy=0.0))

    # Bottom-left floating sterling-silver Frank Meisler signature on Tier 1 front face matching UAE-2/00.jpg!
    parts.append(make_flat_sig(sku, width=0.027, cx=-0.068, cz=t1_h * 0.50, y_front=-t1_d * 0.5 - 0.0005, metallic_tone="silver"))

    unify_uvs(parts)
    join_objects(parts, name="FM_UAE-2")

    render_verification_views(
        sku, os.path.join(REF_BASE, sku, "00.jpg"),
        os.path.join(OUT_CMP, "UAE-2_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=580, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, "UAE-2.glb")
    normalize_and_export_glb(out_glb, {"height": 25.0, "width": 40.0, "length": 50.0}, preserve_aspect=True)
    print(f"[UAE-2] Pass 7 Gulf Flagship DONE -> {out_glb}", flush=True)


def main():
    build_uae1()
    build_uae2()
    print("ALL 2 GULF PASS 7 FLAGSHIPS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
