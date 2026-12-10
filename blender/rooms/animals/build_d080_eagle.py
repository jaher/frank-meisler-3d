#!/usr/bin/env python3
"""
Hybrid Sculpt + Precision CAD Builder for Animals `D080` (Eagle on Gold Brass Sphere).

Fixes ALL three major Pass-1/original defects visible on D080:
  1. Removes the giant baked black-triangle studio reflection from the brass sphere and
     replaces it with a true mirror-polished 24K gold brass sphere + turned gold collar.
  2. Fixes the horizontally mirrored backwards signature from refs/00.jpg by un-mirroring
     the eagle back to its true right-side-up orientation (matching refs/09.jpg & 03.jpg)
     and building a razor-sharp 2-tier beveled polished Nero Assoluto black granite plinth
     with a crisp right-side-up alpha-cutout 24K gold *Frank Meisler* front signature.
  3. De-glares the washed grey-white specular patches on the bronze eagle's wings into
     rich burnished antique bronze with warm golden feather-tip patina (matching refs/04 & 08)
     while keeping 100% of the sculpted bronze eagle UVs and registered D080-height.webp POM!

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/animals/build_d080_eagle.py
"""

import math
import os
import shutil
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image

from blender.lib.materials import (
    get_material_palette,
    _load_packed_image,
    _make_bsdf_mat,
)
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
SRC_GLB = "/workspace/models/animals/D080.glb"
SRC_HEIGHT = "/workspace/models/animals/D080-height.webp"
REF_09 = os.path.join(ORIG_SCRATCH, "refs/animals/D080/09.jpg")
SIG_SRC = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/animals/D080.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/animals/D080-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals/D080_after.png")


def _normal_from_height(h_f32, gain=2.4):
    gx = (np.roll(h_f32, -1, axis=1) - np.roll(h_f32, 1, axis=1)) * 0.5 * gain
    gy = (np.roll(h_f32, -1, axis=0) - np.roll(h_f32, 1, axis=0)) * 0.5 * gain
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    rgb = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")


def _make_granite_mat():
    """Deep jet-black honed/polished Nero Assoluto granite matching refs/D080/09.jpg."""
    S = 512
    rng = np.random.default_rng(8001)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    vein = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * U + 3 * V) + 0.8 * np.sin(2 * math.pi * (5 * U - 4 * V)))
    speck = np.clip(rng.uniform(0.0, 1.0, (S, S)).astype(np.float32) ** 9.0, 0.0, 1.0)
    fine = 0.5 + 0.5 * np.sin(2 * math.pi * (31 * U + 19 * V)) * np.cos(2 * math.pi * (23 * U - 29 * V))

    lum = np.clip(0.013 + 0.009 * vein + 0.007 * fine + 0.055 * speck, 0.010, 0.10)
    alb = np.stack([lum * 0.94, lum * 0.97, lum * 1.04], axis=-1)
    rgh = np.clip(0.11 + 0.06 * (1.0 - vein) + 0.06 * speck, 0.09, 0.23)
    nrm = _normal_from_height((0.35 * vein + 0.40 * fine + 0.25 * speck).astype(np.float32), gain=0.45)

    c_img = _load_packed_image("tex_d080_gran_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_d080_gran_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_d080_gran_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_D080_BlackGranite",
        metallic=0.0,
        roughness=0.14,
        coat=0.22,
        coat_roughness=0.08,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.10,
        auto_detail=False,
    )


def _make_brass_sphere_mat():
    """Mirror-polished warm 24K gold brass sphere with ultra-fine spun lathe micro-grain (never flat!)."""
    S = 512
    rng = np.random.default_rng(8002)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    # Subtle hand-spun brass lathe polish lines + gentle golden patina warmth
    lathe = 0.5 + 0.5 * np.sin(2 * math.pi * 120.0 * V + 0.3 * np.sin(2 * math.pi * 6.0 * U))
    cloud = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * U + 2 * V)) * np.cos(2 * math.pi * (3 * U - 2 * V))
    micro = rng.uniform(0.0, 1.0, (S, S)).astype(np.float32)

    # Rich champagne-gold polished brass (matching refs/D080/05.jpg & 01.jpg!)
    r = np.clip(0.88 + 0.04 * cloud + 0.02 * lathe, 0.80, 0.96)
    g = np.clip(0.70 + 0.04 * cloud + 0.02 * lathe, 0.62, 0.80)
    b = np.clip(0.36 + 0.03 * cloud + 0.01 * lathe, 0.28, 0.46)
    alb = np.stack([r, g, b], axis=-1)
    rgh = np.clip(0.075 + 0.035 * (1.0 - lathe) + 0.02 * micro, 0.055, 0.14)
    nrm = _normal_from_height((0.6 * lathe + 0.4 * cloud).astype(np.float32), gain=0.22)

    c_img = _load_packed_image("tex_d080_brass_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_d080_brass_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_d080_brass_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_D080_PolishedBrassSphere",
        metallic=0.97,
        roughness=0.085,
        coat=0.25,
        coat_roughness=0.05,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.08,
        auto_detail=False,
    )


