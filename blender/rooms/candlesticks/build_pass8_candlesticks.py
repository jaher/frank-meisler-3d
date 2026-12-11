#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Refinement — Candlesticks Room (G160, G090, G010):
  1. G160 (Textured Shabbat Candlesticks on Nero Granite):
     - Converts yellow-gold front signature to authentic BRIGHT STERLING SILVER-WHITE signature
       matching refs/candlesticks/G160/00.jpg!
     - Elevates the two lathe-turned spun-brass candle cups (+38% height above tray seat) with
       richer polished 24K gold reflectance + crisp bright silver filigree tray!
  2. G090 (Tree of Life Candlesticks):
     - Replaces overly pink marble plinth with authentic WARM TAN/TAUPE BRECCIATED JERUSALEM
       MARBLE matching G090/00.jpg + brighter champagne-24K gold candlestick tops/bases & silver relief!
  3. G010 (Lion Shabbat Candlesticks):
     - Warms marble plinth to rich golden-tan veined Jerusalem marble + gleaming 24K gold candle
       cups, lion manes & paws contrasting against bright oxidized sterling silver lions!
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.animals.build_pass8_animals import (
    _edit_pbr_albedo,
    _find_input_image,
    _import_applied,
    _lin2srgb,
    _make_micro_metal,
    _srgb2lin,
)
from blender.rooms.color.build_pass5_color_lions import smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/candlesticks")
CMP_DIR = os.path.join(SCRATCH, "compare/candlesticks")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)


