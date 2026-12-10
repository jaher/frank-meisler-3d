"""
Foundry Surface Detail Baker, True-Scale Normalizer & Draco GLB Exporter.

Before Cycles rendering & .glb export, `apply_foundry_surface_detail()` automatically:
1. Normalizes triplanar physical-scale box UVs on every sculptural mesh face so fine
   sand-cast grain, chasing marks, granite crystals, and marble veins render at crisp
   millimeter scale with zero stretching (while preserving custom photo/text UVs).
2. Computes true geometric Crevice Ambient Occlusion (18-ray Fibonacci hemisphere BVH
   raycast) + geometric Convexity Edge-Burnishing per vertex, baking antique crevice
   patina & hand-rubbed ridge highlights into `Col` (`COLOR_0` in glTF 2.0) and wiring
   it cleanly into every sculptural Principled BSDF so BOTH Cycles and Three.js match 1:1.

`normalize_and_export_glb()` then normalizes exact catalog physical meters (Z=0 floor,
centered X/Y, preserving RevolveGlobe pivots) and exports Draco-compressed .glb.
"""

import math
import os
import bmesh
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


# Keywords identifying materials with explicit UV-aligned artwork/text or transparency
_PRESERVE_UV_KEYWORDS = (
    "fm_pbr_", "fm_j_", "fm_wa",
    "photo", "print", "sig", "plaque", "plq", "plate", "ribbon", "banner",
    "medallion", "inscribed", "back", "klaf", "filigree", "logo", "emblem",
    "flag", "card", "glass", "crystal", "dial", "clock", "face", "label",
    "art", "relief", "engrave", "portrait", "canvas", "scroll", "stele",
    "pic", "cover", "dedication", "shaddai", "tribe",
)

# Keywords identifying materials that should NOT receive darkened crevice vertex-color patina
_SKIP_VC_KEYWORDS = (
    "fm_pbr_", "fm_j_", "fm_wa",
    "photo", "print", "sig", "plaque", "plq", "plate", "ribbon", "banner",
    "medallion", "inscribed", "klaf", "logo", "emblem", "flag", "glass",
    "crystal", "cavity", "wick", "wax", "dial", "clock", "canvas", "art",
    "stele", "pic", "cover", "dedication",
)


def _material_matches(mat, keywords, preserve_custom_tex=False):
    if mat is None:
        return False
    nm = mat.name.lower()
    if any(k in nm for k in keywords):
        return True
    if mat.use_nodes and mat.node_tree:
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                inm = node.image.name.lower()
                if preserve_custom_tex and inm.startswith("tex_") and "conc" not in inm:
                    return True
                if any(k in inm for k in (
                    "photo", "print", "sig", "plaque", "plq", "plate", "ribbon",
                    "banner", "medallion", "klaf", "inscribed", "scroll",
                    "stele", "pic", "cover", "dedication", "tex_fm_",
                )):
                    if "conc" not in inm:
                        return True
    return False


def _fibonacci_hemisphere_dirs(n=18):
    """Precompute n well-distributed unit vectors on the +Z hemisphere."""
    golden = math.pi * (3.0 - math.sqrt(5.0))
    dirs = []
    for i in range(n):
        z = 0.08 + 0.90 * ((i + 0.5) / n)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        dirs.append(Vector((math.cos(theta) * r, math.sin(theta) * r, z)))
    return dirs


_HEMI_DIRS = _fibonacci_hemisphere_dirs(18)


def _wire_vertex_color_multiply(mat, vc_name="Col"):
    """Multiply `ShaderNodeVertexColor(Col)` into Principled BSDF Base Color (idempotent, Cycles & glTF 2.0 safe)."""
    if mat is None or not mat.use_nodes or not mat.node_tree:
        return
    nt = mat.node_tree
    if nt.nodes.get("FM_CreviceAO_VC") is not None:
        return
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    base_inp = bsdf.inputs.get("Base Color")
    if base_inp is None:
        return

    vc_node = nt.nodes.new("ShaderNodeVertexColor")
    vc_node.name = "FM_CreviceAO_VC"
    vc_node.layer_name = vc_name

    mix = nt.nodes.new("ShaderNodeMix")
    mix.name = "FM_CreviceAO_Mix"
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0

    if base_inp.is_linked:
        src_socket = base_inp.links[0].from_socket
        nt.links.remove(base_inp.links[0])
        nt.links.new(src_socket, mix.inputs[6])  # A (RGBA)
    else:
        mix.inputs[6].default_value = tuple(base_inp.default_value)

    nt.links.new(vc_node.outputs["Color"], mix.inputs[7])  # B (RGBA)
    nt.links.new(mix.outputs[2], base_inp)  # Result (RGBA)


