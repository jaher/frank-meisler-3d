#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Jewish Artifact Room (all 10 remaining single-material pieces):
  B260 (Noah's Ark & Waves), B340 (Wedding), B360 (Torah Shrine),
  E090 (Mini Ketuba), E120 (Jerusalem Ketuba), E140 (Sefer Bar Mitzvah),
  E150 (Sefer Torah), E160 (Shadai Ketuba), L130 (Noah's Ark Plaque), L180 (Simchat Torah Plaque).
  Brings the entire `jewish-artifact` room to 100% multi-material CAD museum quality while preserving
  every original `FM_PBR_<SKU>` relief & POM heightmap, with English cast-brass plaques on E090 & E140.
"""

import glob
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import make_nero_granite_mat, unify_uvs
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewish-artifact"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-artifact")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-artifact")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def make_english_brass_plaque(sku, line1, line2, cx, y_front, cz, width_m, height_m, seed=600):
    """Crisp beveled 2-line English cast-brass cartouche plaque (zero Cyrillic)."""
    W, H = 640, 200
    im = Image.new("RGB", (W, H), (44, 34, 16))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([5, 5, W - 6, H - 6], radius=22, fill=(196, 162, 78), outline=(88, 66, 26), width=5)
    dr.rounded_rectangle([16, 15, W - 17, H - 16], radius=14, fill=(42, 32, 15), outline=(234, 198, 108), width=4)
    for txt, base_sz, font_path, cy_t in [
        (line1, 50, "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 68),
        (line2, 34, "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", 138),
    ]:
        sz = base_sz
        fnt = ImageFont.truetype(font_path, sz)
        bb = dr.textbbox((0, 0), txt, font=fnt)
        while (bb[2] - bb[0]) > (W - 76) and sz > 18:
            sz -= 2
            fnt = ImageFont.truetype(font_path, sz)
            bb = dr.textbbox((0, 0), txt, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (W - tw) // 2 - bb[0]
        ty = cy_t - th // 2 - bb[1]
        dr.text((tx + 2, ty + 2), txt, fill=(20, 14, 6), font=fnt)
        dr.text((tx, ty), txt, fill=(242, 206, 110), font=fnt)

    arr = np.asarray(im, dtype=np.float32) / 255.0
    rng = np.random.default_rng(seed)
    arr = np.clip(arr + rng.normal(0.0, 0.012, arr.shape).astype(np.float32), 0.03, 0.99)
    luma = arr.mean(axis=2)
    hgt = np.clip(0.28 + (luma - 0.25) * 1.0, 0.0, 1.0)
    rgh = np.clip(0.45 - (luma - 0.30) * 0.34, 0.16, 0.56)

    mat = _make_bsdf_mat(
        f"FM_{sku}_BrassPlaque",
        metallic=0.92,
        roughness=0.26,
        color_img=_load_packed_image(f"tex_{sku}_plq_col", Image.fromarray((arr * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{sku}_plq_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{sku}_plq_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=1.1),
        normal_strength=0.35,
        auto_detail=False,
    )

    bm = bmesh.new()
    hx, hz, depth = width_m * 0.5, height_m * 0.5, 0.0014
    vf = [bm.verts.new((cx - hx, y_front - depth, cz - hz)), bm.verts.new((cx + hx, y_front - depth, cz - hz)),
          bm.verts.new((cx + hx, y_front - depth, cz + hz)), bm.verts.new((cx - hx, y_front - depth, cz + hz))]
    vb = [bm.verts.new((cx - hx, y_front + 0.0005, cz - hz)), bm.verts.new((cx + hx, y_front + 0.0005, cz - hz)),
          bm.verts.new((cx + hx, y_front + 0.0005, cz + hz)), bm.verts.new((cx - hx, y_front + 0.0005, cz + hz))]
    uvl = bm.loops.layers.uv.new("UVMap")
    ff = bm.faces.new(vf)
    for lp, uv in zip(ff.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uvl].uv = uv
    bm.faces.new(list(reversed(vb)))
    for i in range(4):
        j = (i + 1) % 4
        sf = bm.faces.new((vb[i], vb[j], vf[j], vf[i]))
        for lp in sf.loops:
            lp[uvl].uv = (0.04, 0.04)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return new_mesh_obj(f"{sku}_Plaque", bm, mat=mat, smooth=False, box_uv_scale=None)


def build_artifact_sku(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/jewish-artifact/{sku}.glb"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(fig.data)
    z_cut = cfg["z_cut"]
    base_pts = [v.co.copy() for v in bm.verts if v.co.z < z_cut]
    cx_b = 0.5 * (min(p.x for p in base_pts) + max(p.x for p in base_pts)) if base_pts else 0.0
    cy_b = 0.5 * (min(p.y for p in base_pts) + max(p.y for p in base_pts)) if base_pts else 0.0

    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    zmin = min(v.co.z for v in bm.verts)
    top_z = cfg["plinth_h"] + (cfg["step2"][2] if cfg.get("step2") else 0.0)
    dz = (top_z - cfg.get("embed", 0.0014)) - zmin
    for v in bm.verts:
        v.co.x -= cx_b
        v.co.y -= cy_b
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    pw, pd, ph = cfg["plinth_w"], cfg["plinth_d"], cfg["plinth_h"]
    parts = [
        fig,
        make_beveled_rect_plinth(f"{sku}_Plinth1", pw, pd, 0.0, ph, mat_granite, bevel=min(0.0016, ph * 0.07)),
    ]
    if cfg.get("step2"):
        sw, sd, sh = cfg["step2"]
        parts.append(make_beveled_rect_plinth(f"{sku}_Plinth2", sw, sd, ph - 0.0008, ph + sh, mat_granite, bevel=0.0014))

    if cfg.get("plaque"):
        l1, l2, plw, plh = cfg["plaque"]
        parts.append(make_english_brass_plaque(sku, l1, l2, 0.0, -pd * 0.5, ph * 0.50, plw, plh, seed=cfg["seed"] + 50))
    elif cfg.get("sig_w", 0.0) > 0:
        parts.append(make_gold_sig_quad(
            sku, width=cfg["sig_w"], cx=cfg.get("sig_cx", 0.0),
            cz=ph * 0.50, y_front=-pd * 0.5 - 0.0005,
        ))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    render_verification_views(
        sku, find_ref(sku),
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=22, res=480, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Jewish Artifact DONE -> {out_glb}", flush=True)


SPECS = [
    {"sku": "B260", "z_cut": 0.0325, "plinth_w": 0.192, "plinth_d": 0.104, "plinth_h": 0.0175, "step2": (0.166, 0.074, 0.0155), "sig_w": 0.0, "seed": 521, "dims_cm": {"height": 41.0, "width": 35.0, "length": 11.0}},
    {"sku": "B340", "z_cut": 0.0335, "plinth_w": 0.266, "plinth_d": 0.132, "plinth_h": 0.0330, "sig_w": 0.040, "sig_cx": -0.088, "seed": 522, "dims_cm": {"height": 48.0, "width": 31.5, "length": 12.0}},
    {"sku": "B360", "z_cut": 0.0330, "plinth_w": 0.220, "plinth_d": 0.112, "plinth_h": 0.0325, "sig_w": 0.0, "seed": 523, "dims_cm": {"height": 42.0, "width": 21.0, "length": 16.0}},
    {"sku": "E090", "z_cut": 0.0315, "plinth_w": 0.130, "plinth_d": 0.046, "plinth_h": 0.0310, "plaque": ("KETUBAH", "Frank Meisler", 0.068, 0.019), "seed": 524, "dims_cm": {"height": 29.0, "width": 14.0, "length": 11.0}},
    {"sku": "E120", "z_cut": 0.0255, "plinth_w": 0.192, "plinth_d": 0.124, "plinth_h": 0.0250, "sig_w": 0.038, "sig_cx": -0.056, "seed": 525, "dims_cm": {"height": 38.0, "width": 21.0, "length": 11.0}},
    {"sku": "E140", "z_cut": 0.0315, "plinth_w": 0.106, "plinth_d": 0.048, "plinth_h": 0.0310, "plaque": ("BAR MITZVAH", "Frank Meisler", 0.064, 0.019), "seed": 526, "dims_cm": {"height": 25.0, "width": 11.0, "length": 8.0}},
    {"sku": "E150", "z_cut": 0.0295, "plinth_w": 0.102, "plinth_d": 0.092, "plinth_h": 0.0290, "sig_w": 0.034, "seed": 527, "dims_cm": {"height": 25.0, "width": 11.0, "length": 8.0}},
    {"sku": "E160", "z_cut": 0.0250, "plinth_w": 0.070, "plinth_d": 0.104, "plinth_h": 0.0250, "sig_w": 0.026, "seed": 528, "dims_cm": {"height": 19.0, "width": 7.0, "length": 10.0}},
    {"sku": "L130", "z_cut": 0.0335, "plinth_w": 0.110, "plinth_d": 0.044, "plinth_h": 0.0330, "sig_w": 0.036, "seed": 529, "dims_cm": {"height": 25.0, "width": 22.0, "length": 9.0}},
    {"sku": "L180", "z_cut": 0.0215, "plinth_w": 0.092, "plinth_d": 0.086, "plinth_h": 0.0215, "sig_w": 0.032, "seed": 530, "dims_cm": {"height": 26.0, "width": 22.0, "length": 9.0}},
]


def main():
    for cfg in SPECS:
        build_artifact_sku(cfg)
    print("ALL 10 JEWISH ARTIFACT PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
