#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuilds for `animals` (5 High-Impact Plinth & Cleanup Heroes):
  1. D490 (Stalking Bronze Tiger on Verde-Alpi Green Marble):
     - Preserves sculpted bronze/gold stalking tiger cleanly above z >= 0.0258.
     - Replaces pale minty-white cloudy plastic base with a razor-crisp CAD beveled rich
       deep-emerald Verde-Alpi veined marble plinth + crisp floating 24K gold signature!
  2. D315 (Rearing Silver Horse on 2-Tier Black Granite Swivel Plinth):
     - Preserves sculpted rearing silver stallion cleanly above z >= 0.0475.
     - Replaces lumpy faceted creased slab with a razor-crisp CAD 2-tier beveled jet-black
       Nero Assoluto granite plinth + cylindrical swivel base puck + crisp 24K gold signature!
  3. P050B (Dark Oxidized Lion on Black Granite Plinth):
     - Preserves sculpted dark-patinated lion cleanly above z >= 0.0252.
     - Eliminates jagged white sawtooth bottom rim & blurry plinth with a crisp beveled
       Nero Assoluto granite plinth + floating 24K gold Frank Meisler signature!
  4. P060B (Dark Oxidized Dog & Silver Ball on Black Granite Plinth):
     - Preserves sculpted dog, gold collar & silver ball cleanly above z >= 0.0256.
     - Replaces rounded grey-black slab & blurry signature with a crisp beveled Nero Assoluto
       granite plinth + floating 24K gold Frank Meisler signature!
  5. P710 (Silver/Gold Fly on Black Granite Cube):
     - Removes tiny floating leg-tip debris specks resting on top of the black granite cube
       and upgrades the gold signature alpha cutoff so zero faint background rectangle shows!
"""

import importlib.util
import math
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
from blender.lib.mesh_utils import join_objects, make_beveled_box, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_veined_marble_mat = _mod_rs.make_veined_marble_mat

ORIG_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch"
NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/animals")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/animals")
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


def make_crisp_gold_sig_quad(sku, width, cx, cz, y_front):
    """Floating 24K gold Frank Meisler cursive signature with tight alpha cutoff (ZERO faint box halo!)."""
    sig_src = "/workspace/meisler-nanobanana/P050-enhanced_photo.png"
    im = Image.open(sig_src).convert("RGB")
    W, H = im.size
    arr = np.array(im, dtype=np.float32)
    ry0, ry1 = int(H * 0.72), int(H * 0.89)
    rx0, rx1 = int(W * 0.52), int(W * 0.80)
    sub = arr[ry0:ry1, rx0:rx1]
    gold = (sub[:, :, 0] > sub[:, :, 2] + 35) & (sub[:, :, 0] > 110)
    ys, xs = np.where(gold)
    pad_x = max(12, int((xs.max() - xs.min()) * 0.10))
    pad_y = max(8, int((ys.max() - ys.min()) * 0.18))
    crop = im.crop((
        max(0, rx0 + int(xs.min()) - pad_x), max(0, ry0 + int(ys.min()) - pad_y),
        min(W, rx0 + int(xs.max()) + pad_x), min(H, ry0 + int(ys.max()) + pad_y),
    )).resize((512, 160), Image.LANCZOS)
    c_arr = np.array(crop, dtype=np.float32) / 255.0
    # Strict chromatic gold score so dark granite background is strictly alpha=0.0!
    gold_score = np.maximum(c_arr[:, :, 0] - c_arr[:, :, 2], (c_arr[:, :, 0] + c_arr[:, :, 1]) * 0.5 - 0.42)
    alpha = np.clip((gold_score - 0.19) / 0.13, 0.0, 1.0)
    alpha = np.where(alpha < 0.08, 0.0, alpha)
    gold_rgb = np.stack([
        np.clip(c_arr[:, :, 0] * 1.15 + 0.14, 0.68, 0.98),
        np.clip(c_arr[:, :, 1] * 1.08 + 0.09, 0.50, 0.84),
        np.clip(c_arr[:, :, 2] * 0.85 + 0.02, 0.16, 0.40),
    ], axis=-1)
    rgba = np.concatenate([gold_rgb, alpha[:, :, None]], axis=-1)
    sig_im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    c_img = _load_packed_image(f"tex_{sku}_sig_rgba", sig_im, "sRGB", use_jpeg=False)

    mat = bpy.data.materials.new(name=f"FM_{sku}_GoldSig")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = c_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.18
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"

    h = width * (160.0 / 512.0)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((cx - width * 0.5, y_front, cz - h * 0.5))
    v1 = bm.verts.new((cx + width * 0.5, y_front, cz - h * 0.5))
    v2 = bm.verts.new((cx + width * 0.5, y_front, cz + h * 0.5))
    v3 = bm.verts.new((cx - width * 0.5, y_front, cz + h * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_l].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(f"{sku}_GoldSig", bm, mat=mat, smooth=False, box_uv_scale=None)


def get_ref(sku):
    p = os.path.join(NB3_DIR, f"{sku}-enhanced_photo.png")
    if os.path.exists(p):
        return p
    for ext in ("jpg", "png"):
        c = os.path.join(ORIG_SCRATCH, f"refs/animals/{sku}/00.{ext}")
        if os.path.exists(c):
            return c
    return p


def build_d490():
    """D490 (Stalking Bronze Tiger): Replace cloudy minty slab with deep emerald Verde-Alpi veined marble + gold signature."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/D490.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0258]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    # Deep rich emerald-forest Verde-Alpi veined marble matching real D490 photo!
    mat_verde = make_veined_marble_mat(
        "FM_D490_VerdeAlpiMarble",
        base_rgb=(0.075, 0.255, 0.175),
        vein_dark_rgb=(0.020, 0.088, 0.058),
        vein_white_rgb=(0.64, 0.74, 0.68),
        seed=490,
        white_vein_gain=0.36,
    )
    parts = [sculpt]
    # Crisp beveled rectangular Verde-Alpi marble plinth centered under tiger paws (cx=-0.020)!
    parts.append(make_beveled_box("D490_VerdePlinth", (0.324, 0.194, 0.0266), (-0.020, 0.0, 0.0133), bevel=0.0018, mat=mat_verde))
    # Crisp floating 24K gold Frank Meisler signature on front-left vertical marble face (y = -0.0970)!
    parts.append(make_crisp_gold_sig_quad("D490", width=0.044, cx=-0.125, cz=0.0132, y_front=-0.0982))

    unify_uvs(parts)
    join_objects(parts, name="FM_D490")
    render_verification_views("D490", get_ref("D490"), os.path.join(OUT_CMP, "D490_pass4_after.png"), front_az_deg=0.0, front_elev_deg=9.0, alt_az_deg=34.0, alt_elev_deg=17.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "D490.glb"), {"height": 20.0, "width": 36.0, "length": 19.5}, preserve_aspect=True)
    print("[D490] Stalking Tiger Verde-Alpi marble hybrid DONE!", flush=True)


