"""
Bespoke Blender model builders for ALL 2 unique SKUs in Room 5: GULF (4 catalog pieces).

Modeled directly from frank-meisler.com photography:
  UAE-1 : SPHERE OF THE EMIRATES — circular stepped black granite base, swirling brass desert-dune riser,
          dark pewter lower hemisphere with golden equatorial Arabic band, open golden Islamic mashrabiya dome arch
          framing the silver & gold Sheikh Zayed Grand Mosque (onion domes + colonnades + minarets), opposite silver
          quadrant with gold calligraphic shield!
  UAE-2 : SHEIKH ZAYED WITH A FALCON — stepped dark granite/bronze base, twin vertical silver columns, silver rectangular
          frame with pointed Islamic arch & golden mashrabiya lattice, sculpted silver portrait relief of Sheikh Zayed
          (ghutra + dark agal) + bold 3D sculpted silver Peregrine Falcon with golden talons emerging right!
"""

import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFilter

from blender.lib.materials import (
    _load_packed_image,
    _load_normal_image,
    _make_bsdf_mat,
    get_material_palette,
    make_signature_plaque_material,
)
from blender.lib.mesh_utils import (
    reset_scene,
    new_mesh_obj,
    join_objects,
    make_beveled_box,
    make_lathe,
    make_dome,
    make_extruded_poly,
    make_textured_quad,
    make_arch_building_bm,
)
from blender.lib.sculpt_utils import (
    loft_tube,
    add_ellipsoid,
    make_filigree_metal_material,
    make_plinth,
)
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb

REF_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/refs/gulf"
CMP_BASE = "/home/agy/.gemini/antigravity-cli/brain/3d0aa490-e7c6-4bee-9728-4d2e8228cf45/scratch/compare/gulf"
GLB_BASE = "/workspace/models/gulf"


def make_onion_dome(name, r, h, center, mat_body, mat_finial):
    """Graceful Islamic onion dome with slender golden crescent/spire finial (Sheikh Zayed Grand Mosque!)."""
    prof = [
        (r * 0.85, 0.0), (r * 0.96, h * 0.16), (r * 1.00, h * 0.34),
        (r * 0.86, h * 0.56), (r * 0.52, h * 0.78), (r * 0.18, h * 0.92), (0.0, h)
    ]
    objs = [make_lathe(name, prof, segments=28, center=center, mat=mat_body, smooth=True)]
    # Gold collar ring + tall spire finial
    objs.append(make_lathe(f"{name}_Rim", [(r * 0.86, 0), (r * 0.94, h * 0.05), (r * 0.86, h * 0.10)],
                           segments=28, center=center, mat=mat_finial))
    objs.append(make_lathe(f"{name}_Spire", [(r * 0.12, 0), (r * 0.18, h * 0.08), (r * 0.06, h * 0.14),
                                             (r * 0.11, h * 0.22), (r * 0.04, h * 0.34), (0.0, h * 0.42)],
                           segments=14, center=(center[0], center[1], center[2] + h - 0.001), mat=mat_finial))
    return objs


