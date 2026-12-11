#!/usr/bin/env python3
"""
Pass 7 Deep Likeness Rebuild — Universal Sculptures Room (9 pieces):
  1. C230  "ON THE VISTULA FACING EAST" — Full CAD museum-grade hardcover autobiography standing upright,
           with high-res linen-textured front jacket mapped directly from `refs/universal-sculptures/C230/00.png`
           (`FM_PBR_C230` + UV-registered linen micro-relief `C230-height.webp` POM!), rounded gold-stamped
           royal-navy linen spine, embossed back board, recessed finely-grooved cream page block & silk headbands!
  2. 8 Nero Assoluto granite plinth pieces:
           A150 (City Train), B010 (Sigmund Freud), B030 (Toulouse Lautrec), B140 (Van Gogh),
           B350 (Picasso — 2-tier stepped), B470 (Rembrandt), P040 (Leda & The Swan), SP02 (Einstein Award).
           (B070 Mother & Child is freestanding; SP01 Herzl keeps its authentic Jerusalem marble slab.)
"""

import glob
import importlib.util
import math
import os
import sys

sys.path.insert(0, "/workspace")

import bmesh
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from blender.lib.exporter import normalize_and_export_glb
from blender.lib.materials import _load_packed_image, _load_normal_image, _make_bsdf_mat
from blender.lib.mesh_utils import join_objects, new_mesh_obj, reset_scene
from blender.lib.studio import render_verification_views
from blender.rooms.animals.build_pass3_animal_hybrids import make_gold_sig_quad
from blender.rooms.jerusalem.build_k020_masterpiece import _make_fbm_grid, make_nero_granite_mat, unify_uvs
from blender.rooms.jerusalem.build_pass7_jerusalem import make_beveled_rect_plinth

_spec = importlib.util.spec_from_file_location("ja_mod", "/workspace/blender/rooms/jewish-artifact/build_pass7_jewish_artifact.py")
_ja = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ja)
make_english_brass_plaque = _ja.make_english_brass_plaque

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/universal-sculptures"
PASS_SCRATCH = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/pass7"
OUT_STG = os.path.join(PASS_SCRATCH, "staged/universal-sculptures")
OUT_CMP = os.path.join(PASS_SCRATCH, "compare/universal-sculptures")
os.makedirs(OUT_STG, exist_ok=True)
os.makedirs(OUT_CMP, exist_ok=True)


def find_ref(sku):
    for ext in ("00.jpg", "00.png", "01.jpg", "01.png"):
        p = os.path.join(REF_BASE, sku, ext)
        if os.path.exists(p):
            return p
    hits = sorted(glob.glob(os.path.join(REF_BASE, sku, "*")))
    return hits[0] if hits else ""


