"""Reversible TRPM ratios and observed joint matrices for CMFM.

This module holds the numerical contracts; ``ratio_view`` and ``matrix_view``
draw them. Nothing here estimates activity or invents matrix cells.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from .encoding import EncodedInputs, encode_inputs
from .schema import Config, ResponseSpec
from .types import Records


@dataclass(frozen=True)
class MatrixConfig:
    """Names, basis, and two supplied responses for observed joint matrices."""

    id: str
    row_labels: tuple[str, ...]
    column_labels: tuple[str, ...]
    responses: tuple[ResponseSpec, ResponseSpec]
    basis: str
    matrix_field: str = "matrix"

    @property
    def response_bounds(self):
        """Return original-unit response display intervals."""
        return np.asarray([spec.bounds for spec in self.responses], dtype=float)


def load_matrix_config(path: str | Path) -> MatrixConfig:
    """Load the generic CMFM YAML schema without EO-specific assumptions."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Matrix config must be a mapping")
    try:
        specs = [ResponseSpec(item["column"], item["unit"], tuple(item["bounds"]),
                              item["kind"], item.get("label")) for item in raw["responses"]]
        if len(specs) != 2:
            raise ValueError("Matrix axes must be distinct and two responses are required")
        response = (specs[0], specs[1])
        cfg = MatrixConfig(raw["id"], tuple(raw["row_labels"]),
                           tuple(raw["column_labels"]), response,
                           raw["basis"], raw.get("matrix_field", "matrix"))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid matrix config: {exc}") from exc
    _check_matrix_config(cfg)
    return cfg


def _check_matrix_config(config: MatrixConfig):
    """Reject ambiguous axes and response ranges."""
    if not isinstance(config, MatrixConfig) or not all(
        isinstance(s, str) and s.strip() for s in
        (config.id, config.basis, config.matrix_field, *config.row_labels, *config.column_labels)
    ):
        raise ValueError("Matrix config requires nonempty names and basis")
    if (len(config.row_labels) < 2 or len(config.column_labels) < 2 or
            len(set(config.row_labels)) != len(config.row_labels) or
            len(set(config.column_labels)) != len(config.column_labels) or
            len(config.responses) != 2):
        raise ValueError("Matrix axes must be distinct and two responses are required")
    if any(not np.isfinite(spec.bounds).all() or spec.bounds[1] <= spec.bounds[0]
           for spec in config.responses):
        raise ValueError("Response bounds must be finite and increasing")


def trpm_ratios(encoded: EncodedInputs) -> tuple[np.ndarray, np.ndarray]:
    """Return (u,v) per group and u=1 flags; empty groups are NaN.

    ``encoded`` comes from ``encode_inputs``. Where a flag is true, the returned
    v is a display sentinel (0.5) and not an observed ratio.
    """
    p = np.asarray(encoded.proportions, dtype=float)
    if p.ndim != 3 or p.shape[1:] != (2, 3):
        raise ValueError("TRPM requires a six-input DTPM encoding")
    coordinates = np.full((len(p), 2, 2), np.nan)
    undefined = np.zeros((len(p), 2), dtype=bool)
    for group in range(2):
        active = ~encoded.empty[:, group]
        coordinates[active, group, 0] = p[active, group, 0]
        denominator = p[:, group, 1] + p[:, group, 2]
        good = active & (denominator > 0)
        coordinates[good, group, 1] = p[good, group, 1] / denominator[good]
        undefined[active & ~good, group] = True
        # The canonical display sentinel is documented by the flag; it is not a ratio.
        coordinates[active & ~good, group, 1] = 0.5
    return coordinates, undefined


