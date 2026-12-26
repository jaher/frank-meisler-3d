"""Audit the shipped triangle geometry. No texture, camera or scene sampling.

Run from the repo with DracoPy, Open3D and NumPy. See docs/pbr/mesh-contacts.md
for the distinction between surface contacts, intersections and coincident faces.
"""

import argparse
import csv
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import DracoPy
import numpy as np
from audit_base_centering import load_glb

ROOT = Path(__file__).resolve().parents[1]


def contacts(points, faces, leaf=1400):
    """Find all nonadjacent pairs using Open3D on overlapping spatial subsets."""
    import open3d as o3

    if leaf < 1:
        raise ValueError("leaf must be positive")
    hits = []
    triangles = points[faces]
    lo, hi = triangles.min(1), triangles.max(1)
    center = (lo + hi) / 2
    stack = [np.arange(len(faces))]
    while stack:
        ids = stack.pop()
        if len(ids) < 2:
            continue
        if len(ids) > leaf:
            # An intersecting pair shares a point. On a split plane both
            # halves include that point so the pair stays together in a leaf.
            for axis in np.argsort(-np.ptp(center[ids], axis=0)):
                split = np.median(center[ids, axis])
                left = ids[lo[ids, axis] <= split]
                right = ids[hi[ids, axis] >= split]
                if max(len(left), len(right)) < 0.94 * len(ids):
                    stack.extend((left, right))
                    break
            else:
                left = None
            if left is not None:
                continue
        verts, remap = np.unique(faces[ids], return_inverse=True)
        mesh = o3.geometry.TriangleMesh(
            o3.utility.Vector3dVector(points[verts]),
            o3.utility.Vector3iVector(remap.reshape(-1, 3).astype(np.int32)),
        )
        pairs = np.asarray(mesh.get_self_intersecting_triangles())
        if pairs.size:
            hits.append(ids[pairs])
    if not hits:
        return np.empty((0, 2), dtype=np.int64)
    return np.unique(np.sort(np.concatenate(hits), axis=1), axis=0)


def analyze(parts):
    """Weld exact positions across UV seams. Keep original face IDs and owners."""
    all_points, all_faces, owners = [], [], []
    count = 0
    for i, (points, faces) in enumerate(parts):
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            raise ValueError("Invalid positions")
        if (
            faces.ndim != 2
            or faces.shape[1] != 3
            or not len(faces)
            or faces.dtype.kind not in "iu"
            or faces.max() >= len(points)
            or faces.min() < 0
        ):
            raise ValueError("Invalid triangle indices")
        all_points.append(points)
        all_faces.append(faces.astype(np.int64) + count)
        owners.extend([i] * len(faces))
        count += len(points)
    points, indices = np.unique(np.vstack(all_points), axis=0, return_inverse=True)
    faces = indices.ravel()[np.vstack(all_faces)]
    owners = np.asarray(owners)
    a, b, c = points[faces].transpose(1, 0, 2)
    usable = np.any(np.cross(b - a, c - a) != 0, axis=1)
    ids = np.flatnonzero(usable)
    faces = faces[usable]
    # Shared vertices skip the intersection test by design. Count identical
    # faces separately, including reversed winding and cross-material copies.
    duplicates = len(faces) - len(np.unique(np.sort(faces, axis=1), axis=0))
    edges = faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key = edges.min(1) * len(points) + edges.max(1)
    _, repeats = np.unique(key, return_counts=True)
    hits = ids[contacts(points, faces)]
    internal = owners[hits[:, 0]] == owners[hits[:, 1]]
    return {
        "triangles": len(owners),
        "zero_area": int((~usable).sum()),
        "duplicate_faces": duplicates,
        "boundary_edges": int((repeats == 1).sum()),
        "overused_edges": int((repeats > 2).sum()),
        "within_primitive": int(internal.sum()),
        "between_primitives": int((~internal).sum()),
        "first_pair": " ".join(map(str, hits[0])) if len(hits) else "",
    }


def translation(node):
    value = np.asarray(node.get("translation", [0, 0, 0]))
    if (
        value.shape != (3,)
        or value.dtype.kind not in "ifu"
        or not np.isfinite(value).all()
    ):
        raise ValueError("Expected three finite translation components")
    return value.astype(np.float64)


def audit(item):
    row, lod = item
    name = row["path" if lod == 0 else "low_path"]
    path = ROOT / name
    content = path.read_bytes()
    doc, binary = load_glb(path)
    parts = []
    if sorted(doc["scenes"][doc.get("scene", 0)]["nodes"]) != list(
        range(len(doc["nodes"]))
    ):
        raise ValueError(f"Expected flat scene: {name}")
    for node in doc["nodes"]:
        if set(node) - {"mesh", "name", "translation"}:
            raise ValueError(f"Unsupported transform or child: {name}")
        for p in doc["meshes"][node["mesh"]]["primitives"]:
            if p.get("targets") or p.get("mode", 4) != 4:
                raise ValueError(f"Expected triangles: {name}")
            ext = p["extensions"]["KHR_draco_mesh_compression"]
            index = ext["bufferView"]
            view = doc["bufferViews"][index]
            offset = view.get("byteOffset", 0)
            end = offset + view["byteLength"]
            if view["buffer"] != 0 or not 0 <= offset < end <= len(binary):
                raise ValueError(f"Invalid compressed buffer: {name}")
            mesh = DracoPy.decode(binary[offset:end])
            positions = doc["accessors"][p["attributes"]["POSITION"]]
            indices = doc["accessors"][p["indices"]]
            attr = mesh.get_attribute_by_unique_id(ext["attributes"]["POSITION"])
            if (
                not attr
                or not np.array_equal(attr["data"], mesh.points)
                or mesh.points.shape != (positions["count"], 3)
                or mesh.faces.size != indices["count"]
            ):
                raise ValueError(f"Draco data and glTF accessors disagree: {name}")
            points = mesh.points.astype(np.float64) + translation(node)
            parts.append((points * 1000, mesh.faces))
    if content != path.read_bytes():
        raise ValueError(f"Model changed during audit: {name}")
    result = analyze(parts)
    return dict(
        room=row["room"],
        sku=row["sku"],
        lod=lod,
        path=name,
        bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        primitives=len(parts),
        **result,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "docs/pbr/mesh-contacts.csv"
    )
    args = parser.parse_args()
    with (ROOT / "docs/pbr/current-inventory.csv").open(newline="") as f:
        jobs = [(r, k) for r in csv.DictReader(f) for k in (0, 1)]
    paths = [r["path" if k == 0 else "low_path"] for r, k in jobs]
    files = {
        str(p.relative_to(ROOT))
        for tier in ("models", "models_lod")
        for p in (ROOT / tier).rglob("*.glb")
    }
    if not paths or len(paths) != len(set(paths)) or set(paths) != files:
        raise ValueError("Model inventory is incomplete or duplicated")
    rows = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for row in pool.map(audit, jobs):
            rows.append(row)
            if len(rows) % 20 == 0:
                print(len(rows), row["sku"], flush=True)
    with args.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), args.output)


if __name__ == "__main__":
    main()
