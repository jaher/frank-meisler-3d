"""
glTF 2.0 & Cycles compatible PBR Material Library for Frank Meisler Fine Art Sculptures.

Every material uses standard Principled BSDF inputs and packed PIL-generated image
textures where surface pattern or inscription is required, ensuring 1:1 visual
fidelity between Blender Cycles verification renders and Three.js WebGL playback.
"""

import os
import tempfile
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import bpy

FONT_SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_SERIF_ITALIC = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"
FONT_SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SANS_COND_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"

_TEX_TMP_DIR = os.path.join(tempfile.gettempdir(), f"fm_blender_tex_{os.getpid()}")
os.makedirs(_TEX_TMP_DIR, exist_ok=True)


def _load_packed_image(name, pil_img, colorspace="sRGB", use_jpeg=True):
    """Save a PIL Image to temp PNG/JPG, load into Blender, pack into blend/glb."""
    ext = "jpg" if use_jpeg else "png"
    path = os.path.join(_TEX_TMP_DIR, f"{name}.{ext}")
    if use_jpeg:
        pil_img.convert("RGB").save(path, "JPEG", quality=88, optimize=True)
    else:
        pil_img.save(path, "PNG", optimize=True)
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.load(path)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def _height_to_normal_pil(gray_pil, strength=1.4):
    """Convert a grayscale height PIL image to a true glTF tangent-space RGB normal map (B ≈ 255)."""
    h = np.asarray(gray_pil.convert("L"), dtype=np.float32) / 255.0
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([
        (nx / ln * 0.5 + 0.5),
        (ny / ln * 0.5 + 0.5),
        (nz / ln * 0.5 + 0.5),
    ], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def _load_normal_image(name, gray_pil, strength=1.4):
    norm_pil = _height_to_normal_pil(gray_pil, strength=strength)
    return _load_packed_image(name, norm_pil, colorspace="Non-Color", use_jpeg=False)


def _make_bsdf_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.4,
                   coat=0.0, coat_roughness=0.1,
                   color_img=None, rough_img=None, normal_img=None, normal_strength=0.35,
                   uv_scale=1.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness

    mapping = None
    if uv_scale != 1.0 and (color_img or rough_img or normal_img):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    def _add_tex(img, is_non_color=False):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        if is_non_color:
            img.colorspace_settings.name = "Non-Color"
        if mapping:
            nt.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    if color_img is not None:
        t = _add_tex(color_img, is_non_color=False)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_img is not None:
        t = _add_tex(rough_img, is_non_color=True)
        nt.links.new(t.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_img is not None:
        t = _add_tex(normal_img, is_non_color=True)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(t.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_glass_mat(name="FM_CrystalGlass"):
    """glTF-compatible clear optical crystal glass material."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "OPAQUE"
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.93, 0.98, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["Alpha"].default_value = 0.34
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.82
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.6
        bsdf.inputs["Coat Roughness"].default_value = 0.04
    return mat


def _fbm_noise(size=256, seed=1, octaves=4):
    """Truly seamless toroidal multi-octave numpy noise in [0, 1] (zero wrap seams!)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for o in range(octaves):
        freq = 4 * (2 ** o)
        grid = rng.random((freq, freq)).astype(np.float32)
        # Wrap-pad by 1 cell on every side so BICUBIC interpolation is 100% periodic
        pad = 1
        g_pad = np.pad(grid, pad, mode="wrap")
        up = int(round(size * (freq + 2 * pad) / freq))
        im = Image.fromarray((g_pad * 255).astype(np.uint8), mode="L").resize((up, up), Image.BICUBIC)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        off = (up - size) // 2
        acc += arr[off:off + size, off:off + size] * amp
        total += amp
        amp *= 0.5
    return acc / total


def _gen_granite_texture(name, base_rgb, speck_rgb, speck2_rgb, seed=10, size=256):
    n1 = _fbm_noise(size, seed=seed, octaves=4)
    n2 = _fbm_noise(size, seed=seed + 17, octaves=5)
    rng = np.random.default_rng(seed + 33)
    fine = rng.random((size, size)).astype(np.float32)
    arr = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = base_rgb[c] * (0.85 + 0.30 * n1)
    m1 = fine > 0.72
    m2 = (fine < 0.18) & (n2 > 0.45)
    for c in range(3):
        arr[m1, c] = arr[m1, c] * 0.55 + speck_rgb[c] * 0.45
        arr[m2, c] = arr[m2, c] * 0.50 + speck2_rgb[c] * 0.50
    img = Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), mode="RGB")
    return _load_packed_image(name, img, "sRGB")


def _gen_veined_marble_texture(name, base, warm, cream, rust, size=512, seed=42):
    """Truly seamless veined marble texture (zero tile seams at integer UV boundaries)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = _fbm_noise(size, seed=seed, octaves=5)
    n2 = _fbm_noise(size, seed=seed + 11, octaves=5)
    n3 = _fbm_noise(size, seed=seed + 29, octaves=4)

    # Strictly integer multiples of 2*pi so sin() wraps seamlessly at x=0/1 and y=0/1!
    vein_field = np.sin((x * 2.0 + y * 2.0) * math.tau + n1 * 4.2)
    thin_vein = np.exp(-((np.abs(vein_field)) * 10.5))
    pale_patch = np.clip((n2 - 0.52) * 2.8, 0.0, 1.0)
    dark_crack = np.exp(-((np.abs(np.sin((x * 2.0 - y * 3.0) * math.tau + n3 * 5.0))) * 24.0))

    base = np.array(base, dtype=np.float32)
    warm = np.array(warm, dtype=np.float32)
    cream = np.array(cream, dtype=np.float32)
    rust = np.array(rust, dtype=np.float32)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        col = base[c] * (1.0 - n1 * 0.5) + warm[c] * (n1 * 0.5)
        col = col * (1.0 - pale_patch * 0.78) + cream[c] * (pale_patch * 0.78)
        col = col * (1.0 - thin_vein * 0.52) + cream[c] * (thin_vein * 0.52)
        col = col * (1.0 - dark_crack * 0.62) + rust[c] * (dark_crack * 0.62)
        rgb[:, :, c] = col

    img = Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8), mode="RGB")
    return _load_packed_image(name, img, "sRGB")


def _gen_pink_marble_texture(name="tex_pink_marble", size=512, seed=42):
    """Warm salmon-pink / rose veined Jerusalem marble matching M03B & F050 photos."""
    return _gen_veined_marble_texture(
        name,
        base=(0.74, 0.43, 0.31), warm=(0.85, 0.56, 0.42),
        cream=(0.94, 0.89, 0.82), rust=(0.36, 0.14, 0.09),
        size=size, seed=seed,
    )


def _gen_beige_marble_texture(name="tex_beige_marble", size=512, seed=204):
    """Warm honey-tan / cream veined Jerusalem marble matching F045, F070, F080, F100, F140."""
    return _gen_veined_marble_texture(
        name,
        base=(0.74, 0.58, 0.41), warm=(0.84, 0.70, 0.53),
        cream=(0.94, 0.88, 0.77), rust=(0.48, 0.30, 0.17),
        size=size, seed=seed,
    )


def _gen_cast_metal_rough_and_normal(name, lo=0.22, hi=0.40, seed=5, size=256, n_strength=1.2):
    n = _fbm_noise(size, seed=seed, octaves=5)
    vals = lo + (hi - lo) * n
    r_pil = Image.fromarray(np.clip(vals * 255, 0, 255).astype(np.uint8), mode="L")
    h_pil = Image.fromarray(np.clip(n * 255, 0, 255).astype(np.uint8), mode="L")
    return (
        _load_packed_image(f"r_{name}", r_pil, "Non-Color", use_jpeg=True),
        _load_normal_image(f"n_{name}", h_pil, strength=n_strength),
    )


def get_material_palette():
    """Return dictionary of reusable luxury museum metal & stone materials."""
    r_silver, n_silver = _gen_cast_metal_rough_and_normal("cast_silver", 0.20, 0.36, seed=101, n_strength=1.0)
    r_gold, n_gold = _gen_cast_metal_rough_and_normal("cast_gold", 0.18, 0.32, seed=102, n_strength=0.9)
    r_bronze, n_bronze = _gen_cast_metal_rough_and_normal("cast_bronze", 0.24, 0.44, seed=103, n_strength=1.3)

    t_black_granite = _gen_granite_texture(
        "tex_black_granite", (0.012, 0.013, 0.015), (0.065, 0.068, 0.072), (0.004, 0.004, 0.005), seed=201
    )
    t_grey_granite = _gen_granite_texture(
        "tex_grey_granite", (0.14, 0.145, 0.15), (0.34, 0.35, 0.36), (0.05, 0.055, 0.06), seed=202
    )
    t_pink_marble = _gen_pink_marble_texture("tex_pink_marble", size=512, seed=203)
    # Warm cream-honey / beige veined Jerusalem marble for Mezuzah stands (F045, F070, F080, F100, F140)
    t_beige_marble = _gen_beige_marble_texture("tex_beige_marble", size=512, seed=204)
    t_green_marble = _gen_veined_marble_texture(
        "tex_green_marble",
        base=(0.06, 0.17, 0.12), warm=(0.10, 0.24, 0.17),
        cream=(0.68, 0.76, 0.70), rust=(0.02, 0.06, 0.04),
        size=512, seed=205,
    )
    t_white_marble = _gen_veined_marble_texture(
        "tex_white_marble",
        base=(0.82, 0.83, 0.84), warm=(0.89, 0.89, 0.90),
        cream=(0.95, 0.95, 0.96), rust=(0.56, 0.58, 0.60),
        size=512, seed=206,
    )

    return {
        # Bright cast sterling silver / pewter (Frank Meisler signature silver)
        "silver": _make_bsdf_mat(
            "FM_Silver", (0.76, 0.75, 0.73, 1.0), metallic=0.94, roughness=0.26,
            rough_img=r_silver, normal_img=n_silver, normal_strength=0.24, uv_scale=3.5
        ),
        "silver_satin": _make_bsdf_mat(
            "FM_SilverSatin", (0.64, 0.63, 0.61, 1.0), metallic=0.88, roughness=0.38,
            rough_img=r_silver, normal_img=n_silver, normal_strength=0.34, uv_scale=4.5
        ),
        "silver_dark": _make_bsdf_mat(
            "FM_SilverDark", (0.22, 0.21, 0.20, 1.0), metallic=0.76, roughness=0.48,
            rough_img=r_silver
        ),
        # Rich 24k brushed/polished gold & warm stippled antique gold (calibrated for AgX & ACES!)
        "gold": _make_bsdf_mat(
            "FM_Gold", (0.85, 0.61, 0.18, 1.0), metallic=0.96, roughness=0.22,
            rough_img=r_gold, normal_img=n_gold, normal_strength=0.18, uv_scale=3.5
        ),
        "gold_polished": _make_bsdf_mat(
            "FM_GoldPolished", (0.91, 0.67, 0.21, 1.0), metallic=0.98, roughness=0.14
        ),
        "gold_antique": _make_bsdf_mat(
            "FM_GoldAntique", (0.68, 0.46, 0.13, 1.0), metallic=0.92, roughness=0.33,
            rough_img=r_gold, normal_img=n_gold, normal_strength=0.32, uv_scale=5.0
        ),
        # Deep chocolate-espresso patinated bronze (K020-2 Large Bronze Jerusalem Sphere — matches LBJ3.jpg!)
        "bronze_rich": _make_bsdf_mat(
            "FM_BronzeRich", (0.14, 0.078, 0.042, 1.0), metallic=0.84, roughness=0.34,
            rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.30, uv_scale=4.0
        ),
        "bronze_highlight": _make_bsdf_mat(
            "FM_BronzeHighlight", (0.34, 0.21, 0.11, 1.0), metallic=0.90, roughness=0.25,
            rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.18, uv_scale=4.0
        ),
        "bronze_dark": _make_bsdf_mat(
            "FM_BronzeDark", (0.045, 0.024, 0.014, 1.0), metallic=0.65, roughness=0.56
        ),
        # Warm dark antique golden-bronze (K200-2 Mini Bronze Jerusalem Sphere — matches WS-B.jpg!)
        "bronze_gold": _make_bsdf_mat(
            "FM_BronzeGold", (0.24, 0.155, 0.062, 1.0), metallic=0.88, roughness=0.30,
            rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.28, uv_scale=4.0
        ),
        "bronze_gold_hi": _make_bsdf_mat(
            "FM_BronzeGoldHi", (0.56, 0.39, 0.16, 1.0), metallic=0.94, roughness=0.22,
            rough_img=r_gold
        ),
        # Deep shadow recess patina inside arched windows & gates
        "cavity_dark": _make_bsdf_mat(
            "FM_CavityDark", (0.012, 0.010, 0.009, 1.0), metallic=0.10, roughness=0.88
        ),
        # Stone bases
        "black_granite": _make_bsdf_mat(
            "FM_BlackGranite", (0.010, 0.011, 0.013, 1.0), metallic=0.02, roughness=0.16,
            coat=0.16, coat_roughness=0.08, color_img=t_black_granite, uv_scale=2.0
        ),
        "grey_granite": _make_bsdf_mat(
            "FM_GreyGranite", (0.16, 0.17, 0.18, 1.0), metallic=0.02, roughness=0.18,
            coat=0.18, coat_roughness=0.08, color_img=t_grey_granite, uv_scale=2.5
        ),
        "pink_marble": _make_bsdf_mat(
            "FM_PinkMarble", (0.76, 0.50, 0.38, 1.0), metallic=0.02, roughness=0.16,
            coat=0.25, coat_roughness=0.06, color_img=t_pink_marble, uv_scale=1.2
        ),
        "beige_marble": _make_bsdf_mat(
            "FM_BeigeMarble", (0.78, 0.64, 0.48, 1.0), metallic=0.02, roughness=0.20,
            coat=0.22, coat_roughness=0.08, color_img=t_beige_marble, uv_scale=1.5
        ),
        "green_marble": _make_bsdf_mat(
            "FM_GreenMarble", (0.08, 0.20, 0.14, 1.0), metallic=0.02, roughness=0.16,
            coat=0.26, coat_roughness=0.06, color_img=t_green_marble, uv_scale=1.6
        ),
        "white_marble": _make_bsdf_mat(
            "FM_WhiteMarble", (0.86, 0.87, 0.88, 1.0), metallic=0.02, roughness=0.22,
            coat=0.20, coat_roughness=0.08, color_img=t_white_marble, uv_scale=1.5
        ),
        "bronze_verdigris": _make_bsdf_mat(
            "FM_BronzeVerdigris", (0.11, 0.24, 0.22, 1.0), metallic=0.68, roughness=0.40,
            rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.26, uv_scale=4.0
        ),
        "bronze_mahogany": _make_bsdf_mat(
            "FM_BronzeMahogany", (0.18, 0.065, 0.028, 1.0), metallic=0.80, roughness=0.26,
            coat=0.20, coat_roughness=0.10, rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.16, uv_scale=3.5
        ),
        "obsidian_back": _make_bsdf_mat(
            "FM_ObsidianBack", (0.012, 0.012, 0.014, 1.0), metallic=0.03, roughness=0.18,
            coat=0.18, coat_roughness=0.08
        ),
        # Deep midnight cobalt Lapis Lazuli cabochon
        "lapis": _make_bsdf_mat(
            "FM_Lapis", (0.012, 0.035, 0.26, 1.0), metallic=0.02, roughness=0.10,
            coat=0.24, coat_roughness=0.06
        ),
        # Brushed aluminum for WA-003 rear frame
        "aluminum": _make_bsdf_mat(
            "FM_Aluminum", (0.68, 0.69, 0.70, 1.0), metallic=0.90, roughness=0.34,
            rough_img=r_silver
        ),
        # Creamy ivory Shabbat/Hanukkah wax candle & dark wick
        "white_wax": _make_bsdf_mat(
            "FM_WhiteWax", (0.92, 0.89, 0.82, 1.0), metallic=0.0, roughness=0.42
        ),
        "wick": _make_bsdf_mat(
            "FM_Wick", (0.04, 0.035, 0.03, 1.0), metallic=0.0, roughness=0.90
        ),
        # Clear optical crystal glass insert (glTF-friendly semi-transparent glass)
        "crystal_glass": _make_glass_mat("FM_CrystalGlass"),
        # Rich polished wood & polychrome enamels (used in Jewish Artifacts, Color, Modern, Jewellery)
        "walnut_wood": _make_bsdf_mat(
            "FM_WalnutWood", (0.14, 0.068, 0.032, 1.0), metallic=0.02, roughness=0.28,
            coat=0.30, coat_roughness=0.10
        ),
        "enamel_red": _make_bsdf_mat("FM_EnamelRed", (0.58, 0.035, 0.035, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_blue": _make_bsdf_mat("FM_EnamelBlue", (0.025, 0.14, 0.52, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_turquoise": _make_bsdf_mat("FM_EnamelTurq", (0.03, 0.42, 0.48, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_green": _make_bsdf_mat("FM_EnamelGreen", (0.04, 0.34, 0.10, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_yellow": _make_bsdf_mat("FM_EnamelYellow", (0.88, 0.62, 0.03, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_orange": _make_bsdf_mat("FM_EnamelOrange", (0.82, 0.24, 0.02, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_purple": _make_bsdf_mat("FM_EnamelPurple", (0.28, 0.04, 0.38, 1.0), metallic=0.08, roughness=0.14, coat=0.5, coat_roughness=0.06),
        "enamel_white": _make_bsdf_mat("FM_EnamelWhite", (0.90, 0.89, 0.86, 1.0), metallic=0.04, roughness=0.16, coat=0.4, coat_roughness=0.06),
    }


def make_signature_plaque_material(name="FM_SigPlaque", text="Frank Meisler",
                                   bg_mode="dark", gold_border=False):
    """Generate crisp gold calligraphic 'Frank Meisler' or 'JERUSALEM' nameplate material."""
    w, h = 512, 160
    if bg_mode == "gold_plaque":
        img = Image.new("RGB", (w, h), (196, 154, 68))
        d = ImageDraw.Draw(img)
        # Stippled recessed border
        d.rectangle([6, 6, w - 7, h - 7], outline=(98, 72, 26), width=8)
        d.rectangle([18, 18, w - 19, h - 19], outline=(235, 198, 108), width=4)
        f = ImageFont.truetype(FONT_SERIF_BOLD, 56 if len(text) <= 10 else 44)
        bbox = d.textbbox((0, 0), text, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((w - tw) / 2 + 2, (h - th) / 2 - 4 + 2), text, fill=(75, 52, 16), font=f)
        d.text(((w - tw) / 2, (h - th) / 2 - 4), text, fill=(238, 206, 122), font=f)
        c_img = _load_packed_image(f"tex_{name}", img, "sRGB")
        return _make_bsdf_mat(name, metallic=0.94, roughness=0.26, color_img=c_img)
    else:
        # Dark granite background with raised gleaming gold script lettering
        img = Image.new("RGB", (w, h), (14, 15, 16))
        d = ImageDraw.Draw(img)
        if gold_border:
            d.rounded_rectangle([8, 8, w - 9, h - 9], radius=18, fill=(182, 144, 64), outline=(238, 204, 118), width=5)
            d.rounded_rectangle([18, 18, w - 19, h - 19], radius=12, outline=(95, 70, 24), width=3)
            f1 = ImageFont.truetype(FONT_SERIF_BOLD, 42)
            f2 = ImageFont.truetype(FONT_SERIF_ITALIC, 30)
            b1 = d.textbbox((0, 0), '"JERUSALEM"', font=f1)
            b2 = d.textbbox((0, 0), "Frank Meisler © Israel", font=f2)
            d.text(((w - (b1[2] - b1[0])) / 2, 26), '"JERUSALEM"', fill=(72, 50, 14), font=f1)
            d.text(((w - (b2[2] - b2[0])) / 2, 86), "Frank Meisler © Israel", fill=(72, 50, 14), font=f2)
            c_img = _load_packed_image(f"tex_{name}", img, "sRGB")
            return _make_bsdf_mat(name, metallic=0.95, roughness=0.25, color_img=c_img)
        else:
            # Seamlessly matches jet-black granite so only gleaming gold script stands out
            img = Image.new("RGB", (w, h), (4, 4, 5))
            d = ImageDraw.Draw(img)
            f = ImageFont.truetype(FONT_SERIF_ITALIC, 54)
            bbox = d.textbbox((0, 0), text, font=f)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            d.text(((w - tw) / 2, (h - th) / 2 - 6), text, fill=(235, 190, 74), font=f)
            c_img = _load_packed_image(f"tex_{name}", img, "sRGB", use_jpeg=False)
            return _make_bsdf_mat(name, metallic=0.12, roughness=0.18, color_img=c_img)


def make_trophy_ribbon_material(name="FM_TrophyRibbon"):
    """
    Generate crisp multilingual embossed gold ribbon texture matching M03A/M03B photos:
    'ירושלים · JERUSALEM · HIEROSOLIMA · ИЕРУСАЛИМ · GERUSALEMME · JERUSALÉN'
    """
    w, h = 2048, 256
    # Brushed antique gold background with raised gold top/bottom rim bands
    img = Image.new("RGB", (w, h), (214, 178, 98))
    d = ImageDraw.Draw(img)
    # Slight vertical shading + crisp top/bottom borders
    d.rectangle([0, 0, w, 18], fill=(238, 206, 126))
    d.rectangle([0, 18, w, 24], fill=(112, 84, 34))
    d.rectangle([0, h - 18, w, h], fill=(238, 206, 126))
    d.rectangle([0, h - 24, w, h - 18], fill=(112, 84, 34))

    f_big_he = ImageFont.truetype(FONT_SANS_BOLD, 132)
    f_big_en = ImageFont.truetype(FONT_SERIF_BOLD, 114)
    f_sm = ImageFont.truetype(FONT_SANS_BOLD, 48)

    # Repeating multilingual strip across the full spiral length
    segments = [
        ("pair", ("GERUSALEMME", "JERUSALÉN"), ("ИЕРУСАЛИМ", "JERUSALEM")),
        ("big_he", "ירושלים"),
        ("pair", ("HIEROSOLIMA", "ИЕРУСАЛИМ"), ("JERUSALEM", "ירושלים")),
        ("big_en", "JERUSALEM"),
        ("pair", ("GERUSALEMME", "JERUSALÉN"), ("HIEROSOLIMA", "ИЕРУСАЛИМ")),
        ("big_he", "ירושלים"),
    ]
    x = 24
    ink = (28, 22, 14)
    for seg in segments:
        if x > w - 40:
            break
        kind = seg[0]
        if kind == "big_he":
            txt = seg[1]
            bb = d.textbbox((0, 0), txt, font=f_big_he)
            d.text((x, 42), txt, fill=ink, font=f_big_he)
            x += (bb[2] - bb[0]) + 34
        elif kind == "big_en":
            txt = seg[1]
            bb = d.textbbox((0, 0), txt, font=f_big_en)
            d.text((x, 54), txt, fill=ink, font=f_big_en)
            x += (bb[2] - bb[0]) + 34
        else:
            top_txt = f"{seg[1][0]}  {seg[1][1]}"
            bot_txt = f"{seg[2][0]}  {seg[2][1]}"
            b1 = d.textbbox((0, 0), top_txt, font=f_sm)
            b2 = d.textbbox((0, 0), bot_txt, font=f_sm)
            d.text((x, 52), top_txt, fill=ink, font=f_sm)
            d.text((x, 128), bot_txt, fill=ink, font=f_sm)
            x += max(b1[2] - b1[0], b2[2] - b2[0]) + 36

    # Create true tangent-space normal map from embossed lettering luminance
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=False)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.5)
    return _make_bsdf_mat(name, metallic=0.92, roughness=0.26, color_img=c_img, normal_img=n_img, normal_strength=0.45)


def make_hebrew_banner_material(name, text, bg_rgb=(218, 174, 68), ink_rgb=(68, 44, 12), font_size=68, border=True, square=False):
    """Curved gold ribbon banner, square medallion, or flush granite plaque with crisp Hebrew inscription."""
    lines = text.split("\n")
    if square:
        w, h = 384, 384
    else:
        w = 1024 if len(lines) == 1 else 512
        h = 144 if len(lines) == 1 else max(256, len(lines) * (font_size + 28) + 40)
    img = Image.new("RGB", (w, h), bg_rgb)
    d = ImageDraw.Draw(img)
    if border:
        d.rectangle([0, 0, w, 10], fill=(244, 210, 118))
        d.rectangle([0, h - 10, w, h], fill=(244, 210, 118))
        d.rectangle([0, 10, w, 14], fill=ink_rgb)
        d.rectangle([0, h - 14, w, h - 10], fill=ink_rgb)
    f = ImageFont.truetype(FONT_SANS_BOLD, font_size)
    if len(lines) == 1:
        bb = d.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.text(((w - tw) / 2 - bb[0], (h - th) / 2 - bb[1]), text, fill=ink_rgb, font=f)
    else:
        total_h = len(lines) * (font_size + 18)
        y = (h - total_h) / 2
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f)
            tw = bb[2] - bb[0]
            d.text(((w - tw) / 2, y), ln, fill=ink_rgb, font=f)
            y += font_size + 18
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=False)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.4)
    return _make_bsdf_mat(name, metallic=0.88 if border else 0.16, roughness=0.26 if border else 0.18,
                          color_img=c_img, normal_img=n_img, normal_strength=0.40 if border else 0.20)


def make_round_hebrew_medallion_material(name, lines):
    """Square braided-gold circular Hebrew medallion texture (matches L120/06.png back)."""
    sz = 512
    img = Image.new("RGB", (sz, sz), (212, 166, 62))
    d = ImageDraw.Draw(img)
    d.ellipse([18, 18, sz - 18, sz - 18], outline=(82, 54, 16), width=14)
    d.ellipse([36, 36, sz - 36, sz - 36], outline=(242, 206, 112), width=6)
    d.ellipse([54, 54, sz - 54, sz - 54], outline=(72, 48, 14), width=8)
    f = ImageFont.truetype(FONT_SANS_BOLD, 54)
    y = 92
    for line in lines:
        bb = d.textbbox((0, 0), line, font=f)
        tw = bb[2] - bb[0]
        d.text(((sz - tw) / 2 + 2, y + 2), line, fill=(246, 214, 128), font=f)
        d.text(((sz - tw) / 2, y), line, fill=(56, 36, 10), font=f)
        y += 66
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=False)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.5)
    return _make_bsdf_mat(name, metallic=0.90, roughness=0.28, color_img=c_img, normal_img=n_img, normal_strength=0.42)


def make_inscribed_silver_back_material(name, lines, size=(512, 512)):
    """Satin silver reverse face with crisp raised dark-outlined scripture lines."""
    w, h = size
    img = Image.new("RGB", (w, h), (192, 190, 186))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_SERIF_ITALIC, 22)
    y = int(h * 0.54)
    for line in lines:
        bb = d.textbbox((0, 0), line, font=f)
        tw = bb[2] - bb[0]
        d.text(((w - tw) / 2 + 1, y + 1), line, fill=(58, 56, 54), font=f)
        d.text(((w - tw) / 2, y), line, fill=(228, 226, 222), font=f)
        y += 30
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB")
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=1.3)
    return _make_bsdf_mat(name, metallic=0.88, roughness=0.34, color_img=c_img, normal_img=n_img, normal_strength=0.38)


def make_photo_print_metal_material(name, photo_path):
    """High-resolution metallic wall art print material (for WA-003 Concrete Jerusalem Sphere)."""
    src = Image.open(photo_path).convert("RGB")
    gray = src.convert("L").resize((384, 384), Image.LANCZOS)
    rough = Image.eval(gray, lambda v: int(76 + (255 - v) * 0.42))
    h_map = gray.filter(ImageFilter.GaussianBlur(radius=0.8))

    c_img = _load_packed_image(f"tex_{name}_col", src, "sRGB", use_jpeg=True)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", h_map, strength=0.9)
    return _make_bsdf_mat(
        name, metallic=0.42, roughness=0.36, coat=0.14, coat_roughness=0.16,
        color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.22
    )


def make_klaf_scroll_material(name="FM_KlafScroll", mode="exposed"):
    """
    Generate realistic kosher Hebrew parchment scroll ('Klaf') texture:
    - mode='exposed': Cream-white parchment filled with neat black calligraphic Hebrew Shema lines
    - mode='rolled_shaddai': Aged natural ivory-tan parchment roll with crisp black 'שדי' on outer roll
    """
    w, h = 512, 768
    n = _fbm_noise(256, seed=701 if mode == "exposed" else 702, octaves=4)
    n_im = Image.fromarray((n * 255).astype(np.uint8), mode="L").resize((w, h), Image.BICUBIC)
    n_arr = np.asarray(n_im, dtype=np.float32) / 255.0

    arr = np.zeros((h, w, 3), dtype=np.float32)
    if mode == "exposed":
        base = (0.93, 0.90, 0.83)
        for c in range(3):
            arr[:, :, c] = base[c] * (0.92 + 0.12 * n_arr)
    else:
        base = (0.76, 0.67, 0.52)
        for c in range(3):
            arr[:, :, c] = base[c] * (0.86 + 0.24 * n_arr)
    img = Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(img)

    if mode == "exposed":
        f = ImageFont.truetype(FONT_SANS_BOLD, 24)
        he_lines = [
            "שמע ישראל ה' אלהינו ה' אחד",
            "ואהבת את ה' אלהיך בכל לבבך",
            "ובכל נפשך ובכל מאדך והיו",
            "הדברים האלה אשר אנכי מצוך",
            "היום על לבבך ושננתם לבניך",
            "ודברת בם בשבתך בביתך ובלכתך",
            "בדרך ובשכבך ובקומך וקשרתם",
            "לאות על ידך והיו לטטפת בין",
            "עיניך וכתבתם על מזזות ביתך",
            "ובשעריך והיה אם שמע תשמעו",
            "אל מצותי אשר אנכי מצוה אתכם",
            "היום לאהבה את ה' אלהיכם",
            "ולעבדו בכל לבבכם ובכל נפשכם",
            "ונתתי מטר ארצכם בעתו יורה",
            "ומלקוש ואספת דגנך ותירשך",
            "ויצהרך ונתתי עשב בשדך לבהמתך",
            "ואכלת ושבעת השמרו לכם פן",
            "יפתה לבבכם וסרתם ועבדתם",
            "אלהים אחרים והשתחויתם להם",
            "למען ירבו ימיכם וימי בניכם",
            "על האדמה אשר נשבע ה' לאבתיכם",
        ]
        y = 32
        for line in he_lines:
            bb = d.textbbox((0, 0), line, font=f)
            tw = bb[2] - bb[0]
            d.text(((w - tw) / 2, y), line, fill=(22, 18, 16), font=f)
            y += 33
    else:
        # Subtle vertical parchment seam line + bold black 'שדי' in upper-middle right
        d.line([(int(w * 0.12), 0), (int(w * 0.12), h)], fill=(120, 102, 76), width=3)
        f = ImageFont.truetype(FONT_SANS_BOLD, 64)
        txt = "שדי"
        bb = d.textbbox((0, 0), txt, font=f)
        tw = bb[2] - bb[0]
        d.text(((w - tw) / 2, int(h * 0.24)), txt, fill=(32, 24, 18), font=f)

    c_img = _load_packed_image(f"tex_{name}", img, "sRGB", use_jpeg=True)
    return _make_bsdf_mat(name, metallic=0.0, roughness=0.72, color_img=c_img)
