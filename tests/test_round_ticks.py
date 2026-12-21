"""Round tick values: positions, labels and unchanged record coordinates."""

import unittest

import matplotlib

matplotlib.use("Agg")
import numpy as np

from gpmplot.axis_scale import linear_grid_levels, round_tick_values, ternary_grid_levels
from gpmplot.style import resolve_style


class RoundTickTests(unittest.TestCase):
    def test_values_are_round_and_inside(self):
        for low, high in ((0, 100), (61.7, 84.5), (3.6, 26.4), (9.6, 90.4), (74.5, 96.2),
                          (15, 40), (0, 30), (4, 10)):
            values = np.array(round_tick_values(low, high))
            self.assertTrue(2 <= len(values) <= 6, (low, high, values))
            self.assertTrue((values > low).all() and (values < high).all())
            step = values[1] - values[0]
            np.testing.assert_allclose(np.diff(values), step)
            np.testing.assert_allclose(values / step, np.round(values / step), atol=1e-9)

    def test_ternary_levels_recover_the_label(self):
        style = resolve_style({"side_axes": {"round_ticks": True}})
        lower = [.617, .119, .036]
        side = 1 - sum(lower)
        fitted = {"method": "subtriangle", "enabled": [True] * 3, "lower": lower,
                  "upper": [value + side for value in lower]}
        for low, levels in zip(lower, ternary_grid_levels(fitted, style), strict=True):
            actual = 100 * (low + np.array(levels) * side)
            np.testing.assert_allclose(actual / 5, np.round(actual / 5), atol=1e-9)

    def test_off_by_default(self):
        style = resolve_style(None)
        self.assertFalse(style["side_axes"]["round_ticks"])
        self.assertEqual(linear_grid_levels(3, 17, style, [.2, .4]), [.2, .4])
        self.assertEqual(ternary_grid_levels(None, style)[0], list(style["frame"]["grid_levels"]))


if __name__ == "__main__":
    unittest.main()
