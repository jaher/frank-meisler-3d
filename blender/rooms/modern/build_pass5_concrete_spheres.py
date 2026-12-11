#!/usr/bin/env python3
"""
Pass 5 Deep Likeness Hybrid Rebuilds for `modern` Concrete Jerusalem Spheres:
  1. MM-003 (Concrete Jerusalem Sphere on 3-Tier Hexagonal Granite Pedestal, H=40 cm):
     - Preserves the sculpted concrete architectural cityscape sphere cleanly above z >= 0.166.
     - Calibrates its washed-out pale-grey plastic material to authentic deep dark architectural
       charcoal concrete (matte mineral grain, roughness=0.80, metallic=0.02, crisp dark crevices!).
     - Replaces the lumpy blotchy light-grey AI pedestal (z < 0.166) with a razor-crisp CAD
       3-tier beveled jet-black Nero Assoluto hexagonal granite pedestal + turned 24K gold
       swivel neck collar matching MM-003-enhanced_photo.png!
  2. MM-001 (Concrete Jerusalem Sphere, H=20 cm):
     - Eliminates the unnatural cyan-blue reflection ring along the bottom edge (desaturating
       cool blue chroma back into warm mineral architectural concrete) and calibrates PBR
       roughness/metallic to authentic matte hand-cast concrete (roughness=0.84, metallic=0.02)!
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat

_spec_jr = importlib.util.spec_from_file_location(
    "build_jerusalem_spheres_hybrid",
    "/workspace/blender/rooms/jerusalem/build_jerusalem_spheres_hybrid.py",
)
_mod_jr = importlib.util.module_from_spec(_spec_jr)
_spec_jr.loader.exec_module(_mod_jr)
make_beveled_hex_tier = _mod_jr.make_beveled_hex_tier
make_brass_mat = _mod_jr.make_brass_mat

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/modern")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/modern")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def find_base_color_image(mat):
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not bsdf:
        return None, bsdf
    visited = set()
    stack = [bsdf.inputs["Base Color"]]
    while stack:
        sock = stack.pop()
        for lnk in sock.links:
            nd = lnk.from_node
            if nd in visited:
                continue
            visited.add(nd)
            if nd.type == "TEX_IMAGE" and nd.image:
                return nd.image, bsdf
            for inp in nd.inputs:
                if inp.is_linked:
                    stack.append(inp)
    return None, bsdf


def calibrate_concrete_material(obj, sku, target_val_scale=0.58, target_val_bias=-0.04, roughness_val=0.82):
    """Calibrate architectural cast-concrete texture (deepen dark charcoal OR neutralize blue rim cast, matte stone PBR)."""
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        img, bsdf = find_base_color_image(mat)
        if not img or not bsdf:
            continue
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
        rgb = np.clip(px[:, :, :3], 0.0, 1.0)
        luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

        # Neutralize unnatural cool-blue cast (e.g. MM-001 studio reflection ring) while keeping warm mineral stone subtlety
        warm_neutral = np.stack([luma * 1.01, luma * 1.00, luma * 0.96], axis=-1)
        blue_excess = np.clip((rgb[:, :, 2] - rgb[:, :, 0] - 0.025) / 0.06, 0.0, 1.0)
        rgb_clean = rgb * (1.0 - blue_excess[:, :, None]) + warm_neutral * blue_excess[:, :, None]

        # Also pull overall saturation down gently toward natural cast mineral concrete + apply tonal curve
        luma2 = 0.299 * rgb_clean[:, :, 0] + 0.587 * rgb_clean[:, :, 1] + 0.114 * rgb_clean[:, :, 2]
        neutral2 = np.stack([luma2 * 1.01, luma2 * 1.00, luma2 * 0.97], axis=-1)
        rgb_stone = rgb_clean * 0.35 + neutral2 * 0.65
        rgb_out = np.clip(np.power(np.clip(rgb_stone, 1e-4, 1.0), 1.25) * target_val_scale + target_val_bias, 0.025, 0.88)

        px[:, :, :3] = rgb_out
        img.pixels[:] = px.ravel()
        img.pack()

        nt = mat.node_tree
        for sock_name in ("Metallic", "Roughness"):
            for lnk in list(bsdf.inputs[sock_name].links):
                nt.links.remove(lnk)
        bsdf.inputs["Metallic"].default_value = 0.02
        # Micro-varied matte mineral concrete roughness map (never flat!)
        rgh_map = np.clip(roughness_val + (0.5 - luma2) * 0.18, 0.66, 0.96)
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = _load_packed_image(f"tex_{sku}_rgh", Image.fromarray((rgh_map * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True)
        nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.0


def build_mm003():
    """Rebuild MM-003: Deep dark charcoal concrete sphere + CAD 3-tier Nero Assoluto hex pedestal + 24K gold swivel collar."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/modern/MM-003.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Remove lumpy pale-grey AI pedestal cleanly (z < 0.166), preserving the sculpted architectural concrete sphere!
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.166]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    cx_s, cy_s = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys))
    for v in bm.verts:
        v.co.x -= cx_s
        v.co.y -= cy_s
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Deepen sphere albedo into authentic dark architectural charcoal concrete matching MM-003 photo!
    calibrate_concrete_material(sculpt, "MM-003", target_val_scale=0.52, target_val_bias=-0.02, roughness_val=0.82)

    mat_granite = make_black_granite_mat("FM_MM003_NeroAssoluto")
    mat_gold = make_brass_mat("FM_MM003_GoldCollar", rgb=(0.84, 0.67, 0.28), roughness=0.20, seed=303)

    parts = [sculpt]
    # Exact 3-tier beveled hexagonal jet-black Nero Assoluto granite pedestal matching MM-003 real photo!
    parts.append(make_beveled_hex_tier("MM003_HexBase1", 0.106, 0.000, 0.052, mat_granite, bevel=0.0018))
    parts.append(make_beveled_hex_tier("MM003_HexBase2", 0.084, 0.050, 0.095, mat_granite, bevel=0.0016))
    parts.append(make_beveled_hex_tier("MM003_HexNeck",  0.043, 0.093, 0.145, mat_granite, bevel=0.0014))

    # Turned 24K gold swivel collar & stem seating sphere cleanly on top of the hex granite neck (z=[0.144, 0.172])!
    bm_c = bmesh.new()
    bmesh.ops.create_cone(bm_c, cap_ends=True, segments=48, radius1=0.021, radius2=0.017, depth=0.014,
                          matrix=Matrix.Translation((0.0, 0.0, 0.151)))
    bmesh.ops.create_cone(bm_c, cap_ends=True, segments=48, radius1=0.013, radius2=0.018, depth=0.016,
                          matrix=Matrix.Translation((0.0, 0.0, 0.164)))
    bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
    parts.append(new_mesh_obj("MM003_GoldSwivelCollar", bm_c, mat=mat_gold, smooth=True, box_uv_scale=24.0))

    unify_uvs(parts)
    join_objects(parts, name="FM_MM-003")

    render_verification_views(
        "MM-003", os.path.join(NB3_DIR, "MM-003-enhanced_photo.png"),
        os.path.join(OUT_CMP, "MM-003_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, "MM-003.glb"), {"height": 40.0, "width": 22.0, "length": 22.0}, preserve_aspect=True)
    print("[MM-003] Concrete Jerusalem sphere + Nero Assoluto 3-tier hex pedestal + gold collar DONE!", flush=True)


def build_mm001():
    """Polish MM-001: Remove blue-cyan bottom studio reflection ring & calibrate authentic matte architectural concrete PBR."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/modern/MM-001.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    calibrate_concrete_material(obj, "MM-001", target_val_scale=0.92, target_val_bias=0.00, roughness_val=0.84)

    render_verification_views(
        "MM-001", os.path.join(NB3_DIR, "MM-001-enhanced_photo.png"),
        os.path.join(OUT_CMP, "MM-001_pass5_after.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0,
        samples=32, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, "MM-001.glb"), {"height": 20.0, "width": 21.4, "length": 21.3}, preserve_aspect=True)
    print("[MM-001] Concrete Jerusalem sphere blue-cast removal & matte concrete PBR DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    if not only or "MM-003" in only:
        build_mm003()
    if not only or "MM-001" in only:
        build_mm001()
