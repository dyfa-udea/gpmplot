"""Record validation and exact coordinate export; supplied responses only."""

import csv
from pathlib import Path
from typing import Any

import numpy as np

from .encoding import decode_inputs, encode_inputs
from .geometry import response_to_diamond, ternary_to_xy
from .schema import Config
from .types import Records


def read_csv(path: str | Path) -> list[dict[str, str]]:
    """Read UTF-8 CSV records and require unique header names."""
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("CSV must have a header with unique column names")
        return list(reader)


def _records(data) -> list[dict]:
    """Accept a dataframe-like source or an iterable of row mappings."""
    if hasattr(data, "to_dict") and hasattr(data, "columns"):
        return data.to_dict(orient="records")
    return list(data)


def normalized_ids(ids) -> list[str]:
    """Return IDs as stripped text, the form used to link every panel."""
    return [str(item).strip() for item in ids]


def normalized_records(data, config) -> list[dict]:
    """Copy records with their ID as stripped text; other values stay unchanged."""
    return [{**row, config.id: str(row[config.id]).strip()} if config.id in row else dict(row)
            for row in _records(data)]


def validate(data: Records, config: Config) -> dict:
    """Validate supplied values and return exact three-panel coordinates by ID."""
    rows = _records(data)
    if not rows:
        raise ValueError("Data table is empty")
    required = [config.id] + [s.name for s in config.input_specs] + [r.column for r in config.responses]
    missing = [name for name in required if name not in rows[0]]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    ids = [str(row[config.id]).strip() for row in rows]
    if any(not item for item in ids) or len(ids) != len(set(ids)):
        raise ValueError("Record IDs must be nonempty and unique")
    try:
        x = np.array([[float(row[s.name]) for s in config.input_specs] for row in rows], dtype=float)
        y = np.array([[float(row[r.column]) for r in config.responses] for row in rows], dtype=float)
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError(f"Missing or nonnumeric data value: {exc}") from exc
    if not np.isfinite(y).all():
        raise ValueError("Response columns contain nonfinite values")
    encoded = encode_inputs(x, config.input_specs)
    restored = decode_inputs(encoded, config.input_specs)
    scale = np.array([1 if s.bounds is None else s.bounds[1]-s.bounds[0]
                      for s in config.input_specs])
    normalized_error = float(np.max(np.abs(restored - x) / scale))
    a_xy = np.full((len(rows), 2), np.nan)
    b_xy = np.full((len(rows), 2), np.nan)
    for group, target in ((0, a_xy), (1, b_xy)):
        good = ~encoded.empty[:, group]
        target[good] = ternary_to_xy(encoded.proportions[good, group])
    d_xy = response_to_diamond(y, config.response_bounds)
    def duplicates(points: np.ndarray) -> int:
        """Count coincident finite coordinates without losing record IDs."""
        valid = points[np.isfinite(points).all(axis=1)]
        return len(valid) - len({tuple(point) for point in valid})
    response_outside = np.any((y < config.response_bounds[:, 0]) |
                              (y > config.response_bounds[:, 1]), axis=1)
    result = []
    for i, record_id in enumerate(ids):
        item: dict[str, Any] = {"record_id": record_id,
                                "source_kind": "|".join(r.kind for r in config.responses)}
        item.update({f"input_{j+1}_name": spec.name for j, spec in enumerate(config.input_specs)})
        item.update({f"input_{j+1}_value": x[i, j] for j in range(6)})
        item.update({f"input_{j+1}_unit": spec.unit for j, spec in enumerate(config.input_specs)})
        item.update({"group_A_magnitude": encoded.magnitudes[i, 0],
                     "group_B_magnitude": encoded.magnitudes[i, 1],
                     "group_A_empty": bool(encoded.empty[i, 0]),
                     "group_B_empty": bool(encoded.empty[i, 1]),
                     "input_above_upper": bool(encoded.above_bounds[i].any()),
                     "response_outside_display": bool(response_outside[i]),
                     "A_x": a_xy[i, 0], "A_y": a_xy[i, 1],
                     "B_x": b_xy[i, 0], "B_y": b_xy[i, 1],
                     "D_x": d_xy[i, 0], "D_y": d_xy[i, 1]})
        item.update({f"response_{j+1}_value": y[i, j] for j in range(2)})
        item.update({f"response_{j+1}_unit": r.unit for j, r in enumerate(config.responses)})
        result.append(item)
    return {"rows": result, "n_records": len(rows),
            "n_above_upper": int(encoded.above_bounds.any(axis=1).sum()),
            "n_empty_A": int(encoded.empty[:, 0].sum()),
            "n_empty_B": int(encoded.empty[:, 1].sum()),
            "n_response_outside_display": int(response_outside.sum()),
            "n_exact_collisions_A": duplicates(a_xy),
            "n_exact_collisions_B": duplicates(b_xy),
            "n_exact_collisions_D": duplicates(d_xy),
            "max_normalized_roundtrip_error": normalized_error}


def export_coordinates(report: dict, path: str | Path) -> None:
    """Write validated original values, units, coordinates, and flags to CSV."""
    rows = report["rows"]
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