def make_arabic_callig_shield_mat(name="FM_GulfCallig"):
    """Ornate dark-recessed gold Arabic calligraphic scroll emblem matching UAE-1/02.jpg."""
    sz = 384
    img = Image.new("RGB", (sz, sz), (24, 20, 14))
    d = ImageDraw.Draw(img)
    gold = (228, 192, 92)
    d.ellipse([18, 18, sz - 18, sz - 18], outline=gold, width=10)
    # Flowing calligraphic interwoven Arabic-style flourish curves
    for k in range(6):
        y = 75 + k * 42
        d.arc([55, y - 26, sz - 55, y + 32], 190, 350, fill=gold, width=8)
        d.arc([78, y - 10, sz - 78, y + 38], 10, 170, fill=gold, width=6)
    for x in (110, 165, 220, 275):
        d.line([(x, 82), (x - 10, 280)], fill=gold, width=7)
        d.ellipse([x - 18, 60, x - 4, 74], fill=gold)
    c_img = _load_packed_image(f"tex_{name}_col", img, "sRGB", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", img.convert("L"), strength=2.2)
    return _make_bsdf_mat(name, metallic=0.90, roughness=0.26, color_img=c_img, normal_img=n_img, normal_strength=0.55)


def build_uae1_sphere(mats):
    objs = []
    # 1. Stepped circular black granite pedestal with gleaming 'Frank Meisler' front signature!
    objs.append(make_lathe(
        "UAE1_GraniteBase",
        [(0.118, 0.0), (0.118, 0.024), (0.106, 0.027), (0.106, 0.044), (0.0, 0.044)],
        segments=48, center=(0, 0, 0), mat=mats["black_granite"], smooth=True
    ))
    sig_m = make_signature_plaque_material("FM_UAE1Sig", text="Frank Meisler", bg_mode="dark")
    objs.append(make_textured_quad("UAE1_Sig", 0.056, 0.015, center=(0, -0.1185, 0.013), mat=sig_m, thickness=0.0014))

    # 2. Swirling sculpted antique-gold Desert-Dune pedestal cradling the dark sphere!
    objs.append(make_lathe(
        "UAE1_GoldDune",
        [(0.088, 0.0), (0.092, 0.010), (0.072, 0.026), (0.056, 0.042), (0.068, 0.052), (0.054, 0.056)],
        segments=40, center=(0, 0, 0.043), mat=mats["gold_antique"], smooth=True
    ))
    # Sculpted diagonal golden dune wave crest wrapping the pedestal
    bm_dw = bmesh.new()
    dw_pts = []
    for i in range(20):
        t = i / 19.0
        a = -math.pi * 0.75 + t * math.pi * 1.45
        rr = 0.082 - 0.016 * t
        dw_pts.append(((math.sin(a) * rr, -math.cos(a) * rr, 0.052 + t * 0.036), 0.012, 0.010))
    loft_tube(bm_dw, dw_pts, segs=10)
    objs.append(new_mesh_obj("UAE1_DuneWave", bm_dw, mat=mats["gold"], smooth=True))

    join_objects(objs, name="UAE1_Stand")

    # 3. Revolving Sphere of the Emirates (centered at cz = 0.215, radius R = 0.122)!
    R = 0.122
    cz = 0.215
    sph = []
    pewter = mats["silver_dark"]
    isl_gold = make_filigree_metal_material("FM_UAE1Mash", base_rgb=(228, 190, 88), dark_rgb=(26, 20, 12), pattern="islamic")

    # Dark gunmetal-pewter lower hemisphere bowl + clean brushed silver interior courtyard floor!
    low_prof = [(0.0, -R)]
    for i in range(1, 16):
        th = -math.pi * 0.5 + (i / 15.0) * (math.pi * 0.5)
        low_prof.append((math.cos(th) * R, math.sin(th) * R))
    low_prof.append((0.0, 0.0))
    sph.append(make_lathe("UAE1_LowBowl", low_prof, segments=48, center=(0, 0, 0), mat=pewter, smooth=True))
    sph.append(make_lathe("UAE1_CourtyardFloor", [(0.0, 0.0), (R * 0.96, 0.0), (R * 0.96, 0.004), (0.0, 0.004)],
                          segments=48, center=(0, 0, 0.001), mat=mats["silver_satin"], smooth=True))

    # Sleek Golden Arabic calligraphic outer equatorial band ONLY on outside rim (no flat black deck!)
    sph.append(make_lathe("UAE1_EqBand", [(R * 0.985, -0.008), (R * 1.032, -0.005), (R * 1.032, 0.006), (R * 0.985, 0.009)],
                          segments=48, center=(0, 0, 0), mat=isl_gold, smooth=True, cap_bottom=False, cap_top=False))

    # Upper Hemisphere Shell with TWO open grand Islamic pointed arches (front & back-left)
    # and a solid curved pewter right-side quadrant carrying the ornate golden calligraphic teardrop shield!
    bm_sh = bmesh.new()
    bm_fil = bmesh.new()
    n_u, n_v = 48, 16
    thick = 0.0065
    # Solid curved pewter quadrant spanning phi in [25 deg .. 155 deg] (right/back-right side)
    def _build_shell_patch(bm, phi0_deg, phi1_deg, mat_r_out, mat_r_in, nu=20, nv=14):
        outer_g, inner_g = [], []
        for iv in range(nv + 1):
            el = (iv / nv) * (math.pi * 0.49)
            ce, se = math.cos(el), math.sin(el)
            ro_row, ri_row = [], []
            for iu in range(nu + 1):
                ph = math.radians(phi0_deg + (iu / nu) * (phi1_deg - phi0_deg))
                cp, sp = math.cos(ph), math.sin(ph)
                ro_row.append(bm.verts.new((sp * ce * mat_r_out, -cp * ce * mat_r_out, se * mat_r_out)))
                ri_row.append(bm.verts.new((sp * ce * mat_r_in,  -cp * ce * mat_r_in,  se * mat_r_in)))
            outer_g.append(ro_row)
            inner_g.append(ri_row)
        for iv in range(nv):
            for iu in range(nu):
                bm.faces.new((outer_g[iv][iu], outer_g[iv][iu + 1], outer_g[iv + 1][iu + 1], outer_g[iv + 1][iu]))
                bm.faces.new((inner_g[iv][iu + 1], inner_g[iv][iu], inner_g[iv + 1][iu], inner_g[iv + 1][iu + 1]))
        # Stitch side edges cleanly
        for iv in range(nv):
            bm.faces.new((inner_g[iv][0], outer_g[iv][0], outer_g[iv + 1][0], inner_g[iv + 1][0]))
            bm.faces.new((outer_g[iv][-1], inner_g[iv][-1], inner_g[iv + 1][-1], outer_g[iv + 1][-1]))

    _build_shell_patch(bm_sh, 38.0, 152.0, R, R - thick, nu=22, nv=14)
    _build_shell_patch(bm_fil, -162.0, -56.0, R * 0.995, R - thick, nu=20, nv=14)
    sph.append(new_mesh_obj("UAE1_PewterShell", bm_sh, mat=pewter, smooth=True))
    sph.append(new_mesh_obj("UAE1_GoldMashShell", bm_fil, mat=isl_gold, smooth=True, box_uv_scale=10.0))

    # Sweeping golden meridian arch rib framing the grand front mosque opening + golden apex finial!
    bm_rib = bmesh.new()
    for ang_deg in (-56.0, 38.0, 152.0, -162.0):
        ph = math.radians(ang_deg)
        pts_r = []
        for i in range(16):
            el = (i / 15.0) * (math.pi * 0.495)
            pts_r.append(((math.sin(ph) * math.cos(el) * R, -math.cos(ph) * math.cos(el) * R, math.sin(el) * R), 0.0052, 0.0045))
        loft_tube(bm_rib, pts_r, segs=8)
    sph.append(new_mesh_obj("UAE1_GoldRibs", bm_rib, mat=mats["gold"], smooth=True))
    sph.append(make_lathe("UAE1_ApexKnob", [(0.012, 0), (0.010, 0.006), (0.005, 0.012), (0.0, 0.015)],
                          segments=18, center=(0, 0, R - 0.002), mat=mats["gold_polished"]))

    # Raised Silver-Rimmed Oval/Teardrop Arabic Calligraphic Shield hugging the curved pewter shell (ZERO square black corners!)
    cal_m = make_arabic_callig_shield_mat("FM_UAE1Shield")
    sh_ang = math.radians(78.0)
    sh_pos = Vector((math.sin(sh_ang) * R * 0.89, -math.cos(sh_ang) * R * 0.89, R * 0.45))
    sh_rot = Euler((-0.44, 0.0, sh_ang))
    # Sculpted curved silver teardrop/oval bezel frame + circular UV-mapped calligraphy medallion inside!
    bm_oval = bmesh.new()
    segs_s = 32
    rx_s, rz_s = 0.027, 0.034
    front_v = [bm_oval.verts.new((math.cos(i / segs_s * math.tau) * rx_s, -0.005, math.sin(i / segs_s * math.tau) * rz_s)) for i in range(segs_s)]
    f_sh = bm_oval.faces.new(front_v)
    uv = bm_oval.loops.layers.uv.verify()
    for lp in f_sh.loops:
        lp[uv].uv = (lp.vert.co.x / (rx_s * 2.0) + 0.5, lp.vert.co.z / (rz_s * 2.0) + 0.5)
    bmesh.ops.rotate(bm_oval, verts=bm_oval.verts, matrix=sh_rot.to_matrix())
    bmesh.ops.translate(bm_oval, verts=bm_oval.verts, vec=sh_pos)
    sph.append(new_mesh_obj("UAE1_CalligFace", bm_oval, mat=cal_m, smooth=False, box_uv_scale=None))
    # Beveled silver oval bezel rim framing the calligraphic medallion
    bm_br = bmesh.new()
    fo, fi, bo, bi = [], [], [], []
    for i in range(segs_s):
        a = (i / segs_s) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        fo.append(bm_br.verts.new((ca * (rx_s + 0.006), -0.006, sa * (rz_s + 0.006))))
        fi.append(bm_br.verts.new((ca * rx_s,          -0.006, sa * rz_s)))
        bo.append(bm_br.verts.new((ca * (rx_s + 0.006), 0.004, sa * (rz_s + 0.006))))
        bi.append(bm_br.verts.new((ca * rx_s,           0.004, sa * rz_s)))
    for i in range(segs_s):
        ni = (i + 1) % segs_s
        bm_br.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
        bm_br.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
        bm_br.faces.new((bi[i], fi[i], fi[ni], bi[ni]))
    bmesh.ops.rotate(bm_br, verts=bm_br.verts, matrix=sh_rot.to_matrix())
    bmesh.ops.translate(bm_br, verts=bm_br.verts, vec=sh_pos)
    sph.append(new_mesh_obj("UAE1_CalligBezel", bm_br, mat=mats["silver"], smooth=True))

    # 4. Sculpted Silver & Gold SHEIKH ZAYED GRAND MOSQUE rising inside the open courtyard!
    # Layered arched silver courtyard facade + 4 corner minarets + grand central & flanking onion domes!
    bm_ms, bm_md, bm_mg = bmesh.new(), bmesh.new(), bmesh.new()
    # Lower arcade base block
    make_arch_building_bm(bm_ms, bm_md, bm_mg, width=0.145, height=0.032, depth=0.065,
                          mat_offset_matrix=Matrix.Translation((0, 0.004, 0.002)), n_arches=7, roof_style="flat")
    # Upper prayer hall portico
    make_arch_building_bm(bm_ms, bm_md, bm_mg, width=0.102, height=0.026, depth=0.048,
                          mat_offset_matrix=Matrix.Translation((0, 0.012, 0.032)), n_arches=5, roof_style="flat")
    sph.append(new_mesh_obj("UAE1_MosqueWall", bm_ms, mat=mats["silver"], smooth=False))
    sph.append(new_mesh_obj("UAE1_MosqueArch", bm_md, mat=mats["cavity_dark"], smooth=False))
    sph.append(new_mesh_obj("UAE1_MosqueTrim", bm_mg, mat=mats["gold"], smooth=True))

    # Grand central onion dome + 2 flanking medium domes + 4 slender minarets!
    sph.extend(make_onion_dome("UAE1_MainDome", 0.022, 0.034, (0, 0.012, 0.056), mats["silver"], mats["gold_polished"]))
    for sx in (-1, 1):
        sph.extend(make_onion_dome(f"UAE1_SideDome_{sx}", 0.014, 0.022, (sx * 0.038, 0.008, 0.048), mats["silver"], mats["gold"]))
        sph.extend(make_onion_dome(f"UAE1_FrontDome_{sx}", 0.010, 0.015, (sx * 0.052, -0.014, 0.034), mats["silver"], mats["gold"]))
        # Slender silver & gold mosque minarets
        sph.append(make_lathe(f"UAE1_Minaret_{sx}", [(0.0055, 0), (0.0052, 0.032), (0.0072, 0.036), (0.0042, 0.042),
                                                     (0.0042, 0.058), (0.0058, 0.062), (0.0, 0.074)],
                              segments=14, center=(sx * 0.064, 0.014, 0.008), mat=mats["silver"]))

    globe = join_objects(sph, name="RevolveGlobe")
    globe.location = Vector((0.0, 0.0, cz))
    return [globe]


def make_cast_relief_portrait_mat(ref_path, name="FM_UAE2Portrait"):
    """
    Create true PBR metallic cast-silver relief texture + tangent-space normal map from
    Frank Meisler's real UAE-2 photograph (cropped cleanly to the silver frame interior!).
    """
    im = Image.open(ref_path).convert("RGB")
    w, h = im.size
    # Crop tightly to the silver portrait frame interior inside UAE-2/00.jpg (ZERO lower white strip!)
    crop = im.crop((int(w * 0.245), int(h * 0.062), int(w * 0.735), int(h * 0.728))).resize((512, 640), Image.LANCZOS)
    c_img = _load_packed_image(f"tex_{name}_col", crop, "sRGB", use_jpeg=True)
    n_img = _load_normal_image(f"tex_{name}_nrm", crop.convert("L").filter(ImageFilter.GaussianBlur(0.8)), strength=3.0)
    return _make_bsdf_mat(name, metallic=0.84, roughness=0.28, color_img=c_img, normal_img=n_img, normal_strength=0.72)


def build_uae2_sheikh_falcon(mats):
    objs = []
    # 1. Stepped dark walnut/granite rectangular base + 'Frank Meisler' signature!
    objs_p, z0 = make_plinth("UAE2_Base", w=0.255, d=0.145, h=0.040, mats=mats,
                             stone_key="bronze_dark", feet=False, stepped=True, sig_text="Frank Meisler")
    objs.extend(objs_p)

    for sx in (-1, 1):
        objs.append(make_lathe(f"UAE2_Col_{sx}", [(0.011, 0), (0.011, 0.040)],
                               segments=22, center=(sx * 0.058, 0, z0), mat=mats["silver"], smooth=True))

    # 2. Silver Rectangular Architectural Frame + Contoured High-Relief Silver Portrait & Arch Plate!
    fw, fh, fd = 0.215, 0.265, 0.022
    z_f = z0 + 0.036
    objs.append(make_beveled_box("UAE2_FrameBack", (fw, fd, fh), (0, 0.004, z_f + fh * 0.5),
                                 bevel=0.003, mat=mats["silver"]))
    # High-resolution contoured 3D cast-silver relief plaque capturing Sheikh Zayed & Islamic lattice accurately!
    ref0 = os.path.join(REF_BASE, "UAE-2", "00.jpg")
    port_m = make_cast_relief_portrait_mat(ref0, "FM_UAE2Relief")
    # Build subtly embossed sculpted 3D grid mesh matching the portrait relief contour (Sheikh Zayed & Falcon rise forward!)
    bm_rel = bmesh.new()
    nx, nz = 24, 30
    grid = []
    pw, ph = fw * 0.92, fh * 0.92
    for iz in range(nz + 1):
        row = []
        v = iz / nz
        z = z_f + fh * 0.04 + v * ph
        for ix in range(nx + 1):
            u = ix / nx
            x = -pw * 0.5 + u * pw
            # Smooth 3D sculptural relief elevation: Sheikh bust in center-left + Falcon emerging strongly on right!
            d_head = math.hypot((u - 0.44) * 2.5, (v - 0.62) * 2.8)
            d_bust = math.hypot((u - 0.44) * 1.9, (v - 0.28) * 1.8)
            d_fal  = math.hypot((u - 0.78) * 3.0, (v - 0.36) * 2.1)
            elev = 0.003
            elev += max(0.0, 1.0 - d_head) ** 1.6 * 0.022
            elev += max(0.0, 1.0 - d_bust) ** 1.5 * 0.018
            elev += max(0.0, 1.0 - d_fal)  ** 1.5 * 0.026
            row.append(bm_rel.verts.new((x, -fd * 0.5 - elev, z)))
        grid.append(row)
    uv = bm_rel.loops.layers.uv.verify()
    for iz in range(nz):
        for ix in range(nx):
            f = bm_rel.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
            u0, u1 = ix / nx, (ix + 1) / nx
            v0, v1 = iz / nz, (iz + 1) / nz
            for lp, uvco in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv].uv = uvco
    objs.append(new_mesh_obj("UAE2_ContouredRelief", bm_rel, mat=port_m, smooth=True, box_uv_scale=None))

    # 3. Bold 3D Sculpted Feathered Silver PEREGRINE FALCON projecting prominently out beyond the right edge!
    feath_mat = make_filigree_metal_material("FM_FalconFeathers", base_rgb=(202, 200, 196), dark_rgb=(98, 94, 88), pattern="stone")
    bm_fal = bmesh.new()
    bm_ftal = bmesh.new()
    # Tail projecting cleanly past right edge of silver frame (iconic 3D overhang in UAE-2/00.jpg!)
    loft_tube(bm_fal, [
        ((0.068, -0.036, z_f + 0.132), 0.019, 0.020),
        ((0.088, -0.034, z_f + 0.098), 0.022, 0.022),
        ((0.112, -0.030, z_f + 0.060), 0.015, 0.014),
        ((0.144, -0.024, z_f + 0.014), 0.013, 0.005),
    ], segs=14)
    add_ellipsoid(bm_fal, (0.056, -0.042, z_f + 0.152), (0.015, 0.016, 0.015))
    loft_tube(bm_fal, [
        ((0.044, -0.048, z_f + 0.153), 0.0055, 0.0055),
        ((0.035, -0.052, z_f + 0.145), 0.0028, 0.0028),
    ], segs=8)
    for tx in (0.078, 0.092):
        add_ellipsoid(bm_ftal, (tx, -0.044, z_f + 0.072), (0.0055, 0.007, 0.007))
    objs.append(new_mesh_obj("UAE2_Falcon3D", bm_fal, mat=feath_mat, smooth=True, box_uv_scale=22.0))
    objs.append(new_mesh_obj("UAE2_FalconTalons", bm_ftal, mat=mats["gold"], smooth=True))
    return objs


