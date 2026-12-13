"""Exact filtering within an explicitly supplied response target rectangle."""

from pathlib import Path

import numpy as np
import yaml

from .schema import Config
from .validation import validate


def load_target(path: str | Path) -> tuple[tuple[float, float], tuple[float, float]]:
    """Read two closed original-unit response intervals from YAML."""
    with Path(path).open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    try:
        target = tuple(tuple(float(v) for v in pair) for pair in raw["responses"])
        if len(target) != 2 or any(len(pair) != 2 or not np.isfinite(pair).all() or pair[1] < pair[0] for pair in target):
            raise ValueError
        return target  # type: ignore[return-value]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Target YAML requires responses: [[lower, upper], [lower, upper]]") from exc


def query_target(data, config: Config, target, *, include_above_bound=False) -> dict:
    """Inclusive target membership; no optimization or statistical inference."""
    if len(target) != 2 or any(len(pair) != 2 or not np.isfinite(pair).all() or pair[1] < pair[0] for pair in target):
        raise ValueError("Target requires two ordered closed intervals")
    report = validate(data, config)
    matched = []
    for row in report["rows"]:
        if row["input_above_upper"] and not include_above_bound:
            continue
        if all(lo <= row[f"response_{j+1}_value"] <= hi
               for j, (lo, hi) in enumerate(target)):
            matched.append(row)
    return {"target": target, "n_records": report["n_records"],
            "n_above_upper_excluded": 0 if include_above_bound else report["n_above_upper"],
            "n_matches": len(matched), "rows": matched}
