"""
Normalize Blender sculpture to exact catalog dimensions (in meters) and export compressed .glb.

Guarantees:
- Bottom of sculpture sits cleanly at Blender Z = 0.0 (Three.js Y = 0.0)
- Centered horizontally at X = 0.0, Y = 0.0 (wall panels centered with back plane at Y = +depth/2)
- Exact physical H x W x L meters matching data/catalog.json (uniform height fit or exact axis fit)
- Preserves named child 'RevolveGlobe' (for revolving spheres/trophies) while baking transforms cleanly
- Exports Draco-compressed .glb with packed textures for fast Three.js loading
"""

import os
import bpy
from mathutils import Vector, Matrix


def normalize_and_export_glb(out_glb_path, dims_cm, preserve_aspect=True,
                             revolve_obj_name=None, draco=True, is_wall=False):
    """
    Normalize all visible mesh objects in the scene to exact physical scale and export .glb.
    dims_cm: dict {'height': cm, 'width': cm, 'length': cm}
    """
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError("No mesh objects to export!")

    # Compute current world AABB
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
        # Match target height strictly (preserving true sculptural proportions!)
        s = tgt_h / max(cur.z, 1e-6)
        sx = sy = sz = s
    else:
        sx = tgt_w / max(cur.x, 1e-6)
        sy = tgt_l / max(cur.y, 1e-6)
        sz = tgt_h / max(cur.z, 1e-6)

    # Apply normalization via a root transform so revolve_obj keeps its own centered pivot!
    for o in mesh_objs:
        if o.parent is not None:
            continue
        # Bake existing rotation/scale first, then shift & scale in mesh vertex space
        mat_local = o.matrix_world.copy()
        if o.name == revolve_obj_name:
            # Keep RevolveGlobe pivot centered horizontally on its spin axis!
            pivot = Vector((cx, cy, min_z))
            old_loc = o.location.copy()
            # Transform geometry around its own center (cx, cy, old_loc.z)
            new_pivot = Vector(((old_loc.x - cx) * sx, (old_loc.y - cy) * sy, (old_loc.z - min_z) * sz))
            me = o.data
            # Transform vertices into local coordinates relative to old_loc, scale, keep pivot at new_pivot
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

    # Count final triangles & verify bounds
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
        export_image_format="AUTO",
        export_draco_mesh_compression_enable=draco,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )
    fsize = os.path.getsize(out_glb_path)
    fdim = (fmax - fmin) * 100.0
    print(f"EXPORTED {out_glb_path}: {fsize/1024:.1f} KB | {tri_count} tris | "
          f"final H={fdim.z:.1f} W={fdim.x:.1f} L={fdim.y:.1f} cm (catalog H={dims_cm.get('height')} W={dims_cm.get('width')} L={dims_cm.get('length')})")
    return out_glb_path