def trpm_to_shares(coordinates: np.ndarray, magnitudes: np.ndarray,
                   empty: np.ndarray, undefined: np.ndarray) -> np.ndarray:
    """Invert TRPM to transformed six-input values, including flagged limits."""
    c = np.asarray(coordinates, dtype=float)
    s = np.asarray(magnitudes, dtype=float)
    e = np.asarray(empty, dtype=bool)
    f = np.asarray(undefined, dtype=bool)
    if (c.ndim != 3 or c.shape[1:] != (2, 2) or s.shape != c.shape[:2]
            or e.shape != s.shape or f.shape != s.shape):
        raise ValueError("TRPM shape mismatch")
    if not np.isfinite(s).all() or (s < 0).any() or np.any(e != (s == 0)):
        raise ValueError("Invalid TRPM magnitudes or empty flags")
    if np.any(f & e) or np.any(f & (np.abs(c[:, :, 0] - 1) > 1e-12)):
        raise ValueError("Undefined ratio flag requires u=1 and nonempty group")
    active = ~e
    if np.any(~np.isfinite(c[active])) or np.any((c[active] < 0) | (c[active] > 1)):
        raise ValueError("Active TRPM coordinates must be in [0,1]")
    if np.any(~f & active & (c[:, :, 0] >= 1)):
        raise ValueError("u=1 requires the undefined-ratio flag")
    z = np.zeros((len(c), 2, 3))
    u = np.nan_to_num(c[:, :, 0], nan=0.0)
    v = np.nan_to_num(c[:, :, 1], nan=0.0)
    z[:, :, 0] = s * u
    z[:, :, 1] = s * (1-u) * v
    z[:, :, 2] = s * (1-u) * (1-v)
    return z.reshape(-1, 6)


def validate_matrix(data: Records, config: MatrixConfig) -> dict:
    """Validate measured joint cells and return original matrices by ID.

    ``data`` holds one record per matrix and ``config`` its labels, basis and
    responses. Unreported cells must be resolved by the user: they are not zero.
    """
    _check_matrix_config(config)
    rows = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    if not rows:
        raise ValueError("Matrix data is empty")
    ids, matrices, responses = [], [], []
    for row in rows:
        try:
            record_id = str(row[config.id]).strip()
            matrix = np.asarray(row[config.matrix_field], dtype=float)
            response = [float(row[spec.column]) for spec in config.responses]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid matrix record: {exc}") from exc
        if not record_id or record_id in ids:
            raise ValueError("Matrix record IDs must be nonempty and unique")
        if matrix.shape != (len(config.row_labels), len(config.column_labels)):
            raise ValueError("Matrix shape does not match declared axes")
        if not np.isfinite(matrix).all() or (matrix < 0).any():
            raise ValueError("Joint matrix must have finite nonnegative measured cells; unknown is not zero")
        if matrix.sum() <= 0 or not np.isfinite(response).all():
            raise ValueError("Matrix total and responses must be finite; matrix total must be positive")
        if config.basis == "fraction" and matrix.sum() > 1 + 1e-9:
            raise ValueError("Fraction-basis joint matrix exceeds one; preserve source coverage separately")
        ids.append(record_id)
        matrices.append(matrix)
        responses.append(response)
    return {"ids": ids, "matrices": np.stack(matrices),
            "responses": np.asarray(responses), "basis": config.basis,
            "row_labels": config.row_labels, "column_labels": config.column_labels}


def aggregate_eo_matrix(matrix: np.ndarray) -> np.ndarray:
    """Derive six comparable EO bins from a 3x4 joint matrix H/P/A/R."""
    m = np.asarray(matrix, dtype=float)
    if m.shape[-2:] != (3, 4) or not np.isfinite(m).all() or (m < 0).any():
        raise ValueError("EO aggregation requires finite nonnegative 3x4 cells")
    return np.concatenate((m[..., :, 0], m[..., :, 1:].sum(axis=-2)), axis=-1)


def trpm_coordinates(report: dict, config: Config) -> dict:
    """Return ratios, magnitudes and flags by ID from a ``validate`` report."""
    rows = report["rows"]
    x = np.asarray([[row[f"input_{j+1}_value"] for j in range(6)] for row in rows], dtype=float)
    encoded = encode_inputs(x, config.input_specs)
    ratios, undefined = trpm_ratios(encoded)
    return {row["record_id"]: {
        "A_uv": ratios[i, 0].tolist(), "B_uv": ratios[i, 1].tolist(),
        "A_magnitude": float(encoded.magnitudes[i, 0]),
        "B_magnitude": float(encoded.magnitudes[i, 1]),
        "A_empty": bool(encoded.empty[i, 0]), "B_empty": bool(encoded.empty[i, 1]),
        "A_v_undefined": bool(undefined[i, 0]), "B_v_undefined": bool(undefined[i, 1]),
        "R_xy": [float(row["D_x"]), float(row["D_y"])]} for i, row in enumerate(rows)}