def make_warm_jerusalem_tan_marble(name, seed=90):
    """Authentic warm tan/taupe/ochre veined Jerusalem marble matching G090/G010/G100 photos (never pink, never flat!)."""
    rng = np.random.default_rng(seed)
    H, W = 512, 512
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / float(H)
    lo1 = np.asarray(Image.fromarray(rng.integers(0, 255, (24, 24), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    lo2 = np.asarray(Image.fromarray(rng.integers(0, 255, (64, 64), dtype=np.uint8)).resize((W, H), Image.Resampling.BICUBIC), np.float32) / 255.0
    hi = rng.normal(0.0, 0.012, (H, W)).astype(np.float32)

    ph = (xx * 2.8 + yy * 2.2 + lo1 * 2.8 + lo2 * 0.7) * math.pi * 2.0
    vein = np.power(np.clip(1.0 - np.abs(np.sin(ph)), 0.0, 1.0), 4.5)
    vein2 = np.power(np.clip(1.0 - np.abs(np.sin(ph * 1.8 + 1.1)), 0.0, 1.0), 8.0) * 0.55
    v = np.clip(vein + vein2, 0.0, 1.0)

    # Warm sandy-tan / cream-ochre Jerusalem limestone-marble (R=0.72, G=0.61, B=0.49) with darker walnut-brown veins (0.36, 0.28, 0.21)
    base = np.stack([
        0.72 + (lo1 - 0.5) * 0.14 + hi,
        0.61 + (lo1 - 0.5) * 0.13 + hi,
        0.49 + (lo1 - 0.5) * 0.12 + hi,
    ], axis=-1)
    vcol = np.array([0.36, 0.28, 0.21], dtype=np.float32)[None, None, :]
    col = np.clip(base * (1.0 - v[:, :, None] * 0.65) + vcol * (v[:, :, None] * 0.65), 0.12, 0.90)
    rgh = np.clip(0.14 + v * 0.10 + (lo2 - 0.5) * 0.05 + hi * 1.2, 0.08, 0.34)
    hgt = np.clip(0.54 - v * 0.14 + (lo2 - 0.5) * 0.08 + hi * 2.0, 0.0, 1.0)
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


def rebuild_g160(task):
    obj = _import_applied(task["out_glb"])
    # Preserve real physical tabletop dimensions (width ~14.4cm, height rises slightly to ~6.1cm with taller cups)
    vs = [v.co for v in obj.data.vertices]
    live_w = round((max(v.x for v in vs) - min(v.x for v in vs)) * 100.0, 2)
    live_l = round((max(v.y for v in vs) - min(v.y for v in vs)) * 100.0, 2)

    # 1. Stretch spun-brass candle cups vertically +38% from their tray base seat so they rise proudly like G160/00.jpg!
    cup_idx = [i for i, m in enumerate(obj.data.materials) if m and "SpunBrass" in m.name]
    cup_verts = {vi for p in obj.data.polygons if p.material_index in cup_idx for vi in p.vertices}
    if cup_verts:
        z_base = min(obj.data.vertices[vi].co.z for vi in cup_verts)
        for vi in cup_verts:
            v = obj.data.vertices[vi]
            v.co.z = z_base + (v.co.z - z_base) * 1.42
        obj.data.update()

    # 2. Polish SpunBrass cups to gleaming warm 24K gold & convert GoldSig -> crisp BRIGHT STERLING SILVER signature!
    for i, m in enumerate(list(obj.data.materials)):
        if not m:
            continue
        if "SpunBrass" in m.name:
            obj.data.materials[i] = _make_micro_metal(m.name, (0.96, 0.84, 0.40), metallic=0.98, roughness=0.11, seed=160, normal_str=0.08)
        elif "GoldSig" in m.name and m.use_nodes:
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            img = _find_input_image(bsdf, "Base Color") if bsdf else None
            if img:
                w, h = img.size
                px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
                srgb = np.clip(_lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
                luma = 0.299 * srgb[..., 0] + 0.587 * srgb[..., 1] + 0.114 * srgb[..., 2]
                # Bright neutral silver-white Frank Meisler signature matching G160/00.jpg!
                sv = np.clip(np.power(np.clip(luma, 0.02, 1.0), 0.72) * 1.25, 0.0, 0.99)
                px[:, :, :3] = _srgb2lin(np.stack([sv * 0.98, sv * 0.99, np.clip(sv * 1.01, 0.0, 0.99)], axis=-1))
                img.pixels[:] = px.ravel()
                img.pack()

    vs2 = [v.co for v in obj.data.vertices]
    live_h = round((max(v.z for v in vs2) - min(v.z for v in vs2)) * 100.0, 2)
    out = os.path.join(STAGED_DIR, "G160.glb")
    normalize_and_export_glb(out, {"height": live_h, "width": live_w, "length": live_l}, preserve_aspect=True)
    return out


def rebuild_g090(task):
    obj = _import_applied(task["out_glb"])
    for i, m in enumerate(list(obj.data.materials)):
        if m and "Marble" in m.name:
            obj.data.materials[i] = make_warm_jerusalem_tan_marble(m.name, seed=90)
        elif m and "Brass" in m.name:
            obj.data.materials[i] = _make_micro_metal(m.name, (0.95, 0.85, 0.46), metallic=0.97, roughness=0.14, seed=91)

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.05, 0.13, r - b) * smoothstep(0.20, 0.40, r)
        gv = np.clip(np.power(np.clip(luma, 0.10, 1.0), 0.78) * 1.12, 0.42, 0.99)
        gold = np.stack([np.clip(gv * 1.01, 0.46, 0.99), np.clip(gv * 0.89, 0.36, 0.92), np.clip(gv * 0.46, 0.16, 0.54)], axis=-1)
        silv = np.clip(np.power(np.clip(srgb, 0.01, 1.0), 0.92) * 1.08, 0.04, 0.96)
        return silv * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    out = os.path.join(STAGED_DIR, "G090.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_g010(task):
    obj = _import_applied(task["out_glb"])
    for i, m in enumerate(list(obj.data.materials)):
        if m and "Marble" in m.name:
            obj.data.materials[i] = make_warm_jerusalem_tan_marble(m.name, seed=10)

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.05, 0.13, r - b) * smoothstep(0.20, 0.40, r)
        gv = np.clip(np.power(np.clip(luma, 0.10, 1.0), 0.76) * 1.14, 0.44, 0.99)
        gold = np.stack([np.clip(gv * 1.01, 0.48, 0.99), np.clip(gv * 0.88, 0.36, 0.92), np.clip(gv * 0.44, 0.14, 0.52)], axis=-1)
        silv = np.clip(np.power(np.clip(srgb, 0.01, 1.0), 0.90) * 1.08, 0.04, 0.96)
        return silv * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    out = os.path.join(STAGED_DIR, "G010.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png, el_deg=14.0):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16
    sc.render.resolution_x = 260; sc.render.resolution_y = 260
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
    dist = max((sz.z*0.5)/math.tan(fov_v*0.5)*1.24, (sz.x*0.5)/math.tan(fov_v*0.5)*1.24, 0.08) + sz.y*0.55
    el = math.radians(el_deg)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("candlesticks")}
    items = [
        ("G160", rebuild_g160(tasks["G160"]), 18.0),
        ("G090", rebuild_g090(tasks["G090"]), 10.0),
        ("G010", rebuild_g010(tasks["G010"]), 8.0),
    ]
    W_T, H_T, HDR = 260, 260, 22
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 6) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb, eld) in enumerate(items):
        oy = 6 + row * (H_T + HDR + 6)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 4), f"PASS 8 CANDLESTICKS/{sku}   [REF]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/candlesticks__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p, el_deg=eld)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sp = os.path.join(CMP_DIR, "pass8_candlesticks_sheet.png")
    canvas.save(sp)
    print(f"DONE -> {sp}", flush=True)


if __name__ == "__main__":
    main()
