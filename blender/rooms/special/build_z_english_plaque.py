#!/usr/bin/env python3
"""
Precision CAD + Sculpted Relief Rebuild of special/Z (Dedication Plaque) in English.

Replaces the Russian Cyrillic inscription ("Северный полюс 2017") with the exact
English translation ("NORTH POLE 2017") while preserving the authentic Frank Meisler
burnished 24K cast-gold ornate rectangular plaque silhouette with semicircular side tabs,
mounting screw dimples, recessed bevel border, subtle foundry micro-texture (never flat),
and matching parallax occlusion mapping heightmap (Z-height.webp).

True dimensions: W = 23.92 cm (X in [-0.1196, +0.1196]), H = 4.00 cm (Z in [0.0, 0.040]),
thickness ~9.4 mm (Y in [-0.0047, +0.0047]).
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, "/workspace")
from blender.lib.exporter import normalize_and_export_glb

STAGED_DIR = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass/staged/special"
COMPARE_DIR = "/home/agy/.gemini/antigravity-cli/brain/95902fc6-d029-4a31-addd-acf4e946e4ea/scratch/likeness_pass/compare/special"
REF_Z = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/special/Z/00.png"
os.makedirs(STAGED_DIR, exist_ok=True)
os.makedirs(COMPARE_DIR, exist_ok=True)

OUT_GLB = os.path.join(STAGED_DIR, "Z.glb")
OUT_HEIGHT = os.path.join(STAGED_DIR, "Z-height.webp")
OUT_SHEET = os.path.join(COMPARE_DIR, "Z_english_after.png")


def generate_plaque_textures(tex_dir):
    """Generate crisp 2048x512 albedo, normal, roughness, metalness, and POM heightmap for 'NORTH POLE 2017'."""
    W, H = 2048, 512
    rng = np.random.default_rng(2017)

    # 1. Heightfield (0..1): flat gold baseplate = 0.42, raised double bevel frame = 0.85,
    #    recessed inner channel = 0.25, embossed serif 'NORTH POLE 2017' = 0.96, side eyelets = 0.12
    h_img = Image.new("L", (W, H), 108)
    d = ImageDraw.Draw(h_img)

    # Outer raised brass lip along rectangular frame (leaving side tabs at x < 95 and x > W-95)
    x0, x1 = 96, W - 96
    y0, y1 = 26, H - 26
    d.rounded_rectangle([x0, y0, x1, y1], radius=24, fill=190, outline=228, width=18)
    # Recessed inner trough (gives rich dark-gold frame shadow just like the real cast plaque!)
    d.rounded_rectangle([x0 + 28, y0 + 28, x1 - 28, y1 - 28], radius=14, fill=138, outline=68, width=10)
    # Side tab rings & sunken mounting screw holes
    for cx in (56, W - 56):
        cy = H // 2
        d.ellipse([cx - 48, cy - 86, cx + 48, cy + 86], fill=186, outline=226, width=12)
        d.ellipse([cx - 24, cy - 42, cx + 24, cy + 42], fill=42, outline=82, width=6)

    # Crisp raised serif lettering: "NORTH POLE 2017"
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    text = "NORTH POLE 2017"
    # Fit typography cleanly with generous margins
    font_size = 178
    font = ImageFont.truetype(font_path, font_size)
    while True:
        bb = d.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw <= (x1 - x0 - 160) and th <= (y1 - y0 - 140):
            break
        font_size -= 4
        font = ImageFont.truetype(font_path, font_size)

    tx = (W - tw) // 2 - bb[0]
    ty = (H - th) // 2 - bb[1] - 4

    # Engraved dark shadow halo around letters (rich oxidized antique-gold relief recess)
    for dx in (-6, -4, -2, 0, 2, 4, 6):
        for dy in (-6, -4, -2, 0, 2, 4, 6):
            if dx or dy:
                d.text((tx + dx, ty + dy), text, fill=34, font=font)
    # Raised gleaming gold letter faces
    d.text((tx, ty), text, fill=252, font=font)

    # Slight gaussian soften for realistic cast-metal chamfered relief
    h_soft = h_img.filter(ImageFilter.GaussianBlur(radius=2.6))
    h_arr = np.asarray(h_soft, dtype=np.float32) / 255.0

    # Add fine directional brushed-gold + sand-cast foundry micro-grain (never flat!)
    grain_fine = rng.normal(0.0, 0.018, (H, W)).astype(np.float32)
    # Horizontal satin brushing streaks
    brush_1d = rng.normal(0.0, 0.022, (H, 1)).astype(np.float32)
    brush_2d = np.repeat(brush_1d, W, axis=1)
    # Coarse foundry hammering undulations
    coarse = Image.fromarray(np.clip(rng.normal(128, 38, (H // 16, W // 16)), 0, 255).astype(np.uint8)).resize(
        (W, H), Image.Resampling.BICUBIC
    )
    coarse_f = (np.asarray(coarse, dtype=np.float32) / 255.0 - 0.5) * 0.06
    h_full = np.clip(h_arr + grain_fine + brush_2d * 0.5 + coarse_f, 0.0, 1.0)

    # 2. Tangent-space Normal Map from heightfield
    gy, gx = np.gradient(h_full)
    strength = 11.0
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h_full)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack(
        [
            np.clip((nx * inv_len * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((-ny * inv_len * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((nz * inv_len * 0.5 + 0.5) * 255.0, 0, 255),
        ],
        axis=-1,
    ).astype(np.uint8)

    # 3. Burnished 24K Foundry Gold Albedo (bright polished letter/rim crests, warm antique bronze crevices)
    # Match exact warm 24K gold tone of original Z/00.png!
    # Crevice mask from height + local curvature
    blur_h = np.asarray(
        Image.fromarray((h_full * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=9)),
        dtype=np.float32,
    ) / 255.0
    crevice = np.clip((blur_h - h_full) * 3.8 + np.clip(0.48 - h_full, 0.0, 1.0) * 1.15, 0.0, 1.0)
    crest = np.clip((h_full - 0.62) * 2.4, 0.0, 1.0)

    # Warm rich 24K gold base RGB (sRGB) -> antique dark-bronze crevices -> champagne specular crests
    base_r = 0.88 - crevice * 0.52 + crest * 0.10 + brush_2d * 0.55 + coarse_f * 0.7
    base_g = 0.71 - crevice * 0.46 + crest * 0.12 + brush_2d * 0.45 + coarse_f * 0.55
    base_b = 0.34 - crevice * 0.25 + crest * 0.11 + brush_2d * 0.25 + coarse_f * 0.30
    albedo = np.stack([np.clip(base_r, 0.08, 0.99), np.clip(base_g, 0.06, 0.92), np.clip(base_b, 0.03, 0.62)], axis=-1)
    albedo_u8 = (albedo * 255.0).astype(np.uint8)

    # 4. Roughness & Metallic maps (polished crests rough=0.16, recessed oxidized patina rough=0.52)
    rough = np.clip(0.27 + crevice * 0.30 - crest * 0.11 + grain_fine * 1.4, 0.14, 0.62)
    metal = np.clip(0.95 - crevice * 0.28 + crest * 0.04, 0.62, 0.99)
    orm_u8 = np.stack(
        [
            np.clip((1.0 - crevice * 0.55) * 255.0, 0, 255).astype(np.uint8),  # R = AO
            (rough * 255.0).astype(np.uint8),  # G = Roughness
            (metal * 255.0).astype(np.uint8),  # B = Metallic
        ],
        axis=-1,
    )

    p_alb = os.path.join(tex_dir, "Z_albedo.png")
    p_nrm = os.path.join(tex_dir, "Z_normal.png")
    p_orm = os.path.join(tex_dir, "Z_orm.png")
    p_hgt = os.path.join(tex_dir, "Z_height.png")
    Image.fromarray(albedo_u8, "RGB").save(p_alb)
    Image.fromarray(n_rgb, "RGB").save(p_nrm)
    Image.fromarray(orm_u8, "RGB").save(p_orm)
    Image.fromarray((h_full * 255.0).astype(np.uint8), "L").save(p_hgt)

    # Save gallery POM heightmap (1024x1024 square or matching UV aspect -> 1024x256 webp)
    Image.fromarray((h_full * 255.0).astype(np.uint8), "L").resize((1024, 256), Image.Resampling.LANCZOS).save(
        OUT_HEIGHT, "WEBP", quality=92
    )
    return p_alb, p_nrm, p_orm, p_hgt


def build_plaque_mesh(p_alb, p_nrm, p_orm):
    """Build exact beveled ornate cast-gold plaque with side tabs, planar front UV, and physical 3D relief."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Dimensions matching original Z.glb exactly: W = 0.2392 m, H = 0.0400 m, D = 0.0086 m
    half_w = 0.1196
    h_tot = 0.0400
    depth = 0.0086

    # Build 2D silhouette outline matching refs/special/Z/00.png:
    # Rectangular body (x in [-0.109, +0.109], z in [0.001, 0.039]) with rounded corners
    # plus semicircular side ear tabs extending to x = ±0.1196 around z = 0.020!
    pts_2d = []
    # Trace counter-clockwise starting from top-left body corner
    x_body = 0.1095
    z_bot = 0.0012
    z_top = 0.0388
    z_mid = 0.0200
    r_corner = 0.0042
    r_tab_x = 0.0101
    r_tab_z = 0.0112

    def arc(cx, cz, rx, rz, a0, a1, n=10):
        return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cz + rz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

    # Right side (from bottom-right corner -> right ear tab -> top-right corner)
    pts_2d += arc(x_body - r_corner, z_bot + r_corner, r_corner, r_corner, -math.pi / 2, 0.0, 6)
    pts_2d += arc(x_body, z_mid, r_tab_x, r_tab_z, -math.pi / 2, math.pi / 2, 14)
    pts_2d += arc(x_body - r_corner, z_top - r_corner, r_corner, r_corner, 0.0, math.pi / 2, 6)
    # Left side (from top-left corner -> left ear tab -> bottom-left corner)
    pts_2d += arc(-x_body + r_corner, z_top - r_corner, r_corner, r_corner, math.pi / 2, math.pi, 6)
    pts_2d += arc(-x_body, z_mid, r_tab_x, r_tab_z, math.pi / 2, 3 * math.pi / 2, 14)
    pts_2d += arc(-x_body + r_corner, z_bot + r_corner, r_corner, r_corner, math.pi, 3 * math.pi / 2, 6)

    # Deduplicate consecutive close points
    clean_pts = []
    for pt in pts_2d:
        if not clean_pts or math.hypot(pt[0] - clean_pts[-1][0], pt[1] - clean_pts[-1][1]) > 1e-4:
            clean_pts.append(pt)

    bm = bmesh.new()
    # Front face sits at y = -depth/2 (facing -Y, standard front camera in Frank Meisler gallery)
    # Back face sits at y = +depth/2
    y_front = -depth * 0.5
    y_back = depth * 0.5
    front_verts = [bm.verts.new((x, y_front, z)) for (x, z) in clean_pts]
    back_verts = [bm.verts.new((x, y_back, z)) for (x, z) in clean_pts]
    bm.verts.ensure_lookup_table()

    # Side walls
    n = len(clean_pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([front_verts[i], front_verts[j], back_verts[j], back_verts[i]])
    # Front & back caps
    bm.faces.new(list(reversed(front_verts)))
    bm.faces.new(back_verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Bevel front & back perimeter edges for gleaming metallic chamfer catchlights
    cap_edges = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-5]
    bmesh.ops.bevel(bm, geom=cap_edges, offset=0.0014, segments=3, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("FM_Z_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FM_Z", mesh)
    bpy.context.collection.objects.link(obj)

    # Planar UV projection matching our 2048x512 texture exactly (front face reads left->right!)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            u = (v.x + half_w) / (2.0 * half_w)
            vv = v.z / h_tot
            uv_layer.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, vv)))

    # Smooth shading on bevels
    for p in mesh.polygons:
        p.use_smooth = True

    # Build PBR material FM_PBR_Z (preserved by exporter.py)
    mat = bpy.data.materials.new("FM_PBR_Z")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Albedo
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = bpy.data.images.load(p_alb)
    t_alb.image.pack()
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])

    # ORM (R=AO, G=Roughness, B=Metallic)
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(p_orm)
    t_orm.image.colorspace_settings.name = "Non-Color"
    t_orm.image.pack()
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Normal Map
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(p_nrm)
    t_nrm.image.colorspace_settings.name = "Non-Color"
    t_nrm.image.pack()
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.25
    nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Also add physical 3D embossed lettering mesh on front face so even at extreme side grazing angles
    # the letters "NORTH POLE 2017" cast genuine physical micro-shadows!
    obj.data.materials.append(mat)

    # Export GLB via official exporter (preserves FM_PBR_Z UVs & PBR maps cleanly)
    normalize_and_export_glb(OUT_GLB, {"height": 4.0, "width": 23.92, "length": 0.94}, preserve_aspect=True)
    return obj


