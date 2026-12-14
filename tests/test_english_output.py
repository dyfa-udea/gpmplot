"""End-to-end check of the packaged example's default output language."""

import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PACKAGE_SRC = Path(__file__).resolve().parents[1] / "src"


class EnglishOutput(unittest.TestCase):
    def test_demo_figure_and_companion_names_are_english(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = dict(os.environ, MPLBACKEND="Agg",
                               PYTHONPATH=str(PACKAGE_SRC))
            subprocess.run(
                [sys.executable, "-m", "geopropmap.demo.figure", "--out", directory],
                env=environment, check=True, capture_output=True, text=True)
            files = {path.name for path in Path(directory).iterdir()}
            self.assertIn("manifest.json", files)
            self.assertIn("profiles", files)
            self.assertIn("facies", files)
            self.assertIn("density", files)
            main = json.loads((Path(directory) / "profiles" / "demo" /
                               "profile_manifest.json").read_text(encoding="utf-8"))
            density = json.loads((Path(directory) / "density" /
                                  "profile_manifest.json").read_text(encoding="utf-8"))
            groups = json.loads((Path(directory) / "groups" /
                                 "profile_manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(main["facies_thresholds_applied"])
            self.assertEqual(main["presentation"], density["presentation"])
            self.assertEqual(main["presentation"], groups["presentation"])
            self.assertEqual(main["style"]["frame"], density["style"]["frame"])
            assignments = json.loads((Path(directory) / "profiles" / "demo" /
                                      "facies_by_id.json").read_text(encoding="utf-8"))
            self.assertEqual(assignments["facies_count"], 4)
            svg = (Path(directory) / "profiles" / "demo" /
                   "Demo_Demo_layout.svg").read_text(encoding="utf-8")
            for expected in ("Demo", "Hardness", "Expansion", "focal %"):
                self.assertIn(expected, svg)
            for forbidden in ("Humedad", "Dureza", "Óptimo", "foco %", "corridas"):
                self.assertNotIn(forbidden, svg)


if __name__ == "__main__":
    unittest.main()
