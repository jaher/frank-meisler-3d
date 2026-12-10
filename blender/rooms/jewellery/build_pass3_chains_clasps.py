#!/usr/bin/env python3
"""
Pass 3 Hybrid Jewellery Hardware Rebuilds:
  - C015, C015-G, C015-S (Jerusalem Ball Pendants): Preserves sculpted Jerusalem ball (FM_PBR_*)
    and replaces broken dotted AI chains with continuous fine 2-strand helical braided sterling
    silver / 18K gold V-chains + circular top bail ring.
  - CK015-G (Gold Jerusalem Ball Key Holder): Preserves sculpted golden Jerusalem ball
    (FM_PBR_CK015-G) and replaces melted AI clasp/links with machined 18K gold keyhole spring
    clasp + 4 interlocking 3D oval chain links (matching Pass 2 CK015-S standard).
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

from blender.lib.materials import _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb
from blender.rooms.jewellery.build_jewellery_pass2 import _add_oval_chain_link, _add_keyhole_clasp

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewellery")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewellery")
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


def build_rope_chain(p0, p1, radius=0.00042, turns=18, steps=110, segs=8):
    bm = bmesh.new()
    v0, v1 = Vector(p0), Vector(p1)
    t_dir = (v1 - v0).normalized()
    up = Vector((0, 1, 0)) if abs(t_dir.y) < 0.9 else Vector((1, 0, 0))
    n1 = t_dir.cross(up).normalized()
    n2 = t_dir.cross(n1).normalized()
    strand_r, helix_r = radius * 0.62, radius * 0.50
    for phase in (0.0, math.pi):
        rings = []
        for i in range(steps + 1):
            s = i / float(steps)
            ang = phase + 2.0 * math.pi * turns * s
            center = v0.lerp(v1, s) + (n1 * math.cos(ang) + n2 * math.sin(ang)) * helix_r
            ring = [bm.verts.new(center + (n1 * math.cos(2 * math.pi * k / segs) + n2 * math.sin(2 * math.pi * k / segs)) * strand_r) for k in range(segs)]
            rings.append(ring)
        for i in range(steps):
            for k in range(segs):
                kn = (k + 1) % segs
                bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    return bm


def darken_pendant_patina(ball, gold_tint=False):
    """Deepen oxidized recessed contrast & rich 24K gold saturation directly on Base Color image."""
    for mat in ball.data.materials:
        if not mat or not mat.use_nodes:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        # Follow Base Color link directly (handles Mix/VertexColor nodes cleanly)
        visited = set()
        stack = [bsdf.inputs["Base Color"]]
        imgs = []
        while stack:
            sock = stack.pop()
            for lnk in sock.links:
                nd = lnk.from_node
                if nd in visited:
                    continue
                visited.add(nd)
                if nd.type == "TEX_IMAGE" and nd.image:
                    imgs.append(nd.image)
                else:
                    for inp in nd.inputs:
                        if inp.is_linked:
                            stack.append(inp)
        for img in imgs:
            w, h = img.size
            px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            rgb = px[:, :, :3]
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            # Strong contrast gamma so dark recessed arches/windows pop like real oxidized silver/gold!
            gamma = 1.75 if not gold_tint else 1.60
            scale = np.power(np.clip(luma, 1e-4, 1.0), gamma - 1.0) * (0.86 if not gold_tint else 0.88)
            rgb = np.clip(rgb * scale[:, :, None], 0.0, 1.0)
            if gold_tint:
                rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 1.18, 0.0, 1.0)
                rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.98, 0.0, 1.0)
                rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.56, 0.0, 1.0)
            px[:, :, :3] = rgb
            img.pixels[:] = px.ravel()
            img.pack()
        bsdf.inputs["Metallic"].default_value = 0.94
        if not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = 0.23


def build_pendant(sku, z_cut, gold_bail=False, gold_tint=False):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jewellery/{sku}.glb")
    ball = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = ball
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    darken_pendant_patina(ball, gold_tint=gold_tint)

    bm = bmesh.new()
    bm.from_mesh(ball.data)
    del_v = [v for v in bm.verts if v.co.z > z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    ztop = max(v.co.z for v in bm.verts)
    bm.to_mesh(ball.data)
    bm.free()
    ball.data.update()

    # All three pendants (C015, C015-G, C015-S) hang on a sterling-silver chain in real studio photos;
    # C015-G features a 24K gold bail ring matching its gold-plated Jerusalem sphere.
    mat_ch = _make_bsdf_mat(f"FM_{sku}_SilverChain", base_color=srgb_to_lin((0.88, 0.89, 0.91)), metallic=0.97, roughness=0.16, auto_detail=False)
    bail_col = (0.90, 0.74, 0.32) if gold_bail else (0.88, 0.89, 0.91)
    mat_bail = _make_bsdf_mat(f"FM_{sku}_Bail", base_color=srgb_to_lin(bail_col), metallic=0.97, roughness=0.16, auto_detail=False)

    # Crisp circular bail ring seated at top crown of Jerusalem ball
    bm_bail = bmesh.new()
    _add_oval_chain_link(bm_bail, cx, cy, ztop + 0.0012, rx=0.0018, rz=0.0022, wire_r=0.00048, rot_z_rad=0.0)
    bail = new_mesh_obj(f"{sku}_Bail", bm_bail, mat=mat_bail, smooth=True, box_uv_scale=40.0)

    # Continuous fine braided V-chain rising symmetrically from bail eyelet
    z_end = 0.0365
    x_spread = 0.0115
    bm_l = build_rope_chain((cx - 0.0008, cy, ztop + 0.0024), (cx - x_spread, cy, z_end), radius=0.00044, turns=16, steps=90)
    bm_r = build_rope_chain((cx + 0.0008, cy, ztop + 0.0024), (cx + x_spread, cy, z_end), radius=0.00044, turns=16, steps=90)
    ch_l = new_mesh_obj(f"{sku}_ChainL", bm_l, mat=mat_ch, smooth=True, box_uv_scale=40.0)
    ch_r = new_mesh_obj(f"{sku}_ChainR", bm_r, mat=mat_ch, smooth=True, box_uv_scale=40.0)

    parts = [ball, bail, ch_l, ch_r]
    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_img = os.path.join(ORIG_SCRATCH, f"refs/jewellery/{sku}/00.jpg")
    if not os.path.exists(ref_img):
        ref_img = os.path.join(ORIG_SCRATCH, f"refs/jewellery/{sku}/00.png")
    render_verification_views(
        sku, ref_img, os.path.join(OUT_CMP, f"{sku}_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, f"{sku}.glb"),
        {"height": 3.6, "width": 2.4, "length": 1.8},
        preserve_aspect=True,
    )
    print(f"{sku} hybrid built!")


def build_ck015_g():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewellery/CK015-G.glb")
    ball = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = ball
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(ball.data)
    del_v = [v for v in bm.verts if v.co.z > 0.0315]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    w_ball = max(xs) - min(xs)
    ztop = max(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
    bm.to_mesh(ball.data)
    bm.free()
    ball.data.update()

    # CK015-G studio photo: rich 24K gold/silver Jerusalem sphere + gold bail ring + polished rhodium/silver chain & keyhole clasp!
    darken_pendant_patina(ball, gold_tint=True)
    mat_gold = _make_bsdf_mat("FM_CK015G_GoldBail", base_color=srgb_to_lin((0.90, 0.73, 0.30)), metallic=0.97, roughness=0.16, auto_detail=False)
    mat_sil = _make_bsdf_mat("FM_CK015G_SilverHardware", base_color=srgb_to_lin((0.89, 0.90, 0.92)), metallic=0.97, roughness=0.14, auto_detail=False)

    bm_bail = bmesh.new()
    _add_oval_chain_link(bm_bail, 0.0, 0.0, ztop + 0.0018, rx=0.0026, rz=0.0032, wire_r=0.00075, rot_z_rad=0.0)
    bail = new_mesh_obj("CK015G_Bail", bm_bail, mat=mat_gold, smooth=True, box_uv_scale=25.0)

    bm_hw = bmesh.new()
    z_link = ztop + 0.0064
    for i in range(4):
        _add_oval_chain_link(bm_hw, 0.0, 0.0, z_link, rx=0.0025, rz=0.0036, wire_r=0.00078, rot_z_rad=(math.pi * 0.5 if i % 2 == 0 else 0.0))
        z_link += 0.0052
    _add_keyhole_clasp(bm_hw, z_tab_bot=z_link - 0.0015, H_total=0.0860, W_sphere=max(w_ball, 0.028))
    hw = new_mesh_obj("CK015G_Hardware", bm_hw, mat=mat_sil, smooth=True, box_uv_scale=25.0)

    parts = [ball, bail, hw]
    unify_uvs(parts)
    join_objects(parts, name="FM_CK015-G")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/jewellery/CK015-G/00.jpg")
    if not os.path.exists(ref_img):
        ref_img = os.path.join(ORIG_SCRATCH, "refs/jewellery/CK015-G/00.png")
    render_verification_views(
        "CK015-G", ref_img, os.path.join(OUT_CMP, "CK015-G_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "CK015-G.glb"),
        {"height": 8.6, "width": 3.0, "length": 3.0},
        preserve_aspect=True,
    )
    print("CK015-G hybrid built!")


if __name__ == "__main__":
    build_pendant("C015", z_cut=0.0155, gold_bail=False, gold_tint=False)
    build_pendant("C015-G", z_cut=0.0205, gold_bail=True, gold_tint=True)
    build_pendant("C015-S", z_cut=0.0215, gold_bail=False, gold_tint=False)
    build_ck015_g()
