#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Refinement — Jerusalem Room (M03A, M03B, K200, K200-2, WA-003):
  - M03A & M03B (Jerusalem Trophies — preserving RevolveGlobe pivot & unified full-sphere POM atlas!):
      Lifts slightly dark pewter-grey upper/lower sterling silver city walls to bright luminous
      polished sterling silver matching refs/jerusalem/M03A/00.jpg & M03B/00.jpg, enriches warm
      champagne-24K gold domes, engraved Hebrew ribbon & JERUSALEM brass plaque, and deepens
      speckled charcoal granite (M03A) / warm rose-terracotta veined marble (M03B) pedestal contrast!
  - K200 (Medium Jerusalem Sphere — silver & gold, RevolveGlobe & unified POM atlas intact):
      Brightens sterling silver masonry & champagne-24K gold domes uniformly across both top and
      bottom halves to match the gleaming silver-white & warm gold contrast of K200/00.jpg!
  - K200-2 (Medium Bronze Jerusalem Sphere — RevolveGlobe & unified POM atlas intact):
      Lifts warm burnished antique-bronze highlights uniformly across both top and bottom halves so
      carved architectural arches, domes, and towers read cleanly like K200-2/00.jpg!
  - WA-003 (Carved Jerusalem Sphere Wall Relief):
      Boosts warm bronze-gold patinated backdrop & crisp bright sterling-silver carved Old City
      relief ridges with deep shadow crevices (100% locked to WA-003-height.webp POM map)!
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
from blender.rooms.animals.build_pass8_animals import _find_input_image, _lin2srgb, _srgb2lin
from blender.rooms.color.build_pass5_color_lions import smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/jerusalem")
CMP_DIR = os.path.join(SCRATCH, "compare/jerusalem")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)


