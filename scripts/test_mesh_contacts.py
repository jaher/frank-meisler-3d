"""Regression tests for the decoded mesh contact audit."""

import unittest

import numpy as np
from audit_mesh_contacts import analyze, contacts, translation


class ContactsTest(unittest.TestCase):
    def setUp(self):
        self.horizontal = [[-2, -1, 0], [2, -1, 0], [0, 1, 0]]
        self.vertical = [[0, 0, 1], [0, -0.4, -1], [0, 0.4, -1]]

    def report(self, *parts):
        return analyze(
            [
                (
                    np.array(p, dtype=float).reshape(-1, 3),
                    np.arange(len(p) * 3).reshape(-1, 3),
                )
                for p in parts
            ]
        )

    def test_seams_and_reversed_copy(self):
        tile = [[2, -1, 0], [2, 1, 0], [0, 1, 0]]
        stats = self.report([self.horizontal], [tile])
        self.assertEqual(stats["boundary_edges"], 4)
        self.assertEqual(stats["between_primitives"], 0)
        copied = self.report([self.horizontal], [tile, self.horizontal[::-1]])
        self.assertEqual(copied["duplicate_faces"], 1)
        self.assertEqual(copied["overused_edges"], 1)

    def test_pair_ownership_and_original_index(self):
        flat = [[0, 0, 0], [0, 1, 0], [0, 2, 0]]
        stats = self.report([flat, self.horizontal], [self.vertical])
        self.assertEqual(stats["first_pair"], "1 2")
        self.assertEqual(stats["zero_area"], 1)
        self.assertEqual(stats["between_primitives"], 1)
        self.assertEqual(stats["within_primitive"], 0)
        self.assertEqual(
            self.report([self.horizontal, self.vertical])["within_primitive"], 1
        )
        self.assertEqual(self.report([flat])["first_pair"], "")

    def test_partition_matches_unpartitioned(self):
        # Include a pair straddling an axis and many near misses.
        rng = np.random.default_rng(739)
        triangles = rng.normal(size=(128, 1, 3)) + rng.normal(0, 0.27, (128, 3, 3))
        triangles[:2] = [self.horizontal, self.vertical]
        points = triangles.reshape(-1, 3)
        faces = np.arange(len(points)).reshape(-1, 3)
        plain = contacts(points, faces, len(faces))
        self.assertGreater(len(plain), 1)
        self.assertIn([0, 1], plain.tolist())
        np.testing.assert_array_equal(contacts(points, faces, 7), plain)

    def test_translations(self):
        np.testing.assert_equal(translation({}), [0.0, 0.0, 0.0])
        np.testing.assert_equal(
            translation({"translation": [1, -1, 0.25]}), [1, -1, 0.25]
        )
        for t in [[0.0], [[0, 0, 0]], [0, 0, float("inf")], ["0", "1", "2"]]:
            with self.assertRaises(ValueError):
                translation({"translation": t})

    def test_bad_indices_and_nonfinite_input(self):
        for indices in [[0, 1, -1], [0, 1, 3], [0, 1, 1.5]]:
            with self.assertRaises(ValueError):
                analyze([(np.array(self.horizontal), np.array([indices]))])
        with self.assertRaises(ValueError):
            self.report([self.horizontal, [[0, 0, float("nan")]] * 3])


if __name__ == "__main__":
    unittest.main()
