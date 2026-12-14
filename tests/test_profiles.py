"""Named visual profiles preserve the scientific coordinates."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from geopropmap import (DEFAULT_PROFILE, PROFILE_NAMES, load_config,
                     read_csv, render_profile, resolve_profile)


CASE = Path(__file__).resolve().parents[1] / "src" / "geopropmap" / "demo"


class ProfileContract(unittest.TestCase):
    def test_all_profiles_keep_demo_legend_near_diagram(self):
        for name in PROFILE_NAMES:
            style, _ = resolve_profile(name)
            self.assertEqual(style["legend"]["location"], "upper left")
            self.assertEqual(style["legend"]["anchor"], [0.61, 0.82])

    def test_five_profiles_have_distinct_visual_configurations(self):
        self.assertEqual(DEFAULT_PROFILE, "demo")
        self.assertEqual(len(PROFILE_NAMES), 5)
        signatures = set()
        for name in PROFILE_NAMES:
            style, presentation = resolve_profile(name)
            signatures.add((style["frame"]["grid"],
                            style["markers"]["panels"]["A"]["color"],
                            presentation["export_dpi"]))
        self.assertEqual(len(signatures), 5)
        palettes = [tuple(resolve_profile(name)[0]["facies"]["colors"])
                    for name in PROFILE_NAMES]
        self.assertEqual(len(set(palettes)), 5)
        self.assertEqual(tuple(resolve_profile("demo")[0]["facies"]["colors"]),
                         ("#6c9f8b", "#256d59", "#dfa57f", "#aa5837"))
        with self.assertRaisesRegex(ValueError, "Unknown profile"):
            resolve_profile("not_a_profile")

    def test_profile_copies_cannot_overwrite_saved_definition(self):
        style, presentation = resolve_profile("journal")
        style["frame"]["grid"] = "red"
        presentation["export_dpi"] = 1
        fresh_style, fresh_presentation = resolve_profile("journal")
        self.assertNotEqual(fresh_style["frame"]["grid"], "red")
        self.assertEqual(fresh_presentation["export_dpi"], 300)
        with self.assertRaises(TypeError):
            resolve_profile("journal", style={"frame": {"grid": "red"}})

    def test_missing_or_modified_bundled_source_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            with patch("geopropmap.profiles._DEMO", source):
                with self.assertRaisesRegex(ValueError, "missing"):
                    resolve_profile("demo")
                (source / "style.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "integrity"):
                    resolve_profile("demo")

    def test_profile_changes_figure_but_not_coordinates(self):
        config = load_config(CASE / "config.yaml")
        rows = read_csv(CASE / "data.csv")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("demo", "grayscale"):
                render_profile(rows, config, root / name, "Demo", profile=name)
            self.assertEqual((root / "demo" / "coordinates.csv").read_bytes(),
                             (root / "grayscale" / "coordinates.csv").read_bytes())
            self.assertNotEqual((root / "demo" / "Demo_Demo_layout.png").read_bytes(),
                                (root / "grayscale" / "Demo_grayscale.png").read_bytes())


if __name__ == "__main__":
    unittest.main()
