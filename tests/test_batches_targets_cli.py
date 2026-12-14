"""Batched markers, drawn targets, labels and the command line, checked with Demo."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgba

import geopropmap
from geopropmap import (load_config, load_matrix_config, load_target, plot, query_target, read_csv,
                     render_profile, resolve_style, with_labels)
from geopropmap.cli import main
from geopropmap.points import record_positions

CASE = Path(geopropmap.__file__).resolve().parent / "demo"
BATCH = {"markers": {"batch_threshold": 0}}


class DemoCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_csv(CASE / "data.csv")
        cls.config = load_config(CASE / "config.yaml")
        cls.facies = json.loads((CASE / "facies.json").read_text(encoding="utf-8"))
        cls.target = load_target(CASE / "target.yaml")
        cls.matrices = json.loads((CASE / "matrix_data.json").read_text(encoding="utf-8"))
        cls.matrix_config = load_matrix_config(CASE / "matrix_config.yaml")

    def tearDown(self):
        plt.close("all")


class BatchedMarkers(DemoCase):
    def appearance(self, fig):
        """Map (panel, ID) to position, area and fill for both drawing routes."""
        found = {}
        for panel, ax in enumerate(fig.dtpm_artists["axes"]):
            for rid, (xy, size) in record_positions(fig, ax).items():
                found[panel, rid] = [*xy, size]
        return found

    def test_batches_keep_position_area_and_order(self):
        for architecture in ("dtpm", "trpm"):
            for options in ({}, {"response_facies": self.facies}, {"group_by": "scenario"}):
                with self.subTest(architecture=architecture, options=list(options)):
                    one, _ = plot(self.rows, self.config, density=False,
                                  architecture=architecture, **options)
                    many, axes = plot(self.rows, self.config, density=False, style=BATCH,
                                      architecture=architecture, **options)
                    self.assertFalse(one.dtpm_artists["batches"])
                    self.assertEqual(len(many.dtpm_artists["batches"]), 3)
                    a, b = self.appearance(one), self.appearance(many)
                    self.assertEqual(set(a), set(b))
                    for key in a:
                        np.testing.assert_allclose(a[key], b[key])
                    singles = [(rid, artist) for artist, rid in one.dtpm_artists["points"].items()
                               if artist.axes is one.dtpm_artists["axes"][1]]
                    batch = many.dtpm_artists["batches"][1]
                    # TRPM keeps open markers out of the batch; Demo has none in B.
                    self.assertEqual(batch.ids, [rid for rid, _ in singles])
                    np.testing.assert_allclose(
                        batch.main.get_facecolor(),
                        [artist.get_facecolor()[0] for _, artist in singles])

    def test_rendered_images_agree(self):
        pictures = []
        for style in ({}, BATCH):
            fig, _ = plot(self.rows, self.config, density=False, style=style)
            fig.canvas.draw()
            pictures.append(np.asarray(fig.canvas.buffer_rgba()).astype(float)[..., :3])
        self.assertLess(np.abs(pictures[0] - pictures[1]).mean(), .05)

    def test_threshold_and_selection(self):
        fig, _ = plot(self.rows, self.config, density=False, selected_ids=["DEMO-001"], style=BATCH)
        self.assertEqual(set(fig.dtpm_artists["points"].values()), {"DEMO-001"})
        self.assertTrue(all("DEMO-001" not in b.ids for b in fig.dtpm_artists["batches"]))
        for limit in (None, 60):
            fig, _ = plot(self.rows, self.config, density=False,
                          style={"markers": {"batch_threshold": limit}})
            self.assertFalse(fig.dtpm_artists["batches"])
        for limit in (-1, 1.5, True, "many"):
            with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "batch_threshold"):
                resolve_style({"markers": {"batch_threshold": limit}})

    def test_facies_focus_raises_one_class_and_restores(self):
        fig, _ = plot(self.rows, self.config, response_facies=self.facies, style=BATCH)
        batch = fig.dtpm_artists["batches"][2]
        before, label = batch.offsets(), fig.dtpm_facies["labels"][0]
        fig.dtpm_set_facies(label)
        self.assertEqual(len(batch.front.get_offsets()), fig.dtpm_facies["counts"][label])
        self.assertGreater(batch.front.get_zorder(), batch.main.get_zorder())
        self.assertLess(batch.main.get_alpha(), batch.front.get_alpha())
        for index in range(len(batch.front.get_offsets())):
            rid = batch.record_id(batch.front, index)
            self.assertEqual(fig.dtpm_facies["by_id"][rid], label)
            np.testing.assert_allclose(batch.front.get_facecolor()[index, :3],
                                       to_rgba(fig.dtpm_facies["color_by_id"][rid])[:3])
        np.testing.assert_allclose(batch.offsets(), before)
        fig.dtpm_set_facies(None)
        np.testing.assert_allclose(batch.main.get_offsets(), before)
        self.assertEqual(len(batch.front.get_offsets()), 0)

    def test_click_on_a_batched_marker(self):
        try:
            import mplcursors  # noqa: F401
        except ImportError:
            self.skipTest("mplcursors is optional")
        fig, axes = plot(self.rows, self.config, density=False, interactive=True, style=BATCH)
        batch = fig.dtpm_artists["batches"][1]
        note = SimpleNamespace(text=None)
        note.set_text = lambda value: setattr(note, "text", value)
        for index in (4, 7):
            count = [len(ax.collections) for ax in axes]
            fig.dtpm_select_record(SimpleNamespace(artist=batch.main, index=index, annotation=note))
            self.assertTrue(note.text.startswith(batch.ids[index]))
        self.assertEqual([len(ax.collections) for ax in axes], count)
        ring = axes[2].collections[-1]
        np.testing.assert_allclose(ring.get_offsets()[0],
                                   record_positions(fig, axes[2])[batch.ids[7]][0])

    def test_supplied_probability_colors_batches(self):
        from dataclasses import replace
        config = replace(self.config, responses=tuple(
            replace(spec, kind="descriptor") for spec in self.config.responses))
        rows = [{**row, "p": i / 59, "ok": i != 3} for i, row in enumerate(self.rows)]
        fig, _ = plot(rows, config, mode="H", style=BATCH, hybrid={
            "probability_column": "p", "support_column": "ok", "calibration_source": "synthetic"})
        batch = fig.dtpm_artists["batches"][2]
        colors = dict(zip(batch.ids, batch.main.get_facecolor()))
        np.testing.assert_allclose(colors["DEMO-001"][:3], plt.get_cmap("viridis")(0.0)[:3])
        np.testing.assert_allclose(colors[rows[3]["record_id"]][:3], to_rgba("#9aa5ad")[:3])


class DrawnTarget(DemoCase):
    def test_target_matches_the_exact_query(self):
        for architecture in ("dtpm", "trpm", "cmfm"):
            matrix = architecture == "cmfm"
            rows = self.matrices if matrix else self.rows
            config = self.matrix_config if matrix else self.config
            expected = [row["record_id"] for row in
                        query_target(rows, config, self.target)["rows"]]
            for style in ({}, BATCH):
                with self.subTest(architecture=architecture, style=bool(style)):
                    options = {} if matrix else {"density": False}
                    fig, axes = plot(rows, config, architecture=architecture, style=style,
                                     target=self.target, **options)
                    self.assertTrue(expected)
                    self.assertEqual(fig.dtpm_target["ids"], expected)
                    rings = fig.dtpm_artists["target"]["members"]
                    self.assertEqual(len(rings), 1 if matrix else 3)
                    self.assertEqual(len(rings[-1].get_offsets()), len(expected))
                    region = fig.dtpm_artists["target"]["region"].get_path()
                    positions = record_positions(fig, axes[-1])
                    inside = {rid for rid, (xy, _) in positions.items()
                              if region.contains_point(xy)}
                    self.assertEqual(inside, set(expected))

    def test_target_outside_or_cut_by_the_display(self):
        low, high = self.config.responses[0].bounds
        fig, _ = plot(self.rows, self.config, density=False,
                      target=[[low - 10, high + 10], self.target[1]])
        self.assertTrue(fig.dtpm_target["clipped_by_display"])
        fig, _ = plot(self.rows, self.config, density=False,
                      target=[[high + 1, high + 2], self.target[1]])
        self.assertIsNone(fig.dtpm_artists["target"]["region"])
        self.assertEqual(fig.dtpm_target["n_matches"], 0)
        with self.assertRaisesRegex(ValueError, "ordered closed intervals"):
            plot(self.rows, self.config, density=False, target=[[2, 1], [1, 2]])

    def test_target_style_is_checked(self):
        for changes, name in (({"linestyle": "wave"}, "linestyle"),
                              ({"legend_location": "there"}, "legend_location"),
                              ({"color": "nocolor"}, "color"), ({"fill_alpha": 2}, "fill_alpha"),
                              ({"unknown": 1}, "unknown")):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                resolve_style({"target": changes})

    def test_proportional_target_follows_the_stretch(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = render_profile(self.rows, self.config, Path(tmp), "Demo", target=self.target,
                                     presentation_overrides={"export_formats": ["png"],
                                                             "export_dpi": 60})
            saved = json.loads((Path(tmp) / "target_by_id.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["ids"], summary["target"]["ids"])


class MatrixColorBar(DemoCase):
    def test_bar_is_right_of_the_diamond_for_one_or_more_rows(self):
        from geopropmap import resolve_profile
        ids = [row["record_id"] for row in self.matrices]
        for style in (None, resolve_profile("demo", "cmfm")[0]):
            for count in (1, 2, 4):
                with self.subTest(profile=style is not None, count=count):
                    fig, axes = plot(self.matrices, self.matrix_config, architecture="cmfm",
                                     matrix_ids=ids[:count], style=style)
                    fig.canvas.draw()
                    bar = fig.dtpm_artists["colorbar"].ax.get_window_extent()
                    corners = axes[-1].transData.transform(axes[-1].patches[0].get_xy()[:4])
                    self.assertGreater(bar.x0, corners[:, 0].max())
                    self.assertGreater(bar.y1, corners[:, 1].min())
                    self.assertLess(bar.y0, corners[:, 1].max())
                    self.assertGreater(bar.y0, max(ax.get_window_extent().y1 for ax in axes[:-1]))


class Labels(DemoCase):
    def test_labels_change_only_the_names_shown(self):
        config = with_labels(self.config, {"starch": "Corn starch", "hardness_supplied": "Firmness"})
        self.assertEqual(config.input_specs[0].name, "starch")
        self.assertEqual(config.input_specs[0].display_name, "Corn starch")
        self.assertEqual(config.responses[0].display_name, "Firmness")
        self.assertEqual(with_labels(self.matrix_config, {"hardness_supplied": "Firmness"})
                         .responses[0].label, "Firmness")
        fig, _ = plot(self.rows, config, density=False)
        texts = " ".join(item.get_text() for item in fig.findobj(matplotlib.text.Text))
        self.assertIn("Corn starch", texts)
        self.assertIn("Firmness", texts)
        for bad in ({"missing": "x"}, {"starch": ""}, ["starch"]):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "labels"):
                with_labels(self.config, bad)


class CommandLine(DemoCase):
    def run_plot(self, folder, *options, matrix=False):
        data, config = (("matrix_data.json", "matrix_config.yaml") if matrix else
                        ("data.csv", "config.yaml"))
        style = Path(folder) / "style.json"
        style.write_text(json.dumps({"export": {"formats": ["png"], "dpi": 50},
                                     "facies_view": {"export_formats": ["png"], "export_dpi": 50,
                                                     "contact_sheet": False}}), encoding="utf-8")
        out = Path(folder) / "out"
        self.assertEqual(main(["plot", "--data", str(CASE / data), "--config", str(CASE / config),
                               "--out", str(out), "--style", str(style), *options]), 0)
        return out

    def test_every_layer_keeps_the_demo_presentation(self):
        facies = ["--response-facies", str(CASE / "facies.json")]
        target = ["--target", str(CASE / "target.yaml")]
        cases = (["--select", "DEMO-001"], ["--group-by", "scenario"], facies,
                 [*facies, "--facies-focus", "Low H | Low E"], ["--density", "on"],
                 ["--density", "on", "--density-geometry", "piper", "--density-bins", "8"],
                 ["--panel-gap", "0.4"], target, ["--architecture", "trpm", *target, *facies])
        for options in cases:
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                out = self.run_plot(tmp, *options)
                manifest = json.loads((out / "profile_manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["profile"], "demo")
                self.assertEqual(manifest["presentation"]["export_dpi"], 50)
                name = "TRPM" if "trpm" in options else "DTPM"
                self.assertEqual([path.name for path in out.glob("*.png")], [f"{name}.png"])
                self.assertTrue((out / "coordinates.csv").is_file())
                if "--density" in options:
                    summary = json.loads((out / "density_summary.json").read_text(encoding="utf-8"))
                    self.assertEqual(summary["bins_per_side"], 8 if "8" in options else 12)
                if "--target" in options:
                    self.assertTrue((out / "target_by_id.json").is_file())

    def test_generic_layout_remains_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_plot(tmp, "--layout", "standard", "--select", "DEMO-001")
            self.assertFalse((out / "profile_manifest.json").exists())
            self.assertTrue((out / "DTPM.png").is_file())

    def test_cmfm_target_figure_and_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_plot(tmp, "--architecture", "cmfm", "--target", str(CASE / "target.yaml"),
                                matrix=True)
            drawn = json.loads((out / "target_by_id.json").read_text(encoding="utf-8"))["ids"]
            self.assertEqual(main(["query-target", "--architecture", "cmfm",
                                   "--data", str(CASE / "matrix_data.json"),
                                   "--config", str(CASE / "matrix_config.yaml"),
                                   "--target", str(CASE / "target.yaml"), "--out", tmp]), 0)
            self.assertEqual([row["record_id"] for row in read_csv(Path(tmp) / "target_matches.csv")],
                             drawn)


class P02Module(unittest.TestCase):
    def test_import_has_no_side_effects(self):
        from geopropmap.p02 import figure
        self.assertTrue(callable(figure.main))
        self.assertFalse(plt.get_fignums())


if __name__ == "__main__":
    unittest.main()
