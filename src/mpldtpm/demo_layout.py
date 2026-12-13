"""Render a case with the proportional presentation now anchored by Demo."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.patches import Polygon

from .diagram_style import (DIAMOND, add_bottom_texts, add_top_texts,
                            annotate_side, set_panel_gap, ternary_axis_title,
                            ternary_tick_text, triangle_display_transform)
from .plotting import plot
from .profiles import DEFAULT_PROFILE, _merge, resolve_profile
from .ratio_view import ratio_label_text
from .style import resolve_style
from .reference import add_reference_points
from .facies_view import export_facies_views
from .validation import (export_coordinates, normalized_ids, normalized_records,
                         validate)
from .export import close_on_error, save_figure
import json


DISPLAY_NAMES = {
    "solvent_mL_per_0p5g": "Solvent volume",
    "methanol_pct": "Methanol",
    "amplitude_pct": "Amplitude",
    "temperature_C": "Temperature",
    "cycle_s": "Cycle",
    "anthocyanins_mg_g_pred": "Anthocyanins",
    "phenolics_mg_g_pred": "Phenolics",
}


def _display_name(spec):
    """Return the reader-facing name of one input."""
    return DISPLAY_NAMES.get(spec.name, spec.name.replace("_", " "))


def stretch_rhombus(ax, stretch, ylim):
    """Turn a rotated square into the tall Demo rhombus without moving data in x.

    Density cells are areas in panel units, so their shape and clip stretch with
    the frame. Record markers keep their own shape and only change position.
    """
    for line in ax.lines:
        x, y = line.get_data()
        line.set_data(x, np.asarray(y) * stretch)
    for patch in ax.patches:
        patch.set_xy(np.asarray(patch.get_xy()) * [1, stretch])
    for collection in ax.collections:
        collection.set_offsets(np.asarray(collection.get_offsets()) * [1, stretch])
        if not isinstance(collection, PathCollection):
            for path in collection.get_paths():
                path.vertices = np.asarray(path.vertices) * [1, stretch]
            if collection.get_clip_path() is not None:
                collection.set_clip_path(Polygon(DIAMOND * [1, stretch], closed=True,
                                                 transform=ax.transData))
    for label in ax.texts:
        label.set_visible(False)
    ax.set_ylim(*ylim)


def _stretch_legend(fig, ax, panel, stretch):
    """Keep the intensity legend beside a rhombus after its vertical stretch."""
    legend = fig.dtpm_artists["magnitude_legends"].get(panel)
    if legend is not None:
        x, y = fig.dtpm_style["magnitude"]["ratio_legend_positions"][panel]
        legend.set_bbox_to_anchor((x, y * stretch), transform=triangle_display_transform(ax))


def ternary_note(style):
    """Explain the two kinds of ternary percentage used by the figure."""
    if style["ternary_scale"]["autoscale_method"] == "affine_closure":
        return "Both triangles: stretched display % of transformed inputs; original values and units by ID."
    scale = style["ternary_scale"]
    return (f"{scale['share_label']}: actual share. {scale['transformed_label']}: share of the inputs "
            "after scaling each one 0–1 between its limits. Original values and units by ID.")


def _restore_hybrid_fill(fig, mode):
    """Keep supplied-probability colors after the matrix links are redrawn."""
    if mode == "H":
        settings = fig.dtpm_style["modes"]
        cmap = plt.get_cmap(settings["hybrid_cmap"])
        for artist, record_id in fig.dtpm_artists["points"].items():
            info = fig.dtpm_hybrid_by_id[record_id]
            artist.set_facecolor(cmap(info["probability"]) if info["supported"]
                                 else settings["hybrid_unsupported_color"])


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
        (output / name).write_text(json.dumps(_finite(payload), indent=2, ensure_ascii=False,
                                              allow_nan=False), encoding="utf-8")
    if fig.dtpm_architecture == "cmfm":
        (output / "matrices.json").write_text(json.dumps({
            "basis": config.basis, "row_labels": config.row_labels,
            "column_labels": config.column_labels,
            "response_bounds": config.response_bounds.tolist(),
            "response_units": [spec.unit for spec in config.responses],
            "values_by_id": {rid: values.tolist() for rid, values in fig.dtpm_matrices.items()}
        }, indent=2, ensure_ascii=False), encoding="utf-8")


@close_on_error
def render(data, config, output: Path, case: str = "DTPM", *,
           profile: str = DEFAULT_PROFILE, response_facies=None,
           reference_points=None, density=False, group_by=None,
           selected_ids=(), export_views=False, view_label=None,
           architecture: str = "dtpm", matrix_ids=None, mode: str = "P", hybrid=None,
           style_overrides=None, presentation_overrides=None, stem=None) -> dict:
    """Export any data layer using one proportional profile and shared geometry.

    The same profile drives DTPM, TRPM and CMFM.

    Parameters
    ----------
    data, config, architecture, density, group_by, selected_ids, response_facies,
    matrix_ids, mode, hybrid
        Same meaning as in ``plot``; density is off unless requested.
    output : path
        Folder for the figure, coordinates and manifest.
    case : str
        Name shown in the title and used in the default file name.
    profile : str
        One of ``PROFILE_NAMES``.
    reference_points : list
        Sourced markers for ``add_reference_points``; DTPM and TRPM only.
    export_views : bool
        Also export one figure per facies; requires ``response_facies``.
    view_label : str
        Short text added to the subtitle.
    style_overrides, presentation_overrides : mapping
        Partial changes applied to a copy. The named profile stays unchanged and
        the manifest records the resolved result.
    stem : str
        File name without extension; None builds it from case and profile.
    """
    style, presentation = resolve_profile(profile, architecture)
    for name in style["axis_autoscale"]:
        style["axis_autoscale"][name]["enabled"] = True
    if style_overrides:
        resolve_style(style_overrides)  # Reject unknown or invalid keys first.
        style = resolve_style(_merge(style, style_overrides))
    if presentation_overrides:
        unknown = set(presentation_overrides) - set(presentation)
        if unknown:
            raise ValueError(f"Unknown presentation parameter: {sorted(unknown)}")
        if "triangle_axis_values" in presentation_overrides:
            raise ValueError("triangle_axis_values follows the tick positions; "
                             "set style side_axes.tick_fractions instead")
        _merge(presentation, presentation_overrides)
    rows = normalized_records(data, config)
    selected_ids = normalized_ids(selected_ids)
    fig, axes = plot(rows, config, density=density, group_by=group_by,
                     response_facies=response_facies, selected_ids=selected_ids,
                     style=style, architecture=architecture, matrix_ids=matrix_ids,
                     mode=mode, hybrid=hybrid)
    if reference_points:
        add_reference_points(fig, axes, config, reference_points, style=style)
    diamond = axes[-1]
    stretch = presentation["diamond_stretch"]
    stretch_rhombus(diamond, stretch, presentation["diamond_ylim"])
    if architecture == "cmfm":
        x, y, width, height = fig.dtpm_lift(presentation["diamond_position"])
        diamond.set_position([x, y + presentation["panel_shift_y"], width, height])
        fig.canvas.draw()  # Apply the equal aspect before measuring side angles.
        fig.dtpm_refresh_links()
        _restore_hybrid_fill(fig, mode)
    else:
        diamond.set_position(presentation["diamond_position"])
        if architecture == "trpm":
            for panel, ax in zip("AB", axes[:2]):
                stretch_rhombus(ax, stretch, presentation["diamond_ylim"])
                _stretch_legend(fig, ax, panel, stretch)
        set_panel_gap(fig, axes, presentation["panel_gap"])
        for ax in axes[:2]:
            for label in ax.texts:
                label.set_visible(False)
        for ax in axes:
            box = ax.get_position()
            ax.set_position([box.x0, box.y0 + presentation["panel_shift_y"], box.width, box.height])
    for item in list(fig.texts):
        item.set_visible(False)

    tri = np.array([[0, 0], [1, 0], [.5, np.sqrt(3)/2]])
    fractions = style["side_axes"]["tick_fractions"]
    # Printed numbers come from the tick positions, so the two cannot disagree.
    presentation["triangle_axis_values"] = percents = [100 * (1 - f) for f in fractions]
    bottom_titles = []
    if architecture == "trpm":
        for panel, (ax, specs) in enumerate(zip(axes[:2], config.groups)):
            corners = np.asarray(ax.patches[0].get_xy())[:4]
            limits = fig.dtpm_axis_scale["AB"[panel]]["bounds"]
            titles = ratio_label_text(specs, style["architectures"]["ratio_labels"]["AB"[panel]], _display_name)
            for axis, corner in ((0, 1), (1, 3)):
                low, high = limits[axis]
                artists = annotate_side(
                    fig, ax, corners[0], corners[corner], titles[axis],
                    tuple(f"{100 * (low + (high - low) * f):.3g}"
                          for f in style["side_axes"]["tick_fractions"]),
                    center=(0, 0), style=style)
                bottom_titles.append(artists[-1])
    elif architecture == "cmfm":
        bottom_titles.extend(label for ax in axes[:-1] for label in ax.get_xticklabels())
    for panel, (ax, specs) in enumerate(zip(axes[:2], config.groups) if architecture == "dtpm" else ()):
        for edge, (start, end, spec) in enumerate(zip(
                (tri[0], tri[1], tri[2]), (tri[1], tri[2], tri[0]), specs)):
            inner = (panel == 0 and edge == 1) or (panel == 1 and edge == 2)
            fitted = fig.dtpm_axis_scale["AB"[panel]]
            title = ternary_axis_title(spec, specs, style, fitted=fitted, name=_display_name(spec))
            artists = annotate_side(
                fig, ax, start, end, title,
                ternary_tick_text(fitted, edge, percents, style),
                center=(.5, .29),
                inward=False, style=style,
                tick_offset_px=(style["side_axes"]["inner_tick_offset_px"] if inner else None))
            if edge == 0:
                bottom_titles.append(artists[-1])

    vertices = np.asarray(diamond.patches[0].get_xy())[:4]
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"])
    for start, end, response, limits, ascending in (
        (vertices[1], vertices[2], config.responses[1], bounds[1], True),
        (vertices[2], vertices[3], config.responses[0], bounds[0], False),
    ):
        along = fractions if ascending else [1 - f for f in fractions]
        annotate_side(fig, diamond, start, end,
                      f"{DISPLAY_NAMES.get(response.column, response.label or response.column)} ({response.unit})",
                      tuple(f"{limits[0] + (limits[1]-limits[0])*f:.3g}" for f in along),
                      center=(0, 0), style=style)

    top = [dict(item) for item in presentation["top_texts"]]
    title = ("DUAL TERNARY FOOD MAP" if architecture == "dtpm" else
             style["architectures"][f"{architecture}_title"].split("|")[-1].strip())
    top[0]["text"] = f"{case} | {title}"
    kinds = {response.kind for response in config.responses}
    description = ("held-out predictions" if kinds == {"out_of_fold_prediction"}
                   else "supplied responses")
    inputs = (f"{len(config.row_labels)} × {len(config.column_labels)} joint matrix"
              if architecture == "cmfm" else "six inputs")
    top[1]["text"] = (f"{len(rows)} records · {inputs} · two {description}" +
                      (f" · {view_label}" if view_label else ""))
    top[0]["color"] = style["frame"]["ink"]
    top[1]["color"] = style["frame"]["muted"]
    add_top_texts(fig, diamond, vertices[2], top, style=style)
    bottom = [dict(item) for item in presentation["bottom_texts"]]
    bottom[0]["text"] = (
        ternary_note(style)
        if architecture == "dtpm" else style["architectures"][f"{architecture}_footer"])
    bottom[1]["text"] = ("Facies classify supplied responses; thresholds are synthetic Demo choices."
                         if response_facies and case == "Demo" else
                         "Facies classify supplied responses by the declared thresholds."
                         if response_facies else
                         "No case-specific facies thresholds were applied.")
    bottom[0]["color"] = style["frame"]["muted"]
    bottom[1]["color"] = style["frame"]["ink"]
    add_bottom_texts(fig, bottom_titles, bottom, style=style)

    output = Path(output)
    if output.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Profile outputs cannot be written inside the installed package")
    output.mkdir(parents=True, exist_ok=True)
    if stem is None:
        stem = f"{case}_Demo_layout" if profile == "demo" else f"{case}_{profile}"
        if architecture != "dtpm":
            stem = f"{case}_{architecture.upper()}_{profile}"
    for fmt in presentation["export_formats"]:
        save_figure(fig, output / f"{stem}.{fmt}", dpi=presentation["export_dpi"],
                    bbox_inches="tight", pad_inches=0.08)
    if architecture != "cmfm":
        export_coordinates(validate(rows, config), output / "coordinates.csv")
    if architecture != "dtpm":
        export_architecture_records(fig, rows, config, output)
    if fig.dtpm_facies is not None:
        (output / "facies_by_id.json").write_text(
            json.dumps(fig.dtpm_facies, indent=2, ensure_ascii=False), encoding="utf-8")
    if reference_points:
        (output / "reference_points.json").write_text(
            json.dumps(fig.dtpm_reference_points, indent=2), encoding="utf-8")
    if export_views:
        if fig.dtpm_facies is None:
            raise ValueError("Facies views require response_facies")
        export_facies_views(fig, output / "views", prefix="facies")
    if mode == "H":
        (output / "hybrid_by_id.json").write_text(json.dumps({
            "calibration_source": fig.dtpm_hybrid_calibration_source,
            "values_by_id": fig.dtpm_hybrid_by_id}, indent=2), encoding="utf-8")
    density_scale = getattr(fig, "dtpm_density_scale", None)
    if density_scale is not None:
        (output / "density_summary.json").write_text(json.dumps({
            "method": density_scale.method, "breaks": density_scale.breaks,
            "occupied_cells": density_scale.occupied_cells,
            "record_panel_occurrences": density_scale.observations,
        }, indent=2), encoding="utf-8")
    (output / "axis_autoscale.json").write_text(
        json.dumps(fig.dtpm_axis_scale, indent=2), encoding="utf-8")
    (output / "profile_manifest.json").write_text(json.dumps({
        "profile": profile, "architecture": architecture, "style": style,
        "customized": bool(style_overrides or presentation_overrides),
        "matrix_ids": list(fig.dtpm_matrix_ids) if architecture == "cmfm" else None,
        "presentation": {key: presentation[key] for key in (
            "diamond_stretch", "diamond_ylim", "diamond_position",
            "panel_gap", "panel_shift_y", "triangle_axis_values",
            "export_formats", "export_dpi")},
        "facies_thresholds_applied": response_facies is not None,
        "view_label": view_label,
        "density": density,
        "group_by": group_by,
        "selected_ids": list(selected_ids),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {"facies": fig.dtpm_facies, "density_occurrences": (
        density_scale.observations if density_scale is not None else None)}
    plt.close(fig)
    return summary


