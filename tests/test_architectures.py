"""Mathematical and cross-architecture regression checks for v3.3."""

import unittest
import sys
import tempfile
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geopropmap.architectures import (MatrixConfig, aggregate_eo_matrix,
                                   trpm_ratios, trpm_to_shares, validate_matrix)
from geopropmap.facies_view import export_facies_views
from geopropmap.cli import main as cli_main
from geopropmap.encoding import VariableSpec, encode_inputs
from geopropmap.plotting import plot
from geopropmap.schema import Config, ResponseSpec
from geopropmap.validation import validate


class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.config = Config(
            "id",
            (tuple(VariableSpec(f"a{i}", "fraction", "identity") for i in range(3)),
             tuple(VariableSpec(f"b{i}", "fraction", "identity") for i in range(3))),
            (ResponseSpec("r1", "unit", (0, 10), "measured"),
             ResponseSpec("r2", "unit", (0, 10), "measured")),
        )
        self.rows = [dict(id="one", a0=.25, a1=.1, a2=.05,
                          b0=.2, b1=.25, b2=.15, r1=3, r2=7),
                     dict(id="two", a0=.4, a1=0, a2=0,
                          b0=0, b1=0, b2=0, r1=5, r2=6)]

    def tearDown(self):
        plt.close("all")

    def test_trpm_roundtrip_and_undefined_flags(self):
        x = np.array([[.25, .1, .05, .2, .25, .15], [.4, 0, 0, 0, 0, 0]])
        encoded = encode_inputs(x, self.config.input_specs)
        ratios, undefined = trpm_ratios(encoded)
        self.assertTrue(undefined[1, 0])
        self.assertTrue(encoded.empty[1, 1])
        np.testing.assert_allclose(ratios[0, 0], [.625, 2/3])
        np.testing.assert_allclose(ratios[0, 1], [1/3, .625])
        np.testing.assert_allclose(trpm_to_shares(ratios, encoded.magnitudes,
                                                  encoded.empty, undefined), x, atol=1e-12)
        with self.assertRaises(ValueError):
            trpm_to_shares(ratios, encoded.magnitudes, encoded.empty,
                           np.zeros_like(undefined))

    def test_trpm_and_dtpm_share_response_points_and_classes(self):
        rules = {"axes": [{"response": "r1", "kind": "measured",
                            "thresholds": [4], "labels": ["low", "high"]}]}
        dtpm, _ = plot(self.rows, self.config, density=False, response_facies=rules)
        trpm, _ = plot(self.rows, self.config, architecture="trpm", response_facies=rules)
        self.assertEqual(dtpm.dtpm_facies["by_id"], trpm.dtpm_facies["by_id"])
        for row in validate(self.rows, self.config)["rows"]:
            np.testing.assert_allclose([row["D_x"], row["D_y"]],
                                       trpm.dtpm_coordinates[row["record_id"]]["R_xy"])
        self.assertEqual(trpm.dtpm_set_facies("low")["ids"], ["one"])
        custom, _ = plot(self.rows, self.config, architecture="trpm",
                         style={"architectures": {"trpm_title": "CUSTOM TRPM"}})
        self.assertEqual(custom._suptitle.get_text(), "CUSTOM TRPM")
        for rid in trpm.dtpm_coordinates:
            np.testing.assert_allclose(custom.dtpm_coordinates[rid]["R_xy"],
                                       trpm.dtpm_coordinates[rid]["R_xy"])

    def test_joint_collisions_survive_matrix_renderer(self):
        a = np.zeros((3, 4))
        b = np.zeros((3, 4))
        a[:2, :2] = [[.45, .05], [.05, .45]]
        b[:2, :2] = [[.05, .45], [.45, .05]]
        self.assertFalse(np.array_equal(a, b))
        np.testing.assert_allclose(a.sum(axis=0), b.sum(axis=0))
        np.testing.assert_allclose(a.sum(axis=1), b.sum(axis=1))
        cfg = MatrixConfig("id", ("s1", "s2", "s3"),
                           ("H", "P", "A", "R"), self.config.responses, "fraction")
        data = [dict(id="a", matrix=a.tolist(), r1=3, r2=7),
                dict(id="b", matrix=b.tolist(), r1=5, r2=6)]
        report = validate_matrix(data, cfg)
        self.assertEqual(report["matrices"].shape, (2, 3, 4))
        fig, _ = plot(data, cfg, architecture="cmfm",
                      style={"architectures": {"matrix_cmap": "plasma"}})
        self.assertEqual(fig.dtpm_artists["matrix"].get_cmap().name, "plasma")
        np.testing.assert_allclose(fig.dtpm_select_record("b"), b)
        np.testing.assert_allclose(aggregate_eo_matrix(a).sum(), a.sum())
        with self.assertRaises(ValueError):
            validate_matrix([dict(id="a", matrix=[[1, 2]], r1=3, r2=7)], cfg)

    def test_six_class_collision_and_fraction_validation(self):
        a = np.zeros((3, 4))
        b = np.zeros((3, 4))
        a[0, 1], a[1, 2] = .3, .3
        b[0, 2], b[1, 1] = .3, .3
        self.assertFalse(np.array_equal(a, b))
        np.testing.assert_allclose(aggregate_eo_matrix(a), aggregate_eo_matrix(b))
        cfg = MatrixConfig("id", ("M", "S", "N"),
                           ("H", "P", "A", "R"), self.config.responses, "fraction")
        data = [dict(id="a", matrix=a.tolist(), r1=3, r2=7),
                dict(id="b", matrix=b.tolist(), r1=5, r2=6)]
        rules = {"axes": [{"response": "r1", "kind": "measured",
                            "thresholds": [4], "labels": ["low", "high"]}]}
        fig, _ = plot(data, cfg, architecture="cmfm", response_facies=rules,
                      style={"facies_view": {"export_formats": ["png"],
                                             "contact_sheet": False}})
        self.assertEqual(fig.dtpm_set_facies("low")["ids"], ["a"])
        np.testing.assert_allclose(fig.dtpm_select_record("b"), b)
        self.assertEqual(fig.dtpm_selected_record, "b")
        self.assertEqual(fig.dtpm_axis_scale["response_units"], ["unit", "unit"])
        with tempfile.TemporaryDirectory() as directory:
            summary = export_facies_views(fig, directory)
            self.assertEqual(len(summary["facies"]), 2)
            self.assertTrue((Path(directory) / "facies_index.json").exists())
        with self.assertRaises(ValueError):
            validate_matrix([dict(id="too_much", matrix=(a*2).tolist(), r1=3, r2=7)], cfg)

    def test_geometric_and_hybrid_modes_require_supplied_evidence(self):
        descriptors = Config(self.config.id, self.config.groups,
                             (ResponseSpec("r1", "fraction", (0, 10), "descriptor"),
                              ResponseSpec("r2", "fraction", (0, 10), "descriptor")))
        data = [dict(row, probability=p, supported=s)
                for row, p, s in zip(self.rows, (.2, .8), (True, False))]
        g, _ = plot(data, descriptors, architecture="trpm", mode="G")
        self.assertEqual(g.dtpm_mode, "G")
        h, _ = plot(data, descriptors, architecture="trpm", mode="H",
                    hybrid={"probability_column": "probability",
                            "support_column": "supported",
                            "calibration_source": "training-fold calibration fixture"})
        self.assertEqual(h.dtpm_mode, "H")
        self.assertFalse(h.dtpm_hybrid_by_id["two"]["supported"])
        self.assertIn("hybrid_colorbar", h.dtpm_artists)
        with self.assertRaises(ValueError):
            plot(data, self.config, architecture="trpm", mode="H",
                 hybrid={"probability_column": "probability",
                         "support_column": "supported", "calibration_source": "fixture"})

    def test_cmfm_cli_exports_source_and_matrix_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = {"id": "id", "row_labels": ["M", "S", "N"],
                      "column_labels": ["H", "P", "A", "R"], "basis": "fraction",
                      "responses": [{"column": "r1", "unit": "unit", "bounds": [0, 10], "kind": "measured"},
                                    {"column": "r2", "unit": "unit", "bounds": [0, 10], "kind": "measured"}]}
            data = [{"id": "one", "matrix": [[.4, .1, 0, 0], [.1, .4, 0, 0], [0, 0, 0, 0]],
                     "r1": 3, "r2": 7, "source_id": "paper table fixture"}]
            (root / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
            (root / "data.json").write_text(json.dumps(data), encoding="utf-8")
            output = root / "out"
            self.assertEqual(cli_main(["plot", "--architecture", "cmfm", "--data", str(root / "data.json"),
                                       "--config", str(root / "config.yaml"), "--out", str(output)]), 0)
            self.assertTrue((output / "CMFM.svg").exists())
            self.assertTrue((output / "source_records.json").exists())
            self.assertEqual(json.loads((output / "matrices.json").read_text())
                             ["values_by_id"]["one"], data[0]["matrix"])
            self.assertEqual(json.loads((output / "source_records.json").read_text())
                             [0]["source_id"], "paper table fixture")


if __name__ == "__main__":
    unittest.main()
