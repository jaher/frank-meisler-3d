"""
Foundry-Grade glTF 2.0 & Cycles PBR Material Library for Frank Meisler Fine Art Sculptures.

Every metallic, stone, wood, lapis, enamel, and inscribed material is backed by paired
seamless multi-map PBR image textures (albedo color variation + tarnish/patina, physical
roughness variation, and crisp tangent-space normal maps) so every sculpture reads up close
as real hand-cast, hand-chased Old Jaffa foundry metal and crystalline polished stone.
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


def _load_packed_image(name, pil_img, colorspace="sRGB", use_jpeg=True, quality=86):
    """Save a PIL Image to temp PNG/JPG, load into Blender, pack into blend/glb."""
    ext = "jpg" if use_jpeg else "png"
    path = os.path.join(_TEX_TMP_DIR, f"{name}.{ext}")
    if use_jpeg:
        pil_img.convert("RGB").save(path, "JPEG", quality=quality, optimize=True)
    else:
        pil_img.save(path, "PNG", optimize=True)
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.load(path)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def _height_to_normal_pil(gray_pil, strength=1.6):
    """Convert a grayscale height PIL image to a true glTF tangent-space RGB normal map (B ≈ 255)."""
    h = np.asarray(gray_pil.convert("L"), dtype=np.float32) / 255.0
    # 3x3 Sobel gradient for crisp, noise-free tangent-space normals
    tl = np.roll(np.roll(h, 1, axis=0), 1, axis=1)
    t = np.roll(h, 1, axis=0)
    tr = np.roll(np.roll(h, 1, axis=0), -1, axis=1)
    l = np.roll(h, 1, axis=1)
    r = np.roll(h, -1, axis=1)
    bl = np.roll(np.roll(h, -1, axis=0), 1, axis=1)
    b = np.roll(h, -1, axis=0)
    br = np.roll(np.roll(h, -1, axis=0), -1, axis=1)

    dx = ((tr + 2.0 * r + br) - (tl + 2.0 * l + bl)) * (strength * 0.32)
    dy = ((bl + 2.0 * b + br) - (tl + 2.0 * t + tr)) * (strength * 0.32)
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


def _load_normal_image(name, gray_pil, strength=1.6):
    norm_pil = _height_to_normal_pil(gray_pil, strength=strength)
    return _load_packed_image(name, norm_pil, colorspace="Non-Color", use_jpeg=False)


def _fbm_noise(size=256, seed=1, octaves=4, base_freq=4):
    """Truly seamless toroidal multi-octave numpy noise in [0, 1] (zero wrap seams!)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for o in range(octaves):
        freq = min(size // 2, base_freq * (2 ** o))
        grid = rng.random((freq, freq)).astype(np.float32)
        pad = 1
        g_pad = np.pad(grid, pad, mode="wrap")
        up = int(round(size * (freq + 2 * pad) / freq))
        im = Image.fromarray((g_pad * 255).astype(np.uint8), mode="L").resize((up, up), Image.BICUBIC)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        off = (up - size) // 2
        acc += arr[off:off + size, off:off + size] * amp
        total += amp
        amp *= 0.52
    return acc / total


def _aniso_brush_noise(size=384, seed=71, freq_x=6, freq_y=110):
    """Seamless directional jeweler's hand-chasing / wire-brush striation field in [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq_y, freq_x)).astype(np.float32)
    g_pad = np.pad(grid, 1, mode="wrap")
    up_w = int(round(size * (freq_x + 2) / freq_x))
    up_h = int(round(size * (freq_y + 2) / freq_y))
    im = Image.fromarray((g_pad * 255).astype(np.uint8), mode="L").resize((up_w, up_h), Image.BICUBIC)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    ox = (up_w - size) // 2
    oy = (up_h - size) // 2
    return arr[oy:oy + size, ox:ox + size]


def _foundry_micro_grain(size=384, seed=91):
    """Combine fine sand-cast micro-pebble grain, hammered dimples, directional chasing marks, and micro-scratches."""
    rng = np.random.default_rng(seed)
    # 1. Higher-frequency sand-cast investment & hand-hammered micro-pebble grain (zero big blotches!)
    cast_broad = _fbm_noise(size, seed=seed, octaves=5, base_freq=8)
    fine_raw = rng.normal(0.5, 0.18, (size, size)).astype(np.float32)
    fine_im = Image.fromarray(np.clip(fine_raw * 255, 0, 255).astype(np.uint8), mode="L")
    fine_pebble = np.asarray(fine_im.filter(ImageFilter.GaussianBlur(radius=0.50)), dtype=np.float32) / 255.0

    # 2. Crossed hand-chasing / buffing brush streaks (primary + subtle angled secondary)
    b1 = _aniso_brush_noise(size, seed=seed + 13, freq_x=7, freq_y=104)
    b2 = _aniso_brush_noise(size, seed=seed + 29, freq_x=96, freq_y=9)
    brush = b1 * 0.70 + b2 * 0.30

    # 3. Delicate hand-finishing micro-scratches / burnish marks
    scratch_img = Image.new("L", (size, size), 128)
    sd = ImageDraw.Draw(scratch_img)
    for _ in range(44):
        x0 = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        ang = float(rng.uniform(0, math.tau))
        ln = float(rng.uniform(12, 48))
        x1 = int(x0 + math.cos(ang) * ln)
        y1 = int(y0 + math.sin(ang) * ln)
        val = int(rng.integers(156, 212)) if rng.random() > 0.4 else int(rng.integers(70, 108))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                sd.line([(x0 + ox, y0 + oy), (x1 + ox, y1 + oy)], fill=val, width=1)
    scratch = np.asarray(scratch_img.filter(ImageFilter.GaussianBlur(radius=0.4)), dtype=np.float32) / 255.0

    # Unified crisp foundry heightfield
    height = np.clip(cast_broad * 0.38 + fine_pebble * 0.32 + brush * 0.22 + (scratch - 0.5) * 0.26, 0.0, 1.0)
    return cast_broad, fine_pebble, brush, scratch, height


def _gen_foundry_metal_pbr(
    name,
    base_rgb,
    patina_rgb,
    burnish_rgb,
    rough_lo=0.14,
    rough_hi=0.46,
    patina_amount=0.42,
    seed=101,
    size=384,
    normal_size=256,
    n_strength=1.75,
    shared_normal_img=None,
):
    """
    Generate paired seamless foundry metal PBR maps (384px color + 256px roughness + 256px normal).
    """
    cast_broad, fine_pebble, brush, scratch, height = _foundry_micro_grain(size, seed=seed)
    patina_cloud = _fbm_noise(size, seed=seed + 53, octaves=4, base_freq=10)

    # Fine-grained micro-valley oxidation & burnished high points (organic, never blotchy!)
    pat_mask = np.clip(((1.0 - height) * 0.68 + patina_cloud * 0.42 - 0.32) * 1.8 * patina_amount, 0.0, 0.72)
    burn_mask = np.clip((height - 0.56) * 2.3 + (brush - 0.52) * 0.60, 0.0, 0.62)
    scratch_hi = np.clip((scratch - 0.56) * 1.7, 0.0, 0.40)

    base = np.array(base_rgb, dtype=np.float32)
    pat = np.array(patina_rgb, dtype=np.float32)
    burn = np.array(burnish_rgb, dtype=np.float32)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        col = base[c] * (0.93 + 0.12 * cast_broad + 0.08 * (fine_pebble - 0.5))
        col = col * (1.0 - pat_mask) + pat[c] * pat_mask
        col = col * (1.0 - burn_mask * 0.48) + burn[c] * (burn_mask * 0.48)
        col = col * (1.0 - scratch_hi * 0.32) + burn[c] * (scratch_hi * 0.32)
        rgb[:, :, c] = col

    srgb = np.power(np.clip(rgb, 0.0, 1.0), 1.0 / 2.2)
    col_pil = Image.fromarray(np.clip(srgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")

    # 256px roughness map (keeps glTF ORM PNG lean & crisp under tiling!)
    r_field = rough_lo + (rough_hi - rough_lo) * np.clip(
        0.54 * (1.0 - height) + 0.30 * patina_cloud + 0.18 * (1.0 - brush) - 0.20 * scratch_hi,
        0.0,
        1.0,
    )
    rough_pil = Image.fromarray(np.clip(r_field * 255.0, 0, 255).astype(np.uint8), mode="L")
    if normal_size != size:
        rough_pil = rough_pil.resize((normal_size, normal_size), Image.LANCZOS)

    c_img = _load_packed_image(f"c_{name}", col_pil, "sRGB", use_jpeg=True, quality=85)
    r_img = _load_packed_image(f"r_{name}", rough_pil, "Non-Color", use_jpeg=True, quality=84)

    if shared_normal_img is not None:
        n_img = shared_normal_img
    else:
        h_pil = Image.fromarray(np.clip(height * 255.0, 0, 255).astype(np.uint8), mode="L")
        if normal_size != size:
            h_pil = h_pil.resize((normal_size, normal_size), Image.LANCZOS)
        n_img = _load_normal_image(f"n_{name}", h_pil, strength=n_strength)

    return c_img, r_img, n_img


def _gen_granite_pbr(name, base_rgb, speck_rgb, speck2_rgb, speck3_rgb, seed=201, size=384, normal_size=256):
    """Realistic fine-grained crystalline granite base with crisp sparkling quartz/mica flecks, roughness sparkle & crystal normal."""
    n1 = _fbm_noise(size, seed=seed, octaves=5, base_freq=8)
    n2 = _fbm_noise(size, seed=seed + 17, octaves=5, base_freq=12)
    rng = np.random.default_rng(seed + 33)
    fine1 = rng.random((size, size)).astype(np.float32)
    fine2 = rng.random((size, size)).astype(np.float32)

    # Crisp fine crystalline salt-and-pepper granite grains (matching real Frank Meisler granite plinths!)
    cryst_im = Image.fromarray((fine1 * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.35))
    cryst = np.asarray(cryst_im, dtype=np.float32) / 255.0

    arr = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = base_rgb[c] * (0.76 + 0.44 * n1)

    m_quartz = cryst > 0.64
    m_mica = (fine2 > 0.87) & (n2 > 0.30)
    m_biotite = (cryst < 0.32) & (n2 > 0.38)
    for c in range(3):
        arr[m_quartz, c] = arr[m_quartz, c] * 0.48 + speck_rgb[c] * 0.52
        arr[m_mica, c] = arr[m_mica, c] * 0.35 + speck3_rgb[c] * 0.65
        arr[m_biotite, c] = arr[m_biotite, c] * 0.40 + speck2_rgb[c] * 0.60

    srgb = np.power(np.clip(arr, 0.0, 1.0), 1.0 / 2.2)
    c_img = _load_packed_image(f"c_{name}", Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True, quality=88)

    # Quartz/mica crystals gleam at roughness ~0.08 while honed stone matrix is ~0.24–0.34
    rough = np.full((size, size), 0.24, dtype=np.float32) + 0.12 * (1.0 - n1)
    rough[m_quartz] = 0.14
    rough[m_mica] = 0.07
    rough[m_biotite] = 0.34
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS), "Non-Color", use_jpeg=True, quality=84)

    # Subtle pitted crystal facet relief normal
    h_arr = np.clip(0.55 + 0.20 * n2 + 0.20 * (cryst - 0.5) - 0.15 * m_biotite.astype(np.float32) + 0.14 * m_mica.astype(np.float32), 0.0, 1.0)
    h_pil = Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS)
    n_img = _load_normal_image(f"n_{name}", h_pil, strength=1.45)
    return c_img, r_img, n_img


def _gen_veined_marble_pbr(name, base, warm, cream, rust, size=512, normal_size=256, seed=42):
    """Seamless veined Jerusalem/Carrara marble with paired color + roughness + honed-vein normal."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = _fbm_noise(size, seed=seed, octaves=5)
    n2 = _fbm_noise(size, seed=seed + 11, octaves=5)
    n3 = _fbm_noise(size, seed=seed + 29, octaves=4)

    vein_field = np.sin((x * 2.0 + y * 2.0) * math.tau + n1 * 4.2)
    thin_vein = np.exp(-((np.abs(vein_field)) * 10.5))
    pale_patch = np.clip((n2 - 0.50) * 2.7, 0.0, 1.0)
    dark_crack = np.exp(-((np.abs(np.sin((x * 2.0 - y * 3.0) * math.tau + n3 * 5.0))) * 24.0))

    base = np.array(base, dtype=np.float32)
    warm = np.array(warm, dtype=np.float32)
    cream = np.array(cream, dtype=np.float32)
    rust = np.array(rust, dtype=np.float32)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        col = base[c] * (1.0 - n1 * 0.52) + warm[c] * (n1 * 0.52)
        col = col * (1.0 - pale_patch * 0.76) + cream[c] * (pale_patch * 0.76)
        col = col * (1.0 - thin_vein * 0.54) + cream[c] * (thin_vein * 0.54)
        col = col * (1.0 - dark_crack * 0.65) + rust[c] * (dark_crack * 0.65)
        rgb[:, :, c] = col

    c_img = _load_packed_image(name, Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB", use_jpeg=True, quality=88)

    # Mineral cracks & rustic veins read slightly more matte than polished calcite matrix
    rough = np.clip(0.13 + 0.11 * (1.0 - n2) + 0.18 * dark_crack + 0.08 * thin_vein, 0.08, 0.45)
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS), "Non-Color", use_jpeg=True, quality=84)

    h_arr = np.clip(0.68 + 0.16 * n1 + 0.08 * pale_patch - 0.34 * dark_crack - 0.10 * thin_vein, 0.0, 1.0)
    h_pil = Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS)
    n_img = _load_normal_image(f"n_{name}", h_pil, strength=1.35)
    return c_img, r_img, n_img


