"""
Reusable bmesh modeling primitives and sculptural architectural motifs in Blender 5.2.
Coordinate convention (Blender native -> glTF Y-up):
  +X = Right
  -Y = Front (faces the viewer / camera / gallery aisle -> becomes +Z in Three.js)
  +Z = Up    (vertical height -> becomes +Y in Three.js)
All dimensions in METERS (1.0 = 1m).
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from blender.lib.materials import make_signature_plaque_material


def reset_scene():
    """Start from a completely clean empty Blender scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_smooth_shading(mesh_obj, smooth=True):
    """Apply smooth or flat shading cleanly in Blender 5.2."""
    mesh = mesh_obj.data
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    else:
        mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()


def add_box_uvs(bm, scale=6.0):
    """Tri-planar box UV projection on all bmesh faces for clean stone/metal textures."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def new_mesh_obj(name, bm, mat=None, smooth=True, box_uv_scale=6.0):
    """Convert bmesh to Blender Object, assign material and UVs, link to active scene."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if box_uv_scale is not None and len(bm.loops.layers.uv) == 0:
        add_box_uvs(bm, scale=box_uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        if isinstance(mat, list):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    set_smooth_shading(obj, smooth=smooth)
    return obj


def join_objects(objs, name="JoinedMesh", parent=None):
    """Safely join multiple mesh objects preserving all materials and UVs."""
    valid = [o for o in objs if o is not None and o.type == "MESH" and len(o.data.vertices) > 0]
    if not valid:
        empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(empty)
        if parent:
            empty.parent = parent
        return empty
    if len(valid) == 1:
        obj = valid[0]
        obj.name = name
        if parent:
            obj.parent = parent
        return obj

    bpy.ops.object.select_all(action="DESELECT")
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    if parent:
        joined.parent = parent
    return joined


def make_beveled_box(name, size_xyz, center=(0, 0, 0), bevel=0.0012, segments=2,
                     mat=None, rot_euler=(0, 0, 0), smooth=False, uv_scale=8.0):
    """Create a crisp beveled box (ideal for granite blocks, architectural walls, plinths)."""
    sx, sy, sz = size_xyz
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0:
        b = min(bevel, sx * 0.22, sy * 0.22, sz * 0.22)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segments,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=smooth, box_uv_scale=uv_scale)


def make_hex_prism(name, radius, height, z_bottom=0.0, bevel=0.0012,
                   rot_z=0.0, mat=None, smooth=False, uv_scale=6.0):
    """
    Create a flat-front hexagonal polished granite prism (exact Frank Meisler sphere base).
    With rot_z=math.pi/6, a flat facet faces directly toward -Y (front) for the gold signature!
    """
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=6,
        radius1=radius, radius2=radius, depth=height
    )
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(rot_z, 3, "Z"))
    if bevel > 0:
        b = min(bevel, radius * 0.12, height * 0.25)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=2,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0, 0, z_bottom + height * 0.5)))
    return new_mesh_obj(name, bm, mat=mat, smooth=smooth, box_uv_scale=uv_scale)


