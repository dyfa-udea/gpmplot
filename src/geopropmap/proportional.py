"""Geometry and side labels of the proportional layout, shared by every case.

The proportional layout is the Demo presentation: a tall response diamond, two
lower panels beside it and the scales written outside the panels.
"""

import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.patches import Polygon

from .axis_scale import linear_grid_levels, ternary_grid_levels
from .diagram_style import (DIAMOND, TRI, annotate_side, focal_limits, set_panel_gap, ternary_axis_title,
                            ternary_tick_text)
from .ratio_view import ratio_label_text
from .style import axis_titles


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
        collection.set_offsets(np.asarray(collection.get_offsets()).reshape(-1, 2) * [1, stretch])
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
        legend.set_bbox_to_anchor((x, y * stretch), transform=ax.transData)


def place_response(diamond, presentation):
    """Stretch the response diamond and move it to its position."""
    stretch = presentation["diamond_stretch"]
    stretch_rhombus(diamond, stretch, presentation["diamond_ylim"])
    target = diamond.figure.dtpm_artists.get("target")
    if target is not None and target["legend"] is not None:
        x, y = diamond.figure.dtpm_style["target"]["legend_position"]
        target["legend"].set_bbox_to_anchor((x, y * stretch), transform=diamond.transData)
    diamond.set_position(presentation["diamond_position"])


def place_panels(fig, axes, presentation):
    """Arrange the two lower DTPM or TRPM panels and remove their inner labels."""
    if fig.dtpm_architecture == "trpm":
        for panel, ax in zip("AB", axes[:2]):
            stretch_rhombus(ax, presentation["diamond_stretch"], presentation["diamond_ylim"])
            _stretch_legend(fig, ax, panel, presentation["diamond_stretch"])
    set_panel_gap(fig, axes, presentation["panel_gap"])
    for ax in axes[:2]:
        for label in ax.texts:
            label.set_visible(False)
    for ax in axes:
        box = ax.get_position()
        ax.set_position([box.x0, box.y0 + presentation["panel_shift_y"], box.width, box.height])


def show_selected_ids(fig, axes, stretch):
    """Show the IDs of highlighted records at their positions after the stretch."""
    rhombi = axes if fig.dtpm_architecture == "trpm" else axes[2:]
    for label in fig.dtpm_artists["id_labels"]:
        if label.axes in rhombi:
            label.xy = (label.xy[0], label.xy[1] * stretch)
        label.set_visible(True)


def tick_percents(style):
    """Return the ternary percentages at the configured tick positions."""
    return [100 * (1 - fraction) for fraction in style["side_axes"]["tick_fractions"]]


def tick_fractions(style, fitted, component):
    """Return the tick positions along one triangle side, from its own vertex to the next."""
    if style["side_axes"]["round_ticks"]:
        return [1 - level for level in ternary_grid_levels(fitted, style)[component]]
    return style["side_axes"]["tick_fractions"]


def label_triangles(fig, axes, config, style, *, names=None):
    """Write scales and titles beside both triangles; return the two lower titles.

    ``names`` replaces the display names, three per panel.
    """
    bottom_titles = []
    for panel, (ax, specs) in enumerate(zip(axes[:2], config.groups)):
        fitted = fig.dtpm_axis_scale["AB"[panel]]
        titles = axis_titles(style, "AB"[panel], [
            ternary_axis_title(spec, specs, style, fitted=fitted,
                               name=names[panel][edge] if names else None)
            for edge, spec in enumerate(specs)])
        for edge in range(3):
            fractions = tick_fractions(style, fitted, edge)
            inner = (panel == 0 and edge == 1) or (panel == 1 and edge == 2)
            artists = annotate_side(
                fig, ax, TRI[edge], TRI[(edge + 1) % 3], titles[edge],
                ternary_tick_text(fitted, edge, [100 * (1 - f) for f in fractions], style),
                center=(.5, .29), inward=False, style=style, fractions=fractions,
                tick_offset_px=style["side_axes"]["inner_tick_offset_px"] if inner else None)
            if style["frame"]["vertex_units_visible"]:
                for tick in artists[:-1]:
                    tick.set_visible(False)
            if edge == 0:
                bottom_titles.append(artists[-1])
    return bottom_titles


def label_ratios(fig, axes, config, style):
    """Write scales and titles beside both TRPM rhombi; return their titles."""
    titles_made = []
    for panel, (ax, specs) in enumerate(zip(axes[:2], config.groups)):
        corners = np.asarray(ax.patches[0].get_xy())[:4]
        limits = fig.dtpm_axis_scale["AB"[panel]]["bounds"]
        titles = ratio_label_text(specs, style, "AB"[panel])
        for axis, corner in ((0, 1), (1, 3)):
            low, high = limits[axis]
            fractions = linear_grid_levels(100 * low, 100 * high, style, style["side_axes"]["tick_fractions"])
            artists = annotate_side(
                fig, ax, corners[0], corners[corner], titles[axis],
                tuple(f"{100 * (low + (high - low) * f):.3g}" for f in fractions),
                center=(0, 0), style=style, fractions=fractions)
            titles_made.append(artists[-1])
    return titles_made


def label_responses(fig, diamond, config, style, *, titles=None):
    """Write both response scales beside the diamond and return its corners.

    ``titles`` replaces the default names, in response order.
    """
    corners = np.asarray(diamond.patches[0].get_xy())[:4]
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"])
    titles = axis_titles(style, "R", titles or [f"{spec.display_name} ({spec.unit})"
                                                for spec in config.responses])
    for start, end, index, ascending in ((1, 2, 1, True), (2, 3, 0, False)):
        low, high = bounds[index]
        fractions = linear_grid_levels(low, high, style, style["side_axes"]["tick_fractions"])
        if style["side_axes"]["round_ticks"] and not ascending:
            fractions = [1 - f for f in fractions]
        along = fractions if ascending else [1 - f for f in fractions]
        annotate_side(fig, diamond, corners[start], corners[end], titles[index],
                      tuple(f"{low + (high - low) * f:.3g}" for f in along),
                      center=(0, 0), style=style, fractions=fractions)
    return corners


def ternary_note(style, config):
    """Explain the percentages used by the figure and give the limits of scaled inputs."""
    scale, limits = style["ternary_scale"], focal_limits(config, style)
    if scale["autoscale_method"] == "affine_closure":
        note = "Both triangles: stretched display % of transformed inputs; original values and units by ID."
    elif all(spec.transform == "identity" for spec in config.input_specs):
        note = f"{scale['share_label']}: actual share. Original values and units by ID."
    else:
        note = (f"{scale['share_label']}: actual share. {scale['transformed_label']}: share of the inputs "
                "after scaling each one 0–1 between its limits. Original values and units by ID.")
    return f"{note}\n{limits}" if limits else note


def ratio_note(style, config):
    """Explain the two TRPM axes and give the limits of scaled inputs."""
    return "\n".join(part for part in (style["architectures"]["trpm_footer"],
                                       focal_limits(config, style)) if part)
