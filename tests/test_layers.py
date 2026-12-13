"""Crossing numbers and optional layers, checked with copies of the Demo records."""

import inspect
import json
import re
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgba

import mpldtpm
from mpldtpm import (DEFAULT_STYLE, crossing_index, describe_crossing, expected_matrix,
                     group_matrix, load_config, load_matrix_config, marginal_bounds,
                     margin_records, plot, read_csv, render_profile, resolve_style,
                     wilson_interval)
from mpldtpm.cli import main
from mpldtpm.points import record_positions

ROOT = Path(__file__).resolve().parents[1]
CASE = Path(mpldtpm.__file__).resolve().parent / "demo"
PNG = {"export_formats": ["png"]}
THREE = {"Class A": ["Class A"], "Class B": ["Class B"], "Class C + D": ["Class C", "Class D"]}


class DemoCase(unittest.TestCase):
    def setUp(self):
        self.rows = read_csv(CASE / "data.csv")
        self.config = load_config(CASE / "config.yaml")
        self.facies = json.loads((CASE / "facies.json").read_text(encoding="utf-8"))
        self.matrices = json.loads((CASE / "matrix_data.json").read_text(encoding="utf-8"))
        self.matrix_config = load_matrix_config(CASE / "matrix_config.yaml")
        for i, row in enumerate(self.rows):
            row.update(hidden=(i % 11) / 10, part=float(row["fiber"]) * (i % 7) / 7,
                       result=("yes", "no", "")[i % 3], source=f"S{i % 5}",
                       batch="one" if i < 3 else "", step=3 - i)
        self.id = self.config.id

    def tearDown(self):
        plt.close("all")

    def positions(self, fig):
        return [{rid: tuple(xy) for rid, (xy, _) in record_positions(fig, ax).items()}
                for ax in fig.dtpm_artists["axes"]]

    def sizes(self, fig, panel=-1):
        return {rid: size for rid, (_, size)
                in record_positions(fig, fig.dtpm_artists["axes"][panel]).items()}


class CrossingNumbers(DemoCase):
    def test_known_matrices(self):
        self.assertAlmostEqual(float(crossing_index(np.diag([.5, .5]))), .5)
        self.assertAlmostEqual(float(crossing_index(np.outer([.2, .8], [.3, .3, .4]))), 0)
        self.assertAlmostEqual(float(crossing_index(np.diag([50, 50]))), .5)  # Any basis.
        np.testing.assert_allclose(expected_matrix(np.diag([.5, .5])), np.full((2, 2), .25))
        found = describe_crossing(np.diag([.5, .5]))
        np.testing.assert_allclose(found["excess"], [[.25, -.25], [-.25, .25]])

    def test_possible_ranges_contain_every_demo_cell_and_are_reached(self):
        for row in self.matrices:
            m = np.array(row["matrix"])
            low, high = marginal_bounds(m.sum(axis=1), m.sum(axis=0))
            self.assertTrue(((low <= m + 1e-12) & (m <= high + 1e-12)).all())
        low, high = marginal_bounds([.7, .3], [.6, .4])
        np.testing.assert_allclose(low, [[.3, .1], [0, 0]])
        np.testing.assert_allclose(high, [[.6, .4], [.3, .3]])
        # Both extremes are real matrices with those totals.
        for m in ([[.3, .4], [.3, 0]], [[.6, .1], [0, .3]]):
            np.testing.assert_allclose(np.sum(m, axis=1), [.7, .3])
            np.testing.assert_allclose(np.sum(m, axis=0), [.6, .4])

    def test_invalid_totals_and_cells_are_rejected(self):
        for call in (lambda: marginal_bounds([.5, .5], [.5, .4]),
                     lambda: marginal_bounds([-1, 2], [.5, .5]),
                     lambda: crossing_index([[0, 0], [0, 0]]),
                     lambda: crossing_index([[np.nan, 1], [1, 1]])):
            with self.assertRaises(ValueError):
                call()

    def test_group_and_margins_keep_totals_and_records(self):
        before = deepcopy(self.matrices)
        grouped, config = group_matrix(self.matrices, self.matrix_config, column_groups=THREE)
        self.assertEqual(config.column_labels, tuple(THREE))
        totals, six = margin_records(grouped, config)
        for source, row in zip(self.matrices, totals):
            m = np.array(source["matrix"])
            np.testing.assert_allclose([row[f"row_{i}"] for i in (1, 2, 3)], m.sum(axis=1))
            np.testing.assert_allclose([row[f"column_{i}"] for i in (1, 2, 3)],
                                       [m[:, 0].sum(), m[:, 1].sum(), m[:, 2:].sum()])
            self.assertEqual(row["hardness_supplied"], source["hardness_supplied"])
            self.assertNotIn("matrix", row)
        self.assertEqual(self.matrices, before)
        fig, _ = plot(totals, six, crossing="crossing")
        self.assertEqual(len(self.sizes(fig)), len(totals))
        with self.assertRaises(ValueError):
            margin_records(self.matrices, self.matrix_config)  # Four columns.
        with self.assertRaises(ValueError):
            group_matrix(self.matrices, self.matrix_config, column_groups={
                "A": ["Class A"], "B": ["Class B", "Class C"]})  # Class D is missing.

    def test_wilson_interval(self):
        low, high = wilson_interval(5, 10)  # Newcombe (1998) form: 0.2366 to 0.7634.
        self.assertAlmostEqual(low, .2366, places=4)
        self.assertAlmostEqual(high, .7634, places=4)
        self.assertIsNone(wilson_interval(0, 0))