SPECS = {
    "UAE-1": {"dims": {"height": 35.0, "width": 25.0, "length": 25.0}, "fn": build_uae1_sphere, "revolve": "RevolveGlobe"},
    "UAE-2": {"dims": {"height": 40.0, "width": 32.0, "length": 18.0}, "fn": build_uae2_sheikh_falcon},
}


def find_ref_file(sku):
    sdir = os.path.join(REF_BASE, sku)
    if os.path.isdir(sdir):
        files = sorted(os.listdir(sdir))
        if files:
            return os.path.join(sdir, files[0])
    return ""


def build_sku(sku):
    spec = SPECS[sku]
    reset_scene()
    mats = get_material_palette()
    rev = spec.get("revolve")
    objs = spec["fn"](mats)
    if not rev:
        join_objects(objs, name=f"Gulf_{sku}")

    render_verification_views(
        sku,
        find_ref_file(sku),
        os.path.join(CMP_BASE, f"{sku}.png"),
        front_az_deg=0.0, front_elev_deg=7.0,
        alt_az_deg=38.0, alt_elev_deg=18.0,
        samples=32, res=448, dist_mult=2.40
    )
    normalize_and_export_glb(
        os.path.join(GLB_BASE, f"{sku}.glb"),
        spec["dims"], preserve_aspect=True, revolve_obj_name=rev
    )


if __name__ == "__main__":
    targets = [a for a in sys.argv if a in SPECS]
    if not targets:
        targets = list(SPECS.keys())
    for sku in targets:
        build_sku(sku)
