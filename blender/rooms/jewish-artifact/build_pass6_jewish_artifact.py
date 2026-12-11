#!/usr/bin/env python3
"""
Pass 6 Deep Likeness Plinth Rebuilds for `jewish-artifact` (5 Weakest Remaining Pieces):
  1. G100 (Kiddush Cup & Salt/Challah Cover): Warm honey-cream veined Jerusalem marble tray +
     4 turned 24K brass bun feet + framed authentic sculpted Hebrew plaque ("שבת שלום")!
  2. A110 (Hands Tree Bronze): Crisp 2-tier beveled rich dark brown-bronze Emperador marble
     plinth + 4 turned 24K brass bun feet!
  3. B460 (Torah Scroll Display): Crisp beveled Nero Assoluto granite base + English brass
     front plaque ("TORAH")!
  4. B400 (Passover Seder Ark): Crisp 2-tier beveled Nero Assoluto granite base + floating
     24K gold Frank Meisler signature!
  5. G050 (Jerusalem Dreidel): Crisp beveled Nero Assoluto granite plinth + floating 24K gold
     signature!
"""

import importlib.util
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.mesh_utils import join_objects, make_beveled_box, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_black_granite_mat

_spec_rs = importlib.util.spec_from_file_location(
    "build_russian_spheres_hybrid",
    "/workspace/blender/rooms/universal-sculptures/build_russian_spheres_hybrid.py",
)
_mod_rs = importlib.util.module_from_spec(_spec_rs)
_spec_rs.loader.exec_module(_mod_rs)
make_veined_marble_mat = _mod_rs.make_veined_marble_mat
make_english_cartouche_plaque = _mod_rs.make_english_cartouche_plaque

_spec_jr = importlib.util.spec_from_file_location(
    "build_jerusalem_spheres_hybrid",
    "/workspace/blender/rooms/jerusalem/build_jerusalem_spheres_hybrid.py",
)
_mod_jr = importlib.util.module_from_spec(_spec_jr)
_spec_jr.loader.exec_module(_mod_jr)
make_brass_mat = _mod_jr.make_brass_mat
make_turned_foot = _mod_jr.make_turned_foot

_spec_an = importlib.util.spec_from_file_location(
    "build_pass4_animals_hybrids",
    "/workspace/blender/rooms/animals/build_pass4_animals_hybrids.py",
)
_mod_an = importlib.util.module_from_spec(_spec_an)
_spec_an.loader.exec_module(_mod_an)
make_crisp_gold_sig_quad = _mod_an.make_crisp_gold_sig_quad

PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/jewish-artifact")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/jewish-artifact")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def unify_uvs(parts):
    for p in parts:
        while len(p.data.uv_layers) > 1:
            p.data.uv_layers.remove(p.data.uv_layers[-1])
        if p.data.uv_layers:
            p.data.uv_layers[0].name = "UVMap"
        else:
            p.data.uv_layers.new(name="UVMap")


def import_and_dims(sku):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=f"/workspace/models/jewish-artifact/{sku}.glb")
    sculpt = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = sculpt
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    xs = [v.co.x for v in sculpt.data.vertices]
    ys = [v.co.y for v in sculpt.data.vertices]
    zs = [v.co.z for v in sculpt.data.vertices]
    dims_cm = {
        "height": round((max(zs) - min(zs)) * 100.0, 2),
        "width": round((max(xs) - min(xs)) * 100.0, 2),
        "length": round((max(ys) - min(ys)) * 100.0, 2),
    }
    return sculpt, dims_cm


def finish(sku, parts, dims_cm):
    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")
    render_verification_views(
        sku, f"/workspace/meisler-nanobanana/all/{sku}-enhanced_photo.png",
        os.path.join(OUT_CMP, f"{sku}_pass6_after.png"),
        front_az_deg=0.0, front_elev_deg=12.0, alt_az_deg=34.0, alt_elev_deg=20.0,
        samples=28, res=512, dist_mult=2.45,
    )
    normalize_and_export_glb(os.path.join(OUT_STG, f"{sku}.glb"), dims_cm, preserve_aspect=True)
    print(f"[{sku}] Pass 6 jewish-artifact DONE!", flush=True)


