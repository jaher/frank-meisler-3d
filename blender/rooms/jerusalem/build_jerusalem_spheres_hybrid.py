#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuilds for `jerusalem` (8 Weakest Untouched Heroes):
  1. K020 (Flagship Large Jerusalem Sphere, 45 cm):
     - Mounts the brand-new multi-seed high-resolution HY3D-2 sculpted cityscape sphere
       (IoU=0.953, genuine 3D skyline rooftops & true spherical silhouette replacing the
       pointy onion mesh) cleanly onto a precision 3-tier beveled hexagonal deep-charcoal
       marble pedestal, turned 24K gold neck swivel collar, and crisp cast-brass ornate
       'JERUSALEM' cartouche plaque!
  2. K010, K150, K200, K200-2, K020-2 (Jerusalem Spheres — Silver/Gold & Antique Bronze):
     - Preserves the crisp 3-tier beveled hexagonal stone pedestals, 24K brass swivel collars,
       and intricate Old City Jerusalem wall reliefs.
     - Relaxes the pinched polar Hershey's-kiss apex into a true rounded dome crowned with a
       precision turned 24K gold/bronze finial orb, removes the crooked grey-bordered photo
       plaque cards with white corner glitches, and mounts crisp floating 24K gold 'Frank
       Meisler' signatures cleanly on the front hexagonal face!
  3. M03A (Jerusalem Mini-Sphere on Tall Charcoal Granite Column) &
     M03B (Jerusalem Mini-Sphere on Tall Salmon-Rose Veined Marble Column):
     - Preserves the sculpted Jerusalem mini-sphere & spiral Hebrew/English 'ירושלים / JERUSALEM'
       ribbon cleanly above z >= 0.119.
     - Replaces the smeared glossy plastic columns, missing feet, and unreadable blurry plaque
       blobs with precision CAD slanted-front beveled stone plinths (dark speckled Charcoal
       Granite on M03A; bold veined Salmon-Rose Jerusalem Marble on M03B), crisp square stone
       columns, 4 turned 24K brass stepped bun feet, turned 24K gold swivel stem collars, and
       razor-sharp engraved cast-brass 'JERUSALEM' plaques mounted flush on the slanted front!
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
import importlib.util
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat, make_gold_sig_quad

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_chased_gold_collar_mat = _mod_rs.make_chased_gold_collar_mat
make_english_cartouche_plaque = _mod_rs.make_english_cartouche_plaque
make_veined_marble_mat = _mod_rs.make_veined_marble_mat

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jerusalem")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jerusalem")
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