def _edit_mat_albedo(mat, fn):
    if not mat or not mat.use_nodes:
        return
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    img = _find_input_image(bsdf, "Base Color") if bsdf else None
    if not img:
        return
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    srgb = np.clip(_lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
    out = np.clip(fn(srgb), 0.008, 0.995)
    px[:, :, :3] = _srgb2lin(out)
    img.pixels[:] = px.ravel()
    img.pack()


def rebuild_jerusalem_sku(task):
    sku = task["fname"]
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=task["out_glb"])
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    # Measure exact live bounds (keeping RevolveGlobe object & hierarchy intact!)
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn.x, mn.y, mn.z = min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)
            mx.x, mx.y, mx.z = max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)
    live_dims_cm = {
        "height": round((mx.z - mn.z) * 100.0, 2),
        "width": round((mx.x - mn.x) * 100.0, 2),
        "length": round((mx.y - mn.y) * 100.0, 2),
    }

    all_mats = {m for o in objs for m in o.data.materials if m}

    if sku in ("M03A", "M03B", "K200"):
        def lift_silver_gold_atlas(srgb):
            r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            # Preserve crisp dark architectural windows, mortar joints & shadows up to luma=0.34!
            gold_m = smoothstep(0.065, 0.16, r - b) * smoothstep(0.24, 0.44, r)
            crev_m = 1.0 - smoothstep(0.18, 0.36, luma)
            silv_m = np.clip(1.0 - np.maximum(gold_m, crev_m), 0.0, 1.0)

            # Balanced luminous sterling silver keeping EVERY window & carved stone joint razor-sharp!
            sv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.86) * 1.11, 0.14, 0.96)
            silv = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.97)], axis=-1)
            # Subtle refined champagne-gold domes (never brassy/orange!)
            gv = np.clip(np.power(np.clip(luma, 0.10, 1.0), 0.84) * 1.10, 0.26, 0.98)
            gold = np.stack([np.clip(gv * 1.01, 0.32, 0.98), np.clip(gv * 0.91, 0.26, 0.93), np.clip(gv * 0.56, 0.14, 0.64)], axis=-1)
            # Deep crisp dark carved crevices matching studio photos!
            crev = np.power(np.clip(srgb, 0.005, 1.0), 1.12) * 0.88
            return silv * silv_m[..., None] + gold * gold_m[..., None] + crev * crev_m[..., None]

        for m in all_mats:
            if "PhotoSphere" in m.name:
                _edit_mat_albedo(m, lift_silver_gold_atlas)
            elif "CharcoalGranite" in m.name:
                # Deeper speckled charcoal granite pedestal matching M03A/00.jpg
                _edit_mat_albedo(m, lambda s: np.power(np.clip(s, 0.01, 1.0), 1.18) * 0.78)
            elif "RoseMarble" in m.name:
                # Richer warm terracotta-rose veined marble matching M03B/00.jpg (less pale pink)
                _edit_mat_albedo(m, lambda s: np.stack([
                    np.clip(s[..., 0] * 0.98, 0.05, 0.92),
                    np.clip(s[..., 1] * 0.88, 0.03, 0.78),
                    np.clip(s[..., 2] * 0.82, 0.02, 0.70),
                ], axis=-1))

    elif sku == "K200-2":
        def lift_bronze_atlas(srgb):
            r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            # Authentic dark espresso-chocolate antique bronze with subtle pale burnished-bronze specular crests (NEVER orange!)
            crev_m = 1.0 - smoothstep(0.14, 0.30, luma)
            hi_m = smoothstep(0.42, 0.68, luma)
            crev = np.power(np.clip(srgb, 0.005, 1.0), 1.15) * 0.84
            mid = np.stack([
                np.clip(r * 0.98, 0.04, 0.72),
                np.clip(g * 0.98, 0.03, 0.62),
                np.clip(b * 1.06, 0.02, 0.48),
            ], axis=-1)
            # Burnished champagne-pewter bronze edge highlights matching K200-2/00.jpg!
            hi = np.stack([
                np.clip(r * 1.12, 0.12, 0.94),
                np.clip(g * 1.14, 0.10, 0.88),
                np.clip(b * 1.24, 0.08, 0.74),
            ], axis=-1)
            return crev * crev_m[..., None] + (mid * (1.0 - hi_m[..., None]) + hi * hi_m[..., None]) * (1.0 - crev_m[..., None])

        for m in all_mats:
            if "PhotoSphere" in m.name:
                _edit_mat_albedo(m, lift_bronze_atlas)

    elif sku == "WA-003":
        def enhance_wa003(srgb):
            r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            # Rich warm golden-bronze patinated border vs bright luminous silver sphere relief & deep dark carved fissures!
            warm_m = smoothstep(0.055, 0.14, r - b) * (1.0 - smoothstep(0.62, 0.82, luma))
            dark_m = 1.0 - smoothstep(0.16, 0.34, luma)
            silv_m = np.clip(1.0 - np.maximum(warm_m, dark_m), 0.0, 1.0)
            warm = np.stack([
                np.clip(r * 1.14, 0.04, 0.95),
                np.clip(g * 1.02, 0.03, 0.82),
                np.clip(b * 0.72, 0.015, 0.52),
            ], axis=-1)
            silv = np.clip(np.power(np.clip(srgb, 0.02, 1.0), 0.84) * 1.12, 0.08, 0.98)
            dark = np.power(np.clip(srgb, 0.005, 1.0), 1.35) * 0.72
            return warm * warm_m[..., None] + silv * silv_m[..., None] + dark * dark_m[..., None]

        for m in all_mats:
            if "FM_WA" in m.name:
                _edit_mat_albedo(m, enhance_wa003)

    out = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out, live_dims_cm, preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png, el_deg=10.0):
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
    el = math.radians(el_deg)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("jerusalem")}
    skus = ["M03A", "M03B", "K200", "K200-2", "WA-003"]
    W_T, H_T, HDR = 260, 260, 22
    canvas = Image.new("RGB", (W_T * 4 + 20, (H_T + HDR + 6) * len(skus) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, sku in enumerate(skus):
        glb = rebuild_jerusalem_sku(tasks[sku])
        oy = 6 + row * (H_T + HDR + 6)
        draw.rectangle([8, oy, W_T * 4 + 12, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 4), f"PASS 8 JERUSALEM/{sku}   [REF]   |   [BEFORE]   |   [AFTER FRONT]   |   [AFTER TOP-DOWN +72]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/jerusalem__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p, el_deg=8.0)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
        top_p = os.path.join(CMP_DIR, f"{sku}_top.png")
        render_preview(glb, top_p, el_deg=72.0 if sku != "WA-003" else 28.0)
        im_t = Image.open(top_p).convert("RGBA"); bg_t = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_t.alpha_composite(im_t.resize((W_T, H_T))); canvas.paste(bg_t.convert("RGB"), (8 + W_T * 3 + 12, oy + HDR))
        print(f"[jerusalem/{sku}] DONE -> {os.path.getsize(glb)//1024} KB", flush=True)
    sp = os.path.join(CMP_DIR, "pass8_jerusalem_sheet.png")
    canvas.save(sp)
    print(f"Saved {sp}", flush=True)


if __name__ == "__main__":
    main()
