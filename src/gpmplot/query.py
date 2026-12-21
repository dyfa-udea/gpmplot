"""Exact filtering within an explicitly supplied response target rectangle."""

from pathlib import Path

import numpy as np
import yaml

from .architectures import MatrixConfig, validate_matrix
from .schema import Config
from .types import Records, Target
from .validation import validate


def load_target(path: str | Path) -> tuple[tuple[float, float], tuple[float, float]]:
    """Read two closed original-unit response intervals from YAML."""
    with Path(path).open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    try:
        target = tuple(tuple(float(v) for v in pair) for pair in raw["responses"])
        if len(target) != 2 or any(len(pair) != 2 or not np.isfinite(pair).all() or pair[1] < pair[0]
                                   for pair in target):
            raise ValueError
        return target  # type: ignore[return-value]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Target YAML requires responses: [[lower, upper], [lower, upper]]") from exc


def _matrix_rows(data, config):
    """Return CMFM responses in the row form used by the target filter."""
    report = validate_matrix(data, config)
    rows = []
    for record_id, matrix, response in zip(report["ids"], report["matrices"],
                                           report["responses"], strict=True):
        row = {"record_id": record_id, "matrix_total": float(matrix.sum())}
        for number, (spec, value) in enumerate(zip(config.responses, response, strict=True), 1):
            row.update({f"response_{number}_name": spec.column,
                        f"response_{number}_value": float(value),
                        f"response_{number}_unit": spec.unit})
        rows.append(row)
    return rows


def query_target(data: Records, config: Config | MatrixConfig, target: Target, *,
                 include_above_bound: bool = False) -> dict:
    """Inclusive target membership; no optimization or statistical inference.

    ``config`` is a ``Config`` (DTPM and TRPM) or a ``MatrixConfig`` (CMFM).
    """
    if len(target) != 2 or any(len(pair) != 2 or not np.isfinite(pair).all() or pair[1] < pair[0]
                               for pair in target):
        raise ValueError("Target requires two ordered closed intervals")
    if isinstance(config, MatrixConfig):
        rows = _matrix_rows(data, config)
        matched = [row for row in rows if all(
            lo <= row[f"response_{j+1}_value"] <= hi for j, (lo, hi) in enumerate(target))]
        return {"target": target, "n_records": len(rows), "n_above_upper_excluded": 0,
                "n_matches": len(matched), "rows": matched}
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