def make_lathe(name, profile_rz, segments=32, center=(0, 0, 0), mat=None,
               smooth=True, cap_bottom=True, cap_top=True, rot_euler=(0, 0, 0)):
    """
    Revolve a 2D (radius, z) profile around the Z axis.
    Ideal for turned brass swivel collars, bun feet, domes, finials, cups, candlesticks.
    """
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        if r <= 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                ang = (i / segments) * math.tau
                ring.append(bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, z)))
            rings.append(ring)

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        if len(r0) == 1 and len(r1) > 1:
            for i in range(segments):
                bm.faces.new((r0[0], r1[(i + 1) % segments], r1[i]))
        elif len(r0) > 1 and len(r1) == 1:
            for i in range(segments):
                bm.faces.new((r0[i], r0[(i + 1) % segments], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for i in range(segments):
                ni = (i + 1) % segments
                bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_bottom and len(rings[0]) > 2:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 2:
        bm.faces.new(rings[-1])

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=smooth)


def make_dome(name, radius, height_scale=0.85, segments=20, rings=8,
              center=(0, 0, 0), mat=None, finial=False):
    """Smooth architectural golden or silver dome with optional subtle neck ring & finial."""
    profile = [(radius * 1.04, 0.0), (radius * 1.04, radius * 0.12), (radius, radius * 0.15)]
    for i in range(1, rings):
        t = i / rings
        ang = t * (math.pi * 0.5)
        r = radius * math.cos(ang)
        z = radius * 0.15 + radius * height_scale * math.sin(ang)
        profile.append((r, z))
    top_z = radius * 0.15 + radius * height_scale
    if finial:
        profile.extend([
            (radius * 0.14, top_z),
            (radius * 0.18, top_z + radius * 0.16),
            (radius * 0.08, top_z + radius * 0.30),
            (0.0, top_z + radius * 0.36),
        ])
    else:
        profile.append((0.0, top_z))
    return make_lathe(name, profile, segments=segments, center=center, mat=mat, smooth=True)


def make_extruded_poly(name, pts_2d, depth, plane="XZ", offset_axis=0.0,
                       bevel=0.0, mat=None, smooth=False, uv_scale=8.0):
    """
    Extrude a 2D closed polygon cleanly (safe for concave polygons — triangulates caps
    so zero inverted faces or miter spikes ever occur).
    plane='XZ': pts are (x, z), extruded from y = offset_axis - depth/2 to +depth/2.
    plane='XY': pts are (x, y), extruded from z = offset_axis to offset_axis + depth.
    """
    bm = bmesh.new()
    if plane == "XZ":
        y0 = offset_axis - depth * 0.5
        verts = [bm.verts.new((px, y0, pz)) for (px, pz) in pts_2d]
        face = bm.faces.new(verts)
        bmesh.ops.recalc_face_normals(bm, faces=[face])
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        ext_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=ext_verts, vec=Vector((0, depth, 0)))
    else:
        z0 = offset_axis
        verts = [bm.verts.new((px, py, z0)) for (px, py) in pts_2d]
        face = bm.faces.new(verts)
        bmesh.ops.recalc_face_normals(bm, faces=[face])
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        ext_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=ext_verts, vec=Vector((0, 0, depth)))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        # Only bevel the front & back perimeter edges (never acute side corners that spike!)
        cap_edges = []
        for e in bm.edges:
            if len(e.link_faces) == 2:
                ang = e.calc_face_angle(0.0)
                if 1.1 < ang < 2.05:  # ~90 deg perimeter edges only
                    cap_edges.append(e)
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=min(bevel, depth * 0.28), segments=2,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
    # Triangulate n-gon caps cleanly so concave outlines never render black artifacts
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_mesh_obj(name, bm, mat=mat, smooth=smooth, box_uv_scale=uv_scale)


def make_textured_quad(name, width, height, center=(0, 0, 0), rot_euler=(0, 0, 0),
                       mat=None, thickness=0.0012):
    """Create a thin 3D plaque facing -Y with exact [0..1] UVs on its front (-Y) face."""
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    ht = thickness * 0.5
    # Front face at y = -ht (normal points -Y)
    v0 = bm.verts.new((-hw, -ht, -hh))
    v1 = bm.verts.new((hw, -ht, -hh))
    v2 = bm.verts.new((hw, -ht, hh))
    v3 = bm.verts.new((-hw, -ht, hh))
    # Back face at y = +ht
    v4 = bm.verts.new((-hw, ht, -hh))
    v5 = bm.verts.new((hw, ht, -hh))
    v6 = bm.verts.new((hw, ht, hh))
    v7 = bm.verts.new((-hw, ht, hh))

    f_front = bm.faces.new((v0, v1, v2, v3))
    bm.faces.new((v5, v4, v7, v6))
    bm.faces.new((v4, v0, v3, v7))
    bm.faces.new((v1, v5, v6, v2))
    bm.faces.new((v3, v2, v6, v7))
    bm.faces.new((v4, v5, v1, v0))

    uv = bm.loops.layers.uv.verify()
    front_uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv_co in zip(f_front.loops, front_uvs):
        loop[uv].uv = uv_co
    for f in bm.faces:
        if f != f_front:
            for loop in f.loops:
                loop[uv].uv = (0.02, 0.02)

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=False, box_uv_scale=None)


