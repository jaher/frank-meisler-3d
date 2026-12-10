#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuild for Universal Sculptures `SP-COLUM` (Columbus Monumental Panel):
  - Preserves the sculpted sterling-silver & gold Columbus ship prow, billowing sail, and
    filigree medallions (FM_PBR_SP-COLUM + POM) inside |x| < 0.250, z > 0.170.
  - Replaces the warped metallic-grey AI frame/posts with exact CAD architectural dark
    mahogany H-base, twin turned mahogany vertical columns, lathe-turned 24K brass foot
    collars, 4 brass suspension clamp brackets, and 2 turned brass spire finials matching
    SP-COLUM/00.jpg.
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

from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/universal-sculptures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/universal-sculptures")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def srgb_to_lin(rgb):
    return tuple(pow(max(0.0, min(1.0, c)), 2.2) for c in rgb) + (1.0,)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def revolve_profile(bm, profile_rz, cx, cy, z0, segs=32, uv_l=None):
    rings = []
    v_vals = []
    z_min = min(p[1] for p in profile_rz)
    z_max = max(p[1] for p in profile_rz)
    z_span = max(z_max - z_min, 1e-6)
    for r, z in profile_rz:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + z))])
        else:
            ring = []
            for s in range(segs):
                th = 2.0 * math.pi * (s / float(segs))
                ring.append(bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z0 + z)))
            rings.append(ring)
        v_vals.append((z - z_min) / z_span)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = v_vals[i], v_vals[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            c = r0[0]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((c, r1[sn], r1[s]))
        elif len(r0) == segs and len(r1) == 1:
            c = r1[0]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], c))
        elif len(r0) == segs and len(r1) == segs:
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                if uv_l:
                    u0, u1 = s / float(segs), (s + 1) / float(segs)
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[uv_l].uv = uv