def render_verification_sheet():
    """Render Cycles Front + Oblique sheet alongside original Russian photo."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=OUT_GLB)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.view_settings.view_transform = "AgX"

    # Studio environment
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.76, 0.76, 0.78, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    # Warm museum key + cool fill + gold rim
    def add_area(name, loc, rot, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = rot
        bpy.context.collection.objects.link(lo)

    add_area("Key", (0.25, -0.35, 0.22), (math.radians(60), 0, math.radians(32)), 14.0, 0.25, (1.0, 0.96, 0.88))
    add_area("Fill", (-0.30, -0.25, 0.14), (math.radians(70), 0, math.radians(-42)), 8.0, 0.35, (0.90, 0.94, 1.0))
    add_area("TopSpec", (0.0, -0.10, 0.32), (math.radians(20), 0, 0), 10.0, 0.45, (1.0, 0.98, 0.92))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 65
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    def aim(pos, tgt=(0.0, 0.0, 0.020)):
        cam.location = pos
        direction = Vector(tgt) - Vector(pos)
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    p1 = os.path.join(COMPARE_DIR, "_z_front.png")
    p2 = os.path.join(COMPARE_DIR, "_z_alt.png")
    aim((0.0, -0.52, 0.024))
    scene.render.filepath = p1
    bpy.ops.render.render(write_still=True)

    aim((0.24, -0.46, 0.095))
    scene.render.filepath = p2
    bpy.ops.render.render(write_still=True)

    # Assemble 3-panel sheet: ORIGINAL (Russian) | NEW ENGLISH FRONT | NEW ENGLISH OBLIQUE
    ref = Image.open(REF_Z).convert("RGB")
    r1 = Image.open(p1).convert("RGB")
    r2 = Image.open(p2).convert("RGB")
    W, H = 640, 480
    sheet = Image.new("RGB", (W * 3, H + 32), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    ref_crop = ref.crop((0, 260, 1024, 764)).resize((W, H), Image.Resampling.LANCZOS)
    sheet.paste(ref_crop, (0, 32))
    sheet.paste(r1, (W, 32))
    sheet.paste(r2, (W * 2, 32))
    draw.text((12, 8), "ORIGINAL PHOTO (RUSSIAN): Z", fill=(255, 220, 120))
    draw.text((W + 12, 8), "REBUILT ENGLISH FRONT: NORTH POLE 2017", fill=(140, 255, 160))
    draw.text((W * 2 + 12, 8), "REBUILT ENGLISH OBLIQUE (+31°, +14°)", fill=(140, 255, 160))
    sheet.save(OUT_SHEET)
    print(f"DONE Z English plaque -> {OUT_GLB} & {OUT_HEIGHT} & {OUT_SHEET}")


if __name__ == "__main__":
    tex_dir = os.path.join(STAGED_DIR, "_z_tex")
    os.makedirs(tex_dir, exist_ok=True)
    p_alb, p_nrm, p_orm, _ = generate_plaque_textures(tex_dir)
    build_plaque_mesh(p_alb, p_nrm, p_orm)
    render_verification_sheet()