def make_stepped_hex_base(mats, radii_heights, collar_r, collar_h,
                          sig_mode="script", sig_facet_idx=0):
    """
    Build Frank Meisler's exact stepped hexagonal polished black granite base + turned brass swivel collar.
    radii_heights: list of (radius_m, height_m) from bottom slab to top hex neck column.
    sig_mode: 'script' (gold Frank Meisler script) or 'plaque' (gold 'JERUSALEM / Frank Meisler' cartouche)
    sig_facet_idx: 0 = front flat facet (-Y), 1 = front-right (+60 deg from front)
    Returns (objs_list, top_z)
    """
    objs = []
    z = 0.0
    rot_hex = math.pi / 6.0  # Flat side directly facing -Y!

    for idx, (r, h) in enumerate(radii_heights):
        tier = make_hex_prism(
            f"HexBase_Tier{idx}", radius=r, height=h, z_bottom=z,
            bevel=min(0.0014, h * 0.08), rot_z=rot_hex, mat=mats["black_granite"], smooth=False
        )
        objs.append(tier)
        if idx == 0:
            # Gold signature or cartouche on front (or front-right) face of bottom hex slab
            apothem = r * math.cos(math.pi / 6.0)
            facet_w = r
            if sig_mode == "plaque":
                sig_mat = make_signature_plaque_material("FM_SigCartouche", gold_border=True)
                pw, ph = min(facet_w * 0.56, 0.056), min(h * 0.62, 0.020)
            else:
                sig_mat = make_signature_plaque_material("FM_SigScript", text="Frank Meisler", bg_mode="dark")
                pw, ph = min(facet_w * 0.62, 0.044), min(h * 0.56, 0.015)

            ang = sig_facet_idx * (math.pi / 3.0)
            dist = apothem + 0.0009
            sx = math.sin(ang) * dist
            sy = -math.cos(ang) * dist
            plaque = make_textured_quad(
                "BaseSignature", pw, ph,
                center=(sx, sy, z + h * 0.50),
                rot_euler=(0, 0, ang),
                mat=sig_mat, thickness=0.0014
            )
            objs.append(plaque)
        z += h

    # Turned brass/gold swivel collar sitting atop the hexagonal neck column
    collar_mat = mats.get("collar_mat", mats["gold_polished"])
    c_profile = [
        (collar_r * 0.92, 0.0),
        (collar_r * 1.05, collar_h * 0.14),
        (collar_r * 0.96, collar_h * 0.28),
        (collar_r * 0.96, collar_h * 0.72),
        (collar_r * 1.08, collar_h * 0.86),
        (collar_r * 0.88, collar_h),
    ]
    collar = make_lathe(
        "BrassSwivelCollar", c_profile, segments=28,
        center=(0, 0, z), mat=collar_mat, smooth=True
    )
    objs.append(collar)
    return objs, z + collar_h


def make_granite_block_base(mats, width, height, depth, sig_text="Frank Meisler"):
    """Polished black rectangular beveled granite base with subtle recessed bottom lip & gold signature."""
    objs = []
    # Subtle bottom chamfer pad
    pad = make_beveled_box(
        "GraniteBottomPad", (width - 0.003, depth - 0.003, 0.002),
        center=(0, 0, 0.001), bevel=0.0005, mat=mats["black_granite"]
    )
    block = make_beveled_box(
        "GraniteBlock", (width, depth, height - 0.002),
        center=(0, 0, 0.002 + (height - 0.002) * 0.5),
        bevel=0.0012, segments=2, mat=mats["black_granite"]
    )
    objs.extend([pad, block])

    if sig_text:
        sig_mat = make_signature_plaque_material("FM_BlockSig", text=sig_text, bg_mode="dark")
        pw = min(width * 0.52, 0.036)
        ph = min(height * 0.44, 0.013)
        sig = make_textured_quad(
            "BlockSignature", pw, ph,
            center=(0, -depth * 0.5 - 0.0007, height * 0.50),
            mat=sig_mat, thickness=0.0010
        )
        objs.append(sig)
    return objs, height


