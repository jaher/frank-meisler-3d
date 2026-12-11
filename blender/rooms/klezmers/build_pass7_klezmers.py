#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Klezmers Room (all 13 remaining single-material musicians!):
  A230, A235, A310, S01A, S02A, S03A, S04A, S05A, S06A, S07A, S08A, S14A, S17A.
  Brings the entire `klezmers` room to 100% multi-material CAD museum quality while preserving
  every sculpted musician (`FM_PBR_<SKU>`, POM 100% intact) atop mirror-polished beveled Nero Assoluto
  black granite plinths with crisp floating 24K gold `Frank Meisler` signatures (and crisp English
  brass plaque on A230).
"""

import glob
import importlib.util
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

_spec = importlib.util.spec_from_file_location("ja_mod", "/workspace/blender/rooms/jewish-artifact/build_pass7_jewish_artifact.py")
_ja = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ja)
make_english_brass_plaque = _ja.make_english_brass_plaque

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/klezmers"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/klezmers")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/klezmers")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def build_klezmer_sku(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/klezmers/{sku}.glb"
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
    ph = cfg["plinth_h"]
    dz = (ph - cfg.get("embed", 0.0012)) - zmin
    for v in bm.verts:
        v.co.x -= cx_b
        v.co.y -= cy_b
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    pw, pd = cfg["plinth_w"], cfg["plinth_d"]
    parts = [
        fig,
        make_beveled_rect_plinth(f"{sku}_Plinth", pw, pd, 0.0, ph, mat_granite, bevel=min(0.0015, ph * 0.07)),
    ]
    if cfg.get("plaque"):
        l1, l2, plw, plh = cfg["plaque"]
        parts.append(make_english_brass_plaque(sku, l1, l2, 0.0, -pd * 0.5, ph * 0.50, plw, plh, seed=cfg["seed"] + 40))
    elif cfg.get("sig_w", 0.0) > 0:
        parts.append(make_gold_sig_quad(sku, width=cfg["sig_w"], cx=0.0, cz=ph * 0.50, y_front=-pd * 0.5 - 0.0005))

    if sku == "S08A":
        # Replace tiny Cyrillic 'ПИВО' barrel label with crisp English 'BEER' cast-brass plaque!
        bplq = make_english_brass_plaque("S08A_Barrel", "BEER", "ALE", -0.011, -0.0252, 0.0445, 0.020, 0.0095, seed=559)
        bplq.rotation_euler = (-0.18, 0.24, -0.10)
        bpy.context.view_layer.objects.active = bplq
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        parts.append(bplq)

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    render_verification_views(
        sku, find_ref(sku),
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=20, res=460, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Klezmers DONE -> {out_glb}", flush=True)


SPECS = [
    {"sku": "A230", "z_cut": 0.0365, "plinth_w": 0.154, "plinth_d": 0.154, "plinth_h": 0.0360, "plaque": ("CHASSIDIC FIDDLER", "Frank Meisler", 0.088, 0.022), "seed": 541, "dims_cm": {"height": 35.0, "width": 18.0, "length": 13.0}},
    {"sku": "A235", "z_cut": 0.0420, "plinth_w": 0.146, "plinth_d": 0.120, "plinth_h": 0.0415, "sig_w": 0.046, "seed": 542, "dims_cm": {"height": 35.0, "width": 18.0, "length": 13.0}},
    {"sku": "A310", "z_cut": 0.0245, "plinth_w": 0.168, "plinth_d": 0.118, "plinth_h": 0.0245, "sig_w": 0.0, "seed": 543, "dims_cm": {"height": 34.0, "width": 18.0, "length": 12.0}},
    {"sku": "S01A", "z_cut": 0.0225, "plinth_w": 0.083, "plinth_d": 0.063, "plinth_h": 0.0225, "sig_w": 0.030, "seed": 544, "dims_cm": {"height": 15.0, "width": 10.0, "length": 8.0}},
    {"sku": "S02A", "z_cut": 0.0225, "plinth_w": 0.083, "plinth_d": 0.068, "plinth_h": 0.0220, "sig_w": 0.030, "seed": 545, "dims_cm": {"height": 15.0, "width": 8.0, "length": 7.0}},
    {"sku": "S03A", "z_cut": 0.0198, "plinth_w": 0.075, "plinth_d": 0.082, "plinth_h": 0.0195, "sig_w": 0.028, "seed": 546, "dims_cm": {"height": 15.0, "width": 8.0, "length": 7.0}},
    {"sku": "S04A", "z_cut": 0.0265, "plinth_w": 0.086, "plinth_d": 0.071, "plinth_h": 0.0260, "sig_w": 0.030, "seed": 547, "dims_cm": {"height": 18.0, "width": 9.0, "length": 8.0}},
    {"sku": "S05A", "z_cut": 0.0245, "plinth_w": 0.085, "plinth_d": 0.070, "plinth_h": 0.0240, "sig_w": 0.030, "seed": 548, "dims_cm": {"height": 17.0, "width": 11.0, "length": 8.0}},
    {"sku": "S06A", "z_cut": 0.0245, "plinth_w": 0.084, "plinth_d": 0.074, "plinth_h": 0.0240, "sig_w": 0.030, "seed": 549, "dims_cm": {"height": 17.0, "width": 13.0, "length": 12.0}},
    {"sku": "S07A", "z_cut": 0.0245, "plinth_w": 0.152, "plinth_d": 0.158, "plinth_h": 0.0240, "sig_w": 0.0, "seed": 550, "dims_cm": {"height": 17.0, "width": 13.0, "length": 16.0}},
    {"sku": "S08A", "z_cut": 0.0305, "plinth_w": 0.090, "plinth_d": 0.070, "plinth_h": 0.0300, "sig_w": 0.032, "seed": 551, "dims_cm": {"height": 20.0, "width": 12.0, "length": 18.0}},
    {"sku": "S14A", "z_cut": 0.0270, "plinth_w": 0.076, "plinth_d": 0.070, "plinth_h": 0.0265, "sig_w": 0.028, "seed": 552, "dims_cm": {"height": 19.0, "width": 13.0, "length": 8.0}},
    {"sku": "S17A", "z_cut": 0.0228, "plinth_w": 0.083, "plinth_d": 0.070, "plinth_h": 0.0225, "sig_w": 0.030, "seed": 553, "dims_cm": {"height": 15.0, "width": 8.0, "length": 13.0}},
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
    for cfg in SPECS:
        if only and cfg["sku"] not in only:
            continue
        build_klezmer_sku(cfg)
    print("ALL 13 KLEZMERS PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