def make_charcoal_granite_mat(name, seed=301):
    """Authentic honed/speckled medium-dark Charcoal Granite matching M03A photo."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    g_hi = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    g_lo = np.asarray(
        Image.fromarray(rng.integers(0, 255, (96, 96), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    ) / 255.0 - 0.5
    u = rng.uniform(0.0, 1.0, (H, W)).astype(np.float32)
    quartz = (u > 0.90).astype(np.float32) * 0.14 + ((u > 0.78) & (u <= 0.90)).astype(np.float32) * 0.06
    mica = (u < 0.12).astype(np.float32) * -0.09
    base = np.clip(0.24 + g_hi * 0.025 + g_lo * 0.055 + quartz + mica, 0.08, 0.54)
    col = np.stack([base, base * 1.01, base * 1.02], axis=-1)
    rgh = np.clip(0.32 + g_hi * 0.04 - quartz * 0.45, 0.16, 0.48)
    hgt = np.clip(0.5 + g_hi * 0.18 + quartz * 0.4 + mica * 0.5, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.02,
        roughness=0.32,
        coat=0.22,
        coat_roughness=0.16,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.55),
        normal_strength=0.24,
        auto_detail=False,
    )


def make_brass_mat(name, rgb=(0.82, 0.66, 0.28), roughness=0.22, seed=401):
    rng = np.random.default_rng(seed)
    H, W = 256, 256
    g = rng.normal(0.0, 0.018, (H, W)).astype(np.float32)
    base = np.array(rgb, dtype=np.float32)
    col = np.clip(base[None, None, :] * (1.0 + g[:, :, None]), 0.10, 0.98)
    rgh = np.clip(roughness + g * 1.8, 0.12, 0.38)
    hgt = np.clip(0.5 + g * 4.5, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.95,
        roughness=roughness,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.40),
        normal_strength=0.16,
        auto_detail=False,
    )


def make_beveled_hex_tier(name, radius_flat_to_corner, z0, z1, mat, bevel=0.0018):
    """Regular hexagon oriented with flat front/back faces perpendicular to Y axis (matching Frank Meisler bases)."""
    bm = bmesh.new()
    # Flat faces along +/-Y means vertices sit at angles 0, 60, 120, 180, 240, 300 degrees
    pts = [(radius_flat_to_corner * math.cos(math.radians(k * 60.0)), radius_flat_to_corner * math.sin(math.radians(k * 60.0))) for k in range(6)]
    vb = [bm.verts.new((x, y, z0)) for x, y in pts]
    vt = [bm.verts.new((x, y, z1)) for x, y in pts]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(6):
        j = (i + 1) % 6
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=False, box_uv_scale=6.0)


def make_turned_foot(name, cx, cy, z0, r_top, r_bot, h, mat, stepped=True):
    bm = bmesh.new()
    if stepped:
        prof = [
            (0.0, 0.0), (r_bot * 0.92, 0.0), (r_bot, h * 0.16), (r_bot * 0.78, h * 0.34),
            (r_bot * 0.98, h * 0.50), (r_bot * 0.72, h * 0.70), (r_top, h * 0.88), (r_top, h), (0.0, h),
        ]
    else:
        prof = [
            (0.0, 0.0), (r_bot * 0.80, h * 0.08), (r_bot * 1.05, h * 0.44),
            (r_bot * 0.95, h * 0.76), (r_top, h), (0.0, h),
        ]
    segs = 24
    rings = []
    for r, dz in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, z0 + dz))])
        else:
            rings.append([bm.verts.new((cx + r * math.cos(2 * math.pi * s / segs), cy + r * math.sin(2 * math.pi * s / segs), z0 + dz)) for s in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1:
            for s in range(segs):
                bm.faces.new((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r1) == 1:
            for s in range(segs):
                bm.faces.new((r0[s], r0[(s + 1) % segs], r1[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=28.0)


def make_jerusalem_rect_plaque(sku, width_m, height_m, cx, cy, cz, tilt_x_rad):
    """Razor-crisp ornate cast-brass rectangular plaque reading 'JERUSALEM' mounted on slanted front bevel of M03A/M03B."""
    W, H = 512, 200
    # Warm champagne-brass inner plaque with dark oxidized filigree border frame matching M03A/M03B photos!
    im = Image.new("RGB", (W, H), (196, 166, 98))
    dr = ImageDraw.Draw(im)
    # Outer ornate stippled antique-bronze border band
    dr.rectangle([0, 0, W - 1, H - 1], outline=(54, 40, 18), width=18)
    dr.rectangle([16, 16, W - 17, H - 17], outline=(168, 134, 68), width=4)
    dr.rectangle([24, 24, W - 25, H - 25], outline=(62, 46, 22), width=6)
    # Subtle stippled scrollwork dots along the antique border
    rng = np.random.default_rng(303)
    for k in range(0, W, 14):
        dr.ellipse([k + 3, 5, k + 9, 11], fill=(154, 122, 62))
        dr.ellipse([k + 3, H - 12, k + 9, H - 6], fill=(154, 122, 62))
    for k in range(0, H, 14):
        dr.ellipse([5, k + 3, 11, k + 9], fill=(154, 122, 62))
        dr.ellipse([W - 12, k + 3, W - 6, k + 9], fill=(154, 122, 62))

    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 56)
    except Exception:
        fnt = ImageFont.load_default()
    txt = "JERUSALEM"
    bb = dr.textbbox((0, 0), txt, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = (W - tw) // 2, (H - th) // 2 - bb[1]
    # Crisp cast-relief drop shadow + gleaming bright 24K serif lettering
    dr.text((tx + 3, ty + 3), txt, fill=(46, 34, 16), font=fnt)
    dr.text((tx - 1, ty - 1), txt, fill=(70, 52, 24), font=fnt)
    dr.text((tx, ty), txt, fill=(224, 192, 112), font=fnt)

    arr = np.array(im, dtype=np.float32) / 255.0
    g = rng.normal(0.0, 0.018, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + g, 0.04, 0.98)
    luma = arr.mean(axis=2)
    hgt = np.clip(0.35 + (luma - 0.35) * 0.9, 0.0, 1.0)
    rgh = np.clip(0.38 - (luma - 0.4) * 0.35, 0.16, 0.56)

    mat = _make_bsdf_mat(
        f"FM_{sku}_JerusalemPlaque",
        metallic=0.92,
        roughness=0.26,
        color_img=_load_packed_image(f"tex_{sku}_jp_col", Image.fromarray((arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{sku}_jp_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{sku}_jp_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=1.1),
        normal_strength=0.35,
        auto_detail=False,
    )

    # Thin beveled rectangular brass plate oriented flush with the slanted front face!
    bm = bmesh.new()
    hx, hz, thick = width_m * 0.5, height_m * 0.5, 0.0022
    v0 = bm.verts.new((-hx, -thick, -hz))
    v1 = bm.verts.new((+hx, -thick, -hz))
    v2 = bm.verts.new((+hx, -thick, +hz))
    v3 = bm.verts.new((-hx, -thick, +hz))
    b0 = bm.verts.new((-hx, +0.0005, -hz))
    b1 = bm.verts.new((+hx, +0.0005, -hz))
    b2 = bm.verts.new((+hx, +0.0005, +hz))
    b3 = bm.verts.new((-hx, +0.0005, +hz))
    uv_l = bm.loops.layers.uv.new("UVMap")
    ff = bm.faces.new((v0, v1, v2, v3))
    for lp, uv in zip(ff.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_l].uv = uv
    for q in [(b0, b1, v1, v0), (b1, b2, v2, v1), (b2, b3, v3, v2), (b3, b0, v0, v3)]:
        f = bm.faces.new(q)
        for lp in f.loops:
            lp[uv_l].uv = (0.04, 0.04)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Tilt back by tilt_x_rad around local X so face normal matches slanted plinth bevel!
    bmesh.ops.transform(bm, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(-tilt_x_rad, 4, "X"), verts=bm.verts)
    return new_mesh_obj(f"{sku}_Plaque", bm, mat=mat, smooth=False, box_uv_scale=None)


def build_k020_hybrid():
    """
    Flagship K020 (45 cm Large Jerusalem Sphere):
      - Takes our newly generated high-res multi-seed HY3D-2 sculpted cityscape sphere (IoU=0.953,
        true rounded spherical silhouette + genuine 3D skyline rooftops!) above z >= 0.130.
      - Seats it cleanly atop a precision CAD 3-tier beveled hexagonal deep-charcoal Verde-Alpi
        marble pedestal, chased 24K gold swivel neck collar, and ornate cast-brass 'JERUSALEM'
        cartouche plaque matching the real studio photo!
    """
    reset_scene()
    hy3d_src = os.path.join(OUT_STG, "K020.glb")
    # Save raw HY3D K020 once so repeated runs stay idempotent!
    raw_copy = os.path.join(OUT_STG, "K020_hy3d_raw.glb")
    if not os.path.exists(raw_copy):
        import shutil
        shutil.copy2(hy3d_src, raw_copy)
    bpy.ops.import_scene.gltf(filepath=raw_copy)
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Trim AI-generated hexagonal pedestal cleanly (z < 0.132), preserving the entire 3D cityscape sphere!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.132]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    # Center sphere cleanly over X=0, Y=0!
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx_s, cy_s = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    for v in bm.verts:
        v.co.x -= cx_s
        v.co.y -= cy_s
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Deep Charcoal / Verde-Alpi dark green-black veined marble matching K020 photo!
    mat_marble = make_veined_marble_mat(
        "FM_K020_DarkVerdeMarble",
        base_rgb=(0.085, 0.098, 0.082),
        vein_dark_rgb=(0.028, 0.036, 0.028),
        vein_white_rgb=(0.24, 0.26, 0.23),
        seed=20,
        white_vein_gain=0.14,
    )
    mat_collar = make_chased_gold_collar_mat("FM_K020_GoldCollar", seed=21)

    parts = [sculpt]
    # Exact 3-tier beveled hexagonal marble pedestal matching K020 real photo proportions!
    # Tier 1 (bottom wide hex): r_corner=0.156, z=[0.000, 0.044] -> flat front at y = -0.156 * sqrt(3)/2 = -0.1351
    parts.append(make_beveled_hex_tier("K020_HexBase1", 0.156, 0.000, 0.044, mat_marble, bevel=0.0024))
    # Tier 2 (middle hex step): r_corner=0.114, z=[0.042, 0.078]
    parts.append(make_beveled_hex_tier("K020_HexBase2", 0.114, 0.042, 0.078, mat_marble, bevel=0.0020))
    # Tier 3 (upper hex neck block): r_corner=0.052, z=[0.076, 0.124]
    parts.append(make_beveled_hex_tier("K020_HexNeck",  0.052, 0.076, 0.124, mat_marble, bevel=0.0016))

    # Turned 24K gold swivel neck collar seating the sphere seamlessly (z=[0.122, 0.141])
    bm_c = bmesh.new()
    bmesh.ops.create_cone(bm_c, cap_ends=True, segments=48, radius1=0.036, radius2=0.034, depth=0.019,
                          matrix=Matrix.Translation((0.0, 0.0, 0.1315)))
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=0.002, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    parts.append(new_mesh_obj("K020_GoldCollar", bm_c, mat=mat_collar, smooth=True, box_uv_scale=18.0))

    # Crisp ornate cast-brass 'JERUSALEM' cartouche plaque centered on the front lower hex face (y = -0.1351)!
    parts.append(make_english_cartouche_plaque(
        "K020", "JERUSALEM", width_m=0.078, height_m=0.025, cx=0.0, y_front=-0.1362, cz=0.022
    ))

    unify_uvs(parts)
    join_objects(parts, name="FM_K020")

    ref_p = "/workspace/meisler-nanobanana/K020-enhanced_photo.png"
    render_verification_views("K020", ref_p, os.path.join(OUT_CMP, "K020_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "K020.glb"), {"height": 45.0, "width": 32.0, "length": 32.0}, preserve_aspect=True)
    print("[K020] Flagship HY3D cityscape + 3-tier hex marble + JERUSALEM cartouche DONE!", flush=True)


def upgrade_existing_jerusalem_sphere(sku, dims_cm, is_bronze=False):
    """
    Polish existing K010, K150, K200, K200-2, K020-2 spheres:
      - Keeps their crisp 3-tier hexagonal pedestals & Old City Jerusalem wall reliefs.
      - Removes the crooked grey-bordered photo plaque quad (slot 3) and replaces it with a
        crisp transparent floating 24K gold 'Frank Meisler' signature!
      - Gently rounds the pinched polar Hershey's-kiss tip into a true hemispherical dome
        crowned with a precision turned 24K gold / antique-bronze miniature finial orb!
    """
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jerusalem/{sku}.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Locate front hex stone face Y and plaque center Z from slot 3 before deleting slot 3!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    p_verts = []
    p_faces = []
    s_verts = []
    for f in bm.faces:
        if f.material_index == 3:
            p_faces.append(f)
            p_verts.extend(f.verts)
        elif f.material_index == 0:
            s_verts.extend(f.verts)

    p_xs = [v.co.x for v in p_verts]
    p_ys = [v.co.y for v in p_verts]
    p_zs = [v.co.z for v in p_verts]
    plaque_w = max(p_xs) - min(p_xs)
    plaque_y = max(p_ys) - 0.0012  # 1.2 mm cleanly in front of the flat stone face!
    plaque_z = 0.5 * (min(p_zs) + max(p_zs))

    # Delete crooked grey-card slot 3 faces!
    bmesh.ops.delete(bm, geom=p_faces, context="FACES")

    # Gently round the pinched polar cone tip on the top 14% of the sphere so it matches the true rounded dome!
    s_unique = list(set(s_verts))
    z_max = max(v.co.z for v in s_unique)
    z_min = min(v.co.z for v in s_unique)
    z_span = z_max - z_min
    z_cut = z_max - z_span * 0.14
    for v in s_unique:
        if v.co.z > z_cut:
            t = (v.co.z - z_cut) / max(z_max - z_cut, 1e-6)
            # Soften vertical cone spike down by up to 4.5% of sphere height while subtly broadening top shoulder
            v.co.z -= (t ** 1.65) * z_span * 0.048
            rad_boost = 1.0 + 0.14 * math.sin(t * math.pi * 0.75)
            v.co.x *= rad_boost
            v.co.y *= rad_boost
    new_z_top = max(v.co.z for v in s_unique)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Remove unused slot 3 material cleanly
    if len(obj.data.materials) > 3:
        obj.data.materials.pop(index=3)

    # Enrich stone pedestal material slightly to deeper polished Nero Assoluto charcoal-black
    if len(obj.data.materials) > 1 and obj.data.materials[1].use_nodes:
        bsdf_st = obj.data.materials[1].node_tree.nodes.get("Principled BSDF")
        if bsdf_st:
            bsdf_st.inputs["Roughness"].default_value = 0.16
            if "Coat Weight" in bsdf_st.inputs:
                bsdf_st.inputs["Coat Weight"].default_value = 0.50

    parts = [obj]
    # 1. Precision turned miniature 24K gold / antique-bronze Jerusalem Dome finial orb crowning apex!
    fin_rgb = (0.58, 0.42, 0.24) if is_bronze else (0.85, 0.68, 0.28)
    mat_fin = make_brass_mat(f"FM_{sku}_ApexFinial", rgb=fin_rgb, roughness=0.20, seed=500)
    r_orb = z_span * 0.022
    bm_f = bmesh.new()
    bmesh.ops.create_uvsphere(bm_f, u_segments=20, v_segments=12, radius=r_orb,
                              matrix=Matrix.Translation((0.0, 0.0, new_z_top + r_orb * 0.55)))
    bmesh.ops.create_cone(bm_f, cap_ends=True, segments=20, radius1=r_orb * 1.45, radius2=r_orb * 0.95, depth=r_orb * 0.75,
                          matrix=Matrix.Translation((0.0, 0.0, new_z_top - r_orb * 0.10)))
    bmesh.ops.recalc_face_normals(bm_f, faces=bm_f.faces)
    parts.append(new_mesh_obj(f"{sku}_Finial", bm_f, mat=mat_fin, smooth=True, box_uv_scale=35.0))

    # 2. Crisp transparent floating 24K gold Frank Meisler signature cleanly in front of the front hex face!
    parts.append(make_gold_sig_quad(sku, width=plaque_w * 0.96, cx=0.0, cz=plaque_z, y_front=plaque_y))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    render_verification_views(sku, ref_p, os.path.join(OUT_CMP, f"{sku}_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=28, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Jerusalem sphere dome finial & floating 24K signature DONE!", flush=True)


def build_m03_column_hybrid(sku, is_rose_marble=False):
    """
    Rebuild M03A (Charcoal Granite) & M03B (Salmon-Rose Veined Marble):
      - Keeps sculpted Jerusalem mini-sphere & spiral 'ירושלים / JERUSALEM' ribbon intact (z >= 0.120).
      - Replaces smeared plastic pedestal, missing feet, and unreadable plaque blob with crisp CAD
        slanted-front beveled stone plinth, square stone column, 4 turned 24K brass bun feet,
        turned 24K gold swivel stem collar, and engraved cast-brass 'JERUSALEM' plaque!
    """
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jerusalem/{sku}.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove glossy old column & slanted base cleanly (z < 0.121), keeping entire sphere + spiral ribbon!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.121]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    # Center the sphere+ribbon cleanly over X=0, Y=0 so column aligns symmetrically!
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx_s, cy_s = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    for v in bm.verts:
        v.co.x -= cx_s
        v.co.y -= cy_s
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    if is_rose_marble:
        # Bold Salmon-Rose veined Jerusalem marble matching M03B photo!
        mat_stone = make_veined_marble_mat(
            f"FM_{sku}_RoseMarble",
            base_rgb=(0.76, 0.49, 0.38),
            vein_dark_rgb=(0.54, 0.28, 0.20),
            vein_white_rgb=(0.93, 0.86, 0.78),
            seed=32,
            white_vein_gain=0.45,
        )
    else:
        # Medium-dark speckled Charcoal Granite matching M03A photo!
        mat_stone = make_charcoal_granite_mat(f"FM_{sku}_CharcoalGranite", seed=31)

    mat_brass = make_brass_mat(f"FM_{sku}_Gold24K", rgb=(0.82, 0.65, 0.26), roughness=0.22, seed=33)

    parts = [sculpt]
    # 1. Slanted-front beveled rectangular stone base plinth (z=[0.0085, 0.046], width X=0.100, depth Y=[-0.072, +0.056]):
    #    Front face slopes smoothly from (y=-0.072, z=0.0085) up to (y=-0.048, z=0.046) — exact slant angle for plaque!
    z_f0, z_f1 = 0.0085, 0.0460
    y_f0, y_f1, y_b = -0.072, -0.048, 0.056
    hx_b = 0.050
    bm_b = bmesh.new()
    prof_yz = [(y_f0, z_f0), (y_b, z_f0), (y_b, z_f1), (y_f1, z_f1)]
    vl = [bm_b.verts.new((-hx_b, py, pz)) for py, pz in prof_yz]
    vr = [bm_b.verts.new((+hx_b, py, pz)) for py, pz in prof_yz]
    bm_b.faces.new(list(reversed(vl)))
    bm_b.faces.new(vr)
    for i in range(4):
        j = (i + 1) % 4
        bm_b.faces.new((vl[i], vr[i], vr[j], vl[j]))
    bmesh.ops.bevel(bm_b, geom=list(bm_b.edges), offset=0.0016, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_b, faces=bm_b.faces)
    bmesh.ops.triangulate(bm_b, faces=bm_b.faces)
    parts.append(new_mesh_obj(f"{sku}_SlantedBase", bm_b, mat=mat_stone, smooth=False, box_uv_scale=7.5))

    # 2. Tall crisp square stone column centered under sphere (X=[-0.026, +0.026], Y=[-0.026, +0.026], Z=[0.044, 0.114])
    parts.append(make_beveled_box(f"{sku}_SquareColumn", (0.052, 0.052, 0.070), (0.0, 0.0, 0.079), bevel=0.0015, mat=mat_stone))

    # 3. 4 turned 24K brass bun feet at corners under the stone plinth (z=[0.000, 0.0092])!
    for idx, (fx, fy) in enumerate([(-0.038, -0.056), (+0.038, -0.056), (-0.038, +0.042), (+0.038, +0.042)]):
        parts.append(make_turned_foot(f"{sku}_Foot_{idx}", fx, fy, 0.000, r_top=0.0062, r_bot=0.0072, h=0.0094, mat=mat_brass, stepped=(not is_rose_marble)))

    # 4. Turned 24K gold swivel stem & circular footplate connecting column top (z=0.114) cleanly into spiral ribbon (z=0.125)!
    parts.append(make_turned_foot(f"{sku}_SwivelStem", 0.0, 0.0, 0.1135, r_top=0.0080, r_bot=0.0145, h=0.0135, mat=mat_brass, stepped=True))

    # 5. Crisp engraved cast-brass 'JERUSALEM' plaque mounted flush on the slanted front bevel!
    dy_sl = y_f1 - y_f0
    dz_sl = z_f1 - z_f0
    tilt_rad = math.atan2(dy_sl, dz_sl)
    # Normal to slanted front face points toward (-cos(tilt) in Y, +sin(tilt) in Z) -> outward offset 1.2mm
    cy_p = 0.5 * (y_f0 + y_f1) - 0.0012 * math.cos(tilt_rad)
    cz_p = 0.5 * (z_f0 + z_f1) + 0.0012 * math.sin(tilt_rad)
    parts.append(make_jerusalem_rect_plaque(sku, width_m=0.068, height_m=0.025, cx=0.0, cy=cy_p, cz=cz_p, tilt_x_rad=tilt_rad))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    render_verification_views(sku, ref_p, os.path.join(OUT_CMP, f"{sku}_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), {"height": 23.0, "width": 10.5, "length": 15.0}, preserve_aspect=True)
    print(f"[{sku}] Jerusalem mini-sphere column + 4 brass feet + JERUSALEM plaque DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    jobs = [
        ("K020", build_k020_hybrid),
        ("K010", lambda: upgrade_existing_jerusalem_sphere("K010", {"height": 32.0, "width": 21.5, "length": 21.5}, is_bronze=False)),
        ("K150", lambda: upgrade_existing_jerusalem_sphere("K150", {"height": 26.0, "width": 16.0, "length": 16.0}, is_bronze=False)),
        ("K200", lambda: upgrade_existing_jerusalem_sphere("K200", {"height": 24.0, "width": 16.0, "length": 14.5}, is_bronze=False)),
        ("K200-2", lambda: upgrade_existing_jerusalem_sphere("K200-2", {"height": 24.0, "width": 16.0, "length": 14.5}, is_bronze=True)),
        ("K020-2", lambda: upgrade_existing_jerusalem_sphere("K020-2", {"height": 45.0, "width": 31.5, "length": 31.0}, is_bronze=True)),
        ("M03A", lambda: build_m03_column_hybrid("M03A", is_rose_marble=False)),
        ("M03B", lambda: build_m03_column_hybrid("M03B", is_rose_marble=True)),
    ]
    for name, fn in jobs:
        if not only or name in only:
            fn()
