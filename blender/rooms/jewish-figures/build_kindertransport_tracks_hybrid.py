#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuilds for `jewish-figures` (3 Weakest Untouched Heroes):
  1. A100 (Kindertransport — Trains to Life – Trains to Death):
     - Preserves all 6 sculpted pewter/bronze Kindertransport children & suitcases (z >= 0.0615).
     - Replaces melted glossy grey-white stepped block + squiggly tracks with a razor-crisp CAD
       2-tier honed matte-cream limestone monument plinth, dark-patinated cast-bronze I-profile
       railway rail & 6 beveled dark-bronze sleepers across the lower step, and floating 24K gold
       Frank Meisler signature on the front-left stone face.
  2. A095 (Kindertransport — The Departure, Gdańsk):
     - Preserves all sculpted bronze children & luggage on both sides of the bridge gap.
     - Replaces mirror-glossy grey slab + bright white-grey melted tracks with a crisp CAD honed
       salt-and-pepper speckled grey granite notched bridge plinth, dark-patinated twin parallel
       cast-bronze I-profile railway rails + 5 beveled dark-bronze cross-sleepers on the right
       terrace, and an engraved cast-brass English memorial plaque on the right end face.
  3. P045 (King David with Harp, Helmet, Sword & Scroll):
     - Preserves sculpted silver & 24K gold King David, crown, harp, helmet, sword, and scroll
       cleanly above z >= 0.0252.
     - Replaces warped/chipped mirror-metallic black base with a razor-sharp CAD beveled jet-black
       Nero Assoluto granite plinth + floating 24K gold Frank Meisler front signature.
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image, ImageDraw, ImageFont

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, make_beveled_box, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat, make_gold_sig_quad

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-figures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-figures")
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


