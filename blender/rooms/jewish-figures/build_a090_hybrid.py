#!/usr/bin/env python3
"""
Pass 3 Hybrid Rebuild for Jewish-Figures `A090` (Kindertransport Bronze Children on Railway Track):
  - Preserves the veined cream Jerusalem marble base (z <= 0.039) and the sculpted bronze
    Kindertransport children & suitcases (x >= 0.033, FM_PBR_A090 + POM).
  - Replaces the melted AI railway blobs on the left (x < 0.033, z > 0.039) with precision
    CAD dark-patinated bronze parallel railway steel rails, 7 beveled cross-sleepers, rail
    fastener clips, and the rear angled brass dedication strip matching A090/00.jpg.
"""
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh
from blender.lib.materials import _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene, join_objects, make_beveled_box
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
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


def build_a090():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/jewish-figures/A090.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove melted AI track blobs on left of plinth (x < 0.032 and z > 0.0385),
    # keeping full cream marble plinth (z <= 0.0385) and sculpted bronze children (x >= 0.032).
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.x < 0.032 and v.co.z > 0.0388]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_rail = _make_bsdf_mat(
        "FM_A090_DarkBronzeRail",
        base_color=srgb_to_lin((0.24, 0.19, 0.14)),
        metallic=0.92,
        roughness=0.28,
        auto_detail=True,
    )
    mat_sleeper = _make_bsdf_mat(
        "FM_A090_OxidizedBronzeTie",
        base_color=srgb_to_lin((0.18, 0.14, 0.10)),
        metallic=0.84,
        roughness=0.42,
        auto_detail=True,
    )
    mat_brass = _make_bsdf_mat(
        "FM_A090_WarmBronzeTrim",
        base_color=srgb_to_lin((0.68, 0.50, 0.28)),
        metallic=0.88,
        roughness=0.30,
        auto_detail=True,
    )

    parts = [sculpt]
    z_top = 0.0382
    x0, x1 = -0.146, 0.044
    rail_len = x1 - x0
    xc = 0.5 * (x0 + x1)
    y_center = -0.008  # Centered in front of rear platform strip, leading right to the children's feet

    # 7 beveled dark oxidized bronze railway cross-sleepers
    for i in range(7):
        sx = x0 + 0.012 + i * ((rail_len - 0.024) / 6.0)
        parts.append(make_beveled_box(
            f"A090_Sleeper_{i}",
            (0.011, 0.072, 0.0045),
            (sx, y_center, z_top + 0.0022),
            bevel=0.0008,
            mat=mat_sleeper,
        ))

    # 2 parallel crisp I-profile dark-patinated bronze railway rails (web + top railhead + foot flange)
    for ri, ry in enumerate((y_center - 0.022, y_center + 0.022)):
        parts.append(make_beveled_box(f"A090_RailFoot_{ri}", (rail_len, 0.0060, 0.0018), (xc, ry, z_top + 0.0052), bevel=0.0004, mat=mat_rail))
        parts.append(make_beveled_box(f"A090_RailWeb_{ri}",  (rail_len, 0.0026, 0.0046), (xc, ry, z_top + 0.0080), bevel=0.0003, mat=mat_rail))
        parts.append(make_beveled_box(f"A090_RailHead_{ri}", (rail_len, 0.0046, 0.0024), (xc, ry, z_top + 0.0112), bevel=0.0006, mat=mat_brass))

    # Subtle rear platform kerb strip behind tracks matching A090/00.jpg
    parts.append(make_beveled_box("A090_PlatformKerb", (rail_len * 0.72, 0.016, 0.014), (xc + 0.015, y_center + 0.056, z_top + 0.0070), bevel=0.0012, mat=mat_brass))

    unify_uvs(parts)
    join_objects(parts, name="FM_A090")

    ref_img = os.path.join(ORIG_SCRATCH, "refs/jewish-figures/A090/00.jpg")
    render_verification_views(
        "A090", ref_img, os.path.join(OUT_CMP, "A090_hybrid_after.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=36.0, alt_elev_deg=19.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(
        os.path.join(OUT_STG, "A090.glb"),
        {"height": 21.0, "width": 32.0, "length": 20.0},
        preserve_aspect=True,
    )
    print("A090 hybrid built!")


if __name__ == "__main__":
    build_a090()
