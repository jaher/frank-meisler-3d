"""Synthetic fault checks for the mobile focus observer."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from check_focus_budget import check, check_images
from PIL import Image


def trace(case="cold"):
    initial = ["A", "B", "C"]
    first = "B070" if case == "fit" else "SP34"
    target = "B070" if case == "rapid" else first
    rows = []
    for i in range(41):
        active = []
        phase = 1
        if 2 <= i < 18:
            active = initial.copy()
            phase = 0.067 * min(14, max(0, i - 3))
        if 19 <= i < 34:
            active = [target]
            phase = 0.067 * (i - 19)
        rows.append(
            {
                "active": active,
                "phase": phase,
                "pin": active.copy(),
                "size": len(active),
                "keys": active.copy(),
                "gl": 0,
                "vram": 80,
                "pending": 40 if case != "fit" and 4 <= i < 18 else 0,
                "chosen": target,
                "level": 0,
                "chosenlevel": 0,
                "waiting": [],
            }
        )
    # Observations 3 and 4 share the same phase. 5 is the next paint.
    rows[3]["phase"] = 0.067
    uploads = {
        code: {
            "decodedAt": 4,
            "tex": 1,
            "buffers": 2,
            "alreadyBound": 0,
            "textureTransfers": [19] if code == target else [],
            "bufferTransfers": [19, 19] if code == target else [],
        }
        for code in {first, target}
    }
    return {
        "rows": rows,
        "focus": first,
        "version": "test",
        "known": 40 if case == "warm" else 0,
        "profile": {"lowMem": True, "maxFullResSkus": 5, "maxFullResVramBytes": 100},
        "resolved": {"v": case != "rapid", "i": 4},
        "second": {"v": True, "i": 6},
        "upload": uploads[first],
        "uploads": uploads,
    }


class BudgetTest(unittest.TestCase):
    def test_four_sequences(self):
        data = trace("fit")
        for row in data["rows"]:
            row["pending"] = None
        self.assertEqual(check(data, "fit")["pending_upload"], 0)
        for case in ("cold", "fit", "warm", "rapid"):
            with self.subTest(case=case):
                result = check(trace(case), case)
                self.assertEqual((result["start"], result["end"]), (19, 34))

    def test_image_witnesses(self):
        rows = [{"camera": [1], "phase": 0.5} for _ in range(41)]
        with TemporaryDirectory() as temp:
            root = Path(temp)

            def paint(i, value):
                Image.new("RGB", (720, 450), (value,) * 3).save(root / f"trial-{i}.png")

            for i, value in [(17, 10), (19, 10), (26, 55), (34, 100)]:
                paint(i, value)
            self.assertEqual(check_images(root, "trial", rows)["mid_error"], 0)
            for i, value, restore, reason in [
                (17, 14, 10, "jump"),
                (26, 99, 55, "midpoint"),
                (34, 10, 100, "endpoint"),
            ]:
                paint(i, value)
                with self.assertRaisesRegex(ValueError, reason):
                    check_images(root, "trial", rows)
                paint(i, restore)
            rows[21]["camera"] = [2]
            with self.assertRaisesRegex(ValueError, "camera"):
                check_images(root, "trial", rows)

    def test_negative_controls(self):
        trials = [
            ("cold", "exceeds", lambda d: d["rows"][12].update(vram=101)),
            ("cold", "count", lambda d: d["rows"][7].update(size=6)),
            ("cold", "unprotected", lambda d: d["rows"][11]["pin"].pop()),
            ("cold", "unprotected", lambda d: d["rows"][11]["keys"].pop()),
            ("cold", "dropped", lambda d: d["rows"][11].update(active=[], pin=[])),
            ("cold", "phase", lambda d: d["rows"][25].update(phase=0.95)),
            ("cold", "early", lambda d: d["upload"].update(textureTransfers=[5])),
            ("cold", "missing", lambda d: d["upload"].update(bufferTransfers=[19])),
            ("cold", "unsettled", lambda d: d["rows"][-1].update(pending=2)),
            ("warm", "uncharged", lambda d: d.update(known=0)),
            ("fit", "unnecessary", lambda d: d["resolved"].update(i=8)),
            ("rapid", "stale", lambda d: d["upload"].update(textureTransfers=[19])),
            ("rapid", "second", lambda d: d["second"].update(v=False)),
            ("rapid", "missing", lambda d: d["uploads"].pop("B070")),
        ]
        for case, reason, modify in trials:
            with self.subTest(case=case, reason=reason):
                data = trace(case)
                modify(data)
                with self.assertRaisesRegex(ValueError, reason):
                    check(data, case)


if __name__ == "__main__":
    unittest.main()
