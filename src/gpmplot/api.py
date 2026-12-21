"""Input-only convenience API on a validated configuration."""

import numpy as np

from .encoding import EncodedInputs, decode_inputs, encode_inputs
from .schema import Config
from .types import Records


def encode(data: Records, config: Config) -> EncodedInputs:
    """Encode six configured input columns; responses are not required."""
    rows = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    if not rows:
        raise ValueError("Data table is empty")
    names = [s.name for s in config.input_specs]
    missing = [name for name in names if name not in rows[0]]
    if missing:
        raise ValueError(f"Missing input columns: {', '.join(missing)}")
    try:
        values = np.array([[float(row[name]) for name in names] for row in rows], dtype=float)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid input value: {exc}") from exc
    return encode_inputs(values, config.input_specs)


def decode(encoded, config: Config) -> np.ndarray:
    """Return original-unit six-column input matrix in configured order."""
    return decode_inputs(encoded, config.input_specs)
