#!/usr/bin/env python3
"""
Hybrid Sculpt + Precision CAD Umbrella & Granite Plinth Builder for
Universal Sculptures `A220` (Cyclist Acrobat with Umbrella).

Preserves 100% of the sculpted sterling-silver/gold acrobat, stacked books, and
antique dark-bronze high-wheel bicycle (plus exact UVs & registered A220-height.webp POM!),
while replacing the lumpy/washed AI umbrella and grey base with museum-grade parts
matching refs/universal-sculptures/A220/00.png verbatim:
  - Precision 8-rib scalloped matte blackened-charcoal bronze umbrella canopy + pointed finial
  - Slender brushed sterling-silver umbrella shaft + gleaming curved 24K gold J-crook handle
  - Precision beveled polished jet-black Nero Assoluto granite rectangular plinth
    (25.8 x 14.8 x 2.95 cm) with crisp right-aligned 24K gold *Frank Meisler* front signature!

Usage:
  /blender/blender-5.2.2-linux-arm64/blender --background --python \
    /workspace/blender/rooms/universal-sculptures/build_a220_hybrid.py
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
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
SRC_GLB = os.path.join(PASS_SCRATCH, "staged/universal-sculptures/A220.glb")
REF_00 = os.path.join(ORIG_SCRATCH, "refs/universal-sculptures/A220/00.png")
SIG_SRC = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"

OUT_GLB = os.path.join(PASS_SCRATCH, "staged/universal-sculptures/A220.glb")
OUT_HEIGHT = os.path.join(PASS_SCRATCH, "staged/universal-sculptures/A220-height.webp")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/universal-sculptures/A220_hybrid_after.png")


def _normal_from_height(h_f32, gain=2.4):
    gx = (np.roll(h_f32, -1, axis=1) - np.roll(h_f32, 1, axis=1)) * 0.5 * gain
    gy = (np.roll(h_f32, -1, axis=0) - np.roll(h_f32, 1, axis=0)) * 0.5 * gain
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    rgb = np.stack([-gx * inv * 0.5 + 0.5, gy * inv * 0.5 + 0.5, inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), "RGB")


def _make_granite_mat():
    S = 512
    rng = np.random.default_rng(2201)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    vein = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * U + 3 * V) + 0.8 * np.sin(2 * math.pi * (5 * U - 4 * V)))
    speck = np.clip(rng.uniform(0.0, 1.0, (S, S)).astype(np.float32) ** 8.5, 0.0, 1.0)
    fine = 0.5 + 0.5 * np.sin(2 * math.pi * (31 * U + 19 * V)) * np.cos(2 * math.pi * (23 * U - 29 * V))

    lum = np.clip(0.015 + 0.010 * vein + 0.008 * fine + 0.060 * speck, 0.011, 0.11)
    alb = np.stack([lum * 0.94, lum * 0.97, lum * 1.04], axis=-1)
    rgh = np.clip(0.11 + 0.06 * (1.0 - vein) + 0.06 * speck, 0.09, 0.23)
    nrm = _normal_from_height((0.35 * vein + 0.40 * fine + 0.25 * speck).astype(np.float32), gain=0.45)

    c_img = _load_packed_image("tex_a220_gran_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_a220_gran_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_a220_gran_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_A220_BlackGranite",
        metallic=0.0,
        roughness=0.14,
        coat=0.25,
        coat_roughness=0.07,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.10,
        auto_detail=False,
    )


def _make_matte_black_umbrella_mat():
    """Rich textured matte blackened-charcoal bronze umbrella canopy matching A220/00.png."""
    S = 512
    rng = np.random.default_rng(2202)
    u = np.linspace(0.0, 1.0, S, endpoint=False)
    v = np.linspace(0.0, 1.0, S, endpoint=False)
    U, V = np.meshgrid(u, v)

    # Fine patinated cast-bronze micro-grain + subtle metallic rub on raised umbrella ribs (8 ribs around U)
    rib_edge = np.clip(np.cos(U * 8.0 * 2.0 * math.pi) ** 10.0, 0.0, 1.0)
    grain = 0.5 + 0.5 * np.sin(2 * math.pi * (24 * U + 18 * V)) * np.cos(2 * math.pi * (37 * U - 29 * V))
    speck = rng.uniform(0.0, 1.0, (S, S)).astype(np.float32)

    lum = np.clip(0.075 + 0.035 * grain + 0.025 * speck + 0.14 * rib_edge, 0.045, 0.30)
    alb = np.stack([lum * 0.98, lum * 0.99, lum * 1.02], axis=-1)
    rgh = np.clip(0.56 - 0.18 * rib_edge + 0.10 * (1.0 - grain), 0.32, 0.72)
    nrm = _normal_from_height((0.45 * grain + 0.35 * rib_edge + 0.20 * speck).astype(np.float32), gain=1.6)

    c_img = _load_packed_image("tex_a220_umb_col", Image.fromarray((alb * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True)
    r_img = _load_packed_image("tex_a220_umb_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
    n_img = _load_packed_image("tex_a220_umb_nrm", nrm, "Non-Color", use_jpeg=False)
    return _make_bsdf_mat(
        "FM_A220_BlackenedBronzeUmbrella",
        metallic=0.68,
        roughness=0.52,
        coat=0.06,
        coat_roughness=0.28,
        color_img=c_img,
        rough_img=r_img,
        normal_img=n_img,
        normal_strength=0.35,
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

    c_img = _load_packed_image("tex_a220_sig_rgba", rgba_im, "sRGB", use_jpeg=False)
    n_img = _load_packed_image("tex_a220_sig_nrm", nrm_im, "Non-Color", use_jpeg=False)

    mat = bpy.data.materials.new("FM_A220_GoldSignature")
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


def _add_tube(bm, pts, radius, n_sides=12, cap_start=True, cap_end=True):
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        ring = []
        for s in range(n_sides):
            ang = 2.0 * math.pi * s / n_sides
            ring.append(bm.verts.new(p + (u * math.cos(ang) + v * math.sin(ang)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])


def _build_umbrella_canopy(bm, uv_l, n_ribs=8, segs_per_panel=8, n_rings=14, radius=0.062, height=0.044, thick=0.0022):
    """Build crisp double-walled 8-panel scalloped umbrella canopy with sculpted rib ridges & finial!"""
    n_ang = n_ribs * segs_per_panel
    top_rings = []
    bot_rings = []
    for ir in range(n_rings + 1):
        s = ir / float(n_rings)  # 0 at apex -> 1 at scalloped rim
        tr = []
        br = []
        for ia in range(n_ang):
            u_c = ia / float(n_ang)
            ang = u_c * 2.0 * math.pi
            # Panel coordinate p in [0..1] between adjacent ribs (0 and 1 are rib lines!)
            p = (ia % segs_per_panel) / float(segs_per_panel)
            arch = math.sin(p * math.pi)  # 0 at ribs, 1 mid-panel

            # Scalloped radius & graceful dome drop matching A220/00.png!
            r_here = radius * s * (1.0 - 0.085 * arch * (s ** 1.6))
            # Parabolic dome curve with slight inward panel sag + dramatic arched scallops at bottom rim
            z_dome = height * (1.0 - (s ** 1.55))
            z_scallop = +0.0085 * arch * (s ** 2.4)  # rim arches UP gracefully between pointed rib tips!
            rib_ridge = 0.0014 * ((1.0 - arch) ** 4.0) * math.sin(s * math.pi)
            z_mid = z_dome + z_scallop + rib_ridge

            x = r_here * math.cos(ang)
            y = r_here * math.sin(ang)
            ht = thick * (0.55 if s > 0.92 else 0.50)
            tr.append((bm.verts.new((x, y, z_mid + ht)), (u_c, 1.0 - s)))
            br.append((bm.verts.new((x, y, z_mid - ht)), (u_c, 1.0 - s)))
        top_rings.append(tr)
        bot_rings.append(br)

    for ir in range(n_rings):
        for ia in range(n_ang):
            ian = (ia + 1) % n_ang
            t00, uv00 = top_rings[ir][ia]
            t01, uv01 = top_rings[ir][ian]
            t11, uv11 = top_rings[ir + 1][ian]
            t10, uv10 = top_rings[ir + 1][ia]
            ft = bm.faces.new((t00, t10, t11, t01))
            for lp, uv in zip(ft.loops, [uv00, uv10, uv11, uv01]):
                lp[uv_l].uv = uv

            b00, buv00 = bot_rings[ir][ia]
            b01, buv01 = bot_rings[ir][ian]
            b11, buv11 = bot_rings[ir + 1][ian]
            b10, buv10 = bot_rings[ir + 1][ia]
            fb = bm.faces.new((b00, b01, b11, b10))
            for lp, uv in zip(fb.loops, [buv00, buv01, buv11, buv10]):
                lp[uv_l].uv = uv

    # Stitch scalloped outer rim cleanly
    for ia in range(n_ang):
        ian = (ia + 1) % n_ang
        t0, uv0 = top_rings[-1][ia]
        t1, uv1 = top_rings[-1][ian]
        b1, _ = bot_rings[-1][ian]
        b0, _ = bot_rings[-1][ia]
        fr = bm.faces.new((t0, b0, b1, t1))
        for lp, uv in zip(fr.loops, [uv0, uv0, uv1, uv1]):
            lp[uv_l].uv = uv

    # Subtle top finial ferule at apex
    finial_pts = [Vector((0, 0, height - 0.002)), Vector((0, 0, height + 0.004)), Vector((0, 0, height + 0.0085))]
    _add_tube(bm, finial_pts, [0.0032, 0.0020, 0.0007], n_sides=10)


def main():
    reset_scene()
    mats = get_material_palette()

    # 1. Import newly projected A220 acrobat + bicycle sculpture (keeping exact UVs & POM heightmap!)
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    fig_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig_obj
    fig_obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim ONLY:
    # (a) old granite plinth below z = 0.0255
    # (b) old lumpy umbrella shaft & canopy strictly ABOVE his clenched fist (z > 0.367 and x < 0.105)
    bm_f = bmesh.new()
    bm_f.from_mesh(fig_obj.data)
    bm_f.verts.ensure_lookup_table()
    to_del = []
    for v in bm_f.verts:
        if v.co.z < 0.0255:
            to_del.append(v)
        elif v.co.z > 0.367 and v.co.x < 0.105:
            to_del.append(v)
    bmesh.ops.delete(bm_f, geom=to_del, context="VERTS")
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    bm_f.to_mesh(fig_obj.data)
    bm_f.free()
    fig_obj.name = "A220_AcrobatAndBicycle"
    for p in fig_obj.data.polygons:
        p.use_smooth = True
    if fig_obj.data.materials:
        fig_obj.data.materials[0].name = "FM_PBR_A220"

    # 2. Precision 8-rib scalloped matte blackened-charcoal bronze umbrella canopy!
    # Anchored straight above the acrobat's raised clenched fist at (+0.060, -0.0355, 0.354)
    m_umb = _make_matte_black_umbrella_mat()
    umb_origin = Vector((0.061, -0.040, 0.386))
    umb_rot = Euler((math.radians(8.0), math.radians(4.0), math.radians(12.0)), "XYZ").to_matrix().to_4x4()
    umb_xform = Matrix.Translation(umb_origin) @ umb_rot

    bm_u = bmesh.new()
    uv_u = bm_u.loops.layers.uv.verify()
    _build_umbrella_canopy(bm_u, uv_u, n_ribs=8, segs_per_panel=8, n_rings=14, radius=0.060, height=0.042, thick=0.0022)
    bmesh.ops.transform(bm_u, matrix=umb_xform, verts=bm_u.verts)
    bmesh.ops.recalc_face_normals(bm_u, faces=bm_u.faces)
    obj_umb = new_mesh_obj("A220_BlackUmbrellaCanopy", bm_u, mat=m_umb, smooth=True, box_uv_scale=None)

    # 2b. Slender brushed sterling-silver umbrella shaft emerging straight out of clenched fist -> canopy apex!
    hand_p = Vector((0.060, -0.0355, 0.354))
    apex_p = umb_xform @ Vector((0.0, 0.0, 0.040))
    bm_sh = bmesh.new()
    shaft_pts = [hand_p.lerp(apex_p, t) for t in np.linspace(0.0, 1.0, 8)]
    _add_tube(bm_sh, shaft_pts, 0.0021, n_sides=12)
    # Inner rib struts radiating cleanly under the canopy
    hub_p = umb_xform @ Vector((0.0, 0.0, 0.024))
    for k in range(8):
        ang = k * 2.0 * math.pi / 8.0
        tip_p = umb_xform @ Vector((0.052 * math.cos(ang), 0.052 * math.sin(ang), 0.002))
        _add_tube(bm_sh, [hub_p, tip_p], 0.0009, n_sides=6)
    bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
    obj_sh = new_mesh_obj("A220_UmbrellaShaft", bm_sh, mat=mats["silver"], smooth=True, box_uv_scale=40.0)

    # 2c. Gleaming curved 24K gold/brass J-crook umbrella handle below the gripping fist!
    bm_hk = bmesh.new()
    hk_pts = []
    r_hk = 0.0085
    c_hk = Vector((hand_p.x + r_hk, hand_p.y, hand_p.z - 0.015))
    hk_pts.append(Vector((hand_p.x, hand_p.y, hand_p.z - 0.003)))
    for i in range(15):
        th = math.pi + i * (math.pi * 1.08) / 14.0
        hk_pts.append(Vector((c_hk.x + r_hk * math.cos(th), c_hk.y, c_hk.z + r_hk * math.sin(th))))
    _add_tube(bm_hk, hk_pts, 0.0022, n_sides=12)
    bmesh.ops.recalc_face_normals(bm_hk, faces=bm_hk.faces)
    obj_hk = new_mesh_obj("A220_GoldCrookHandle", bm_hk, mat=mats["gold"], smooth=True, box_uv_scale=40.0)

    # 3. Precision beveled polished jet-black Nero Assoluto granite rectangular plinth!
    # Matches exact staged A220 bounds: x=[-0.1469..+0.1041], y=[-0.0777..+0.1120], z=[0..0.0258]
    m_granite = _make_granite_mat()
    pw_b, pd_b, ph_b = 0.252, 0.168, 0.0265
    cx_b, cy_b = -0.0214, 0.0110
    bm_plinth = bmesh.new()
    bmesh.ops.create_cube(bm_plinth, size=1.0)
    for v in bm_plinth.verts:
        v.co.x = cx_b + v.co.x * pw_b
        v.co.y = cy_b + v.co.y * pd_b
        v.co.z = (v.co.z + 0.5) * ph_b
    bmesh.ops.bevel(bm_plinth, geom=list(bm_plinth.edges), offset=0.0018, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_plinth, faces=bm_plinth.faces)
    obj_plinth = new_mesh_obj("A220_GranitePlinth", bm_plinth, mat=m_granite, smooth=False, box_uv_scale=10.0)

    # 4. Crisp right-aligned alpha-cutout 24K gold Frank Meisler relief signature on front -Y granite face!
    m_sig = _make_signature_front_mat()
    bm_sig = bmesh.new()
    uv_s = bm_sig.loops.layers.uv.verify()
    sw, sh = 0.042, 0.0135
    sx_c = cx_b + pw_b * 0.28  # right-front matching A220/00.png!
    sy = cy_b - pd_b * 0.5 - 0.0005
    sz0 = (ph_b - sh) * 0.45
    sz1 = sz0 + sh
    sv = [
        bm_sig.verts.new((sx_c - sw * 0.5, sy, sz0)),
        bm_sig.verts.new((sx_c + sw * 0.5, sy, sz0)),
        bm_sig.verts.new((sx_c + sw * 0.5, sy, sz1)),
        bm_sig.verts.new((sx_c - sw * 0.5, sy, sz1)),
    ]
    fs = bm_sig.faces.new(sv)
    for lp, uv in zip(fs.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uv_s].uv = uv
    obj_sig = new_mesh_obj("A220_FrontSignature", bm_sig, mat=m_sig, smooth=False, box_uv_scale=None)

    # Unify single UVMap across all parts before join_objects()!
    for part in (fig_obj, obj_umb, obj_sh, obj_hk, obj_plinth, obj_sig):
        while len(part.data.uv_layers) > 1:
            part.data.uv_layers.remove(part.data.uv_layers[0])
        if part.data.uv_layers:
            part.data.uv_layers[0].name = "UVMap"

    join_objects([fig_obj, obj_umb, obj_sh, obj_hk, obj_plinth, obj_sig], name="Sculpture_A220")
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    os.makedirs(os.path.dirname(OUT_CMP), exist_ok=True)
    render_verification_views(
        sku="A220",
        ref_photo_path=REF_00,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=8.0,
        alt_az_deg=36.0,
        alt_elev_deg=18.0,
        samples=32,
        res=480,
    )
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 42.0, "width": 31.0, "length": 15.0},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[A220] DONE -> {OUT_GLB} + {OUT_HEIGHT}", flush=True)


if __name__ == "__main__":
    main()
