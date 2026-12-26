"""Exercise the temporary glTF buffer layout without Blender or a GPU."""

import unittest

from cycles_check import aligned_vertices, copy_external_attributes, legacy_specular


class LegacyReflectance(unittest.TestCase):
    def test_specular_strength(self):
        self.assertAlmostEqual(
            legacy_specular({"KHR_materials_specular": {"specularFactor": 0.49}}), 0.245
        )
        self.assertAlmostEqual(
            legacy_specular({"KHR_materials_ior": {"ior": 1.458}}),
            (0.458 / 2.458) ** 2 / 0.08,
        )

    def test_preserve_specialized_materials(self):
        for spec in [
            {"specularTexture": {"index": 2}},
            {"specularColorFactor": [1, 0.7, 0.6]},
        ]:
            self.assertIsNone(legacy_specular({"KHR_materials_specular": spec}))
        self.assertIsNone(legacy_specular({"KHR_materials_ior": {"ior": 2.42}}))
        self.assertIsNone(
            legacy_specular(
                {"KHR_materials_ior": {"ior": 1.4}, "KHR_materials_transmission": {}}
            )
        )


class ExternalAttributes(unittest.TestCase):
    def setUp(self):
        self.doc = {
            "accessors": [
                {
                    "bufferView": 0,
                    "byteOffset": 0,
                    "type": "VEC4",
                    "componentType": 5126,
                    "count": 2,
                },
                {
                    "bufferView": 0,
                    "byteOffset": 16,
                    "normalized": True,
                    "type": "VEC3",
                    "componentType": 5121,
                    "count": 2,
                },
                {"bufferView": 1, "count": 1, "type": "VEC2", "componentType": 5123},
            ],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 8, "byteStride": 20, "byteLength": 40},
                {"buffer": 0, "byteLength": 6},
            ],
        }
        self.buf = bytes(range(48))
        self.blob = bytearray(b"mesh")
        self.views = [{"buffer": 0, "byteOffset": 0, "byteLength": 4}]

    def copy(self, *indices):
        copy_external_attributes(self.doc, self.buf, self.blob, self.views, indices)

    def test_shared_view(self):
        self.copy(1, 0)
        self.assertEqual(self.blob, b"mesh" + self.buf[8:])
        self.assertEqual(len(self.views), 2)
        self.assertEqual(self.views[-1]["byteStride"], 20)
        self.assertEqual(self.views[-1]["byteOffset"], 4)
        a, b, _ = self.doc["accessors"]
        self.assertEqual((a["bufferView"], b["bufferView"]), (1, 1))
        self.assertTrue(b["normalized"])
        self.assertEqual(b["byteOffset"], 16)

    def test_distinct_views_and_alignment(self):
        self.copy(2, 0)
        self.assertEqual(self.blob, b"mesh" + self.buf[8:] + self.buf[:6] + bytes(2))
        self.assertEqual(self.views[-1]["byteLength"], 6)
        self.assertEqual(self.doc["accessors"][2]["bufferView"], 2)

    def test_all_compressed(self):
        self.copy()
        self.assertEqual(len(self.views), 1)
        self.assertEqual(self.blob, b"mesh")

    def test_offset_within_view(self):
        for offset in [-4, 1, 24]:
            with self.subTest(offset=offset):
                self.doc["accessors"][1]["byteOffset"] = offset
                with self.assertRaisesRegex(ValueError, "external vertex layout"):
                    self.copy(1)

    def test_invalid_source_alignment(self):
        for attr, value in [("byteOffset", 9), ("byteStride", 256)]:
            with self.subTest(field=attr):
                self.setUp()
                self.doc["bufferViews"][0][attr] = value
                self.doc["accessors"][0]["count"] = 1
                with self.assertRaisesRegex(ValueError, "external vertex layout"):
                    self.copy(0)

    def test_normalized_rgb_stride(self):
        data, layout = aligned_vertices(b"abcdef", 3)
        self.assertEqual(data, b"abc\0def\0")
        self.assertEqual(layout, {"byteStride": 4})
        self.assertEqual(aligned_vertices(b"abcd", 4), (b"abcd", {}))

    def test_data_must_exist(self):
        self.buf = self.buf[:-1]
        with self.assertRaisesRegex(ValueError, "Invalid external buffer view"):
            self.copy(0)
        del self.doc["accessors"][1]["bufferView"]
        with self.assertRaisesRegex(ValueError, "dense external"):
            self.copy(1)


if __name__ == "__main__":
    unittest.main()
