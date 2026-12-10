#!/usr/bin/env python3
"""
Precision Blender Hand-Blown Glass Builder for Candlesticks `G1` (Glass Insert Set).

Revolves the exact silhouette measured pixel-for-pixel from refs/candlesticks/G1/00.png
into a watertight double-walled hand-blown refractive glass vessel with subtle warm
golden-amber lower luster, iridescent sheen, and blown-glass micro-ripple PBR normal map.
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from PIL import Image, ImageFilter

from blender.lib.mesh_utils import reset_scene, new_mesh_obj
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
REF_PHOTO = os.path.join(ORIG_SCRATCH, "refs/candlesticks/G1/00.png")
OUT_GLB = os.path.join(PASS_SCRATCH, "staged/candlesticks/G1.glb")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks/G1_after.png")
WORK_DIR = os.path.join(PASS_SCRATCH, "work/candlesticks/G1")


def build_glass_textures(work_dir):
    """Synthesize subtle blown-glass vertical warm amber-iridescent tint + gentle micro-ripple normal map."""
    os.makedirs(work_dir, exist_ok=True)
    H, W = 512, 512
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=bottom, 1=top (glTF V=0 bottom in Blender UV)
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]

    # Subtle hand-blown iridescent pearl-amber glass tint matching G1/00.png
    # Warm pale golden-honey thickness at bottom belly -> crystal pearl-cool mid-shoulder -> clear rim
    warm_w = np.exp(-((v - 0.18) / 0.22) ** 2) * 0.45 + np.exp(-((v - 0.85) / 0.14) ** 2) * 0.18
    cool_w = np.exp(-((v - 0.56) / 0.20) ** 2) * 0.22
    r = np.clip(0.92 + 0.07 * warm_w - 0.04 * cool_w, 0.78, 0.99)
    g = np.clip(0.91 + 0.02 * warm_w - 0.01 * cool_w, 0.78, 0.98)
    b = np.clip(0.90 - 0.14 * warm_w + 0.07 * cool_w, 0.70, 0.99)
    alb = np.stack([r, g, b], axis=-1)
    # Add ultra-subtle blown-glass shimmer bands
    shimmer = 0.025 * np.sin(u * 2.0 * math.pi * 3.0 + v * 5.0) * np.sin(v * math.pi)
    alb = np.clip(alb + shimmer[:, :, None], 0.0, 1.0)
    alb_p = os.path.join(work_dir, "g1_albedo.png")
    Image.fromarray((alb * 255.0).astype(np.uint8), "RGB").save(alb_p)

    # Smooth hand-blown organic glass micro-undulation normal map (seamlessly tileable in U via FFT/trig)
    rng = np.random.default_rng(4201)
    # Build smooth seamless periodic blown-glass ripple field directly from low-frequency harmonics
    rip_h = np.zeros((H, W), dtype=np.float32)
    for k in range(1, 7):
        for m in range(1, 6):
            amp = float(rng.uniform(-1.0, 1.0)) / (k * m)
            ph_u = float(rng.uniform(0, 2.0 * math.pi))
            ph_v = float(rng.uniform(0, 2.0 * math.pi))
            rip_h += amp * np.sin(u * 2.0 * math.pi * k + ph_u) * np.sin(v * math.pi * m + ph_v)
    rip_h = rip_h / (np.std(rip_h) + 1e-6) * 0.45
    rip_v = np.sin(v * 2.0 * math.pi * 5.0) * 0.16 + np.sin(v * 2.0 * math.pi * 11.0) * 0.06
    h_field = rip_h * 0.80 + rip_v * 0.35
    gx = (np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1)) * 0.5 * 0.95
    gy = np.zeros_like(h_field)
    gy[1:-1, :] = (h_field[2:, :] - h_field[:-2, :]) * 0.5 * 0.95
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nrm = np.stack([(-gx * inv_l) * 0.5 + 0.5, (gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    nrm_p = os.path.join(work_dir, "g1_normal.png")
    Image.fromarray((np.clip(nrm, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB").save(nrm_p)

    # Low roughness (0.045..0.095) with subtle hand-blown variation
    rgh = np.clip(0.055 + 0.025 * (rip_h - rip_h.min()) / max(rip_h.max() - rip_h.min(), 1e-4), 0.04, 0.11)
    orm = np.stack([np.ones_like(rgh), rgh, np.zeros_like(rgh)], axis=-1)
    orm_p = os.path.join(work_dir, "g1_orm.png")
    Image.fromarray((np.clip(orm, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB").save(orm_p)
    return alb_p, orm_p, nrm_p


def build_g1_mesh(H=0.050, segs=64):
    """
    Revolve exact double-walled glass vessel profile measured directly from refs/candlesticks/G1/00.png:
    Outer profile -> smooth rolled lip -> inner cavity -> thick solid glass punt base.
    """
    # Exact (r/H, z/H) outer wall curve measured from G1/00.png
    outer_pts = [
        (0.000, 0.000),
        (0.240, 0.000),
        (0.352, 0.004),
        (0.365, 0.032),
        (0.382, 0.082),
        (0.415, 0.130),
        (0.445, 0.180),
        (0.456, 0.250),
        (0.456, 0.340),
        (0.455, 0.430),
        (0.447, 0.515),
        (0.428, 0.585),
        (0.392, 0.640),
        (0.335, 0.695),
        (0.275, 0.742),
        (0.256, 0.778),
        (0.272, 0.818),
        (0.312, 0.865),
        (0.336, 0.912),
        (0.334, 0.952),
        (0.312, 0.985),
        (0.278, 1.000),
        # Rolled top rim curving smoothly inward into cavity
        (0.242, 0.996),
        (0.214, 0.972),
        (0.200, 0.930),
        (0.194, 0.865),
        (0.192, 0.785),
        (0.228, 0.715),
        (0.318, 0.625),
        (0.372, 0.510),
        (0.384, 0.380),
        (0.374, 0.255),
        (0.328, 0.165),
        (0.245, 0.125),
        (0.120, 0.112),
        (0.000, 0.110),
    ]

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    rings = []
    v_coords = []

    # Compute cumulative arc length along profile for clean distortion-free UVs
    arc = [0.0]
    for i in range(1, len(outer_pts)):
        dr = outer_pts[i][0] - outer_pts[i - 1][0]
        dz = outer_pts[i][1] - outer_pts[i - 1][1]
        arc.append(arc[-1] + math.hypot(dr, dz))
    tot_arc = max(arc[-1], 1e-6)

    for idx, (rf, zf) in enumerate(outer_pts):
        r = rf * H
        z = zf * H
        if rf < 1e-5:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for s in range(segs):
                th = (s / float(segs)) * 2.0 * math.pi
                ring.append(bm.verts.new((r * math.cos(th), r * math.sin(th), z)))
            rings.append(ring)
        v_coords.append(zf)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0_uv, v1_uv = v_coords[i], v_coords[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            c = r0[0]
            for s in range(segs):
                sn = (s + 1) % segs
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                f = bm.faces.new((c, r1[sn], r1[s]))
                for lp, uvco in zip(f.loops, [((u0 + u1) * 0.5, v0_uv), (u1, v1_uv), (u0, v1_uv)]):
                    lp[uv_l].uv = uvco
        elif len(r0) == segs and len(r1) == 1:
            c = r1[0]
            for s in range(segs):
                sn = (s + 1) % segs
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                f = bm.faces.new((r0[s], r0[sn], c))
                for lp, uvco in zip(f.loops, [(u0, v0_uv), (u1, v0_uv), ((u0 + u1) * 0.5, v1_uv)]):
                    lp[uv_l].uv = uvco
        elif len(r0) == segs and len(r1) == segs:
            for s in range(segs):
                sn = (s + 1) % segs
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                for lp, uvco in zip(f.loops, [(u0, v0_uv), (u1, v0_uv), (u1, v1_uv), (u0, v1_uv)]):
                    lp[uv_l].uv = uvco

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def main():
    reset_scene()
    alb_p, orm_p, nrm_p = build_glass_textures(WORK_DIR)

    mat = bpy.data.materials.new("FM_Glass_G1")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    def _load(p, cs):
        img = bpy.data.images.load(p)
        img.colorspace_settings.name = cs
        img.pack()
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        return n

    c_n = _load(alb_p, "sRGB")
    orm_n = _load(orm_p, "Non-Color")
    nrm_n = _load(nrm_p, "Non-Color")

    nt.links.new(c_n.outputs["Color"], bsdf.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm_n.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.14
    nt.links.new(nrm_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["IOR"].default_value = 1.50
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.88
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.65

    bm = build_g1_mesh(H=0.050, segs=64)
    obj = new_mesh_obj("FM_G1_GlassCup", bm, mat=mat, smooth=True, box_uv_scale=None)
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="G1",
        ref_photo_path=REF_PHOTO,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=8.0,
        alt_az_deg=38.0,
        alt_elev_deg=24.0,
        samples=32,
        res=480,
    )

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 5.0, "width": 3.5, "length": 3.5},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[candlesticks/G1] GLASS OK -> {OUT_GLB} | cmp={OUT_CMP}", flush=True)


if __name__ == "__main__":
    main()
