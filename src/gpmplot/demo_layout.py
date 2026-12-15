"""Render a case with the proportional presentation now anchored by Demo."""

import json
from pathlib import Path

import matplotlib.pyplot as plt

from .companions import export_architecture_records, export_companions
from .diagram_style import add_bottom_texts, add_top_texts
from .export import close_on_error, content_box, save_figure
from .facies_view import export_facies_views
from .layers import matrix_note, restore_layers
from .legends import finish_legends
from .plotting import plot
from .profiles import DEFAULT_PROFILE, _merge, resolve_profile
from .proportional import (label_ratios, label_responses, label_triangles, place_panels,
                           place_response, ratio_note, show_selected_ids, stretch_rhombus, ternary_note,
                           tick_percents)
from .reference import add_reference_points
from .style import caption, resolve_style
from .validation import normalized_ids, normalized_records

__all__ = ["render", "export_architecture_records", "stretch_rhombus", "ternary_note"]


def _resolve_look(profile, architecture, style_overrides, presentation_overrides):
    """Apply partial changes to a fresh copy of the named profile."""
    style, presentation = resolve_profile(profile, architecture)
    for name in style["axis_autoscale"]:
        style["axis_autoscale"][name]["enabled"] = True
    if style_overrides:
        if isinstance(style_overrides, (str, Path)):
            style_overrides = json.loads(Path(style_overrides).read_text(encoding="utf-8"))
        resolve_style(style_overrides)  # Reject unknown or invalid keys first.
        style = resolve_style(_merge(style, style_overrides))
        # The proportional layout exports from its presentation; honor both places.
        export = style_overrides.get("export", {})
        presentation["export_formats"] = export.get("formats", presentation["export_formats"])
        presentation["export_dpi"] = export.get("dpi", presentation["export_dpi"])
    if presentation_overrides:
        unknown = set(presentation_overrides) - set(presentation)
        if unknown:
            raise ValueError(f"Unknown presentation parameter: {sorted(unknown)}")
        if "triangle_axis_values" in presentation_overrides:
            raise ValueError("triangle_axis_values follows the tick positions; "
                             "set style side_axes.tick_fractions instead")
        _merge(presentation, presentation_overrides)
    # Printed numbers come from the tick positions, so the two cannot disagree.
    # Round values depend on each display window, so no common list exists for them.
    presentation["triangle_axis_values"] = "round" if style["side_axes"]["round_ticks"] else tick_percents(style)
    return style, presentation


def _restore_hybrid_fill(fig, mode):
    """Keep supplied-probability colors after the matrix links are redrawn."""
    if mode == "H":
        settings = fig.dtpm_style["modes"]
        cmap = plt.get_cmap(settings["hybrid_cmap"])
        for artist, record_id in fig.dtpm_artists["points"].items():
            info = fig.dtpm_hybrid_by_id[record_id]
            artist.set_facecolor(cmap(info["probability"]) if info["supported"]
                                 else settings["hybrid_unsupported_color"])


def _arrange(fig, axes, presentation, mode, label_selected):
    """Move the panels of any architecture to the proportional layout."""
    diamond = axes[-1]
    place_response(diamond, presentation)
    if fig.dtpm_architecture == "cmfm":
        x, y, width, height = fig.dtpm_lift(presentation["diamond_position"])
        diamond.set_position([x, y + presentation["panel_shift_y"], width, height])
        fig.canvas.draw()  # Apply the equal aspect before measuring side angles.
        fig.dtpm_refresh_links()
        _restore_hybrid_fill(fig, mode)
    else:
        place_panels(fig, axes, presentation)
        if label_selected:
            show_selected_ids(fig, axes, presentation["diamond_stretch"])
    restore_layers(fig, axes, presentation["diamond_stretch"])
    for item in list(fig.texts):
        item.set_visible(False)