def matrix_records(rows, config: MatrixConfig, *, row_column: str, column_column: str,
                   value_column: str, missing: str = "error") -> list[dict]:
    """Build CMFM records from a long table with one component or cell per line.

    Lines of the same ID, row label and column label are summed. A cell without
    any line raises an error unless ``missing="zero"`` states that the source
    reports absence as zero. Extra columns are not carried over.

    ``rows`` is the long table and ``config`` declares the accepted labels.
    ``row_column`` and ``column_column`` name the columns holding each label, and
    ``value_column`` the column holding the amount, in the basis of ``config``.
    Both responses must repeat identically on every line of a record.
    """
    _check_matrix_config(config)
    if missing not in ("error", "zero"):
        raise ValueError("missing must be 'error' or 'zero'")
    source = rows.to_dict(orient="records") if hasattr(rows, "columns") else list(rows)
    shape = (len(config.row_labels), len(config.column_labels))
    built: dict[str, Any] = {}
    for row in source:
        try:
            rid = str(row[config.id]).strip()
            j = config.row_labels.index(row[row_column])
            k = config.column_labels.index(row[column_column])
            value = float(row[value_column])
            response = [float(row[spec.column]) for spec in config.responses]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid long-format matrix row: {exc}") from exc
        if not np.isfinite(value) or value < 0:
            raise ValueError(f"Cell values must be finite and nonnegative: {rid}")
        matrix, seen, first = built.setdefault(
            rid, (np.zeros(shape), np.zeros(shape, dtype=bool), response))
        if first != response:
            raise ValueError(f"Responses differ between lines of record {rid}")
        matrix[j, k] += value
        seen[j, k] = True
    result = []
    for rid, (matrix, seen, response) in built.items():
        if missing == "error" and not seen.all():
            raise ValueError(f"Record {rid} has unreported cells; unknown is not zero")
        result.append({config.id: rid, config.matrix_field: matrix.tolist(),
                       **{spec.column: value
                          for spec, value in zip(config.responses, response, strict=True)}})
    validate_matrix(result, config)
    return result


def find_hidden_pairs(data, config: MatrixConfig, *, summary=aggregate_eo_matrix,
                      summary_tolerance: float = .05, matrix_difference: float = .20) -> list[dict]:
    """List record pairs that a summary makes alike but whose matrices differ.

    ``data`` and ``config`` follow ``validate_matrix``. ``summary`` maps an
    (n, rows, columns) array to one vector per record. A pair is returned when its
    summaries differ by at most ``summary_tolerance`` and its matrices by at least
    ``matrix_difference``.

    Distance is half the sum of absolute differences, in the matrix basis. Both
    limits are the user's descriptive choices. Pairs share records, so they are
    not independent observations.
    """
    if not (np.isfinite([summary_tolerance, matrix_difference]).all() and
            summary_tolerance >= 0 and matrix_difference >= 0):
        raise ValueError("Pair limits must be finite and nonnegative")
    report = validate_matrix(data, config)
    full = report["matrices"].reshape(len(report["ids"]), -1)
    short = np.asarray(summary(report["matrices"]), dtype=float).reshape(len(full), -1)
    pairs = []
    for i in range(len(full) - 1):
        near = .5 * np.abs(short[i+1:] - short[i]).sum(axis=1)
        apart = .5 * np.abs(full[i+1:] - full[i]).sum(axis=1)
        for k in np.flatnonzero((near <= summary_tolerance) & (apart >= matrix_difference)):
            pairs.append({"id_1": report["ids"][i], "id_2": report["ids"][i+1+int(k)],
                          "summary_distance": float(near[k]), "matrix_distance": float(apart[k])})
    return sorted(pairs, key=lambda pair: (-pair["matrix_distance"], pair["id_1"], pair["id_2"]))
