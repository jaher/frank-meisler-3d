#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuilds for Klezmers `S09A` (Flutist) & `S13A` (Guitarist):
  - Preserves each sculpted silver/bronze musician (FM_PBR_S09A / FM_PBR_S13A + UVs for POM).
  - Replaces the washed-out metallic-grey AI cube bases with crisp beveled jet-black Nero
    Assoluto granite plinths, dark bronze circular swivel plates, and raised alpha-cutout
    24K gold Frank Meisler calligraphy (matching S16A museum standard).
"""
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Matrix
from PIL import Image

from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/klezmers")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/klezmers")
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


def make_black_granite_mat(name):
    rng = np.random.default_rng(913)
    H, W = 512, 512
    f1 = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    f2 = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    speck = (f2 > 0.985).astype(np.float32) * 0.14 + (f2 > 0.92).astype(np.float32) * 0.04
    base = np.clip(0.042 + f1 * 0.010 + speck, 0.020, 0.24)
    col = np.stack([base, base * 1.01, base * 1.03], axis=-1)
    rgh = np.clip(0.18 + f1 * 0.025 - speck * 0.10, 0.10, 0.28)
    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(0.5 + f1 * 0.08 + speck * 0.4, 0, 1) * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name, metallic=0.02, roughness=0.18, coat=0.42, coat_roughness=0.10,
        color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=0.45),
        normal_strength=0.18, auto_detail=False,
    )


def make_gold_sig_quad(sku, width, cx, cz, y_front):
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
    crop = im.crop((max(0, rx0 + int(xs.min()) - pad_x), max(0, ry0 + int(ys.min()) - pad_y),
                    min(W, rx0 + int(xs.max()) + pad_x), min(H, ry0 + int(ys.max()) + pad_y))).resize((512, 160), Image.LANCZOS)
    c_arr = np.array(crop, dtype=np.float32) / 255.0
    gold_score = np.maximum(c_arr[:, :, 0] - c_arr[:, :, 2], (c_arr[:, :, 0] + c_arr[:, :, 1]) * 0.5 - 0.35)
    alpha = np.clip((gold_score - 0.12) / 0.16, 0.0, 1.0)
    gold_rgb = np.stack([
        np.clip(c_arr[:, :, 0] * 1.12 + 0.12, 0.65, 0.98),
        np.clip(c_arr[:, :, 1] * 1.05 + 0.08, 0.48, 0.82),
        np.clip(c_arr[:, :, 2] * 0.85 + 0.02, 0.16, 0.42),
    ], axis=-1)
    rgba = np.concatenate([gold_rgb, alpha[:, :, None]], axis=-1)
    sig_im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    c_img = _load_packed_image(f"tex_{sku}_sig_rgba", sig_im, "sRGB", use_jpeg=False)
    mat = bpy.data.materials.new(name=f"FM_{sku}_GoldSig")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = c_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.20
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
    uvl = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uvl].uv = uv
    return new_mesh_obj(f"{sku}_SigQuad", bm, mat=mat, smooth=False, box_uv_scale=None)


def build_musician(sku, z_cut, plinth_w, plinth_d, plinth_h, dims_cm, ref_rel):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/klezmers/{sku}.glb")
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(fig.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Center feet horizontally over plinth top and seat cleanly into swivel plate
    foot_pts = [v.co for v in bm.verts if v.co.z < z_cut + 0.015]
    fx = float(np.mean([p.x for p in foot_pts])) if foot_pts else 0.0
    fy = float(np.mean([p.y for p in foot_pts])) if foot_pts else 0.0
    zmin = min(v.co.z for v in bm.verts)
    dz = (plinth_h + 0.0022) - zmin
    for v in bm.verts:
        v.co.x -= fx
        v.co.y -= fy
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_black_granite_mat(f"FM_{sku}_BlackGranite")
    mat_swivel = _make_bsdf_mat(
        f"FM_{sku}_DarkBronzeSwivel",
        base_color=srgb_to_lin((0.20, 0.17, 0.13)),
        metallic=0.88,
        roughness=0.28,
        auto_detail=True,
    )

    plinth = make_beveled_box(f"{sku}_GranitePlinth", (plinth_w, plinth_d, plinth_h), (0.0, 0.0, plinth_h * 0.5), bevel=0.0014, mat=mat_granite)
    bm_sw = bmesh.new()
    bmesh.ops.create_cone(
        bm_sw, cap_ends=True, segments=32,
        radius1=min(plinth_w, plinth_d) * 0.34, radius2=min(plinth_w, plinth_d) * 0.32,
        depth=0.0034, matrix=Matrix.Translation((0.0, 0.0, plinth_h + 0.0017)),
    )
    swivel = new_mesh_obj(f"{sku}_SwivelDisk", bm_sw, mat=mat_swivel, smooth=True, box_uv_scale=15.0)
    sig = make_gold_sig_quad(sku, width=plinth_w * 0.42, cx=0.0, cz=plinth_h * 0.48, y_front=-plinth_d * 0.5 - 0.0004)

    parts = [fig, plinth, swivel, sig]
    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_img = os.path.join(ORIG_SCRATCH, ref_rel)
    render_verification_views(
        sku, ref_img, os.path.join(OUT_CMP, f"{sku}_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=36.0, alt_elev_deg=18.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"{sku} hybrid built!")


if __name__ == "__main__":
    build_musician("S09A", z_cut=0.0285, plinth_w=0.066, plinth_d=0.058, plinth_h=0.025,
                   dims_cm={"height": 16.0, "width": 8.5, "length": 6.0}, ref_rel="refs/klezmers/S09A/00.png")
    build_musician("S13A", z_cut=0.0385, plinth_w=0.084, plinth_d=0.076, plinth_h=0.036,
                   dims_cm={"height": 23.0, "width": 13.0, "length": 8.0}, ref_rel="refs/klezmers/S13A/00.png")
