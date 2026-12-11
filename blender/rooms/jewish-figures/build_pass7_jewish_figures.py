#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Jewish Figures Room (7 remaining single-material granite plinth sculptures):
  A015 (Reb Chaim), A025 (Reb Chaim & Yankel), A035 (Simchat Torah Celebration),
  A320 (Picture at the Exhibition), B450 (Delilah), P160 (Matchmaker), P180 (Adam & Eve).
  (SP89 Ben Gurion Plaque retains its clean authentic veined Jerusalem marble slab & crisp Hebrew/English text.)
  Every piece preserves its original sculpted figure (`FM_PBR_<SKU>`, POM 100% intact) while replacing
  warped/matte-grey plinths and smeared signatures with precision CAD beveled Nero Assoluto mirror-polished
  black granite plinths & crisp floating 24K gold `Frank Meisler` signatures matched to real product photos.
"""

import glob
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import make_nero_granite_mat, unify_uvs
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jewish-figures"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-figures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-figures")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def build_granite_plinth_piece(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/jewish-figures/{sku}.glb"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(fig.data)

    # Measure original plinth center BEFORE trimming so asymmetric figures keep exact alignment!
    z_cut = cfg["z_cut"]
    base_pts = [v.co.copy() for v in bm.verts if v.co.z < z_cut]
    if base_pts:
        cx_b = 0.5 * (min(p.x for p in base_pts) + max(p.x for p in base_pts))
        cy_b = 0.5 * (min(p.y for p in base_pts) + max(p.y for p in base_pts))
    else:
        cx_b = cy_b = 0.0

    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    zmin = min(v.co.z for v in bm.verts)
    plinth_h = cfg["plinth_h"]
    embed = cfg.get("embed", 0.0014)
    dz = (plinth_h - embed) - zmin
    for v in bm.verts:
        v.co.x -= cx_b
        v.co.y -= cy_b
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    pw, pd = cfg["plinth_w"], cfg["plinth_d"]
    bev = min(0.0018, plinth_h * 0.07)
    parts = [
        fig,
        make_beveled_rect_plinth(f"{sku}_Plinth", pw, pd, 0.0, plinth_h, mat_granite, bevel=bev),
    ]
    if cfg.get("sig_w", 0.0) > 0:
        parts.append(make_gold_sig_quad(
            sku, width=cfg["sig_w"], cx=cfg.get("sig_cx", 0.0),
            cz=plinth_h * 0.50, y_front=-pd * 0.5 - 0.0005,
        ))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    ref_img = find_ref(sku)
    render_verification_views(
        sku, ref_img,
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=24, res=500, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Jewish Figures DONE -> {out_glb}", flush=True)


SPECS = [
    {"sku": "A015", "z_cut": 0.0205, "plinth_w": 0.123, "plinth_d": 0.102, "plinth_h": 0.0205, "sig_w": 0.036, "seed": 501, "dims_cm": {"height": 16.0, "width": 12.0, "length": 11.0}},
    {"sku": "A025", "z_cut": 0.0310, "plinth_w": 0.144, "plinth_d": 0.052, "plinth_h": 0.0310, "sig_w": 0.042, "seed": 502, "dims_cm": {"height": 23.0, "width": 14.0, "length": 8.0}},
    {"sku": "A035", "z_cut": 0.0430, "plinth_w": 0.204, "plinth_d": 0.140, "plinth_h": 0.0425, "sig_w": 0.058, "seed": 503, "dims_cm": {"height": 34.0, "width": 22.0, "length": 18.0}},
    {"sku": "A320", "z_cut": 0.0260, "plinth_w": 0.276, "plinth_d": 0.146, "plinth_h": 0.0260, "sig_w": 0.038, "sig_cx": -0.105, "seed": 504, "dims_cm": {"height": 42.0, "width": 28.0, "length": 24.0}},
    {"sku": "B450", "z_cut": 0.0360, "plinth_w": 0.146, "plinth_d": 0.220, "plinth_h": 0.0355, "sig_w": 0.0, "seed": 505, "dims_cm": {"height": 37.0, "width": 18.0, "length": 25.0}},
    {"sku": "P160", "z_cut": 0.0455, "plinth_w": 0.170, "plinth_d": 0.084, "plinth_h": 0.0445, "sig_w": 0.048, "seed": 506, "dims_cm": {"height": 28.0, "width": 11.0, "length": 20.0}},
    {"sku": "P180", "z_cut": 0.0160, "plinth_w": 0.094, "plinth_d": 0.028, "plinth_h": 0.0160, "sig_w": 0.028, "embed": 0.0007, "seed": 507, "dims_cm": {"height": 8.5, "width": 6.0, "length": 9.0}},
]


def main():
    for cfg in SPECS:
        build_granite_plinth_piece(cfg)
    print("ALL 7 JEWISH FIGURES PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