class Layers(DemoCase):
    def test_crossing_changes_area_only(self):
        for architecture in ("dtpm", "trpm"):
            for threshold in (200, 0):  # Separate markers and one collection.
                style = {"markers": {"batch_threshold": threshold}}
                plain, _ = plot(self.rows, self.config, architecture=architecture,
                                density=False, style=style)
                fig, _ = plot(self.rows, self.config, architecture=architecture,
                              crossing="hidden", style=style)
                self.assertEqual(self.positions(plain), self.positions(fig))
                self.assertEqual(self.sizes(plain, 0), self.sizes(fig, 0))
                sizes, base = self.sizes(fig), DEFAULT_STYLE["markers"]["size"]
                self.assertAlmostEqual(sizes[self.rows[0][self.id]], .25 * base)
                self.assertAlmostEqual(sizes[self.rows[10][self.id]], 3 * base)

    def test_cmfm_crossing_marks_and_ranges(self):
        ids = ["MATRIX-01", "MATRIX-02"]
        plain, _ = plot(self.matrices, self.matrix_config, architecture="cmfm", matrix_ids=ids)
        fig, axes = plot(self.matrices, self.matrix_config, architecture="cmfm", matrix_ids=ids,
                         crossing=True, style={"crossing": {"marks_visible": True,
                                                            "bounds_visible": True}})
        self.assertEqual(self.positions(plain), self.positions(fig))
        m = np.array(self.matrices[0]["matrix"])
        self.assertAlmostEqual(fig.dtpm_layers["crossing"]["by_id"]["MATRIX-01"],
                               float(crossing_index(m)))
        texts = [item.get_text() for item in axes[0].texts]
        excess = describe_crossing(m)["excess"]
        self.assertEqual(texts.count("+"), int((excess >= .05).sum()))
        self.assertEqual(texts.count("−"), int((excess <= -.05).sum()))
        self.assertEqual(sum(text.startswith("[") for text in texts), m.size)
        self.assertIn("crossing", axes[0].get_title())
        fig.dtpm_select_record("MATRIX-03", 0)  # A new matrix replaces all its notes.
        self.assertEqual(sum(t.get_text().startswith("[") for t in axes[0].texts), m.size)

    def test_third_ratio_colors_one_rhombus(self):
        spec = {"panel": "A", "numerator": "part", "of": "fiber", "label": "Soluble fiber (%)"}
        self.rows[0].update(fiber=0, part=0)
        fig, axes = plot(self.rows, self.config, architecture="trpm", third_ratio=spec)
        cmap = matplotlib.colormaps["viridis"]
        checked = 0
        for artist, rid in fig.dtpm_artists["points"].items():
            value = fig.dtpm_layers["third_ratio"]["by_id"][rid]
            if artist.axes is axes[0] and value is not None and len(artist.get_facecolor()):
                np.testing.assert_allclose(artist.get_facecolor()[0][:3], cmap(value)[:3])
                checked += 1
            elif artist.axes is axes[1]:
                self.assertEqual(to_rgba(artist.get_facecolor()[0][:3]),
                                 to_rgba(DEFAULT_STYLE["markers"]["color"]))
        self.assertGreater(checked, 50)
        self.assertIsNone(fig.dtpm_layers["third_ratio"]["by_id"][self.rows[0][self.id]])
        self.rows[1]["part"] = 1e6
        for options in ({"architecture": "trpm"}, {"architecture": "dtpm"}):
            with self.assertRaises(ValueError):
                plot(self.rows, self.config, third_ratio=spec, **options)

    def test_axis_titles_are_short_names(self):
        fig, axes = plot(self.rows, self.config, architecture="trpm")
        texts = [t.get_text() for ax in axes[:2] for t in ax.texts]
        for title in ("starch (%)", "protein (%)", "moisture (focal %)", "temperature (focal %)"):
            self.assertIn(title, texts)
        for architecture in ("dtpm", "trpm"):
            fig, _ = plot(self.rows, self.config, architecture=architecture, density=False)
            self.assertTrue(any("Limits: moisture 20–30 %" in t.get_text() for t in fig.texts))

    def test_each_selected_record_can_have_its_own_edge_and_label_side(self):
        first, second = (row[self.id] for row in self.rows[:2])
        look = {"markers": {"selected_by_id": {
            first: {"edgecolor": "#ff0000", "label_offset": [-9, 4]}}}}
        options = {"selected_ids": [first, second], "density": False}
        plain, _ = plot(self.rows, self.config, **options)
        fig, _ = plot(self.rows, self.config, style=look, **options)
        self.assertEqual(self.positions(plain), self.positions(fig))
        for artist, rid in fig.dtpm_artists["points"].items():
            if rid == first:
                self.assertEqual(tuple(artist.get_edgecolor()[0]), to_rgba("#ff0000"))
        labels = {label.get_text(): label for label in fig.dtpm_artists["id_labels"]}
        self.assertEqual((labels[first].xyann, labels[first].get_ha()), ((-9, 4), "right"))
        self.assertEqual(to_rgba(labels[first].get_color()), to_rgba("#ff0000"))
        self.assertEqual(labels[second].get_ha(), "left")
        look["markers"]["selected_legend"] = True
        fig, _ = plot(self.rows, self.config, style=look, **options)
        self.assertEqual([text.get_text() for text in
                          fig.dtpm_artists["layer_legend"].get_texts()], [first])
        cmfm, _ = plot(self.matrices, self.matrix_config, architecture="cmfm",
                       matrix_ids=["MATRIX-01", "MATRIX-02"],
                       style={"markers": {"selected_by_id": {"MATRIX-01": {"label_offset": [-9, 4]}}}})
        self.assertEqual([label.get_ha() for label in cmfm.dtpm_artists["id_labels"]].count("right"), 1)
        for bad in ({"x": {"size": 3}}, {"x": {"edgecolor": "nope"}}, {"x": {"label_offset": [1]}}):
            with self.assertRaises(ValueError):
                resolve_style({"markers": {"selected_by_id": bad}})

    def test_transition_lightens_without_reclassifying(self):
        rules = deepcopy(self.facies)
        rules["axes"][0]["transition"] = 2.0
        plain, _ = plot(self.rows, self.config, response_facies=self.facies)
        fig, _ = plot(self.rows, self.config, response_facies=rules)
        self.assertEqual(plain.dtpm_facies["by_id"], fig.dtpm_facies["by_id"])
        self.assertEqual(plain.dtpm_facies["counts"], fig.dtpm_facies["counts"])
        self.assertNotIn("transition_by_id", plain.dtpm_facies)
        for row in self.rows:
            rid = row[self.id]
            near = abs(float(row["hardness_supplied"]) - 27.5) <= 2
            self.assertEqual(fig.dtpm_facies["transition_by_id"][rid], near)
            self.assertEqual(plain.dtpm_facies["color_by_id"][rid] !=
                             fig.dtpm_facies["color_by_id"][rid], near)
        for bad in (0, -1, "2", True):
            rules["axes"][0]["transition"] = bad
            with self.assertRaises(ValueError):
                plot(self.rows, self.config, response_facies=rules)

    def test_outcome_counts_reported_records(self):
        spec = {"column": "result", "positive": "yes", "label": "accepted", "unit": "source"}
        fig, axes = plot(self.rows, self.config, response_facies=self.facies, outcome=spec,
                         style={"outcome": {"min_records": 12}})
        regions = fig.dtpm_layers["outcome"]["regions"]
        self.assertEqual(sum(r["positive"] for r in regions), 20)
        self.assertEqual(sum(r["reported"] for r in regions), 40)
        self.assertEqual(sum(r["not_reported"] for r in regions), 20)
        shown = {t.get_text(): t.get_color() for t in fig.dtpm_artists["layer_notes"]}
        for region in regions:
            color = shown[f"{region['positive']}/{region['reported']}"]
            self.assertEqual(color == DEFAULT_STYLE["outcome"]["few_color"],
                             region["reported"] < 12)
            self.assertLessEqual(region["independent_units"], 5)
        for bad in ({"column": "result"}, {"column": "x", "positive": "yes"},
                    {"column": "result", "positive": "Yes"}):
            with self.assertRaises(ValueError):
                plot(self.rows, self.config, response_facies=self.facies, outcome=bad)
        with self.assertRaises(ValueError):
            plot(self.rows, self.config, outcome=spec)

    def test_paths_follow_the_declared_order(self):
        ids = [row[self.id] for row in self.rows[:3]]
        fig, axes = plot(self.rows, self.config, paths={"group": "batch", "order": "step"})
        layer = fig.dtpm_layers["paths"]
        self.assertEqual(layer["lists"], [ids[::-1]])
        arrows = [note for note in fig.dtpm_artists["layer_notes"] if note.axes is axes[-1]]
        positions = record_positions(fig, axes[-1])
        np.testing.assert_allclose(arrows[0].xy, positions[ids[1]][0])
        np.testing.assert_allclose(arrows[0].xyann, positions[ids[2]][0])
        self.rows[1]["hardness_supplied"] = 999  # No position in the diamond.
        fig, _ = plot(self.rows, self.config, paths=[ids])
        self.assertEqual(fig.dtpm_layers["paths"]["steps_by_panel"]["R"],
                         {"drawn": 0, "without_position": 2, "same_position": 0})
        for bad in ([[ids[0]]], [["nope", ids[0]]], "text", {"group": "batch"}):
            with self.assertRaises(ValueError):
                plot(self.rows, self.config, paths=bad)
        with self.assertRaises(ValueError):
            plot(self.rows, self.config, paths=[ids], density=True)

    def test_proportional_layout_keeps_arrows_on_their_records(self):
        ids = [row[self.id] for row in self.rows[:2]]
        from mpldtpm.demo_layout import _arrange, _resolve_look
        for architecture in ("dtpm", "trpm"):
            style, presentation = _resolve_look("demo", architecture, None, None)
            fig, axes = plot(self.rows, self.config, architecture=architecture, style=style,
                             paths=[ids])
            _arrange(fig, axes, presentation, "P", False)
            for note in fig.dtpm_artists["layer_notes"]:
                found = record_positions(fig, note.axes)
                self.assertTrue(note.get_visible())
                np.testing.assert_allclose(note.xy, found[ids[1]][0])
                np.testing.assert_allclose(note.xyann, found[ids[0]][0])

    def test_render_and_command_line_export_the_values(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {"outcome": {"column": "scenario", "positive": self.rows[0]["scenario"]},
                     "paths": [["DEMO-001", "DEMO-002"]]}
            for name, content in files.items():
                (root / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")
            self.assertEqual(main(["plot", "--data", str(CASE / "data.csv"),
                                   "--config", str(CASE / "config.yaml"),
                                   "--response-facies", str(CASE / "facies.json"),
                                   "--outcome", str(root / "outcome.json"),
                                   "--paths", str(root / "paths.json"),
                                   "--out", str(root / "cli")]), 0)
            saved = json.loads((root / "cli" / "layers.json").read_text(encoding="utf-8"))
            self.assertEqual(set(saved), {"outcome", "paths"})
            self.assertEqual(main(["plot", "--data", str(CASE / "matrix_data.json"),
                                   "--config", str(CASE / "matrix_config.yaml"),
                                   "--architecture", "cmfm", "--crossing", "cells",
                                   "--out", str(root / "cmfm")]), 0)
            saved = json.loads((root / "cmfm" / "layers.json").read_text(encoding="utf-8"))
            self.assertEqual(len(saved["crossing"]["by_id"]), len(self.matrices))
            render_profile(self.rows, self.config, root / "plain", presentation_overrides=PNG)
            self.assertFalse((root / "plain" / "layers.json").exists())

    def test_invalid_settings_are_rejected(self):
        for bad in ({"crossing": {"upper": 0}}, {"crossing": {"marks_threshold": 2}},
                    {"crossing": {"bounds_format": "zz"}}, {"facies": {"transition_mix": 2}},
                    {"outcome": {"min_records": 1.5}}, {"outcome": {"positions": {"x": [1]}}},
                    {"paths": {"arrowstyle": "nope"}}, {"third_ratio": {"cmap": "nope"}},
                    {"architectures": {"ratio_label_form": "x"}}):
            with self.assertRaises(ValueError):
                resolve_style(bad)
        self.rows[0]["hidden"] = 1.2
        with self.assertRaises(ValueError):
            plot(self.rows, self.config, crossing="hidden")

    def test_everything_is_documented(self):
        text = (ROOT / "PARAMETERS.md").read_text(encoding="utf-8")
        for block in ("layers", "crossing", "third_ratio", "outcome", "paths"):
            for key in DEFAULT_STYLE[block]:
                self.assertTrue(re.search(rf"`{block}\.{key}`", text), f"{block}.{key}")
        for key in ("transition_mix", "transition_label", "transition_legend"):
            self.assertIn(f"`facies.{key}`", text)
        for name in ("crossing_index", "expected_matrix", "marginal_bounds", "describe_crossing",
                     "group_matrix", "margin_records", "wilson_interval"):
            function = getattr(mpldtpm, name)
            for argument in inspect.signature(function).parameters:
                self.assertIn(argument, inspect.getdoc(function), f"{name}: {argument}")


if __name__ == "__main__":
    unittest.main()