def build_d315():
    """D315 (Rearing Silver Horse): Replace creased slab with crisp 2-tier Nero Assoluto granite + swivel puck + gold signature."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/D315.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0474]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_D315_NeroAssoluto")
    parts = [sculpt]
    cx = -0.015
    # 1. Recessed circular swivel disc at bottom (z=[0.000, 0.0075]) matching real D315 photo!
    bm_sw = bmesh.new()
    bmesh.ops.create_cone(bm_sw, cap_ends=True, segments=48, radius1=0.036, radius2=0.036, depth=0.0080,
                          matrix=Matrix.Translation((cx, 0.0, 0.0040)))
    bmesh.ops.recalc_face_normals(bm_sw, faces=bm_sw.faces)
    parts.append(new_mesh_obj("D315_SwivelFoot", bm_sw, mat=mat_granite, smooth=True, box_uv_scale=12.0))
    # 2. Lower rectangular Nero Assoluto granite block (z=[0.0075, 0.0410])
    parts.append(make_beveled_box("D315_GraniteLower", (0.172, 0.088, 0.0340), (cx, 0.0, 0.0245), bevel=0.0014, mat=mat_granite))
    # 3. Crisp stepped upper beveled granite cap (z=[0.0405, 0.0482]) matching the real 2-tier step!
    parts.append(make_beveled_box("D315_GraniteUpper", (0.162, 0.078, 0.0080), (cx, 0.0, 0.0445), bevel=0.0012, mat=mat_granite))
    # 4. Crisp floating 24K gold Frank Meisler signature on front-left vertical face (y = -0.0440)!
    parts.append(make_crisp_gold_sig_quad("D315", width=0.034, cx=-0.064, cz=0.0235, y_front=-0.0452))

    unify_uvs(parts)
    join_objects(parts, name="FM_D315")
    render_verification_views("D315", get_ref("D315"), os.path.join(OUT_CMP, "D315_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "D315.glb"), {"height": 19.0, "width": 20.0, "length": 9.0}, preserve_aspect=True)
    print("[D315] Rearing Silver Horse 2-tier Nero Assoluto swivel plinth DONE!", flush=True)


def build_p050b():
    """P050B (Dark Lion): Replace sawtooth-edged blurry base with crisp beveled Nero Assoluto granite + gold signature."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/P050B.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0252]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_P050B_NeroAssoluto")
    parts = [sculpt]
    parts.append(make_beveled_box("P050B_GranitePlinth", (0.092, 0.064, 0.0258), (-0.001, 0.0, 0.0129), bevel=0.0013, mat=mat_granite))
    parts.append(make_crisp_gold_sig_quad("P050B", width=0.030, cx=0.004, cz=0.0128, y_front=-0.0330))

    unify_uvs(parts)
    join_objects(parts, name="FM_P050B")
    render_verification_views("P050B", get_ref("P050B"), os.path.join(OUT_CMP, "P050B_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "P050B.glb"), {"height": 8.0, "width": 9.5, "length": 6.5}, preserve_aspect=True)
    print("[P050B] Dark Lion Nero Assoluto granite plinth DONE!", flush=True)


def build_p060b():
    """P060B (Dark Dog & Silver Ball): Replace rounded grey slab with crisp beveled Nero Assoluto granite + gold signature."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/P060B.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0256]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_P060B_NeroAssoluto")
    parts = [sculpt]
    parts.append(make_beveled_box("P060B_GranitePlinth", (0.090, 0.064, 0.0262), (-0.004, 0.0, 0.0131), bevel=0.0013, mat=mat_granite))
    parts.append(make_crisp_gold_sig_quad("P060B", width=0.030, cx=-0.002, cz=0.0130, y_front=-0.0330))

    unify_uvs(parts)
    join_objects(parts, name="FM_P060B")
    render_verification_views("P060B", get_ref("P060B"), os.path.join(OUT_CMP, "P060B_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "P060B.glb"), {"height": 9.0, "width": 9.8, "length": 6.4}, preserve_aspect=True)
    print("[P060B] Dark Dog & Ball Nero Assoluto granite plinth DONE!", flush=True)


def clean_p710():
    """P710 (Fly on Black Granite Cube): Remove floating white debris specks on cube top & sharpen gold signature alpha!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/P710.glb")
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # 1. Remove old signature quad (slot 2) so we replace it with tighter-alpha crisp gold signature!
    old_sig_faces = [f for f in bm.faces if f.material_index == 2]
    sig_verts = [v for f in old_sig_faces for v in f.verts]
    sig_w = max(v.co.x for v in sig_verts) - min(v.co.x for v in sig_verts)
    sig_y = min(v.co.y for v in sig_verts)
    sig_z = 0.5 * (min(v.co.z for v in sig_verts) + max(v.co.z for v in sig_verts))
    bmesh.ops.delete(bm, geom=old_sig_faces, context="FACES")

    # 2. Clean ONLY tiny stray scraps resting flat on the granite top (z < 0.0218 & radius > 0.0055,
    #    well away from the fly's body and legs!). Never touch unwelded UV seam patches on the fly!
    debris = [
        v for v in bm.verts
        if any(f.material_index == 0 for f in v.link_faces)
        and v.co.z < 0.0218
        and math.hypot(v.co.x, v.co.y) > 0.0060
    ]
    if debris:
        bmesh.ops.delete(bm, geom=debris, context="VERTS")
        print(f"[P710] Cleaned {len(debris)} plinth-surface debris verts!", flush=True)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    parts = [obj, make_crisp_gold_sig_quad("P710", width=sig_w, cx=0.0, cz=sig_z, y_front=sig_y)]
    unify_uvs(parts)
    join_objects(parts, name="FM_P710")
    render_verification_views("P710", get_ref("P710"), os.path.join(OUT_CMP, "P710_pass4_after.png"), front_az_deg=0.0, front_elev_deg=12.0, alt_az_deg=34.0, alt_elev_deg=20.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "P710.glb"), {"height": 4.2, "width": 6.1, "length": 6.2}, preserve_aspect=True)
    print("[P710] Cleaned floating specks & crisp halo-free gold signature DONE!", flush=True)


def build_d140():
    """D140 (Silver & Gold Owl): Replace scratched blurry grey plinth (z < 0.0355) with crisp Nero Assoluto granite + gold sig."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/animals/D140.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0355]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_D140_NeroAssoluto")
    parts = [sculpt]
    cx, cy = 0.0095, -0.0249
    parts.append(make_beveled_box("D140_GranitePlinth", (0.110, 0.112, 0.0362), (cx, cy, 0.0181), bevel=0.0016, mat=mat_granite))
    parts.append(make_crisp_gold_sig_quad("D140", width=0.034, cx=cx, cz=0.0180, y_front=cy - 0.0560 - 0.0012))

    unify_uvs(parts)
    join_objects(parts, name="FM_D140")
    render_verification_views("D140", get_ref("D140"), os.path.join(OUT_CMP, "D140_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "D140.glb"), {"height": 24.0, "width": 12.8, "length": 16.0}, preserve_aspect=True)
    print("[D140] Silver & Gold Owl Nero Assoluto granite plinth DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in [("D490", build_d490), ("D315", build_d315), ("P050B", build_p050b), ("P060B", build_p060b), ("P710", clean_p710), ("D140", build_d140)]:
        if not only or sku in only:
            fn()