def _gen_veined_marble_texture(name, base, warm, cream, rust, size=512, seed=42):
    """Backwards-compatible wrapper returning just the color image."""
    c_img, _, _ = _gen_veined_marble_pbr(name, base, warm, cream, rust, size=size, seed=seed)
    return c_img


def _gen_walnut_wood_pbr(name="tex_walnut_wood", size=384, normal_size=256, seed=311):
    """Cathedral-grain polished walnut wood with open pores, satin roughness & wood fiber normal."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = _fbm_noise(size, seed=seed, octaves=4)
    n2 = _fbm_noise(size, seed=seed + 19, octaves=5)
    pores = _aniso_brush_noise(size, seed=seed + 41, freq_x=64, freq_y=12)

    rings = 0.5 + 0.5 * np.sin((x * 5.0 + n1 * 3.8) * math.tau)
    ring_band = np.power(rings, 0.72)
    pore_dip = np.clip((pores - 0.74) * 3.8, 0.0, 1.0)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = np.clip(0.11 + 0.14 * ring_band + 0.04 * n2 - 0.06 * pore_dip, 0.02, 0.45)
    rgb[:, :, 1] = np.clip(0.05 + 0.075 * ring_band + 0.025 * n2 - 0.03 * pore_dip, 0.01, 0.25)
    rgb[:, :, 2] = np.clip(0.022 + 0.035 * ring_band + 0.015 * n2 - 0.015 * pore_dip, 0.005, 0.14)

    srgb = np.power(rgb, 1.0 / 2.2)
    c_img = _load_packed_image(f"c_{name}", Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB")

    rough = np.clip(0.20 + 0.14 * (1.0 - ring_band) + 0.28 * pore_dip, 0.14, 0.65)
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS), "Non-Color")

    h_arr = np.clip(0.66 + 0.18 * ring_band - 0.36 * pore_dip, 0.0, 1.0)
    h_pil = Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS)
    n_img = _load_normal_image(f"n_{name}", h_pil, strength=1.5)
    return c_img, r_img, n_img


def _gen_lapis_pbr(name="tex_lapis_lazuli", size=384, normal_size=256, seed=409):
    """Deep royal ultramarine Lapis Lazuli stone with gleaming golden pyrite flecks & white calcite veins."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n1 = _fbm_noise(size, seed=seed, octaves=4)
    n2 = _fbm_noise(size, seed=seed + 23, octaves=5)
    rng = np.random.default_rng(seed + 59)
    pyrite_raw = rng.random((size, size)).astype(np.float32)
    pyrite = (pyrite_raw > 0.965) & (n2 > 0.42)
    calcite = np.exp(-np.abs(np.sin((x * 2.0 + y * 3.0) * math.tau + n1 * 5.0)) * 22.0) * 0.45

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.005 + 0.012 * n1 + calcite * 0.35
    rgb[:, :, 1] = 0.014 + 0.032 * n1 + calcite * 0.38
    rgb[:, :, 2] = 0.11 + 0.14 * n1 + calcite * 0.30
    # Gleaming gold pyrite crystals embedded in the deep midnight-navy lapis cabochon!
    rgb[pyrite, 0] = 0.88
    rgb[pyrite, 1] = 0.72
    rgb[pyrite, 2] = 0.22

    srgb = np.power(np.clip(rgb, 0.0, 1.0), 1.0 / 2.2)
    c_img = _load_packed_image(f"c_{name}", Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB")

    rough = np.clip(0.10 + 0.08 * (1.0 - n2) + 0.14 * calcite, 0.06, 0.34)
    rough[pyrite] = 0.07
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS), "Non-Color")

    h_arr = np.clip(0.64 + 0.14 * n2 - 0.12 * calcite + 0.18 * pyrite.astype(np.float32), 0.0, 1.0)
    h_pil = Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L").resize((normal_size, normal_size), Image.LANCZOS)
    n_img = _load_normal_image(f"n_{name}", h_pil, strength=1.1)
    return c_img, r_img, n_img


