"""Offline tests for private evidence handling and deployed asset references."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class PublicationChecks(unittest.TestCase):
    def run_cmd(self, *cmd, success=True):
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.run_cmd("git", "init", "--quiet")
        (self.root / "scripts").mkdir()
        (self.root / "js").mkdir()
        shutil.copy(Path(__file__).with_name("verify_imports.py"), self.root / "scripts")
        shutil.copy(Path(__file__).resolve().parents[1] / ".gitignore", self.root)
        self.entry = self.root / "js/main.js"
        self.entry.write_text("const ASSET_VERSION = '20261226-01';\n")
        self.run_cmd("git", "add", ".")

    def verify(self, success=True):
        return self.run_cmd(sys.executable, "scripts/verify_imports.py", success=success)

    def test_private_snapshot_and_public_link(self):
        source = self.root / "screenshots/local-reference/old.js"
        source.parent.mkdir(parents=True)
        source.write_text("fetch('./missing.webp?v=20000101-01')")
        self.verify()
        self.entry.write_text(self.entry.read_text() + "fetch('/screenshots/local-reference/old.js')")
        self.assertIn("UNTRACKED", self.verify(False))

    def test_force_added_files(self):
        for rel in ("screenshots/local-reference/photo é.jpg", "screenshots/motion/check.png",
                    "meisler-store-refs/interior.jpg", "other/clip.Mp4", "other/clip.webm",
                    "other/clip.OGV", "other/clip.MpEg", "other/clip.m2ts", "other/clip.3gp"):
            with self.subTest(rel=rel):
                path = self.root / rel
                path.parent.mkdir(exist_ok=True, parents=True)
                path.touch()
                self.run_cmd("git", "check-ignore", "--quiet", rel)
                self.run_cmd("git", "add", "-f", "--", rel)
                self.assertIn("PRIVATE MEDIA: " + rel, self.verify(False))
                self.run_cmd("git", "rm", "--cached", "-q", "--", rel)

    def test_similarly_named_public_gallery(self):
        file = self.root / "screenshots/local-reference-public/index.html"
        file.parent.mkdir(parents=True)
        file.write_text('<img src="./missing.jpg?v=20251226-00">')
        output = self.verify(False)
        self.assertIn("MISSING", output)
        self.assertIn("STALE ASSET_VERSION", output)


if __name__ == "__main__":
    unittest.main()
