"""Ternary ticks must state real values, and marker area must keep the group sum.

All records come from the bundled Demo. Two edited copies provide the cases that
Demo lacks: settings with the same balance, and settings at their lower limits.
"""

import re
import sys
import unittest
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from geopropmap import load_config, plot, read_csv, resolve_style, validate, xy_to_ternary
from geopropmap.axis_scale import AXIS_NAMES, inverse_ternary_focus, ternary_tick_values
from geopropmap.style import DEFAULT_STYLE

DEMO = ROOT / "src" / "geopropmap" / "demo"
AUTO = {name: {"enabled": True} for name in AXIS_NAMES}


def demo(*edited):
    """Load Demo and append copies of its first record with other settings."""
    config, rows = load_config(DEMO / "config.yaml"), read_csv(DEMO / "data.csv")
    names = [spec.name for spec in config.groups[1]]
    for record_id, settings in edited:
        rows.append({**rows[0], "record_id": record_id, **dict(zip(names, settings))})
    return config, rows


class FocalScaleContract(unittest.TestCase):
    def tearDown(self):
        plt.close("all")

    def test_autoscaled_ticks_read_the_actual_shares(self):
        config, rows = demo()
        fig, axes = plot(rows, config, density=False, style={"axis_autoscale": AUTO})
        for panel, ax in zip("AB", axes[:2]):
            fitted, specs = fig.dtpm_axis_scale[panel], config.groups["AB".index(panel)]
            source = {row["record_id"]: row for row in rows}
            for artist, rid in fig.dtpm_artists["points"].items():
                if artist.axes is not ax:
                    continue
                # Read the position against the printed ticks, as a reader does.
                shown = 100 * xy_to_ternary(artist.get_offsets()[0])
                read = [np.interp(shown[j], [0, 100], ternary_tick_values(fitted, j, [0, 100]))
                        for j in range(3)]
                z = np.array([float(source[rid][s.name]) if s.bounds is None else
                              (float(source[rid][s.name]) - s.bounds[0]) / (s.bounds[1] - s.bounds[0])
                              for s in specs])
                np.testing.assert_allclose(read, 100 * z / z.sum(), atol=1e-9)

    def test_earlier_stretched_scale_remains_available(self):
        config, rows = demo()
        fig, axes = plot(rows, config, density=False, style={
            "axis_autoscale": AUTO, "ternary_scale": {"autoscale_method": "affine_closure"}})
        source = {row["record_id"]: row for row in validate(rows, config)["rows"]}
        for artist, rid in fig.dtpm_artists["points"].items():
            if artist.axes is axes[0]:
                original = xy_to_ternary([source[rid]["A_x"], source[rid]["A_y"]])
                np.testing.assert_allclose(inverse_ternary_focus(
                    artist.get_offsets()[0], fig.dtpm_axis_scale["A"]), original, atol=1e-10)
        self.assertTrue(any("(display %)" in text.get_text() for text in axes[0].texts))

    def test_titles_do_not_depend_on_autoscale(self):
        config, rows = demo()
        for style in ({}, {"axis_autoscale": AUTO}):
            fig, axes = plot(rows, config, density=False, style=style)
            self.assertIn("temperature (focal %)", [t.get_text() for t in axes[1].texts])
            self.assertTrue(any("temperature 120–160 °C" in t.get_text() for t in fig.texts))
            self.assertIn("starch (%)", [text.get_text() for text in axes[0].texts])
        fig, axes = plot(rows, config, density=False, style={"ternary_scale": {
            "bounds_visible": False, "transformed_label": "scaled share"}})
        self.assertIn("temperature (scaled share)", [t.get_text() for t in axes[1].texts])
        self.assertFalse(any("120–160" in t.get_text() for t in fig.texts))

    def test_area_separates_records_with_the_same_balance(self):
        config, rows = demo(("MIDDLE", (25, 140, 150)), ("MAXIMUM", (30, 160, 200)))
        fig, axes = plot(rows, config, density=False)
        artists = {rid: artist for artist, rid in fig.dtpm_artists["points"].items()
                   if artist.axes is axes[1]}
        np.testing.assert_allclose(artists["MIDDLE"].get_offsets(), artists["MAXIMUM"].get_offsets())
        low, high = DEFAULT_STYLE["magnitude"]["area_range"]
        base = DEFAULT_STYLE["markers"]["size"]
        self.assertAlmostEqual(artists["MAXIMUM"].get_sizes()[0], base * high)
        self.assertAlmostEqual(artists["MIDDLE"].get_sizes()[0], base * (low + high) / 2)
        sizes = {a.get_sizes()[0] for a in fig.dtpm_artists["points"] if a.axes is axes[0]}
        self.assertEqual(len(sizes), 1)  # ingredients already share one real unit

    def test_record_without_position_is_listed(self):
        config, rows = demo(("LOWEST", (20, 120, 100)))
        for architecture in ("dtpm", "trpm"):
            _, axes = plot(rows, config, density=False, architecture=architecture)
            legend = axes[1].get_legend()
            self.assertIn("LOWEST", " ".join(t.get_text() for t in legend.get_texts()))
            self.assertIsNone(axes[0].get_legend())

    def test_layers_can_be_hidden_and_bad_values_fail(self):
        config, rows = demo()
        fig, axes = plot(rows, config, density=False, style={
            "magnitude": {"visible": False, "legend_visible": False}})
        self.assertIsNone(axes[1].get_legend())
        self.assertEqual(len({a.get_sizes()[0] for a in fig.dtpm_artists["points"]}), 1)
        for bad in ({"magnitude": {"area_range": [2, 1]}}, {"magnitude": {"panels": ["C"]}},
                    {"magnitude": {"legend_fractions": [2]}},
                    {"ternary_scale": {"autoscale_method": "x"}},
                    {"ternary_scale": {"tick_format": "zz"}}):
            with self.assertRaises(ValueError):
                resolve_style(bad)

    def test_one_repeated_composition_keeps_a_finite_window(self):
        config, rows = demo()
        fig, _ = plot(rows[:1], config, density=False, style={"axis_autoscale": AUTO})
        self.assertAlmostEqual(1 - sum(fig.dtpm_axis_scale["A"]["lower"]), .02, places=6)

    def test_every_setting_is_documented(self):
        text = (ROOT / "PARAMETERS.md").read_text(encoding="utf-8")
        for block in ("ternary_scale", "magnitude"):
            for key in DEFAULT_STYLE[block]:
                self.assertTrue(re.search(rf"`{block}\.{key}`", text), f"{block}.{key}")


if __name__ == "__main__":
    unittest.main()
