#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Rebuild — Mezuzahs Room (ALL 16 Remaining NB3-Only SKUs):
  1. Black-Granite + 24K Gold + Silver + Sapphire (F040, F060, F090, F120, F130, F200, F210):
     - Deepens washed-out grey granite slabs to rich polished JET-BLACK NERO ASSOLUTO GRANITE;
     - Lifts faded gold stars/arches/crowns/scrolls to gleaming 24K CHAMPAGNE-YELLOW GOLD +
       bright sterling silver + vivid royal-blue sapphire cabochons (100% POM-locked)!
  2. Warm Jerusalem Marble + 24K Gold + Silver + Sapphire (F045, F050, F070, F100, F140):
     - Enriches warm honey-veined Jerusalem marble backplates + gleaming 24K gold reliefs &
       vivid cobalt sapphire gems (100% POM-locked)!
  3. Pure Sterling Silver + Sapphire (F100-Silver, F080-S):
     - Polishes to luminous 925 sterling silver with crisp antiqued filigree/Hebrew crevices
       and vivid cobalt sapphire gems!
  4. Rich Patinated Espresso-Bronze + 24K Gold "שלום" + Cobalt Sapphire (F201):
     - Deepens faded brown casing to rich espresso-mahogany bronze matching F201/00.jpg with
       gleaming 24K gold Hebrew letters, crisp scroll & electric royal-blue sapphire!
  5. Kosher Parchment Scroll (Q):
     - Calibrates matte warm cream-parchment klaf (metallic=0, roughness=0.62) matching Q/00.jpg!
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
from blender.rooms.animals.build_pass8_animals import _find_input_image, _import_applied, _lin2srgb, _srgb2lin
from blender.rooms.color.build_pass5_color_lions import img_to_np, save_and_bind, smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/mezuzahs")
CMP_DIR = os.path.join(SCRATCH, "compare/mezuzahs")
TEX_DIR = os.path.join(SCRATCH, "tex/mezuzahs")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)

BLACK_GRANITE_MEZ = ["F040", "F060", "F090", "F120", "F130", "F200", "F210"]
WARM_MARBLE_MEZ = ["F045", "F050", "F070", "F100", "F140"]
SILVER_ONLY_MEZ = ["F100-Silver", "F080-S"]
BRONZE_MEZ = ["F201"]
SCROLL_MEZ = ["Q"]