def build_c230_hardcover_book():
    """Full precision CAD hardcover book 'On the Vistula Facing East' by Frank Meisler."""
    sku = "C230"
    reset_scene()

    # Load and tightly crop the real book cover scan (removing pure white studio borders!)
    ref_p = os.path.join(REF_BASE, "C230", "00.png")
    raw = Image.open(ref_p).convert("RGB")
    arr = np.asarray(raw, dtype=np.float32)
    mask = (arr[:, :, 0] < 245) | (arr[:, :, 1] < 245) | (arr[:, :, 2] < 245)
    ys, xs = np.where(mask)
    crop = raw.crop((int(xs.min()) + 2, int(ys.min()) + 2, int(xs.max()) - 2, int(ys.max()) - 2))
    cover_img = crop.resize((1024, 1536), Image.Resampling.LANCZOS)

    # Subtle woven book-cloth linen texture + gold-foil embossing relief for front cover (`FM_PBR_C230`)
    c_arr = np.asarray(cover_img, dtype=np.float32) / 255.0
    H, W = c_arr.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    linen = (np.sin(xx * 1.45) * np.sin(yy * 1.45)) * 0.5 + 0.5
    fbm, hi = _make_fbm_grid(H, W, seed=620, octaves=((16, 0.4), (64, 0.4), (192, 0.2)))
    # Gold lettering & yellow border pop slightly glossy & subtly raised
    gold_foil = np.clip((c_arr[:, :, 0] + c_arr[:, :, 1] - 1.45 * c_arr[:, :, 2] - 0.30) / 0.55, 0.0, 1.0)
    white_sig = np.clip((np.min(c_arr, axis=2) - 0.72) / 0.24, 0.0, 1.0) * (yy > int(H * 0.78)).astype(np.float32)
    emboss = np.clip(gold_foil + white_sig, 0.0, 1.0)

    c_tex = np.clip(c_arr * (0.96 + linen[:, :, None] * 0.05 + (fbm[:, :, None] - 0.5) * 0.04), 0.02, 0.99)
    rgh = np.clip(0.56 - emboss * 0.32 + (fbm - 0.5) * 0.08, 0.18, 0.74)
    hgt = np.clip(0.48 + linen * 0.08 + emboss * 0.34 + hi * 0.02, 0.05, 0.96)

    # Save UV-registered heightmap for Three.js POM (`models/universal-sculptures/C230-height.webp`)!
    hgt_im = Image.fromarray((hgt * 255).astype(np.uint8), "L")
    hgt_im.resize((512, 768), Image.Resampling.LANCZOS).save(os.path.join(OUT_STG, "C230-height.webp"), "WEBP", quality=92)

    mat_front = _make_bsdf_mat(
        "FM_PBR_C230",
        metallic=0.12,
        roughness=0.48,
        coat=0.22,
        coat_roughness=0.28,
        color_img=_load_packed_image("tex_C230_front_col", Image.fromarray((c_tex * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_C230_front_rgh", Image.fromarray((rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C230_front_nrm", hgt_im, strength=0.85),
        normal_strength=0.28,
        auto_detail=False,
    )

    # Deep royal-navy linen cloth for back cover & inner board rims
    navy_rgb = np.array([0.085, 0.135, 0.285], dtype=np.float32)
    nb_f, nb_hi = _make_fbm_grid(512, 512, seed=621, octaves=((16, 0.4), (64, 0.4), (192, 0.2)))
    ny, nx = np.mgrid[0:512, 0:512]
    n_lin = (np.sin(nx * 1.4) * np.sin(ny * 1.4)) * 0.5 + 0.5
    n_col = np.clip(navy_rgb[None, None, :] * (0.90 + n_lin[:, :, None] * 0.14 + (nb_f[:, :, None] - 0.5) * 0.10), 0.02, 0.55)
    n_rgh = np.clip(0.64 + (nb_f - 0.5) * 0.10, 0.45, 0.80)
    n_hgt = np.clip(0.50 + n_lin * 0.20 + nb_hi * 0.05, 0.0, 1.0)
    mat_cloth = _make_bsdf_mat(
        "FM_C230_NavyCloth",
        metallic=0.02,
        roughness=0.64,
        color_img=_load_packed_image("tex_C230_cloth_col", Image.fromarray((n_col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_C230_cloth_rgh", Image.fromarray((n_rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C230_cloth_nrm", Image.fromarray((n_hgt * 255).astype(np.uint8), "L"), strength=0.75),
        normal_strength=0.25,
        auto_detail=False,
    )

    # Gold-stamped navy hardcover spine texture (vertical reading down the spine!)
    SW, SH = 256, 1536
    sp_im = Image.new("RGB", (SW, SH), (22, 35, 74))
    dr = ImageDraw.Draw(sp_im)
    # Decorative gold spine bands top & bottom
    for by in (80, 110, SH - 110, SH - 80):
        dr.rectangle([18, by, SW - 18, by + 10], fill=(230, 200, 112))
    # Vertical title strip rotated 90 deg
    txt_strip = Image.new("RGBA", (1100, 160), (0, 0, 0, 0))
    tdr = ImageDraw.Draw(txt_strip)
    f_sp = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 48)
    s_txt = "ON THE VISTULA FACING EAST   •   FRANK MEISLER"
    bb = tdr.textbbox((0, 0), s_txt, font=f_sp)
    sz_sp = 48
    while (bb[2] - bb[0]) > 1020 and sz_sp > 20:
        sz_sp -= 2
        f_sp = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", sz_sp)
        bb = tdr.textbbox((0, 0), s_txt, font=f_sp)
    tdr.text(((1100 - (bb[2] - bb[0])) // 2 - bb[0], (160 - (bb[3] - bb[1])) // 2 - bb[1]), s_txt, fill=(238, 210, 122, 255), font=f_sp)
    rot_strip = txt_strip.rotate(-90, expand=True)
    sp_im.paste(rot_strip, ((SW - rot_strip.width) // 2, (SH - rot_strip.height) // 2), rot_strip)
    sp_arr = np.asarray(sp_im, dtype=np.float32) / 255.0
    sp_gold = np.clip((sp_arr[:, :, 0] - sp_arr[:, :, 2] - 0.15) / 0.45, 0.0, 1.0)
    sp_rgh = np.clip(0.62 - sp_gold * 0.38, 0.18, 0.72)
    sp_hgt = np.clip(0.50 + sp_gold * 0.35, 0.0, 1.0)
    mat_spine = _make_bsdf_mat(
        "FM_C230_GoldSpine",
        metallic=0.22,
        roughness=0.52,
        color_img=_load_packed_image("tex_C230_sp_col", sp_im, "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_C230_sp_rgh", Image.fromarray((sp_rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C230_sp_nrm", Image.fromarray((sp_hgt * 255).astype(np.uint8), "L"), strength=0.9),
        normal_strength=0.28,
        auto_detail=False,
    )

    # Finely grooved cream archival paper page-block texture
    PW, PH = 512, 512
    py, px = np.mgrid[0:PH, 0:PW].astype(np.float32)
    sheets = np.sin(px * 2.2) * 0.5 + 0.5
    p_fbm, _ = _make_fbm_grid(PH, PW, seed=622, octaves=((16, 0.5), (64, 0.5)))
    p_base = np.array([0.92, 0.89, 0.82], dtype=np.float32)[None, None, :]
    p_col = np.clip(p_base * (0.86 + sheets[:, :, None] * 0.14 + (p_fbm[:, :, None] - 0.5) * 0.06), 0.55, 0.98)
    p_rgh = np.clip(0.84 - sheets * 0.08, 0.65, 0.95)
    p_hgt = np.clip(0.35 + sheets * 0.45, 0.0, 1.0)
    mat_pages = _make_bsdf_mat(
        "FM_C230_Pages",
        metallic=0.0,
        roughness=0.84,
        color_img=_load_packed_image("tex_C230_pg_col", Image.fromarray((p_col * 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True),
        rough_img=_load_packed_image("tex_C230_pg_rgh", Image.fromarray((p_rgh * 255).astype(np.uint8), "L"), "Non-Color", use_jpeg=True),
        normal_img=_load_normal_image("tex_C230_pg_nrm", Image.fromarray((p_hgt * 255).astype(np.uint8), "L"), strength=1.4),
        normal_strength=0.45,
        auto_detail=False,
    )

    # Exact standing book geometry (H=0.130m matching current gallery slot, W=0.086m, D=0.021m!)
    H_b, W_b, D_b = 0.1300, 0.0860, 0.0210
    board_t = 0.0022
    hx, hy = W_b * 0.5, D_b * 0.5

    # 1) Front Hardcover Board (outer -Y face mapped 0..1 to real cover scan `FM_PBR_C230`, edges navy cloth)
    bm_fb = bmesh.new()
    v = [
        bm_fb.verts.new((-hx, -hy, 0.0)), bm_fb.verts.new((hx, -hy, 0.0)),
        bm_fb.verts.new((hx, -hy, H_b)), bm_fb.verts.new((-hx, -hy, H_b)),
        bm_fb.verts.new((-hx, -hy + board_t, 0.0)), bm_fb.verts.new((hx, -hy + board_t, 0.0)),
        bm_fb.verts.new((hx, -hy + board_t, H_b)), bm_fb.verts.new((-hx, -hy + board_t, H_b)),
    ]
    uvl = bm_fb.loops.layers.uv.new("UVMap")
    ff = bm_fb.faces.new((v[0], v[1], v[2], v[3]))
    ff.material_index = 0
    for lp, uv in zip(ff.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[uvl].uv = uv
    other_faces = [
        (v[5], v[4], v[7], v[6]),
        (v[4], v[0], v[3], v[7]),
        (v[1], v[5], v[6], v[2]),
        (v[3], v[2], v[6], v[7]),
        (v[4], v[5], v[1], v[0]),
    ]
    for tup in other_faces:
        f = bm_fb.faces.new(tup)
        f.material_index = 1
        for lp in f.loops:
            lp[uvl].uv = (0.05, 0.05)
    bmesh.ops.recalc_face_normals(bm_fb, faces=bm_fb.faces)
    bmesh.ops.triangulate(bm_fb, faces=bm_fb.faces)
    front_board = new_mesh_obj("C230_FrontBoard", bm_fb, mat=mat_front, smooth=False, box_uv_scale=None)
    front_board.data.materials.append(mat_cloth)

    # 2) Back Hardcover Board (navy linen cloth)
    bm_bb = bmesh.new()
    bmesh.ops.create_cube(bm_bb, size=1.0)
    for vert in bm_bb.verts:
        vert.co.x *= W_b
        vert.co.y = (hy - board_t * 0.5) + vert.co.y * board_t
        vert.co.z = (H_b * 0.5) + vert.co.z * H_b
    bmesh.ops.bevel(bm_bb, geom=list(bm_bb.edges), offset=0.0004, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_bb, faces=bm_bb.faces)
    bmesh.ops.triangulate(bm_bb, faces=bm_bb.faces)
    back_board = new_mesh_obj("C230_BackBoard", bm_bb, mat=mat_cloth, smooth=False, box_uv_scale=16.0)

    # 3) Rounded Hardcover Spine along -X edge (`x = -hx`, bowing cleanly out to `-hx - 0.0038`)
    bm_sp = bmesh.new()
    uvs_sp = bm_sp.loops.layers.uv.new("UVMap")
    n_arc = 14
    bot_r, top_r, bot_in, top_in = [], [], [], []
    for i in range(n_arc + 1):
        u = i / float(n_arc)
        ang = (u - 0.5) * math.pi  # -pi/2 (-Y) to +pi/2 (+Y)
        py_c = hy * math.sin(ang)
        px_out = -hx - 0.0038 * math.cos(ang)
        px_in = -hx + 0.0012
        bot_r.append(bm_sp.verts.new((px_out, py_c, 0.0)))
        top_r.append(bm_sp.verts.new((px_out, py_c, H_b)))
        bot_in.append(bm_sp.verts.new((px_in, py_c * 0.85, 0.0)))
        top_in.append(bm_sp.verts.new((px_in, py_c * 0.85, H_b)))
    for i in range(n_arc):
        u0, u1 = i / float(n_arc), (i + 1) / float(n_arc)
        f = bm_sp.faces.new((bot_r[i + 1], bot_r[i], top_r[i], top_r[i + 1]))
        f.smooth = True
        for lp, uv in zip(f.loops, [(1.0 - u1, 0.0), (1.0 - u0, 0.0), (1.0 - u0, 1.0), (1.0 - u1, 1.0)]):
            lp[uvs_sp].uv = uv
        bm_sp.faces.new((top_r[i], top_in[i], top_in[i + 1], top_r[i + 1]))
        bm_sp.faces.new((bot_in[i], bot_r[i], bot_r[i + 1], bot_in[i + 1]))
    bmesh.ops.recalc_face_normals(bm_sp, faces=bm_sp.faces)
    bmesh.ops.triangulate(bm_sp, faces=bm_sp.faces)
    spine_obj = new_mesh_obj("C230_Spine", bm_sp, mat=mat_spine, smooth=True, box_uv_scale=None)

    # 4) Recessed Archival Cream Page Block (inset 2.6mm from top/bottom/fore-edge!)
    bm_pg = bmesh.new()
    inset = 0.0026
    pg_w = W_b - inset
    pg_d = D_b - 2.0 * board_t + 0.0004
    pg_h = H_b - 2.0 * inset
    bmesh.ops.create_cube(bm_pg, size=1.0)
    for vert in bm_pg.verts:
        vert.co.x = (-inset * 0.5) + vert.co.x * pg_w
        vert.co.y = vert.co.y * pg_d
        vert.co.z = (H_b * 0.5) + vert.co.z * pg_h
    bmesh.ops.recalc_face_normals(bm_pg, faces=bm_pg.faces)
    bmesh.ops.triangulate(bm_pg, faces=bm_pg.faces)
    pages_obj = new_mesh_obj("C230_Pages", bm_pg, mat=mat_pages, smooth=False, box_uv_scale=18.0)

    parts = [front_board, back_board, spine_obj, pages_obj]
    unify_uvs(parts)
    join_objects(parts, name="FM_C230")

    render_verification_views(
        sku, ref_p,
        os.path.join(OUT_CMP, "C230_pass7.png"),
        front_az_deg=0.0, front_elev_deg=8.0, alt_az_deg=-38.0, alt_elev_deg=16.0,
        samples=28, res=540, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, "C230.glb")
    normalize_and_export_glb(out_glb, {"height": 13.0, "width": 21.0, "length": 2.5}, preserve_aspect=True)
    print(f"[C230] Pass 7 Hardcover Book DONE -> {out_glb}", flush=True)


def build_univ_granite_sku(cfg):
    sku = cfg["sku"]
    src_glb = f"/workspace/models/universal-sculptures/{sku}.glb"
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=src_glb)
    fig = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = fig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(fig.data)
    z_cut = cfg["z_cut"]
    base_pts = [v.co.copy() for v in bm.verts if v.co.z < z_cut]
    cx_b = 0.5 * (min(p.x for p in base_pts) + max(p.x for p in base_pts)) if base_pts else 0.0
    cy_b = 0.5 * (min(p.y for p in base_pts) + max(p.y for p in base_pts)) if base_pts else 0.0

    del_v = [v for v in bm.verts if v.co.z < z_cut]
    if del_v:
        bmesh.ops.delete(bm, geom=del_v, context="VERTS")
    bm.verts.ensure_lookup_table()
    zmin = min(v.co.z for v in bm.verts)
    top_z = cfg["plinth_h"] + (cfg["step2"][2] if cfg.get("step2") else 0.0)
    dz = (top_z - cfg.get("embed", 0.0016)) - zmin
    for v in bm.verts:
        v.co.x -= cx_b
        v.co.y -= cy_b
        v.co.z += dz
    bm.to_mesh(fig.data)
    bm.free()
    fig.data.update()

    mat_granite = make_nero_granite_mat(f"FM_{sku}_NeroGranite", seed=cfg["seed"])
    pw, pd, ph = cfg["plinth_w"], cfg["plinth_d"], cfg["plinth_h"]
    parts = [
        fig,
        make_beveled_rect_plinth(f"{sku}_Plinth1", pw, pd, 0.0, ph, mat_granite, bevel=min(0.0020, ph * 0.07)),
    ]
    if cfg.get("step2"):
        sw, sd, sh = cfg["step2"]
        parts.append(make_beveled_rect_plinth(f"{sku}_Plinth2", sw, sd, ph - 0.0008, ph + sh, mat_granite, bevel=0.0016))

    if cfg.get("plaque"):
        l1, l2, plw, plh = cfg["plaque"]
        parts.append(make_english_brass_plaque(sku, l1, l2, 0.0, -pd * 0.5, ph * 0.50, plw, plh, seed=cfg["seed"] + 40))
    elif cfg.get("sig_w", 0.0) > 0:
        parts.append(make_gold_sig_quad(
            sku, width=cfg["sig_w"], cx=cfg.get("sig_cx", 0.0),
            cz=ph * 0.50, y_front=-pd * 0.5 - 0.0005,
        ))

    unify_uvs(parts)
    join_objects(parts, name=f"FM_{sku}")

    render_verification_views(
        sku, find_ref(sku),
        os.path.join(OUT_CMP, f"{sku}_pass7.png"),
        front_az_deg=0.0, front_elev_deg=11.0, alt_az_deg=32.0, alt_elev_deg=16.0,
        samples=20, res=460, dist_mult=2.35,
    )
    out_glb = os.path.join(OUT_STG, f"{sku}.glb")
    normalize_and_export_glb(out_glb, cfg["dims_cm"], preserve_aspect=True)
    print(f"[{sku}] Pass 7 Universal Sculptures DONE -> {out_glb}", flush=True)


SPECS = [
    {"sku": "A150", "z_cut": 0.0500, "plinth_w": 0.150, "plinth_d": 0.098, "plinth_h": 0.0495, "sig_w": 0.044, "seed": 601, "dims_cm": {"height": 37.0, "width": 6.0, "length": 11.5}},
    {"sku": "B010", "z_cut": 0.0390, "plinth_w": 0.312, "plinth_d": 0.228, "plinth_h": 0.0385, "plaque": ("SIGMUND FREUD", "Frank Meisler", 0.088, 0.022), "seed": 602, "dims_cm": {"height": 50.0, "width": 33.0, "length": 25.0}},
    {"sku": "B030", "z_cut": 0.0445, "plinth_w": 0.240, "plinth_d": 0.096, "plinth_h": 0.0440, "plaque": ("TOULOUSE LAUTREC", "Frank Meisler", 0.092, 0.023), "seed": 603, "dims_cm": {"height": 58.0, "width": 22.0, "length": 20.0}},
    {"sku": "B140", "z_cut": 0.0420, "plinth_w": 0.456, "plinth_d": 0.264, "plinth_h": 0.0415, "plaque": ("VAN GOGH", "Frank Meisler", 0.100, 0.024), "seed": 604, "dims_cm": {"height": 69.0, "width": 50.0, "length": 29.0}},
    {"sku": "B350", "z_cut": 0.0560, "plinth_w": 0.238, "plinth_d": 0.210, "plinth_h": 0.0265, "step2": (0.210, 0.190, 0.0295), "plaque": ("PICASSO", "Frank Meisler", 0.072, 0.018), "seed": 605, "dims_cm": {"height": 58.0, "width": 51.0, "length": 22.0}},
    {"sku": "B470", "z_cut": 0.0525, "plinth_w": 0.398, "plinth_d": 0.224, "plinth_h": 0.0520, "sig_w": 0.062, "sig_cx": -0.140, "seed": 606, "dims_cm": {"height": 70.0, "width": 63.0, "length": 28.0}},
    {"sku": "P040", "z_cut": 0.0230, "plinth_w": 0.109, "plinth_d": 0.101, "plinth_h": 0.0225, "sig_w": 0.034, "embed": 0.0009, "seed": 607, "dims_cm": {"height": 14.0, "width": 13.0, "length": 11.5}},
    {"sku": "SP02", "z_cut": 0.0245, "plinth_w": 0.195, "plinth_d": 0.162, "plinth_h": 0.0240, "sig_w": 0.0, "seed": 608, "dims_cm": {"height": 30.0, "width": 26.0, "length": 14.5}},
]


def main():
    only = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else None
    if not only or "C230" in only:
        build_c230_hardcover_book()
    for cfg in SPECS:
        if only and cfg["sku"] not in only:
            continue
        build_univ_granite_sku(cfg)
    print("ALL 9 UNIVERSAL SCULPTURES PASS 7 REBUILDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
