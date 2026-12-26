"""Offline tests for rendered motion frame integrity."""

import unittest

import numpy as np
from check_motion import check_image, check_sequence


class ClipTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for i in range(26):
            t = max(0, min(1, (i - 3) / 19))
            self.rows.append(
                {
                    "index": i,
                    "elapsed": i * 45,
                    "t": t,
                    "camera": [t] * 32,
                    "peak": 10,
                    "levels": "01",
                    "before": ["x"] if 4 <= i <= 18 else [],
                    "active": ["x"] if 3 <= i < 18 else [],
                    "phase": (i - 3) / 15 if 3 <= i < 18 else 1,
                    "waiting": [],
                }
            )

    def test_continuity(self):
        self.assertEqual(check_sequence(self.rows, 20, 2)["final_active"], [])
        self.rows[-1].update(active=["y"], phase=0, waiting=["x"])
        report = check_sequence(self.rows, 20, 2)
        self.assertEqual(report["final_active"], ["y"])
        self.assertEqual(report["final_queue"], ["x"])

    def test_faults(self):
        for i, key, value in [
            (6, "phase", 0.7),
            (1, "t", np.nan),
            (2, "elapsed", 0),
            (1, "elapsed", np.inf),
            (4, "peak", 0),
            (6, "camera", self.rows[5]["camera"]),
            (1, "camera", [1] * 32),
            (3, "phase", 0.5),
            (3, "before", ["x"]),
            (5, "before", []),
            (5, "active", ["z"]),
            (7, "active", ["x", "z"]),
            (5, "levels", "1"),
            (5, "levels", "1x"),
            (9, "index", 10),
            (5, "phase", 0.01),
            (18, "phase", 0.34),
            (18, "phase", np.nan),
        ]:
            with (
                self.subTest(index=i, key=key, value=value),
                self.assertRaises(ValueError),
            ):
                rows = self.rows.copy()
                rows[i] = {**rows[i], key: value}
                check_sequence(rows, 20, 2)
        with self.assertRaises(ValueError):
            check_sequence(self.rows[1:], 20, 2)

    def test_early_finish(self):
        self.rows[7].update(phase=1, active=[])
        with self.assertRaisesRegex(ValueError, "interrupted blend"):
            check_sequence(self.rows, 20, 2)

    def test_uniform_colour(self):
        a = np.full((16, 16, 3), [255, 10, 25], dtype=np.uint8)
        with self.assertRaises(ValueError):
            check_image(a)
        a[:4, :, 1] = 90
        check_image(a)


if __name__ == "__main__":
    unittest.main()
