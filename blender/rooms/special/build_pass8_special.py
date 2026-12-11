#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Refinement — Special Room (Z, B250; B495-2 untouched!):
  1. Z ("NORTH POLE 2017" English Dedication Plaque):
     - Deepens low-contrast engraved letter grooves to rich oxidized dark espresso-bronze
       (metallic=0.35, roughness=0.58) against a gleaming bright champagne-24K polished gold
       plate (metallic=0.97, roughness=0.14) so "NORTH POLE 2017" reads razor-sharp like 00.jpg!
  2. B250 (Noah's Ark Wall Plaque — previously NB3-only single-mat):
     - Lifts faded beige Ark hull, prow dove & domed pavilion into gleaming 24K champagne-gold
       contrasting cleanly against bright sterling silver waves & recessed dark niches!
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
from blender.rooms.animals.build_pass8_animals import _edit_pbr_albedo, _find_input_image, _import_applied, _lin2srgb, _srgb2lin
from blender.rooms.color.build_pass5_color_lions import img_to_np, save_and_bind, smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/special")
CMP_DIR = os.path.join(SCRATCH, "compare/special")
TEX_DIR = os.path.join(SCRATCH, "tex/special")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def rebuild_z(task):
    obj = _import_applied(task["out_glb"])
    mat = obj.data.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    alb_img = _find_input_image(bsdf, "Base Color")
    orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)

    w, h = alb_img.size
    px = np.array(alb_img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    srgb = np.clip(_lin2srgb(np.clip(px[:, :, :3], 0.0, 1.0)), 0.0, 1.0)
    luma = 0.299 * srgb[..., 0] + 0.587 * srgb[..., 1] + 0.114 * srgb[..., 2]

    # Detect engraved "NORTH POLE 2017" letter & border recesses cleanly (darker pixels & lower AO in ORM!)
    if orm_n:
        orm_raw = np.array(orm_n.image.pixels[:], dtype=np.float32).reshape((orm_n.image.size[1], orm_n.image.size[0], 4))
        ao = np.clip(orm_raw[..., 0], 0.0, 1.0)
    else:
        ao = np.ones((h, w), np.float32)

    # Engraved grooves have both reduced AO (< 0.85) and darker luma (< 0.78)
    engr_m = np.clip(np.maximum(1.0 - smoothstep(0.62, 0.80, luma), 1.0 - smoothstep(0.65, 0.88, ao)), 0.0, 1.0)
    plate_m = np.clip(1.0 - engr_m, 0.0, 1.0)

    # Crisp dark oxidized espresso-bronze lettering matching real Frank Meisler plaque engraving!
    dark_l = np.clip(0.05 + 0.08 * np.power(np.clip(luma, 0.0, 1.0), 1.5), 0.04, 0.14)
    engr_rgb = np.stack([dark_l * 1.15, dark_l * 0.72, dark_l * 0.28], axis=-1)

    # Gleaming luminous champagne-24K polished brass plate preserving fine micro-grain!
    pv = np.clip(0.86 + 0.14 * ((luma - 0.75) / 0.25), 0.78, 0.99)
    plate_rgb = np.stack([np.clip(pv * 1.01, 0.82, 0.99), np.clip(pv * 0.89, 0.70, 0.93), np.clip(pv * 0.46, 0.30, 0.56)], axis=-1)

    out_srgb = plate_rgb * plate_m[..., None] + engr_rgb * engr_m[..., None]
    px[:, :, :3] = _srgb2lin(np.clip(out_srgb, 0.008, 0.995))
    alb_img.pixels[:] = px.ravel()
    alb_img.pack()

    new_rgh = np.clip(0.14 * plate_m + 0.58 * engr_m + 0.08 * (1.0 - ao), 0.10, 0.68)
    new_met = np.clip(0.97 * plate_m + 0.32 * engr_m, 0.25, 0.98)
    new_orm = np.stack([ao, new_rgh, new_met, np.ones_like(ao)], axis=-1)
    save_and_bind(nt.nodes, "orm", np.flipud(new_orm), os.path.join(TEX_DIR, "Z_p8_orm.png"), colorspace="Non-Color")

    out = os.path.join(STAGED_DIR, "Z.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def rebuild_b250(task):
    obj = _import_applied(task["out_glb"])

    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(0.045, 0.13, r - b) * smoothstep(0.18, 0.38, r)
        crev_m = (1.0 - smoothstep(0.10, 0.24, luma)) * (1.0 - gold_m)
        silv_m = np.clip(1.0 - np.maximum(gold_m, crev_m), 0.0, 1.0)
        gv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.74) * 1.15, 0.42, 0.99)
        gold = np.stack([np.clip(gv * 1.01, 0.48, 0.99), np.clip(gv * 0.88, 0.36, 0.92), np.clip(gv * 0.40, 0.12, 0.48)], axis=-1)
        sv = np.clip(np.power(np.clip(luma, 0.06, 1.0), 0.86) * 1.10, 0.14, 0.97)
        silv = np.stack([sv * 0.99, sv * 0.995, np.clip(sv * 1.01, 0.0, 0.98)], axis=-1)
        crev = np.power(np.clip(srgb, 0.005, 1.0), 1.18) * 0.82
        return gold * gold_m[..., None] + silv * silv_m[..., None] + crev * crev_m[..., None]

    _edit_pbr_albedo(obj, xform)
    for m in obj.data.materials:
        if m and m.name.startswith("FM_PBR_") and m.use_nodes:
            nt = m.node_tree
            orm_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and "orm" in n.image.name.lower() and "normal" not in n.image.name.lower()), None)
            if orm_n:
                orm = img_to_np(orm_n.image)
                orm[..., 1] = np.clip(orm[..., 1] * 0.74, 0.12, 0.42)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.92), 0.86, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, "B250_p8_orm.png"), colorspace="Non-Color")

    out = os.path.join(STAGED_DIR, "B250.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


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
    dist = max((sz.z*0.5)/math.tan(fov_v*0.5)*1.24, (sz.x*0.5)/math.tan(fov_v*0.5)*1.24, 0.06) + sz.y*0.55
    el = math.radians(4.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    sc.render.filepath = out_png; bpy.ops.render.render(write_still=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("special")}
    items = [("Z", rebuild_z(tasks["Z"])), ("B250", rebuild_b250(tasks["B250"]))]
    W_T, H_T, HDR = 280, 280, 22
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 6) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb) in enumerate(items):
        oy = 6 + row * (H_T + HDR + 6)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 4), f"PASS 8 SPECIAL/{sku}   [REF]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/special__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sp = os.path.join(CMP_DIR, "pass8_special_sheet.png")
    canvas.save(sp)
    print(f"DONE -> {sp}", flush=True)


if __name__ == "__main__":
    main()
