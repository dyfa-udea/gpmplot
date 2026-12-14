"""Regression tests for the errors found in the 2026-12-13 code review, on Demo."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from geopropmap import load_config, plot, read_csv, resolve_style
from geopropmap import demo_layout
from geopropmap.profiles import PROFILE_NAMES, resolve_profile

DEMO = ROOT / "src" / "geopropmap" / "demo"


def demo():
    """Load the bundled synthetic records, configuration and facies."""
    return (load_config(DEMO / "config.yaml"), read_csv(DEMO / "data.csv"),
            json.loads((DEMO / "facies.json").read_text(encoding="utf-8")))


class AuditFixes(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def capture(self, **options):
        """Render Demo and return its open figure instead of closing it."""
        config, rows, _ = demo()
        kept = []
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(demo_layout.plt, "close", kept.append):
            demo_layout.render(rows, config, folder, presentation_overrides={
                "export_formats": ["png"], "export_dpi": 40}, **options)
        return kept[-1]

    def test_density_cells_stretch_with_the_rhombus(self):
        stretch = resolve_profile("demo")[1]["diamond_stretch"]
        config, rows, _ = demo()
        for architecture, panels in (("dtpm", [2]), ("trpm", [0, 1, 2])):
            fig = self.capture(density=True, architecture=architecture)
            plain, plain_axes = plot(rows, config, density=True, architecture=architecture,
                                     style=fig.dtpm_style)
            for panel in panels:
                cells = fig.dtpm_artists["axes"][panel].collections[0]
                before = plain_axes[panel].collections[0]
                np.testing.assert_allclose(cells.get_paths()[0].vertices,
                                           before.get_paths()[0].vertices * [1, stretch])
                np.testing.assert_allclose(cells.get_offsets(), before.get_offsets() * [1, stretch])
                # The clip must reach the top vertex of the stretched frame.
                clip = cells.get_clip_path().get_fully_transformed_path().vertices
                frame = fig.dtpm_artists["axes"][panel]
                top = frame.transData.transform(frame.patches[0].get_xy())[:, 1].max()
                self.assertAlmostEqual(clip[:, 1].max(), top, places=6)

    def test_local_cells_also_stretch(self):
        config, rows, _ = demo()
        _, axes = plot(rows, config, density=True, density_geometry="piper")
        cells = axes[2].collections[0]
        before = [path.vertices.copy() for path in cells.get_paths()]
        demo_layout.stretch_rhombus(axes[2], 2, (-2, 2))
        for old, path in zip(before, cells.get_paths()):
            np.testing.assert_allclose(path.vertices, old * [1, 2])

    def test_synthetic_note_is_limited_to_demo(self):
        _, _, facies = demo()
        for case, expected in (("Demo", True), ("PASTA", False)):
            fig = self.capture(case=case, response_facies=facies)
            text = " ".join(item.get_text() for item in fig.texts)
            self.assertEqual("synthetic Demo choices" in text, expected)

    def test_tick_numbers_follow_tick_positions(self):
        fractions = [.1, .3, .6, .9]
        fig = self.capture(style_overrides={"side_axes": {"tick_fractions": fractions}})
        shown = [item.get_text() for item in fig.texts if item.get_visible()]
        scale = fig.dtpm_axis_scale
        for j in range(2):
            low, high = scale["R"]["bounds"][j]
            for f in fractions:
                value = low + (high - low) * (f if j else 1 - f)
                self.assertIn(f"{value:.3g}", shown)
        for j in range(3):
            low, high = scale["A"]["lower"][j], scale["A"]["upper"][j]
            for f in fractions:
                self.assertIn(f"{100 * (low + (high - low) * (1 - f)):.3g}", shown)
        with self.assertRaisesRegex(ValueError, "tick_fractions"):
            self.capture_override()

    def capture_override(self):
        """Ask for tick numbers that could contradict the tick positions."""
        config, rows, _ = demo()
        demo_layout.render(rows, config, "unused", presentation_overrides={
            "triangle_axis_values": [1, 2, 3, 4]})

    def test_numeric_and_padded_ids_link_every_layer(self):
        config, rows, facies = demo()
        numeric = [{**row, "record_id": i} for i, row in enumerate(rows)]
        fig, _ = plot(numeric, config, density=False, selected_ids=[3])
        self.assertIn("3", fig.dtpm_artists["points"].values())
        padded = [{**row, "record_id": f" {row['record_id']} "} for row in rows]
        for options in ({"response_facies": facies}, {"group_by": "scenario"},
                        {"architecture": "trpm", "response_facies": facies}):
            fig, _ = plot(padded, config, density=False, selected_ids=["DEMO-001 "], **options)
            self.assertIn("DEMO-001", fig.dtpm_artists["points"].values())
        self.assertEqual(padded[0]["record_id"], " DEMO-001 ")  # input is not edited

    def test_impossible_style_values_are_named(self):
        for section, key, value in (
                ("frame", "outline_width", -3), ("frame", "panel_titles", "no"),
                ("frame", "grid_levels", "abc"), ("frame", "fills", ["red"]),
                ("frame", "ink", "nocolor"), ("text", "title_size", "big"),
                ("canvas", "figsize", 7), ("markers", "size", None),
                ("markers", "panels", {"A": {"size": -1}}),
                ("density", "colorbar_position", [0, 1]), ("export", "dpi", -5),
                ("side_axes", "tick_fractions", [2]), ("facies", "fill_alpha", 4)):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, f"{section}.*{key}"):
                resolve_style({section: {key: value}})
        for profile in PROFILE_NAMES:
            for architecture in ("dtpm", "trpm", "cmfm"):
                resolve_profile(profile, architecture)

    def test_repeated_exports_are_identical(self):
        config, rows, facies = demo()
        contents = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as folder:
                demo_layout.render(rows, config, folder, "Demo", response_facies=facies)
                contents.append({path.name: path.read_bytes() for path in Path(folder).iterdir()})
        self.assertEqual(set(contents[0]), set(contents[1]))
        self.assertTrue({".svg", ".pdf", ".png"} <= {Path(name).suffix for name in contents[0]})
        for name in contents[0]:
            self.assertEqual(contents[0][name], contents[1][name], name)

    def test_failed_calls_leave_no_open_figure(self):
        config, rows, _ = demo()
        own = plt.figure()
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(demo_layout, "save_figure", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                demo_layout.render(rows, config, folder)
        with self.assertRaises(ValueError):
            plot(rows, config, density=True, density_method="unknown")
        self.assertEqual(plt.get_fignums(), [own.number])


if __name__ == "__main__":
    unittest.main()
