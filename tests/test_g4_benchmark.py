"""G4 comparator contract on synthetic records only."""

import sys
import unittest
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from geopropmap import load_config, read_csv  # noqa: E402
from geopropmap.benchmark import (measure_views, numeric_access_rows,
                               render_matched_views)  # noqa: E402


BASE = Path(__file__).resolve().parents[1] / "examples"


class G4SyntheticComparatorContract(unittest.TestCase):
    def test_matched_records_and_deterministic_graphic_metrics(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_dense_v02.csv")
        report, views = render_matched_views(rows, cfg, selected_id="D001")
        numeric = numeric_access_rows(report)
        self.assertEqual(len(numeric), 60)
        self.assertEqual(len({r["record_id"] for r in numeric}), 60)
        x = np.array([[float(row[s.name]) for s in cfg.input_specs] for row in rows])
        scale = x.std(axis=0)
        scale[scale == 0] = 1
        reference = (x-x.mean(axis=0))/scale
        try:
            first = measure_views(report, views, reference)
            second = measure_views(report, views, reference)
            self.assertEqual(first, second)
            self.assertEqual(first["n_visible_rows"], 60)
            self.assertTrue(first["id_lookup"]["numeric_lookup_complete"])
            self.assertEqual(first["views"]["dtpm"]["0"],
                             first["views"]["unlinked"]["0"])
            self.assertEqual(first["views"]["dtpm"]["1"],
                             first["views"]["unlinked"]["1"])
            self.assertEqual(first["views"]["unlinked"]["2"]["knn_jaccard"],
                             first["views"]["scatter_table"]["2"]["knn_jaccard"])
            with self.assertRaisesRegex(ValueError, "reference_x_scaled"):
                measure_views(report, views, np.zeros((59, 6)))
        finally:
            for fig, _ in views.values():
                plt.close(fig)

    def test_out_of_bound_row_retained_numerically(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        report, views = render_matched_views(rows, cfg, selected_id="S001")
        numeric = numeric_access_rows(report)
        self.assertEqual(len(numeric), 4)
        self.assertEqual(sum(r["input_above_upper"] for r in numeric), 1)
        x = np.array([[float(row[s.name]) for s in cfg.input_specs]
                      for row in rows if row["record_id"] != "S004"])
        reference = (x-x.mean(axis=0))/np.where(x.std(axis=0) == 0, 1, x.std(axis=0))
        try:
            metrics = measure_views(report, views, reference)
            self.assertEqual(metrics["n_visible_rows"], 3)
            self.assertEqual(metrics["n_excluded_input_bounds"], 1)
        finally:
            for fig, _ in views.values():
                plt.close(fig)

    def test_response_outside_display_is_numeric_only_for_response_metrics(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        rows = read_csv(BASE / "synthetic_v02.csv")
        rows[1]["hardness_supplied"] = "50"
        report, views = render_matched_views(rows, cfg, selected_id="S001")
        x = np.array([[float(row[s.name]) for s in cfg.input_specs]
                      for row in rows if row["record_id"] != "S004"])
        reference = (x-x.mean(axis=0))/np.where(x.std(axis=0) == 0, 1, x.std(axis=0))
        try:
            metrics = measure_views(report, views, reference)
            self.assertTrue(numeric_access_rows(report)[1]["response_outside_display"])
            self.assertEqual(metrics["views"]["dtpm"]["0"]["n_visible"], 3)
            self.assertEqual(metrics["views"]["dtpm"]["2"]["n_visible"], 2)
            self.assertEqual(metrics["views"]["scatter_table"]["2"]["n_visible"], 2)
            self.assertEqual(len(views["dtpm"][1][2].collections), 2)
        finally:
            for fig, _ in views.values():
                plt.close(fig)

        rows[1]["moisture"] = "19"  # below the declared lower display bound
        report, views = render_matched_views(rows, cfg, selected_id="S001")
        self.assertEqual(len(numeric_access_rows(report)), 4)
        self.assertEqual(report["n_below_lower"], 1)
        self.assertTrue(numeric_access_rows(report)[1]["input_below_lower"])
        x = np.array([[float(row[s.name]) for s in cfg.input_specs]
                      for row in rows if row["record_id"] in ("S001", "S003")])
        reference = (x-x.mean(axis=0))/np.where(x.std(axis=0) == 0, 1, x.std(axis=0))
        try:
            metrics = measure_views(report, views, reference)
            self.assertEqual(metrics["n_visible_rows"], 2)
            self.assertEqual(metrics["n_excluded_input_bounds"], 2)
        finally:
            for fig, _ in views.values():
                plt.close(fig)


if __name__ == "__main__":
    unittest.main()