def make_arch_building_bm(bm_main, bm_cavity, bm_accent,
                          width, height, depth,
                          mat_offset_matrix,
                          n_arches=1,
                          roof_style="dome",
                          add_merlons=False,
                          arch_w_ratio=0.46,
                          arch_h_ratio=0.52):
    """
    Append an authentic Frank Meisler cast-metal Old City architectural facade directly into
    shared bmeshes (main masonry, dark recessed window cavities, accent dome/parapet/trim).
    Local frame: centered at X=0, front at Y=-depth/2, base at Z=0, top at Z=height.
    """
    hw, hd = width * 0.5, depth * 0.5

    def _add_cube(bm, sx, sy, sz, cx, cy, cz):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)
        bmesh.ops.translate(bm, vec=Vector((cx, cy, cz)), verts=verts)
        bmesh.ops.transform(bm, matrix=mat_offset_matrix, verts=verts)

    # Rear solid body (behind the recessed arched openings)
    back_d = depth * 0.52
    _add_cube(bm_main, width, back_d, height, 0.0, hd - back_d * 0.5, height * 0.5)

    # Front sculpted facade with true hollowed piers & arched lintel framing dark cavities!
    front_d = depth * 0.48
    front_cy = -hd + front_d * 0.5
    arch_h = height * arch_h_ratio
    top_band_h = height - arch_h
    if top_band_h > 0.0004:
        _add_cube(bm_main, width, front_d, top_band_h, 0.0, front_cy, arch_h + top_band_h * 0.5)

    # Pillars & dark arched openings across the front face
    span = width / n_arches
    pillar_w = span * (1.0 - arch_w_ratio)
    open_w = span * arch_w_ratio
    # Left & right outer piers + interior piers
    for i in range(n_arches + 1):
        pw = pillar_w * (0.65 if (i == 0 or i == n_arches) else 1.0)
        px = -hw + i * span
        if i == 0:
            px += pw * 0.5
        elif i == n_arches:
            px -= pw * 0.5
        _add_cube(bm_main, pw, front_d, arch_h, px, front_cy, arch_h * 0.5)

    # Recessed dark window cavity + sculpted arched top spandrels & stone sill inside each bay
    for i in range(n_arches):
        cx = -hw + (i + 0.5) * span
        # Deep dark arched cavity backing — strictly clamped below arch_h so it NEVER pokes through roof!
        arch_r = min(open_w * 0.44, arch_h * 0.42)
        rect_h = max(arch_h - arch_r, arch_h * 0.35)
        _add_cube(bm_cavity, open_w * 0.94, front_d * 0.36, rect_h,
                  cx, -hd + front_d * 0.80, rect_h * 0.5)
        res_ca = bmesh.ops.create_cone(bm_cavity, cap_ends=True, cap_tris=False, segments=10,
                                       radius1=arch_r, radius2=arch_r, depth=front_d * 0.36)
        bmesh.ops.rotate(bm_cavity, matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=res_ca["verts"])
        bmesh.ops.translate(bm_cavity, vec=Vector((cx, -hd + front_d * 0.80, rect_h)), verts=res_ca["verts"])
        bmesh.ops.transform(bm_cavity, matrix=mat_offset_matrix, verts=res_ca["verts"])

        # Curved metallic arch hood spandrel framing the top of each arched window
        for side in (-1, 1):
            _add_cube(bm_main, open_w * 0.24, front_d * 0.98, arch_h * 0.22,
                      cx + side * open_w * 0.38, front_cy, arch_h - arch_h * 0.11)
        # Subtle protruding roof cornice ledge
        _add_cube(bm_main, width * 1.04, depth * 0.30, height * 0.08, 0.0, -hd + depth * 0.14, height - height * 0.04)

    # Optional crenellated battlements along roof parapet
    if add_merlons:
        n_m = max(2, int(round(width / max(height * 0.24, 0.004))))
        n_m = min(n_m, 5)
        mw = (width / n_m) * 0.54
        mh = height * 0.14
        for m in range(n_m):
            mx = -hw + (m + 0.5) * (width / n_m)
            _add_cube(bm_accent, mw, depth * 0.38, mh, mx, -hd + depth * 0.22, height + mh * 0.5)

    # Roof architectural crowning element
    if roof_style == "dome":
        dr = min(width, depth) * 0.38
        res = bmesh.ops.create_uvsphere(bm_accent, u_segments=10, v_segments=6, radius=dr)
        verts = res["verts"]
        # Flatten underside into hemispherical dome sitting cleanly on roof
        for v in verts:
            if v.co.z < 0:
                v.co.z *= 0.22
            else:
                v.co.z *= 0.85
        bmesh.ops.translate(bm_accent, vec=Vector((0.0, 0.0, height + dr * 0.08)), verts=verts)
        bmesh.ops.transform(bm_accent, matrix=mat_offset_matrix, verts=verts)
    elif roof_style == "arch_roof":
        _add_cube(bm_accent, width * 0.86, depth * 0.78, height * 0.18, 0.0, 0.0, height + height * 0.09)
    elif roof_style == "pediment":
        # Classical triangular Temple pediment gable (distinctive motif on all Jerusalem Spheres!)
        steps = 4
        for s in range(steps):
            frac = 1.0 - s / steps
            sh = height * 0.09
            _add_cube(bm_accent, width * 1.06 * frac, depth * 0.45, sh,
                      0.0, -hd + depth * 0.24, height + (s + 0.5) * sh)
    elif roof_style == "minaret":
        # Slender cylindrical watchtower / minaret with conical spire
        mr = min(width, depth) * 0.20
        mh = height * 0.85
        res = bmesh.ops.create_cone(bm_main, cap_ends=True, cap_tris=False, segments=8,
                                    radius1=mr * 1.15, radius2=mr * 0.85, depth=mh)
        bmesh.ops.translate(bm_main, vec=Vector((0.0, 0.0, height + mh * 0.5)), verts=res["verts"])
        bmesh.ops.transform(bm_main, matrix=mat_offset_matrix, verts=res["verts"])
        res2 = bmesh.ops.create_cone(bm_accent, cap_ends=True, cap_tris=False, segments=8,
                                     radius1=mr * 1.1, radius2=mr * 0.08, depth=mr * 2.2)
        bmesh.ops.translate(bm_accent, vec=Vector((0.0, 0.0, height + mh + mr * 1.1)), verts=res2["verts"])
        bmesh.ops.transform(bm_accent, matrix=mat_offset_matrix, verts=res2["verts"])


