"""Reversible encoding of two groups of three inputs.

All calculations use float64. The complete encoding retains proportions, both
group magnitudes and empty-group flags; triangle positions alone are lossy.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True)
class VariableSpec:
    """Original-unit input column and its dimensionless encoding rule."""
    name: str
    unit: str
    transform: Literal["identity", "minmax"]
    bounds: tuple[float, float] | None = None
    label: str | None = None

    @property
    def display_name(self) -> str:
        """Return the reader-facing name: the label, or the column without underscores."""
        return self.label or self.name.replace("_", " ")

    def __post_init__(self) -> None:
        """Reject incomplete units or inconsistent transform bounds."""
        if not self.name or not self.unit:
            raise ValueError("Every variable requires a name and original unit")
        if self.transform == "minmax":
            if self.bounds is None or len(self.bounds) != 2:
                raise ValueError(f"{self.name}: minmax requires (lower, upper) bounds")
            lo, hi = self.bounds
            if not np.isfinite([lo, hi]).all() or hi <= lo:
                raise ValueError(f"{self.name}: bounds must be finite and upper > lower")
        elif self.transform == "identity":
            if self.bounds is not None:
                raise ValueError(f"{self.name}: identity does not use minmax bounds")
        else:
            raise ValueError(f"{self.name}: unknown transform {self.transform!r}")


@dataclass(frozen=True)
class EncodedInputs:
    """Reversible input shares, magnitudes, and validation flags by record."""
    proportions: np.ndarray  # (records, groups, 3); zero sentinel for empty groups
    magnitudes: np.ndarray  # (records, groups)
    empty: np.ndarray  # (records, groups)
    above_bounds: np.ndarray  # (records, 6); minmax only, never clipped


_DIMENSIONLESS = {"1", "dimensionless", "fraction", "ratio"}


def _validate_specs(specs: Sequence[VariableSpec]) -> tuple[VariableSpec, ...]:
    """Require six distinct inputs and commensurate raw-unit triplets."""
    specs = tuple(specs)
    if len(specs) != 6 or len({s.name for s in specs}) != 6:
        raise ValueError("Exactly six distinctly named variable specifications are required")
    for group in (specs[:3], specs[3:]):
        identities = [s for s in group if s.transform == "identity"]
        if not identities:
            continue
        if len(identities) == 3 and len({s.unit for s in identities}) == 1:
            continue  # commensurate mixture masses or fractions on a declared basis
        if any(s.unit not in _DIMENSIONLESS for s in identities):
            raise ValueError("Mixed-unit triplets require dimensionless transforms")
    return specs


def _matrix(x: np.ndarray) -> np.ndarray:
    """Convert one or more six-input records to a finite float matrix."""
    values = np.asarray(x, dtype=np.float64)
    if values.ndim == 1:
        values = values.reshape(1, -1)
    if values.ndim != 2 or values.shape[1] != 6:
        raise ValueError("Input array must have six columns in configured order")
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite input value")
    return values


def encode_inputs(x: np.ndarray, specs: Sequence[VariableSpec]) -> EncodedInputs:
    """Encode six original-unit inputs; reject negative z, flag z>1 for minmax."""
    specs = _validate_specs(specs)
    values = _matrix(x)
    z = np.empty_like(values)
    above = np.zeros(values.shape, dtype=bool)
    for i, spec in enumerate(specs):
        if spec.transform == "identity":
            z[:, i] = values[:, i]
        else:
            lo, hi = spec.bounds  # type: ignore[misc]
            z[:, i] = (values[:, i] - lo) / (hi - lo)
            above[:, i] = z[:, i] > 1.0
    if not np.isfinite(z).all() or (z < 0).any():
        raise ValueError("Negative or nonfinite transformed value; values below lower bound are invalid")
    groups = z.reshape(-1, 2, 3)
    magnitudes = groups.sum(axis=2)
    if not np.isfinite(magnitudes).all():
        raise ValueError("Nonfinite group magnitude")
    empty = magnitudes == 0
    proportions = np.zeros_like(groups)
    np.divide(groups, magnitudes[:, :, None], out=proportions, where=~empty[:, :, None])
    return EncodedInputs(proportions, magnitudes, empty, above)


def decode_inputs(encoded: EncodedInputs, specs: Sequence[VariableSpec]) -> np.ndarray:
    """Recover original-unit inputs from the complete encoding."""
    specs = _validate_specs(specs)
    a = np.asarray(encoded.proportions, dtype=np.float64)
    s = np.asarray(encoded.magnitudes, dtype=np.float64)
    empty = np.asarray(encoded.empty, dtype=bool)
    if a.ndim != 3 or a.shape[1:] != (2, 3) or s.shape != a.shape[:2] or empty.shape != s.shape:
        raise ValueError("Encoding shapes must be (n,2,3), (n,2), (n,2)")
    if not np.isfinite(a).all() or not np.isfinite(s).all() or (a < 0).any() or (s < 0).any():
        raise ValueError("Invalid proportion or magnitude")
    if np.any(empty != (s == 0)) or np.any(a[empty] != 0):
        raise ValueError("Empty-group sentinel and magnitude disagree")
    if np.any(~empty & (np.abs(a.sum(axis=2) - 1) > 1e-12)):
        raise ValueError("Nonempty triplet proportions must sum to one")
    z = (a * s[:, :, None]).reshape(-1, 6)
    x = np.empty_like(z)
    for i, spec in enumerate(specs):
        if spec.transform == "identity":
            x[:, i] = z[:, i]
        else:
            lo, hi = spec.bounds  # type: ignore[misc]
            x[:, i] = lo + z[:, i] * (hi - lo)
    return x
