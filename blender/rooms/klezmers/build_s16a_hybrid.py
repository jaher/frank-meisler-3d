#!/usr/bin/env python3
"""
Hybrid Sculpt + Precision CAD Granite Plinth Builder for Klezmers `S16A` (Clarinetist).

Preserves 100% of the sculpted sterling-silver & 24K-gold Clarinetist above the shoes
(and its exact UVs + registered S16A-height.webp POM heightmap), while replacing the
washed grey plinth with:
  - Precision matte-black circular turntable foot disk (matching refs/klezmers/S16A/00.png)
  - Precision beveled polished jet-black Nero Assoluto granite square plinth (8.0 x 8.0 x 2.45 cm)
  - Crisp raised alpha-cutout 24K gold *Frank Meisler* relief signature centered on the front face!

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/klezmers/build_s16a_hybrid.py
"""

import math
import os
import shutil
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Matrix
from PIL import Image

from blender.lib.materials import _load_packed_image, _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
SRC_GLB = os.path.join(PASS_SCRATCH, "staged/klezmers/S16A.glb")
SRC_HEIGHT = os.path.join(PASS_SCRATCH, "staged/klezmers/S16A-height.webp")
REF_00 = os.path.join(ORIG_SCRATCH, "refs/klezmers/S16A/00.png")
SIG_SRC = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/klezmers/S16A.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/klezmers/S16A-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/klezmers/S16A_hybrid_after.png")


def _normal_from_height(h_f32, gain=2.4):
    gx = (np.roll(h_f32, -1, axis=1) - np.roll(h_f32, 1, axis=1)) * 0.5 * gain
    gy = (np.roll(h_f32, -1, axis=0) - np.roll(h_f32, 1, axis=0)) * 0.5 * gain
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    rgb = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")


def _make_granite_mat():
    S = 512
    rng = np.random.default_rng(1601)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    vein = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * U + 3 * V) + 0.8 * np.sin(2 * math.pi * (5 * U - 4 * V)))
    speck = np.clip(rng.uniform(0.0, 1.0, (S, S)).astype(np.float32) ** 8.5, 0.0, 1.0)
    fine = 0.5 + 0.5 * np.sin(2 * math.pi * (31 * U + 19 * V)) * np.cos(2 * math.pi * (23 * U - 29 * V))

    lum = np.clip(0.016 + 0.011 * vein + 0.008 * fine + 0.065 * speck, 0.012, 0.12)
    alb = np.stack([lum * 0.94, lum * 0.97, lum * 1.04], axis=-1)
    rgh = np.clip(0.11 + 0.06 * (1.0 - vein) + 0.06 * speck, 0.09, 0.23)
    nrm = _normal_from_height((0.35 * vein + 0.40 * fine + 0.25 * speck).astype(np.float32), gain=0.45)

    c_img = _load_packed_image("tex_s16a_gran_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_s16a_gran_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_s16a_gran_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_S16A_BlackGranite",
        metallic=0.0,
        roughness=0.14,
        coat=0.24,
        coat_roughness=0.07,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.10,
        auto_detail=False,
    )


