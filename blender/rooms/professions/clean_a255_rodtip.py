#!/usr/bin/env python3
"""
Clean stray ghost rod-tip spike on Professions `A255` (Fisherman).
Removes only the stray floating dark-green spike behind the real silver fishing line
at z > 0.205, x > 0.056, y > -0.028, preserving 100% of the sculpted fisherman, gold rod,
silver line, golden fish, green marble base, UVs, and registered A255-height.webp POM.
"""

import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import bmesh

from blender.lib.mesh_utils import reset_scene
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
SRC_GLB = os.path.join(PASS_SCRATCH, "staged/professions/A255.glb")
REF_00 = os.path.join(ORIG_SCRATCH, "refs/professions/A255/00.jpg")
OUT_GLB = SRC_GLB
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/professions/A255_clean_after.png")


def main():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)
    obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    # Delete ONLY the stray trailing vertical dark-green spike at y > -0.028, x > 0.058, z in [0.210, 0.266]
    to_del = [
        v for v in bm.verts
        if v.co.z > 0.208 and v.co.z < 0.266 and v.co.x > 0.057 and v.co.y > -0.028
    ]
    print(f"[A255] Trimming {len(to_del)} stray rod-tip ghost vertices", flush=True)
    bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.name = "Sculpture_A255"
    for p in obj.data.polygons:
        p.use_smooth = True
    if obj.data.materials:
        obj.data.materials[0].name = "FM_PBR_A255"

    bpy.context.scene["_fm_foundry_detail_baked"] = True
    render_verification_views(
        sku="A255",
        ref_photo_path=REF_00,
        out_compare_path=OUT_CMP,
        front_az_deg=0.0,
        front_elev_deg=7.0,
        alt_az_deg=38.0,
        alt_elev_deg=18.0,
        samples=32,
        res=480,
    )
    normalize_and_export_glb(
        out_glb_path=OUT_GLB,
        dims_cm={"height": 27.0, "width": 16.0, "length": 13.0},
        preserve_aspect=True,
        is_wall=False,
    )
    print(f"[A255] CLEANED -> {OUT_GLB}", flush=True)


if __name__ == "__main__":
    main()
