#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Animals Room (ALL 32 remaining photo-backed stone-plinth animals!):
  - 12 Emerald Verde Guatemala Veined Marble plinths:
    D150 (Rabbit), D220 (Winston), D430..D433 (Four Monkeys), D436 (Swinging Chimp — round emerald disc),
    D460 (Gray Cat), D470 (Playful Dog), N060 (Crab Box), N070 (Crab Box Bronze), N250 (Large Royal Frog).
  - 20 Mirror-Polished Nero Assoluto Black Granite plinths (with turned hardware where photographed):
    D160, D200, D210, D270, D270-1, D340 (+ lathe-turned brass/steel perch column), D410, D420,
    D434, D437-1, D450 (+ turned dark-steel bust rod), D521, N240, P020 (+ turned 24K gold swivel pin),
    P025, P050C, P060, P060C, P070, P200.
  Leaves D480/D490 honest (no source photo) and leaves freestanding animals without stone plinths untouched.
  Preserves every original `FM_PBR_<SKU>` animal mesh & POM heightmap 100%!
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
from blender.rooms.gulf.build_pass7_gulf import make_beveled_drum
from blender.rooms.jerusalem.build_k020_masterpiece import (
    make_champagne_gold_mat,
    make_nero_granite_mat,
    unify_uvs,
)
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth, make_lathe_part
from blender.rooms.professions.build_pass7_professions import make_emerald_marble_mat

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/animals"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/animals")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def build_animal_sku(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/animals/{sku}.glb"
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
    target_z = cfg.get("fig_z_bot", ph - cfg.get("embed", 0.0012))
    dz = target_z - zmin
    for v in bm.verts:
        v.co.x -= cx_b
        v.co.y -= cy_b
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    if cfg.get("stone") == "emerald":
        mat_stone = make_emerald_marble_mat(f"FM_{sku}_EmeraldMarble", seed=cfg["seed"])
    else:
        mat_stone = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])

    parts = [fig]
    if cfg.get("round_r"):
        rr = cfg["round_r"]
        parts.append(make_beveled_drum(f"{sku}_Plinth", rr, 0.0, ph, mat_stone, segs=64, bevel=min(0.0018, ph * 0.07)))
    else:
        pw, pd = cfg["plinth_w"], cfg["plinth_d"]
        parts.append(make_beveled_rect_plinth(f"{sku}_Plinth", pw, pd, 0.0, ph, mat_stone, bevel=min(0.0016, ph * 0.07)))
        if cfg.get("sig_w", 0.0) > 0:
            parts.append(make_gold_sig_quad(
                sku, width=cfg["sig_w"], cx=cfg.get("sig_cx", 0.0),
                cz=ph * 0.50, y_front=-pd * 0.5 - 0.0005,
            ))

    # Optional precision turned hardware columns / swivel pins
    hw = cfg.get("hardware")
    if hw == "p020_pin":
        mat_g = make_champagne_gold_mat(f"FM_{sku}_GoldPin", polished=True, seed=cfg["seed"] + 5)
        prof = [(0.0072, ph - 0.0004), (0.0072, ph + 0.0012), (0.0038, ph + 0.0024), (0.0035, ph + 0.0072), (0.0055, ph + 0.0102)]
        parts.append(make_lathe_part(f"{sku}_GoldPin", prof, mat_g, segs=32))
    elif hw == "d340_post":
        mat_g = make_champagne_gold_mat(f"FM_{sku}_BrassPost", polished=True, seed=cfg["seed"] + 5)
        # Sleek stepped circular brass/gold perch column (D340/00.jpg)
        prof = [
            (0.022, ph - 0.0008), (0.022, ph + 0.005), (0.016, ph + 0.008),
            (0.016, cfg["fig_z_bot"] + 0.010),
        ]
        parts.append(make_lathe_part(f"{sku}_BrassPost", prof, mat_g, segs=40))
    elif hw == "d450_rod":
        mat_s = make_nero_granite_mat(f"FM_{sku}_DarkSteelRod", seed=cfg["seed"] + 5)
        prof = [(0.012, ph - 0.001), (0.012, cfg["fig_z_bot"] + 0.016)]
        parts.append(make_lathe_part(f"{sku}_SteelRod", prof, mat_s, segs=32))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    render_verification_views(
        sku, find_ref(sku),
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=16, res=400, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Animals DONE -> {out_glb}", flush=True)


SPECS = [
    # Emerald Marble plinths (12)
    {"sku": "D150", "stone": "emerald", "z_cut": 0.0210, "plinth_w": 0.136, "plinth_d": 0.148, "plinth_h": 0.0205, "sig_w": 0.0, "seed": 701, "dims_cm": {"height": 23.0, "width": 13.0, "length": 14.5}},
    {"sku": "D220", "stone": "emerald", "z_cut": 0.0250, "plinth_w": 0.140, "plinth_d": 0.152, "plinth_h": 0.0245, "sig_w": 0.040, "seed": 702, "dims_cm": {"height": 20.0, "width": 24.0, "length": 14.0}},
    {"sku": "D430", "stone": "emerald", "z_cut": 0.0220, "plinth_w": 0.096, "plinth_d": 0.072, "plinth_h": 0.0215, "sig_w": 0.032, "seed": 703, "dims_cm": {"height": 16.0, "width": 11.0, "length": 10.0}},
    {"sku": "D431", "stone": "emerald", "z_cut": 0.0235, "plinth_w": 0.091, "plinth_d": 0.076, "plinth_h": 0.0230, "sig_w": 0.032, "seed": 704, "dims_cm": {"height": 13.5, "width": 14.0, "length": 11.0}},
    {"sku": "D432", "stone": "emerald", "z_cut": 0.0215, "plinth_w": 0.100, "plinth_d": 0.076, "plinth_h": 0.0210, "sig_w": 0.032, "seed": 705, "dims_cm": {"height": 14.0, "width": 13.0, "length": 10.5}},
    {"sku": "D433", "stone": "emerald", "z_cut": 0.0205, "plinth_w": 0.098, "plinth_d": 0.090, "plinth_h": 0.0200, "sig_w": 0.032, "seed": 706, "dims_cm": {"height": 13.5, "width": 14.0, "length": 12.5}},
    {"sku": "D436", "stone": "emerald", "z_cut": 0.0410, "round_r": 0.072, "plinth_h": 0.0400, "sig_w": 0.0, "seed": 707, "dims_cm": {"height": 30.0, "width": 21.0, "length": 18.0}},
    {"sku": "D460", "stone": "emerald", "z_cut": 0.0215, "plinth_w": 0.198, "plinth_d": 0.128, "plinth_h": 0.0210, "sig_w": 0.0, "seed": 708, "dims_cm": {"height": 13.0, "width": 19.0, "length": 11.0}},
    {"sku": "D470", "stone": "emerald", "z_cut": 0.0245, "plinth_w": 0.232, "plinth_d": 0.105, "plinth_h": 0.0240, "sig_w": 0.044, "sig_cx": -0.076, "seed": 709, "dims_cm": {"height": 14.0, "width": 21.0, "length": 13.0}},
    {"sku": "N060", "stone": "emerald", "z_cut": 0.0355, "plinth_w": 0.254, "plinth_d": 0.198, "plinth_h": 0.0255, "sig_w": 0.044, "sig_cx": -0.088, "seed": 710, "dims_cm": {"height": 11.0, "width": 28.0, "length": 25.0}},
    {"sku": "N070", "stone": "emerald", "z_cut": 0.0310, "plinth_w": 0.292, "plinth_d": 0.228, "plinth_h": 0.0305, "sig_w": 0.0, "seed": 711, "dims_cm": {"height": 11.0, "width": 28.0, "length": 25.0}},
    {"sku": "N250", "stone": "emerald", "z_cut": 0.0275, "plinth_w": 0.210, "plinth_d": 0.380, "plinth_h": 0.0270, "sig_w": 0.0, "seed": 712, "dims_cm": {"height": 23.0, "width": 36.0, "length": 30.0}},

    # Nero Assoluto Black Granite plinths (20)
    {"sku": "D160", "z_cut": 0.0255, "plinth_w": 0.205, "plinth_d": 0.136, "plinth_h": 0.0235, "sig_w": 0.044, "seed": 721, "dims_cm": {"height": 19.0, "width": 15.0, "length": 22.0}},
    {"sku": "D200", "z_cut": 0.0260, "plinth_w": 0.228, "plinth_d": 0.178, "plinth_h": 0.0255, "sig_w": 0.048, "seed": 722, "dims_cm": {"height": 25.0, "width": 14.0, "length": 34.0}},
    {"sku": "D210", "z_cut": 0.0275, "plinth_w": 0.202, "plinth_d": 0.123, "plinth_h": 0.0270, "sig_w": 0.044, "seed": 723, "dims_cm": {"height": 22.5, "width": 22.0, "length": 12.0}},
    {"sku": "D270", "z_cut": 0.0365, "plinth_w": 0.305, "plinth_d": 0.155, "plinth_h": 0.0360, "sig_w": 0.056, "seed": 724, "dims_cm": {"height": 25.0, "width": 31.0, "length": 14.0}},
    {"sku": "D270-1", "z_cut": 0.0235, "plinth_w": 0.232, "plinth_d": 0.162, "plinth_h": 0.0230, "sig_w": 0.044, "sig_cx": -0.072, "seed": 725, "dims_cm": {"height": 25.0, "width": 31.0, "length": 14.0}},
    {"sku": "D340", "z_cut": 0.1300, "plinth_w": 0.158, "plinth_d": 0.146, "plinth_h": 0.0520, "fig_z_bot": 0.1300, "hardware": "d340_post", "sig_w": 0.044, "seed": 726, "dims_cm": {"height": 52.0, "width": 26.0, "length": 14.0}},
    {"sku": "D410", "z_cut": 0.0265, "plinth_w": 0.130, "plinth_d": 0.098, "plinth_h": 0.0260, "sig_w": 0.036, "seed": 727, "dims_cm": {"height": 28.0, "width": 11.0, "length": 20.0}},
    {"sku": "D420", "z_cut": 0.0305, "plinth_w": 0.146, "plinth_d": 0.118, "plinth_h": 0.0285, "sig_w": 0.040, "seed": 728, "dims_cm": {"height": 29.0, "width": 11.0, "length": 18.0}},
    {"sku": "D434", "z_cut": 0.0265, "plinth_w": 0.166, "plinth_d": 0.170, "plinth_h": 0.0260, "sig_w": 0.0, "seed": 729, "dims_cm": {"height": 28.0, "width": 18.0, "length": 17.0}},
    {"sku": "D437-1", "z_cut": 0.0360, "plinth_w": 0.292, "plinth_d": 0.182, "plinth_h": 0.0355, "sig_w": 0.0, "seed": 730, "dims_cm": {"height": 20.0, "width": 16.0, "length": 31.0}},
    {"sku": "D450", "z_cut": 0.0720, "plinth_w": 0.245, "plinth_d": 0.186, "plinth_h": 0.0460, "fig_z_bot": 0.0720, "hardware": "d450_rod", "sig_w": 0.0, "seed": 731, "dims_cm": {"height": 75.0, "width": 40.0, "length": 35.0}},
    {"sku": "D521", "z_cut": 0.0355, "plinth_w": 0.195, "plinth_d": 0.195, "plinth_h": 0.0350, "sig_w": 0.048, "seed": 732, "dims_cm": {"height": 30.0, "width": 15.0, "length": 15.0}},
    {"sku": "N240", "z_cut": 0.0265, "plinth_w": 0.224, "plinth_d": 0.161, "plinth_h": 0.0260, "sig_w": 0.046, "seed": 733, "dims_cm": {"height": 17.0, "width": 19.0, "length": 18.0}},
    {"sku": "P020", "z_cut": 0.0295, "plinth_w": 0.070, "plinth_d": 0.060, "plinth_h": 0.0205, "fig_z_bot": 0.0295, "hardware": "p020_pin", "sig_w": 0.026, "seed": 734, "dims_cm": {"height": 8.0, "width": 7.0, "length": 5.0}},
    {"sku": "P025", "z_cut": 0.0210, "plinth_w": 0.098, "plinth_d": 0.095, "plinth_h": 0.0205, "sig_w": 0.0, "seed": 735, "dims_cm": {"height": 16.0, "width": 15.0, "length": 12.0}},
    {"sku": "P050C", "z_cut": 0.0210, "plinth_w": 0.091, "plinth_d": 0.054, "plinth_h": 0.0205, "sig_w": 0.030, "embed": 0.0008, "seed": 736, "dims_cm": {"height": 8.0, "width": 9.0, "length": 6.0}},
    {"sku": "P060", "z_cut": 0.0205, "plinth_w": 0.089, "plinth_d": 0.055, "plinth_h": 0.0200, "sig_w": 0.030, "embed": 0.0008, "seed": 737, "dims_cm": {"height": 9.0, "width": 9.0, "length": 6.0}},
    {"sku": "P060C", "z_cut": 0.0235, "plinth_w": 0.089, "plinth_d": 0.045, "plinth_h": 0.0230, "sig_w": 0.030, "embed": 0.0008, "seed": 738, "dims_cm": {"height": 9.0, "width": 9.0, "length": 6.0}},
    {"sku": "P070", "z_cut": 0.0285, "plinth_w": 0.120, "plinth_d": 0.083, "plinth_h": 0.0280, "sig_w": 0.034, "embed": 0.0009, "seed": 739, "dims_cm": {"height": 11.0, "width": 12.0, "length": 9.0}},
    {"sku": "P200", "z_cut": 0.0235, "plinth_w": 0.135, "plinth_d": 0.074, "plinth_h": 0.0230, "sig_w": 0.034, "sig_cx": -0.036, "seed": 740, "dims_cm": {"height": 15.0, "width": 15.0, "length": 8.0}},
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
    for cfg in SPECS:
        if only and cfg["sku"] not in only:
            continue
        build_animal_sku(cfg)
    print("ALL 32 ANIMALS PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
