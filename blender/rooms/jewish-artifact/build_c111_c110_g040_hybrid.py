#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuilds for Jewish-Artifact:
  1. C111 (Hamsa Hai on Black Plaque): Replaces metallic-grey backplate with crisp matte
     jet-black velvet/obsidian display plaque while preserving sculpted silver/gold/sapphire Hamsa.
  2. C110 (Hamsa Hai Pendant): Replaces broken dotted AI chain with continuous fine twisted
     sterling-silver rope V-chain & bail loop supporting the sculpted Hamsa pendant.
  3. G040 (Kiddush Cup on Black Granite Base): Replaces chrome-grey cube base with exact beveled
     jet-black polished granite pedestal, 4 lathe-turned 24K brass bun feet, alpha-cutout 24K
     gold Frank Meisler signature, and rich warm 24K gilded gold chalice interior lining.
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
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-artifact")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-artifact")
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


def make_black_granite_mat(name="FM_BlackGranite", rough=0.19, velvet=False):
    rng = np.random.default_rng(404)
    H, W = 512, 512
    f1 = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    f2 = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    if velvet:
        # Deep matte black velvet/suede display board matching C111/00.jpg
        v = np.clip(0.032 + f1 * 0.008, 0.015, 0.065)
        col = np.stack([v * 1.05, v * 0.96, v * 0.90], axis=-1)
        rgh = np.clip(0.86 + f1 * 0.04, 0.76, 0.95)
        c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
        r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
        h_im = Image.fromarray((np.clip(0.5 + f1 * 0.18, 0, 1) * 255).astype(np.uint8), "L")
        return _make_bsdf_mat(
            name, metallic=0.0, roughness=0.86, coat=0.0,
            color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
            rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
            normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=0.55),
            normal_strength=0.25, auto_detail=False,
        )
    # Polished jet-black Nero Assoluto granite with fine quartz mineral flecks
    speck = (f2 > 0.985).astype(np.float32) * 0.14 + (f2 > 0.92).astype(np.float32) * 0.04
    base = np.clip(0.042 + f1 * 0.010 + speck, 0.020, 0.24)
    col = np.stack([base, base * 1.01, base * 1.03], axis=-1)
    rgh = np.clip(rough + f1 * 0.025 - speck * 0.12, 0.10, 0.30)
    c_im = Image.fromarray((col * 255).astype(np.uint8), "RGB")
    r_im = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    h_im = Image.fromarray((np.clip(0.5 + f1 * 0.08 + speck * 0.4, 0, 1) * 255).astype(np.uint8), "L")
    return _make_bsdf_mat(
        name, metallic=0.02, roughness=rough, coat=0.42, coat_roughness=0.10,
        color_img=_load_packed_image(f"tex_{name}_col", c_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", r_im, "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", h_im, strength=0.45),
        normal_strength=0.18, auto_detail=False,
    )


def make_gold_sig_quad(name, width, center_xyz, y_front):
    """Alpha-cutout raised 24K gold Frank Meisler calligraphy (CLIP alpha, zero plaque seam)."""
    sig_src = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"
    if not os.path.exists(sig_src):
        sig_src = os.path.join(ORIG_SCRATCH, "refs/animals/P050/00.jpg")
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
    sig_im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    c_img = _load_packed_image(f"tex_{name}_sig_rgba", sig_im, "sRGB", use_jpeg=False)
    mat = bpy.data.materials.new(name=f"FM_{name}_GoldSig")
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
    cx, _, cz = center_xyz
    bm = bmesh.new()
    v0 = bm.verts.new((cx - width * 0.5, y_front, cz - h * 0.5))
    v1 = bm.verts.new((cx + width * 0.5, y_front, cz - h * 0.5))
    v2 = bm.verts.new((cx + width * 0.5, y_front, cz + h * 0.5))
    v3 = bm.verts.new((cx - width * 0.5, y_front, cz + h * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    uvl = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uvl].uv = uv
    return new_mesh_obj(f"{name}_SigQuad", bm, mat=mat, smooth=False, box_uv_scale=None)


def build_c111():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-artifact/C111.glb")
    hamsa = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = hamsa
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Keep sculpted protruding Hamsa (y < -0.0012 and |x| < 0.028, 0.012 < z < 0.098), remove shiny metallic back slab
    bm = bmesh.new()
    bm.from_mesh(hamsa.data)
    del_f = []
    for f in bm.faces:
        front = sum(1 for v in f.verts if v.co.y < -0.0011 and abs(v.co.x) < 0.0285 and 0.010 < v.co.z < 0.100)
        if front < 2:
            del_f.append(f)
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    # Anchor Hamsa back cleanly against front face of new velvet plaque (y = -0.0052) with subtle 1.3x relief depth
    for v in bm.verts:
        proj = max(0.0, -0.0011 - v.co.y)
        v.co.y = -0.0046 - proj * 1.35
    bm.to_mesh(hamsa.data)
    bm.free()
    hamsa.data.update()

    mat_velvet = make_black_granite_mat("FM_C111_BlackVelvetPlaque", velvet=True)
    plaque = make_beveled_box("C111_VelvetPlaque", (0.068, 0.010, 0.108), (0.0, 0.0, 0.054), bevel=0.0014, mat=mat_velvet)
    parts = [hamsa, plaque]
    unify_uvs(parts)
    join_objects(parts, name="FM_C111")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/jewish-artifact/C111/00.jpg")
    render_verification_views(
        "C111", ref_img, os.path.join(OUT_CMP, "C111_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=36.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "C111.glb"),
        {"height": 11.0, "width": 7.0, "length": 2.0},
        preserve_aspect=True,
    )
    print("C111 hybrid built!")


def build_twisted_rope_chain(p0, p1, radius=0.00055, turns=22, steps=160, segs=8):
    """Build a crisp 2-strand helical braided sterling silver rope chain between p0 and p1."""
    bm = bmesh.new()
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    t_dir = axis.normalized()
    up = Vector((0, 1, 0)) if abs(t_dir.y) < 0.9 else Vector((1, 0, 0))
    n1 = t_dir.cross(up).normalized()
    n2 = t_dir.cross(n1).normalized()

    strand_r = radius * 0.62
    helix_r = radius * 0.52
    for phase in (0.0, math.pi):
        rings = []
        for i in range(steps + 1):
            s = i / float(steps)
            # Subtle natural gravity sag along V-chain
            sag = Vector((0.0, 0.0, -0.0006 * math.sin(math.pi * s)))
            ang = phase + 2.0 * math.pi * turns * s
            center = v0.lerp(v1, s) + sag + (n1 * math.cos(ang) + n2 * math.sin(ang)) * helix_r
            ring = []
            for k in range(segs):
                th = 2.0 * math.pi * k / segs
                pt = center + (n1 * math.cos(th) + n2 * math.sin(th)) * strand_r
                ring.append(bm.verts.new(pt))
            rings.append(ring)
        for i in range(steps):
            for k in range(segs):
                kn = (k + 1) % segs
                bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    return bm


def build_c110():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-artifact/C110.glb")
    hamsa = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = hamsa
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove ONLY broken dotted AI chain wings (keep complete central golden dome up to z=0.0525!)
    bm = bmesh.new()
    bm.from_mesh(hamsa.data)
    del_v = [v for v in bm.verts if v.co.z > 0.0525 or (v.co.z > 0.0470 and abs(v.co.x) > 0.0068)]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(hamsa.data)
    bm.free()
    hamsa.data.update()

    mat_silver = _make_bsdf_mat(
        "FM_C110_SterlingRopeChain",
        base_color=srgb_to_lin((0.88, 0.89, 0.91)),
        metallic=0.96,
        roughness=0.18,
        auto_detail=True,
    )
    # Continuous braided sterling silver V-chain departing cleanly from behind the golden top dome
    bm_l = build_twisted_rope_chain((-0.0032, 0.0008, 0.0485), (-0.0245, 0.0008, 0.0665), radius=0.00072, turns=18, steps=120)
    bm_r = build_twisted_rope_chain(( 0.0032, 0.0008, 0.0485), ( 0.0245, 0.0008, 0.0665), radius=0.00072, turns=18, steps=120)
    ch_l = new_mesh_obj("C110_ChainL", bm_l, mat=mat_silver, smooth=True, box_uv_scale=25.0)
    ch_r = new_mesh_obj("C110_ChainR", bm_r, mat=mat_silver, smooth=True, box_uv_scale=25.0)
    # Subtle rear bail ring connecting chain behind gold top dome
    bm_b = bmesh.new()
    bmesh.ops.create_cone(bm_b, cap_ends=True, segments=20, radius1=0.0024, radius2=0.0024, depth=0.0014,
                          matrix=Matrix.Translation((0.0, 0.0012, 0.0462)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
    bail = new_mesh_obj("C110_Bail", bm_b, mat=mat_silver, smooth=True, box_uv_scale=25.0)

    parts = [hamsa, ch_l, ch_r, bail]
    unify_uvs(parts)
    join_objects(parts, name="FM_C110")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/jewish-artifact/C110/00.jpg")
    render_verification_views(
        "C110", ref_img, os.path.join(OUT_CMP, "C110_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=6.0, alt_az_deg=36.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "C110.glb"),
        {"height": 6.5, "width": 4.8, "length": 1.2},
        preserve_aspect=True,
    )
    print("C110 hybrid built!")


def build_g040():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-artifact/G040.glb")
    cup = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = cup
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove metallic-grey AI granite base (z < 0.0342), keeping full sculpted filigree Kiddush cup & lotus foot!
    bm = bmesh.new()
    bm.from_mesh(cup.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0340]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    # Seat cup foot flush on top of our new 2.5 cm granite block + 0.55 cm brass feet (top z = 0.0305)
    zmin = min(v.co.z for v in bm.verts)
    dz = 0.0298 - zmin
    for v in bm.verts:
        v.co.z += dz
    zmax = max(v.co.z for v in bm.verts)
    bm.to_mesh(cup.data)
    bm.free()
    cup.data.update()

    mat_granite = make_black_granite_mat("FM_G040_BlackGranite", rough=0.17, velvet=False)
    mat_brass = _make_bsdf_mat(
        "FM_G040_BrassFeet",
        base_color=srgb_to_lin((0.88, 0.72, 0.34)),
        metallic=0.96,
        roughness=0.18,
        auto_detail=True,
    )
    mat_gilded = _make_bsdf_mat(
        "FM_G040_GildedInterior",
        base_color=srgb_to_lin((0.86, 0.56, 0.14)),
        metallic=0.92,
        roughness=0.22,
        auto_detail=True,
    )

    parts = [cup]
    # Beveled jet-black polished granite square block (7.8 x 7.8 x 2.5 cm, hovering on 4 brass bun feet)
    parts.append(make_beveled_box("G040_GraniteBase", (0.078, 0.078, 0.025), (0.0, 0.0, 0.0055 + 0.0125), bevel=0.0014, mat=mat_granite))

    # 4 rounded lathe-turned 24K brass bun feet at the 4 corners (matching G040/00.png!)
    bm_f = bmesh.new()
    for sx in (-0.028, 0.028):
        for sy in (-0.028, 0.028):
            bmesh.ops.create_uvsphere(
                bm_f, u_segments=20, v_segments=12, radius=0.0068,
                matrix=Matrix.Translation((sx, sy, 0.0038)) @ Matrix.Diagonal((1.0, 1.0, 0.56, 1.0)),
            )
    parts.append(new_mesh_obj("G040_BrassFeet", bm_f, mat=mat_brass, smooth=True, box_uv_scale=15.0))

    # Alpha-cutout 24K gold Frank Meisler signature centered on front face (y = -0.039 - 0.0004)
    parts.append(make_gold_sig_quad("G040", width=0.028, center_xyz=(0.0, 0.0, 0.0175), y_front=-0.0394))

    # Rich warm 24K gilded gold concave interior bowl lining seated neatly inside top chalice rim
    bm_in = bmesh.new()
    segs = 36
    bowl_prof = [
        (0.0272, zmax - 0.0020), (0.0258, zmax - 0.0045),
        (0.0238, zmax - 0.0150), (0.0190, zmax - 0.0270),
        (0.0110, zmax - 0.0340), (0.0001, zmax - 0.0365),
    ]
    rings = []
    for r, z in bowl_prof:
        ring = [bm_in.verts.new((r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs), z)) for i in range(segs)]
        rings.append(ring)
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            # Normals facing INWARD/UPWARD into the chalice!
            bm_in.faces.new((rings[ri][i], rings[ri + 1][i], rings[ri + 1][ni], rings[ri][ni]))
    parts.append(new_mesh_obj("G040_GildedInterior", bm_in, mat=mat_gilded, smooth=True, box_uv_scale=12.0))

    unify_uvs(parts)
    join_objects(parts, name="FM_G040")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/jewish-artifact/G040/00.png")
    render_verification_views(
        "G040", ref_img, os.path.join(OUT_CMP, "G040_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=36.0, alt_elev_deg=20.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "G040.glb"),
        {"height": 16.0, "width": 8.0, "length": 8.0},
        preserve_aspect=True,
    )
    print("G040 hybrid built!")


if __name__ == "__main__":
    build_c111()
    build_c110()
    build_g040()
