#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuilds for Animals Granite-Plinth Heroes:
  - P710 (Silver/Gold Fly on Black Granite Cube): Keeps sculpted fly (z >= 0.0195), replaces
    muddy metallic cube with beveled jet-black Nero Assoluto granite cube + silver center pivot
    post + floating 24K gold Frank Meisler signature.
  - P720 (Gold Dove on Tall Granite Pedestal): Keeps radiant 24K gold dove (z >= 0.0390),
    replaces grey metallic cube with jet-black granite cube + floating 24K gold signature.
  - D300 (Dolphin on Tall Granite Column): Keeps sleek silver dolphin (z >= 0.0830), replaces
    warped metallic-grey column with tall beveled jet-black granite column + subtle brass mount
    + floating 24K gold signature.
  - P700 (Frog Box with Emerald Eyes & Gold Hinges): Keeps sculpted frog (z >= 0.0248), replaces
    chrome cube with jet-black granite box + turned 24K gold side hinges & clasp + gold signature.
  - P680 (Frog Prince with Emerald Eyes & Gold Crown): Keeps sculpted frog prince (z >= 0.0365),
    replaces metallic-grey block with jet-black granite plinth + floating 24K gold signature.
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
OUT_STG = os.path.join(PASS_SCRATCH, "staged/animals")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals")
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
    rng = np.random.default_rng(710)
    H, W = 512, 512
    f1 = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    f2 = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    speck = (f2 > 0.986).astype(np.float32) * 0.11 + (f2 > 0.93).astype(np.float32) * 0.025
    base = np.clip(0.020 + f1 * 0.006 + speck, 0.010, 0.16)
    col = np.stack([base, base * 1.01, base * 1.03], axis=-1)
    rgh = np.clip(0.15 + f1 * 0.022 - speck * 0.08, 0.09, 0.24)
    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(0.5 + f1 * 0.08 + speck * 0.4, 0, 1) * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name, metallic=0.02, roughness=0.17, coat=0.45, coat_roughness=0.09,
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


