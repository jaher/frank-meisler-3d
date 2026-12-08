"""
Blender model builder for WA-003: CONCRETE JERUSALEM SPHERE -Print (FL)
Catalog dimensions: H 47.0 x W 47.0 x L 4.0 cm (wall-mounted).
Matches WA-003/00.jpg..03.jpg:
- Frameless 47x47 cm brushed aluminum metal sheet (~3.5 mm thick) with crisp micro-bevel
- High-resolution metallic art print on front face with realistic sheen & micro-bump
- Authentic recessed brushed-aluminum rear floating mounting sub-frame (total depth 4.0 cm)
"""

import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector

from blender.lib.materials import get_material_palette, make_photo_print_metal_material
from blender.lib.mesh_utils import reset_scene, new_mesh_obj, make_beveled_box, join_objects
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_DIR = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/jerusalem/WA-003"
OUT_CMP = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/jerusalem/WA-003.png"
OUT_GLB = "/workspace/models/jerusalem/WA-003.glb"
DIMS_CM = {"height": 47.0, "width": 47.0, "length": 4.0}


def build():
    reset_scene()
    mats = get_material_palette()
    print_mat = make_photo_print_metal_material("FM_WA003_Print", os.path.join(REF_DIR, "00.jpg"))
    alu = mats["aluminum"]

    W = 0.470
    H = 0.470
    plate_t = 0.004
    frame_d = 0.036  # plate_t + frame_d = 0.040 m (exact 4.0 cm catalog length!)

    objs = []

    # 1. Brushed aluminum backing plate (0.47 x 0.47 x 0.004 m) with front (-Y) print face
    bm = bmesh.new()
    hw, hh = W * 0.5, H * 0.5
    y_front = -0.020
    y_back = y_front + plate_t
    v0 = bm.verts.new((-hw, y_front, 0.0))
    v1 = bm.verts.new((hw, y_front, 0.0))
    v2 = bm.verts.new((hw, y_front, H))
    v3 = bm.verts.new((-hw, y_front, H))
    v4 = bm.verts.new((-hw, y_back, 0.0))
    v5 = bm.verts.new((hw, y_back, 0.0))
    v6 = bm.verts.new((hw, y_back, H))
    v7 = bm.verts.new((-hw, y_back, H))

    f_front = bm.faces.new((v0, v1, v2, v3))
    f_front.material_index = 0
    for verts in [(v5, v4, v7, v6), (v4, v0, v3, v7), (v1, v5, v6, v2), (v3, v2, v6, v7), (v4, v5, v1, v0)]:
        f = bm.faces.new(verts)
        f.material_index = 1

    uv = bm.loops.layers.uv.verify()
    for loop, uv_co in zip(f_front.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv].uv = uv_co
    for f in bm.faces:
        if f != f_front:
            for loop in f.loops:
                loop[uv].uv = (0.1, 0.1)

    plate = new_mesh_obj("WA003_Plate", bm, mat=[print_mat, alu], smooth=False, box_uv_scale=None)
    objs.append(plate)

    # 2. Rear recessed brushed aluminum floating subframe matching WA-003/03.jpg
    sub_w = 0.27
    sub_h = 0.35
    rail_t = 0.022
    sub_cy = y_back + frame_d * 0.5
    sub_cz = H * 0.5
    # 4 perimeter rails (top, bottom, left, right)
    objs.append(make_beveled_box("SubTop", (sub_w, frame_d, rail_t), (0, sub_cy, sub_cz + sub_h * 0.5 - rail_t * 0.5), bevel=0.001, mat=alu))
    objs.append(make_beveled_box("SubBot", (sub_w, frame_d, rail_t), (0, sub_cy, sub_cz - sub_h * 0.5 + rail_t * 0.5), bevel=0.001, mat=alu))
    objs.append(make_beveled_box("SubL", (rail_t, frame_d, sub_h - rail_t * 2), (-sub_w * 0.5 + rail_t * 0.5, sub_cy, sub_cz), bevel=0.001, mat=alu))
    objs.append(make_beveled_box("SubR", (rail_t, frame_d, sub_h - rail_t * 2), (sub_w * 0.5 - rail_t * 0.5, sub_cy, sub_cz), bevel=0.001, mat=alu))

    join_objects(objs, name="WA003_ConcreteJerusalemPrint")

    render_verification_views(
        "WA-003", os.path.join(REF_DIR, "00.jpg"), OUT_CMP,
        front_az_deg=0.0, front_elev_deg=0.0,
        alt_az_deg=142.0, alt_elev_deg=14.0,
        samples=24, res=512, dist_mult=2.25
    )
    normalize_and_export_glb(OUT_GLB, DIMS_CM, preserve_aspect=True, is_wall=True)


if __name__ == "__main__":
    build()