def make_star_of_david(name, radius, thickness, center=(0, 0, 0), rot_euler=(0, 0, 0),
                       mat=None, ring=True, inner_ratio=0.58, z_scale=1.0):
    """
    Crisp openwork 6-pointed Star of David (Magen David) built from TWO clean mitered
    hollow triangular frames (ZERO overlapping bar vertices -> ZERO black corner Z-fighting!).
    """
    bm = bmesh.new()
    r_out = radius * 0.90
    r_in = r_out * inner_ratio
    ht = thickness * 0.5

    def _add_hollow_tri(phase, y_shift):
        fo, fi, bo, bi = [], [], [], []
        for i in range(3):
            a = phase + i * math.tau / 3.0
            ca, sa = math.cos(a), math.sin(a)
            fo.append(bm.verts.new((ca * r_out, y_shift - ht, sa * r_out * z_scale)))
            fi.append(bm.verts.new((ca * r_in,  y_shift - ht, sa * r_in * z_scale)))
            bo.append(bm.verts.new((ca * r_out, y_shift + ht, sa * r_out * z_scale)))
            bi.append(bm.verts.new((ca * r_in,  y_shift + ht, sa * r_in * z_scale)))
        for i in range(3):
            ni = (i + 1) % 3
            bm.faces.new((fi[i], fo[i], fo[ni], fi[ni]))  # front
            bm.faces.new((bo[i], bi[i], bi[ni], bo[ni]))  # back
            bm.faces.new((fo[i], bo[i], bo[ni], fo[ni]))  # outer wall
            bm.faces.new((bi[i], fi[i], fi[ni], bi[ni]))  # inner wall

    # Stagger the two triangles by 0.00018m in Y so crossing intersections never Z-fight!
    _add_hollow_tri(math.pi / 2.0, -0.00018)
    _add_hollow_tri(-math.pi / 2.0, 0.00018)

    if ring:
        segs = 28
        rr_in = radius * 0.86
        rr_out = radius * 1.02
        fo, fi, bo, bi = [], [], [], []
        for i in range(segs):
            a = (i / segs) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            fo.append(bm.verts.new((ca * rr_out, -ht, sa * rr_out)))
            fi.append(bm.verts.new((ca * rr_in,  -ht, sa * rr_in)))
            bo.append(bm.verts.new((ca * rr_out,  ht, sa * rr_out)))
            bi.append(bm.verts.new((ca * rr_in,   ht, sa * rr_in)))
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((fi[i], fo[i], fo[ni], fi[ni]))
            bm.faces.new((bo[i], bi[i], bi[ni], bo[ni]))
            bm.faces.new((fo[i], bo[i], bo[ni], fo[ni]))
            bm.faces.new((bi[i], fi[i], fi[ni], bi[ni]))

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=False)


