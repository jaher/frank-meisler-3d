#!/usr/bin/env python3
"""
Pass 8 Deep Likeness Refinement — Gulf Room (UAE-1 Sphere of the Emirates):
  - Upgrades helical desert-dune swirl pedestal (FM_UAE-1_SwirlGold) from slightly dark
    coarse brass to luminous MIRROR-SATIN PALE CHAMPAGNE-SILVER-GOLD matching refs/gulf/UAE-1/00.jpg!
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
from blender.rooms.animals.build_pass8_animals import _import_applied, _make_micro_metal

SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8"
STAGED_DIR = os.path.join(SCRATCH, "staged/gulf")
CMP_DIR = os.path.join(SCRATCH, "compare/gulf")
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(CMP_DIR, exist_ok=True)


def main():
    tasks = {t["fname"]: t for t in get_room_tasks("gulf")}
    task = tasks["UAE-1"]
    obj = _import_applied(task["out_glb"])
    for i, m in enumerate(list(obj.data.materials)):
        if m and "SwirlGold" in m.name:
            # Sleek mirror-satin pale champagne-silver-gold desert-dune swirl matching UAE-1/00.jpg!
            obj.data.materials[i] = _make_micro_metal(
                m.name, (0.94, 0.89, 0.68), metallic=0.98, roughness=0.11, seed=901, normal_str=0.06
            )
    out = os.path.join(STAGED_DIR, "UAE-1.glb")
    normalize_and_export_glb(out, task["dims_cm"], preserve_aspect=True)

    # Render comparison preview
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
    bpy.ops.import_scene.gltf(filepath=out)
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
    el = math.radians(10.0)
    loc = ctr + Vector((0.0, -dist*math.cos(el), dist*math.sin(el)))
    co.location = loc; co.rotation_euler = (ctr-loc).to_track_quat("-Z","Y").to_euler()
    aft_p = os.path.join(CMP_DIR, "UAE-1_after.png")
    sc.render.filepath = aft_p; bpy.ops.render.render(write_still=True)

    W_T, H_T, HDR = 280, 280, 22
    canvas = Image.new("RGB", (W_T * 3 + 16, H_T + HDR + 14), (22, 22, 26))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([8, 6, W_T * 3 + 8, 6 + HDR], fill=(40, 36, 30))
    draw.text((14, 10), "PASS 8 GULF/UAE-1   [REF]   |   [BEFORE]   |   [PASS 8 AFTER]", fill=(245, 215, 125))
    ref = Image.open(task["ref_photo"]).convert("RGB"); ref.thumbnail((W_T, H_T))
    bg = Image.new("RGB", (W_T, H_T), (242, 242, 242)); bg.paste(ref, ((W_T - ref.width)//2, (H_T - ref.height)//2))
    canvas.paste(bg, (8, 6 + HDR))
    bef_p = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass8_audit/renders/gulf__UAE-1.png"
    im_b = Image.open(bef_p).convert("RGBA"); bg_b = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
    bg_b.alpha_composite(im_b.resize((W_T, H_T))); canvas.paste(bg_b.convert("RGB"), (8 + W_T + 4, 6 + HDR))
    im_a = Image.open(aft_p).convert("RGBA"); bg_a = Image.new("RGBA", (W_T, H_T), (210, 210, 214, 255))
    bg_a.alpha_composite(im_a.resize((W_T, H_T))); canvas.paste(bg_a.convert("RGB"), (8 + W_T * 2 + 8, 6 + HDR))
    sp = os.path.join(CMP_DIR, "pass8_gulf_sheet.png")
    canvas.save(sp)
    print(f"DONE -> {sp}", flush=True)


if __name__ == "__main__":
    main()