def build_granite_hero(sku, src_glb, z_cut, plinth_w, plinth_d, plinth_h, dims_cm, ref_rel,
                       elev_deg=12.0, pivot_r=0.0, pivot_h=0.0, add_box_hinges=False, lift_extra=0.0,
                       upper_step=None):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(fig.data)
    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Center base contact point over plinth top
    low_pts = [v.co for v in bm.verts if v.co.z < z_cut + 0.015]
    if not low_pts:
        low_pts = [v.co for v in bm.verts]
    cx_f = 0.5 * (min(p.x for p in low_pts) + max(p.x for p in low_pts))
    cy_f = 0.5 * (min(p.y for p in low_pts) + max(p.y for p in low_pts))
    zmin = min(v.co.z for v in bm.verts)
    top_z = plinth_h + (upper_step[2] if upper_step else 0.0)
    dz = (top_z + lift_extra - 0.0008) - zmin
    for v in bm.verts:
        v.co.x -= cx_f
        v.co.y -= cy_f
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_black_granite_mat(f"FM_{sku}_BlackGranite")
    plinth = make_beveled_box(
        f"{sku}_GranitePlinth", (plinth_w, plinth_d, plinth_h),
        (0.0, 0.0, plinth_h * 0.5), bevel=min(plinth_w, plinth_d) * 0.025, mat=mat_granite,
    )
    sig = make_gold_sig_quad(sku, width=plinth_w * 0.56, cx=0.0, cz=plinth_h * 0.48, y_front=-plinth_d * 0.5 - 0.00035)
    parts = [fig, plinth, sig]

    if upper_step:
        uw, ud, uh = upper_step
        parts.append(make_beveled_box(
            f"{sku}_UpperStep", (uw, ud, uh),
            (0.0, 0.0, plinth_h + uh * 0.5 - 0.0004), bevel=min(uw, ud) * 0.03, mat=mat_granite,
        ))
        mat_brass = _make_bsdf_mat(f"FM_{sku}_SwivelDisc", base_color=srgb_to_lin((0.88, 0.72, 0.30)), metallic=0.96, roughness=0.20, auto_detail=True)
        bm_d = bmesh.new()
        bmesh.ops.create_cone(
            bm_d, cap_ends=True, segments=28, radius1=uw * 0.28, radius2=uw * 0.25,
            depth=0.0018, matrix=Matrix.Translation((0.0, 0.0, plinth_h + uh + 0.0004)),
        )
        parts.append(new_mesh_obj(f"{sku}_SwivelDisc", bm_d, mat=mat_brass, smooth=True, box_uv_scale=25.0))

    if pivot_r > 0 and pivot_h > 0:
        mat_sil = _make_bsdf_mat(f"FM_{sku}_PivotPost", base_color=srgb_to_lin((0.82, 0.83, 0.85)), metallic=0.95, roughness=0.22, auto_detail=True)
        bm_p = bmesh.new()
        bmesh.ops.create_cone(
            bm_p, cap_ends=True, segments=24, radius1=pivot_r, radius2=pivot_r * 0.92,
            depth=pivot_h, matrix=Matrix.Translation((0.0, 0.0, plinth_h + pivot_h * 0.5 - 0.001)),
        )
        parts.append(new_mesh_obj(f"{sku}_PivotPost", bm_p, mat=mat_sil, smooth=True, box_uv_scale=20.0))

    if add_box_hinges:
        mat_gold = _make_bsdf_mat(f"FM_{sku}_GoldClasp", base_color=srgb_to_lin((0.88, 0.72, 0.30)), metallic=0.96, roughness=0.20, auto_detail=True)
        # Ornate side latch & hinges on P700 keepsake box
        parts.append(make_beveled_box(f"{sku}_RightClasp", (0.004, 0.009, 0.010), (plinth_w * 0.5 + 0.001, 0.0, plinth_h * 0.52), bevel=0.0008, mat=mat_gold))
        parts.append(make_beveled_box(f"{sku}_LeftHinge",  (0.004, 0.009, 0.010), (-plinth_w * 0.5 - 0.001, 0.0, plinth_h * 0.52), bevel=0.0008, mat=mat_gold))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_img = os.path.join(ORIG_SCRATCH, ref_rel)
    render_verification_views(
        sku, ref_img, os.path.join(OUT_CMP, f"{sku}_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=elev_deg, alt_az_deg=36.0, alt_elev_deg=elev_deg + 10.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"{sku} hybrid built!")


if __name__ == "__main__":
    # P710: Silver/Gold Fly hovering slightly on short pivot post above black granite cube
    build_granite_hero(
        "P710", "/workspace/models/animals/P710.glb", z_cut=0.0196,
        plinth_w=0.052, plinth_d=0.052, plinth_h=0.019,
        dims_cm={"height": 4.2, "width": 5.5, "length": 5.5},
        ref_rel="refs/animals/P710/01.jpg", elev_deg=18.0, pivot_r=0.0032, pivot_h=0.0085, lift_extra=0.0020,
    )
    # P720: 24K Gold Dove on authentic 2-tier stepped black granite pedestal + brass swivel disc
    build_granite_hero(
        "P720", "/workspace/models/animals/P720.glb", z_cut=0.0390,
        plinth_w=0.044, plinth_d=0.044, plinth_h=0.0155,
        dims_cm={"height": 8.0, "width": 5.5, "length": 5.0},
        ref_rel="refs/animals/P720/00.jpg", elev_deg=12.0,
        upper_step=(0.020, 0.020, 0.0205), lift_extra=0.0012,
    )
    # D300: Silver Leaping Dolphin on tall square black granite column
    build_granite_hero(
        "D300", "/workspace/models/animals/D300.glb", z_cut=0.0825,
        plinth_w=0.058, plinth_d=0.058, plinth_h=0.084,
        dims_cm={"height": 19.0, "width": 18.0, "length": 6.0},
        ref_rel="refs/animals/D300/00.jpg", elev_deg=8.0,
    )
    # P700: Frog Keepsake Box on jet-black granite cube (skip boxy clasp block; keep sleek granite box + gold sig)
    build_granite_hero(
        "P700", "/workspace/models/animals/P700.glb", z_cut=0.0245,
        plinth_w=0.048, plinth_d=0.048, plinth_h=0.025,
        dims_cm={"height": 4.8, "width": 5.0, "length": 5.0},
        ref_rel="refs/animals/P700/00.jpg", elev_deg=14.0, add_box_hinges=False,
    )
    # P680: Frog Prince on black granite pedestal (live P680 mesh has cleaner crown & connected webbed toes)
    build_granite_hero(
        "P680", "/workspace/models/animals/P680.glb", z_cut=0.0362,
        plinth_w=0.082, plinth_d=0.082, plinth_h=0.034,
        dims_cm={"height": 9.0, "width": 8.5, "length": 8.5},
        ref_rel="refs/animals/P680/00.jpg", elev_deg=14.0,
    )
