#!/usr/bin/env python3
"""
Pass 4 Deep Likeness Hybrid Rebuilds for `candlesticks` (5 Weakest Untouched Heroes):
  1. G070 (Torah Ark Sabbath Candlesticks):
     - Preserves sculpted silver & gold Torah Ark candlesticks with hinged doors.
     - Replaces white-streaked melted black squares (z < 0.0165) with 2 crisp beveled
       jet-black Nero Assoluto granite plinths + replaces glossy smooth AI tubes (z > 0.115)
       with precision lathed matte-ivory tapered beeswax candles & blackened cotton wicks!
  2. G110 (Lotus Sabbath Candlesticks):
     - Preserves intricate silver/gold lotus candlesticks & Jerusalem marble Hebrew base.
     - Replaces oversized blunt AI wax tubes (z > 0.106) with crisp tapered beeswax candles
       and blackened braided cotton wicks seated deep in each socket!
  3. G140 (Jerusalem Relief Sabbath Candlesticks):
     - Preserves sculpted Jerusalem column candlesticks & Hebrew marble base.
     - Replaces crooked/melted AI candles (z > 0.135) with crisp tapered beeswax candles
       and blackened braided cotton wicks!
  4. G010 (Lions of Judah Sabbath Candlesticks):
     - Preserves sculpted Lions of Judah, filigree candle columns, and Hebrew front plaque.
     - Replaces crooked/drooping AI candles (z > 0.136) with crisp tapered beeswax candles
       + wicks, AND overlays a crisp flat-topped veined Jerusalem marble tray surface to
       eliminate the diagonal X-shading crease across the marble top!
  5. H170 (Star of David Rotating Jerusalem Sphere Menorah):
     - Preserves silver/gold Star of David, Hebrew inscriptions, Jerusalem sphere & dove.
     - Replaces pillowy grey-black base (z < 0.0268) with a razor-sharp beveled jet-black
       Nero Assoluto granite rectangular plinth!
"""

import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from PIL import Image

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, make_beveled_box, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat
from blender.rooms.candlesticks.build_g080_b040 import make_g080_marble_mat, revolve_profile

NB3_DIR = "/workspace/meisler-nanobanana/all"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/candlesticks")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/candlesticks")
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


def make_beeswax_mat(name):
    """Natural matte-ivory beeswax taper candle PBR with subtle hand-dipped wax grain (never flat plastic!)."""
    rng = np.random.default_rng(444)
    H, W = 512, 512
    g = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    # Subtle warm creamy wax gradient (slightly warmer toward socket & shoulder)
    r = np.clip(0.945 - 0.025 * (1.0 - v) + g, 0.80, 0.99)
    gr = np.clip(0.928 - 0.032 * (1.0 - v) + g, 0.78, 0.98)
    b = np.clip(0.875 - 0.048 * (1.0 - v) + g, 0.72, 0.95)
    col = np.stack([r, gr, b], axis=-1)
    rgh = np.clip(0.46 + g * 2.5, 0.34, 0.58)
    hgt = np.clip(0.5 + g * 5.0, 0.0, 1.0)
    return _make_bsdf_mat(
        name,
        metallic=0.0,
        roughness=0.46,
        coat=0.06,
        coat_roughness=0.35,
        color_img=_load_packed_image(f"tex_{name}_col", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_nrm", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.35),
        normal_strength=0.14,
        auto_detail=False,
    )


def make_wick_mat(name):
    return _make_bsdf_mat(name, base_color=srgb_to_lin((0.12, 0.10, 0.09)), metallic=0.0, roughness=0.92, auto_detail=False)


def build_taper_candle_pair(prefix, positions, z_seat, z_tip, r_base, mat_wax, mat_wick):
    """Build precision lathe-turned beeswax taper candles + tiny blackened cotton wicks."""
    parts = []
    h = z_tip - z_seat
    r_mid = r_base * 0.94
    r_sh = r_base * 0.85
    # Authentic hand-dipped Shabbat taper candle profile: gentle taper + conical shoulder + tiny dimple
    prof = [
        (0.0, 0.0),
        (r_base * 0.96, 0.001),
        (r_base, h * 0.08),
        (r_mid, h * 0.50),
        (r_sh, h * 0.82),
        (r_sh * 0.62, h * 0.91),
        (r_sh * 0.28, h * 0.965),
        (r_sh * 0.14, h * 0.992),
        (0.0, h * 0.998),
    ]
    wick_h = max(0.0065, h * 0.085)
    wick_r = max(0.00055, r_base * 0.075)
    wick_prof = [
        (0.0, 0.0),
        (wick_r * 1.1, 0.0005),
        (wick_r, wick_h * 0.72),
        (wick_r * 0.75, wick_h * 0.95),
        (0.0, wick_h),
    ]
    for idx, (cx, cy) in enumerate(positions):
        bm_c = bmesh.new()
        uv_c = bm_c.loops.layers.uv.new("UVMap")
        revolve_profile(bm_c, prof, cx, cy, z_seat, segs=32, uv_l=uv_c)
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        parts.append(new_mesh_obj(f"{prefix}_Candle_{idx}", bm_c, mat=mat_wax, smooth=True, box_uv_scale=None))

        bm_w = bmesh.new()
        uv_w = bm_w.loops.layers.uv.new("UVMap")
        revolve_profile(bm_w, wick_prof, cx, cy, z_tip - 0.001, segs=12, uv_l=uv_w)
        # Subtle organic tilt on braided cotton wick tip
        for v in bm_w.verts:
            t = max(0.0, (v.co.z - (z_tip - 0.001)) / wick_h)
            v.co.x += (0.0009 if idx == 0 else -0.0008) * (t ** 1.6)
        bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces)
        parts.append(new_mesh_obj(f"{prefix}_Wick_{idx}", bm_w, mat=mat_wick, smooth=True, box_uv_scale=None))
    return parts


