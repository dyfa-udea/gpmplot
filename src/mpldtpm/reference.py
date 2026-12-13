"""Explicit, traceable reference markers on all three DTPM panels."""

from collections.abc import Mapping
import numpy as np
from matplotlib.colors import is_color_like

from .architectures import trpm_ratios
from .axis_scale import ternary_focus
from .diagram_style import triangle_display_transform
from .encoding import encode_inputs
from .geometry import response_to_diamond, ternary_to_xy
from .ratio_view import ratio_display_xy
from .style import resolve_style


def add_reference_points(fig, axes, config, points, *, style=None):
    """Draw supplied original-unit inputs and supplied responses; never predict either."""
    architecture = getattr(fig, "dtpm_architecture", "dtpm")
    if architecture == "cmfm":
        raise ValueError("CMFM has no six-input panels for reference points")
    resolved = resolve_style(style if style is not None else fig.dtpm_style)
    defaults = resolved["reference_marker"]
    if not isinstance(points, (list, tuple)):
        raise ValueError("reference_points must be a list")
    artists = {}
    records = []
    input_names = [spec.name for spec in config.input_specs]
    response_names = [spec.column for spec in config.responses]
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"], dtype=float)
    for entry in points:
        if not isinstance(entry, Mapping) or not {"id", "inputs", "responses", "label", "status"} <= set(entry):
            raise ValueError("Each reference requires id, inputs, responses, label and status")
        if entry["status"] not in ("source_validated", "calculated", "observed", "proposed", "predicted"):
            raise ValueError("Unknown reference status")
        if entry["status"] in ("source_validated", "calculated") and not entry.get("source"):
            raise ValueError("source_validated or calculated reference requires a source")
        if not all(isinstance(entry[key], str) and entry[key] for key in ("id", "label")):
            raise ValueError("Reference id and label must be nonempty strings")
        if not isinstance(entry["inputs"], Mapping) or set(entry["inputs"]) != set(input_names):
            raise ValueError("Reference inputs must name all six configured variables")
        if not isinstance(entry["responses"], Mapping) or set(entry["responses"]) != set(response_names):
            raise ValueError("Reference responses must name both configured responses")
        try:
            inputs = np.asarray([entry["inputs"][name] for name in input_names], dtype=float)
            responses = np.asarray([entry["responses"][name] for name in response_names], dtype=float)
        except (TypeError, ValueError) as exc:
            raise ValueError("Reference values must be numeric") from exc
        if not np.isfinite(inputs).all() or not np.isfinite(responses).all():
            raise ValueError("Reference values must be finite")
        encoded = encode_inputs(inputs, config.input_specs)
        if encoded.above_bounds.any() or encoded.empty.any():
            raise ValueError("Reference inputs must be inside configured input bounds and nonempty")
        if np.any(responses < bounds[:, 0]) or np.any(responses > bounds[:, 1]):
            raise ValueError("Reference responses lie outside displayed bounds")
        marker = {**defaults, **entry.get("marker", {})}
        if set(marker) != set(defaults):
            raise ValueError("Unknown reference marker parameter")
        if (not is_color_like(marker["color"]) or not is_color_like(marker["edgecolor"]) or
                not np.isfinite(marker["size"]) or marker["size"] <= 0 or
                not np.isfinite(marker["linewidth"]) or marker["linewidth"] < 0 or
                not np.isfinite(marker["alpha"]) or not 0 <= marker["alpha"] <= 1 or
                not np.isfinite(marker["zorder"]) or not isinstance(marker["clip_on"], bool)):
            raise ValueError("Invalid reference marker style")
        if entry["id"] in artists:
            raise ValueError("Duplicate reference id")
        point_artists = []
        for panel, ax in enumerate(axes[:2]):
            focus = fig.dtpm_axis_scale[("A", "B")[panel]]
            if architecture == "trpm":
                ratios, undefined = trpm_ratios(encoded)
                limits = np.asarray(focus["bounds"])
                shown = ratios[0, panel] if not undefined[0, panel] else ratios[0, panel, :1]
                if np.any(shown < limits[:len(shown), 0]) or np.any(shown > limits[:len(shown), 1]):
                    raise ValueError("Reference ratios lie outside the displayed range")
                xy = ratio_display_xy(ratios[:, panel], undefined[:, panel], limits)[0]
            else:
                xy = ternary_to_xy(encoded.proportions[0, panel])
            if architecture == "dtpm" and any(focus["enabled"]):
                xy = ternary_focus(xy, focus)
            point_artists.append(ax.scatter(*xy, marker=marker["marker"], s=marker["size"],
                                            c=marker["color"], edgecolors=marker["edgecolor"],
                                            linewidths=marker["linewidth"], alpha=marker["alpha"],
                                            zorder=marker["zorder"], clip_on=marker["clip_on"],
                                            transform=triangle_display_transform(ax)))
        xy = response_to_diamond(responses.reshape(1, 2), bounds)[0]
        point_artists.append(axes[2].scatter(*xy, marker=marker["marker"], s=marker["size"],
                                              c=marker["color"], edgecolors=marker["edgecolor"],
                                              linewidths=marker["linewidth"], alpha=marker["alpha"],
                                              zorder=marker["zorder"], clip_on=marker["clip_on"]))
        artists[entry["id"]] = point_artists
        records.append({"id": entry["id"], "label": entry["label"],
                        "status": entry["status"], "source": entry.get("source"),
                        "response_origin": entry.get("response_origin"),
                        "inputs": {spec.name: {"value": float(entry["inputs"][spec.name]),
                                                "unit": spec.unit} for spec in config.input_specs},
                        "responses": {spec.column: {"value": float(entry["responses"][spec.column]),
                                                    "unit": spec.unit} for spec in config.responses},
                        "marker": marker})
    fig.dtpm_reference_points = records
    fig.dtpm_artists["reference_points"] = artists
    return artists
