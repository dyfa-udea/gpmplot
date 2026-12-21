"""Default output language of the Demo gallery, and its command entry point."""

import json
import os
import subprocess
import sys
import unittest

from demo_cases import demo_gallery


class EnglishOutput(unittest.TestCase):
    def test_module_entry_point_runs(self):
        environment = dict(os.environ, MPLBACKEND="Agg")
        result = subprocess.run([sys.executable, "-m", "gpmplot.demo.figure", "--help"],
                                env=environment, check=True, capture_output=True, text=True)
        self.assertIn("--out", result.stdout)

    def test_demo_figure_and_companion_names_are_english(self):
        directory = demo_gallery()
        files = {path.name for path in directory.iterdir()}
        self.assertIn("manifest.json", files)
        self.assertIn("profiles", files)
        self.assertIn("facies", files)
        self.assertIn("density", files)
        main = json.loads((directory / "profiles" / "demo" /
                           "profile_manifest.json").read_text(encoding="utf-8"))
        density = json.loads((directory / "density" /
                              "profile_manifest.json").read_text(encoding="utf-8"))
        groups = json.loads((directory / "groups" /
                             "profile_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(main["facies_thresholds_applied"])
        self.assertEqual(main["presentation"], density["presentation"])
        self.assertEqual(main["presentation"], groups["presentation"])
        self.assertEqual(main["style"]["frame"], density["style"]["frame"])
        assignments = json.loads((directory / "profiles" / "demo" /
                                  "facies_by_id.json").read_text(encoding="utf-8"))
        self.assertEqual(assignments["facies_count"], 4)
        svg = (directory / "profiles" / "demo" /
               "Demo_Demo_layout.svg").read_text(encoding="utf-8")
        for expected in ("Demo", "Hardness", "Expansion", "focal %"):
            self.assertIn(expected, svg)


if __name__ == "__main__":
    unittest.main()