def _label_sides(fig, axes, config, style):
    """Write every side scale; return the lower titles and the diamond corners."""
    if fig.dtpm_architecture == "trpm":
        lower = label_ratios(fig, axes, config, style)
    elif fig.dtpm_architecture == "cmfm":
        lower = [label for ax in axes[:-1] for label in ax.get_xticklabels()]
    else:
        lower = label_triangles(fig, axes, config, style)
    return lower, label_responses(fig, axes[-1], config, style)


def _write_captions(fig, diamond, tip, lower, config, style, presentation, *,
                    case, n_records, view_label):
    """Write the title block above the diamond and the notes below the panels."""
    architecture = fig.dtpm_architecture
    ink, muted = style["frame"]["ink"], style["frame"]["muted"]
    title = ("DUAL TERNARY PROPERTY MAP" if architecture == "dtpm" else
             style["architectures"][f"{architecture}_title"].split("|")[-1].strip())
    kinds = {response.kind for response in config.responses}
    description = ("held-out predictions" if kinds == {"out_of_fold_prediction"}
                   else "supplied responses")
    inputs = (f"{len(config.row_labels)} × {len(config.column_labels)} joint matrix"
              if architecture == "cmfm" else "six inputs")
    top = [dict(item) for item in presentation["top_texts"]]
    fields = {"case": case, "n_records": n_records}

    def write(entry, key, default, color, **values):
        """Set one text; an empty caption leaves no artist and no space."""
        entry.update(text=caption(style, key, default, **values), color=color)
        if not entry["text"]:
            entry["visible"] = False

    write(top[0], "title", f"{case} | {title}", ink, **fields)
    write(top[1], "subtitle", f"{n_records} records · {inputs} · two {description}" +
          (f" · {view_label}" if view_label else ""), muted, **fields)
    add_top_texts(fig, diamond, tip, top, style=style)
    bottom = [dict(item) for item in presentation["bottom_texts"]]
    write(bottom[0], "note", ternary_note(style, config) if architecture == "dtpm" else
          matrix_note(style) if architecture == "cmfm" else ratio_note(style, config), muted)
    write(bottom[1], "facies_note", (
        "No case-specific facies thresholds were applied." if fig.dtpm_facies is None else
        "Facies classify supplied responses; thresholds are synthetic Demo choices."
        if case == "Demo" else
        "Facies classify supplied responses by the declared thresholds."), ink)
    add_bottom_texts(fig, lower, bottom, style=style)


def _default_stem(case, profile, architecture):
    """Build the file name used when the caller gives none."""
    if architecture != "dtpm":
        return f"{case}_{architecture.upper()}_{profile}"
    return f"{case}_Demo_layout" if profile == "demo" else f"{case}_{profile}"