def _make_signature_front_mat():
    im = Image.open(SIG_SRC).convert("RGB")
    W, H = im.size
    arr = np.array(im, dtype=np.float32)
    ry0, ry1 = int(H * 0.72), int(H * 0.89)
    rx0, rx1 = int(W * 0.52), int(W * 0.80)
    sub = arr[ry0:ry1, rx0:rx1]
    gold = (sub[:, :, 0] > sub[:, :, 2] + 35) & (sub[:, :, 0] > 110)
    ys, xs = np.where(gold)
    pad_x = max(12, int((xs.max() - xs.min()) * 0.10))
    pad_y = max(8, int((ys.max() - ys.min()) * 0.18))
    cx0 = max(0, rx0 + int(xs.min()) - pad_x)
    cy0 = max(0, ry0 + int(ys.min()) - pad_y)
    cx1 = min(W, rx0 + int(xs.max()) + pad_x)
    cy1 = min(H, ry0 + int(ys.max()) + pad_y)
    crop = im.crop((cx0, cy0, cx1, cy1)).resize((512, 160), Image.LANCZOS)

    c_arr = np.array(crop, dtype=np.float32) / 255.0
    gold_score = np.maximum(c_arr[:, :, 0] - c_arr[:, :, 2], (c_arr[:, :, 0] + c_arr[:, :, 1]) * 0.5 - 0.35)
    alpha = np.clip((gold_score - 0.12) / 0.16, 0.0, 1.0)
    gold_rgb = np.stack([
        np.clip(c_arr[:, :, 0] * 1.12 + 0.12, 0.65, 0.98),
        np.clip(c_arr[:, :, 1] * 1.05 + 0.08, 0.48, 0.82),
        np.clip(c_arr[:, :, 2] * 0.85 + 0.02, 0.16, 0.42),
    ], axis=-1)
    rgba = np.concatenate([gold_rgb, alpha[:, :, None]], axis=-1)
    rgba_im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    nrm_im = _normal_from_height(alpha.astype(np.float32), gain=4.2)

    c_img = _load_packed_image("tex_s16a_sig_rgba", rgba_im, "sRGB", use_jpeg=False)
    n_img = _load_packed_image("tex_s16a_sig_nrm", nrm_im, "Non-Color", use_jpeg=False)

    mat = bpy.data.materials.new("FM_S16A_GoldSignature")
    mat.use_nodes = True
    mat.blend_method = "CLIP"
    mat.alpha_threshold = 0.38
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Roughness"].default_value = 0.19
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.image = c_img
    nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_c.outputs["Alpha"], bsdf.inputs["Alpha"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = n_img
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.95
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def main():
    reset_scene()

    # 1. Import newly projected S16A clarinetist sculpture (preserving FM_PBR_S16A + UVs for POM!)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    fig_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig_obj
    fig_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim ONLY the old grey plinth (z < 0.0282), keeping 100% of boots & clarinetist figure!
    bm_f = bmesh.new()
    bm_f.from_mesh(fig_obj.data)
    bm_f.verts.ensure_lookup_table()
    to_del = [v for v in bm_f.verts if v.co.z < 0.0282]
    bmesh.ops.delete(bm_f, geom=to_del, context="VERTS")
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    bm_f.to_mesh(fig_obj.data)
    bm_f.free()
    fig_obj.name = "S16A_ClarinetistFigure"
    for p in fig_obj.data.polygons:
        p.use_smooth = True
    if fig_obj.data.materials:
        fig_obj.data.materials[0].name = "FM_PBR_S16A"

    # 2. Matte-black circular swivel turntable disk under the granite plinth (matching S16A/00.png!)
    m_foot = _make_bsdf_mat(
        "FM_S16A_SwivelFoot",
        base_color=(0.015, 0.015, 0.017, 1.0),
        metallic=0.0,
        roughness=0.55,
        auto_detail=False,
    )
    bm_foot = bmesh.new()
    bmesh.ops.create_cone(
        bm_foot, cap_ends=True, cap_tris=False, segments=48,
        radius1=0.028, radius2=0.029, depth=0.0052,
        matrix=Matrix.Translation((0.0, 0.0, 0.0026)),
    )
    bmesh.ops.recalc_face_normals(bm_foot, faces=bm_foot.faces)
    obj_foot = new_mesh_obj("S16A_SwivelFoot", bm_foot, mat=m_foot, smooth=True, box_uv_scale=20.0)

    # 3. Precision beveled polished jet-black Nero Assoluto granite square plinth (8.0 x 8.0 x 2.45 cm)
    m_granite = _make_granite_mat()
    pw_b, pd_b, ph_b = 0.080, 0.080, 0.0246
    z0_b = 0.0046
    bm_plinth = bmesh.new()
    bmesh.ops.create_cube(bm_plinth, size=1.0)
    for v in bm_plinth.verts:
        v.co.x *= pw_b
        v.co.y *= pd_b
        v.co.z = z0_b + (v.co.z + 0.5) * ph_b
    bmesh.ops.bevel(bm_plinth, geom=list(bm_plinth.edges), offset=0.0014, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_plinth, faces=bm_plinth.faces)
    obj_plinth = new_mesh_obj("S16A_GranitePlinth", bm_plinth, mat=m_granite, smooth=False, box_uv_scale=16.0)

    # 4. Crisp raised alpha-cutout 24K gold Frank Meisler relief signature centered on the front -Y face!
    m_sig = _make_signature_front_mat()
    bm_sig = bmesh.new()
    uv_s = bm_sig.loops.layers.uv.verify()
    sw, sh = 0.036, 0.0115
    sy = -pd_b * 0.5 - 0.00045
    sz0 = z0_b + (ph_b - sh) * 0.46
    sz1 = sz0 + sh
    sv = [
        bm_sig.verts.new((-sw * 0.5, sy, sz0)),
        bm_sig.verts.new((+sw * 0.5, sy, sz0)),
        bm_sig.verts.new((+sw * 0.5, sy, sz1)),
        bm_sig.verts.new((-sw * 0.5, sy, sz1)),
    ]
    fs = bm_sig.faces.new(sv)
    for lp, uv in zip(fs.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_s].uv = uv
    obj_sig = new_mesh_obj("S16A_FrontSignature", bm_sig, mat=m_sig, smooth=False, box_uv_scale=None)

    # Unify single UVMap across all 4 parts before join_objects()!
    for part in (fig_obj, obj_foot, obj_plinth, obj_sig):
        while len(part.data.uv_layers) > 1:
            part.data.uv_layers.remove(part.data.uv_layers[0])
        if part.data.uv_layers:
            part.data.uv_layers[0].name = "UVMap"

    join_objects([fig_obj, obj_foot, obj_plinth, obj_sig], name="Sculpture_S16A")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="S16A",
        ref_photo_path=REF_00,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=10.0,
        alt_az_deg=-36.0,
        alt_elev_deg=18.0,
        samples=32,
        res=480,
    )
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 16.0, "width": 8.0, "length": 8.5},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[S16A] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
