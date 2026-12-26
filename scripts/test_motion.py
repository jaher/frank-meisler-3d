"""Offline tests for rendered motion frame integrity."""

import unittest

import numpy as np
from check_motion import check_image, check_sequence, check_zoom


class ClipTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for i in range(27):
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
                    "pending": 0,
                    "pomSteps": 64,
                    "streamTick": i * 45,
                }
            )

    def test_continuity(self):
        self.assertEqual(check_sequence(self.rows, 20, 2)["final_active"], [])
        self.assertEqual(check_sequence(self.rows, 20, 2)["extra_frames"], 1)

    def test_orbit_zoom(self):
        def rows(*angles):
            return [
                {"camera": [0] * 21 + [1 / np.tan(np.deg2rad(a / 2))] + [0] * 10}
                for a in angles
            ]

        check_zoom(rows(92, 92, 87, 85, 85))
        check_zoom(rows(54, 37, 9, 7))
        for angles in [(54, 71, 85), (91, 84, 85), (85, 85), (90, np.nan)]:
            with self.subTest(angles=angles), self.assertRaises(ValueError):
                check_zoom(rows(*angles))

    def test_fast_capture_waits_for_deferred_load(self):
        rows = self.rows[:23]
        for i in range(23, 190):
            rows.append(
                dict(
                    self.rows[-1],
                    index=i,
                    elapsed=990 + (i - 22) * 30,
                    streamTick=990 + (i - 22) * 30,
                    pending=int(i < 186),
                )
            )
        with self.assertRaisesRegex(ValueError, "final hold"):
            check_sequence(rows[:122], 20, 2)
        self.assertEqual(check_sequence(rows, 20, 2)["extra_frames"], 164)
        with self.assertRaisesRegex(ValueError, "incomplete capture"):
            check_sequence(rows * 2, 20, 2)

    def test_quiet_hold(self):
        for key, value in [("pending", 1), ("waiting", ["y"]), ("levels", "10")]:
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "final hold"),
            ):
                rows = self.rows.copy()
                rows[-4] = {**rows[-4], key: value}
                check_sequence(rows, 20, 2)
        self.rows[-1].update(active=["y"], phase=0, waiting=["x"])
        with self.assertRaisesRegex(ValueError, "final hold"):
            check_sequence(self.rows, 20, 2)

    def test_stale_endpoint(self):
        for row in self.rows[-4:]:
            row["streamTick"] = self.rows[-5]["streamTick"]
        with self.assertRaisesRegex(ValueError, "no stream tick"):
            check_sequence(self.rows, 20, 2)

    def test_late_blend(self):
        # Start a new group at the former end of the clip, then settle.
        self.rows[-1].update(active=["y"], phase=0)
        for i in range(1, 20):
            row = dict(
                self.rows[-1],
                streamTick=45 * (i + 26),
                index=i + 26,
                elapsed=45 * (i + 26),
                before=["y"] if i <= 15 else [],
                active=["y"] if i < 15 else [],
                phase=min(i / 15, 1),
            )
            self.rows.append(row)
        report = check_sequence(self.rows, 20, 2)
        self.assertEqual(report["extra_frames"], 20)
        self.assertEqual(report["final_hold_peaks"], [10, 10, 10])
        with self.assertRaisesRegex(ValueError, "final hold"):
            check_sequence(self.rows[:-1], 20, 2)

    def test_faults(self):
        for i, key, value in [
            (6, "pomSteps", 32),
            (7, "pomSteps", None),
            (2, "streamTick", 0),
            (4, "streamTick", np.inf),
            (6, "pending", -1),
            (2, "pending", False),
            (1, "pending", None),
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
