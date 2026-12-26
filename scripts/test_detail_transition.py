"""Offline regression tests for the pixel checks in check_detail_transition.py."""

import unittest

import numpy as np
from check_detail_transition import failures, measure


class FixedCameraChecks(unittest.TestCase):
    def setUp(self):
        # Opposite directions expose both signed arithmetic and per-channel errors.
        self.phases = [0] + [i / 16 for i in range(17)] + [1]
        self.weights = [v * v * (3 - 2 * v) for v in self.phases]
        self.images = [
            np.array(
                [[[10 + int(w * 160), 230 - int(w * 120), 0], [200, 20, 140]]],
                dtype=np.uint8,
            )
            for w in self.weights
        ]

    def inspect(self):
        return failures(measure(self.images, self.weights, self.phases))

    def test_one_level_rounding(self):
        self.images[3][0, 0, 2] = 1
        self.assertEqual(self.inspect(), [])

    def test_in_range_flash(self):
        self.images[2][0, 0, 0] = 150
        self.assertEqual(self.inspect(), ["pixels depart from recorded blend"])

    def test_flicker(self):
        self.images[-2][0, 0, 1] = 122
        self.assertIn("unstable high detail", self.inspect())

    def test_out_of_range(self):
        self.images[2][0, 0, 0] = 255
        self.assertIn("out of endpoint range", self.inspect())

    def test_missing_or_repeated(self):
        self.images = [self.images[0]] * len(self.weights)
        self.assertIn("no visible endpoint change", self.inspect())
        self.images.pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.inspect()

    def test_blank(self):
        self.images[3].fill(0)
        with self.assertRaisesRegex(ValueError, "blank"):
            self.inspect()

    def test_invalid_weights(self):
        for mid in ([1, 0], [0, 1], [np.nan, 0.75], [0.5, 0.3]):
            with self.subTest(mid=mid), self.assertRaises(ValueError):
                self.weights[2:4] = mid
                self.inspect()

    def test_coloured_blank(self):
        self.images[3][:] = [145, 211, 70]
        with self.assertRaisesRegex(ValueError, "blank"):
            self.inspect()

    def test_shortcut(self):
        self.weights = [0, 0, 0.005, 1, 1]
        self.phases = [0, 0, 0.041, 1, 1]
        self.images = self.images[:5]
        with self.assertRaisesRegex(ValueError, "skipped"):
            self.inspect()

    def test_wrong_weight(self):
        self.weights[4] += 0.002
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.inspect()

    def test_missing_hold(self):
        self.weights[-2] = 0.99
        with self.assertRaisesRegex(ValueError, "hold"):
            self.inspect()


if __name__ == "__main__":
    unittest.main()
