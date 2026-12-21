"""Validated portable configuration for supplied-response DTPM figures."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from .encoding import VariableSpec


@dataclass(frozen=True)
class ResponseSpec:
    """Supplied response column, unit, bounds, provenance kind, and display label."""
    column: str
    unit: str
    bounds: tuple[float, float]
    kind: str
    label: str | None = None

    @property
    def display_name(self) -> str:
        """Return the reader-facing name: the label, or the column without underscores."""
        return self.label or self.column.replace("_", " ")


@dataclass(frozen=True)
class Config:
    """Two three-input groups and exactly two supplied response specifications."""
    id: str
    groups: tuple[tuple[VariableSpec, ...], tuple[VariableSpec, ...]]
    responses: tuple[ResponseSpec, ResponseSpec]
    group_labels: tuple[str, str] = ("Group A", "Group B")

    @property
    def input_specs(self) -> tuple[VariableSpec, ...]:
        """Return six input specifications in A-then-B order."""
        return self.groups[0] + self.groups[1]

    @property
    def response_bounds(self) -> np.ndarray:
        """Return the two response intervals as a numeric matrix."""
        return np.array([r.bounds for r in self.responses], dtype=float)


def with_labels(config: Config, labels: Mapping[str, str] | str | PathLike[str]) -> Config:
    """Return a copy of a configuration with other names shown to the reader.

    ``labels`` maps column names to text, or is the path of a JSON file with that
    mapping. Columns, units and limits stay unchanged. Unknown columns are rejected.
    """
    if isinstance(labels, (str, Path)):
        labels = json.loads(Path(labels).read_text(encoding="utf-8"))
    if (not isinstance(labels, Mapping) or
            any(not isinstance(text, str) or not text.strip() for text in labels.values())):
        raise ValueError("labels must map column names to nonempty text")
    inputs = getattr(config, "input_specs", ())
    unknown = set(labels) - {spec.name for spec in inputs} - {
        spec.column for spec in config.responses}
    if unknown:
        raise ValueError(f"labels name unknown columns: {sorted(unknown)}")
    changes: dict[str, Any] = {"responses": tuple(replace(spec, label=labels.get(spec.column, spec.label))
                                  for spec in config.responses)}
    if inputs:
        changes["groups"] = tuple(tuple(
            replace(spec, label=labels.get(spec.name, spec.label)) for spec in group)
            for group in config.groups)
    return replace(config, **changes)


def load_config(path: str | Path) -> Config:
    """Read YAML, rejecting missing or ambiguous six-input/two-output contracts.

    Each input and response may carry an optional ``label`` for the figure.
    """
    with Path(path).open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError("Configuration must be a YAML mapping")
    try:
        id_column = raw["id"]
        groups_raw = raw["groups"]
        responses_raw = raw["responses"]
        if not isinstance(id_column, str) or not id_column:
            raise ValueError("id must name a nonempty column")
        if set(groups_raw) != {"A", "B"} or len(groups_raw["A"]) != 3 or len(groups_raw["B"]) != 3:
            raise ValueError("groups must contain A and B, each with exactly three variables")
        groups = tuple(tuple(VariableSpec(item["column"], item["unit"], item["transform"],
                                          tuple(item["bounds"]) if "bounds" in item else None,
                                          item.get("label"))
                             for item in groups_raw[key]) for key in ("A", "B"))
        if len(responses_raw) != 2:
            raise ValueError("Exactly two responses are required")
        responses = tuple(ResponseSpec(item["column"], item["unit"], tuple(item["bounds"]),
                                       item["kind"], item.get("label")) for item in responses_raw)
        labels_raw = raw.get("group_labels", {})
        group_labels = (str(labels_raw.get("A", "Group A")),
                        str(labels_raw.get("B", "Group B")))
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Missing or invalid configuration field: {exc}") from exc
    names = [s.name for group in groups for s in group] + [r.column for r in responses] + [id_column]
    if len(set(names)) != len(names):
        raise ValueError("ID, input and response columns must all have distinct names")
    for response in responses:
        lo, hi = response.bounds
        if (not response.column or not response.unit or not response.kind
                or not np.isfinite([lo, hi]).all() or hi <= lo):
            raise ValueError(f"Invalid response specification: {response.column}")
    return Config(id_column, groups, responses, group_labels)  # type: ignore[arg-type]