@close_on_error
def render(data, config, output: Path, case: str = "DTPM", *,
           profile: str = DEFAULT_PROFILE, response_facies=None,
           reference_points=None, density=False, density_bins: int = 12,
           density_method: str = "linear", density_classes: int = 6,
           density_geometry: str = "hex", group_by=None,
           selected_ids=(), label_selected=False, target=None, facies_focus=None,
           export_views=False, views_folder="views", views_prefix="facies", view_label=None,
           architecture: str = "dtpm", matrix_ids=None, mode: str = "P", hybrid=None,
           crossing=None, third_ratio=None, outcome=None, paths=None, color_value=None,
           style_overrides=None, presentation_overrides=None, stem=None) -> dict:
    """Export any data layer using one proportional profile and shared geometry.

    The same profile drives DTPM, TRPM and CMFM.

    Parameters
    ----------
    data, config, architecture, density, density_bins, density_method, \
density_classes, density_geometry, group_by, selected_ids, response_facies, \
matrix_ids, mode, hybrid, target, crossing, third_ratio, outcome, paths, \
color_value
        Same meaning as in ``plot``; density is off unless requested.
    output : path
        Folder for the figure, coordinates and manifest.
    case : str
        Name shown in the title and used in the default file name.
    profile : str
        One of ``PROFILE_NAMES``.
    reference_points : list
        Sourced markers for ``add_reference_points``; DTPM and TRPM only.
    label_selected : bool
        Write the ID beside each record in ``selected_ids``; DTPM and TRPM.
    facies_focus : str
        Facies label to highlight in every panel with points.
    export_views : bool
        Also export one figure per facies; requires ``response_facies``.
    views_folder, views_prefix : str
        Subfolder and file prefix of those figures.
    view_label : str
        Short text added to the subtitle.
    style_overrides, presentation_overrides : mapping
        Partial changes applied to a copy. The named profile stays unchanged and
        the manifest records the resolved result. ``style_overrides`` also accepts
        a JSON path; its ``export`` formats and dpi apply to this layout.
    stem : str
        File name without extension; None builds it from case and profile.
    """
    if (export_views or facies_focus is not None) and response_facies is None:
        raise ValueError("Facies focus and views require response_facies")
    output = Path(output)
    if output.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Profile outputs cannot be written inside the installed package")
    style, presentation = _resolve_look(profile, architecture, style_overrides,
                                        presentation_overrides)
    rows = normalized_records(data, config)
    selected_ids = normalized_ids(selected_ids)
    fig, axes = plot(rows, config, density=density, density_bins=density_bins,
                     density_method=density_method, density_classes=density_classes,
                     density_geometry=density_geometry, group_by=group_by,
                     response_facies=response_facies, selected_ids=selected_ids,
                     style=style, architecture=architecture, matrix_ids=matrix_ids,
                     mode=mode, hybrid=hybrid, target=target, crossing=crossing,
                     third_ratio=third_ratio, outcome=outcome, paths=paths,
                     color_value=color_value)
    if reference_points:
        add_reference_points(fig, axes, config, reference_points, style=style)
    _arrange(fig, axes, presentation, mode, label_selected and bool(selected_ids))
    lower, corners = _label_sides(fig, axes, config, style)
    # Short axis titles may end above the lower vertices, so both limit the notes.
    lower = [*lower, *(ax.patches[0] for ax in axes[:-1] if ax.patches)]
    _write_captions(fig, axes[-1], corners[2], lower, config, style, presentation,
                    case=case, n_records=len(rows), view_label=view_label)
    finish_legends(fig, style if architecture != "cmfm" else fig.dtpm_style)
    if facies_focus is not None:
        fig.dtpm_set_facies(facies_focus)

    output.mkdir(parents=True, exist_ok=True)
    stem = stem or _default_stem(case, profile, architecture)
    # The content box already includes the margin.
    crop = ({"bbox_inches": content_box(fig)} if style["export"]["crop_to_content"] else
            {"bbox_inches": "tight", "pad_inches": 0.08})
    for fmt in presentation["export_formats"]:
        save_figure(fig, output / f"{stem}.{fmt}", dpi=presentation["export_dpi"], **crop)
    export_companions(fig, rows, config, output, density_geometry=density_geometry,
                      density_bins=density_bins)
    if reference_points:
        (output / "reference_points.json").write_text(
            json.dumps(fig.dtpm_reference_points, indent=2), encoding="utf-8")
    if export_views:
        export_facies_views(fig, output / views_folder, prefix=views_prefix)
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
        "facies_focus": facies_focus,
        "view_label": view_label,
        "density": density,
        "group_by": group_by,
        "selected_ids": list(selected_ids),
        "target": fig.dtpm_target["intervals"] if target is not None else None,
        "layers": sorted(getattr(fig, "dtpm_layers", {})),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    scale = getattr(fig, "dtpm_density_scale", None)
    summary = {"facies": fig.dtpm_facies,
               "target": getattr(fig, "dtpm_target", None),
               "layers": getattr(fig, "dtpm_layers", None),
               "density_occurrences": scale.observations if scale is not None else None}
    plt.close(fig)
    return summary
