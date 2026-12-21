"""How much of a joint matrix its row and column totals can and cannot tell.

DTPM and TRPM show totals; CMFM shows the cells. These functions measure what
the totals hide and link the three diagrams. Nothing here estimates a cell.

Notation: ``m`` is a joint matrix with total ``T``, row totals ``r`` and column
totals ``c``. The expected cell ``r*c/T`` is the value obtained when rows and
columns combine in proportion. It is a reference, not a chemical or statistical
model of the sample.
"""

from dataclasses import replace

import numpy as np

from .architectures import MatrixConfig, validate_matrix
from .encoding import VariableSpec
from .schema import Config


def _matrices(matrix):
    """Return finite nonnegative cells and positive totals, shaped (..., rows, columns)."""
    m = np.asarray(matrix, dtype=float)
    if m.ndim < 2 or not np.isfinite(m).all() or (m < 0).any():
        raise ValueError("A joint matrix needs finite nonnegative cells")
    total = m.sum(axis=(-2, -1), keepdims=True)
    if (total <= 0).any():
        raise ValueError("A joint matrix needs a positive total")
    return m, total


def expected_matrix(matrix):
    """Return ``r*c/T`` for every cell of ``matrix`` (shape (..., rows, columns)), in its basis."""
    m, total = _matrices(matrix)
    return m.sum(axis=-1, keepdims=True) * m.sum(axis=-2, keepdims=True) / total


def crossing_index(matrix):
    """Return the share of the total placed away from ``expected_matrix``, 0 to below 1.

    The index is half the sum of ``|m - r*c/T|`` divided by ``T``. At 0 the totals
    give every cell. It depends on how the rows and columns of ``matrix`` were
    grouped, so compare it only between matrices with the same labels.
    """
    m, total = _matrices(matrix)
    return .5 * np.abs(m - expected_matrix(m)).sum(axis=(-2, -1)) / total[..., 0, 0]


def marginal_bounds(row_totals, column_totals):
    """Return the lowest and highest value each cell can take given only the totals.

    ``row_totals`` and ``column_totals`` end in the number of rows and columns and
    must have the same sum ``T``. The limits are the Fréchet bounds
    ``max(0, r + c - T)`` and ``min(r, c)``. They hold one cell at a time: not
    every combination of values inside them reproduces all the totals.
    """
    r = np.asarray(row_totals, dtype=float)
    c = np.asarray(column_totals, dtype=float)
    if not (np.isfinite(r).all() and np.isfinite(c).all()) or (r < 0).any() or (c < 0).any():
        raise ValueError("Totals must be finite and nonnegative")
    total = r.sum(axis=-1)
    if not np.allclose(total, c.sum(axis=-1), rtol=1e-9, atol=1e-9):
        raise ValueError("Row and column totals must have the same sum")
    r, c = r[..., :, None], c[..., None, :]
    return np.maximum(0, r + c - total[..., None, None]), np.minimum(r, c)


def describe_crossing(matrix):
    """Return index, expected cells, excess and possible range of one ``matrix``.

    ``excess`` is ``(m - r*c/T) / T``: positive where the cell exceeds its expected
    value, as a share of the total. ``low`` and ``high`` use the basis of the matrix.
    """
    m, total = _matrices(matrix)
    expected = expected_matrix(m)
    low, high = marginal_bounds(m.sum(axis=-1), m.sum(axis=-2))
    return {"index": crossing_index(m), "expected": expected,
            "excess": (m - expected) / total, "low": low, "high": high}


def _group_sums(labels, groups, name):
    """Return group names and a 0/1 membership table; every label belongs to one group."""
    members = [label for group in groups.values() for label in group]
    if len(groups) < 2 or sorted(members) != sorted(labels):
        raise ValueError(f"{name} must place every label in exactly one group: {list(labels)}")
    return tuple(groups), np.array([[label in group for label in labels]
                                    for group in groups.values()], dtype=float)


def group_matrix(data, config: MatrixConfig, *, row_groups=None, column_groups=None):
    """Add up rows and columns of every matrix, as Piper adds Na and K.

    ``data`` and ``config`` follow ``validate_matrix``. ``row_groups`` and
    ``column_groups`` map a new label to the list of labels it adds; each original
    label must appear once, and None keeps that side unchanged. Returns the records
    with their other fields intact and the matching ``MatrixConfig``.
    """
    report = validate_matrix(data, config)
    values = report["matrices"]
    rows, columns = config.row_labels, config.column_labels
    if row_groups is not None:
        rows, table = _group_sums(rows, row_groups, "row_groups")
        values = np.einsum("ij,njk->nik", table, values)
    if column_groups is not None:
        columns, table = _group_sums(columns, column_groups, "column_groups")
        values = np.einsum("ij,nkj->nki", table, values)
    source = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    records = [{**row, config.matrix_field: matrix.tolist()}
               for row, matrix in zip(source, values, strict=True)]
    return records, replace(config, row_labels=rows, column_labels=columns)


def margin_records(data, config: MatrixConfig, *, group_labels=("Rows", "Columns")):
    """Turn 3 × 3 matrices into the six totals that DTPM and TRPM show.

    ``data`` and ``config`` follow ``validate_matrix``; use ``group_matrix`` first
    when a side has more than three labels. ``group_labels`` names both panels.
    Returns records with the columns ``row_1`` to ``row_3``, ``column_1`` to
    ``column_3`` and ``crossing`` (see ``crossing_index``) and a ``Config`` with the
    same responses. The other fields of each record are kept, except the matrix.
    """
    if len(config.row_labels) != 3 or len(config.column_labels) != 3:
        raise ValueError("margin_records needs three rows and three columns; use group_matrix")
    report = validate_matrix(data, config)
    names = [f"{side}_{i}" for side in ("row", "column") for i in (1, 2, 3)]
    source = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    if any(name in row for row in source for name in (*names, "crossing")):
        raise ValueError(f"Records already use one of the columns {[*names, 'crossing']}")
    index = crossing_index(report["matrices"])
    records = []
    for row, matrix, hidden in zip(source, report["matrices"], index, strict=True):
        kept = {key: value for key, value in row.items() if key != config.matrix_field}
        totals = np.concatenate([matrix.sum(axis=1), matrix.sum(axis=0)])
        records.append({**kept, **dict(zip(names, totals.tolist(), strict=True)), "crossing": float(hidden)})
    specs = [VariableSpec(name, config.basis, "identity", None, label)
             for name, label in zip(names, (*config.row_labels, *config.column_labels), strict=True)]
    return records, Config(config.id, (tuple(specs[:3]), tuple(specs[3:])),
                           tuple(config.responses), tuple(group_labels))
