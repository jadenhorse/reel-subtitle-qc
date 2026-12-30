"""The standalone distribution must work without an installed package or model."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts/build-standalone.py"


class StandaloneTests(unittest.TestCase):
    def test_portable_and_reproducible(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p, q = root / "ReelQC.pyz", root / "other.pyz"
            for out in (p, q):
                result = subprocess.run([sys.executable, str(BUILD), "--out", str(out)],
                                        cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(p.read_bytes(), q.read_bytes())
            with zipfile.ZipFile(p) as z:
                files = z.namelist()
                self.assertIn("__main__.py", files)
                self.assertIn("LICENSE", files)
                self.assertIn("reelqc/cli.py", files)
                self.assertFalse(any(".models" in x or "__pycache__" in x for x in files))
            env = dict(os.environ)
            env.pop("PYTHONPATH", None)
            for args in (["--version"], ["demo", "--out", "demo"], ["radar-market", "--out", "market.json"]):
                result = subprocess.run([sys.executable, "-I", str(p), *args],
                                        cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            result = json.loads((root / "demo/report/report.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "HOLD")
            self.assertEqual(result["summary"]["present_tracks"], 11)
            self.assertEqual(json.loads((root / "market.json").read_text(encoding="utf-8"))["observations"], 8)
            original = p.read_bytes()
            result = subprocess.run([sys.executable, str(BUILD), "--out", str(p)],
                                    cwd=root, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(p.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
