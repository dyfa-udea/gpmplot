"""Independent numeric expectations for encoding, triangle and response-rhombus coordinates."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gpmplot import (  # noqa: E402
    VariableSpec, decode_inputs, diamond_to_response, encode_inputs,
    response_to_diamond, ternary_to_xy, xy_to_ternary,
)


SPECS = (
    VariableSpec("starch", "fraction", "identity"),
    VariableSpec("protein", "fraction", "identity"),
    VariableSpec("fiber", "fraction", "identity"),
    VariableSpec("moisture", "%", "minmax", (20, 30)),
    VariableSpec("temperature", "degC", "minmax", (120, 160)),
    VariableSpec("rpm", "rpm", "minmax", (100, 200)),
)
RESPONSE_BOUNDS = np.array([[10, 45], [1, 3.6]], dtype=np.float64)


class NumericalCoordinateContract(unittest.TestCase):
    def test_worked_example(self):
        source = np.array([[0.60, 0.30, 0.10, 25, 150, 125]])
        encoded = encode_inputs(source, SPECS)
        np.testing.assert_allclose(encoded.magnitudes[0], [1.0, 1.5], atol=1e-14)
        np.testing.assert_allclose(encoded.proportions[0, 0], [.6, .3, .1], atol=1e-14)
        np.testing.assert_allclose(encoded.proportions[0, 1], [1/3, 1/2, 1/6], atol=1e-14)
        np.testing.assert_allclose(ternary_to_xy(encoded.proportions[0, 0]),
                                   [.35, np.sqrt(3)*.1/2], atol=1e-14)
        np.testing.assert_allclose(ternary_to_xy(encoded.proportions[0, 1]),
                                   [7/12, np.sqrt(3)/12], atol=1e-14)
        np.testing.assert_allclose(decode_inputs(encoded, SPECS), source, atol=1e-12)
        y = np.array([28.25, 2.15])
        d = response_to_diamond(y, RESPONSE_BOUNDS)
        np.testing.assert_allclose(d, [.055946910160, -.025642333823], atol=1e-12)
        np.testing.assert_allclose(diamond_to_response(d, RESPONSE_BOUNDS), y, atol=1e-12)

    def test_seeded_roundtrip_and_empty_groups(self):
        rng = np.random.default_rng(20261208)
        x = np.column_stack((rng.random((10000, 3)),
                             rng.uniform([20, 120, 100], [30, 160, 200], (10000, 3))))
        x[0, :3] = 0
        x[1, 3:] = [20, 120, 100]
        x[2, :3] = 0
        x[2, 3:] = [20, 120, 100]
        encoded = encode_inputs(x, SPECS)
        self.assertTrue(encoded.empty[0, 0] and encoded.empty[1, 1])
        self.assertTrue(encoded.empty[2].all())
        self.assertTrue((encoded.proportions[encoded.empty] == 0).all())
        restored = decode_inputs(encoded, SPECS)
        normalized_error = np.max(np.abs((restored - x) / [1, 1, 1, 10, 40, 100]))
        self.assertLessEqual(normalized_error, 1e-10)
        self.assertLessEqual(np.max(np.abs(restored - x)), 1e-10)
        points = encoded.proportions[~encoded.empty]
        np.testing.assert_allclose(xy_to_ternary(ternary_to_xy(points)), points,
                                   atol=1e-12, rtol=0)

    def test_vertices_boundaries_and_response_directions(self):
        vertices = np.eye(3)
        np.testing.assert_allclose(ternary_to_xy(vertices),
                                   [[0, 0], [1, 0], [.5, np.sqrt(3)/2]], atol=1e-14)
        np.testing.assert_allclose(xy_to_ternary(ternary_to_xy(vertices)), vertices,
                                   atol=1e-14)
        corners = np.array([[10, 1], [45, 1], [10, 3.6], [45, 3.6]])
        diamond = response_to_diamond(corners, RESPONSE_BOUNDS)
        np.testing.assert_allclose(diamond,
                                   [[0, -1/np.sqrt(2)], [1/np.sqrt(2), 0],
                                    [-1/np.sqrt(2), 0], [0, 1/np.sqrt(2)]], atol=1e-14)
        np.testing.assert_allclose(diamond_to_response(diamond, RESPONSE_BOUNDS),
                                   corners, atol=1e-14)

    def test_magnitude_collision_and_invalid_policy(self):
        mass_specs = tuple(VariableSpec(s.name, "g", "identity") for s in SPECS[:3]) + SPECS[3:]
        x = np.array([[60, 30, 10, 25, 150, 125],
                      [120, 60, 20, 25, 150, 125]])
        encoded = encode_inputs(x, mass_specs)
        np.testing.assert_allclose(encoded.proportions[0], encoded.proportions[1], atol=1e-14)
        self.assertNotEqual(encoded.magnitudes[0, 0], encoded.magnitudes[1, 0])
        np.testing.assert_allclose(decode_inputs(encoded, mass_specs), x, atol=1e-12)
        upper = x.copy()
        upper[0, 4] = 170
        self.assertTrue(encode_inputs(upper, mass_specs).above_bounds[0, 4])
        with self.assertRaises(ValueError):
            encode_inputs([[60, 30, 10, 19, 150, 125]], mass_specs)
        with self.assertRaises(ValueError):
            encode_inputs([[60, 30, np.nan, 25, 150, 125]], mass_specs)
        mixed = (VariableSpec("a", "g", "identity"),
                 VariableSpec("b", "degC", "identity"),
                 VariableSpec("c", "rpm", "identity")) + SPECS[3:]
        with self.assertRaises(ValueError):
            encode_inputs(x, mixed)
        with self.assertRaises(ValueError):
            ternary_to_xy([0, 0, 0])
        with self.assertRaises(ValueError):
            xy_to_ternary([2, 2])


if __name__ == "__main__":
    unittest.main()