def _gen_enamel_pbr(name, base_rgb, seed=501, size=256, shared_normal_img=None):
    """Kiln-fired cloisonné glass enamel with rich translucent pigment depth & subtle vitreous ripple."""
    n1 = _fbm_noise(size, seed=seed, octaves=4)
    n2 = _fbm_noise(size, seed=seed + 17, octaves=5)
    brush = _aniso_brush_noise(size, seed=seed + 31, freq_x=6, freq_y=64)

    base = np.array(base_rgb[:3], dtype=np.float32)
    rgb = np.zeros((size, size, 3), dtype=np.float32)
    depth_mod = 0.80 + 0.36 * n1 + 0.08 * (brush - 0.5)
    for c in range(3):
        rgb[:, :, c] = np.clip(base[c] * depth_mod, 0.0, 1.0)

    srgb = np.power(rgb, 1.0 / 2.2)
    c_img = _load_packed_image(f"c_{name}", Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB")

    rough = np.clip(0.09 + 0.12 * (1.0 - n2) + 0.04 * (1.0 - brush), 0.06, 0.28)
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS), "Non-Color")

    if shared_normal_img is not None:
        n_img = shared_normal_img
    else:
        h_arr = np.clip(0.55 + 0.26 * n1 + 0.14 * n2, 0.0, 1.0)
        n_img = _load_normal_image(f"n_{name}", Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L"), strength=0.95)
    return c_img, r_img, n_img


def _get_shared_auto_detail_maps(kind, base_color, roughness):
    """
    Auto-generate rich foundry PBR detail maps for custom room materials created via _make_bsdf_mat()
    that didn't explicitly supply textures — guaranteeing ZERO flat untextured models across all 599 pieces!
    """
    seed = abs(hash((kind, round(base_color[0], 2), round(base_color[1], 2), round(base_color[2], 2)))) % 10000 + 2000
    tag = f"auto_{kind}_{seed}"

    if kind == "metal":
        r, g, b = base_color[0], base_color[1], base_color[2]
        pat = (r * 0.38, g * 0.34, b * 0.30)
        burn = (min(1.0, r * 1.24 + 0.04), min(1.0, g * 1.22 + 0.03), min(1.0, b * 1.18 + 0.02))
        r_lo = max(0.09, roughness - 0.12)
        r_hi = min(0.68, roughness + 0.18)
        n_shared = bpy.data.images.get("n_foundry_silver") or bpy.data.images.get("n_foundry_bronze")
        return _gen_foundry_metal_pbr(
            tag, (r, g, b), pat, burn,
            rough_lo=r_lo, rough_hi=r_hi, patina_amount=0.40,
            seed=seed, size=256, normal_size=256, n_strength=1.55,
            shared_normal_img=n_shared,
        )
    elif kind == "enamel":
        n_shared = bpy.data.images.get("n_enamel_shared")
        return _gen_enamel_pbr(tag, base_color, seed=seed, size=256, shared_normal_img=n_shared)
    else:
        # Matte stone / ceramic / wax / dark pigment
        r, g, b = base_color[0], base_color[1], base_color[2]
        pat = (r * 0.62, g * 0.60, b * 0.58)
        burn = (min(1.0, r * 1.18 + 0.02), min(1.0, g * 1.18 + 0.02), min(1.0, b * 1.18 + 0.02))
        r_lo = max(0.12, roughness - 0.10)
        r_hi = min(0.92, roughness + 0.16)
        n_shared = bpy.data.images.get("n_foundry_bronze")
        return _gen_foundry_metal_pbr(
            tag, (r, g, b), pat, burn,
            rough_lo=r_lo, rough_hi=r_hi, patina_amount=0.34,
            seed=seed, size=256, normal_size=256, n_strength=1.25,
            shared_normal_img=n_shared,
        )


def _make_bsdf_mat(name, base_color=(0.8, 0.8, 0.8, 1.0), metallic=0.0, roughness=0.4,
                   coat=0.0, coat_roughness=0.1,
                   color_img=None, rough_img=None, normal_img=None, normal_strength=0.42,
                   uv_scale=1.0, auto_detail=True):
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    # Auto-enrich any untextured custom room material (except deep dark cavities, wicks & glass)
    skip_auto = any(k in name.lower() for k in ("cavity", "wick", "glass", "crystal", "hit", "shadow"))
    if auto_detail and not skip_auto and color_img is None and rough_img is None and normal_img is None:
        if metallic >= 0.45:
            color_img, rough_img, normal_img = _get_shared_auto_detail_maps("metal", base_color, roughness)
            normal_strength = max(normal_strength, 0.46)
            uv_scale = max(uv_scale, 4.0) if uv_scale == 1.0 else uv_scale
        elif coat >= 0.25:
            color_img, rough_img, normal_img = _get_shared_auto_detail_maps("enamel", base_color, roughness)
            normal_strength = max(normal_strength, 0.26)
            uv_scale = max(uv_scale, 3.0) if uv_scale == 1.0 else uv_scale
        else:
            color_img, rough_img, normal_img = _get_shared_auto_detail_maps("matte", base_color, roughness)
            normal_strength = max(normal_strength, 0.34)
            uv_scale = max(uv_scale, 3.5) if uv_scale == 1.0 else uv_scale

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
    bsdf.inputs["Base Color"].default_value = (0.88, 0.94, 0.98, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["Alpha"].default_value = 0.34
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.85
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = 1.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.7
        bsdf.inputs["Coat Roughness"].default_value = 0.03
    return mat


def make_chased_stone_metal_material(
    name="FM_ChasedJerusalemSilver",
    base_rgb=(0.76, 0.75, 0.72),
    mortar_rgb=(0.14, 0.13, 0.12),
    burnish_rgb=(0.94, 0.93, 0.90),
    metallic=0.92,
    rough_lo=0.18,
    rough_hi=0.56,
    seed=881,
    uv_scale=4.5,
):
    """
    Hand-chased Jerusalem ashlar masonry metal relief (for Old City walls, towers & facades):
    Chiseled individual stone courses, deeply oxidized dark mortar crevices, fine sand-cast
    pewter/bronze grain, and hand-rubbed bright arrises!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    size = 384
    n_broad = _fbm_noise(size, seed=seed, octaves=4)
    rng = np.random.default_rng(seed + 19)
    fine = rng.normal(0.5, 0.14, (size, size)).astype(np.float32)

    rows, cols = 10, 5
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    row = np.floor(y_idx * rows).astype(np.int32)
    rv = (y_idx * rows) % 1.0
    shifted_u = (x_idx * cols + (row % 2) * 0.5) % cols
    col = np.floor(shifted_u).astype(np.int32)
    ru = shifted_u % 1.0

    # Per-stone deterministic tone & relief offset
    stone_hash = ((col * 73 + row * 151 + seed) % 97).astype(np.float32) / 97.0

    edge_x = np.minimum(ru, 1.0 - ru) * 2.0
    edge_y = np.minimum(rv, 1.0 - rv)
    edge = np.minimum(edge_x, edge_y)
    mortar = np.clip((edge - 0.05) / 0.07, 0.0, 1.0)
    arris = np.clip((edge - 0.08) / 0.07, 0.0, 1.0) * (1.0 - np.clip((edge - 0.16) / 0.14, 0.0, 1.0))

    base = np.array(base_rgb, dtype=np.float32)
    mort = np.array(mortar_rgb, dtype=np.float32)
    burn = np.array(burnish_rgb, dtype=np.float32)

    rgb = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        stone_col = base[c] * (0.82 + 0.30 * stone_hash) * (0.90 + 0.20 * n_broad + 0.06 * (fine - 0.5))
        stone_col = stone_col * (1.0 - arris * 0.42) + burn[c] * (arris * 0.42)
        rgb[:, :, c] = mort[c] * (1.0 - mortar) + stone_col * mortar

    srgb = np.power(np.clip(rgb, 0.0, 1.0), 1.0 / 2.2)
    c_img = _load_packed_image(f"c_{name}", Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8), "RGB"), "sRGB")

    rough = rough_hi * (1.0 - mortar) + (rough_lo + (rough_hi - rough_lo) * (0.28 + 0.44 * (1.0 - n_broad) - 0.22 * arris)) * mortar
    r_img = _load_packed_image(f"r_{name}", Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS), "Non-Color")

    height = np.clip(0.12 + mortar * (0.64 + 0.18 * stone_hash + 0.12 * n_broad + 0.06 * (fine - 0.5)), 0.0, 1.0)
    h_pil = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8), "L").resize((256, 256), Image.LANCZOS)
    n_img = _load_normal_image(f"n_{name}", h_pil, strength=2.2)

    return _make_bsdf_mat(
        name, (base_rgb[0], base_rgb[1], base_rgb[2], 1.0),
        metallic=metallic, roughness=0.35,
        color_img=c_img, rough_img=r_img, normal_img=n_img,
        normal_strength=0.72, uv_scale=uv_scale, auto_detail=False
    )


def get_material_palette():
    """Return dictionary of foundry-grade multi-map PBR metal, stone, wood, lapis & enamel materials."""
    # Core foundry metal suites (384px color + 384px roughness + shared 256px crisp tangent normals)
    c_silver, r_silver, n_silver = _gen_foundry_metal_pbr(
        "foundry_silver", (0.81, 0.80, 0.78), (0.26, 0.25, 0.24), (0.96, 0.96, 0.94),
        rough_lo=0.14, rough_hi=0.40, patina_amount=0.42, seed=101, n_strength=1.65
    )
    c_silver_satin, r_silver_satin, _ = _gen_foundry_metal_pbr(
        "foundry_silver_satin", (0.68, 0.67, 0.64), (0.18, 0.17, 0.16), (0.88, 0.87, 0.84),
        rough_lo=0.22, rough_hi=0.52, patina_amount=0.54, seed=104, shared_normal_img=n_silver
    )
    c_silver_dark, r_silver_dark, _ = _gen_foundry_metal_pbr(
        "foundry_silver_dark", (0.26, 0.25, 0.24), (0.06, 0.06, 0.06), (0.50, 0.48, 0.46),
        rough_lo=0.28, rough_hi=0.60, patina_amount=0.62, seed=107, shared_normal_img=n_silver
    )

    c_gold, r_gold, n_gold = _gen_foundry_metal_pbr(
        "foundry_gold", (0.90, 0.66, 0.20), (0.40, 0.24, 0.05), (1.00, 0.84, 0.38),
        rough_lo=0.12, rough_hi=0.35, patina_amount=0.36, seed=111, n_strength=1.50
    )
    c_gold_pol, r_gold_pol, _ = _gen_foundry_metal_pbr(
        "foundry_gold_pol", (0.95, 0.72, 0.24), (0.58, 0.38, 0.09), (1.00, 0.88, 0.44),
        rough_lo=0.08, rough_hi=0.22, patina_amount=0.22, seed=113, shared_normal_img=n_gold
    )
    c_gold_ant, r_gold_ant, _ = _gen_foundry_metal_pbr(
        "foundry_gold_ant", (0.74, 0.50, 0.15), (0.24, 0.13, 0.03), (0.95, 0.74, 0.28),
        rough_lo=0.18, rough_hi=0.48, patina_amount=0.56, seed=117, shared_normal_img=n_gold
    )

    c_bronze, r_bronze, n_bronze = _gen_foundry_metal_pbr(
        "foundry_bronze", (0.20, 0.115, 0.068), (0.042, 0.022, 0.014), (0.56, 0.42, 0.28),
        rough_lo=0.16, rough_hi=0.48, patina_amount=0.46, seed=121, n_strength=1.80
    )
    c_bronze_hi, r_bronze_hi, _ = _gen_foundry_metal_pbr(
        "foundry_bronze_hi", (0.48, 0.34, 0.21), (0.14, 0.08, 0.045), (0.78, 0.64, 0.46),
        rough_lo=0.13, rough_hi=0.35, patina_amount=0.36, seed=125, shared_normal_img=n_bronze
    )
    c_bronze_dark, r_bronze_dark, _ = _gen_foundry_metal_pbr(
        "foundry_bronze_dark", (0.068, 0.036, 0.020), (0.016, 0.008, 0.005), (0.20, 0.11, 0.05),
        rough_lo=0.30, rough_hi=0.66, patina_amount=0.68, seed=129, shared_normal_img=n_bronze
    )
    c_bronze_gold, r_bronze_gold, _ = _gen_foundry_metal_pbr(
        "foundry_bronze_gold", (0.31, 0.195, 0.075), (0.075, 0.042, 0.015), (0.68, 0.48, 0.19),
        rough_lo=0.16, rough_hi=0.44, patina_amount=0.52, seed=131, shared_normal_img=n_bronze
    )
    c_bronze_ghi, r_bronze_ghi, _ = _gen_foundry_metal_pbr(
        "foundry_bronze_ghi", (0.64, 0.45, 0.18), (0.24, 0.14, 0.04), (0.90, 0.70, 0.30),
        rough_lo=0.12, rough_hi=0.34, patina_amount=0.36, seed=135, shared_normal_img=n_gold
    )
    c_verdigris, r_verdigris, _ = _gen_foundry_metal_pbr(
        "foundry_verdigris", (0.14, 0.30, 0.26), (0.04, 0.10, 0.08), (0.34, 0.54, 0.44),
        rough_lo=0.26, rough_hi=0.62, patina_amount=0.60, seed=139, shared_normal_img=n_bronze
    )
    c_mahog, r_mahog, _ = _gen_foundry_metal_pbr(
        "foundry_mahogany", (0.24, 0.088, 0.036), (0.055, 0.018, 0.008), (0.52, 0.22, 0.09),
        rough_lo=0.16, rough_hi=0.42, patina_amount=0.48, seed=143, shared_normal_img=n_bronze
    )
    c_alum, r_alum, _ = _gen_foundry_metal_pbr(
        "foundry_aluminum", (0.72, 0.73, 0.74), (0.38, 0.39, 0.41), (0.88, 0.89, 0.90),
        rough_lo=0.22, rough_hi=0.46, patina_amount=0.30, seed=149, shared_normal_img=n_silver
    )

    # Crystalline multi-map granite & veined marble suites (linear-calibrated to match real Frank Meisler stone plinths!)
    c_blk_gr, r_blk_gr, n_blk_gr = _gen_granite_pbr(
        "black_granite", (0.0055, 0.0060, 0.0070), (0.042, 0.045, 0.050), (0.0018, 0.0019, 0.0022), (0.14, 0.145, 0.155), seed=201
    )
    c_gry_gr, r_gry_gr, n_gry_gr = _gen_granite_pbr(
        "grey_granite", (0.032, 0.034, 0.037), (0.125, 0.130, 0.136), (0.009, 0.010, 0.011), (0.28, 0.285, 0.295), seed=202
    )
    c_pink_m, r_pink_m, n_pink_m = _gen_veined_marble_pbr(
        "tex_pink_marble", (0.74, 0.43, 0.31), (0.85, 0.56, 0.42), (0.94, 0.89, 0.82), (0.36, 0.14, 0.09), seed=203
    )
    c_beige_m, r_beige_m, n_beige_m = _gen_veined_marble_pbr(
        "tex_beige_marble", (0.74, 0.58, 0.41), (0.84, 0.70, 0.53), (0.94, 0.88, 0.77), (0.48, 0.30, 0.17), seed=204
    )
    c_green_m, r_green_m, n_green_m = _gen_veined_marble_pbr(
        "tex_green_marble", (0.06, 0.17, 0.12), (0.10, 0.24, 0.17), (0.68, 0.76, 0.70), (0.02, 0.06, 0.04), seed=205
    )
    c_white_m, r_white_m, n_white_m = _gen_veined_marble_pbr(
        "tex_white_marble", (0.82, 0.83, 0.84), (0.89, 0.89, 0.90), (0.95, 0.95, 0.96), (0.56, 0.58, 0.60), seed=206
    )

    c_walnut, r_walnut, n_walnut = _gen_walnut_wood_pbr("tex_walnut_wood", seed=311)
    c_lapis, r_lapis, n_lapis = _gen_lapis_pbr("tex_lapis_lazuli", seed=409)

    # Shared vitreous kiln-enamel ripple normal + per-color rich enamel albedo & roughness
    c_en_red, r_en_red, n_enamel = _gen_enamel_pbr("enamel_shared", (0.62, 0.04, 0.04), seed=501)
    c_en_blue, r_en_blue, _ = _gen_enamel_pbr("enamel_blue", (0.03, 0.15, 0.56), seed=502, shared_normal_img=n_enamel)
    c_en_turq, r_en_turq, _ = _gen_enamel_pbr("enamel_turq", (0.03, 0.44, 0.50), seed=503, shared_normal_img=n_enamel)
    c_en_grn, r_en_grn, _ = _gen_enamel_pbr("enamel_grn", (0.045, 0.36, 0.11), seed=504, shared_normal_img=n_enamel)
    c_en_yel, r_en_yel, _ = _gen_enamel_pbr("enamel_yel", (0.90, 0.64, 0.04), seed=505, shared_normal_img=n_enamel)
    c_en_org, r_en_org, _ = _gen_enamel_pbr("enamel_org", (0.85, 0.26, 0.025), seed=506, shared_normal_img=n_enamel)
    c_en_pur, r_en_pur, _ = _gen_enamel_pbr("enamel_pur", (0.31, 0.045, 0.42), seed=507, shared_normal_img=n_enamel)
    c_en_wht, r_en_wht, _ = _gen_enamel_pbr("enamel_wht", (0.91, 0.90, 0.87), seed=508, shared_normal_img=n_enamel)

    return {
        # Hand-cast & chased sterling silver / pewter
        "silver": _make_bsdf_mat(
            "FM_Silver", (0.81, 0.80, 0.78, 1.0), metallic=0.94, roughness=0.26,
            color_img=c_silver, rough_img=r_silver, normal_img=n_silver, normal_strength=0.46, uv_scale=4.2, auto_detail=False
        ),
        "silver_satin": _make_bsdf_mat(
            "FM_SilverSatin", (0.68, 0.67, 0.64, 1.0), metallic=0.88, roughness=0.38,
            color_img=c_silver_satin, rough_img=r_silver_satin, normal_img=n_silver, normal_strength=0.58, uv_scale=5.0, auto_detail=False
        ),
        "silver_dark": _make_bsdf_mat(
            "FM_SilverDark", (0.26, 0.25, 0.24, 1.0), metallic=0.78, roughness=0.46,
            color_img=c_silver_dark, rough_img=r_silver_dark, normal_img=n_silver, normal_strength=0.55, uv_scale=4.8, auto_detail=False
        ),
        # Hand-chased 24K gold & antique stippled gold
        "gold": _make_bsdf_mat(
            "FM_Gold", (0.90, 0.66, 0.20, 1.0), metallic=0.96, roughness=0.22,
            color_img=c_gold, rough_img=r_gold, normal_img=n_gold, normal_strength=0.38, uv_scale=4.0, auto_detail=False
        ),
        "gold_polished": _make_bsdf_mat(
            "FM_GoldPolished", (0.95, 0.72, 0.24, 1.0), metallic=0.98, roughness=0.14,
            color_img=c_gold_pol, rough_img=r_gold_pol, normal_img=n_gold, normal_strength=0.24, uv_scale=3.8, auto_detail=False
        ),
        "gold_antique": _make_bsdf_mat(
            "FM_GoldAntique", (0.74, 0.50, 0.15, 1.0), metallic=0.92, roughness=0.33,
            color_img=c_gold_ant, rough_img=r_gold_ant, normal_img=n_gold, normal_strength=0.54, uv_scale=5.2, auto_detail=False
        ),
        # Deep espresso-patinated foundry bronze with rubbed highlights
        "bronze_rich": _make_bsdf_mat(
            "FM_BronzeRich", (0.19, 0.105, 0.055, 1.0), metallic=0.86, roughness=0.34,
            color_img=c_bronze, rough_img=r_bronze, normal_img=n_bronze, normal_strength=0.56, uv_scale=4.4, auto_detail=False
        ),
        "bronze_highlight": _make_bsdf_mat(
            "FM_BronzeHighlight", (0.42, 0.26, 0.12, 1.0), metallic=0.92, roughness=0.24,
            color_img=c_bronze_hi, rough_img=r_bronze_hi, normal_img=n_bronze, normal_strength=0.40, uv_scale=4.2, auto_detail=False
        ),
        "bronze_dark": _make_bsdf_mat(
            "FM_BronzeDark", (0.068, 0.036, 0.020, 1.0), metallic=0.68, roughness=0.54,
            color_img=c_bronze_dark, rough_img=r_bronze_dark, normal_img=n_bronze, normal_strength=0.58, uv_scale=4.6, auto_detail=False
        ),
        # Warm golden-bronze (K200-2 & antique brass figures)
        "bronze_gold": _make_bsdf_mat(
            "FM_BronzeGold", (0.31, 0.195, 0.075, 1.0), metallic=0.90, roughness=0.30,
            color_img=c_bronze_gold, rough_img=r_bronze_gold, normal_img=n_bronze, normal_strength=0.52, uv_scale=4.5, auto_detail=False
        ),
        "bronze_gold_hi": _make_bsdf_mat(
            "FM_BronzeGoldHi", (0.64, 0.45, 0.18, 1.0), metallic=0.94, roughness=0.22,
            color_img=c_bronze_ghi, rough_img=r_bronze_ghi, normal_img=n_gold, normal_strength=0.36, uv_scale=4.2, auto_detail=False
        ),
        "bronze_verdigris": _make_bsdf_mat(
            "FM_BronzeVerdigris", (0.14, 0.30, 0.26, 1.0), metallic=0.66, roughness=0.42,
            color_img=c_verdigris, rough_img=r_verdigris, normal_img=n_bronze, normal_strength=0.54, uv_scale=4.6, auto_detail=False
        ),
        "bronze_mahogany": _make_bsdf_mat(
            "FM_BronzeMahogany", (0.24, 0.088, 0.036, 1.0), metallic=0.82, roughness=0.26,
            coat=0.22, coat_roughness=0.10,
            color_img=c_mahog, rough_img=r_mahog, normal_img=n_bronze, normal_strength=0.40, uv_scale=4.2, auto_detail=False
        ),
        # Chased Jerusalem Old City ashlar stone-block relief metals
        "silver_chased_city": make_chased_stone_metal_material(
            "FM_ChasedCitySilver", (0.78, 0.77, 0.74), (0.12, 0.115, 0.11), (0.96, 0.95, 0.92),
            metallic=0.92, rough_lo=0.16, rough_hi=0.58, seed=881, uv_scale=4.8
        ),
        "gold_chased_city": make_chased_stone_metal_material(
            "FM_ChasedCityGold", (0.80, 0.56, 0.17), (0.16, 0.09, 0.02), (0.98, 0.79, 0.32),
            metallic=0.93, rough_lo=0.15, rough_hi=0.56, seed=884, uv_scale=4.8
        ),
        "bronze_chased_city": make_chased_stone_metal_material(
            "FM_ChasedCityBronze", (0.23, 0.138, 0.082), (0.032, 0.016, 0.010), (0.64, 0.48, 0.32),
            metallic=0.88, rough_lo=0.15, rough_hi=0.60, seed=882, uv_scale=4.8
        ),
        "bronze_gold_chased_city": make_chased_stone_metal_material(
            "FM_ChasedCityBronzeGold", (0.34, 0.220, 0.092), (0.048, 0.026, 0.012), (0.78, 0.56, 0.24),
            metallic=0.90, rough_lo=0.15, rough_hi=0.56, seed=883, uv_scale=4.8
        ),
        # Deep shadow recess patina inside arched windows & gates
        "cavity_dark": _make_bsdf_mat(
            "FM_CavityDark", (0.012, 0.010, 0.009, 1.0), metallic=0.10, roughness=0.88, auto_detail=False
        ),
        # Crystalline multi-map stone bases (color + roughness sparkle + crystal normal)
        "black_granite": _make_bsdf_mat(
            "FM_BlackGranite", (0.006, 0.0065, 0.0075, 1.0), metallic=0.04, roughness=0.22,
            coat=0.26, coat_roughness=0.08,
            color_img=c_blk_gr, rough_img=r_blk_gr, normal_img=n_blk_gr, normal_strength=0.34, uv_scale=3.8, auto_detail=False
        ),
        "grey_granite": _make_bsdf_mat(
            "FM_GreyGranite", (0.036, 0.038, 0.040, 1.0), metallic=0.03, roughness=0.22,
            coat=0.24, coat_roughness=0.08,
            color_img=c_gry_gr, rough_img=r_gry_gr, normal_img=n_gry_gr, normal_strength=0.36, uv_scale=4.2, auto_detail=False
        ),
        "pink_marble": _make_bsdf_mat(
            "FM_PinkMarble", (0.76, 0.50, 0.38, 1.0), metallic=0.02, roughness=0.18,
            coat=0.28, coat_roughness=0.06,
            color_img=c_pink_m, rough_img=r_pink_m, normal_img=n_pink_m, normal_strength=0.28, uv_scale=1.6, auto_detail=False
        ),
        "beige_marble": _make_bsdf_mat(
            "FM_BeigeMarble", (0.78, 0.64, 0.48, 1.0), metallic=0.02, roughness=0.20,
            coat=0.24, coat_roughness=0.08,
            color_img=c_beige_m, rough_img=r_beige_m, normal_img=n_beige_m, normal_strength=0.28, uv_scale=1.8, auto_detail=False
        ),
        "green_marble": _make_bsdf_mat(
            "FM_GreenMarble", (0.08, 0.20, 0.14, 1.0), metallic=0.02, roughness=0.18,
            coat=0.28, coat_roughness=0.06,
            color_img=c_green_m, rough_img=r_green_m, normal_img=n_green_m, normal_strength=0.28, uv_scale=1.8, auto_detail=False
        ),
        "white_marble": _make_bsdf_mat(
            "FM_WhiteMarble", (0.86, 0.87, 0.88, 1.0), metallic=0.02, roughness=0.22,
            coat=0.22, coat_roughness=0.08,
            color_img=c_white_m, rough_img=r_white_m, normal_img=n_white_m, normal_strength=0.26, uv_scale=1.7, auto_detail=False
        ),
        "obsidian_back": _make_bsdf_mat(
            "FM_ObsidianBack", (0.020, 0.022, 0.026, 1.0), metallic=0.04, roughness=0.20,
            coat=0.22, coat_roughness=0.08,
            color_img=c_blk_gr, rough_img=r_blk_gr, normal_img=n_blk_gr, normal_strength=0.26, uv_scale=2.2, auto_detail=False
        ),
        # Deep midnight cobalt Lapis Lazuli cabochon with golden pyrite flecks
        "lapis": _make_bsdf_mat(
            "FM_Lapis", (0.015, 0.042, 0.28, 1.0), metallic=0.06, roughness=0.12,
            coat=0.34, coat_roughness=0.05,
            color_img=c_lapis, rough_img=r_lapis, normal_img=n_lapis, normal_strength=0.24, uv_scale=2.4, auto_detail=False
        ),
        # Brushed aluminum for WA-003 rear frame
        "aluminum": _make_bsdf_mat(
            "FM_Aluminum", (0.72, 0.73, 0.74, 1.0), metallic=0.90, roughness=0.34,
            color_img=c_alum, rough_img=r_alum, normal_img=n_silver, normal_strength=0.36, uv_scale=3.8, auto_detail=False
        ),
        # Creamy ivory Shabbat/Hanukkah wax candle & dark wick
        "white_wax": _make_bsdf_mat(
            "FM_WhiteWax", (0.92, 0.89, 0.82, 1.0), metallic=0.0, roughness=0.44, auto_detail=True
        ),
        "wick": _make_bsdf_mat(
            "FM_Wick", (0.04, 0.035, 0.03, 1.0), metallic=0.0, roughness=0.90, auto_detail=False
        ),
        "crystal_glass": _make_glass_mat("FM_CrystalGlass"),
        # Cathedral-grain walnut wood & kiln-fired cloisonné enamels
        "walnut_wood": _make_bsdf_mat(
            "FM_WalnutWood", (0.16, 0.078, 0.036, 1.0), metallic=0.02, roughness=0.28,
            coat=0.32, coat_roughness=0.10,
            color_img=c_walnut, rough_img=r_walnut, normal_img=n_walnut, normal_strength=0.44, uv_scale=2.4, auto_detail=False
        ),
        "enamel_red": _make_bsdf_mat("FM_EnamelRed", (0.62, 0.04, 0.04, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_red, rough_img=r_en_red, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_blue": _make_bsdf_mat("FM_EnamelBlue", (0.03, 0.15, 0.56, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_blue, rough_img=r_en_blue, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_turquoise": _make_bsdf_mat("FM_EnamelTurq", (0.03, 0.44, 0.50, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_turq, rough_img=r_en_turq, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_green": _make_bsdf_mat("FM_EnamelGreen", (0.045, 0.36, 0.11, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_grn, rough_img=r_en_grn, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_yellow": _make_bsdf_mat("FM_EnamelYellow", (0.90, 0.64, 0.04, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_yel, rough_img=r_en_yel, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_orange": _make_bsdf_mat("FM_EnamelOrange", (0.85, 0.26, 0.025, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_org, rough_img=r_en_org, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_purple": _make_bsdf_mat("FM_EnamelPurple", (0.31, 0.045, 0.42, 1.0), metallic=0.08, roughness=0.14, coat=0.55, coat_roughness=0.05, color_img=c_en_pur, rough_img=r_en_pur, normal_img=n_enamel, normal_strength=0.26, uv_scale=3.0, auto_detail=False),
        "enamel_white": _make_bsdf_mat("FM_EnamelWhite", (0.91, 0.90, 0.87, 1.0), metallic=0.04, roughness=0.16, coat=0.45, coat_roughness=0.05, color_img=c_en_wht, rough_img=r_en_wht, normal_img=n_enamel, normal_strength=0.24, uv_scale=3.0, auto_detail=False),
    }


def _overlay_metal_grain_on_pil(pil_rgb, strength=0.11, seed=777):
    """Subtly overlay brushed foundry grain onto an engraved plaque/ribbon/banner PIL image."""
    w, h = pil_rgb.size
    arr = np.asarray(pil_rgb, dtype=np.float32) / 255.0
    g_raw = _fbm_noise(256, seed=seed, octaves=4)
    g_im = Image.fromarray((g_raw * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    g = np.asarray(g_im, dtype=np.float32) / 255.0
    mod = 1.0 + (g - 0.5) * (strength * 2.0)
    out = np.clip(arr * mod[:, :, None], 0.0, 1.0)
    return Image.fromarray((out * 255).astype(np.uint8), "RGB")


def make_signature_plaque_material(name="FM_SigPlaque", text="Frank Meisler",
                                   bg_mode="dark", gold_border=False):
    """Generate crisp engraved gold calligraphic 'Frank Meisler' or 'JERUSALEM' nameplate material with normal & roughness."""
    w, h = 512, 160
    if bg_mode == "gold_plaque":
        img = Image.new("RGB", (w, h), (196, 154, 68))
        d = ImageDraw.Draw(img)
        d.rectangle([6, 6, w - 7, h - 7], outline=(98, 72, 26), width=8)
        d.rectangle([18, 18, w - 19, h - 19], outline=(235, 198, 108), width=4)
        fs = 56 if len(text) <= 10 else 44
        f = ImageFont.truetype(FONT_SERIF_BOLD, fs)
        bbox = d.textbbox((0, 0), text, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        while tw > w - 54 and fs > 20:
            fs -= 2
            f = ImageFont.truetype(FONT_SERIF_BOLD, fs)
            bbox = d.textbbox((0, 0), text, font=f)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((w - tw) / 2 + 2, (h - th) / 2 - 4 + 2), text, fill=(75, 52, 16), font=f)
        d.text(((w - tw) / 2, (h - th) / 2 - 4), text, fill=(238, 206, 122), font=f)
        img = _overlay_metal_grain_on_pil(img, 0.14, seed=901)
        gray = img.convert("L")
        rough = Image.eval(gray, lambda v: int(135 - v * 0.34))
        c_img = _load_packed_image(f"tex_{name}", img, "sRGB")
        r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color")
        n_img = _load_normal_image(f"tex_{name}_nrm", gray, strength=1.5)
        return _make_bsdf_mat(name, metallic=0.94, roughness=0.26, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.45, auto_detail=False)
    else:
        if gold_border:
            img = Image.new("RGB", (w, h), (18, 19, 22))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([8, 8, w - 9, h - 9], radius=18, fill=(186, 146, 66), outline=(240, 206, 120), width=5)
            d.rounded_rectangle([18, 18, w - 19, h - 19], radius=12, outline=(95, 70, 24), width=3)
            f1 = ImageFont.truetype(FONT_SERIF_BOLD, 42)
            f2 = ImageFont.truetype(FONT_SERIF_ITALIC, 30)
            b1 = d.textbbox((0, 0), '"JERUSALEM"', font=f1)
            b2 = d.textbbox((0, 0), "Frank Meisler © Israel", font=f2)
            d.text(((w - (b1[2] - b1[0])) / 2, 26), '"JERUSALEM"', fill=(72, 50, 14), font=f1)
            d.text(((w - (b2[2] - b2[0])) / 2, 86), "Frank Meisler © Israel", fill=(72, 50, 14), font=f2)
            img = _overlay_metal_grain_on_pil(img, 0.14, seed=902)
            gray = img.convert("L")
            rough = Image.eval(gray, lambda v: int(135 - v * 0.34))
            c_img = _load_packed_image(f"tex_{name}", img, "sRGB")
            r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color")
            n_img = _load_normal_image(f"tex_{name}_nrm", gray, strength=1.45)
            return _make_bsdf_mat(name, metallic=0.95, roughness=0.25, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.42, auto_detail=False)
        else:
            # Speckled jet-black granite plaque seamlessly matching black_granite with raised gleaming gold script
            sw, sh = 384, 120
            rng = np.random.default_rng(903)
            bg_arr = np.full((sh, sw, 3), 14, dtype=np.float32)
            sp = rng.random((sh, sw))
            bg_arr[sp > 0.84] = 48
            bg_arr[sp < 0.16] = 6
            img = Image.fromarray(bg_arr.astype(np.uint8), "RGB")
            d = ImageDraw.Draw(img)
            f = ImageFont.truetype(FONT_SERIF_ITALIC, 42)
            bbox = d.textbbox((0, 0), text, font=f)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            d.text(((sw - tw) / 2, (sh - th) / 2 - 5), text, fill=(238, 194, 78), font=f)
            gray = img.convert("L")
            c_img = _load_packed_image(f"tex_{name}", img, "sRGB", use_jpeg=True, quality=92)
            n_img = _load_normal_image(f"tex_{name}_nrm", gray, strength=1.3)
            return _make_bsdf_mat(name, metallic=0.18, roughness=0.18, color_img=c_img, normal_img=n_img, normal_strength=0.35, auto_detail=False)


def make_trophy_ribbon_material(name="FM_TrophyRibbon"):
    """Multilingual chased & engraved gold ribbon texture matching M03A/M03B photos."""
    w, h = 2048, 256
    img = Image.new("RGB", (w, h), (214, 178, 98))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 18], fill=(240, 208, 128))
    d.rectangle([0, 18, w, 24], fill=(104, 76, 30))
    d.rectangle([0, h - 18, w, h], fill=(240, 208, 128))
    d.rectangle([0, h - 24, w, h - 18], fill=(104, 76, 30))

    f_big_he = ImageFont.truetype(FONT_SANS_BOLD, 132)
    f_big_en = ImageFont.truetype(FONT_SERIF_BOLD, 114)
    f_sm = ImageFont.truetype(FONT_SANS_BOLD, 48)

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

    img = _overlay_metal_grain_on_pil(img, 0.14, seed=911)
    gray = img.convert("L")
    rough = Image.eval(gray, lambda v: int(162 - v * 0.48))
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True, quality=90)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color", use_jpeg=True, quality=84)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray.resize((1024, 128), Image.LANCZOS), strength=1.7)
    return _make_bsdf_mat(name, metallic=0.92, roughness=0.26, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.55, auto_detail=False)


def make_hebrew_banner_material(name, text, bg_rgb=(218, 174, 68), ink_rgb=(68, 44, 12), font_size=68, border=True, square=False):
    """Curved gold ribbon banner, square medallion, or flush granite plaque with crisp engraved Hebrew inscription."""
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
    img = _overlay_metal_grain_on_pil(img, 0.13 if border else 0.08, seed=915)
    gray = img.convert("L")
    rough = Image.eval(gray, lambda v: int(154 - v * 0.42))
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True, quality=90)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color", use_jpeg=True, quality=84)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray, strength=1.6)
    return _make_bsdf_mat(name, metallic=0.88 if border else 0.16, roughness=0.26 if border else 0.18,
                          color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.48 if border else 0.28, auto_detail=False)


def make_round_hebrew_medallion_material(name, lines):
    """Braided-gold circular Hebrew medallion texture with brushed grain & engraved normal."""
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
    img = _overlay_metal_grain_on_pil(img, 0.14, seed=919)
    gray = img.convert("L")
    rough = Image.eval(gray, lambda v: int(158 - v * 0.44))
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True, quality=90)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color", use_jpeg=True, quality=84)
    n_img = _load_normal_image(f"tex_{name}_nrm", gray.resize((384, 384), Image.LANCZOS), strength=1.7)
    return _make_bsdf_mat(name, metallic=0.90, roughness=0.28, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.52, auto_detail=False)


def make_inscribed_silver_back_material(name, lines, size=(512, 512)):
    """Satin hand-chased silver reverse face with crisp raised dark-outlined scripture lines."""
    w, h = size
    img = Image.new("RGB", (w, h), (196, 194, 190))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_SERIF_ITALIC, 22)
    y = int(h * 0.54)
    for line in lines:
        bb = d.textbbox((0, 0), line, font=f)
        tw = bb[2] - bb[0]
        d.text(((w - tw) / 2 + 1, y + 1), line, fill=(58, 56, 54), font=f)
        d.text(((w - tw) / 2, y), line, fill=(232, 230, 226), font=f)
        y += 30
    img = _overlay_metal_grain_on_pil(img, 0.14, seed=923)
    gray = img.convert("L")
    rough = Image.eval(gray, lambda v: int(152 - v * 0.36))
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB")
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color")
    n_img = _load_normal_image(f"tex_{name}_nrm", gray.resize((384, 384), Image.LANCZOS), strength=1.55)
    return _make_bsdf_mat(name, metallic=0.88, roughness=0.34, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.46, auto_detail=False)


def make_photo_print_metal_material(name, photo_path):
    """High-resolution metallic wall art print / photo-relief with brushed-metal specular roughness & crisp relief normal."""
    src = Image.open(photo_path).convert("RGB")
    gray = src.convert("L").resize((384, 384), Image.LANCZOS)
    g_arr = np.asarray(gray, dtype=np.float32) / 255.0
    brush = _aniso_brush_noise(384, seed=941, freq_x=6, freq_y=84)
    # Raised bright gold/silver details gleam (~0.16); recessed dark crevices stay satin (~0.62)
    r_arr = np.clip(0.16 + (1.0 - g_arr) * 0.44 + (brush - 0.5) * 0.12, 0.10, 0.72)
    rough = Image.fromarray(np.clip(r_arr * 255, 0, 255).astype(np.uint8), "L")
    h_arr = np.clip(g_arr * 0.85 + brush * 0.15, 0.0, 1.0)
    h_map = Image.fromarray(np.clip(h_arr * 255, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius=0.55))

    c_img = _load_packed_image(f"tex_{name}_col", src, "sRGB", use_jpeg=True, quality=90)
    r_img = _load_packed_image(f"tex_{name}_rgh", rough, "Non-Color", use_jpeg=True, quality=84)
    n_img = _load_normal_image(f"tex_{name}_nrm", h_map, strength=1.45)
    return _make_bsdf_mat(
        name, metallic=0.52, roughness=0.32, coat=0.18, coat_roughness=0.14,
        color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.42, auto_detail=False
    )


def make_klaf_scroll_material(name="FM_KlafScroll", mode="exposed"):
    """Realistic kosher Hebrew parchment scroll ('Klaf') with vellum fiber normal & roughness."""
    w, h = 512, 768
    n = _fbm_noise(256, seed=701 if mode == "exposed" else 702, octaves=4)
    n_im = Image.fromarray((n * 255).astype(np.uint8), mode="L").resize((w, h), Image.BICUBIC)
    n_arr = np.asarray(n_im, dtype=np.float32) / 255.0

    arr = np.zeros((h, w, 3), dtype=np.float32)
    if mode == "exposed":
        base = (0.93, 0.90, 0.83)
        for c in range(3):
            arr[:, :, c] = base[c] * (0.90 + 0.14 * n_arr)
    else:
        base = (0.76, 0.67, 0.52)
        for c in range(3):
            arr[:, :, c] = base[c] * (0.84 + 0.26 * n_arr)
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
        d.line([(int(w * 0.12), 0), (int(w * 0.12), h)], fill=(120, 102, 76), width=3)
        f = ImageFont.truetype(FONT_SANS_BOLD, 64)
        txt = "שדי"
        bb = d.textbbox((0, 0), txt, font=f)
        tw = bb[2] - bb[0]
        d.text(((w - tw) / 2, int(h * 0.24)), txt, fill=(32, 24, 18), font=f)

    c_img = _load_packed_image(f"tex_{name}", img, "sRGB", use_jpeg=True)
    r_pil = Image.fromarray(np.clip((0.68 + 0.22 * (1.0 - n_arr)) * 255, 0, 255).astype(np.uint8), "L").resize((256, 384), Image.LANCZOS)
    r_img = _load_packed_image(f"tex_{name}_rgh", r_pil, "Non-Color", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", n_im.resize((256, 384), Image.LANCZOS), strength=1.1)
    return _make_bsdf_mat(name, metallic=0.0, roughness=0.72, color_img=c_img, rough_img=r_img, normal_img=n_img, normal_strength=0.28, auto_detail=False)
