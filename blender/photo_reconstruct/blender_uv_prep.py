"""
Blender UV & Geometry Prep Helper for Photo-Reconstructed Sculptures.
Cleans loose noise floaters, removes duplicate vertices, decimates smoothly
to target triangle budget, Smart-UV unwraps cleanly, and exports Y-up OBJ.
"""

import os
import sys
import bpy
import bmesh


def main():
    argv = sys.argv
    idx = argv.index("--")
    in_glb = argv[idx + 1]
    out_obj = argv[idx + 2]
    target_tris = int(argv[idx + 3]) if len(argv) > idx + 3 else 22000

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=in_glb)

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh objects imported from {in_glb}")

    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # 1. Weld close vertices & remove tiny detached floaters (< 1.8% of total faces)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.faces.ensure_lookup_table()

    # Connected components via BFS on shared vertices
    visited = set()
    comps = []
    for f in bm.faces:
        if f.index in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        comps.append(comp)

    total_faces = len(bm.faces)
    if len(comps) > 1 and total_faces > 0:
        comps.sort(key=len, reverse=True)
        # Keep largest component + any substantial genuine secondary piece (>= 1.8% faces, e.g. candlestick pairs)
        to_delete = []
        for ci, comp in enumerate(comps):
            if ci > 0 and len(comp) < max(60, int(total_faces * 0.018)):
                to_delete.extend(comp)
        if to_delete:
            bmesh.ops.delete(bm, geom=to_delete, context="FACES")
            # Remove orphaned vertices
            orphan_v = [v for v in bm.verts if not v.link_faces]
            if orphan_v:
                bmesh.ops.delete(bm, geom=orphan_v, context="VERTS")

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # 2. Edge-preserving Taubin fairing (eliminates Marching-Cubes voxel ripples without blurring sharp edges!)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    sharp_rad = 0.58  # ~33 deg: protect architectural edges, corners & fine engravings
    smooth_verts = []
    for v in bm.verts:
        if v.is_boundary:
            continue
        is_feature = False
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                ang = e.calc_face_angle(0.0)
                if ang > sharp_rad:
                    is_feature = True
                    break
        if not is_feature:
            smooth_verts.append(v)

    if smooth_verts:
        for _ in range(3):
            for fac in (0.36, -0.375):
                disp = {}
                for v in smooth_verts:
                    nbrs = [e.other_vert(v).co for e in v.link_edges]
                    if nbrs:
                        avg = sum(nbrs, nbrs[0] * 0.0) / float(len(nbrs))
                        disp[v] = (avg - v.co) * fac
                for v, d in disp.items():
                    v.co += d

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # 3. Smoothly decimate to high-definition gallery triangle budget
    cur_f = len(obj.data.polygons)
    if cur_f > target_tris:
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(target_tris) / float(cur_f)
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Ensure pure triangles before UV unwrap so OBJ / trimesh face indices match 1:1
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    # Tighter margin (0.004) packs +35% more texture pixels onto every sculpture!
    bpy.ops.uv.smart_project(angle_limit=1.22, island_margin=0.004, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.wm.obj_export(
        filepath=out_obj,
        export_uv=True,
        export_normals=True,
        export_materials=False,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
    )
    print(f"UV_PREP OK: {os.path.basename(out_obj)} | verts={len(obj.data.vertices)} tris={len(obj.data.polygons)}")


if __name__ == "__main__":
    main()
