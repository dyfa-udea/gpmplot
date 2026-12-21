"""TRPM and CMFM expose the DTPM layers, profiles and parameters."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex

from gpmplot import (
    PROFILE_NAMES,
    FigureState,
    add_reference_points,
    find_hidden_pairs,
    load_config,
    load_matrix_config,
    matrix_records,
    plot,
    read_csv,
    render_profile,
    resolve_profile,
    resolve_style,
)
from gpmplot.cli import main as cli_main
from gpmplot.demo.generate import generate_matrices

from demo_cases import DEMO

CASE = DEMO


class Views(unittest.TestCase):
    def setUp(self):
        self.rows = read_csv(CASE / "data.csv")
        self.config = load_config(CASE / "config.yaml")
        self.matrices = json.loads((CASE / "matrix_data.json").read_text(encoding="utf-8"))
        self.matrix_config = load_matrix_config(CASE / "matrix_config.yaml")
        self.facies = json.loads((CASE / "facies.json").read_text(encoding="utf-8"))

    def tearDown(self):
        plt.close("all")

    def test_every_architecture_records_its_state_in_fig_gpm(self):
        for architecture, rows, config in (("dtpm", self.rows, self.config),
                                           ("trpm", self.rows, self.config),
                                           ("cmfm", self.matrices, self.matrix_config)):
            with self.subTest(architecture=architecture):
                fig, axes = plot(rows, config, architecture=architecture, density=False)
                self.assertIsInstance(fig.gpm, FigureState)
                self.assertEqual(fig.gpm.architecture, architecture)
                self.assertTrue(fig.gpm.artists["points"])
                self.assertFalse([name for name in vars(fig) if name.startswith("dtpm_")])

    @staticmethod
    def offsets(fig, ax):
        """Map record IDs to drawn positions in one panel."""
        return {rid: np.asarray(artist.get_offsets()[0])
                for artist, rid in fig.gpm.artists["points"].items() if artist.axes is ax}

    def test_trpm_positions_match_ratios_computed_by_hand(self):
        fig, axes = plot(self.rows, self.config, architecture="trpm", density=False)
        drawn = self.offsets(fig, axes[0])
        for row in self.rows:
            a, b, c = (float(row[name]) for name in ("starch", "protein", "fiber"))
            u, v = a / (a + b + c), b / (b + c)
            np.testing.assert_allclose(drawn[row["record_id"]],
                                       [(u - v) / 2**.5, (u + v - 1) / 2**.5], atol=1e-12)

    def test_trpm_focus_is_linear_and_preserves_exported_ratios(self):
        style = {"axis_autoscale": {name: {"enabled": True} for name in ("AU", "AV")}}
        plain, _ = plot(self.rows, self.config, architecture="trpm", density=False)
        fig, axes = plot(self.rows, self.config, architecture="trpm", density=False, style=style)
        (u0, u1), (v0, v1) = fig.gpm.axis_scale["A"]["bounds"]
        for rid, xy in self.offsets(fig, axes[0]).items():
            s, d = xy[1] * 2**.5 + 1, xy[0] * 2**.5
            recovered = [u0 + (s + d) / 2 * (u1 - u0), v0 + (s - d) / 2 * (v1 - v0)]
            np.testing.assert_allclose(recovered, fig.gpm.coordinates[rid]["A_uv"], atol=1e-12)
            self.assertEqual(fig.gpm.coordinates[rid]["A_uv"], plain.gpm.coordinates[rid]["A_uv"])
        self.assertEqual(fig.gpm.axis_scale["B"]["bounds"], [[0, 1], [0, 1]])

    def test_trpm_undefined_ratio_is_open_and_exclusions_match_dtpm(self):
        rows = self.rows[:4] + [
            dict(self.rows[0], record_id="U", starch=.5, protein=0, fiber=0),
            dict(self.rows[0], record_id="EMPTY", starch=0, protein=0, fiber=0),
            dict(self.rows[0], record_id="ABOVE", moisture=99),
            dict(self.rows[0], record_id="OUT", hardness_supplied=99)]
        trpm, axes = plot(rows, self.config, architecture="trpm", density=False)
        dtpm, reference = plot(rows, self.config, density=False)
        for ours, theirs in zip(axes, reference, strict=True):
            self.assertEqual(set(self.offsets(trpm, ours)), set(self.offsets(dtpm, theirs)))
        marker = next(a for a, rid in trpm.gpm.artists["points"].items()
                      if rid == "U" and a.axes is axes[0])
        self.assertEqual(len(marker.get_facecolor()), 0)
        self.assertTrue(trpm.gpm.coordinates["U"]["A_v_undefined"])

    def test_trpm_supports_dtpm_layers(self):
        density, _ = plot(self.rows, self.config, architecture="trpm", density=True)
        self.assertEqual(density.gpm.density_scale.observations, 180)
        affine, _ = plot(self.rows, self.config, architecture="trpm", density={"geometry": "affine"})
        self.assertEqual(affine.gpm.density_scale.observations, 180)
        grouped, _ = plot(self.rows, self.config, architecture="trpm", density=False,
                          group_by="scenario", figsize=(9, 9), panel_gap=.4)
        self.assertEqual(len(grouped.legends), 1)
        self.assertAlmostEqual(grouped.gpm.panel_gap, .4, places=6)

    def test_reference_point_uses_ratio_position(self):
        fig, axes = plot(self.rows, self.config, architecture="trpm", density=False)
        first = self.rows[0]
        point = {"id": "REF", "label": "ref", "status": "proposed",
                 "inputs": {s.name: float(first[s.name]) for s in self.config.input_specs},
                 "responses": {s.column: float(first[s.column]) for s in self.config.responses}}
        made = add_reference_points(fig, axes, self.config, [point])["REF"]
        for artist, ax in zip(made, axes, strict=True):
            np.testing.assert_allclose(artist.get_offsets()[0],
                                       self.offsets(fig, ax)[first["record_id"]], atol=1e-12)

    def test_style_changes_look_but_not_positions(self):
        base, axes = plot(self.rows, self.config, architecture="trpm", density=False)
        style = {"frame": {"fills": ["#ffffff", "#eeeeee", "#dddddd"]},
                 "markers": {"panels": {"A": {"color": "#ff0000", "marker": "s"}}},
                 "architectures": {"trpm_title": "OWN",
                                   "ratio_labels": {"A": ["first", None], "B": [None, None]}}}
        fig, own = plot(self.rows, self.config, architecture="trpm", density=False, style=style)
        self.assertEqual(fig._suptitle.get_text(), "OWN")
        self.assertIn("first", [text.get_text() for text in own[0].texts])
        self.assertEqual(to_hex(own[0].patches[0].get_facecolor()), "#ffffff")
        for a, b in zip(axes, own, strict=True):
            for rid, xy in self.offsets(base, a).items():
                np.testing.assert_array_equal(xy, self.offsets(fig, b)[rid])

    def test_profiles_share_identity_across_architectures(self):
        for name in PROFILE_NAMES:
            base = resolve_profile(name)[0]
            for architecture in ("trpm", "cmfm"):
                style = resolve_profile(name, architecture)[0]
                for block in ("frame", "text", "markers", "facies", "side_axes"):
                    self.assertEqual(style[block], base[block])
        with self.assertRaises(ValueError):
            resolve_profile("demo", "other")

    def test_cmfm_links_compared_matrices_and_markers(self):
        ids = ["MATRIX-02", "MATRIX-05", "MATRIX-07"]
        fig, axes = plot(self.matrices, self.matrix_config, architecture="cmfm", matrix_ids=ids)
        self.assertEqual(len(axes), 4)
        for ax, image, rid in zip(axes[:-1], fig.gpm.artists["matrices"], ids, strict=True):
            self.assertEqual(ax.get_title(), rid)
            np.testing.assert_allclose(image.get_array(), fig.gpm.matrices[rid])
        colors = fig.gpm.style["architectures"]["matrix_link_colors"]
        face = {rid: to_hex(a.get_facecolor()[0]) for a, rid in fig.gpm.artists["points"].items()}
        self.assertEqual([face[rid] for rid in ids], colors[:3])
        fig.gpm.select_record("MATRIX-09", panel=1)
        self.assertEqual(axes[1].get_title(), "MATRIX-09")
        self.assertEqual({t.get_text() for t in fig.gpm.artists["id_labels"]},
                         {"MATRIX-02", "MATRIX-09", "MATRIX-07"})
        for bad in (["NOPE"], ["MATRIX-01", "MATRIX-01"]):
            with self.assertRaises(ValueError):
                plot(self.matrices, self.matrix_config, architecture="cmfm", matrix_ids=bad)

    def test_cmfm_annotations_contrast_and_percent_range(self):
        fig, axes = plot(self.matrices, self.matrix_config, architecture="cmfm",
                         style={"architectures": {"matrix_cmap": "viridis"}})
        zero = next(t for t in axes[0].texts if t.get_text() == "0")
        self.assertEqual(zero.get_color(), "white")  # Zero is dark in viridis.
        percent = [dict(row, matrix=(np.array(row["matrix"]) * 100).tolist()) for row in self.matrices]
        from dataclasses import replace
        fig, _ = plot(percent, replace(self.matrix_config, basis="%"), architecture="cmfm")
        largest = max(np.max(row["matrix"]) for row in percent)
        self.assertAlmostEqual(fig.gpm.artists["matrix"].norm.vmax, largest)

    def test_cmfm_click_replaces_matrix(self):
        fig, axes = plot(self.matrices, self.matrix_config, architecture="cmfm", interactive=True)
        artist = next(a for a, rid in fig.gpm.artists["points"].items() if rid == "MATRIX-03")
        fig.canvas.callbacks.process("pick_event", type("Event", (), {"artist": artist})())
        self.assertEqual(axes[0].get_title(), "MATRIX-03")

    def test_cmfm_omits_points_outside_response_range(self):
        rows = [dict(self.matrices[0]), dict(self.matrices[1], hardness_supplied=99)]
        fig, _ = plot(rows, self.matrix_config, architecture="cmfm")
        self.assertEqual(set(fig.gpm.artists["points"].values()), {"MATRIX-01"})
        self.assertTrue(fig.gpm.coordinates["MATRIX-02"]["response_outside_display"])

    def test_hidden_pairs_find_the_constructed_case_only(self):
        pairs = find_hidden_pairs(self.matrices, self.matrix_config, summary_tolerance=1e-9,
                                  matrix_difference=.2)
        self.assertEqual([(p["id_1"], p["id_2"]) for p in pairs], [("MATRIX-01", "MATRIX-02")])
        self.assertAlmostEqual(pairs[0]["matrix_distance"], .4)

    def test_long_table_sums_components_and_never_assumes_zero(self):
        base = {"record_id": "X", "hardness_supplied": 20, "expansion_supplied": 2}
        rows = [dict(base, kind="Type 1", group="Class A", share=.2),
                dict(base, kind="Type 1", group="Class A", share=.1),
                dict(base, kind="Type 3", group="Class D", share=.4)]
        options = dict(row_column="kind", column_column="group", value_column="share")
        with self.assertRaisesRegex(ValueError, "unknown is not zero"):
            matrix_records(rows, self.matrix_config, **options)
        matrix = np.array(matrix_records(rows, self.matrix_config, missing="zero", **options)[0]["matrix"])
        self.assertAlmostEqual(matrix[0, 0], .3)
        self.assertAlmostEqual(matrix.sum(), .7)
        with self.assertRaises(ValueError):
            matrix_records([dict(rows[0], kind="Unlisted")], self.matrix_config, missing="zero", **options)

    def test_matrix_fixture_is_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            made = generate_matrices(Path(directory) / "m.json")
            self.assertEqual(json.loads(made.read_text(encoding="utf-8")), self.matrices)

    def test_cli_and_profile_rendering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(cli_main(["plot", "--architecture", "trpm", "--data", str(CASE / "data.csv"),
                                       "--config", str(CASE / "config.yaml"), "--out", str(root / "t")]), 0)
            self.assertEqual(json.loads((root / "t/profile_manifest.json").read_text())["profile"], "demo")
            self.assertTrue((root / "t/TRPM.png").exists())
            common = ["--architecture", "cmfm", "--data", str(CASE / "matrix_data.json"),
                      "--config", str(CASE / "matrix_config.yaml")]
            self.assertEqual(cli_main(["plot", *common, "--matrix-ids", "MATRIX-01,MATRIX-02",
                                       "--group-by", "scenario", "--out", str(root / "c")]), 0)
            self.assertTrue((root / "c/matrices.json").exists())
            with redirect_stdout(StringIO()) as stream:
                self.assertEqual(cli_main(["validate", *common]), 0)
            self.assertEqual(json.loads(stream.getvalue())["n_records"], 24)
            render_profile(self.rows, self.config, root / "o", "Case", architecture="trpm",
                           style_overrides={"frame": {"ink": "#000000"}},
                           presentation_overrides={"export_formats": ["png"], "panel_gap": .5})
            manifest = json.loads((root / "o/profile_manifest.json").read_text())
            self.assertTrue(manifest["customized"])
            self.assertEqual(manifest["style"]["frame"]["ink"], "#000000")
            with self.assertRaises(ValueError):
                render_profile(self.rows, self.config, root / "x", presentation_overrides={"typo": 1})

    def test_cmfm_hybrid_colors_survive_the_proportional_layout(self):
        from dataclasses import replace
        responses = tuple(replace(spec, kind="descriptor") for spec in self.matrix_config.responses)
        rows = [dict(row, p=i / 23, ok=True) for i, row in enumerate(self.matrices)]
        with tempfile.TemporaryDirectory() as directory:
            render_profile(rows, replace(self.matrix_config, responses=responses), Path(directory),
                           architecture="cmfm", mode="H", presentation_overrides={"export_formats": ["png"]},
                           hybrid={"probability_column": "p", "support_column": "ok",
                                   "calibration_source": "fixture"})
            self.assertTrue((Path(directory) / "hybrid_by_id.json").exists())

    def test_every_key_and_argument_is_documented(self):
        import inspect

        import gpmplot
        from gpmplot.style import DEFAULT_STYLE
        text = (Path(__file__).resolve().parents[1] / "PARAMETERS.md").read_text(encoding="utf-8")
        table = {line.split("`")[1] for line in text.splitlines() if line.startswith("| `")}
        self.assertEqual(table, set(DEFAULT_STYLE["architectures"]))
        for name in ("plot", "render_profile", "matrix_records", "find_hidden_pairs",
                     "validate_matrix", "trpm_ratios", "resolve_profile"):
            function = getattr(gpmplot, name)
            for argument in inspect.signature(function).parameters:
                self.assertIn(argument, inspect.getdoc(function), f"{name}: {argument}")

    def test_invalid_architecture_style_is_rejected(self):
        for bad in ({"matrix_vmax": -1}, {"matrix_region": [0, 0, 0, 1]}, {"matrix_columns": 0},
                    {"ratio_labels": {"A": ["x"]}}, {"matrix_cmap": "nope"},
                    {"matrix_annotation_format": "zz"}, {"unknown": 1}):
            with self.assertRaises(ValueError):
                resolve_style({"architectures": bad})


if __name__ == "__main__":
    unittest.main()