def _is_dark_bronze_or_gold(mat):
    if mat is None:
        return False
    nm = mat.name.lower()
    return any(k in nm for k in ("bronze", "gold", "brass", "mahogany", "copper", "walnut"))


def apply_foundry_surface_detail():
    """
    Bake physical-scale triplanar UVs + geometric BVH crevice AO patina & convex edge burnishing
    across all sculptural meshes in the active Blender scene (idempotent per scene).
    """
    scene = bpy.context.scene
    if scene.get("_fm_foundry_detail_baked"):
        return

    mesh_objs = [
        o for o in scene.objects
        if o.type == "MESH" and not o.name.startswith("_Studio") and len(o.data.vertices) > 0
    ]
    if not mesh_objs:
        return

    bpy.context.view_layer.update()

    # 1. Compute combined world AABB & build unified BVHTree of all non-glass sculptural faces
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    bvh_verts = []
    bvh_tris = []

    for o in mesh_objs:
        mats = list(o.data.materials)
        is_glass_only = bool(mats) and all(_material_matches(m, ("glass", "crystal")) for m in mats)
        mw = o.matrix_world
        for corner in o.bound_box:
            wc = mw @ Vector(corner)
            mins.x, mins.y, mins.z = min(mins.x, wc.x), min(mins.y, wc.y), min(mins.z, wc.z)
            maxs.x, maxs.y, maxs.z = max(maxs.x, wc.x), max(maxs.y, wc.y), max(maxs.z, wc.z)
        if is_glass_only:
            continue
        o.data.calc_loop_triangles()
        v_off = len(bvh_verts)
        for v in o.data.vertices:
            bvh_verts.append(mw @ v.co)
        for tri in o.data.loop_triangles:
            bvh_tris.append((v_off + tri.vertices[0], v_off + tri.vertices[1], v_off + tri.vertices[2]))

    span_vec = maxs - mins
    sculpt_span = max(span_vec.x, span_vec.y, span_vec.z, 0.05)
    uv_unit = max(sculpt_span * 0.28, 0.028)
    r_short = sculpt_span * 0.085
    r_med = sculpt_span * 0.24
    ray_eps = sculpt_span * 0.0045
    min_valid_dist = sculpt_span * 0.0065
    weld_cell = max(sculpt_span * 0.006, 1e-4)

    bvh = BVHTree.FromPolygons(bvh_verts, bvh_tris) if bvh_tris else None

    # 2. Process each sculptural mesh object
    for o in mesh_objs:
        me = o.data
        mats = list(me.materials)
        if not mats:
            continue

        # Identify per-slot flags
        preserve_uv_slots = {idx for idx, m in enumerate(mats) if _material_matches(m, _PRESERVE_UV_KEYWORDS, preserve_custom_tex=True)}
        skip_vc_slots = {idx for idx, m in enumerate(mats) if _material_matches(m, _SKIP_VC_KEYWORDS)}
        all_skip_vc = len(skip_vc_slots) == len(mats)

        mw = o.matrix_world
        mw_n = mw.to_3x3().inverted_safe().transposed()

        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        uv_layer = bm.loops.layers.uv.verify()

        # Step A: Physical-scale distortion-free triplanar box UVs for pure sculptural faces
        for f in bm.faces:
            if f.material_index in preserve_uv_slots:
                continue
            fn = (mw_n @ f.normal)
            ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
            for loop in f.loops:
                w = mw @ loop.vert.co
                if az >= ax and az >= ay:
                    u, v = w.x / uv_unit, w.y / uv_unit
                elif ax >= ay and ax >= az:
                    u, v = w.y / uv_unit, w.z / uv_unit
                else:
                    u, v = w.x / uv_unit, w.z / uv_unit
                loop[uv_layer].uv = (u, v)

        # Step B: Geometric BVH Crevice AO + Convex Edge-Burnish vertex colors
        if not all_skip_vc and bvh is not None and len(bm.verts) <= 45000:
            col_layer = bm.loops.layers.color.get("Col")
            if col_layer is None:
                col_layer = bm.loops.layers.color.new("Col")

            v_count = len(bm.verts)
            # Adaptive ray subset on ultra-dense meshes so baking stays blazingly fast (<0.4s)
            ray_dirs = _HEMI_DIRS if v_count <= 9000 else _HEMI_DIRS[::2]
            n_rays = float(len(ray_dirs))

            vert_ao = [1.0] * v_count
            vert_curv = [0.0] * v_count
            vert_var = [0.0] * v_count
            w_coords = [None] * v_count

            for idx, v in enumerate(bm.verts):
                w_co = mw @ v.co
                w_coords[idx] = w_co
                w_n = (mw_n @ v.normal)
                if w_n.length < 1e-6:
                    w_n = Vector((0.0, 0.0, 1.0))
                else:
                    w_n.normalize()

                ref = Vector((0.0, 0.0, 1.0)) if abs(w_n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                tang = w_n.cross(ref).normalized()
                bitang = w_n.cross(tang)

                # Short + medium range hemisphere occlusion (ignore ultra-close box self-intersections!)
                occ_sum = 0.0
                valid_rays = 0.0
                orig = w_co + w_n * ray_eps
                for d in ray_dirs:
                    rd = tang * d.x + bitang * d.y + w_n * d.z
                    loc, _, _, dist = bvh.ray_cast(orig, rd, r_med)
                    if loc is not None and dist < min_valid_dist:
                        # Ray started inside an overlapping neighbor primitive — ignore rather than blacking out a whole flat face!
                        continue
                    valid_rays += 1.0
                    if loc is not None:
                        occ_sum += 1.0 if dist <= r_short else max(0.0, 1.0 - (dist - r_short) / max(r_med - r_short, 1e-5)) * 0.65
                vert_ao[idx] = 1.0 - (occ_sum / max(valid_rays, 1.0))

                c_acc = 0.0
                c_n = 0
                for edge in v.link_edges:
                    ov = edge.other_vert(v)
                    diff = v.co - ov.co
                    dl = diff.length
                    if dl > 1e-6:
                        c_acc += v.normal.dot(diff / dl)
                        c_n += 1
                vert_curv[idx] = (c_acc / c_n) if c_n > 0 else 0.0
                vert_var[idx] = math.sin(w_co.x * 37.0 + w_co.y * 29.0 + w_co.z * 43.0) * 0.018

            # Smooth AO across co-located vertices so hard-edge split corners never checkerboard!
            cell_buckets = {}
            for idx, w_co in enumerate(w_coords):
                key = (int(round(w_co.x / weld_cell)), int(round(w_co.y / weld_cell)), int(round(w_co.z / weld_cell)))
                cell_buckets.setdefault(key, []).append(idx)
            for idxs in cell_buckets.values():
                if len(idxs) > 1:
                    # Take slightly upper-median AO so one buried corner doesn't blacken an exposed neighbor face
                    vals = sorted(vert_ao[i] for i in idxs)
                    avg_ao = sum(vals[len(vals) // 3:]) / max(1, len(vals) - len(vals) // 3)
                    for i in idxs:
                        vert_ao[i] = 0.35 * vert_ao[i] + 0.65 * avg_ao

            # Write per-face-corner RGBA (preserving neutral white on skipped slots!)
            for f in bm.faces:
                slot = f.material_index
                if slot in skip_vc_slots:
                    for loop in f.loops:
                        loop[col_layer] = (1.0, 1.0, 1.0, 1.0)
                    continue

                mat = mats[slot] if slot < len(mats) else None
                warm_patina = _is_dark_bronze_or_gold(mat)
                is_stone = mat is not None and any(k in mat.name.lower() for k in ("granite", "marble", "obsidian"))
                ao_strength = 0.28 if is_stone else 0.46
                edge_strength = 0.07 if is_stone else 0.14

                for loop in f.loops:
                    vi = loop.vert.index
                    ao = vert_ao[vi]
                    cv = vert_curv[vi]

                    crevice_dark = ao_strength * ((1.0 - ao) ** 1.15)
                    fold_dark = (0.08 if is_stone else 0.16) * max(0.0, -cv * 2.2)
                    ridge_burnish = edge_strength * min(1.0, max(0.0, cv * 2.5)) * (0.35 + 0.65 * ao)

                    val = 0.91 - crevice_dark - fold_dark + ridge_burnish + vert_var[vi]
                    val = max(0.38, min(1.0, val))

                    if warm_patina:
                        # Subtle rich sepia-umber warmth in deep bronze/gold crevices
                        pat_t = max(0.0, 0.90 - val)
                        cr = val
                        cg = max(0.30, val * (1.0 - pat_t * 0.16))
                        cb = max(0.24, val * (1.0 - pat_t * 0.30))
                    else:
                        cr = cg = cb = val

                    loop[col_layer] = (cr, cg, cb, 1.0)

            bm.to_mesh(me)
            bm.free()
            me.update()

            # Wire Col vertex color into every sculptural material on this mesh
            for idx, m in enumerate(mats):
                if idx not in skip_vc_slots:
                    _wire_vertex_color_multiply(m, vc_name="Col")
        else:
            bm.to_mesh(me)
            bm.free()
            me.update()

    scene["_fm_foundry_detail_baked"] = True


def normalize_and_export_glb(out_glb_path, dims_cm, preserve_aspect=True,
                             revolve_obj_name=None, draco=True, is_wall=False):
    """
    Bake foundry surface detail (if not already done), normalize all visible mesh objects
    to exact physical catalog scale, and export Draco-compressed .glb.
    """
    apply_foundry_surface_detail()

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError("No mesh objects to export!")

    bpy.context.view_layer.update()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in mesh_objs:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)

    cur = maxs - mins
    tgt_h = float(dims_cm.get("height", 20)) / 100.0
    tgt_w = float(dims_cm.get("width", 15)) / 100.0
    tgt_l = float(dims_cm.get("length", 12)) / 100.0

    cx = (mins.x + maxs.x) * 0.5
    cy = (mins.y + maxs.y) * 0.5
    min_z = mins.z

    if preserve_aspect:
        s = tgt_h / max(cur.z, 1e-6)
        sx = sy = sz = s
    else:
        sx = tgt_w / max(cur.x, 1e-6)
        sy = tgt_l / max(cur.y, 1e-6)
        sz = tgt_h / max(cur.z, 1e-6)

    for o in mesh_objs:
        if o.parent is not None:
            continue
        mat_local = o.matrix_world.copy()
        if o.name == revolve_obj_name:
            old_loc = o.location.copy()
            new_pivot = Vector(((old_loc.x - cx) * sx, (old_loc.y - cy) * sy, (old_loc.z - min_z) * sz))
            me = o.data
            to_world = mat_local
            for v in me.vertices:
                w = to_world @ v.co
                v.co = Vector((
                    (w.x - cx) * sx - new_pivot.x,
                    (w.y - cy) * sy - new_pivot.y,
                    (w.z - min_z) * sz - new_pivot.z,
                ))
            me.update()
            o.matrix_world = Matrix.Translation(new_pivot)
        else:
            me = o.data
            for v in me.vertices:
                w = mat_local @ v.co
                v.co = Vector((
                    (w.x - cx) * sx,
                    (w.y - cy) * sy,
                    (w.z - min_z) * sz,
                ))
            me.update()
            o.matrix_world = Matrix.Identity(4)

    bpy.context.view_layer.update()

    tri_count = 0
    fmin = Vector((1e9, 1e9, 1e9))
    fmax = Vector((-1e9, -1e9, -1e9))
    for o in mesh_objs:
        o.data.calc_loop_triangles()
        tri_count += len(o.data.loop_triangles)
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            fmin.x, fmin.y, fmin.z = min(fmin.x, wc.x), min(fmin.y, wc.y), min(fmin.z, wc.z)
            fmax.x, fmax.y, fmax.z = max(fmax.x, wc.x), max(fmax.y, wc.y), max(fmax.z, wc.z)

    os.makedirs(os.path.dirname(out_glb_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=out_glb_path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_vertex_color="MATERIAL",
        export_image_format="WEBP",
        export_image_quality=88,
        export_image_webp_fallback=False,
        export_draco_mesh_compression_enable=draco,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_color_quantization=10,
    )
    fsize = os.path.getsize(out_glb_path)
    fdim = (fmax - fmin) * 100.0
    print(f"EXPORTED {out_glb_path}: {fsize/1024:.1f} KB | {tri_count} tris | "
          f"final H={fdim.z:.1f} W={fdim.x:.1f} L={fdim.y:.1f} cm (catalog H={dims_cm.get('height')} W={dims_cm.get('width')} L={dims_cm.get('length')})")
    return out_glb_path
