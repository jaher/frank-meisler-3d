#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Professions Room (all 11 remaining single-material sculptures!):
  A040 (Balancing Act), A120 (The Learned Friend), A130 (Doctor in the House), A160 (Poker Player),
  A210 (Pharmacist), A240 (Golfer), A270 (Executive), A290 (Winning Stroke), A370 (Hunter — emerald marble),
  B490 (Portrait of an Executive), B600 (Man of Decision — emerald marble).
  Brings the entire `professions` room to 100% multi-material CAD museum quality while preserving every
  sculpted figure (`FM_PBR_<SKU>`, POM 100% intact) and using pure English brass plaques / gold signatures.
"""

import glob
import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import _make_fbm_grid, make_nero_granite_mat, unify_uvs
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth

_spec = importlib.util.spec_from_file_location("ja_mod", "/workspace/blender/rooms/jewish-artifact/build_pass7_jewish_artifact.py")
_ja = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ja)
make_english_brass_plaque = _ja.make_english_brass_plaque

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/professions"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/professions")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/professions")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def make_emerald_marble_mat(name="FM_EmeraldMarble", seed=570):
    """Polished deep Verde Guatemala emerald-green veined marble plinth."""
    H, W = 512, 512
    fbm1, hi = _make_fbm_grid(H, W, seed, octaves=((8, 0.45), (24, 0.35), (80, 0.20)))
    fbm2, _ = _make_fbm_grid(H, W, seed + 17, octaves=((12, 0.50), (48, 0.35), (128, 0.15)))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / H
    vein_phase = np.sin((xx * 3.8 + yy * 2.2 + fbm1 * 2.6) * np.pi)
    vein = np.exp(-((vein_phase) ** 2) / 0.018).astype(np.float32)
    fine_v = np.exp(-((np.sin((xx * 7.0 - yy * 5.0 + fbm2 * 2.2) * np.pi)) ** 2) / 0.012).astype(np.float32) * 0.45
    v_w = np.clip(vein * 0.72 + fine_v, 0.0, 1.0)

    dark_g = np.array([0.055, 0.115, 0.088], dtype=np.float32)[None, None, :]
    mid_g = np.array([0.115, 0.215, 0.165], dtype=np.float32)[None, None, :]
    vein_c = np.array([0.62, 0.69, 0.64], dtype=np.float32)[None, None, :]

    col = (dark_g * (1.0 - fbm2[..., None]) + mid_g * fbm2[..., None]) * (1.0 - v_w[..., None] * 0.72) + vein_c * (v_w[..., None] * 0.72)
    col = np.clip(col + hi[..., None] * 0.008, 0.02, 0.85)
    rgh = np.clip(0.16 + v_w * 0.08 + (fbm2 - 0.5) * 0.04, 0.09, 0.30)
    hgt = np.clip(0.50 + v_w * 0.12 + hi * 0.04, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.02,
        roughness=0.17,
        coat=0.60,
        coat_roughness=0.08,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.32),
        normal_strength=0.12,
        auto_detail=False,
    )


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def build_prof_sku(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/professions/{sku}.glb"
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
    dz = (ph - cfg.get("embed", 0.0014)) - zmin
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

    pw, pd = cfg["plinth_w"], cfg["plinth_d"]
    parts = [
        fig,
        make_beveled_rect_plinth(f"{sku}_Plinth", pw, pd, 0.0, ph, mat_stone, bevel=min(0.0016, ph * 0.07)),
    ]
    if cfg.get("plaque"):
        l1, l2, plw, plh = cfg["plaque"]
        parts.append(make_english_brass_plaque(sku, l1, l2, 0.0, -pd * 0.5, ph * 0.50, plw, plh, seed=cfg["seed"] + 40))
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
        samples=20, res=460, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Professions DONE -> {out_glb}", flush=True)


SPECS = [
    {"sku": "A040", "z_cut": 0.0365, "plinth_w": 0.158, "plinth_d": 0.166, "plinth_h": 0.0360, "plaque": ("BALANCING ACT", "Frank Meisler", 0.076, 0.020), "seed": 561, "dims_cm": {"height": 28.0, "width": 23.0, "length": 23.0}},
    {"sku": "A120", "z_cut": 0.0370, "plinth_w": 0.156, "plinth_d": 0.140, "plinth_h": 0.0365, "sig_w": 0.044, "sig_cx": -0.028, "seed": 562, "dims_cm": {"height": 37.0, "width": 22.0, "length": 15.0}},
    {"sku": "A130", "z_cut": 0.0365, "plinth_w": 0.208, "plinth_d": 0.132, "plinth_h": 0.0360, "plaque": ("DOCTOR IN THE HOUSE", "Frank Meisler", 0.094, 0.021), "seed": 563, "dims_cm": {"height": 33.0, "width": 24.0, "length": 12.0}},
    {"sku": "A160", "z_cut": 0.0380, "plinth_w": 0.162, "plinth_d": 0.168, "plinth_h": 0.0375, "sig_w": 0.046, "seed": 564, "dims_cm": {"height": 38.0, "width": 22.0, "length": 17.0}},
    {"sku": "A210", "z_cut": 0.0310, "plinth_w": 0.210, "plinth_d": 0.122, "plinth_h": 0.0305, "sig_w": 0.048, "seed": 565, "dims_cm": {"height": 33.0, "width": 24.0, "length": 12.0}},
    {"sku": "A240", "z_cut": 0.0255, "plinth_w": 0.114, "plinth_d": 0.118, "plinth_h": 0.0250, "sig_w": 0.036, "seed": 566, "dims_cm": {"height": 23.0, "width": 13.0, "length": 10.5}},
    {"sku": "A270", "z_cut": 0.0285, "plinth_w": 0.112, "plinth_d": 0.184, "plinth_h": 0.0280, "sig_w": 0.036, "seed": 567, "dims_cm": {"height": 31.0, "width": 24.0, "length": 16.0}},
    {"sku": "A290", "z_cut": 0.0265, "plinth_w": 0.146, "plinth_d": 0.094, "plinth_h": 0.0260, "sig_w": 0.042, "seed": 568, "dims_cm": {"height": 21.0, "width": 20.0, "length": 9.0}},
    {"sku": "A370", "z_cut": 0.0255, "plinth_w": 0.095, "plinth_d": 0.078, "plinth_h": 0.0250, "sig_w": 0.032, "stone": "emerald", "seed": 569, "dims_cm": {"height": 18.0, "width": 14.0, "length": 12.0}},
    {"sku": "B490", "z_cut": 0.0420, "plinth_w": 0.232, "plinth_d": 0.218, "plinth_h": 0.0415, "sig_w": 0.056, "seed": 570, "dims_cm": {"height": 42.0, "width": 29.0, "length": 24.0}},
    {"sku": "B600", "z_cut": 0.0410, "plinth_w": 0.244, "plinth_d": 0.186, "plinth_h": 0.0405, "sig_w": 0.056, "stone": "emerald", "seed": 571, "dims_cm": {"height": 51.0, "width": 38.0, "length": 23.0}},
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
    for cfg in SPECS:
        if only and cfg["sku"] not in only:
            continue
        build_prof_sku(cfg)
    print("ALL 11 PROFESSIONS PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
