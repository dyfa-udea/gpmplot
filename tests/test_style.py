"""Visual configuration must change artists without changing data geometry."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.markers import MarkerStyle
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mpldtpm import (add_bottom_texts, add_top_texts, annotate_side, load_config, plot,
                     read_csv, resolve_style, validate)  # noqa: E402


BASE = Path(__file__).resolve().parents[1] / "examples"


class StyleContract(unittest.TestCase):
    def test_density_colorbar_orientation_is_configurable(self):
        case = Path(__file__).resolve().parents[1] / "src" / "mpldtpm" / "demo"
        cfg = load_config(case / "config.yaml")
        rows = read_csv(case / "data.csv")
        for orientation, position in (("horizontal", [.39, .41, .22, .012]),
                                      ("vertical", [.755, .45, .014, .30])):
            fig, _ = plot(rows, cfg, density=True,
                          style={"density": {"colorbar_orientation": orientation,
                                             "colorbar_position": position}})
            bounds = fig.axes[-1].get_position().bounds
            self.assertEqual(bounds[3] > bounds[2], orientation == "vertical")
            plt.close(fig)
        with self.assertRaises(ValueError):
            resolve_style({"density": {"colorbar_orientation": "diagonal"}})

    def test_inner_vertex_labels_do_not_overlap_for_p06_original_units(self):
        case = BASE / "cases" / "P06"
        cfg = load_config(case / "config.yaml")
        rows = read_csv(case / "data.csv")
        fig, axes = plot(rows, cfg, density=False,
                         style={"frame": {"vertex_units_visible": True}})
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        left = next(t for t in axes[0].texts if t.get_text().startswith("GT ["))
        right = next(t for t in axes[1].texts if t.get_text().startswith("PV ["))
        self.assertFalse(left.get_window_extent(renderer).overlaps(
            right.get_window_extent(renderer)))
        self.assertEqual(left.get_ha(), "right")
        self.assertEqual(right.get_ha(), "left")
        plt.close(fig)

    def test_boundary_markers_are_unclipped_in_all_three_panels(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        edge = dict(read_csv(BASE / "synthetic_v02.csv")[0])
        edge.update({"record_id": "EDGE", "starch": 1, "protein": 0,
                     "fiber": 0, "moisture": 30, "temperature": 120,
                     "rpm": 100, "hardness_supplied": 10,
                     "expansion_supplied": 1})
        for backend in ("matplotlib", "mpltern"):
            fig, axes = plot([edge], cfg, density=False, ternary_backend=backend)
            artists = [artist for artist, rid in fig.dtpm_artists["points"].items()
                       if rid == "EDGE"]
            self.assertEqual({artist.axes for artist in artists}, set(axes))
            self.assertEqual([artist.get_clip_on() for artist in artists],
                             [False, False, False])
            positions = [artist.get_offsets().copy() for artist in artists]
            fig.canvas.draw()
            plt.close(fig)
            fig, axes = plot([edge], cfg, density=False, ternary_backend=backend,
                             style={"markers": {"panels": {"B": {"clip_on": True}}}})
            updated = [artist for artist, rid in fig.dtpm_artists["points"].items()
                       if rid == "EDGE"]
            self.assertEqual([artist.get_clip_on() for artist in updated],
                             [False, True, False])
            for before, after in zip(positions, updated):
                np.testing.assert_allclose(before, after.get_offsets())
            plt.close(fig)
        with self.assertRaisesRegex(ValueError, "clip_on"):
            resolve_style({"markers": {"clip_on": "false"}})

    def test_ternary_titles_use_dimensionless_display_percent_in_both_groups(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        before = validate(rows, cfg)["rows"]
        for backend in ("matplotlib", "mpltern"):
            fig, axes = plot(rows, cfg, density=False, ternary_backend=backend)
            if backend == "mpltern":
                labels = [axis.label.get_text() for axis in
                          (axes[1].taxis, axes[1].laxis, axes[1].raxis)]
            else:
                labels = [artist.get_text() for artist in axes[1].texts]
            self.assertTrue(any("temperature (focal %, 120–160 °C)" in label.replace("\n", " ") for label in labels))
            self.assertTrue(any("moisture (focal %, 20–30 %)" in label.replace("\n", " ") for label in labels))
            if backend == "mpltern":
                ingredients = [axis.label.get_text() for axis in
                               (axes[0].taxis, axes[0].laxis, axes[0].raxis)]
            else:
                ingredients = [artist.get_text() for artist in axes[0].texts]
                self.assertTrue(any(text == "20" for text in labels))
            self.assertTrue(any("starch (%)" in label for label in ingredients))
            self.assertEqual(before, validate(rows, cfg)["rows"])
            plt.close(fig)
        fig, axes = plot(rows, cfg, density=False,
                         style={"frame": {"vertex_units_visible": True}})
        labels = [artist.get_text() for artist in axes[1].texts]
        self.assertIn("temperature [°C]", labels)
        self.assertIn("moisture [%]", labels)
        self.assertIn("starch [fraction]", [artist.get_text() for artist in axes[0].texts])
        plt.close(fig)
        fig, axes = plot(rows, cfg, density=False,
                         style={"axis_autoscale": {"B1": {"enabled": True}}})
        labels = [artist.get_text() for artist in axes[1].texts]
        self.assertIn("temperature\n(focal %, 120–160 °C)", labels)
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "vertex_units_visible"):
            resolve_style({"frame": {"vertex_units_visible": "yes"}})

    def test_marker_overrides_are_independent_by_panel(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        original = validate(rows, cfg)["rows"]
        panels = {
            "A": {"marker": "o", "size": 21, "color": "#aa0000",
                  "edgecolor": "#110000", "linewidth": .5, "alpha": .5,
                  "selected_size": 41, "selected_colors": ["#bb0000"],
                  "selected_edgecolor": "#220000", "selected_linewidth": 1.1,
                  "selected_alpha": .9, "hover_edgecolor": "#440000",
                  "hover_linewidth": 2.1},
            "B": {"marker": "s", "size": 29, "color": "#00aa00",
                  "edgecolor": "#001100", "linewidth": .7, "alpha": .6,
                  "selected_size": 49, "selected_colors": ["#00bb00"],
                  "selected_edgecolor": "#002200", "selected_linewidth": 1.3,
                  "selected_alpha": .8, "hover_edgecolor": "#004400",
                  "hover_linewidth": 2.3},
            "R": {"marker": "D", "size": 37, "color": "#0000aa",
                  "edgecolor": "#000011", "linewidth": .9, "alpha": .7,
                  "selected_size": 57, "selected_colors": ["#0000bb"],
                  "selected_edgecolor": "#000022", "selected_linewidth": 1.5,
                  "selected_alpha": .75, "hover_edgecolor": "#000044",
                  "hover_linewidth": 2.5}}
        fig, axes = plot(rows, cfg, density=False, selected_ids=["S001"],
                         interactive=True,
                         style={"markers": {"panels": panels},
                                "magnitude": {"visible": False}})
        for ax, name in zip(axes, ("A", "B", "R")):
            spec = panels[name]
            artists = {rid: artist for artist, rid in fig.dtpm_artists["points"].items()
                       if artist.axes is ax}
            normal, selected = artists["S002"], artists["S001"]
            self.assertAlmostEqual(normal.get_sizes()[0], spec["size"])
            self.assertAlmostEqual(normal.get_alpha(), spec["alpha"])
            self.assertAlmostEqual(normal.get_linewidths()[0], spec["linewidth"])
            self.assertAlmostEqual(selected.get_sizes()[0], spec["selected_size"])
            self.assertAlmostEqual(selected.get_alpha(), spec["selected_alpha"])
            self.assertAlmostEqual(selected.get_linewidths()[0], spec["selected_linewidth"])
            expected = MarkerStyle(spec["marker"])
            np.testing.assert_allclose(normal.get_paths()[0].vertices,
                expected.get_path().transformed(expected.get_transform()).vertices)
            self.assertEqual(normal.get_facecolors()[0, :3].tolist(),
                             list(mpl.colors.to_rgb(spec["color"])))
        self.assertEqual(original, validate(rows, cfg)["rows"])
        first_artist = next(artist for artist, rid in fig.dtpm_artists["points"].items()
                            if rid == "S001" and artist.axes is axes[0])
        fig.dtpm_select_record(SimpleNamespace(artist=first_artist,
                                               annotation=SimpleNamespace(set_text=lambda _: None)))
        for ax, name in zip(axes, ("A", "B", "R")):
            selected = next(artist for artist, rid in fig.dtpm_artists["points"].items()
                            if rid == "S001" and artist.axes is ax)
            np.testing.assert_allclose(selected.get_edgecolors()[0, :3],
                                       mpl.colors.to_rgb(panels[name]["hover_edgecolor"]))
            self.assertAlmostEqual(selected.get_linewidths()[0], panels[name]["hover_linewidth"])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "Unknown marker panel parameter"):
            resolve_style({"markers": {"panels": {"A": {"colro": "red"}}}})

    def test_panel_backgrounds_have_independent_fill_controls(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        original = validate(rows, cfg)["rows"]
        settings = {"frame": {
            "fills": ["#e2f0f0", "#fff1df", "#eee5f5"],
            "fill_visibles": [True, False, True],
            "fill_alphas": [.7, 1, .45],
            "fill_hatches": ["/", ".", "x"],
            "fill_hatch_colors": ["#247c96", "#ab6b24", "#744693"],
            "fill_hatch_linewidths": [.4, .6, .9],
            "fill_zorders": [-.1, -.2, -.3]}}
        fig, axes = plot(rows, cfg, density=False, style=settings)
        for i, ax in enumerate(axes):
            patch = ax.patches[0]
            self.assertEqual(patch.get_hatch(), ("/", None, "x")[i])
            self.assertAlmostEqual(patch.get_alpha(), (.7, 1, .45)[i])
            self.assertAlmostEqual(patch.get_zorder(), (-.1, -.2, -.3)[i])
            self.assertEqual(patch.get_facecolor()[3], 0 if i == 1 else patch.get_alpha())
            self.assertEqual(patch.get_hatch_linewidth(), (.4, .6, .9)[i])
        self.assertTrue(all(ax.lines[0].get_visible() for ax in axes))
        self.assertEqual(original, validate(rows, cfg)["rows"])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "fill_alphas"):
            resolve_style({"frame": {"fill_alphas": [1, 2, 1]}})

    def test_grid_controls_all_three_panels_without_changing_data(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        original = validate(rows, cfg)["rows"]
        settings = {"frame": {"grid_visible": True, "grid": "#d04466",
                              "grid_width": 1.4, "grid_linestyle": "--",
                              "grid_alpha": .38, "grid_zorder": 1.5,
                              "grid_levels": [.25, .5, .75]}}
        fig, axes = plot(rows, cfg, density=False, style=settings)
        for ax, n_per_level in zip(axes, (3, 3, 2)):
            grid_lines = ax.lines[1:]
            self.assertEqual(len(grid_lines), 3*n_per_level)
            for line in grid_lines:
                self.assertEqual(line.get_color(), "#d04466")
                self.assertAlmostEqual(line.get_linewidth(), 1.4)
                self.assertEqual(line.get_linestyle(), "--")
                self.assertAlmostEqual(line.get_alpha(), .38)
                self.assertAlmostEqual(line.get_zorder(), 1.5)
        plt.close(fig)
        hidden, hidden_axes = plot(rows, cfg, density=False,
                                   style={"frame": {"grid_visible": False}})
        self.assertTrue(all(len(ax.lines) == 1 for ax in hidden_axes))
        self.assertEqual(original, validate(rows, cfg)["rows"])
        plt.close(hidden)

    def test_marker_parameters_apply_in_all_three_panels(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        original = validate(rows, cfg)["rows"]
        settings = {"markers": {"size": 47, "marker": "s", "color": "#376b91",
                                "edgecolor": "#a12635", "linewidth": 1.8,
                                "alpha": .73, "auto_select_max": 0},
                    "magnitude": {"visible": False}}
        fig, axes = plot(rows, cfg, density=False, style=settings)
        expected_path = MarkerStyle("s").get_path().transformed(
            MarkerStyle("s").get_transform()).vertices
        for ax in axes:
            points = [artist for artist in fig.dtpm_artists["points"]
                      if artist.axes is ax]
            self.assertEqual(len(points), sum(not row["input_above_upper"] and
                             (ax is not axes[2] or not row["response_outside_display"])
                             for row in original))
            for artist in points:
                self.assertAlmostEqual(artist.get_sizes()[0], 47)
                self.assertAlmostEqual(artist.get_alpha(), .73)
                self.assertAlmostEqual(artist.get_linewidths()[0], 1.8)
                np.testing.assert_allclose(artist.get_facecolors()[0, :3],
                                           [55/255, 107/255, 145/255])
                np.testing.assert_allclose(artist.get_edgecolors()[0, :3],
                                           [161/255, 38/255, 53/255])
                np.testing.assert_allclose(artist.get_paths()[0].vertices, expected_path)
        self.assertEqual(original, validate(rows, cfg)["rows"])
        plt.close(fig)

    def test_style_mapping_json_and_data_invariance(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        original = validate(rows, cfg)["rows"][0]
        custom = {"canvas": {"figsize": [9, 7], "panel_gap": .1},
                  "frame": {"fills": ["#ff0000", "#00ff00", "#0000ff"],
                            "grid_levels": [.25, .5, .75], "outline_width": 2.5},
                  "text": {"title": "Custom title", "title_size": 18},
                  "markers": {"size": 41, "selected_size": 41, "color": "#123456"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "style.json"
            path.write_text(json.dumps(custom), encoding="utf-8")
            fig, axes = plot(rows, cfg, density=False, style=path)
            self.assertEqual(tuple(fig.get_size_inches()), (9, 7))
            self.assertAlmostEqual(fig.dtpm_panel_gap, .1)
            self.assertEqual(fig.texts[0].get_text(), "Custom title")
            self.assertEqual(fig.texts[0].get_fontsize(), 18)
            self.assertEqual(axes[0].patches[0].get_facecolor()[:3], (1, 0, 0))
            self.assertAlmostEqual(axes[0].lines[0].get_linewidth(), 2.5)
            first_point = next(iter(fig.dtpm_artists["points"]))
            self.assertEqual(first_point.get_sizes()[0], 41)
            np.testing.assert_allclose(first_point.get_offsets()[0],
                                       [original["A_x"], original["A_y"]])
            plt.close(fig)

    def test_reject_unknown_parameters(self):
        with self.assertRaisesRegex(ValueError, "Unknown style parameter"):
            resolve_style({"frame": {"grid_wdith": 2}})
        with self.assertRaisesRegex(ValueError, "rcParam"):
            resolve_style({"canvas": {"rc": {"font.unknown": 3}}})

    def test_side_axis_offsets_are_parameters(self):
        fig, ax = plt.subplots()
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        style = {"side_axes": {"tick_offset_px": 20, "title_offset_px": 60,
                               "tick_fractions": [.25, .75], "title_size": 11}}
        artists = annotate_side(fig, ax, (0, 0), (1, 0), "Base", [25, 75],
                                center=(.5, .5), style=style)
        border_y = ax.transData.transform((0, 0))[1]
        tick_y = fig.transFigure.transform(artists[0].get_position())[1]
        title_y = fig.transFigure.transform(artists[-1].get_position())[1]
        self.assertAlmostEqual(border_y - tick_y, 20)
        self.assertAlmostEqual(border_y - title_y, 60)
        self.assertEqual(artists[-1].get_fontsize(), 11)
        plt.close(fig)

    def test_shared_title_tick_gap(self):
        fig, ax = plt.subplots()
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        style = {"side_axes": {"tick_offset_px": 14, "title_tick_gap_px": 23,
                               "tick_fractions": [.5]}}
        artists = annotate_side(fig, ax, (0, 0), (1, 0), "Base", [50],
                                center=(.5, .5), style=style)
        tick_y = fig.transFigure.transform(artists[0].get_position())[1]
        title_y = fig.transFigure.transform(artists[-1].get_position())[1]
        self.assertAlmostEqual(tick_y - title_y, 23)
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "title_tick_gap_px"):
            resolve_style({"side_axes": {"title_tick_gap_px": -1}})

    def test_bottom_text_gaps_and_visibility(self):
        fig, ax = plt.subplots()
        anchor = fig.text(.5, .5, "Axis", ha="center", fontsize=10)
        style = {"bottom_texts": {"gap_from_axes_px": 10, "line_gap_px": 5}}
        entries = [{"text": "First", "visible": True, "fontsize": 8},
                   {"text": "Second", "visible": True, "fontsize": 8}]
        made = add_bottom_texts(fig, [anchor], entries, style=style)
        renderer = fig.canvas.get_renderer()
        self.assertEqual(len(made), 2)
        self.assertAlmostEqual(anchor.get_window_extent(renderer).y0 -
                               made[0].get_window_extent(renderer).y1, 10)
        self.assertAlmostEqual(made[0].get_window_extent(renderer).y0 -
                               made[1].get_window_extent(renderer).y1, 5)
        self.assertEqual(add_bottom_texts(fig, [anchor],
                         [{"text": "Hidden", "visible": False}], style=style), [])
        plt.close(fig)

    def test_top_text_gaps_and_visibility(self):
        fig, ax = plt.subplots()
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        style = {"top_texts": {"gap_from_diamond_px": 10, "line_gap_px": 5}}
        entries = [{"text": "Title", "visible": True, "fontsize": 10},
                   {"text": "Subtitle", "visible": True, "fontsize": 8}]
        made = add_top_texts(fig, ax, (.5, .5), entries, style=style)
        renderer = fig.canvas.get_renderer()
        tip_y = ax.transData.transform((.5, .5))[1]
        self.assertEqual([artist.get_text() for artist in made], ["Title", "Subtitle"])
        self.assertAlmostEqual(made[1].get_window_extent(renderer).y0-tip_y, 10)
        self.assertAlmostEqual(made[0].get_window_extent(renderer).y0-
                               made[1].get_window_extent(renderer).y1, 5)
        self.assertEqual(add_top_texts(fig, ax, (.5, .5),
                         [{"text": "Hidden", "visible": False}], style=style), [])
        plt.close(fig)


if __name__ == "__main__":
    unittest.main()
