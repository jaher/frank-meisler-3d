# Geometry checks for all 307 products

The [contact inventory](mesh-contacts.csv) records both detail levels in all 18 rooms. It covers 614 GLBs, 1,900 primitives and 10,159,860 triangles. The SHA-256 digest and byte count identify the exact source of each row. The models match release `394133c1`.

**Start with the 13 products with duplicate faces.** K150 has 30 redundant triangles at each detail level. Inspect both sides of the surface before removing a copy. Check the remaining material, winding, UVs and normals in a moving view. For D090 the high-detail file has 63 reported pairs within primitives and 10 across primitives. It also has 99 boundary edges. These counts describe the deployed pelican and its mount. Private repair experiments have separate results.

| Finding | Files | Distinct products | Total |
| --- | ---: | ---: | ---: |
| Zero-area triangles | 115 | 109 | 5,260 |
| Extra copies of a triangle | 20 | 13 | 161 |
| Edges with one incident face | 541 | 272 | 235,222 |
| Edges with more than two incident faces | 73 | 54 | 3,951 |
| Contact pairs within one primitive | 465 | 270 | 1,554,056 |
| Contact pairs between primitives | 516 | 259 | 356,556 |

## How to interpret the counts

The audit decodes Draco, applies each node's translation and joins exactly equal positions across seams. It excludes zero-area faces before comparing edges and faces. A triangle repeated with reversed winding counts as a duplicate. Each copy beyond the first contributes one. Edge counts include duplicates. Open edges may belong to an intentionally thin surface.

The Open3D test includes point contact and coplanar overlap. It skips pairs sharing any welded vertex, even if the triangles also cross away from that vertex. Fitted surfaces may touch by design. A pair can span separate primitives that use the same material. The audit cannot see nearly coplanar surfaces separated by a gap, a fully enclosed part without surface contact, motion artifacts, or an incorrect material.

The first pair contains zero-based triangle IDs in node array order, then mesh primitive order and decoded triangle order. IDs include the original slots of excluded triangles. Spatial partitions overlap at every split, and results are deduplicated by face ID.

Use the counts to locate potential defects. Confirm visibility in the [gallery frames](../../screenshots/index.html) and [motion review](../../screenshots/20261226T1834Z-motion/README.md), then compare the product against the official photos. A zero count gives no visual clearance.

## Reproduction

The run used DracoPy 2.2.0, NumPy 2.5.5 and Open3D 0.20.0. From the repository root run

```sh
python scripts/test_mesh_contacts.py
python scripts/audit_mesh_contacts.py --jobs 3 --output /tmp/contacts.csv
cmp docs/pbr/mesh-contacts.csv /tmp/contacts.csv
```

The audit uses the repository's flat, translated mesh scenes. It rejects unsupported node transforms and morph targets. It checks the model paths against the [product inventory](current-inventory.csv). Run comparisons against the same asset versions.