def make_menorah_relief(name, width, height, depth, center=(0, 0, 0),
                        rot_euler=(0, 0, 0), mat=None):
    """Smooth sculpted 7-branched golden Menorah relief using rounded cylindrical branches (zero Z-fighting!)."""
    bm = bmesh.new()
    bar = min(width, height) * 0.044

    def _tube(pts, r=bar):
        segs = 8
        rings = []
        for i, (px, pz) in enumerate(pts):
            if i == 0:
                tx, tz = pts[1][0] - px, pts[1][1] - pz
            elif i == len(pts) - 1:
                tx, tz = px - pts[-2][0], pz - pts[-2][1]
            else:
                tx, tz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            ln = math.hypot(tx, tz) or 1.0
            nx, nz = -tz / ln, tx / ln
            ring = []
            for j in range(segs):
                a = (j / segs) * math.tau
                ring.append(bm.verts.new((px + nx * math.cos(a) * r, math.sin(a) * (depth * 0.45), pz + nz * math.cos(a) * r)))
            rings.append(ring)
        for k in range(len(rings) - 1):
            for j in range(segs):
                nj = (j + 1) % segs
                bm.faces.new((rings[k][j], rings[k][nj], rings[k + 1][nj], rings[k + 1][j]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    # Central stem & stepped base
    _tube([(0.0, -height * 0.46), (0.0, height * 0.44)], bar * 1.15)
    for w_f, z_f, h_f in [(0.44, -0.46, 0.08), (0.28, -0.39, 0.07)]:
        res = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(width * w_f, depth * 0.95, height * h_f), verts=res["verts"])
        bmesh.ops.translate(bm, vec=Vector((0.0, 0.0, height * z_f)), verts=res["verts"])

    # 3 smooth nested U-shaped semicircular branches + 7 tiny candle cups at top!
    for r_frac, z_c in [(0.16, 0.14), (0.31, 0.14), (0.46, 0.14)]:
        rx = width * r_frac
        rz = height * (0.20 + r_frac * 0.62)
        zc = height * z_c
        segs_u = 14
        pts = [(-rx, height * 0.44)]
        for s in range(segs_u + 1):
            a = math.pi + (s / segs_u) * math.pi
            pts.append((math.cos(a) * rx, zc + math.sin(a) * rz * 0.72))
        pts.append((rx, height * 0.44))
        _tube(pts, bar * 0.92)

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_lion_relief(name, width, height, depth, facing=1, center=(0, 0, 0),
                     rot_euler=(0, 0, 0), mat=None):
    """
    Sculpted high-relief heraldic rampant Lion of Judah built cleanly from smooth
    organic cast-metal limbs, muscular chest/mane, crowned head, and S-curved tail.
    Zero polygon artifacts from any viewing angle!
    """
    bm = bmesh.new()
    f = float(facing)

    def _capsule(x0, z0, x1, z1, r0, r1=None):
        if r1 is None:
            r1 = r0
        p0 = Vector((x0 * width * f, 0.0, z0 * height))
        p1 = Vector((x1 * width * f, 0.0, z1 * height))
        v = p1 - p0
        ln = v.length
        if ln < 1e-6:
            return
        mid = (p0 + p1) * 0.5
        ang = math.atan2(v.z, v.x)
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10,
                                    radius1=r0 * width, radius2=r1 * width, depth=ln)
        bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=res["verts"])
        bmesh.ops.rotate(bm, matrix=Matrix.Rotation(-ang, 3, "Y"), verts=res["verts"])
        # Flatten Y to relief depth
        for vert in res["verts"]:
            vert.co.y *= (depth * 0.5) / max(r0 * width, r1 * width, 1e-5)
        bmesh.ops.translate(bm, verts=res["verts"], vec=mid)

    def _blob(x, z, rx, rz, ry_mult=1.0):
        res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        bmesh.ops.scale(bm, vec=(rx * width, depth * 0.5 * ry_mult, rz * height), verts=res["verts"])
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((x * width * f, 0.0, z * height)))

    # Muscular chest/mane, tapered waist & hindquarters
    _blob(0.05, 0.16, 0.19, 0.17, 1.15)
    _blob(-0.08, -0.06, 0.15, 0.15, 1.0)
    _blob(-0.14, -0.18, 0.14, 0.12, 1.0)
    # Sculpted lion head & roaring muzzle facing forward
    _blob(0.14, 0.34, 0.14, 0.12, 1.1)
    _blob(0.24, 0.31, 0.09, 0.07, 0.9)
    # Two raised rampant forelegs with paws
    _capsule(0.12, 0.18, 0.38, 0.27, 0.055, 0.042)
    _blob(0.41, 0.28, 0.06, 0.05, 0.9)
    _capsule(0.10, 0.08, 0.34, 0.05, 0.052, 0.040)
    _blob(0.38, 0.04, 0.058, 0.045, 0.9)
    # Planted hind legs (back-left & striding-right)
    _capsule(-0.15, -0.18, -0.32, -0.44, 0.065, 0.045)
    _blob(-0.34, -0.46, 0.065, 0.04, 0.9)
    _capsule(-0.04, -0.18, 0.14, -0.44, 0.062, 0.045)
    _blob(0.18, -0.46, 0.065, 0.04, 0.9)
    # Heraldic S-curved upright lion tail with tuft
    tail = [(-0.20, -0.14), (-0.34, -0.02), (-0.36, 0.16), (-0.26, 0.30), (-0.34, 0.40)]
    for i in range(len(tail) - 1):
        _capsule(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1], 0.036, 0.030)
    _blob(-0.35, 0.41, 0.065, 0.055, 0.95)

    if rot_euler != (0, 0, 0):
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Euler(rot_euler).to_matrix())
    if center != (0, 0, 0):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)


