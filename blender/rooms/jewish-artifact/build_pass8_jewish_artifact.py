#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Refinement — Jewish Artifact Room (B260, G100, E150):
  1. B260 (Noah's Ark — weakest in jewish-artifact):
     - Lifts faded beige hull & roof canopy into rich gleaming 24K CHAMPAGNE-YELLOW GOLD
       contrasting vividly against bright sterling silver waves & dark recessed animal niches!
  2. G100 (Kiddush Cup & Cover):
     - Enriches gleaming 24K polished gold cup interior, rim & filigree accents + upgrades pale
       chalky plinth to authentic warm golden-tan veined Jerusalem marble matching G100/00.jpg!
  3. E150 (Torah Ark Sculpture):
     - Boosts gleaming 24K gold Star of David, Hebrew Tablets & crown finial against crisp
       bright polished sterling silver Torah Ark doors!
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
from blender.rooms.animals.build_pass8_animals import _edit_pbr_albedo, _import_applied, _make_micro_metal
from blender.rooms.candlesticks.build_pass8_candlesticks import make_warm_jerusalem_tan_marble
from blender.rooms.color.build_pass5_color_lions import img_to_np, save_and_bind, smoothstep

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/jewish-artifact")
CMP_DIR = os.path.join(SCRATCH, "compare/jewish-artifact")
TEX_DIR = os.path.join(SCRATCH, "tex/jewish-artifact")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)


def _boost_judaica_gold_silver(obj, sku, gold_thresh=0.045, orm_rgh_scale=0.78):
    def xform(srgb, m, bsdf):
        r, g, b = srgb[..., 0], srgb[..., 1], srgb[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        gold_m = smoothstep(gold_thresh, gold_thresh + 0.085, r - b) * smoothstep(0.18, 0.36, r)
        crev_m = (1.0 - smoothstep(0.10, 0.24, luma)) * (1.0 - gold_m)
        silv_m = np.clip(1.0 - np.maximum(gold_m, crev_m), 0.0, 1.0)
        gv = np.clip(np.power(np.clip(luma, 0.08, 1.0), 0.74) * 1.15, 0.42, 0.99)
        gold = np.stack([
            np.clip(gv * 1.01, 0.48, 0.99),
            np.clip(gv * 0.88, 0.36, 0.92),
            np.clip(gv * 0.40, 0.12, 0.48),
        ], axis=-1)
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
                orm[..., 1] = np.clip(orm[..., 1] * orm_rgh_scale, 0.12, 0.42)
                orm[..., 2] = np.clip(np.maximum(orm[..., 2], 0.92), 0.86, 0.98)
                save_and_bind(nt.nodes, "orm", orm, os.path.join(TEX_DIR, f"{sku}_p8_orm.png"), colorspace="Non-Color")


def rebuild_ja(task):
    sku = task["fname"]
    obj = _import_applied(task["out_glb"])
    if sku == "B260":
        _boost_judaica_gold_silver(obj, sku, gold_thresh=0.040, orm_rgh_scale=0.72)
    elif sku == "G100":
        _boost_judaica_gold_silver(obj, sku, gold_thresh=0.036, orm_rgh_scale=0.70)
        for i, m in enumerate(list(obj.data.materials)):
            if m and "JerusalemCream" in m.name:
                obj.data.materials[i] = make_warm_jerusalem_tan_marble(m.name, seed=100)
            elif m and ("Brass" in m.name or "PlaqueRim" in m.name):
                obj.data.materials[i] = _make_micro_metal(m.name, (0.95, 0.85, 0.46), metallic=0.97, roughness=0.14, seed=101 + i)
    elif sku == "E150":
        _boost_judaica_gold_silver(obj, sku, gold_thresh=0.042, orm_rgh_scale=0.75)

    out = os.path.join(STAGED_DIR, f"{sku}.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)
    return out


def render_preview(glb_fp, out_png, el_deg=8.0):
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
    tasks = {t["fname"]: t for t in get_room_tasks("jewish-artifact")}
    items = [(s, rebuild_ja(tasks[s])) for s in ("B260", "G100", "E150")]
    W_T, H_T, HDR = 260, 260, 22
    canvas = Image.new("RGB", (W_T * 3 + 16, (H_T + HDR + 6) * len(items) + 8), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    for row, (sku, glb) in enumerate(items):
        oy = 6 + row * (H_T + HDR + 6)
        draw.rectangle([8, oy, W_T * 3 + 8, oy + HDR], fill=(40, 36, 30))
        draw.text((14, oy + 4), f"PASS 8 JEWISH-ARTIFACT/{sku}   [REF]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
        ref = Image.open(tasks[sku]["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
        bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
        canvas.paste(bg, (8, oy + HDR))
        bef_p = f"/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/jewish-artifact__{sku}.png"
        im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, oy + HDR))
        aft_p = os.path.join(CMP_DIR, f"{sku}_after.png")
        render_preview(glb, aft_p)
        im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
        bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, oy + HDR))
    sp = os.path.join(CMP_DIR, "pass8_jewish_artifact_sheet.png")
    canvas.save(sp)
    print(f"DONE -> {sp}", flush=True)


if __name__ == "__main__":
    main()
