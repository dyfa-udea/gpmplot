"""Tables and JSON files written beside a figure, shared by every export route."""

import json
from pathlib import Path

import numpy as np

from .crossing import describe_crossing
from .validation import export_coordinates, validate


def _write(path, payload, **options):
    """Write one indented UTF-8 JSON file."""
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, **options),
                    encoding="utf-8")


def _finite(value):
    """Represent undefined ratios as JSON null; their flags are exported too."""
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return None if isinstance(value, float) and not np.isfinite(value) else value


def export_architecture_records(fig, rows, config, output):
    """Write TRPM ratios or CMFM matrices beside the unchanged source records."""
    output = Path(output)
    for name, payload in (("coordinates.json", fig.dtpm_coordinates),
                          ("source_records.json", rows)):
        _write(output / name, _finite(payload), allow_nan=False)
    if fig.dtpm_architecture == "cmfm":
        _write(output / "matrices.json", {
            "basis": config.basis, "row_labels": config.row_labels,
            "column_labels": config.column_labels,
            "response_bounds": config.response_bounds.tolist(),
            "response_units": [spec.unit for spec in config.responses],
            "values_by_id": {rid: values.tolist() for rid, values in fig.dtpm_matrices.items()}})


def export_companions(fig, rows, config, output, *, density_geometry="hex", density_bins=12):
    """Write the numeric files that belong to the layers present in a figure."""
    output = Path(output)
    if fig.dtpm_architecture != "cmfm":
        export_coordinates(validate(rows, config), output / "coordinates.csv")
    if fig.dtpm_architecture != "dtpm":
        export_architecture_records(fig, rows, config, output)
    if fig.dtpm_facies is not None:
        _write(output / "facies_by_id.json", fig.dtpm_facies)
    if getattr(fig, "dtpm_layers", None):
        _write(output / "layers.json", fig.dtpm_layers)
    if fig.dtpm_architecture == "cmfm" and any(
            fig.dtpm_style["crossing"][key] for key in ("marks_visible", "bounds_visible")):
        _write(output / "crossing_by_id.json", {
            rid: {key: np.asarray(value).tolist() for key, value in describe_crossing(m).items()}
            for rid, m in fig.dtpm_matrices.items()})
    if getattr(fig, "dtpm_target", None) is not None:
        _write(output / "target_by_id.json", fig.dtpm_target)
    if getattr(fig, "dtpm_mode", "P") == "H":
        _write(output / "hybrid_by_id.json", {
            "calibration_source": fig.dtpm_hybrid_calibration_source,
            "values_by_id": fig.dtpm_hybrid_by_id})
    scale = getattr(fig, "dtpm_density_scale", None)
    if scale is not None:
        _write(output / "density_summary.json", {
            "geometry": density_geometry, "bins_per_side": density_bins,
            "method": scale.method, "breaks": scale.breaks,
            "occupied_cells_by_class": scale.cell_counts,
            "occupied_cells_three_panels": scale.occupied_cells,
            "record_panel_occurrences": scale.observations,
            "interpretation": "Each visible record may contribute once in each panel."})