def make_fleur_de_lis(name, width, height, depth, center=(0, 0, 0), mat=None):
    """
    Smooth sculpted gold fleur-de-lis / winged lotus crown crest atop Small Jerusalem Medallion
    (matching L050/00.jpg exactly — zero polygon spikes!).
    """
    bm = bmesh.new()

    def _teardrop(cx, cz, rx, rz, tilt_y=0.0, y_off=0.0, d_scale=1.0):
        # Smooth teardrop lobe along Z
        res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=1.0)
        for v in res["verts"]:
            # Pinch upper half cleanly into pointed lotus tip!
            t = max(0.0, v.co.z)
            pinch = 1.0 - 0.88 * (t ** 1.45)
            v.co.x *= rx * pinch
            v.co.y *= depth * 0.45 * d_scale * (1.0 - 0.5 * t)
            v.co.z *= rz
        if tilt_y != 0.0:
            bmesh.ops.rotate(bm, matrix=Matrix.Rotation(tilt_y, 3, "Y"), verts=res["verts"])
        bmesh.ops.translate(bm, verts=res["verts"], vec=Vector((cx, y_off, cz)))

    # 1. Central upright pointed lotus petal
    _teardrop(0.0, height * 0.24, width * 0.145, height * 0.44, tilt_y=0.0, y_off=-depth * 0.08, d_scale=1.15)
    # 2. Central round sculpted berry/bead at base of lotus
    res_b = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0)
    bmesh.ops.scale(bm, vec=(width * 0.115, depth * 0.56, height * 0.17), verts=res_b["verts"])
    bmesh.ops.translate(bm, verts=res_b["verts"], vec=Vector((0.0, -depth * 0.18, height * 0.04)))

    # 3. Two curling upper side buds + two sweeping horizontal lower winged leaves!
    for side in (-1, 1):
        _teardrop(side * width * 0.16, height * 0.18, width * 0.095, height * 0.25,
                  tilt_y=side * 0.58, y_off=-depth * 0.04, d_scale=0.95)
        # Sweeping lower scroll leaf curving gently down & out along medallion rim
        steps = 12
        segs = 10
        rings = []
        for i in range(steps + 1):
            t = i / steps
            lx = side * (width * 0.04 + width * 0.44 * t)
            lz = -height * 0.10 + height * 0.12 * math.sin(t * math.pi * 0.85) - height * 0.05 * (t ** 2)
            r_rad = height * 0.13 * math.sin(t * math.pi * 0.92 + 0.12) * (1.0 - 0.45 * t)
            if i == steps:
                rings.append([bm.verts.new((lx, -depth * 0.08, lz))])
            else:
                ring = []
                for j in range(segs):
                    a = (j / segs) * math.tau
                    ring.append(bm.verts.new((lx, -depth * 0.08 + math.sin(a) * depth * 0.36 * (1.0 - 0.5 * t), lz + math.cos(a) * r_rad)))
                rings.append(ring)
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            if len(r1) == 1:
                for j in range(segs):
                    bm.faces.new((r0[j], r0[(j + 1) % segs], r1[0]))
            else:
                for j in range(segs):
                    nj = (j + 1) % segs
                    bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
        bm.faces.new(list(reversed(rings[0])))

    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return new_mesh_obj(name, bm, mat=mat, smooth=True)
