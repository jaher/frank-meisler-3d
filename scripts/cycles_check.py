"""Check GLB geometry and material response in Blender Cycles independently of the web shaders.

Run python scripts/cycles_check.py OUTPUT models/room/SKU.glb [...]. Requires
Blender, DracoPy, numpy and Pillow. Decoded intermediates go in a temp directory.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def decode(path, directory):
    import io
    import json

    import DracoPy
    from audit_base_centering import load_glb
    from PIL import Image

    j, buf = load_glb(path)

    def view(n):
        v = j["bufferViews"][n]
        return buf[v.get("byteOffset", 0) :][: v["byteLength"]]

    blob = bytearray()
    outputs = []

    def append(i, a):
        t = j["accessors"][i]
        data = a.astype(
            {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[t["componentType"]]
        ).tobytes()
        t.update(bufferView=len(outputs), byteOffset=0, count=len(a))
        outputs.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data)))
        blob.extend(data)
        blob.extend(bytes(-len(blob) % 4))

    for mesh in j["meshes"]:
        for p in mesh["primitives"]:
            draco = p.pop("extensions")["KHR_draco_mesh_compression"]
            m = DracoPy.decode(view(draco["bufferView"]))
            append(p["indices"], m.faces.ravel())
            for key, i in p["attributes"].items():
                a = m.get_attribute_by_unique_id(draco["attributes"][key])["data"]
                append(i, a)
    for tex in j["textures"]:
        tex["source"] = tex.pop("extensions")["EXT_texture_webp"]["source"]
    for i, img in enumerate(j["images"]):
        name = f"tex_{i}.png"
        Image.open(io.BytesIO(view(img.pop("bufferView")))).save(directory / name)
        img.update(mimeType="image/png", uri=name)
    for field in ("extensionsUsed", "extensionsRequired"):
        j[field] = [
            k
            for k in j[field]
            if k not in ("KHR_draco_mesh_compression", "EXT_texture_webp")
        ]
        if not j[field]:
            del j[field]
    j["buffers"] = [dict(uri="mesh.bin", byteLength=len(blob))]
    j["bufferViews"] = outputs
    (directory / "mesh.bin").write_bytes(blob)
    (directory / "model.gltf").write_text(json.dumps(j))


def render(src, dst):
    import bpy
    import numpy as np

    # Blender 3.4's glTF importer expects the NumPy alias removed in 1.24.
    if "bool" not in vars(np):
        np.bool = np.bool_
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 5
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    env = tree.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(
        str(ROOT / "assets/lighting/studio_small_08_1k.hdr")
    )
    tree.links.new(env.outputs[0], tree.nodes.get("Background").inputs[0])
    corners = [
        o.matrix_world @ Vector(c)
        for o in scene.objects
        if o.type == "MESH"
        for c in o.bound_box
    ]
    minimum = Vector(list(map(min, zip(*corners))))
    maximum = Vector(list(map(max, zip(*corners))))
    center = (minimum + maximum) * 0.5
    size = max(maximum - minimum)
    bpy.ops.object.camera_add(location=center + Vector((0.94, -3.65, 1.0)) * size)
    camera = scene.camera = bpy.context.object
    camera.rotation_euler = (
        (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    camera.data.clip_start = 0.005 * size
    camera.data.lens = 99
    scene.render.filepath = str(dst)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        render(*map(Path, sys.argv[-2:]))
    else:
        import subprocess
        import tempfile

        from PIL import Image

        out = Path(sys.argv[1]).resolve()
        out.mkdir(parents=True, exist_ok=True)
        for path in map(Path, sys.argv[2:]):
            with tempfile.TemporaryDirectory() as temp:
                src = Path(temp)
                decode(path, src)
                dst = out / (path.stem + ".png")
                subprocess.run(
                    [
                        "blender",
                        "-b",
                        "-t",
                        "8",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "--python",
                        __file__,
                        "--",
                        src / "model.gltf",
                        dst,
                    ],
                    check=True,
                )
                with Image.open(dst) as im:
                    box = im.getbbox()
                    if not box or min(box[:2]) <= 1 or max(box[2:]) >= 719:
                        raise RuntimeError(f"Missing or clipped render {dst}")