def rebuild_mezuzah(task):
    sku = task["fname"]
    obj = _import_applied(task["out_glb"])
    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    alb_img = _find_input_image(bsdf, "Base Color")
    orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)

    w, h = alb_img.size
    px = np.array(alb_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    srgb = np.clip(_lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
    r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)

    # Load existing ORM flipped to match Blender pixel orientation (bottom-to-top -> flipud to match srgb!)
    if orm_n:
        orm_raw = np.array(orm_n.image.pixels[:], dtype=np.float32).reshape((orm_n.image.size[1], orm_n.image.size[0], 4))
        ao = np.clip(orm_raw[..., 0], 0.0, 1.0)
        if ao.shape != (h, w):
            ao = np.asarray(Image.fromarray((ao * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR), np.float32) / 255.0
    else:
        ao = np.ones((h, w), np.float32)

    blue_m = smoothstep(0.06, 0.16, b - r) * smoothstep(0.14, 0.34, b)

    if sku in BLACK_GRANITE_MEZ:
        # Jet-black polished granite backplate: dark neutral pixels (luma < 0.28, low chroma)
        gran_m = (1.0 - smoothstep(0.20, 0.34, luma)) * (1.0 - smoothstep(0.06, 0.13, chroma)) * (1.0 - blue_m)
        # Warm 24K gold details (Star of David, archways, filigree, end-caps, scroll ribs)
        gold_m = smoothstep(0.040, 0.115, r - b) * smoothstep(0.18, 0.38, r) * (1.0 - gran_m) * (1.0 - blue_m)
        silv_m = np.clip(1.0 - np.clip(gran_m + gold_m + blue_m, 0.0, 1.0), 0.0, 1.0)

        gran_rgb = np.stack([
            np.clip(r * 0.26 + 0.012, 0.010, 0.09),
            np.clip(g * 0.26 + 0.012, 0.010, 0.09),
            np.clip(b * 0.28 + 0.013, 0.011, 0.10),
        ], axis=-1)
        gv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.74) * 1.15, 0.42, 0.99)
        gold_rgb = np.stack([np.clip(gv * 1.01, 0.48, 0.99), np.clip(gv * 0.88, 0.36, 0.92), np.clip(gv * 0.40, 0.12, 0.48)], axis=-1)
        sv = np.clip(np.power(np.clip(luma, 0.05, 1.0), 0.86) * 1.12, 0.12, 0.98)
        silv_rgb = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        gem_rgb = np.stack([np.clip(r * 0.55, 0.02, 0.40), np.clip(g * 0.78, 0.05, 0.55), np.clip(b * 1.38 + 0.10, 0.25, 0.99)], axis=-1)

        out_srgb = gran_rgb * gran_m[..., None] + gold_rgb * gold_m[..., None] + silv_rgb * silv_m[..., None] + gem_rgb * blue_m[..., None]
        new_met = np.clip(0.04 * gran_m + 0.96 * gold_m + 0.92 * silv_m + 0.04 * blue_m, 0.02, 0.97)
        new_rgh = np.clip(0.15 * gran_m + 0.15 * gold_m + 0.22 * silv_m + 0.08 * blue_m + 0.08 * (1.0 - ao), 0.06, 0.48)

    elif sku in WARM_MARBLE_MEZ:
        # Warm honey-tan marble backplate vs gleaming 24K gold & bright sterling silver relief!
        # Distinguish warm gold/marble vs neutral silver scroll/body
        warm_m = smoothstep(0.045, 0.13, r - b) * (1.0 - blue_m)
        # Keep marble slightly richer warm honey-ochre and gold relief lustrous!
        silv_m = np.clip(1.0 - np.maximum(warm_m, blue_m), 0.0, 1.0)
        # Richer warm honey-gold/marble contrast
        warm_rgb = np.stack([
            np.clip(np.power(np.clip(r, 0.02, 1.0), 0.92) * 1.08, 0.06, 0.98),
            np.clip(np.power(np.clip(g, 0.02, 1.0), 0.95) * 1.00, 0.04, 0.88),
            np.clip(np.power(np.clip(b, 0.01, 1.0), 1.08) * 0.80, 0.02, 0.66),
        ], axis=-1)
        sv = np.clip(np.power(np.clip(luma, 0.04, 1.0), 0.88) * 1.10, 0.08, 0.97)
        silv_rgb = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        gem_rgb = np.stack([np.clip(r * 0.55, 0.02, 0.40), np.clip(g * 0.78, 0.05, 0.55), np.clip(b * 1.38 + 0.10, 0.25, 0.99)], axis=-1)

        out_srgb = warm_rgb * warm_m[..., None] + silv_rgb * silv_m[..., None] + gem_rgb * blue_m[..., None]
        # Moderate metallic on marble-mixed warm pixels, high metallic on silver & bright metallic gold crests
        hi_gold = warm_m * smoothstep(0.55, 0.78, luma)
        new_met = np.clip(0.28 * warm_m + 0.65 * hi_gold + 0.92 * silv_m + 0.04 * blue_m, 0.03, 0.96)
        new_rgh = np.clip(0.20 * warm_m + 0.18 * silv_m + 0.08 * blue_m + 0.10 * (1.0 - ao), 0.06, 0.48)

    elif sku in SILVER_ONLY_MEZ:
        silv_m = np.clip(1.0 - blue_m, 0.0, 1.0)
        crev_m = (1.0 - smoothstep(0.14, 0.30, luma)) * silv_m
        bright_m = silv_m * (1.0 - crev_m)
        sv = np.clip(np.power(np.clip(luma, 0.06, 1.0), 0.85) * 1.12, 0.14, 0.97)
        silv_rgb = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        crev_rgb = np.power(np.clip(srgb, 0.005, 1.0), 1.25) * 0.76
        gem_rgb = np.stack([np.clip(r * 0.50, 0.02, 0.35), np.clip(g * 0.75, 0.04, 0.50), np.clip(b * 1.42 + 0.12, 0.28, 0.99)], axis=-1)
        out_srgb = silv_rgb * bright_m[..., None] + crev_rgb * crev_m[..., None] + gem_rgb * blue_m[..., None]
        new_met = np.clip(0.95 * bright_m + 0.75 * crev_m + 0.04 * blue_m, 0.03, 0.96)
        new_rgh = np.clip(0.18 * bright_m + 0.38 * crev_m + 0.08 * blue_m + 0.08 * (1.0 - ao), 0.06, 0.52)

    elif sku in BRONZE_MEZ:
        # F201: Deep rich espresso-mahogany patinated bronze + bright 24K gold "שלום" + silver scroll + electric cobalt sapphire!
        silv_m = (1.0 - smoothstep(0.055, 0.12, r - b)) * smoothstep(0.32, 0.56, luma) * (1.0 - blue_m)
        gold_m = smoothstep(0.08, 0.18, r - b) * smoothstep(0.42, 0.62, luma) * (1.0 - blue_m) * (1.0 - silv_m)
        brnz_m = np.clip(1.0 - np.clip(silv_m + gold_m + blue_m, 0.0, 1.0), 0.0, 1.0)
        # Deep espresso-mahogany brown bronze matching F201/00.jpg!
        brnz_rgb = np.stack([
            np.clip(np.power(np.clip(r, 0.01, 1.0), 1.38) * 0.76, 0.03, 0.42),
            np.clip(np.power(np.clip(g, 0.01, 1.0), 1.55) * 0.58, 0.015, 0.24),
            np.clip(np.power(np.clip(b, 0.01, 1.0), 1.65) * 0.46, 0.01, 0.16),
        ], axis=-1)
        gv = np.clip(np.power(np.clip(luma, 0.20, 1.0), 0.70) * 1.15, 0.52, 0.99)
        gold_rgb = np.stack([np.clip(gv * 1.02, 0.58, 0.99), np.clip(gv * 0.88, 0.44, 0.92), np.clip(gv * 0.38, 0.14, 0.46)], axis=-1)
        silv_rgb = np.clip(srgb * 1.12, 0.10, 0.98)
        gem_rgb = np.stack([np.clip(r * 0.35, 0.01, 0.25), np.clip(g * 0.65, 0.04, 0.48), np.clip(b * 1.48 + 0.18, 0.45, 0.99)], axis=-1)
        out_srgb = brnz_rgb * brnz_m[..., None] + gold_rgb * gold_m[..., None] + silv_rgb * silv_m[..., None] + gem_rgb * blue_m[..., None]
        new_met = np.clip(0.82 * brnz_m + 0.96 * gold_m + 0.90 * silv_m + 0.04 * blue_m, 0.03, 0.97)
        new_rgh = np.clip(0.22 * brnz_m + 0.14 * gold_m + 0.20 * silv_m + 0.07 * blue_m + 0.08 * (1.0 - ao), 0.05, 0.46)

    else:
        # Q: Authentic warm matte cream-parchment klaf scroll (metallic=0, roughness=0.62)
        out_srgb = np.stack([
            np.clip(r * 1.03, 0.04, 0.92),
            np.clip(g * 0.98, 0.03, 0.84),
            np.clip(b * 0.86, 0.02, 0.70),
        ], axis=-1)
        new_met = np.zeros_like(ao)
        new_rgh = np.clip(0.62 + 0.12 * (1.0 - ao), 0.52, 0.80)

    px[:, :, :3] = _srgb2lin(np.clip(out_srgb, 0.008, 0.995))
    alb_img.pixels[:] = px.ravel()
    alb_img.pack()

    # Save updated ORM (flip back to top-to-bottom for PIL!)
    new_orm = np.stack([ao, new_rgh, new_met, np.ones_like(ao)], axis=-1)
    save_and_bind(nt.nodes, "orm", np.flipud(new_orm), os.path.join(TEX_DIR, f"{sku}_p8_orm.png"), colorspace="Non-Color")

    out = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png):
    reset_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 14
    sc.render.resolution_x = 220; sc.render.resolution_y = 220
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
    el = math.radians(4.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("mezuzahs")}
    all_skus = BLACK_GRANITE_MEZ + WARM_MARBLE_MEZ + SILVER_ONLY_MEZ + BRONZE_MEZ + SCROLL_MEZ
    built = {}
    for sku in all_skus:
        out = rebuild_mezuzah(tasks[sku])
        built[sku] = out
        print(f"[mezuzahs/{sku}] built -> {os.path.getsize(out)//1024} KB", flush=True)

    # Render 10-SKU visual sheet covering every family (REF | BEFORE | AFTER)
    sample = ["F060", "F120", "F200", "F210", "F040", "F130", "F100", "F070", "F100-Silver", "F201"]
    W_T, H_T, HDR = 220, 220, 22
    COL_W = W_T * 3 + 10
    ROW_H = H_T + HDR + 6
    canvas = Image.new("RGB", (COL_W * 2 + 16, ROW_H * ((len(sample) + 1) // 2) + 12), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for j, sku in enumerate(sample):
        ox = 8 + (j % 2) * (COL_W + 8)
        oy = 6 + (j // 2) * ROW_H
        draw.rectangle([ox, oy, ox + COL_W - 2, oy + HDR], fill=(40, 36, 30))
        draw.text((ox + 5, oy + 4), f"PASS 8 MEZUZAHS/{sku}  [REF | BEFORE | AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (ox, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/mezuzahs__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (ox + W_T + 3, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(built[sku], aft_p)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (ox + W_T * 2 + 6, oy + HDR))
    sp = os.path.join(CMP_DIR, "pass8_mezuzahs_sheet.png")
    canvas.save(sp)
    print(f"Saved {sp} ({len(built)} mezuzahs upgraded!)", flush=True)


if __name__ == "__main__":
    main()