def _make_signature_front_mat():
    """Crisp alpha-cutout right-side-up 24K gold Frank Meisler relief signature on granite (zero border!)."""
    im = Image.open(SIG_SRC).convert("RGB")
    W, H = im.size
    arr = np.array(im, dtype=np.float32)
    ry0, ry1 = int(H * 0.72), int(H * 0.89)
    rx0, rx1 = int(W * 0.52), int(W * 0.80)
    sub = arr[ry0:ry1, rx0:rx1]
    gold = (sub[:, :, 0] > sub[:, :, 2] + 35) & (sub[:, :, 0] > 110)
    ys, xs = np.where(gold)
    if len(ys) > 80:
        pad_x = max(12, int((xs.max() - xs.min()) * 0.10))
        pad_y = max(8, int((ys.max() - ys.min()) * 0.18))
        cx0 = max(0, rx0 + int(xs.min()) - pad_x)
        cy0 = max(0, ry0 + int(ys.min()) - pad_y)
        cx1 = min(W, rx0 + int(xs.max()) + pad_x)
        cy1 = min(H, ry0 + int(ys.max()) + pad_y)
        crop = im.crop((cx0, cy0, cx1, cy1)).resize((512, 160), Image.LANCZOS)
    else:
        crop = Image.new("RGB", (512, 160), (22, 22, 24))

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

    c_img = _load_packed_image("tex_d080_sig_rgba", rgba_im, "sRGB", use_jpeg=False)
    n_img = _load_packed_image("tex_d080_sig_nrm", nrm_im, "Non-Color", use_jpeg=False)

    mat = bpy.data.materials.new("FM_D080_GoldSignature")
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


def _deglare_eagle_material(mat):
    """
    Calibrate FM_PBR_D080's packed albedo + roughness textures so washed grey-white
    studio glare on the eagle's wings becomes rich warm antique brushed bronze
    with golden-bronze feather highlights (matching refs/D080/04.jpg, 08.jpg, 09.jpg),
    leaving UVs 100% untouched so D080-height.webp POM stays pixel-registered!
    """
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return

    # Find linked base color image
    bc_inp = bsdf.inputs["Base Color"]
    img_node = None
    if bc_inp.is_linked:
        src = bc_inp.links[0].from_node
        if src.type == "TEX_IMAGE" and src.image:
            img_node = src
        elif src.type == "MIX" or src.type == "HUE_SAT":
            for inp in src.inputs:
                if inp.is_linked and inp.links[0].from_node.type == "TEX_IMAGE":
                    img_node = inp.links[0].from_node
                    break

    if img_node and img_node.image:
        im = img_node.image
        W, H = im.size
        px = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)
        rgb = px[:, :, :3].copy()

        # Detect washed neutral/cool white-grey glare on the bronze wing surfaces:
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        sat = np.max(rgb, axis=2) - np.min(rgb, axis=2)
        # Bright low-saturation glare (e.g. lum > 0.42 and sat < 0.22) OR cool pinkish-white blowout
        glare = np.clip((lum - 0.38) / 0.30, 0.0, 1.0) * np.clip((0.26 - sat) / 0.18, 0.0, 1.0)
        # Replace washed glare with rich warm burnished golden-bronze matching D080/04.jpg & 08.jpg
        bronze_hi = np.stack([
            np.clip(0.46 + 0.24 * np.clip(lum - 0.35, 0, 0.65), 0.35, 0.72),
            np.clip(0.30 + 0.18 * np.clip(lum - 0.35, 0, 0.65), 0.22, 0.52),
            np.clip(0.15 + 0.10 * np.clip(lum - 0.35, 0, 0.65), 0.10, 0.28),
        ], axis=-1)
        rgb_clean = rgb * (1.0 - glare[:, :, None] * 0.88) + bronze_hi * (glare[:, :, None] * 0.88)

        # Warm the overall bronze patina slightly so it reads as authentic Frank Meisler bronze (09.jpg)
        rgb_clean[:, :, 0] = np.clip(rgb_clean[:, :, 0] * 1.06 + 0.015, 0.0, 0.92)
        rgb_clean[:, :, 1] = np.clip(rgb_clean[:, :, 1] * 0.96 + 0.008, 0.0, 0.76)
        rgb_clean[:, :, 2] = np.clip(rgb_clean[:, :, 2] * 0.82, 0.0, 0.56)

        px[:, :, :3] = rgb_clean
        im.pixels.foreach_set(px.ravel())
        im.pack()

    # Calibrate BSDF for rich satin-burnished cast bronze
    if not bsdf.inputs["Metallic"].is_linked:
        bsdf.inputs["Metallic"].default_value = 0.88
    if not bsdf.inputs["Roughness"].is_linked:
        bsdf.inputs["Roughness"].default_value = 0.30
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.18
        bsdf.inputs["Coat Roughness"].default_value = 0.14


