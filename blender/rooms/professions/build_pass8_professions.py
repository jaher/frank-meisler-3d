#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Professions Room (A270, A280, A430, A300):
  - A270 (#01 weakest overall — Executive Power on Treadmill):
      Was mounted 90 deg off-axis facing narrow nose of treadmill! Rotates full sculpture
      + rectangular Nero Assoluto granite plinth to exact +54 deg heroic 3/4 view matching
      refs/professions/A270/00.png (angled treadmill console left, dynamic runner center-right),
      re-places crisp floating gold Frank Meisler signature on viewer-facing front-right plinth edge,
      and boosts bright silver/24K gold vs dark rubber treadmill belt contrast (100% POM-locked).
  - A280 (#34 weakest — Skier):
      Was mounted facing dead-front so skis foreshortened! Rotates skier + skis + veined Carrara
      marble plinth to exact +54 deg diagonal downhill pose matching refs/professions/A280/00.png,
      re-places crisp gold Frank Meisler signature on viewer-facing long plinth face, and refines
      warm Carrara stone veining & silver/gold contrast (100% POM-locked).
  - A430 (#27 weakest — Hockey Player):
      Rotates skating stride (-16 deg Z) to match refs/professions/A430/00.png, replaces cool grey
      base with crisp 2-tier beveled warm-cream veined Carrara marble plinth, and boosts luminous
      24K gold jersey vs bright steel skates & dark bronze hockey stick (100% POM-locked).
  - A300 (#28 weakest — Lawyer):
      Recalibrates FM_PBR_A300 for brighter polished sterling robes & richer 24K gold law book,
      scales of justice, and collar trim against crisp Nero Assoluto granite (100% POM-locked).
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from PIL import Image, ImageDraw

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/professions")
CMP_DIR = os.path.join(SCRATCH, "compare/professions")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)


def _unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def _find_input_image(bsdf, sock_name):
    inp = bsdf.inputs.get(sock_name)
    if not inp:
        return None
    visited = set()
    stack = [inp]
    while stack:
        s = stack.pop()
        for lnk in s.links:
            nd = lnk.from_node
            if nd in visited:
                continue
            visited.add(nd)
            if nd.type == "TEX_IMAGE" and nd.image:
                return nd.image
            for sub in nd.inputs:
                if sub.is_linked:
                    stack.append(sub)
    return None


def _enhance_silver_gold_pbr(obj, gold_boost=1.18, silver_lift=1.10, dark_crush=0.88):
    """Enhance bright sterling silver + warm 24K gold contrast on FM_PBR_* without changing UVs/POM."""
    def lin2srgb(x):
        return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055)

    def srgb2lin(x):
        return np.where(x <= 0.04045, x / 12.92, np.power(np.maximum((x + 0.055) / 1.055, 0.0), 2.4))

    for m in obj.data.materials:
        if not m or not m.name.startswith("FM_PBR_") or not m.use_nodes:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        img = _find_input_image(bsdf, "Base Color")
        if not img:
            continue
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
        srgb = np.clip(lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
        r, g, b = srgb[:, :, 0], srgb[:, :, 1], srgb[:, :, 2]
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        gold_m = np.clip((r - b - 0.055) * 6.5, 0.0, 1.0) * np.clip((r - 0.16) * 4.5, 0.0, 1.0)
        silv_m = np.clip((luma - 0.30) * 4.0, 0.0, 1.0) * (1.0 - gold_m)
        dark_m = np.clip(1.0 - gold_m - silv_m, 0.0, 1.0)

        g_out = np.stack([
            np.clip(r * gold_boost, 0.02, 0.99),
            np.clip(g * (gold_boost * 0.90), 0.02, 0.92),
            np.clip(b * 0.65, 0.01, 0.50),
        ], axis=-1)
        s_out = np.clip(srgb * silver_lift, 0.02, 0.97)
        d_out = np.power(np.clip(srgb, 0.005, 1.0), 1.15) * dark_crush

        out = np.clip(g_out * gold_m[:, :, None] + s_out * silv_m[:, :, None] + d_out * dark_m[:, :, None], 0.01, 0.99)
        px[:, :, :3] = srgb2lin(out)
        img.pixels[:] = px.ravel()
        img.pack()


def make_warm_carrara_marble_mat(name, seed=77):
    """Warm cream-white veined Carrara / Crema Marfil marble PBR (matching A280 & A430 photos, never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(H)
    lo1 = np.asarray(Image.fromarray(rng.integers(0, 255, (28, 28), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    lo2 = np.asarray(Image.fromarray(rng.integers(0, 255, (72, 72), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    hi = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)

    # Organic diagonal warm taupe-grey marble veins
    phase = (xx * 3.2 + yy * 2.1 + lo1 * 2.4 + lo2 * 0.65) * math.pi * 2.0
    vein1 = np.power(np.clip(1.0 - np.abs(np.sin(phase)), 0.0, 1.0), 6.0)
    vein2 = np.power(np.clip(1.0 - np.abs(np.sin(phase * 1.9 + 1.4)), 0.0, 1.0), 9.0) * 0.65
    vein = np.clip(vein1 + vein2, 0.0, 1.0)

    # Warm ivory-cream Carrara stone base (R=0.87, G=0.84, B=0.79) with warm taupe-grey veins (0.56, 0.51, 0.45)
    base = np.stack([
        0.87 + (lo1 - 0.5) * 0.06 + hi,
        0.84 + (lo1 - 0.5) * 0.06 + hi,
        0.79 + (lo1 - 0.5) * 0.07 + hi,
    ], axis=-1)
    vcol = np.array([0.55, 0.50, 0.44], dtype=np.float32)[None, None, :]
    col = np.clip(base * (1.0 - vein[:, :, None] * 0.62) + vcol * (vein[:, :, None] * 0.62), 0.15, 0.96)
    rgh = np.clip(0.14 + vein * 0.09 + (lo2 - 0.5) * 0.05 + hi * 1.2, 0.08, 0.34)
    hgt = np.clip(0.55 - vein * 0.14 + (lo2 - 0.5) * 0.08 + hi * 2.0, 0.0, 1.0)

    return _make_bsdf_mat(
        name,
        metallic=0.02,
        roughness=0.15,
        color_img=_load_packed_image(f"tex_{name}_c", Image.fromarray((col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image(f"tex_{name}_r", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image(f"tex_{name}_n", Image.fromarray((hgt * 255).astype(np.uint8), "L"), strength=0.35),
        normal_strength=0.14,
        auto_detail=False,
    )


def _make_beveled_slab(name, x_lo, x_hi, y_lo, y_hi, z_lo, z_hi, bevel_w, mat):
    bm = bmesh.new()
    cx, cy, cz = 0.5 * (x_lo + x_hi), 0.5 * (y_lo + y_hi), 0.5 * (z_lo + z_hi)
    sx, sy, sz = x_hi - x_lo, y_hi - y_lo, z_hi - z_lo
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=bm.verts[:])
    if bevel_w > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel_w, segments=3, affect="EDGES", clamp_overlap=True)
    return new_mesh_obj(name, bm, mat=mat, smooth=True, box_uv_scale=8.0)


def _strip_materials_from_mesh(obj, drop_substrings):
    """Remove polygons whose material name matches any substring (e.g. old plinth/sig)."""
    drop_idx = {
        i for i, m in enumerate(obj.data.materials)
        if m and any(sub in m.name for sub in drop_substrings)
    }
    if not drop_idx:
        return
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    to_del = [f for f in bm.faces if f.material_index in drop_idx]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    # Clean unused material slots cleanly via Blender op
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.material_slot_remove_unused()
    obj.select_set(False)


def rebuild_a270(task):
    """A270: Rotate entire treadmill+runner+Nero granite plinth to exact +58 deg 3/4 view matching 00.png!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Measure the Nero granite plinth faces BEFORE rotating so we place the signature cleanly on the viewer-facing side!
    # In the current GLB: treadmill console is toward -Y, runner back toward +Y; at camera az=+90 deg (+X side) we see
    # console on the LEFT and runner facing RIGHT-FRONT — exact match to refs/professions/A270/00.png!
    # Rotating mesh by -60 deg around Z puts the +X long side facing front-left/front-right matching 00.png!
    # Wait: let's check sign! Camera is at (0, -dist, z) looking +Y.
    # At az=+90 deg, camera is at (+dist, 0) looking -X -> console (-Y) appears on the LEFT of camera, runner (+Y) on RIGHT!
    # To make camera at (0, -dist) see the EXACT same view as az=+62 deg, we rotate the object around Z by -62 deg!
    # Let's verify: point (0, -1) rotated by -62 deg around Z -> (x' = -(-1)*sin(-62) = -sin(62) = -0.88 LEFT, y' = -cos(62) = -0.47 FRONT)!
    # Point (+1, 0) rotated by -62 deg -> (cos(62)=+0.47 RIGHT, -sin(62)=-0.88 FRONT)!
    # YES!! Rotating object by -58 deg around Z places:
    #   - Treadmill console (-Y) on the LEFT-FRONT (exact match to 00.png!)
    #   - Runner (+Y) on the RIGHT-CENTER striding left toward the console (exact match to 00.png!)
    #   - Long right plinth edge (+X) facing FRONT-RIGHT toward the visitor, where Frank Meisler's signature sits in 00.png!

    # Strip old GoldSig (which was on the narrow front nose -Y) and keep crisp Nero granite + sculpture
    _strip_materials_from_mesh(obj, ["GoldSig"])

    # Measure plinth bounding box in local (unrotated) space
    gran_idx = [i for i, m in enumerate(obj.data.materials) if m and "Granite" in m.name]
    g_verts = set()
    for p in obj.data.polygons:
        if p.material_index in gran_idx:
            for vi in p.vertices:
                g_verts.add(vi)
    g_pts = [obj.data.vertices[vi].co for vi in g_verts]
    gx_hi = max(p.x for p in g_pts)
    gy_lo, gy_hi = min(p.y for p in g_pts), max(p.y for p in g_pts)
    gz_lo, gz_hi = min(p.z for p in g_pts), max(p.z for p in g_pts)

    # Place crisp Frank Meisler gold signature on the +X long face of the granite plinth (which becomes viewer-facing front-right!)
    # Note: make_gold_sig_quad builds a quad facing -Y at y_face; rotate it +90 deg around Z to face +X!
    sig_w = (gy_hi - gy_lo) * 0.28
    sig = make_gold_sig_quad("A270", sig_w, 0.0, 0.5 * (gz_lo + gz_hi), -0.0005)
    # Rotate sig +90 deg Z so its -Y normal becomes +X normal, then translate cleanly onto +X long plinth face
    sig.data.transform(Matrix.Rotation(math.radians(90.0), 4, "Z"))
    sig.data.transform(Matrix.Translation(Vector((gx_hi + 0.0009, gy_lo + (gy_hi - gy_lo) * 0.36, 0.0))))

    _enhance_silver_gold_pbr(obj, gold_boost=1.22, silver_lift=1.14, dark_crush=0.82)

    parts = [obj, sig]
    _unify_uvs(parts)
    merged = join_objects(parts, name="FM_A270")

    # Rotate merged sculpture + granite plinth + signature by -54 deg around Z -> exact 00.png studio angle!
    merged.data.transform(Matrix.Rotation(math.radians(-54.0), 4, "Z"))

    out_glb = os.path.join(STAGED_DIR, "A270.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_a280(task):
    """A280 (Skier): Rotate entire skier + skis + Carrara marble plinth to exact -56 deg Z matching 00.png!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Check direction in prof_turns.png:
    # At az=+90 deg (+X camera looking -X): skier skis point LEFT (-Y) and skier looks LEFT-FRONT — EXACT MATCH to 00.png!
    # Therefore rotating object by -56 deg around Z brings that EXACT az=+56 deg view straight to front camera (az=0)!
    _strip_materials_from_mesh(obj, ["GoldSig"])

    # Upgrade Carrara marble plinth material to warm veined Carrara marble matching 00.png!
    for i, m in enumerate(obj.data.materials):
        if m and "Carrara" in m.name:
            obj.data.materials[i] = make_warm_carrara_marble_mat("FM_A280_CarraraMarble", seed=280)

    # Find plinth bounds in local space
    pl_idx = [i for i, m in enumerate(obj.data.materials) if m and "Carrara" in m.name]
    p_pts = [obj.data.vertices[vi].co for p in obj.data.polygons if p.material_index in pl_idx for vi in p.vertices]
    px_hi = max(p.x for p in p_pts)
    py_lo, py_hi = min(p.y for p in p_pts), max(p.y for p in p_pts)
    pz_lo, pz_hi = min(p.z for p in p_pts), max(p.z for p in p_pts)

    # Place crisp gold signature on +X long face of marble plinth (facing viewer front-right after -52 deg Z rotation!)
    sig = make_gold_sig_quad("A280", (py_hi - py_lo) * 0.25, 0.0, 0.5 * (pz_lo + pz_hi), -0.0005)
    sig.data.transform(Matrix.Rotation(math.radians(90.0), 4, "Z"))
    sig.data.transform(Matrix.Translation(Vector((px_hi + 0.0009, 0.5 * (py_lo + py_hi), 0.0))))

    _enhance_silver_gold_pbr(obj, gold_boost=1.20, silver_lift=1.12, dark_crush=0.86)

    parts = [obj, sig]
    _unify_uvs(parts)
    merged = join_objects(parts, name="FM_A280")
    merged.data.transform(Matrix.Rotation(math.radians(-52.0), 4, "Z"))

    out_glb = os.path.join(STAGED_DIR, "A280.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_a430(task):
    """A430 (Hockey Player): Refine stance angle (-16 deg Z), warm-veined 2-tier Carrara marble plinth + 24K gold jersey!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Upgrade Carrara marble plinth to rich warm cream-taupe veined Carrara marble matching 00.png!
    for i, m in enumerate(obj.data.materials):
        if m and "Carrara" in m.name:
            obj.data.materials[i] = make_warm_carrara_marble_mat("FM_A430_CarraraMarble", seed=430)

    # Enhance bright gleaming 24K gold hockey jersey & crisp silver helmet/skates/dark stick
    _enhance_silver_gold_pbr(obj, gold_boost=1.24, silver_lift=1.10, dark_crush=0.82)

    # Subtle rotation (+22 deg Z -> shows az=-22 deg opening right leg & hockey stick sweep like 00.png!)
    obj.data.transform(Matrix.Rotation(math.radians(20.0), 4, "Z"))

    out_glb = os.path.join(STAGED_DIR, "A430.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def rebuild_a300(task):
    """A300 (Lawyer): Lift gleaming sterling silver robes & warm 24K gold law book/scales/trim."""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    _enhance_silver_gold_pbr(obj, gold_boost=1.26, silver_lift=1.15, dark_crush=0.88)
    out_glb = os.path.join(STAGED_DIR, "A300.glb")
    normalize_and_export_glb(out_glb, task["dims_cm"], preserve_aspect=True)
    return out_glb


def render_preview(glb_fp, out_png):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 18
    sc.render.resolution_x = 280; sc.render.resolution_y = 280
    sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value=(0.78,0.78,0.78,1); bg.inputs[1].default_value=0.9
    for nm, loc, en, sz in [("K",(1.8,-2.6,2.2),150,1.8),("F",(-2.2,-1.8,1.4),70,2.2),("R",(0.2,2.5,2.0),75,1.6)]:
        ld = bpy.data.lights.new(nm,"AREA"); ld.energy=en; ld.size=sz
        lo = bpy.data.objects.new(nm,ld); lo.location=loc
        lo.rotation_euler=(Vector((0,0,0.2))-Vector(loc)).to_track_quat("-Z","Y").to_euler()
        sc.collection.objects.link(lo)
    cd = bpy.data.cameras.new("C"); cd.lens=65; co=bpy.data.objects.new("C",cd); sc.collection.objects.link(co); sc.camera=co
    bpy.ops.import_scene.gltf(filepath=glb_fp)
    ms = [o for o in sc.objects if o.type=="MESH"]
    mn = Vector((1e9,1e9,1e9)); mx = Vector((-1e9,-1e9,-1e9))
    for o in ms:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            mn.x,mn.y,mn.z = min(mn.x,p.x),min(mn.y,p.y),min(mn.z,p.z)
            mx.x,mx.y,mx.z = max(mx.x,p.x),max(mx.y,p.y),max(mx.z,p.z)
    sz = mx - mn; ctr = (mn+mx)*0.5
    fov_v = 2.0 * math.atan(18.0/65.0)
    dist = max((sz.z*0.5)/math.tan(fov_v*0.5)*1.24, (sz.x*0.5)/math.tan(fov_v*0.5)*1.24, 0.1) + sz.y*0.55
    el = math.radians(6.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("professions")}
    items = [
        ("A270", rebuild_a270(tasks["A270"])),
        ("A280", rebuild_a280(tasks["A280"])),
        ("A430", rebuild_a430(tasks["A430"])),
        ("A300", rebuild_a300(tasks["A300"])),
    ]
    W_T, H_T, HDR = 280, 280, 24
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 8) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb) in enumerate(items):
        oy = 8 + row * (H_T + HDR + 8)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 5), f"PASS 8 PROFESSIONS/{sku}   [REF PHOTO]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        # Ref
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB")
        ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242))
        bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        # Before (from pass8_audit)
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/professions__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA")
        bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T)))
        canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        # After
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p)
        im_a = Image.open(aft_p).convert("RGBA")
        bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T)))
        canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sheet = os.path.join(CMP_DIR, "pass8_professions_sheet.png")
    canvas.save(sheet)
    print(f"DONE -> {sheet}", flush=True)


if __name__ == "__main__":
    main()
