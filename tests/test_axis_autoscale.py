"""Autoscale must spread visible points and retain recoverable source values."""

import sys
import unittest
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from geopropmap import (AXIS_NAMES, inverse_ternary_focus, load_config, plot,
                     read_csv, resolve_style, validate, xy_to_ternary)


BASE = Path(__file__).resolve().parents[1] / "examples"


class AxisAutoscaleContract(unittest.TestCase):
    def test_all_eight_axes_are_independent_and_originals_recover(self):
        cfg = load_config(BASE / "synthetic_v02.yaml")
        data = read_csv(BASE / "synthetic_v02.csv")
        original = {row["record_id"]: row for row in validate(data, cfg)["rows"]}
        for axis in AXIS_NAMES:
            style = {"axis_autoscale": {axis: {"enabled": True,
                                                "padding_fraction": .12}}}
            fig, axes = plot(data, cfg, density=False, style=style)
            meta = fig.dtpm_axis_scale
            active = {f"{panel}{i+1}" for panel in ("A", "B")
                      for i, enabled in enumerate(meta[panel]["enabled"]) if enabled}
            active.update(f"R{i+1}" for i, enabled in enumerate(meta["R"]["enabled"]) if enabled)
            self.assertEqual(active, {axis})
            self.assertEqual(original, {row["record_id"]: row
                                        for row in validate(data, cfg)["rows"]})
            if axis[0] in ("A", "B"):
                panel = axis[0]
                points = [(artist, rid) for artist, rid in fig.dtpm_artists["points"].items()
                          if artist.axes is axes[0 if panel == "A" else 1]]
                for artist, rid in points:
                    focused = artist.get_offsets()[0]
                    recovered = inverse_ternary_focus(focused, meta[panel])
                    expected = xy_to_ternary([original[rid][f"{panel}_x"],
                                              original[rid][f"{panel}_y"]])
                    np.testing.assert_allclose(recovered, expected, atol=1e-10)
            else:
                j = int(axis[1])-1
                self.assertNotEqual(meta["R"]["bounds"][j],
                                    meta["R"]["original_bounds"][j])
                self.assertEqual(meta["R"]["bounds"][1-j],
                                 meta["R"]["original_bounds"][1-j])
            plt.close(fig)

    def test_default_and_invalid_padding(self):
        style = resolve_style({})
        self.assertTrue(all(not style["axis_autoscale"][name]["enabled"]
                            for name in AXIS_NAMES))
        with self.assertRaisesRegex(ValueError, "padding_fraction"):
            resolve_style({"axis_autoscale": {"A1": {"padding_fraction": 0}}})


if __name__ == "__main__":
    unittest.main()
