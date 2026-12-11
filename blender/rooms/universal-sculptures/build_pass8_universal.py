#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Universal Sculptures Room (P035, A350, A220, B070):
  1. P035 (Mermaid in Golden Clam Shell):
     - Fixes dark rusty-orange blob upper shell -> luminous MIRROR-POLISHED CHAMPAGNE-24K
       YELLOW GOLD scalloped clam interior + gleaming sterling silver mermaid & lower shell +
       rotates -30 deg Z to hero diagonal studio angle matching refs/universal-sculptures/P035/00.jpg!
  2. A350 (#23 weakest — Film Director):
     - Restores dramatic high-contrast patinated pewter/silver coat + luminous 24K champagne-gold
       film camera, twin reels, tripod joints, megaphone rim & clapperboard accents + deeper
       polished Verde Guatemala emerald marble plinth!
  3. A220 (#10 weakest — Cyclist with Umbrella):
     - Enhances gleaming sterling silver cyclist + warm 24K gold accents + subtle gunmetal
       metallic sheen on blackened-bronze umbrella & high-wheeler frame!
  4. B070 (Mother & Child, previously single-mat NB3-only):
     - Elevates dull greyish cast into gleaming bright sterling silver Mother contrasting richly
       against luminous champagne-24K yellow-gold Child & sandals (100% POM-locked)!
"""
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, reset_scene
from blender.photo_reconstruct.catalog_index import get_room_tasks
from blender.rooms.animals.build_pass8_animals import (
    _edit_pbr_albedo,
    _import_applied,
    _make_dark_verde_marble_mat,
    _make_micro_metal,
)
from blender.rooms.color.build_pass5_color_lions import img_to_np, save_and_bind, smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/universal-sculptures")
CMP_DIR = os.path.join(SCRATCH, "compare/universal-sculptures")
TEX_DIR = os.path.join(SCRATCH, "tex/universal-sculptures")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def rebuild_p035(task):
    """P035 (Mermaid in Golden Clam Shell): Mirror champagne-24K gold clam interior + sterling mermaid + -30 deg Z!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        warm = r - b
        gold_m = smoothstep(0.050, 0.135, warm) * smoothstep(0.05, 0.20, r)
        # Luminous mirror-polished champagne-24K yellow gold interior (NOT dark rusty orange!)
        gv = np.clip(np.power(np.clip(luma, 0.04, 1.0), 0.56) * 1.15, 0.42, 0.99)
        gold_24k = np.stack([
            np.clip(gv * 1.01, 0.48, 0.99),
            np.clip(gv * 0.89, 0.39, 0.93),
            np.clip(gv * 0.49, 0.18, 0.59),
        ], axis=-1)
        # Crisp polished sterling silver mermaid & fluted lower shell
        sv = np.clip(np.power(np.clip(luma, 0.03, 1.0), 0.82) * 1.12, 0.07, 0.97)
        silv = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        return silv * (1.0 - gold_m[..., None]) + gold_24k * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for m in obj.data.materials:
        if m and m.name.startswith("FM_PBR_") and m.use_nodes:
            nt = m.node_tree
            orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if orm_n:
                orm = img_to_np(orm_n.image)
                orm[..., 1] = np.clip(orm[..., 1] * 0.60, 0.10, 0.36)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.92), 0.86, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, "P035_p8_orm.png"), colorspace="Non-Color")

    # Rotate -28 deg Z to hero diagonal opening view matching P035/00.jpg!
    obj.data.transform(Matrix.Rotation(math.radians(-28.0), 4, "Z"))
    out = os.path.join(STAGED_DIR, "P035.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_a350(task):
    """A350 (Film Director): Crisp oxidized pewter/silver contrast + warm champagne-24K gold camera/tripod + deep emerald marble!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.045, 0.12, r - b) * smoothstep(0.18, 0.36, r)
        gv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.72) * 1.12, 0.38, 0.99)
        gold = np.stack([np.clip(gv * 1.02, 0.44, 0.99), np.clip(gv * 0.88, 0.34, 0.91), np.clip(gv * 0.44, 0.14, 0.52)], axis=-1)
        # Higher sculptural contrast on director's pewter jacket/trousers vs bright silver face/shirt!
        dark_m = 1.0 - smoothstep(0.24, 0.48, luma)
        pewter = np.power(np.clip(srgb, 0.01, 1.0), 1.22) * 0.86
        silv = np.clip(srgb * 1.12, 0.05, 0.97)
        body = pewter * dark_m[..., None] + silv * (1.0 - dark_m[..., None])
        return body * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for i, m in enumerate(list(obj.data.materials)):
        if m and "Verde" in m.name:
            obj.data.materials[i] = _make_dark_verde_marble_mat(m.name, seed=350)
        elif m and "Brass" in m.name:
            obj.data.materials[i] = _make_micro_metal(m.name, (0.95, 0.85, 0.46), metallic=0.97, roughness=0.14, seed=351)

    out = os.path.join(STAGED_DIR, "A350.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_a220(task):
    """A220 (Cyclist with Umbrella): Crisp gleaming sterling cyclist + 24K gold accents + refined satin gunmetal umbrella/frame!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.05, 0.14, r - b) * smoothstep(0.20, 0.40, r)
        gv = np.clip(np.power(np.clip(luma, 0.10, 1.0), 0.72) * 1.12, 0.42, 0.99)
        gold = np.stack([np.clip(gv * 1.02, 0.46, 0.99), np.clip(gv * 0.88, 0.36, 0.92), np.clip(gv * 0.46, 0.16, 0.54)], axis=-1)
        silv = np.clip(np.power(np.clip(srgb, 0.01, 1.0), 0.90) * 1.12, 0.04, 0.97)
        return silv * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for i, m in enumerate(list(obj.data.materials)):
        if m and "Umbrella" in m.name:
            obj.data.materials[i] = _make_micro_metal(m.name, (0.28, 0.26, 0.25), metallic=0.90, roughness=0.26, seed=220, normal_str=0.18)
        elif m and m.name == "FM_Silver":
            obj.data.materials[i] = _make_micro_metal(m.name, (0.86, 0.87, 0.89), metallic=0.96, roughness=0.16, seed=221, normal_str=0.12)
        elif m and m.name == "FM_Gold":
            obj.data.materials[i] = _make_micro_metal(m.name, (0.96, 0.86, 0.48), metallic=0.97, roughness=0.14, seed=222, normal_str=0.12)

    out = os.path.join(STAGED_DIR, "A220.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_b070(task):
    """B070 (Mother & Child): Gleaming oxidized sterling silver Mother contrasting richly against 24K champagne-gold Child!"""
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.045, 0.125, r - b) * smoothstep(0.20, 0.42, r)
        gv = np.clip(np.power(np.clip(luma, 0.10, 1.0), 0.72) * 1.14, 0.46, 0.99)
        gold = np.stack([np.clip(gv * 1.02, 0.50, 0.99), np.clip(gv * 0.89, 0.40, 0.93), np.clip(gv * 0.46, 0.18, 0.55)], axis=-1)
        # Bright gleaming silver Mother with crisp dark sculptural shadows
        sv = np.clip(np.power(np.clip(luma, 0.02, 1.0), 0.86) * 1.10, 0.05, 0.97)
        silv = np.stack([sv * 0.985, sv * 0.995, np.clip(sv * 1.015, 0.0, 0.98)], axis=-1)
        return silv * (1.0 - gold_m[..., None]) + gold * gold_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for m in obj.data.materials:
        if m and m.name.startswith("FM_PBR_") and m.use_nodes:
            nt = m.node_tree
            orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if orm_n:
                orm = img_to_np(orm_n.image)
                orm[..., 1] = np.clip(orm[..., 1] * 0.72, 0.12, 0.40)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.92), 0.86, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, "B070_p8_orm.png"), colorspace="Non-Color")

    out = os.path.join(STAGED_DIR, "B070.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png, el_deg=12.0):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16
    sc.render.resolution_x = 256; sc.render.resolution_y = 256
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
    tasks = {t["fname"]: t for t in get_room_tasks("universal-sculptures")}
    items = [
        ("P035", rebuild_p035(tasks["P035"]), 20.0),
        ("A350", rebuild_a350(tasks["A350"]), 8.0),
        ("A220", rebuild_a220(tasks["A220"]), 8.0),
        ("B070", rebuild_b070(tasks["B070"]), 8.0),
    ]
    W_T, H_T, HDR = 256, 256, 22
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 6) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb, eld) in enumerate(items):
        oy = 6 + row * (H_T + HDR + 6)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 4), f"PASS 8 UNIVERSAL/{sku}   [REF]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/universal-sculptures__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p, el_deg=eld)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sp = os.path.join(CMP_DIR, "pass8_universal_sheet.png")
    canvas.save(sp)
    print(f"DONE -> {sp}", flush=True)


if __name__ == "__main__":
    main()
