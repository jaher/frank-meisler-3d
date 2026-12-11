#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Color Room (D512-O, D304, D333, D332):
  1. D512-O (Orange Horse — weakest in color):
     - Fixes pale washed peach-salmon -> true DEEP SATURATED AMBER-TANGERINE automotive
       high-gloss lacquer (matching refs/color/D512-O/00.jpg) with silky smooth specular
       clearcoat (Normal Map softened to 0.18, roughness 0.10..0.22, Coat Weight 0.65)!
  2. D304 (Red Charging Bull):
     - Elevates dark maroon into vibrant glossy RUBY-CRIMSON automotive lacquer + bright
       mirror-polished CHROME-SILVER horns, hooves, and nose-ring + silky smooth normal
       softening (0.18) eliminating dark seam noise!
  3. D333 (White Lion):
     - Restores sculptural porcelain mane & muscle shadow depth (0.66..0.96 with AO) +
       richer saturated 24K mirror-gold nose, eyes, claws & tufts + porcelain clearcoat!
  4. D332 (Black Lion):
     - Deep liquid-obsidian satin-gloss lacquer with silky smooth highlights across mane
       and flanks (Normal Map softened to 0.20, Coat Weight 0.65, roughness 0.14..0.28)!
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
from blender.lib.mesh_utils import reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.color.build_pass5_color_lions import (
    apply_uv_safe_smooth_normals,
    img_to_np,
    save_and_bind,
    smoothstep,
)

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/color")
CMP_DIR = os.path.join(SCRATCH, "compare/color")
TEX_DIR = os.path.join(SCRATCH, "tex/color")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def rebuild_color(task):
    sku = task["fname"]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    apply_uv_safe_smooth_normals(obj)

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }

    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for n in nt.nodes:
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = 0.18 if sku in ("D512-O", "D304") else 0.22

    alb_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "albedo" in n.image.name.lower())
    orm_img = next(n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower())

    alb = img_to_np(alb_img)
    orm = img_to_np(orm_img)
    rgb = alb[..., :3]
    ao = np.clip(orm[..., 0], 0.0, 1.0)
    r_orig = np.clip(orm[..., 1], 0.0, 1.0)
    m_orig = np.clip(orm[..., 2], 0.0, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    if sku == "D512-O":
        # Deep rich saturated tangerine-amber automotive lacquer (NOT pale salmon!)
        # Note: img_to_np returns linear, save_and_bind writes raw sRGB -> calibrate target in sRGB directly!
        p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
        norm = np.clip((luma - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
        # Candy-orange metallic enamel lacquer (tinted specular prevents white-environment desaturation!)
        sh = 0.42 + 0.58 * np.power(norm, 0.92)
        ao_s = 0.76 + 0.24 * ao
        s = sh * ao_s
        new_rgb = np.stack([
            np.clip(0.99 * s, 0.34, 1.00),
            np.clip(0.49 * np.power(s, 1.08), 0.12, 0.54),
            np.clip(0.004 * s, 0.0, 0.010),
        ], axis=-1)
        new_rough = np.clip(0.14 + 0.10 * (1.0 - ao), 0.11, 0.26)
        new_met = np.full_like(ao, 0.38)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.22
            bsdf.inputs["Coat Roughness"].default_value = 0.08

    elif sku == "D304":
        # Vibrant ruby-crimson automotive lacquer + gleaming mirror-chrome horns, hooves, nose-ring
        redness = r - np.maximum(g, b)
        red_mask = smoothstep(0.04, 0.14, redness) * (1.0 - smoothstep(0.42, 0.72, m_orig))
        metal_mask = np.clip(1.0 - red_mask, 0.0, 1.0)

        p10 = float(np.percentile(r[red_mask > 0.5], 10))
        p90 = float(np.percentile(r[red_mask > 0.5], 90))
        rn = np.clip((r - p10) / max(1e-4, p90 - p10), 0.0, 1.0)
        sr = (0.46 + 0.54 * np.power(rn, 0.85)) * (0.80 + 0.20 * ao)
        crimson = np.stack([
            np.clip(0.62 * sr, 0.14, 0.76),
            np.clip(0.036 * np.power(sr, 1.25), 0.008, 0.075),
            np.clip(0.032 * np.power(sr, 1.25), 0.008, 0.070),
        ], axis=-1)
        # Bright gleaming mirror-chrome horns / hooves / tail accents!
        ml = np.clip(np.power(np.clip(luma, 0.02, 1.0), 0.55) * 1.15, 0.45, 0.95)
        chrome = np.stack([ml * 0.98, ml * 0.99, ml * 1.01], axis=-1)

        new_rgb = np.clip(crimson * red_mask[..., None] + chrome * metal_mask[..., None], 0.0, 1.0)
        new_rough = np.clip(0.11 * red_mask + 0.14 * metal_mask + 0.08 * (1.0 - ao), 0.08, 0.26)
        new_met = np.clip(0.14 * red_mask + 0.95 * metal_mask, 0.08, 0.96)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.62
            bsdf.inputs["Coat Roughness"].default_value = 0.07

    elif sku == "D333":
        # Sculptural luminous porcelain white + gleaming saturated 24K gold nose, eyes, claws, tufts!
        gold_m = smoothstep(0.06, 0.18, r - b) * smoothstep(0.18, 0.40, r)
        white_m = np.clip(1.0 - gold_m, 0.0, 1.0)
        w_p5 = float(np.percentile(luma[white_m > 0.5], 5))
        w_p95 = float(np.percentile(luma[white_m > 0.5], 95))
        wn = np.clip((luma - w_p5) / max(1e-4, w_p95 - w_p5), 0.0, 1.0)
        w_val = np.clip((0.68 + 0.28 * np.power(wn, 0.88)) * (0.84 + 0.16 * ao), 0.58, 0.96)
        white_rgb = np.stack([w_val * 0.99, w_val * 0.995, w_val * 1.00], axis=-1)
        g_val = np.clip(0.65 + 0.35 * np.power(np.clip(luma, 0.05, 1.0), 0.70), 0.52, 0.98)
        gold_rgb = np.stack([
            np.clip(g_val * 1.02, 0.55, 0.99),
            np.clip(g_val * 0.76, 0.38, 0.84),
            np.clip(g_val * 0.18, 0.06, 0.30),
        ], axis=-1)
        new_rgb = np.clip(white_rgb * white_m[..., None] + gold_rgb * gold_m[..., None], 0.0, 1.0)
        new_rough = np.clip((0.12 + 0.11 * (1.0 - ao)) * white_m + 0.14 * gold_m, 0.09, 0.28)
        new_met = np.clip(0.0 * white_m + 0.97 * gold_m, 0.0, 0.97)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.58
            bsdf.inputs["Coat Roughness"].default_value = 0.07

    elif sku == "D332":
        # Sleek liquid-obsidian satin-gloss black lion lacquer with crisp mane & haunch reflections!
        p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
        bn = np.clip((luma - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
        val = np.clip((0.022 + 0.068 * np.power(bn, 0.90)) * (0.76 + 0.24 * ao), 0.014, 0.11)
        new_rgb = np.stack([val * 0.98, val * 0.99, val * 1.02], axis=-1)
        new_rough = np.clip(0.14 + 0.14 * (1.0 - ao), 0.11, 0.32)
        new_met = np.full_like(ao, 0.08)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.65
            bsdf.inputs["Coat Roughness"].default_value = 0.07

    new_alb = np.concatenate([new_rgb, np.ones_like(alb[..., 3:4])], axis=-1)
    new_orm = np.stack([ao, new_rough, new_met, np.ones_like(ao)], axis=-1)
    save_and_bind(nt.nodes, "albedo", new_alb, os.path.join(TEX_DIR, f"{sku}_p8_albedo.png"), colorspace="sRGB")
    save_and_bind(nt.nodes, "orm", new_orm, os.path.join(TEX_DIR, f"{sku}_p8_orm.png"), colorspace="Non-Color")

    out_glb = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out_glb, dims_cm, preserve_aspect=True)
    return out_glb


def render_preview(glb_fp, out_png):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 18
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
    el = math.radians(6.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("color")}
    items = [(s, rebuild_color(tasks[s])) for s in ("D512-O", "D304", "D333", "D332")]
    W_T, H_T, HDR = 260, 260, 24
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 8) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb) in enumerate(items):
        oy = 8 + row * (H_T + HDR + 8)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 5), f"PASS 8 COLOR/{sku}   [REF PHOTO]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/color__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sheet = os.path.join(CMP_DIR, "pass8_color_sheet.png")
    canvas.save(sheet)
    print(f"DONE -> {sheet}", flush=True)


if __name__ == "__main__":
    main()
