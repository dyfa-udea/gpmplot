"""Meaningful integration checks for the portable supplied-response contract."""

import csv
import importlib.util
import json
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path

import numpy as np

from gpmplot import (
    add_reference_points,
    decode,
    encode,
    export_coordinates,
    export_facies_views,
    load_target,
    plot,
    query_target,
    read_csv,
    validate,
)

from demo_cases import DEMO, demo_config, demo_rows, four_records, write_csv


class SuppliedResponseContract(unittest.TestCase):
    def setUp(self):
        self.cfg = demo_config()
        self.rows = four_records()

    def test_facies_focus_links_three_panels_and_exports_shared_scales(self):
        import matplotlib.pyplot as plt
        specification = {"response": "hardness_supplied", "kind": "synthetic",
                         "thresholds": [30], "labels": ["soft", "firm"]}
        style = {"facies_view": {"selector_visible": True,
                                 "export_formats": ["png"], "export_dpi": 72,
                                 "contact_figsize": [6, 6], "contact_dpi": 72}}
        fig, axes = plot(self.rows, self.cfg, density=False,
                         response_facies=specification, style=style)
        originals = {artist: (artist.get_alpha(), artist.get_zorder(),
                              artist.get_offsets().copy())
                     for artist in fig.gpm.artists["points"]}
        selected = fig.gpm.set_facies("firm")
        self.assertEqual(selected["count"], 1)
        self.assertEqual(len(selected["ids"]), 1)
        self.assertEqual({artist.axes for artist, rid in fig.gpm.artists["points"].items()
                          if rid == selected["ids"][0]}, set(axes))
        for artist, rid in fig.gpm.artists["points"].items():
            before_alpha, _, before_xy = originals[artist]
            expected = before_alpha if rid in selected["ids"] else before_alpha * .12
            self.assertAlmostEqual(artist.get_alpha(), expected)
            np.testing.assert_allclose(artist.get_offsets(), before_xy)
        self.assertEqual(fig.gpm.facies_selector.value_selected, "firm")
        fig.gpm.facies_selector.set_active(1)
        self.assertEqual(fig.gpm.active_facies, "soft")
        legend_anchor_before = fig.legends[-1].get_bbox_to_anchor().bounds
        with tempfile.TemporaryDirectory() as tmp:
            result = export_facies_views(fig, tmp)
            self.assertEqual(len(result["facies"]), 2)
            self.assertEqual(result["axis_scale"], fig.gpm.axis_scale)
            self.assertTrue(Path(result["contact_sheet"]).is_file())
            self.assertTrue((Path(tmp) / "facies_index.json").is_file())
            self.assertTrue(fig.gpm.facies_selector.ax.get_visible())
            self.assertEqual(fig.legends[-1].get_title().get_text(), "Facies")
            np.testing.assert_allclose(fig.legends[-1].get_bbox_to_anchor().bounds,
                                       legend_anchor_before)
        self.assertEqual(fig.gpm.active_facies, "soft")
        fig.gpm.set_facies(None)
        for artist, (before_alpha, before_zorder, before_xy) in originals.items():
            self.assertEqual(artist.get_alpha(), before_alpha)
            self.assertEqual(artist.get_zorder(), before_zorder)
            np.testing.assert_allclose(artist.get_offsets(), before_xy)
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "dim_alpha_factor"):
            plot(self.rows, self.cfg, response_facies=specification,
                 style={"facies_view": {"dim_alpha_factor": 2}})
        with self.assertRaisesRegex(ValueError, "export_active_legend_weight"):
            plot(self.rows, self.cfg, response_facies=specification,
                 style={"facies_view": {"export_active_legend_weight": "not-a-weight"}})

    def test_cli_facies_focus_and_views(self):
        from gpmplot.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = root / "facies.json"
            rules.write_text(json.dumps({"response": "hardness_supplied",
                "kind": "synthetic", "thresholds": [30],
                "labels": ["soft", "firm"]}), encoding="utf-8")
            styling = root / "style.json"
            styling.write_text(json.dumps({"export": {"formats": ["png"], "dpi": 72},
                "facies_view": {"export_formats": ["png"], "export_dpi": 72,
                                "contact_sheet": False}}), encoding="utf-8")
            out = root / "output"
            data = write_csv(self.rows, root / "data.csv")
            self.assertEqual(main(["plot", "--data", str(data),
                                   "--config", str(DEMO / "config.yaml"),
                                   "--out", str(out), "--response-facies", str(rules),
                                   "--style", str(styling), "--facies-focus", "firm",
                                   "--export-facies-views"]), 0)
            self.assertTrue((out / "DTPM.png").is_file())
            index = json.loads((out / "facies_views/DTPM_facie_index.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual([entry["count"] for entry in index["facies"]], [3, 1])

    def test_complete_example_and_target_boundaries(self):
        report = validate(self.rows, self.cfg)
        self.assertEqual(report["n_records"], 4)
        self.assertEqual(report["n_above_upper"], 1)
        self.assertLessEqual(report["max_normalized_roundtrip_error"], 1e-10)
        self.assertEqual([row["record_id"] for row in report["rows"]],
                         ["DEMO-001", "DEMO-002", "DEMO-003", "DEMO-004"])
        self.assertAlmostEqual(report["rows"][0]["A_x"], .35)
        input_only = [{key: value for key, value in row.items()
                       if key not in ("hardness_supplied", "expansion_supplied")}
                      for row in self.rows]
        recovered = decode(encode(input_only, self.cfg), self.cfg)
        self.assertAlmostEqual(recovered[0, 4], 150)
        collision = [dict(self.rows[0]), dict(self.rows[0])]
        collision[1]["record_id"] = "DEMO-009"
        collision[1]["starch"] = "1.20"
        collision[1]["protein"] = "0.60"
        collision[1]["fiber"] = "0.20"
        self.assertEqual(validate(collision, self.cfg)["n_exact_collisions_A"], 1)
        target = load_target(DEMO / "target.yaml")
        matches = query_target(self.rows, self.cfg, target)
        self.assertEqual([row["record_id"] for row in matches["rows"]], ["DEMO-001", "DEMO-002"])
        with tempfile.TemporaryDirectory() as tmp:
            export_coordinates(report, Path(tmp) / "coords.csv")
            self.assertEqual(len(read_csv(Path(tmp) / "coords.csv")), 4)
            fig, axes = plot(self.rows, self.cfg, selected_ids=["DEMO-001"])
            self.assertEqual(len(axes), 3)
            self.assertGreater(axes[2].get_position().y0, axes[0].get_position().y0)
            self.assertLess(axes[0].get_position().x0, axes[1].get_position().x0)
            fig.savefig(Path(tmp) / "figure.png")
            self.assertTrue((Path(tmp) / "figure.png").stat().st_size > 10000)
            import matplotlib.pyplot as plt
            plt.close(fig)

    def test_invalid_ids_empty_and_permutation(self):
        duplicate = [dict(row) for row in self.rows]
        duplicate[1]["record_id"] = "DEMO-001"
        with self.assertRaisesRegex(ValueError, "unique"):
            validate(duplicate, self.cfg)
        missing = [dict(row) for row in self.rows]
        del missing[0]["rpm"]
        with self.assertRaisesRegex(ValueError, "nonnumeric|Missing"):
            validate(missing, self.cfg)
        empty = [dict(self.rows[0])]
        empty[0].update(moisture="20", temperature="120", rpm="100")
        report = validate(empty, self.cfg)
        self.assertEqual(report["n_empty_B"], 1)
        self.assertTrue(np.isnan(report["rows"][0]["B_x"]))
        first = validate(self.rows, self.cfg)["rows"]
        reverse = validate(self.rows[::-1], self.cfg)["rows"]
        self.assertEqual({r["record_id"]: r["A_x"] for r in first},
                         {r["record_id"]: r["A_x"] for r in reverse})

    def test_density_mode_keeps_exact_coordinates(self):
        rows = demo_rows()
        report = validate(rows, self.cfg)
        self.assertEqual(report["n_records"], 60)
        fig, axes = plot(rows, self.cfg, selected_ids=["DEMO-001"])
        self.assertEqual(len(axes), 3)
        with tempfile.TemporaryDirectory() as tmp:
            fig.savefig(Path(tmp) / "density.png")
            export_coordinates(report, Path(tmp) / "coords.csv")
            self.assertEqual(len(read_csv(Path(tmp) / "coords.csv")), 60)
        import matplotlib.pyplot as plt
        plt.close(fig)

    def test_response_facies_link_color_is_identical_across_panels(self):
        import matplotlib.pyplot as plt
        from matplotlib.colors import to_rgba

        specification = {"response": "hardness_supplied", "kind": "synthetic",
                         "thresholds": [30], "labels": ["soft", "firm"]}
        baseline = validate(self.rows, self.cfg)["rows"]
        fig, axes = plot(self.rows, self.cfg, density=False,
                         selected_ids=["DEMO-001"], response_facies=specification,
                         style={"facies": {
                             "colors": ["#278568", "#bc6a45"],
                             "boundary_styles": {"R1": {
                                 "visible": True, "color": "#aa3344",
                                 "linewidth": 3, "linestyle": "--",
                                 "alpha": .5, "zorder": 6, "capstyle": "round"}}}})
        self.assertEqual(fig.gpm.facies["counts"], {"soft": 3, "firm": 1})
        self.assertEqual(fig.gpm.facies["by_id"]["DEMO-001"], "soft")
        for record_id, expected in (("DEMO-001", "#278568"), ("DEMO-002", "#bc6a45")):
            artists = [artist for artist, rid in fig.gpm.artists["points"].items()
                       if rid == record_id]
            self.assertEqual(len(artists), 3)
            self.assertEqual({artist.axes for artist in artists}, set(axes))
            for artist in artists:
                np.testing.assert_allclose(artist.get_facecolors()[0][:3],
                                           to_rgba(expected)[:3])
        np.testing.assert_allclose(
            axes[2].collections[0].get_offsets()[0],
            [baseline[0]["D_x"], baseline[0]["D_y"]])
        boundaries = fig.gpm.artists["facies_boundaries"]
        self.assertEqual(len(boundaries), 1)
        self.assertEqual(boundaries[0].get_color(), "#aa3344")
        self.assertEqual(boundaries[0].get_linewidth(), 3)
        self.assertEqual(boundaries[0].get_linestyle(), "--")
        self.assertEqual(boundaries[0].get_alpha(), .5)
        from gpmplot.geometry import diamond_to_response
        np.testing.assert_allclose(
            diamond_to_response(boundaries[0].get_xydata(), self.cfg.response_bounds),
            [[30, 1], [30, 3.6]])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "kind"):
            plot(self.rows, self.cfg, response_facies={**specification, "kind": "prediction"})
        with self.assertRaisesRegex(ValueError, "density=False"):
            plot(self.rows, self.cfg, density=True, response_facies=specification)
        with self.assertRaisesRegex(ValueError, "linewidth"):
            plot(self.rows, self.cfg, response_facies=specification,
                 style={"facies": {"boundary_styles": {"R1": {"linewidth": -1}}}})
        dual = {"axes": [specification,
                         {"response": "expansion_supplied", "kind": "synthetic",
                          "thresholds": [2], "labels": ["compact", "expanded"]}]}
        fig, _ = plot(self.rows, self.cfg, density=False, response_facies=dual,
                      style={"facies": {"boundary_styles": {
                          "R1": {"visible": True, "color": "#aa3344"},
                          "R2": {"visible": True, "color": "#3344aa",
                                 "linestyle": ":", "linewidth": 2}}}})
        self.assertEqual(fig.gpm.facies["by_id"]["DEMO-001"], "soft | expanded")
        self.assertEqual(len(fig.gpm.facies["labels"]), 4)
        self.assertEqual([line.get_color() for line in fig.gpm.artists["facies_boundaries"]],
                         ["#aa3344", "#3344aa"])
        self.assertEqual(fig.gpm.artists["facies_boundaries"][1].get_linestyle(), ":")
        artists = [artist for artist, rid in fig.gpm.artists["points"].items()
                   if rid == "DEMO-001"]
        self.assertEqual(len(artists), 3)
        for artist in artists[1:]:
            np.testing.assert_allclose(artist.get_facecolors()[0][:3],
                                       artists[0].get_facecolors()[0][:3])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "distinct responses"):
            plot(self.rows, self.cfg, response_facies={"axes": [specification, specification]})
        from gpmplot.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "facies.json"
            spec_path.write_text(json.dumps(specification), encoding="utf-8")
            output = Path(tmp) / "plot"
            data = write_csv(self.rows, Path(tmp) / "data.csv")
            self.assertEqual(main(["plot", "--data", str(data),
                                   "--config", str(DEMO / "config.yaml"),
                                   "--out", str(output), "--response-facies",
                                   str(spec_path)]), 0)
            exported = json.loads((output / "facies_by_id.json").read_text(encoding="utf-8"))
            self.assertEqual(exported["by_id"]["DEMO-002"], "firm")

    def test_packaged_demo_figure_inputs(self):
        package = files("gpmplot.demo")
        for name in ("figure.py", "data.csv", "config.yaml",
                     "presentation.json", "style.json", "facies.json",
                     "target.yaml", "generate.py"):
            self.assertTrue(package.joinpath(name).is_file(), name)
        with package.joinpath("data.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 60)
        self.assertEqual(len({row["record_id"] for row in rows}), 60)
        rules = json.loads(package.joinpath("facies.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual([rule["thresholds"] for rule in rules["axes"]],
                         [[27.5], [2.3]])

    def test_facies_class_count_derives_six_regions_and_preserves_points(self):
        import matplotlib.pyplot as plt

        rules = {"axes": [
            {"response": "hardness_supplied", "kind": "synthetic",
             "class_count": 2, "thresholds": [30], "labels": ["low", "high"],
             "source": "test threshold", "value_origin": "measured"},
            {"response": "expansion_supplied", "kind": "synthetic",
             "class_count": 3, "thresholds": [1.8, 2.5],
             "labels": ["small", "medium", "large"]}]}
        style = {"facies": {"colors": ["#111111", "#222222", "#333333",
                                         "#444444", "#555555", "#666666"],
                            "fill_visible": True,
                            "boundary_styles": {"R1": {"visible": True},
                                                "R2": {"visible": True}}}}
        baseline = validate(self.rows, self.cfg)["rows"]
        fig, axes = plot(self.rows, self.cfg, density=False,
                         response_facies=rules, style=style)
        self.assertEqual(fig.gpm.facies["facies_count"], 6)
        self.assertEqual(sum(fig.gpm.facies["counts"].values()), 4)
        self.assertEqual(fig.gpm.facies["axes"][1]["class_count"], 3)
        self.assertEqual(fig.gpm.facies["axes"][0]["source"], "test threshold")
        self.assertEqual(len(fig.gpm.facies["regions"]), 6)
        self.assertIsNone(fig.gpm.facies["regions"][0]["intervals"]["hardness_supplied"]["lower"])
        self.assertTrue(fig.gpm.facies["regions"][0]["intervals"]["hardness_supplied"]["upper_inclusive"])
        self.assertEqual(len(fig.gpm.artists["facies_boundaries"]), 3)
        self.assertEqual(len(axes[2].patches) - 1, 6)
        np.testing.assert_allclose(axes[2].collections[0].get_offsets()[0],
                                   [baseline[0]["D_x"], baseline[0]["D_y"]])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "class_count"):
            plot(self.rows, self.cfg, response_facies={"axes": [
                {**rules["axes"][0], "class_count": 3}, rules["axes"][1]]},
                style=style)

    def test_reference_point_explicit_values_style_and_evidence(self):
        import matplotlib.pyplot as plt
        from matplotlib.colors import to_rgba
        row = self.rows[0]
        inputs = {spec.name: float(row[spec.name]) for spec in self.cfg.input_specs}
        responses = {spec.column: float(row[spec.column]) for spec in self.cfg.responses}
        reference = {"id": "ref1", "label": "Published reference",
                     "status": "source_validated", "source": "source table",
                     "inputs": inputs, "responses": responses,
                     "marker": {"marker": "D", "size": 90, "color": "#123456"}}
        fig, axes = plot(self.rows, self.cfg, density=False)
        original = axes[2].collections[0].get_offsets().copy()
        artists = add_reference_points(fig, axes, self.cfg, [reference])
        self.assertEqual(len(artists["ref1"]), 3)
        np.testing.assert_allclose(artists["ref1"][2].get_facecolors()[0],
                                   to_rgba("#123456"))
        np.testing.assert_allclose(axes[2].collections[0].get_offsets(), original)
        self.assertEqual(fig.gpm.reference_points[0]["responses"]["hardness_supplied"]["unit"], "N")
        plt.close(fig)
        fig, axes = plot(self.rows, self.cfg, density=False)
        with self.assertRaisesRegex(ValueError, "requires a source"):
            add_reference_points(fig, axes, self.cfg, [{**reference, "source": ""}])
        plt.close(fig)

    def test_panel_gap_controls_vertex_separation_without_moving_data(self):
        import matplotlib.pyplot as plt
        fig, axes = plot(self.rows, self.cfg, panel_gap=.25, density=False)
        self.assertAlmostEqual(fig.gpm.panel_gap, .25, places=5)
        self.assertAlmostEqual(fig.gpm.horizontal_gap, .25, places=5)
        self.assertEqual(len(axes), 3)
        from gpmplot.diagram_style import TRI
        tri_side = np.linalg.norm(axes[0].transData.transform(TRI[1]) -
                                  axes[0].transData.transform(TRI[0]))
        diamond_vertices = axes[2].patches[0].get_xy()
        diamond_side = np.linalg.norm(axes[2].transData.transform(diamond_vertices[1]) -
                                      axes[2].transData.transform(diamond_vertices[0]))
        self.assertAlmostEqual(tri_side / diamond_side, 1, places=5)
        base_y = axes[0].transData.transform(TRI[0])[1]
        bottom_y = axes[2].transData.transform(diamond_vertices[0])[1]
        self.assertAlmostEqual((bottom_y - base_y) / diamond_side,
                               np.sqrt(3) * .25 / 2, places=5)
        self.assertAlmostEqual(axes[2].collections[0].get_offsets()[0, 0],
                               validate(self.rows, self.cfg)["rows"][0]["D_x"])
        plt.close(fig)
        with self.assertRaisesRegex(ValueError, "panel_gap"):
            plot(self.rows, self.cfg, panel_gap=-.01)

    @unittest.skipUnless(importlib.util.find_spec("mplcursors"), "optional extra gpmplot[interactive]")
    def test_interactive_id_contract(self):
        import matplotlib.pyplot as plt
        fig, axes = plot(self.rows, self.cfg, density=False, interactive=True)
        self.assertIsNotNone(fig.gpm.cursor)
        from types import SimpleNamespace
        annotation = SimpleNamespace(text=None, set_text=lambda value: setattr(annotation, "text", value))
        fig.gpm.select_record(SimpleNamespace(artist=axes[0].collections[0], annotation=annotation))
        self.assertIn("DEMO-001", annotation.text)
        self.assertIn("Hardness", annotation.text)
        fig.canvas.draw()
        plt.close(fig)

    def test_version_has_one_value_everywhere(self):
        import re

        import gpmplot
        from gpmplot.cli import main
        root = Path(__file__).resolve().parents[1]
        declared = re.search(r'^version = "([^"]+)"$',
                             (root / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
        cited = re.search(r"^version: (\S+)$",
                          (root / "CITATION.cff").read_text(encoding="utf-8"), re.M)[1]
        self.assertEqual(gpmplot.__version__, declared)
        self.assertEqual(cited, declared)
        from contextlib import redirect_stdout
        from io import StringIO
        printed = StringIO()
        with redirect_stdout(printed), self.assertRaises(SystemExit):
            main(["--version"])
        self.assertEqual(printed.getvalue().strip(), f"gpmplot {declared}")

    def test_ci_tests_the_declared_minimum_versions(self):
        import re

        root = Path(__file__).resolve().parents[1]
        project = (root / "pyproject.toml").read_text(encoding="utf-8")
        floors = dict(re.findall(r'"([A-Za-z]+)>=([0-9.]+)"', project))
        pinned = dict(re.findall(r'"([A-Za-z]+)==([0-9.]+)"',
                                 (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")))
        def release(text):
            """Version numbers without trailing zeros, so 3.10 equals 3.10.0."""
            parts = [int(part) for part in text.split(".")]
            while parts and parts[-1] == 0:
                parts.pop()
            return parts

        for name in ("numpy", "matplotlib", "PyYAML", "mplcursors"):
            self.assertEqual(release(pinned[name]), release(floors[name]), name)

    def test_package_imports_only_declared_dependencies(self):
        import ast
        import sys

        found = set()
        for path in (DEMO.parent).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    found |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    found.add(node.module.split(".")[0])
        self.assertEqual(found - set(sys.stdlib_module_names) - {"gpmplot"},
                         {"numpy", "matplotlib", "yaml", "mplcursors"})

    def test_compact_layout_and_point_alignment(self):
        import matplotlib.pyplot as plt

        from gpmplot.diagram_style import TRI

        fig, axes = plot(self.rows, self.cfg, density=False, panel_gap=.08)
        fig.canvas.draw()
        vertices = [ax.transData.transform(TRI[:3])
                    for ax in axes[:2]]
        diamond = axes[2].transData.transform(axes[2].patches[0].get_xy()[:4])
        side = np.linalg.norm(diamond[1] - diamond[0])
        for triangle in vertices:
            self.assertAlmostEqual(np.linalg.norm(triangle[1] - triangle[0]) / side,
                                   1, places=5)
        self.assertAlmostEqual((vertices[1][0, 0] - vertices[0][1, 0]) / side,
                               .08, places=5)
        self.assertAlmostEqual(fig.gpm.panel_gap, .08, places=5)
        point = axes[0].collections[0]
        actual = point.get_offset_transform().transform(point.get_offsets()[0])
        row = validate(self.rows, self.cfg)["rows"][0]
        expected = axes[0].transData.transform(
            [row["A_x"], row["A_y"]])
        np.testing.assert_allclose(actual, expected, atol=1e-6)
        plt.close(fig)


if __name__ == "__main__":
    unittest.main()