def make_mahogany_mat():
    """Rich dark satin-varnished mahogany wood texture with natural fine grain."""
    H, W = 512, 512
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    rng = np.random.default_rng(1492)
    fine = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    # Fine horizontal/longitudinal wood pores + subtle cathedral growth variation
    grain = np.sin(2.0 * math.pi * (y * 18.0 + 0.14 * np.sin(2.0 * math.pi * x * 2.0))) * 0.5 + 0.5
    grain2 = np.sin(2.0 * math.pi * (y * 47.0 + 0.08 * np.cos(2.0 * math.pi * x * 3.0))) * 0.5 + 0.5
    g = np.clip(0.55 * grain + 0.25 * grain2 + 0.20 * (0.5 + fine * 0.22), 0.0, 1.0)
    # Deep espresso-mahogany palette matching SP-COLUM/00.jpg
    r = np.clip(0.11 + g * 0.16, 0.06, 0.30)
    gr = np.clip(0.055 + g * 0.085, 0.03, 0.16)
    b = np.clip(0.032 + g * 0.042, 0.015, 0.09)
    c_im = Image.fromarray((np.stack([r, gr, b], axis=-1) * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((np.clip(0.32 + (1.0 - g) * 0.18, 0.24, 0.52) * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((g * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.6))
    c_img = _load_packed_image("tex_spcolum_wood_col", c_im, "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_spcolum_wood_rgh", r_im, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image("tex_spcolum_wood_nrm", h_im, strength=1.1)
    return _make_bsdf_mat(
        "FM_SPCOLUM_MahoganyWood",
        metallic=0.0,
        roughness=0.38,
        coat=0.28,
        coat_roughness=0.18,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.35,
        auto_detail=False,
    )


def build_sp_colum():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/universal-sculptures/SP-COLUM.glb")
    panel = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = panel
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Keep sculpted central silver/gold Columbus relief & billowing sail (|x| < 0.245, z > 0.175);
    # remove warped AI wooden legs, side posts, and bottom crossbar.
    bm = bmesh.new()
    bm.from_mesh(panel.data)
    del_v = []
    for v in bm.verts:
        if v.co.z < 0.175:
            del_v.append(v)
        elif abs(v.co.x) > 0.246 and v.co.z < 0.72:
            del_v.append(v)
        elif v.co.x < -0.252:
            del_v.append(v)
        elif v.co.x > 0.275 and v.co.z < 0.65:
            del_v.append(v)
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Center panel X cleanly around 0.0, lift slightly so bottom clears H-base crossbar cleanly
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx_p = 0.5 * (min(xs) + max(xs))
    # Find center Y of the flat vertical relief backplate (median Y of z=0.30..0.60)
    mid_ys = [v.co.y for v in bm.verts if 0.28 < v.co.z < 0.60]
    cy_p = float(np.median(mid_ys)) if mid_ys else 0.0
    for v in bm.verts:
        v.co.x -= cx_p
        v.co.y -= cy_p
        # Keep panel sitting from z=0.22..0.95
        v.co.z += 0.020
    bm.to_mesh(panel.data)
    bm.free()
    panel.data.update()

    mat_wood = make_mahogany_mat()
    mat_brass = _make_bsdf_mat(
        "FM_SPCOLUM_TurnedBrass",
        base_color=srgb_to_lin((0.88, 0.72, 0.32)),
        metallic=0.96,
        roughness=0.19,
        auto_detail=True,
    )

    parts = [panel]
    post_x = 0.292  # Twin vertical mahogany columns flanking the silver relief panel

    # 1. Dark mahogany H-shaped architectural base (two deep front-to-back feet + central stretcher beam)
    foot_l = 0.340
    foot_w = 0.068
    foot_h = 0.088
    parts.append(make_beveled_box("SPCOLUM_FootL", (foot_w, foot_l, foot_h), (-post_x, 0.0, foot_h * 0.5), bevel=0.004, mat=mat_wood))
    parts.append(make_beveled_box("SPCOLUM_FootR", (foot_w, foot_l, foot_h), ( post_x, 0.0, foot_h * 0.5), bevel=0.004, mat=mat_wood))
    parts.append(make_beveled_box("SPCOLUM_Stretcher", (post_x * 2.0 - 0.02, 0.044, 0.056), (0.0, 0.0, 0.054), bevel=0.003, mat=mat_wood))

    # 2. Twin turned mahogany columns + 24K brass foot collars & spire finials
    bm_cols = bmesh.new()
    uv_col = bm_cols.loops.layers.uv.verify()
    bm_br = bmesh.new()
    uv_br = bm_br.loops.layers.uv.verify()

    wood_col_prof = [
        (0.0185, 0.165), (0.0180, 0.520), (0.0155, 0.880), (0.0140, 0.895),
    ]
    brass_base_prof = [
        (0.000, 0.086), (0.028, 0.086), (0.028, 0.094), (0.023, 0.102),
        (0.021, 0.158), (0.0225, 0.165), (0.0185, 0.168), (0.000, 0.168),
    ]
    brass_finial_prof = [
        (0.000, 0.892), (0.0165, 0.892), (0.0170, 0.900), (0.0145, 0.908),
        (0.0110, 0.935), (0.0055, 0.955), (0.0015, 0.962), (0.000, 0.964),
    ]
    clamp_prof = [
        (0.0165, -0.012), (0.0220, -0.012), (0.0220, 0.012), (0.0165, 0.012),
    ]
    for sx in (-post_x, post_x):
        revolve_profile(bm_cols, wood_col_prof, sx, 0.0, 0.0, segs=32, uv_l=uv_col)
        revolve_profile(bm_br, brass_base_prof, sx, 0.0, 0.0, segs=32, uv_l=uv_br)
        revolve_profile(bm_br, brass_finial_prof, sx, 0.0, 0.0, segs=28, uv_l=uv_br)
        # Upper & lower brass suspension rings + horizontal mounting straps into relief panel
        for z_br in (0.285, 0.835):
            revolve_profile(bm_br, clamp_prof, sx, 0.0, z_br, segs=28, uv_l=uv_br)
            strap_x = sx * 0.78
            parts.append(make_beveled_box(
                f"SPCOLUM_Strap_{sx:.0f}_{z_br:.2f}",
                (abs(sx) * 0.44, 0.012, 0.018),
                (strap_x, 0.0, z_br),
                bevel=0.0015,
                mat=mat_brass,
            ))

    parts.append(new_mesh_obj("SPCOLUM_WoodColumns", bm_cols, mat=mat_wood, smooth=True, box_uv_scale=None))
    parts.append(new_mesh_obj("SPCOLUM_BrassHardware", bm_br, mat=mat_brass, smooth=True, box_uv_scale=None))

    unify_uvs(parts)
    join_objects(parts, name="FM_SP-COLUM")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/universal-sculptures/SP-COLUM/00.jpg")
    render_verification_views(
        "SP-COLUM", ref_img, os.path.join(OUT_CMP, "SP-COLUM_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=7.0, alt_az_deg=38.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "SP-COLUM.glb"),
        {"height": 95.0, "width": 65.0, "length": 35.0},
        preserve_aspect=True,
    )
    print("SP-COLUM hybrid built!")


if __name__ == "__main__":
    build_sp_colum()
