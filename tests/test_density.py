"""Checks for DTPM frequency options and linked-group display."""

import unittest

import numpy as np

from gpmplot.density import METHODS, affine_cell_collection, classify_occupancy  # noqa: E402
from gpmplot import plot, ternary_to_xy, response_to_diamond  # noqa: E402
from demo_cases import demo_config, demo_rows, four_records  # noqa: E402


class DensityDisplay(unittest.TestCase):
    def test_frequency_formulas_and_domain_vertices(self):
        values = [np.array([1, 2, 4, 8])]
        self.assertEqual(classify_occupancy(values, method="linear", classes=2).breaks,
                         (1.0, 4.5, 8.0))
        np.testing.assert_allclose(
            classify_occupancy(values, method="geometric", classes=2).breaks,
            (1., np.sqrt(8.), 8.))
        self.assertEqual(classify_occupancy(values, method="quantile", classes=2).breaks,
                         (1.0, 3.0, 8.0))
        triangle = affine_cell_collection(ternary_to_xy(np.array([[1., 0., 0.],
                                                                    [0., 1., 0.],
                                                                    [0., 0., 1.]])),
                                           panel=0, bins=2)
        self.assertEqual(int(triangle.get_array().sum()), 3)
        self.assertTrue(all(len(path.vertices) in (4, 5) for path in triangle.get_paths()))

    def test_shared_frequency_classes_and_ties(self):
        panels = [np.array([1, 1, 2, 3]), np.array([1, 2, 2]), np.array([3, 4])]
        for method in METHODS:
            with self.subTest(method=method):
                scale = classify_occupancy(panels, method=method, classes=4)
                self.assertEqual(scale.occupied_cells, 9)
                self.assertEqual(scale.observations, 19)
                self.assertEqual(sum(scale.cell_counts), 9)
                self.assertGreaterEqual(len(scale.breaks), 2)
        tied = classify_occupancy([np.ones(7)], method="quantile")
        self.assertEqual(tied.cell_counts, (7,))
        self.assertEqual(tied.observations, 7)

    def test_plot_options_preserve_linked_ids(self):
        cfg = demo_config()
        rows = demo_rows()
        fig, axes = plot(rows, cfg, density={"method": "quantile"},
                         selected_ids=["DEMO-001"])
        self.assertEqual(fig.gpm.density_scale.method, "quantile")
        self.assertEqual(len(axes), 3)
        self.assertTrue(all(any(text.get_text() == "DEMO-001" for text in ax.texts)
                            for ax in axes))
        import matplotlib.pyplot as plt
        plt.close(fig)

    def test_shape_following_cells_conserve_records_on_boundaries(self):
        rng = np.random.default_rng(20261208)
        shares = rng.dirichlet([1, 1, 1], 1000)
        shares = np.vstack((shares, np.eye(3), [.5, .5, 0], [0, .5, .5]))
        ternary = ternary_to_xy(shares)
        for panel in (0, 1):
            coll = affine_cell_collection(ternary, panel=panel, bins=12)
            self.assertEqual(int(coll.get_array().sum()), len(shares))
        uv = np.vstack((rng.random((1000, 2)), np.eye(2), [1, 1], [0, 0]))
        diamond = response_to_diamond(uv, np.array([[0, 1], [0, 1]]))
        coll = affine_cell_collection(diamond, panel=2, bins=12)
        self.assertEqual(int(coll.get_array().sum()), len(uv))

    def test_shape_following_plot_exports_same_ids(self):
        cfg = demo_config()
        rows = demo_rows()
        fig, axes = plot(rows, cfg, density={"geometry": "affine"},
                         selected_ids=["DEMO-001"])
        self.assertEqual(fig.gpm.density_scale.observations, 180)
        self.assertTrue(all(any(text.get_text() == "DEMO-001" for text in ax.texts)
                            for ax in axes))
        import matplotlib.pyplot as plt
        plt.close(fig)
        rows = four_records()
        for row in rows:
            row["batch"] = "A" if row["record_id"] in ("DEMO-001", "DEMO-002") else "B"
        fig, _ = plot(rows, cfg, density=False, group_by="batch")
        self.assertEqual(len(fig.legends[0].texts), 2)
        plt.close(fig)

    def test_density_and_layer_mappings_reject_unknown_keys(self):
        from gpmplot.plotting import DENSITY_OPTIONS, density_options, layer_options
        self.assertEqual(density_options(None), (None, DENSITY_OPTIONS))
        self.assertEqual(density_options({"bins": 8}), (True, {**DENSITY_OPTIONS, "bins": 8}))
        self.assertEqual(density_options({"enabled": None})[0], None)
        for bad in ({"bin": 8}, {"enabled": "yes"}, "on"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                density_options(bad)
        with self.assertRaisesRegex(ValueError, "Unknown layer"):
            layer_options({"crosing": "x"})
        with self.assertRaisesRegex(ValueError, "Unknown layer"):
            plot(four_records(), demo_config(), layers={"path": []})


if __name__ == "__main__":
    unittest.main()
