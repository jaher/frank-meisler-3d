"""
Blender Final Multi-Map PBR Assembler, Cycles Comparison Renderer & Draco/WebP GLB Exporter.
Loads the UV-unwrapped photo-reconstructed sculpture mesh, binds paired 1024x1024 PBR maps
(sRGB Albedo, glTF ORM [R=AO, G=Roughness, B=Metallic], Tangent Normal Map), renders a
3-panel Cycles comparison PNG alongside the real photograph, and exports an exact-scale GLB.
"""

import json
import math
import os
import sys
sys.path.insert(0, "/workspace")

import bpy
from mathutils import Vector
from blender.lib.mesh_utils import reset_scene
from blender.lib.studio import render_verification_views
from blender.lib.exporter import normalize_and_export_glb


def _get_or_create_gltf_output_group():
    grp_name = "glTF Material Output"
    if grp_name in bpy.data.node_groups:
        return bpy.data.node_groups[grp_name]
    ng = bpy.data.node_groups.new(grp_name, "ShaderNodeTree")
    ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def main():
    argv = sys.argv
    idx = argv.index("--")
    cfg = json.loads(open(argv[idx + 1]).read())

    reset_scene()

    # Import Y-up OBJ -> Blender automatically imports upright (rot.x = +90 deg)
    bpy.ops.wm.obj_import(filepath=cfg["uv_obj"])
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"Failed to import {cfg['uv_obj']}")
    obj = mesh_objs[0]
    obj.name = f"FM_{cfg['fname']}"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Bake upright orientation cleanly (front faces -Y in Blender = +Z in Three.js!)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Optional extra Z rotation if requested
    rot_z_deg = float(cfg.get("rot_z_deg", 0.0))
    if abs(rot_z_deg) > 1e-4:
        obj.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Center X/Y and seat bottom flush on Z = 0
    mins = [1e9, 1e9, 1e9]
    maxs = [-1e9, -1e9, -1e9]
    for c in obj.bound_box:
        w = obj.matrix_world @ Vector(c)
        for i in range(3):
            mins[i] = min(mins[i], w[i])
            maxs[i] = max(maxs[i], w[i])

    # Clamp single-view depth exaggeration on slim plaques/mezuzahs/books to authentic catalog thickness
    if cfg.get("clamp_depth_to_catalog", False):
        cur_h = max(maxs[2] - mins[2], 1e-5)
        cur_d = max(maxs[1] - mins[1], 1e-5)
        cat_h = float(cfg["dims_cm"].get("height") or 18.0)
        cat_d = float(cfg["dims_cm"].get("length") or 3.0)
        target_ratio = cat_d / max(cat_h, 1.0)
        cur_ratio = cur_d / cur_h
        lo_r, hi_r = target_ratio * 0.72, target_ratio * 1.18
        if cur_ratio > hi_r or cur_ratio < lo_r:
            clamped_r = max(lo_r, min(hi_r, cur_ratio))
            obj.scale.y *= (clamped_r / cur_ratio)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            mins = [1e9, 1e9, 1e9]
            maxs = [-1e9, -1e9, -1e9]
            for c in obj.bound_box:
                w = obj.matrix_world @ Vector(c)
                for i in range(3):
                    mins[i] = min(mins[i], w[i])
                    maxs[i] = max(maxs[i], w[i])

    obj.location = (-(mins[0] + maxs[0]) * 0.5, -(mins[1] + maxs[1]) * 0.5, -mins[2])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # True 3D geometric relief sculpting from the perspective-locked high-res texture!
    sculpt_png = cfg.get("sculpt_height_png")
    sculpt_frac = float(cfg.get("sculpt_strength_frac", 0.0))
    if sculpt_png and os.path.exists(sculpt_png) and sculpt_frac > 0.0:
        cur_h = max(maxs[2] - mins[2], 1e-4)
        # 0. Weld vertices watertight before displacing so UV seams NEVER crack open!
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=1e-5)
        bpy.ops.object.mode_set(mode="OBJECT")

        # 1. Simple subdivision cleanly quadruples mesh resolution without rounding sharp corners
        sub = obj.modifiers.new("SculptSubdiv", "SUBSURF")
        sub.subdivision_type = "SIMPLE"
        sub.levels = 1
        sub.render_levels = 1
        bpy.ops.object.modifier_apply(modifier=sub.name)

        # 2. Displace physically along normals driven by UV-aligned 16-bit sculpt heightmap
        h_img = bpy.data.images.load(sculpt_png)
        h_img.colorspace_settings.name = "Non-Color"
        tex = bpy.data.textures.new(f"SculptTex_{cfg['fname']}", type="IMAGE")
        tex.image = h_img
        tex.extension = "EXTEND"

        disp = obj.modifiers.new("SculptRelief", "DISPLACE")
        disp.texture = tex
        disp.texture_coords = "UV"
        disp.direction = "NORMAL"
        disp.mid_level = 0.5
        disp.strength = cur_h * sculpt_frac
        bpy.ops.object.modifier_apply(modifier=disp.name)

        # 3. One light bevel-smooth pass keeps carved metal relief clean & cast-like
        sm = obj.modifiers.new("SculptBevel", "SMOOTH")
        sm.factor = 0.30
        sm.iterations = 1
        bpy.ops.object.modifier_apply(modifier=sm.name)

        # 4. Triangulate before QEM collapse so target_sculpt_tris is exact triangles (not quads!)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.quads_convert_to_tris()
        bpy.ops.object.mode_set(mode="OBJECT")

        target_sculpt_tris = int(cfg.get("target_sculpt_tris", 32000))
        cur_f = len(obj.data.polygons)
        if cur_f > target_sculpt_tris:
            dec = obj.modifiers.new("SculptDecimate", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = float(target_sculpt_tris) / float(cur_f)
            bpy.ops.object.modifier_apply(modifier=dec.name)

        # Re-seat cleanly flush on Z = 0 after sculpting
        mins2 = [1e9, 1e9, 1e9]
        maxs2 = [-1e9, -1e9, -1e9]
        for c in obj.bound_box:
            w = obj.matrix_world @ Vector(c)
            for i in range(3):
                mins2[i] = min(mins2[i], w[i])
                maxs2[i] = max(maxs2[i], w[i])
        obj.location = (-(mins2[0] + maxs2[0]) * 0.5, -(mins2[1] + maxs2[1]) * 0.5, -mins2[2])
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        mins, maxs = mins2, maxs2

    for p in obj.data.polygons:
        p.use_smooth = True

    if float(cfg.get("transmission", 0.0)) > 0.0:
        # Weld vertices watertight before smoothing so UV seams NEVER crack open on clear glass!
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=1e-5)
        bpy.ops.object.mode_set(mode="OBJECT")
        # Silky blown-glass smoothing: eliminate faceted reflection breaks on clear refractive glass
        sm_g = obj.modifiers.new("GlassSmooth", "SMOOTH")
        sm_g.factor = 0.50
        sm_g.iterations = 6
        bpy.ops.object.modifier_apply(modifier=sm_g.name)
    else:
        # Crisp hard creases (>54 deg) on rectangular plinths & architectural corners while keeping curves silky-smooth
        es = obj.modifiers.new("CrispEdges", "EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(54.0)
        es.use_edge_sharp = False
        bpy.ops.object.modifier_apply(modifier=es.name)

    # Build clean 100% glTF 2.0 multi-map PBR material (Albedo + ORM + Normal)
    mat = bpy.data.materials.new(f"FM_PBR_{cfg['fname']}")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    def _load_tex(path, cs):
        img = bpy.data.images.load(path)
        img.colorspace_settings.name = cs
        img.pack()
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        return node

    c_node = _load_tex(cfg["albedo_png"], "sRGB")
    orm_node = _load_tex(cfg["orm_png"], "Non-Color")
    n_node = _load_tex(cfg["normal_png"], "Non-Color")

    nt.links.new(c_node.outputs["Color"], bsdf.inputs["Base Color"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm_node.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Wire glTF 2.0 Occlusion channel (R) from the exact same ORM texture!
    gltf_out = nt.nodes.new("ShaderNodeGroup")
    gltf_out.node_tree = _get_or_create_gltf_output_group()
    nt.links.new(sep.outputs["Red"], gltf_out.inputs["Occlusion"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = float(cfg.get("normal_strength", 0.48))
    nt.links.new(n_node.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    coat = float(cfg.get("coat", 0.14))
    coat_rough = float(cfg.get("coat_roughness", 0.14))
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    transmission = float(cfg.get("transmission", 0.0))
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "IOR" in bsdf.inputs and "ior" in cfg and transmission > 0.0:
        bsdf.inputs["IOR"].default_value = float(cfg["ior"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)

    # Preserve our photo-mapped UVs & ORM maps (do not overwrite with procedural box UVs!)
    bpy.context.scene["_fm_foundry_detail_baked"] = True

    # Render side-by-side Cycles verification PNG (Real Photo | Front | Alt 3/4)
    os.makedirs(os.path.dirname(cfg["compare_png"]), exist_ok=True)
    render_verification_views(
        sku=cfg["sku"],
        ref_photo_path=cfg["ref_photo"],
        out_compare_path=cfg["compare_png"],
        front_az_deg=0.0,
        front_elev_deg=float(cfg.get("front_elev_deg", 7.0)),
        alt_az_deg=38.0,
        alt_elev_deg=18.0,
        samples=24,
        res=480,
    )

    # Export exact catalog-scale Draco + WebP GLB
    # Sanity-guard: if catalog height includes unphotographed candles (e.g. G160 low tray), prevent unrealistic >2.2x width overhang!
    export_dims = dict(cfg["dims_cm"])
    if not bool(cfg.get("is_wall", False)):
        bx = max(maxs[0] - mins[0], 1e-5)
        bz = max(maxs[2] - mins[2], 1e-5)
        cat_h = float(export_dims.get("height") or 20.0)
        cat_w = float(export_dims.get("width") or 15.0)
        pred_w = cat_h * (bx / bz)
        if pred_w > max(cat_w * 2.2, 42.0) and bx > bz * 1.4:
            export_dims["height"] = round(cat_w * (bz / bx), 2)
            print(f"Scale guard [{cfg['fname']}]: low horizontal object — fitting width={cat_w}cm -> height={export_dims['height']}cm (avoiding {pred_w:.1f}cm overhang)")

    os.makedirs(os.path.dirname(cfg["out_glb"]), exist_ok=True)
    normalize_and_export_glb(
        out_glb_path=cfg["out_glb"],
        dims_cm=export_dims,
        preserve_aspect=True,
        is_wall=bool(cfg.get("is_wall", False)),
    )


if __name__ == "__main__":
    main()
