"""Test the sampling comparison without a graphics context."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import numpy as np
from check_stable_edges import compare, residuals


class EdgeMetrics(TestCase):
    def test_camera_motion_alone_is_not_interference(self):
        control = np.arange(60, dtype=np.uint8).reshape(5, 3, 4)
        metrics = residuals(control, control)
        self.assertTrue(all(v == 0 for v in metrics.values()))
        offset = residuals(control + 7, control)
        self.assertEqual(offset["rmse"], 7.0)
        self.assertEqual(offset["error_d2_rms"], 0.0)

    def test_single_flash_and_signed_differences(self):
        control = np.full((5, 8, 10), 255, dtype=np.uint8)
        observed = control.copy()
        observed[2, 3, 1] = 0
        metrics = residuals(observed, control)
        self.assertEqual(metrics["peak"], 510)
        self.assertEqual(metrics["over95"], 3)
        self.assertAlmostEqual(metrics["rmse"], 12.75)

    def test_refuse_empty_or_mismatched_observations(self):
        control = np.zeros((4, 4, 4))
        for sample in [control[:2], control[0]]:
            with self.assertRaises(ValueError):
                residuals(sample, sample)
        with self.assertRaises(ValueError):
            residuals(control, control[:3])
        with (
            TemporaryDirectory() as directory,
            patch("check_stable_edges.cv2.imread", return_value=None),
            self.assertRaisesRegex(ValueError, "missing or blank"),
        ):
            compare(Path(directory))

    def test_refuse_wrong_scale_frozen_and_blank(self):
        rng = np.random.default_rng(11)
        shot = rng.integers(0, 256, (900, 1440), dtype=np.uint8)
        modes = [
            ("blank", "blank"),
            ("shape", "control resolution"),
            ("same", "no effect"),
            ("static", "static control"),
        ]
        for mode, reason in modes:

            def imread(path, flags, mode=mode):
                if mode == "blank":
                    return np.zeros_like(shot)
                if mode == "shape":
                    return shot
                if "dense" in path:
                    return np.tile(shot, (3, 3))
                if "current" in path and mode != "same":
                    return 255 - shot
                return shot

            with self.subTest(mode=mode), patch.object(Path, "stat") as stat:
                stat.return_value.st_size = 123456
                with (
                    patch("check_stable_edges.cv2.imread", side_effect=imread),
                    self.assertRaisesRegex(ValueError, reason),
                ):
                    compare(Path("probe"))


if __name__ == "__main__":
    main()
