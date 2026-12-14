"""Frequency displays on DTPM's simplexes and response domain.

The grid is defined by each domain's affine coordinates. Rendering leaves the
stored observation coordinates unchanged.
"""

from dataclasses import dataclass

import numpy as np
from matplotlib.colors import BoundaryNorm, FuncNorm, Normalize
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon

METHODS = ("linear", "geometric", "quantile", "standard_deviation", "log")


@dataclass(frozen=True)
class DensityScale:
    """Shared frequency cut points, Matplotlib norm, and occupied-cell totals."""
    method: str
    breaks: tuple[float, ...]
    norm: object
    cell_counts: tuple[int, ...]
    occupied_cells: int
    observations: int


def _frequency_breaks(values, method, classes):
    """Calculate monotone frequency cut points for the chosen scale."""
    low, high = float(values.min()), float(values.max())
    if low == high:
        return np.array([low - .5, high + .5])
    fraction = np.linspace(0., 1., classes + 1)
    if method == "linear":
        edges = low + (high - low) * fraction
    elif method == "geometric":
        edges = np.exp(np.log(low) + (np.log(high) - np.log(low)) * fraction)
    elif method == "quantile":
        edges = np.quantile(values, fraction)
    elif method == "standard_deviation":
        edges = np.clip(values.mean() + (4. * fraction - 2.) * values.std(), low, high)
    else:
        edges = np.expm1(np.log1p(low) + (np.log1p(high) - np.log1p(low)) * fraction)
    edges[0], edges[-1] = low, high
    return np.unique(edges)


def classify_occupancy(panel_counts, *, method="linear", classes=6,
                       cmap_size=256) -> DensityScale:
    """Classify positive cell frequencies on a shared three-panel scale."""
    if method not in METHODS:
        raise ValueError(f"density_method must be one of {METHODS}")
    if type(classes) is not int or not 2 <= classes <= 11:
        raise ValueError("density_classes must be an integer from 2 to 11")
    parts = [np.asarray(part, dtype=float).ravel() for part in panel_counts]
    values = np.concatenate(parts) if parts else np.empty(0, dtype=float)
    values = values[np.isfinite(values) & (values > 0)]
    if values.size == 0:
        return DensityScale(method, (), Normalize(vmin=0, vmax=1), (), 0, 0)
    if np.any(values != np.floor(values)):
        raise ValueError("Cell occupancies must be integer counts")
    breaks = _frequency_breaks(values, method, classes)
    if method == "log" and breaks.size > 2:
        norm = FuncNorm((np.log1p, np.expm1),
                        vmin=float(values.min()), vmax=float(values.max()))
    else:
        norm = BoundaryNorm(breaks, ncolors=cmap_size)
    frequency_histogram = np.histogram(values, bins=breaks)[0]
    return DensityScale(method, tuple(float(value) for value in breaks), norm,
                        tuple(int(count) for count in frequency_histogram),
                        int(values.size), int(values.sum()))


def _domain_coordinates(points, panel):
    """Invert the displayed panel transform to unit-domain coordinates."""
    if panel in (0, 1):
        v = 2. * points[:, 1] / np.sqrt(3.)
        u = points[:, 0] - v / 2.
        if np.any((u < -1e-10) | (v < -1e-10) | (u + v > 1. + 1e-10)):
            raise ValueError("Point outside ternary panel")
    elif panel == 2:
        u = (1. + np.sqrt(2.) * (points[:, 0] + points[:, 1])) / 2.
        v = (1. + np.sqrt(2.) * (points[:, 1] - points[:, 0])) / 2.
        if np.any((u < -1e-10) | (u > 1. + 1e-10) |
                  (v < -1e-10) | (v > 1. + 1e-10)):
            raise ValueError("Point outside response diamond")
    else:
        raise ValueError("panel must be 0, 1, or 2")
    return np.column_stack((u, v))


def _display_coordinates(vertices, panel):
    """Map unit-domain cell vertices into the visible panel."""
    if panel < 2:
        return np.column_stack((vertices[:, 0] + vertices[:, 1] / 2.,
                                np.sqrt(3.) * vertices[:, 1] / 2.))
    return np.column_stack(((vertices[:, 0] - vertices[:, 1]) / np.sqrt(2.),
                            (vertices[:, 0] + vertices[:, 1] - 1.) / np.sqrt(2.)))


def _cell_vertices(column, row, bins, panel):
    """Return three or four display vertices for a domain-grid cell."""
    left, bottom, step = column / bins, row / bins, 1. / bins
    if panel < 2 and column + row == bins - 1:
        corners = np.array(((left, bottom), (left + step, bottom),
                            (left, bottom + step)))
    else:
        corners = np.array(((left, bottom), (left + step, bottom),
                            (left + step, bottom + step), (left, bottom + step)))
    return _display_coordinates(corners, panel)


def piper_cell_collection(xy, *, panel: int, bins: int, cmap="cividis",
                          edgecolor="white", linewidth=.18):
    """Count observations in affine cells clipped to each panel domain.

    The public name is retained for compatibility with saved configurations.
    """
    points = np.asarray(xy, dtype=float)
    if points.ndim != 2 or points.shape[1] != 2 or not np.isfinite(points).all():
        raise ValueError("xy must have shape (n, 2) with finite coordinates")
    if type(bins) is not int or bins < 2:
        raise ValueError("bins must be >= 2")
    domain = _domain_coordinates(points, panel)
    indices = np.minimum(np.floor(np.clip(domain, 0., 1.) * bins).astype(int), bins - 1)
    if panel < 2:
        boundary = indices[:, 0] + indices[:, 1] >= bins
        shift_first = boundary & (indices[:, 0] > 0)
        indices[shift_first, 0] -= 1
        indices[boundary & ~shift_first, 1] -= 1
    frequency = np.zeros((bins, bins), dtype=int)
    np.add.at(frequency, (indices[:, 0], indices[:, 1]), 1)
    occupied = np.argwhere(frequency > 0)
    polygons = [Polygon(_cell_vertices(int(i), int(j), bins, panel), closed=True)
                for i, j in occupied]
    collection = PatchCollection(polygons, cmap=cmap, edgecolor=edgecolor,
                                 linewidth=linewidth, zorder=3)
    collection.set_array(np.asarray([frequency[i, j] for i, j in occupied], dtype=float))
    return collection
