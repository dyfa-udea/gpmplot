"""Canonical triangle and rotated response coordinates from guide v3.0 §4.2."""

import numpy as np


def ternary_to_xy(a: np.ndarray) -> np.ndarray:
    """Map three nonnegative shares summing to one into an equilateral triangle."""
    proportions = np.asarray(a, dtype=np.float64)
    if proportions.shape[-1] != 3 or not np.isfinite(proportions).all():
        raise ValueError("Ternary input must have three finite components")
    if (proportions < 0).any() or not np.allclose(proportions.sum(axis=-1), 1, atol=1e-12, rtol=0):
        raise ValueError("Ternary proportions must be nonnegative and sum to one")
    return np.stack((proportions[..., 1] + proportions[..., 2] / 2,
                     np.sqrt(3) * proportions[..., 2] / 2), axis=-1)


def xy_to_ternary(xy: np.ndarray) -> np.ndarray:
    """Recover three shares from an equilateral triangle coordinate."""
    coords = np.asarray(xy, dtype=np.float64)
    if coords.shape[-1] != 2 or not np.isfinite(coords).all():
        raise ValueError("Triangle coordinates must have two finite components")
    a3 = 2 * coords[..., 1] / np.sqrt(3)
    a2 = coords[..., 0] - a3 / 2
    a1 = 1 - a2 - a3
    a = np.stack((a1, a2, a3), axis=-1)
    if (a < -1e-12).any() or (a > 1 + 1e-12).any():
        raise ValueError("Point is outside the triangle")
    return a


def _bounds(bounds: np.ndarray) -> np.ndarray:
    """Validate the two original-unit response intervals."""
    b = np.asarray(bounds, dtype=np.float64)
    if b.shape != (2, 2) or not np.isfinite(b).all() or np.any(b[:, 1] <= b[:, 0]):
        raise ValueError("Response bounds must be two finite (lower, upper) pairs")
    return b


def response_to_diamond(y: np.ndarray, bounds: np.ndarray) -> np.ndarray:
    """Normalize two supplied responses to bounds and rotate into the diamond."""
    response = np.asarray(y, dtype=np.float64)
    b = _bounds(bounds)
    if response.shape[-1] != 2 or not np.isfinite(response).all():
        raise ValueError("Responses must have two finite components")
    uv = (response - b[:, 0]) / (b[:, 1] - b[:, 0])
    u, v = uv[..., 0], uv[..., 1]
    return np.stack(((u - v) / np.sqrt(2), (u + v - 1) / np.sqrt(2)), axis=-1)


def diamond_to_response(d: np.ndarray, bounds: np.ndarray) -> np.ndarray:
    """Recover original-unit response values from a diamond coordinate."""
    coords = np.asarray(d, dtype=np.float64)
    b = _bounds(bounds)
    if coords.shape[-1] != 2 or not np.isfinite(coords).all():
        raise ValueError("Diamond coordinates must have two finite components")
    u = (np.sqrt(2) * coords[..., 0] + np.sqrt(2) * coords[..., 1] + 1) / 2
    v = (-np.sqrt(2) * coords[..., 0] + np.sqrt(2) * coords[..., 1] + 1) / 2
    return np.stack((u, v), axis=-1) * (b[:, 1] - b[:, 0]) + b[:, 0]
