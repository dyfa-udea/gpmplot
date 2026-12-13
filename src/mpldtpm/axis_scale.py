"""Optional, reversible display autoscale for ternary and response axes.

``subtriangle`` magnifies all three components equally, so the shares read on
the ticks are the actual ones. ``affine_closure`` stretches each component
separately and closes again; its ticks are display shares, not actual ones. It
is kept to reproduce earlier figures. No fitted transform changes source data.
"""

import numpy as np

from .geometry import response_to_diamond, ternary_to_xy, xy_to_ternary


AXIS_NAMES = ("A1", "A2", "A3", "B1", "B2", "B3", "R1", "R2")
# TRPM display axes: conditional ratios u and v of each input group.
RATIO_AXIS_NAMES = ("AU", "AV", "BU", "BV")


TERNARY_METHODS = ("subtriangle", "affine_closure")
MIN_WINDOW = .02  # Smallest window side; avoids magnifying rounding differences.


def fit_ternary_focus(xy, axis_settings, method="affine_closure"):
    """Fit three component display bounds to finite simplex points."""
    if method not in TERNARY_METHODS:
        raise ValueError(f"Ternary autoscale method must be one of {TERNARY_METHODS}")
    points = np.asarray(xy, dtype=float)
    if points.size == 0:
        points = points.reshape(0, 2)
    if points.ndim != 2 or points.shape[1] != 2:
        raise ValueError("xy must have shape (n, 2)")
    valid = points[np.isfinite(points).all(axis=1)]
    if not len(valid):
        return {"enabled": [False]*3, "lower": [0.0]*3, "upper": [1.0]*3,
                "observed_min": [None]*3, "observed_max": [None]*3,
                "method": method}
    p = xy_to_ternary(valid)
    lower, upper, enabled = [], [], []
    for j, setting in enumerate(axis_settings):
        active = bool(setting["enabled"])
        enabled.append(active)
        if active:
            low, high = float(p[:, j].min()), float(p[:, j].max())
            span = max(high-low, 1e-6)
            pad = float(setting["padding_fraction"])*span
            lower.append(max(0.0, low-pad))
            upper.append(min(1.0, high+pad))
        else:
            lower.append(0.0)
            upper.append(1.0)
    if method == "subtriangle":
        for _ in range(3):  # Repeat because a bound already at zero cannot move.
            movable = [j for j in range(3) if lower[j] > 0]
            missing = MIN_WINDOW - (1 - sum(lower))
            if missing <= 0 or not movable:
                break
            for j in movable:
                lower[j] = max(0.0, lower[j] - missing / len(movable))
        side = 1 - sum(lower)
        upper = [low + side for low in lower]
    if sum(lower) >= 1 or any(hi <= lo for lo, hi in zip(lower, upper)):
        raise ValueError("Ternary focus bounds are degenerate; increase padding")
    return {"enabled": enabled, "lower": lower, "upper": upper,
            "observed_min": p.min(axis=0).tolist(),
            "observed_max": p.max(axis=0).tolist(),
            "method": method}


def ternary_tick_values(fitted, component, percents):
    """Return the percentages to print at evenly spaced ticks of one component.

    With ``subtriangle`` they are actual shares. ``affine_closure`` has no
    single actual share per tick, so its display percentages are returned.
    """
    if fitted is None or fitted["method"] == "affine_closure" or not any(fitted["enabled"]):
        return [float(value) for value in percents]
    low, high = fitted["lower"][component], fitted["upper"][component]
    return [100 * low + (high - low) * float(value) for value in percents]


def ternary_focus(xy, fitted):
    """Map original Cartesian ternary positions to a focused equilateral frame."""
    points = np.asarray(xy, dtype=float)
    p = xy_to_ternary(points)
    low = np.asarray(fitted["lower"])
    high = np.asarray(fitted["upper"])
    raw = (p-low)/(high-low)
    if np.any(raw < -1e-10) or np.any(raw.sum(axis=-1) <= 0):
        raise ValueError("Point lies outside fitted ternary focus bounds")
    raw = np.maximum(raw, 0)
    q = raw/raw.sum(axis=-1, keepdims=True)
    return ternary_to_xy(q)


def inverse_ternary_focus(xy, fitted):
    """Recover original simplex shares from focused Cartesian coordinates."""
    q = xy_to_ternary(np.asarray(xy, dtype=float))
    low = np.asarray(fitted["lower"])
    span = np.asarray(fitted["upper"])-low
    multiplier = (1-low.sum())/np.sum(q*span, axis=-1, keepdims=True)
    return low + multiplier*q*span


def fit_response_focus(rows, full_bounds, axis_settings):
    """Fit each displayed response independently, preserving source bounds."""
    full = np.asarray(full_bounds, dtype=float)
    visible = [row for row in rows if not row["response_outside_display"]]
    bounds = full.copy()
    observed = []
    for j, setting in enumerate(axis_settings):
        values = np.asarray([row[f"response_{j+1}_value"] for row in visible], dtype=float)
        if not len(values):
            observed.append([None, None])
            continue
        low, high = float(values.min()), float(values.max())
        observed.append([low, high])
        if setting["enabled"]:
            span = max(high-low, (full[j, 1]-full[j, 0])*1e-6)
            pad = float(setting["padding_fraction"])*span
            bounds[j] = [low-pad, high+pad]
    return {"enabled": [bool(s["enabled"]) for s in axis_settings],
            "bounds": bounds.tolist(), "original_bounds": full.tolist(),
            "observed": observed, "method": "independent_linear_bounds"}


def apply_axis_autoscale(rows, config, settings, method="affine_closure"):
    """Return display-only row copies and reproducible fitted scale metadata."""
    displayed = [dict(row) for row in rows]
    fitted = {}
    for panel in ("A", "B"):
        xy = np.asarray([[row[f"{panel}_x"], row[f"{panel}_y"]] for row in rows],
                        dtype=float).reshape(-1, 2)
        meta = fit_ternary_focus(xy, [settings[f"{panel}{j}"] for j in (1, 2, 3)], method)
        fitted[panel] = meta
        if any(meta["enabled"]):
            for row in displayed:
                point = np.array([row[f"{panel}_x"], row[f"{panel}_y"]])
                if np.isfinite(point).all():
                    row[f"{panel}_x"], row[f"{panel}_y"] = ternary_focus(point, meta)
    response = fit_response_focus(rows, config.response_bounds,
                                  [settings["R1"], settings["R2"]])
    fitted["R"] = response
    if any(response["enabled"]):
        bounds = np.asarray(response["bounds"])
        for row in displayed:
            y = np.array([row["response_1_value"], row["response_2_value"]])
            row["D_x"], row["D_y"] = response_to_diamond(y, bounds)
    return displayed, fitted