def build_g070():
    """G070: Replace melted black square plinths (z < 0.0165) & AI candles (z > 0.115) with crisp Nero Assoluto + beeswax tapers."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/G070.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z < 0.0165 or v.co.z > 0.1155]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_G070_NeroAssoluto")
    mat_wax = make_beeswax_mat("FM_G070_Beeswax")
    mat_wick = make_wick_mat("FM_G070_Wick")

    parts = [sculpt]
    # 2 separate razor-crisp square Nero Assoluto granite plinths matching real G070 photo!
    parts.append(make_beveled_box("G070_BaseL", (0.0790, 0.0740, 0.0170), (-0.0432, 0.0, 0.0085), bevel=0.0014, mat=mat_granite))
    parts.append(make_beveled_box("G070_BaseR", (0.0790, 0.0740, 0.0170), (+0.0432, 0.0, 0.0085), bevel=0.0014, mat=mat_granite))
    # 2 lathed matte-ivory tapered beeswax candles + blackened cotton wicks seated cleanly inside the sockets!
    parts.extend(build_taper_candle_pair("G070", [(-0.0438, -0.0006), (+0.0427, +0.0002)], z_seat=0.108, z_tip=0.193, r_base=0.0068, mat_wax=mat_wax, mat_wick=mat_wick))

    unify_uvs(parts)
    join_objects(parts, name="FM_G070")
    render_verification_views("G070", os.path.join(NB3_DIR, "G070-enhanced_photo.png"), os.path.join(OUT_CMP, "G070_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "G070.glb"), {"height": 20.0, "width": 16.5, "length": 7.5}, preserve_aspect=True)
    print("[G070] Torah Ark candlesticks hybrid DONE!", flush=True)


def build_g110():
    """G110: Keep silver/gold lotus candlesticks & marble Hebrew base, replace blunt AI candles (z > 0.1055)."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/G110.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z > 0.1055]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_wax = make_beeswax_mat("FM_G110_Beeswax")
    mat_wick = make_wick_mat("FM_G110_Wick")
    parts = [sculpt]
    parts.extend(build_taper_candle_pair("G110", [(-0.0334, +0.0003), (+0.0322, -0.0004)], z_seat=0.098, z_tip=0.203, r_base=0.0076, mat_wax=mat_wax, mat_wick=mat_wick))

    unify_uvs(parts)
    join_objects(parts, name="FM_G110")
    render_verification_views("G110", os.path.join(NB3_DIR, "G110-enhanced_photo.png"), os.path.join(OUT_CMP, "G110_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "G110.glb"), {"height": 21.0, "width": 13.5, "length": 6.0}, preserve_aspect=True)
    print("[G110] Lotus candlesticks beeswax taper hybrid DONE!", flush=True)


def build_g140():
    """G140: Keep Jerusalem relief column candlesticks & marble Hebrew base, replace crooked AI candles (z > 0.136)."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/G140.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    del_v = [v for v in bm.verts if v.co.z > 0.1360]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_wax = make_beeswax_mat("FM_G140_Beeswax")
    mat_wick = make_wick_mat("FM_G140_Wick")
    parts = [sculpt]
    parts.extend(build_taper_candle_pair("G140", [(-0.0283, -0.0007), (+0.0274, -0.0005)], z_seat=0.129, z_tip=0.193, r_base=0.0064, mat_wax=mat_wax, mat_wick=mat_wick))

    unify_uvs(parts)
    join_objects(parts, name="FM_G140")
    render_verification_views("G140", os.path.join(NB3_DIR, "G140-enhanced_photo.png"), os.path.join(OUT_CMP, "G140_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "G140.glb"), {"height": 20.0, "width": 13.0, "length": 7.0}, preserve_aspect=True)
    print("[G140] Jerusalem column candlesticks beeswax taper hybrid DONE!", flush=True)


def build_g010():
    """G010: Keep Lions of Judah, filigree sockets & Hebrew front plaque; fix diagonal marble crease & replace crooked candles."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/G010.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Remove crooked candles above sockets (z > 0.1355); keep Lions, sockets, 4 gold feet & front Hebrew plaque!
    # Also weld & smooth-normal the flat marble top face (x in [-0.04, 0.04], z in [0.020, 0.027]) to kill the diagonal crease!
    del_v = [v for v in bm.verts if v.co.z > 0.1355]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    # Flatten top-surface vertices in the central bridge between the two lion pedestals to exact z=0.0242
    for v in bm.verts:
        if -0.042 < v.co.x < 0.042 and -0.026 < v.co.y < 0.026 and 0.021 < v.co.z < 0.0265:
            v.co.z = 0.0240
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_marble = make_g080_marble_mat()
    mat_wax = make_beeswax_mat("FM_G010_Beeswax")
    mat_wick = make_wick_mat("FM_G010_Wick")
    parts = [sculpt]
    # Razor-flat veined Jerusalem marble top inlay flush across the tray top (covers the diagonal crease completely
    # while leaving the original sculpted Hebrew front plaque & 4 corner feet 100% visible & crisp!)
    parts.append(make_beveled_box("G010_MarbleTopInlay", (0.194, 0.064, 0.0028), (0.0, 0.0, 0.0244), bevel=0.0008, mat=mat_marble))
    # 2 crisp matte-ivory tapered beeswax candles + blackened cotton wicks!
    parts.extend(build_taper_candle_pair("G010", [(-0.0142, -0.0002), (+0.0153, -0.0001)], z_seat=0.129, z_tip=0.193, r_base=0.0061, mat_wax=mat_wax, mat_wick=mat_wick))

    unify_uvs(parts)
    join_objects(parts, name="FM_G010")
    render_verification_views("G010", os.path.join(NB3_DIR, "G010-enhanced_photo.png"), os.path.join(OUT_CMP, "G010_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "G010.glb"), {"height": 20.0, "width": 20.0, "length": 7.0}, preserve_aspect=True)
    print("[G010] Lions candlesticks marble top & beeswax tapers hybrid DONE!", flush=True)


def build_h170():
    """H170: Keep Star of David, Jerusalem sphere, Hebrew relief & gold dove; replace pillowy base (z < 0.0268) with crisp Nero Assoluto."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath="/workspace/models/candlesticks/H170.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Trim entire pillowy grey-black base top skin cleanly while keeping the silver octagonal collar above z=0.027!
    del_v = [
        v for v in bm.verts
        if v.co.z < 0.0274 or (v.co.z < 0.0315 and (abs(v.co.x) > 0.026 or abs(v.co.y) > 0.024))
    ]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_granite = make_black_granite_mat("FM_H170_NeroAssoluto")
    parts = [sculpt]
    parts.append(make_beveled_box("H170_GraniteBase", (0.130, 0.068, 0.0282), (0.0, 0.0, 0.0141), bevel=0.0016, mat=mat_granite))

    unify_uvs(parts)
    join_objects(parts, name="FM_H170")
    render_verification_views("H170", os.path.join(NB3_DIR, "H170-enhanced_photo.png"), os.path.join(OUT_CMP, "H170_pass4_after.png"), front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=34.0, alt_elev_deg=16.0, samples=32, res=512, dist_mult=2.45)
    normalize_and_export_glb(os.path.join(OUT_STG, "H170.glb"), {"height": 28.0, "width": 24.5, "length": 20.0}, preserve_aspect=True)
    print("[H170] Star of David Menorah Nero Assoluto granite plinth hybrid DONE!", flush=True)


if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in [("G070", build_g070), ("G110", build_g110), ("G140", build_g140), ("G010", build_g010), ("H170", build_h170)]:
        if not only or sku in only:
            fn()
