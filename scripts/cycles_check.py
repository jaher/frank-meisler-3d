"""Check GLB geometry and material response in Blender Cycles independently of the web shaders.

Run python scripts/cycles_check.py OUTPUT models/room/SKU.glb [...]. Requires
Blender, DracoPy, numpy and Pillow. Decoded intermediates go in a temp directory.
Use --samples 96 for review frames. Use separate output folders for detail levels.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def vertex_width(accessor):
    components = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    sizes = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    return components[accessor["type"]] * sizes[accessor["componentType"]]


def aligned_vertices(data, width):
    """Pad decoded vertex rows to a four-byte boundary, preserving their type."""
    padding = -width % 4
    if not padding:
        return data, {}
    stride = width + padding
    result = bytearray(len(data) // width * stride)
    for channel in range(width):
        result[channel::stride] = data[channel::width]
    return result, {"byteStride": stride}


def copy_external_attributes(doc, buf, blob, outputs, indices):
    """Preserve vertex data that was stored outside the Draco bitstream."""
    copied = {}
    for i in sorted(indices):
        accessor = doc["accessors"][i]
        if "sparse" in accessor or "bufferView" not in accessor:
            raise ValueError(f"Expected a dense external vertex accessor at index {i}")
        source = accessor["bufferView"]
        if not 0 <= source < len(doc["bufferViews"]):
            raise ValueError(f"Invalid external buffer view {source}")
        view = doc["bufferViews"][source]
        size = vertex_width(accessor)
        stride = view.get("byteStride", size)
        offset = accessor.get("byteOffset", 0)
        count = accessor["count"]
        if (
            count < 1
            or offset < 0
            or offset % 4
            or stride > 252
            or view.get("byteOffset", 0) % 4
            or stride < size
            or stride % 4
            or offset + (count - 1) * stride + size > view["byteLength"]
        ):
            raise ValueError(f"Invalid external vertex layout at index {i}")
        if source not in copied:
            start = view.get("byteOffset", 0)
            end = start + view["byteLength"]
            if view["buffer"] != 0 or not 0 <= start <= end <= len(buf):
                raise ValueError(f"Invalid external buffer view {source}")
            # Keep interleaved streams, accessor offsets and normalized
            # integer attributes intact. Their order follows decoded vertices.
            copied[source] = len(outputs)
            outputs.append({**view, "byteOffset": len(blob)})
            blob.extend(buf[start:end])
            blob.extend(bytes(-len(blob) % 4))
        accessor["bufferView"] = copied[source]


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

    def append(i, a, *, indices=False):
        t = j["accessors"][i]
        converted = a.astype(
            {
                5120: "i1",
                5121: "u1",
                5122: "<i2",
                5123: "<u2",
                5125: "<u4",
                5126: "<f4",
            }[t["componentType"]]
        )
        # Source extrema may describe the pre-quantized mesh. The temporary
        # glTF must bound the values actually decoded from the bitstream.
        if "min" in t or "max" in t:
            elements = converted.reshape(len(a), -1)
            t["min"] = elements.min(axis=0).tolist()
            t["max"] = elements.max(axis=0).tolist()
        data = converted.tobytes()
        layout = {}
        if not indices:
            data, layout = aligned_vertices(data, vertex_width(t))
        t.update(bufferView=len(outputs), byteOffset=0, count=len(a))
        outputs.append(
            {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), **layout}
        )
        blob.extend(data)
        blob.extend(bytes(-len(blob) % 4))

    external = set()
    for mesh in j["meshes"]:
        for p in mesh["primitives"]:
            draco = p.pop("extensions")["KHR_draco_mesh_compression"]
            m = DracoPy.decode(view(draco["bufferView"]))
            append(p["indices"], m.faces.ravel(), indices=True)
            for key, i in p["attributes"].items():
                if key not in draco["attributes"]:
                    if j["accessors"][i]["count"] != len(m.points):
                        raise ValueError(
                            f"{path}: {key} count disagrees with decoded mesh"
                        )
                    external.add(i)
                    continue
                a = m.get_attribute_by_unique_id(draco["attributes"][key])["data"]
                append(i, a)
    copy_external_attributes(j, buf, blob, outputs, external)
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
    j["buffers"] = [{"uri": "mesh.bin", "byteLength": len(blob)}]
    j["bufferViews"] = outputs
    (directory / "mesh.bin").write_bytes(blob)
    (directory / "model.gltf").write_text(json.dumps(j))


def legacy_specular(extensions):
    """Map neutral, untextured dielectric reflectance to Principled v1."""
    spec = extensions.get("KHR_materials_specular", {})
    if not spec and "KHR_materials_ior" not in extensions:
        return None
    if set(spec) - {"specularFactor"} or any(
        key in extensions
        for key in ("KHR_materials_transmission", "KHR_materials_unlit")
    ):
        return None
    ior = extensions.get("KHR_materials_ior", {}).get("ior", 1.5)
    if ior < 1:
        return None
    f0 = ((ior - 1) / (ior + 1)) ** 2
    level = f0 * spec.get("specularFactor", 1.0) / 0.08
    return level if level <= 1 else None


def restore_reflectance(materials, definitions):
    # The 3.4 importer can ignore specularFactor and attach a generated
    # tint texture even for a scalar neutral dielectric. Limit the correction
    # to unique names and the single Principled node used by this importer.
    names = [m.get("name") for m in definitions]
    for name, definition in zip(names, definitions):
        value = legacy_specular(definition.get("extensions", {}))
        if value is None or not name or names.count(name) != 1:
            continue
        material = materials.get(name)
        if not material or not material.use_nodes:
            continue
        tree = material.node_tree
        nodes = [n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"]
        if len(nodes) != 1:
            continue
        for key, number in [("Specular", value), ("Specular Tint", 0.0)]:
            socket = nodes[0].inputs[key]
            for link in list(socket.links):
                tree.links.remove(link)
            socket.default_value = number


def render(src, dst, samples):
    import json

    import bpy
    import numpy as np

    # Blender 3.4's glTF importer expects the NumPy alias removed in 1.24.
    if "bool" not in vars(np):
        np.bool = np.bool_
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    if bpy.app.version[:2] == (3, 4):
        restore_reflectance(
            bpy.data.materials, json.loads(src.read_text()).get("materials", [])
        )
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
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
        src, dst, *params = sys.argv[sys.argv.index("--") + 1 :]
        render(Path(src), Path(dst), int(params[0]) if params else 12)
    else:
        import argparse
        import subprocess
        import tempfile

        from PIL import Image

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--samples", type=int, default=12)
        parser.add_argument("output", type=Path)
        parser.add_argument("models", nargs="+", type=Path)
        args = parser.parse_args()
        if args.samples < 1:
            parser.error("Sample count must be positive")
        if len({p.stem for p in args.models}) != len(args.models):
            parser.error("Use separate output folders for models with the same name")
        out = args.output.resolve()
        out.mkdir(parents=True, exist_ok=True)
        for path in args.models:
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
                        str(args.samples),
                    ],
                    check=True,
                )
                with Image.open(dst) as im:
                    box = im.getbbox()
                    if not box or min(box[:2]) <= 1 or max(box[2:]) >= 719:
                        raise RuntimeError(f"Missing or clipped render {dst}")