def make_honed_limestone_mat(name, base_rgb=(0.82, 0.80, 0.76), roughness=0.58, seed=101):
    """Authentic matte honed cream Jerusalem limestone with micro-mineral pore grain (never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g_hi = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    g_lo = np.asarray(
        Image.fromarray(rng.integers(0, 255, (48, 48), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    speck = (rng.uniform(0, 1, (H, W)) > 0.96).astype(np.float32) * -0.045
    base = np.array(base_rgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g_hi[:, :, None] * 0.014 + g_lo[:, :, None] * 0.040 + speck[:, :, None]), 0.15, 0.96)
    rgh = np.clip(roughness + g_hi * 0.04 + g_lo * 0.06, 0.42, 0.76)
    hgt = np.clip(0.5 + g_hi * 0.14 + g_lo * 0.12 + speck * 1.6, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.0,
        roughness=roughness,
        coat=0.02,
        coat_roughness=0.45,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.55),
        normal_strength=0.22,
        auto_detail=False,
    )


def make_speckled_granite_mat(name, seed=202):
    """Honed salt-and-pepper speckled light-grey granite matching A095 Gdańsk memorial plinth!"""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g_hi = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    g_mid = np.asarray(
        Image.fromarray(rng.integers(0, 255, (128, 128), dtype=np.uint8)).resize((W, H), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) / 255.0 - 0.5
    u = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    dark_mica = (u > 0.92).astype(np.float32) * -0.26 + ((u > 0.85) & (u <= 0.92)).astype(np.float32) * -0.12
    quartz = (u < 0.07).astype(np.float32) * 0.10
    base = np.array([0.62, 0.64, 0.63], dtype=np.float32)
    val = 1.0 + g_hi * 0.025 + g_mid * 0.06 + dark_mica + quartz
    col = np.clip(base[None, None, :] * val[:, :, None], 0.14, 0.86)
    rgh = np.clip(0.50 + g_hi * 0.04 - quartz * 0.35 + (-dark_mica) * 0.18, 0.30, 0.70)
    hgt = np.clip(0.5 + g_hi * 0.16 + dark_mica * 0.8 + quartz * 0.6, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.0,
        roughness=0.50,
        coat=0.04,
        coat_roughness=0.35,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.65),
        normal_strength=0.25,
        auto_detail=False,
    )


def make_bronze_rail_mat(name, base_rgb, metallic=0.90, roughness=0.32, seed=303):
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g = rng.normal(0.0, 0.025, (H, W)).astype(np.float32)
    streak = np.repeat(rng.normal(0.0, 0.02, (H, 1)).astype(np.float32), W, axis=1)
    base = np.array(base_rgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None] + streak[:, :, None]), 0.04, 0.92)
    rgh = np.clip(roughness + g * 2.0 + streak * 1.5, 0.14, 0.56)
    hgt = np.clip(0.5 + g * 5.0 + streak * 3.5, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=metallic,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.55),
        normal_strength=0.22,
        auto_detail=False,
    )


def make_a095_brass_side_plaque(x_face, cy, cz, width_y, height_z):
    """Engraved rectangular cast-brass English memorial plaque mounted on A095 right granite face."""
    W, H = 512, 224
    im = Image.new("RGB", (W, H), (176, 146, 86))
    dr = ImageDraw.Draw(im)
    # Recessed dark-bronze border frame
    dr.rectangle([10, 10, W - 11, H - 11], outline=(56, 42, 22), width=6)
    dr.rectangle([20, 20, W - 21, H - 21], outline=(108, 84, 44), width=2)
    try:
        f_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 34)
        f_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 24)
    except Exception:
        f_lg = ImageFont.load_default()
        f_sm = f_lg
    lines = [
        ("KINDERTRANSPORT", f_lg, 46),
        ("THE DEPARTURE · GDANSK", f_sm, 102),
        ("FRANK MEISLER", f_sm, 150),
    ]
    for txt, fnt, yy in lines:
        bb = dr.textbbox((0, 0), txt, font=fnt)
        tw = bb[2] - bb[0]
        dr.text(((W - tw) // 2, yy), txt, fill=(44, 32, 16), font=fnt)

    # Subtle brushed brass grain
    rng = np.random.default_rng(95)
    arr = np.array(im, dtype=np.float32) / 255.0
    g = rng.normal(0.0, 0.018, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + g, 0.05, 0.96)
    hgt = np.clip(0.5 + (arr.mean(axis=2) - 0.5) * 0.7, 0.0, 1.0)
    rgh = np.clip(0.28 + (0.6 - arr.mean(axis=2)) * 0.30, 0.16, 0.52)

    mat = _make_bsdf_mat(
        "FM_A095_SideMemorialPlaque",
        metallic=0.90,
        roughness=0.30,
        color_img=_load_packed_image("tex_A095_plaque_col", Image.fromarray((arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_A095_plaque_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_A095_plaque_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.8),
        normal_strength=0.28,
        auto_detail=False,
    )
    # Thin brass plaque box facing +X on the right end of the granite block
    bm = bmesh.new()
    hy, hz = width_y * 0.5, height_z * 0.5
    x0, x1 = x_face - 0.0004, x_face + 0.0018
    # Build outward-facing quad (+X normal) with clean UVs
    v0 = bm.verts.new((x1, cy - hy, cz - hz))
    v1 = bm.verts.new((x1, cy + hy, cz - hz))
    v2 = bm.verts.new((x1, cy + hy, cz + hz))
    v3 = bm.verts.new((x1, cy - hy, cz + hz))
    b0 = bm.verts.new((x0, cy - hy, cz - hz))
    b1 = bm.verts.new((x0, cy + hy, cz - hz))
    b2 = bm.verts.new((x0, cy + hy, cz + hz))
    b3 = bm.verts.new((x0, cy - hy, cz + hz))
    uv_lay = bm.loops.layers.uv.new("UVMap")
    f_front = bm.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f_front.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_lay].uv = uv
    for quad in [(b0, b1, v1, v0), (b1, b2, v2, v1), (b2, b3, v3, v2), (b3, b0, v0, v3)]:
        f = bm.faces.new(quad)
        for loop in f.loops:
            loop[uv_lay].uv = (0.04, 0.04)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj("A095_SidePlaque", bm, mat=mat, smooth=False, box_uv_scale=None)


def build_a100():
    """Rebuild A100: Keep sculpted children & suitcases (z >= 0.0615), replace base & tracks with crisp CAD."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-figures/A100.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove melted glossy base & railway tracks cleanly (z < 0.0615), keeping ALL children & suitcases!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0615]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_stone = make_honed_limestone_mat("FM_A100_CreamStone", base_rgb=(0.81, 0.79, 0.75), roughness=0.58, seed=100)
    mat_rail = make_bronze_rail_mat("FM_A100_DarkPewterRail", (0.14, 0.14, 0.15), metallic=0.92, roughness=0.28, seed=101)
    mat_tie = make_bronze_rail_mat("FM_A100_OxidizedTie", (0.17, 0.17, 0.18), metallic=0.86, roughness=0.42, seed=102)
    mat_head = make_bronze_rail_mat("FM_A100_RailHead", (0.34, 0.34, 0.36), metallic=0.94, roughness=0.22, seed=103)

    parts = [sculpt]
    # 1. Lower cream matte-limestone full slab: X=[-0.132, +0.132], Y=[-0.120, +0.120], Z=[0.0, 0.026]
    parts.append(make_beveled_box(
        "A100_LowerStone", (0.266, 0.240, 0.026), (0.0, 0.0, 0.013), bevel=0.0018, mat=mat_stone
    ))
    # 2. Upper stepped limestone platform supporting the children: Y=[-0.049, +0.120], Z=[0.024, 0.063]
    parts.append(make_beveled_box(
        "A100_UpperStep", (0.266, 0.169, 0.039), (0.0, 0.0355, 0.0435), bevel=0.0018, mat=mat_stone
    ))

    # 3. Crisp dark-patinated cast-pewter/bronze railway sleepers (6 beveled cross-ties) on front step!
    z_step = 0.0260
    x0, x1 = -0.118, 0.118
    rail_len = x1 - x0
    y_track = -0.085
    for i in range(6):
        sx = x0 + 0.014 + i * ((rail_len - 0.028) / 5.0)
        parts.append(make_beveled_box(
            f"A100_Sleeper_{i}", (0.014, 0.058, 0.0052), (sx, y_track, z_step + 0.0026), bevel=0.0009, mat=mat_tie
        ))
        # Tiny rail tie-plates on each sleeper
        parts.append(make_beveled_box(
            f"A100_Clip_{i}", (0.016, 0.014, 0.0018), (sx, y_track + 0.014, z_step + 0.0058), bevel=0.0004, mat=mat_rail
        ))

    # 4. Crisp cast-pewter I-profile railway rail running cleanly along the front terrace (matching real photo!)
    ry = y_track + 0.014
    parts.append(make_beveled_box("A100_RailFoot", (rail_len, 0.0095, 0.0022), (0.0, ry, z_step + 0.0063), bevel=0.0005, mat=mat_rail))
    parts.append(make_beveled_box("A100_RailWeb",  (rail_len, 0.0038, 0.0072), (0.0, ry, z_step + 0.0108), bevel=0.0004, mat=mat_rail))
    parts.append(make_beveled_box("A100_RailHead", (rail_len, 0.0072, 0.0038), (0.0, ry, z_step + 0.0158), bevel=0.0008, mat=mat_head))

    # 5. Crisp floating 24K gold Frank Meisler signature on front-left vertical stone face!
    parts.append(make_gold_sig_quad("A100", width=0.036, cx=-0.095, cz=0.013, y_front=-0.1206))

    unify_uvs(parts)
    join_objects(parts, name="FM_A100")

    render_verification_views(
        "A100", os.path.join(NB3_DIR, "A100-enhanced_photo.png"),
        os.path.join(OUT_CMP, "A100_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=12.0, alt_az_deg=35.0, alt_elev_deg=22.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "A100.glb"),
        {"height": 24.0, "width": 26.0, "length": 24.0},
        preserve_aspect=True,
    )
    print("[A100] Kindertransport stepped limestone & I-rail hybrid DONE!", flush=True)


def build_a095():
    """Rebuild A095: Keep sculpted children & suitcases, replace glossy slab & white tracks with speckled granite + bronze rails."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-figures/A095.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove glossy old granite plinth + melted white-grey railway rails on right side,
    # carefully preserving ALL left children/suitcases (x <= 0.0, z >= 0.047) and right children (x > 0.0, z >= 0.065)!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = []
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        if x <= -0.012 and z < 0.0475:
            del_v.append(v)
        elif -0.012 < x <= 0.016 and z < 0.0640:
            del_v.append(v)
        elif x > 0.016 and z < 0.0678:
            del_v.append(v)
        elif x > 0.088 and z < 0.086:
            # Melted white-grey railway rails/sleepers protruding right of the right children's feet
            del_v.append(v)
        elif x > 0.045 and y < -0.018 and z < 0.083:
            # Front edge of melted railway sleeper / old slab rim in front of right girl
            del_v.append(v)
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_speckled_granite_mat("FM_A095_SpeckledGranite", seed=95)
    mat_rail = make_bronze_rail_mat("FM_A095_DarkBronzeRail", (0.20, 0.14, 0.09), metallic=0.90, roughness=0.30, seed=96)
    mat_tie = make_bronze_rail_mat("FM_A095_BronzeSleeper", (0.16, 0.11, 0.07), metallic=0.84, roughness=0.40, seed=97)
    mat_head = make_bronze_rail_mat("FM_A095_BronzeHead", (0.44, 0.30, 0.17), metallic=0.92, roughness=0.24, seed=98)

    parts = [sculpt]
    y_min, y_max = -0.056, 0.074
    y_c = 0.5 * (y_min + y_max)

    # 1. SINGLE monolithic CAD honed speckled grey granite notched bridge plinth (ZERO coplanar overlap/Z-fighting!):
    bm_g = bmesh.new()
    prof = [
        (-0.167, 0.000),
        (0.160, 0.000),
        (0.160, 0.066),
        (0.016, 0.066),
        (-0.008, 0.018),
        (-0.024, 0.018),
        (-0.024, 0.049),
        (-0.167, 0.049),
    ]
    v_front = [bm_g.verts.new((px, y_min, pz)) for px, pz in prof]
    v_back = [bm_g.verts.new((px, y_max, pz)) for px, pz in prof]
    bm_g.faces.new(v_front)
    bm_g.faces.new(list(reversed(v_back)))
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm_g.faces.new((v_front[i], v_back[i], v_back[j], v_front[j]))
    bmesh.ops.bevel(bm_g, geom=list(bm_g.edges), offset=0.0014, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
    bmesh.ops.triangulate(bm_g, faces=bm_g.faces)
    parts.append(new_mesh_obj("A095_GraniteMonolith", bm_g, mat=mat_granite, smooth=False, box_uv_scale=6.0))

    # 2. Razor-sharp dark-patinated cast-bronze twin parallel railway rails + 5 beveled cross-sleepers on right terrace!
    z_r = 0.0660
    rx0, rx1 = 0.056, 0.170
    rlen = rx1 - rx0
    rxc = 0.5 * (rx0 + rx1)
    ry_c = -0.006
    for i in range(5):
        sx = rx0 + 0.012 + i * ((rlen - 0.024) / 4.0)
        parts.append(make_beveled_box(
            f"A095_Sleeper_{i}", (0.0085, 0.072, 0.0038), (sx, ry_c, z_r + 0.0019), bevel=0.0007, mat=mat_tie
        ))
    for ri, ry in enumerate((ry_c - 0.022, ry_c + 0.022)):
        parts.append(make_beveled_box(f"A095_RailFoot_{ri}", (rlen, 0.0060, 0.0016), (rxc, ry, z_r + 0.0044), bevel=0.0004, mat=mat_rail))
        parts.append(make_beveled_box(f"A095_RailWeb_{ri}",  (rlen, 0.0024, 0.0044), (rxc, ry, z_r + 0.0070), bevel=0.0003, mat=mat_rail))
        parts.append(make_beveled_box(f"A095_RailHead_{ri}", (rlen, 0.0046, 0.0024), (rxc, ry, z_r + 0.0102), bevel=0.0006, mat=mat_head))

    # 3. Crisp engraved cast-brass English memorial plaque on right end granite face!
    parts.append(make_a095_brass_side_plaque(x_face=0.160, cy=y_c, cz=0.032, width_y=0.088, height_z=0.036))

    unify_uvs(parts)
    join_objects(parts, name="FM_A095")

    render_verification_views(
        "A095", os.path.join(NB3_DIR, "A095-enhanced_photo.png"),
        os.path.join(OUT_CMP, "A095_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=12.0, alt_az_deg=35.0, alt_elev_deg=22.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "A095.glb"),
        {"height": 22.0, "width": 34.0, "length": 15.0},
        preserve_aspect=True,
    )
    print("[A095] Kindertransport speckled granite, bronze rails & brass plaque hybrid DONE!", flush=True)


def build_p045():
    """Rebuild P045 (King David): Keep sculpted figure/helmet/scroll (z >= 0.0252), replace warped plinth with Nero Assoluto."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-figures/P045.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove warped chipped base (z < 0.0252) while preserving King David, crown, harp, helmet, sword & scroll!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0252]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_P045_NeroAssoluto")
    parts = [sculpt]
    # Crisp beveled jet-black Nero Assoluto rectangular granite plinth matching real P045 photo!
    parts.append(make_beveled_box(
        "P045_GranitePlinth", (0.128, 0.122, 0.0260), (0.0, 0.001, 0.0130), bevel=0.0016, mat=mat_granite
    ))
    # Crisp floating 24K gold Frank Meisler signature cleanly in front of granite front face (y = -0.0600)!
    parts.append(make_gold_sig_quad("P045", width=0.036, cx=0.022, cz=0.0130, y_front=-0.0612))

    unify_uvs(parts)
    join_objects(parts, name="FM_P045")

    render_verification_views(
        "P045", os.path.join(NB3_DIR, "P045-enhanced_photo.png"),
        os.path.join(OUT_CMP, "P045_pass4_after.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=35.0, alt_elev_deg=19.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "P045.glb"),
        {"height": 13.0, "width": 12.5, "length": 12.0},
        preserve_aspect=True,
    )
    print("[P045] King David Nero Assoluto granite plinth hybrid DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in [("A100", build_a100), ("A095", build_a095), ("P045", build_p045)]:
        if not only or sku in only:
            fn()