def make_hebrew_shabbat_plaque(cx, y_front, cz, pw=0.044, ph=0.0086, depth=0.0016):
    """Crisp antique-gold & darkened-recess authentic Hebrew 'שבת שלום' cartouche plaque."""
    from PIL import Image, ImageDraw, ImageFont, features
    import numpy as np

    w, h = 768, 160
    img = Image.new("RGB", (w, h), (42, 31, 14))
    draw = ImageDraw.Draw(img)
    # Ornate antique gold outer double border & corner rivet rings
    draw.rounded_rectangle([4, 4, w - 5, h - 5], radius=24, outline=(218, 178, 78), width=10)
    draw.rounded_rectangle([18, 16, w - 19, h - 17], radius=16, outline=(175, 138, 52), width=4)
    # End rivets matching real photo
    for rx in (44, w - 45):
        draw.ellipse([rx - 18, h // 2 - 18, rx + 18, h // 2 + 18], fill=(224, 185, 86), outline=(112, 82, 28), width=4)
        draw.ellipse([rx - 7, h // 2 - 7, rx + 7, h // 2 + 7], fill=(248, 224, 148))

    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 96)
    txt = "שבת שלום" if features.check("raqm") else "םולש תבש"
    bb = draw.textbbox((0, 0), txt, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (w - tw) // 2 - bb[0]
    ty = (h - th) // 2 - bb[1] - 2
    # Deep shadow + raised antique gold Hebrew lettering
    draw.text((tx + 3, ty + 4), txt, font=font, fill=(22, 15, 6))
    draw.text((tx, ty), txt, font=font, fill=(238, 200, 96))

    tex_path = os.path.join(OUT_CMP, "G100_shabbat_shalom_plaque.png")
    img.save(tex_path)
    # Create relief height map (bright gold raised, dark recessed)
    gray = np.asarray(img.convert("L"), dtype=np.float32) / 255.0
    orm = np.zeros((h, w, 3), dtype=np.uint8)
    orm[..., 0] = np.clip(180 + gray * 75, 0, 255).astype(np.uint8)       # AO
    orm[..., 1] = np.clip((0.55 - gray * 0.34) * 255, 0, 255).astype(np.uint8)  # Roughness (polished gold letters, matte recess)
    orm[..., 2] = np.clip((0.25 + gray * 0.72) * 255, 0, 255).astype(np.uint8)  # Metallic
    orm_path = os.path.join(OUT_CMP, "G100_shabbat_shalom_orm.png")
    Image.fromarray(orm).save(orm_path)

    mat_brass = make_brass_mat("FM_G100_PlaqueRim", rgb=(0.82, 0.64, 0.24), roughness=0.24, seed=103)
    mat_face = bpy.data.materials.new("FM_G100_ShabbatPlaque")
    mat_face.use_nodes = True
    nt = mat_face.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.image = bpy.data.images.load(tex_path)
    tex_col.image.pack()
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(orm_path)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    tex_orm.image.pack()
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.0012
    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(sep.outputs["Red"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    backing = make_beveled_box("G100_PlaqueBacking", (pw, depth, ph), (cx, y_front - depth * 0.5, cz), bevel=0.0004, mat=mat_brass)
    # Front face quad cleanly facing -Y
    bm = bmesh.new()
    v0 = bm.verts.new((cx - pw * 0.49, y_front - depth - 0.00018, cz - ph * 0.47))
    v1 = bm.verts.new((cx + pw * 0.49, y_front - depth - 0.00018, cz - ph * 0.47))
    v2 = bm.verts.new((cx + pw * 0.49, y_front - depth - 0.00018, cz + ph * 0.47))
    v3 = bm.verts.new((cx - pw * 0.49, y_front - depth - 0.00018, cz + ph * 0.47))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new("G100_PlaqueFace")
    bm.to_mesh(me)
    bm.free()
    face_obj = bpy.data.objects.new("G100_PlaqueFace", me)
    bpy.context.collection.objects.link(face_obj)
    face_obj.data.materials.append(mat_face)
    return [backing, face_obj]


def build_G100():
    sku = "G100"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    # Delete ONLY the old blurry marble tray & feet under the left Kiddush cup (x < 0.0145, z < 0.0224),
    # preserving 100% of the Kiddush cup AND 100% of the leaning hexagonal mosaic pyramid lid on the right!
    del_v = [
        v for v in bm.verts
        if v.co.z < 0.0224 and v.co.x < 0.0145 and not (v.co.x > 0.004 and v.co.y < -0.0275 and v.co.z > 0.010)
    ]
    bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_cream = make_veined_marble_mat(
        "FM_G100_JerusalemCream",
        base_rgb=(0.84, 0.74, 0.61),
        vein_dark_rgb=(0.56, 0.43, 0.31),
        vein_white_rgb=(0.95, 0.91, 0.84),
        seed=100, white_vein_gain=0.35,
    )
    mat_brass = make_brass_mat("FM_G100_Brass", rgb=(0.86, 0.68, 0.25), roughness=0.20, seed=101)
    cx, cy = -0.0346, 0.0155
    box_w, box_d, box_h = 0.0982, 0.0842, 0.0148
    feet_h = 0.0080
    z_slab0 = feet_h - 0.0004
    parts = [
        sculpt,
        make_beveled_box("G100_Tray", (box_w, box_d, box_h), (cx, cy, z_slab0 + box_h * 0.5), bevel=0.0012, mat=mat_cream),
    ]
    parts.extend(make_hebrew_shabbat_plaque(cx=cx, y_front=cy - box_d * 0.5, cz=z_slab0 + box_h * 0.50, pw=0.046, ph=0.0086, depth=0.0016))
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"G100_Foot_{idx}", cx + sx * (box_w * 0.5 - 0.011), cy + sy * (box_d * 0.5 - 0.011),
            0.0, r_top=0.0064, r_bot=0.0072, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
        ))
    finish(sku, parts, dims_cm)


def build_A110():
    sku = "A110"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0765], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_brown = make_veined_marble_mat(
        "FM_A110_DarkEmperador",
        base_rgb=(0.24, 0.15, 0.11),
        vein_dark_rgb=(0.09, 0.05, 0.035),
        vein_white_rgb=(0.52, 0.42, 0.34),
        seed=110, white_vein_gain=0.25,
    )
    mat_brass = make_brass_mat("FM_A110_BrassFeet", rgb=(0.84, 0.64, 0.24), roughness=0.22, seed=111)
    feet_h = 0.010
    parts = [
        sculpt,
        make_beveled_box("A110_Lower", (0.191, 0.224, 0.036), (0.0, 0.0, feet_h - 0.0005 + 0.018), bevel=0.0022, mat=mat_brown),
        make_beveled_box("A110_Upper", (0.134, 0.155, 0.034), (0.0, -0.0004, 0.0445 + 0.017), bevel=0.0018, mat=mat_brown),
    ]
    for idx, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        parts.append(make_turned_foot(
            f"A110_Foot_{idx}", sx * 0.078, sy * 0.094,
            0.0, r_top=0.0075, r_bot=0.0085, h=feet_h + 0.0006, mat=mat_brass, stepped=False,
        ))
    finish(sku, parts, dims_cm)


def build_B460():
    sku = "B460"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0465], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_B460_NeroAssoluto")
    box_w, box_d, box_h = 0.320, 0.070, 0.0472
    parts = [
        sculpt,
        make_beveled_box("B460_Base", (box_w, box_d, box_h), (0.0, 0.0, box_h * 0.5), bevel=0.0018, mat=mat_nero),
        make_english_cartouche_plaque(sku, "TORAH", 0.064, 0.018, 0.0, -box_d * 0.5 - 0.0014, box_h * 0.50),
    ]
    finish(sku, parts, dims_cm)


def build_B400():
    sku = "B400"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0510], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_B400_NeroAssoluto")
    parts = [
        sculpt,
        make_beveled_box("B400_Lower", (0.292, 0.132, 0.029), (0.0, 0.023, 0.0145), bevel=0.0018, mat=mat_nero),
        make_beveled_box("B400_Upper", (0.254, 0.104, 0.024), (0.0, 0.021, 0.0285 + 0.012), bevel=0.0016, mat=mat_nero),
        make_crisp_gold_sig_quad(sku, width=0.040, cx=-0.085, cz=0.0145, y_front=0.023 - 0.066 - 0.0014),
    ]
    finish(sku, parts, dims_cm)


def build_G050():
    sku = "G050"
    sculpt, dims_cm = import_and_dims(sku)
    bm = bmesh.new()
    bm.from_mesh(sculpt.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.0268], context="VERTS")
    bm.to_mesh(sculpt.data)
    bm.free()
    sculpt.data.update()

    mat_nero = make_black_granite_mat("FM_G050_NeroAssoluto")
    cx, cy = 0.0028, 0.0000
    box_w, box_d, box_h = 0.070, 0.059, 0.0274
    parts = [
        sculpt,
        make_beveled_box("G050_Plinth", (box_w, box_d, box_h), (cx, cy, box_h * 0.5), bevel=0.0012, mat=mat_nero),
        make_crisp_gold_sig_quad(sku, width=0.028, cx=cx, cz=box_h * 0.50, y_front=cy - box_d * 0.5 - 0.0011),
    ]
    finish(sku, parts, dims_cm)


BUILDERS = {"G100": build_G100, "A110": build_A110, "B460": build_B460, "B400": build_B400, "G050": build_G050}

if __name__ == "__main__":
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for sku, fn in BUILDERS.items():
        if not only or sku in only:
            fn()