def _revolve(bm, prof_rz, cx, cy, z0, segs=48):
    rings = []
    for r, z in prof_rz:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + z))])
        else:
            rings.append([
                bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z0 + z))
                for s in range(segs)
            ])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == segs:
            for s in range(segs):
                bm.faces.new((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r0) == segs and len(r1) == 1:
            for s in range(segs):
                bm.faces.new((r0[s], r0[(s + 1) % segs], r1[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))


def main():
    reset_scene()
    mats = get_material_palette()

    # 1. Import existing D080 sculpted bronze eagle mesh (keeping exact UVs for D080-height.webp POM!)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    eagle_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = eagle_obj
    eagle_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Known exact center of the sphere/plinth in imported D080.glb:
    cx_old, cy_old = 0.052, 0.017
    cz_sphere = 0.1055
    r_sphere = 0.0492

    # Trim ONLY the old plinth + baked-reflection sphere (z < 0.1475), preserving 100% of eagle talons, legs, body & wings!
    # Also un-mirror X around cx_old so the eagle matches official right-side-up refs/D080/09.jpg & 03.jpg!
    bm_e = bmesh.new()
    bm_e.from_mesh(eagle_obj.data)
    bm_e.verts.ensure_lookup_table()
    to_del = []
    for v in bm_e.verts:
        dx = v.co.x - cx_old
        dy = v.co.y - cy_old
        dz = v.co.z - cz_sphere
        r_sph = math.sqrt(dx * dx + dy * dy + dz * dz)
        if v.co.z < 0.1465 or (v.co.z < 0.1530 and r_sph < r_sphere * 0.992):
            to_del.append(v)
    bmesh.ops.delete(bm_e, geom=to_del, context="VERTS")

    # Recenter sphere axis to (0, 0) AND un-mirror X (reflect X -> -X and flip face winding so normals stay outward!)
    for v in bm_e.verts:
        v.co.x = -(v.co.x - cx_old)
        v.co.y = (v.co.y - cy_old)
    bmesh.ops.reverse_faces(bm_e, faces=bm_e.faces)
    bmesh.ops.recalc_face_normals(bm_e, faces=bm_e.faces)
    bm_e.to_mesh(eagle_obj.data)
    bm_e.free()
    eagle_obj.name = "D080_SculptedBronzeEagle"
    for p in eagle_obj.data.polygons:
        p.use_smooth = True
    # Standardize UV layer name to "UVMap" so join_objects() preserves UVs across eagle, sphere & gold signature!
    if eagle_obj.data.uv_layers:
        eagle_obj.data.uv_layers[0].name = "UVMap"

    # De-glare the eagle bronze albedo & calibrate metallic/roughness (keeping FM_PBR_D080 name & UVs!)
    if eagle_obj.data.materials:
        mat_e = eagle_obj.data.materials[0]
        mat_e.name = "FM_PBR_D080"
        _deglare_eagle_material(mat_e)

    # 2. Mirror-polished 24K gold brass sphere (ZERO baked black triangle reflection!)
    m_brass = _make_brass_sphere_mat()
    bm_sph = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm_sph, u_segments=64, v_segments=36, radius=r_sphere,
        matrix=Matrix.Translation((0.0, 0.0, cz_sphere)),
    )
    bmesh.ops.recalc_face_normals(bm_sph, faces=bm_sph.faces)
    obj_sph = new_mesh_obj("D080_PolishedBrassSphere", bm_sph, mat=m_brass, smooth=True, box_uv_scale=None)
    # Assign clean spherical UVs so spun lathe micro-grain wraps smoothly around the brass sphere!
    me_s = obj_sph.data
    uv_l = me_s.uv_layers.new(name="UVMap")
    for poly in me_s.polygons:
        for li in poly.loop_indices:
            co = me_s.vertices[me_s.loops[li].vertex_index].co - Vector((0.0, 0.0, cz_sphere))
            u_c = math.atan2(co.y, co.x) / (2.0 * math.pi) + 0.5
            v_c = max(0.0, min(1.0, (co.z / r_sphere) * 0.5 + 0.5))
            uv_l.data[li].uv = (u_c, v_c)

    # 3. Lathe-turned 24K gold circular collar ring seating the sphere on the upper granite tier
    z_tier2_top = 0.0565
    bm_col = bmesh.new()
    col_prof = [
        (0.0, 0.0), (0.0255, 0.0), (0.0265, 0.0018), (0.0245, 0.0042),
        (0.0215, 0.0058), (0.0170, 0.0068), (0.0, 0.0068),
    ]
    _revolve(bm_col, col_prof, 0.0, 0.0, z_tier2_top - 0.0005, segs=48)
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces)
    obj_col = new_mesh_obj("D080_GoldCollar", bm_col, mat=mats["gold"], smooth=True, box_uv_scale=30.0)

    # 4. Precision 2-tier beveled polished jet-black Nero Assoluto granite plinth (matching refs/D080/09.jpg!)
    m_granite = _make_granite_mat()
    bm_plinth = bmesh.new()
    # Lower tier: 11.4 x 10.6 x 3.15 cm
    t1_w, t1_d, t1_h = 0.114, 0.106, 0.0315
    ret1 = bmesh.ops.create_cube(bm_plinth, size=1.0)
    v1 = ret1["verts"]
    for v in v1:
        v.co.x *= t1_w
        v.co.y *= t1_d
        v.co.z = (v.co.z + 0.5) * t1_h
    e1 = list({e for v in v1 for e in v.link_edges})
    bmesh.ops.bevel(bm_plinth, geom=e1, offset=0.0016, segments=2, affect="EDGES", clamp_overlap=True)

    # Upper stepped tier: 8.8 x 8.2 x 2.55 cm
    t2_w, t2_d, t2_h = 0.088, 0.082, 0.0255
    ret2 = bmesh.ops.create_cube(bm_plinth, size=1.0)
    v2 = ret2["verts"]
    for v in v2:
        v.co.x *= t2_w
        v.co.y *= t2_d
        v.co.z = t1_h - 0.0005 + (v.co.z + 0.5) * t2_h
    e2 = list({e for v in v2 for e in v.link_edges})
    bmesh.ops.bevel(bm_plinth, geom=e2, offset=0.0014, segments=2, affect="EDGES", clamp_overlap=True)

    bmesh.ops.recalc_face_normals(bm_plinth, faces=bm_plinth.faces)
    obj_plinth = new_mesh_obj("D080_GranitePlinth", bm_plinth, mat=m_granite, smooth=False, box_uv_scale=14.0)

    # 5. Crisp RIGHT-SIDE-UP alpha-cutout 24K gold Frank Meisler relief signature on upper granite tier front face!
    m_sig = _make_signature_front_mat()
    bm_sig = bmesh.new()
    uv_s = bm_sig.loops.layers.uv.verify()
    pw, ph = 0.038, 0.0125
    py = -t2_d * 0.5 - 0.0005
    pz0 = t1_h + (t2_h - ph) * 0.46
    pz1 = pz0 + ph
    sv = [
        bm_sig.verts.new((-pw * 0.5, py, pz0)),
        bm_sig.verts.new((+pw * 0.5, py, pz0)),
        bm_sig.verts.new((+pw * 0.5, py, pz1)),
        bm_sig.verts.new((-pw * 0.5, py, pz1)),
    ]
    fs = bm_sig.faces.new(sv)
    for lp, uv in zip(fs.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_s].uv = uv
    obj_sig = new_mesh_obj("D080_FrontSignature", bm_sig, mat=m_sig, smooth=False, box_uv_scale=None)

    # Standardize single UV layer named "UVMap" on every part before join_objects()!
    for part in (eagle_obj, obj_sph, obj_col, obj_plinth, obj_sig):
        while len(part.data.uv_layers) > 1:
            part.data.uv_layers.remove(part.data.uv_layers[0])
        if part.data.uv_layers:
            part.data.uv_layers[0].name = "UVMap"

    # Join & export!
    join_objects([eagle_obj, obj_sph, obj_col, obj_plinth, obj_sig], name="Sculpture_D080")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="D080",
        ref_photo_path=REF_09,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=10.0,
        alt_az_deg=36.0,
        alt_elev_deg=20.0,
        samples=32,
        res=480,
    )
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 30.0, "width": 30.0, "length": 31.0},
        preserve_aspect=True,
        is_wall=False,
    )
    shutil.copy2(SRC_HEIGHT, OUT_HEIGHT)
    print(f"[D080] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
