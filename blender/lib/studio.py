"""
Studio Cycles Verification Renderer & Side-by-Side Comparison Sheet Generator.

Renders each Blender sculpture on a clean white photography sweep matching
frank-meisler.com's catalog studio lighting, then composites:
  [ REAL PHOTO | BLENDER FRONT MATCH | BLENDER 3/4 OR BACK ]
so every visible defect can be caught and fixed in a tight verify-fix loop.
"""

import math
import os
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont
from blender.lib.exporter import apply_foundry_surface_detail

FONT_SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def get_scene_bounds(objs=None):
    """Compute world-space axis-aligned bounding box of all mesh objects."""
    if objs is None:
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.startswith("_Studio")]
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    bpy.context.view_layer.update()
    for o in objs:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def _setup_studio_lights_and_world(center, radius):
    scene = bpy.context.scene
    # Bright neutral studio environment for crisp silver/gold/bronze reflections!
    world = bpy.data.worlds.new("_StudioWorld")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    # Rich jewelry-photography studio light-tent (alternating crisp white softboxes & dark studio flags
    # so silver, 24k gold, bronze, and black granite show authentic high-contrast museum reflections!)
    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (0.04, 0.04, 0.045, 1.0)
    elems[1].position = 0.30
    elems[1].color = (0.14, 0.135, 0.13, 1.0)
    e2 = ramp.color_ramp.elements.new(0.46)
    e2.color = (0.68, 0.66, 0.63, 1.0)
    e3 = ramp.color_ramp.elements.new(0.58)
    e3.color = (0.09, 0.088, 0.085, 1.0)
    e4 = ramp.color_ramp.elements.new(0.76)
    e4.color = (0.92, 0.90, 0.86, 1.0)
    e5 = ramp.color_ramp.elements.new(0.92)
    e5.color = (0.28, 0.27, 0.26, 1.0)

    bg_refl = nt.nodes.new("ShaderNodeBackground")
    bg_refl.inputs["Strength"].default_value = 0.88

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(tex_co.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg_refl.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_refl.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    studio_objs = []

    # Subtle shadow-catcher white studio floor at Z=0
    bpy.ops.mesh.primitive_plane_add(size=radius * 18, location=(center.x, center.y, -0.0002))
    floor = bpy.context.active_object
    floor.name = "_StudioFloor"
    floor.is_shadow_catcher = True
    studio_objs.append(floor)

    # 3-point luxury jewelry studio softboxes (balanced contrast — rich shadows, gleaming metallic ridges)
    lights_spec = [
        ("_StudioKey", (center.x - radius * 2.4, center.y - radius * 2.4, center.z + radius * 2.8), radius * 1.9, 16.0 * (radius ** 2) * 16.0, (1.0, 0.97, 0.92)),
        ("_StudioFill", (center.x + radius * 3.0, center.y - radius * 1.8, center.z + radius * 1.1), radius * 2.0, 7.5 * (radius ** 2) * 16.0, (0.94, 0.97, 1.0)),
        ("_StudioRim", (center.x + radius * 0.6, center.y + radius * 2.8, center.z + radius * 2.8), radius * 1.6, 14.0 * (radius ** 2) * 16.0, (1.0, 0.96, 0.88)),
    ]
    for lname, loc, size, energy, col in lights_spec:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = max(energy, 0.6)
        ldata.size = max(size, 0.12)
        ldata.color = col
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = Vector(loc)
        direction = center - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lobj)
        studio_objs.append(lobj)

    return studio_objs


def render_verification_views(sku, ref_photo_path, out_compare_path,
                              front_az_deg=0.0, front_elev_deg=11.0,
                              alt_az_deg=35.0, alt_elev_deg=18.0,
                              samples=32, res=512, dist_mult=2.55):
    """
    Render Front (matching reference angle) and Alternate (3/4 or Back) views in Cycles,
    clean up temporary studio objects, and composite a labeled 3-panel comparison PNG.
    """
    apply_foundry_surface_detail()
    scene = bpy.context.scene
    mins, maxs = get_scene_bounds()
    center = (mins + maxs) * 0.5
    size = maxs - mins
    radius = max(size.x, size.y, size.z) * 0.5
    if radius < 1e-4:
        radius = 0.1

    studio_objs = _setup_studio_lights_and_world(center, radius)

    cam_data = bpy.data.cameras.new("_StudioCam")
    cam_data.lens = 68.0  # Telephoto product photography lens (matches frank-meisler.com minimal distortion)
    cam_data.clip_start = 0.005
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("_StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    studio_objs.append(cam_obj)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    tmp_front = out_compare_path.replace(".png", "_front.png")
    tmp_alt = out_compare_path.replace(".png", "_alt.png")

    def _shoot(az_deg, elev_deg, filepath):
        az = math.radians(az_deg)
        el = math.radians(elev_deg)
        # Camera distance computed from vertical/horizontal span and 68mm lens (~29.6 deg FOV)
        half_fov = math.atan(18.0 / cam_data.lens)
        dist = (radius / math.tan(half_fov)) * (dist_mult / 2.2)
        cam_obj.location = Vector((
            center.x + math.sin(az) * math.cos(el) * dist,
            center.y - math.cos(az) * math.cos(el) * dist,
            center.z + math.sin(el) * dist,
        ))
        direction = center - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = filepath
        bpy.ops.render.render(write_still=True)

    _shoot(front_az_deg, front_elev_deg, tmp_front)
    _shoot(alt_az_deg, alt_elev_deg, tmp_alt)

    # Remove all temporary studio lights/camera/floor before GLB export!
    for o in studio_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    if scene.world and scene.world.name == "_StudioWorld":
        w = scene.world
        scene.world = None
        bpy.data.worlds.remove(w)

    # Composite 3-panel side-by-side comparison PNG
    def _fit_panel(path):
        im = Image.open(path).convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        rgb = bg.convert("RGB")
        rgb.thumbnail((res, res), Image.LANCZOS)
        panel = Image.new("RGB", (res, res), (255, 255, 255))
        panel.paste(rgb, ((res - rgb.width) // 2, (res - rgb.height) // 2))
        return panel

    p_ref = _fit_panel(ref_photo_path) if (ref_photo_path and os.path.exists(ref_photo_path)) else Image.new("RGB", (res, res), (240, 240, 240))
    p_front = _fit_panel(tmp_front)
    p_alt = _fit_panel(tmp_alt)

    banner_h = 34
    out = Image.new("RGB", (res * 3 + 8, res + banner_h), (235, 235, 235))
    out.paste(p_ref, (0, banner_h))
    out.paste(p_front, (res + 4, banner_h))
    out.paste(p_alt, (res * 2 + 8, banner_h))

    draw = ImageDraw.Draw(out)
    font = ImageFont.truetype(FONT_SANS_BOLD, 18)
    labels = [
        (0, f"REAL PHOTO: {sku}"),
        (res + 4, f"BLENDER FRONT ({front_az_deg:+.0f}°, {front_elev_deg:+.0f}°)"),
        (res * 2 + 8, f"BLENDER ALT ({alt_az_deg:+.0f}°, {alt_elev_deg:+.0f}°)"),
    ]
    for lx, txt in labels:
        draw.rectangle([lx, 0, lx + res, banner_h], fill=(24, 24, 28))
        draw.text((lx + 12, 7), txt, fill=(235, 210, 145), font=font)

    os.makedirs(os.path.dirname(out_compare_path), exist_ok=True)
    out.save(out_compare_path, "PNG")
    for p in (tmp_front, tmp_alt):
        if os.path.exists(p):
            os.remove(p)
    return out_compare_path
