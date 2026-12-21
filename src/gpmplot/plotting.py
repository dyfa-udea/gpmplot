"""Three ordinary Matplotlib axes with shared record IDs."""

from collections.abc import Mapping
from typing import Any

import matplotlib as mpl
import numpy as np
from matplotlib.axes import Axes
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

from .architectures import MatrixConfig, trpm_coordinates
from .axis_scale import apply_axis_autoscale
from .categories import category_legend_handles, category_palette
from .density import affine_cell_collection, classify_occupancy
from .diagram_style import (
    DIAMOND,
    TRI,
    create_layout,
    draw_response_frame,
    draw_ternary_frame,
    focal_limits,
    set_panel_gap,
)
from .export import close_on_error
from .facies import draw_facies_regions, facies_legend, response_facies_classes
from .facies_view import attach_facies_view
from .interaction import attach_cursor
from .layers import draw_layers, prepare_layers
from .legends import bar_orientation, finish_legends
from .magnitude import add_magnitude_legend, magnitude_scale
from .points import draw_records, label_placement
from .ratio_view import apply_ratio_display, draw_ratio_frame
from .schema import Config
from .style import apply_fontfamily, caption, marker_style, resolve_style
from .target_view import draw_target
from .types import RecordIds, Records, StyleSource, Target
from .validation import normalized_ids, normalized_records, validate

PANELS = ("A", "B", "R")
_COORDINATES = (("A_x", "A_y"), ("B_x", "B_y"), ("D_x", "D_y"))


def _draw_panel_frame(ax, group, config, axis_scale, style, ratio):
    """Draw the empty triangle, ratio rhombus or response diamond of one panel."""
    frame = style["frame"]
    if group == 2:
        draw_response_frame(ax, config.responses, np.asarray(axis_scale["R"]["bounds"]),
                            fill=frame["fills"][2], style=style, fill_index=2)
        return
    panel = PANELS[group]
    title = f"{group + 1:02d}  |  {config.group_labels[group].upper()}"
    if ratio:
        draw_ratio_frame(ax, config.groups[group], title, axis_scale[panel]["bounds"],
                         fill=frame["fills"][group], style=style, fill_index=group)
        return
    if any(axis_scale[panel]["enabled"]):
        title += " [AUTOSCALE]"
        style = {**style, "text": {**style["text"], "panel_subtitle":
                 "Autoscaled window · tick labels keep their actual values"}}
    draw_ternary_frame(ax, config.groups[group], title, fill=frame["fills"][group],
                       style=style, fill_index=group, fitted=axis_scale[panel])


def _draw_density_cells(ax, group, xy, style, *, bins, geometry, ratio):
    """Count the records of one panel in hexagons or local affine cells."""
    frame, dens = style["frame"], style["density"]
    triangle = group < 2 and not ratio
    if geometry == "affine":
        cells = affine_cell_collection(xy, panel=2 if ratio else group, bins=bins,
                                       cmap=dens["cmap"], edgecolor=dens["edgecolor"],
                                       linewidth=dens["affine_linewidth"])
        ax.add_collection(cells)
        return cells
    shape = "triangle" if triangle else "diamond"
    counted = Axes.hexbin(ax, xy[:, 0], xy[:, 1], gridsize=bins,
                          extent=(*frame[f"{shape}_xlim"], *frame[f"{shape}_ylim"]), mincnt=1)
    # One polygon per cell in panel units: the PDF backend of Matplotlib 3.11 drops the
    # hexagons that hexbin places at negative offsets.
    hexagon = counted.get_paths()[0].vertices
    cells = PolyCollection([hexagon + center for center in counted.get_offsets()],
                           closed=False, cmap=dens["cmap"], edgecolors="face",
                           linewidths=dens["hex_linewidth"], zorder=3)
    cells.set_array(counted.get_array())
    counted.remove()
    ax.add_collection(cells, autolim=False)
    cells.set_clip_path(Polygon(TRI if triangle else DIAMOND, closed=True,
                                transform=ax.transData))
    return cells


def _share_density_scale(fig, mappables, style, *, method, classes):
    """Give every panel one frequency scale and draw and return its color bar."""
    dens = style["density"]
    scale = classify_occupancy((cells.get_array() for _, cells in mappables),
                               method=method, classes=classes)
    fig.gpm.density_scale = scale
    for _, cells in mappables:
        cells.set_norm(scale.norm)
    cb = fig.colorbar(mappables[0][1], cax=fig.add_axes(dens["colorbar_position"]),
                      orientation=bar_orientation(style, dens["colorbar_orientation"]))
    low, high = int(np.ceil(scale.breaks[0])), int(np.floor(scale.breaks[-1]))
    ticks = (np.arange(low, high + 1) if high - low <= dens["colorbar_all_ticks_max_span"] else
             np.unique(np.rint(np.linspace(low, high, dens["colorbar_sparse_tick_count"])).astype(int)))
    cb.set_ticks(ticks)
    cb.ax.tick_params(labelsize=dens["colorbar_tick_size"], length=dens["colorbar_tick_length"])
    cb.set_label(dens["colorbar_label"], fontsize=dens["colorbar_label_size"])
    return cb


def _label_selected(ax, rows, keys, color_of, style):
    """Write the ID beside each highlighted record."""
    txt = style["text"]
    return [ax.annotate(row["record_id"], (row[keys[0]], row[keys[1]]),
                        textcoords="offset points", fontsize=txt["selected_id_size"],
                        fontweight=txt["selected_id_weight"],
                        **label_placement(row["record_id"], color_of(row["record_id"]), style))
            for row in rows]


def _write_figure_texts(fig, report, config, style, *, density, ratio):
    """Write the title, the record counts and the footer of the generic layout."""
    frame, txt = style["frame"], style["text"]
    fields = {"case": "", "n_records": report["n_records"]}
    title = caption(style, "title", style["architectures"]["trpm_title"] if ratio else
                    txt["title"], **fields)
    if ratio:
        fig.suptitle(title, x=txt["title_position"][0],
                     y=txt["title_position"][1], fontsize=txt["title_size"],
                     fontweight=txt["heading_weight"], color=frame["ink"], va="baseline")
    elif title:
        fig.text(*txt["title_position"], title, ha="center", fontsize=txt["title_size"],
                 fontweight=txt["heading_weight"], color=frame["ink"])
    fig.text(*txt["subtitle_position"], caption(
             style, "subtitle",
             f"{report['n_records']} records  ·  {report['n_above_upper']} input-bound exclusions  ·  "
             f"{report['n_response_outside_display']} response-display omissions  ·  "
             f"{report['n_exact_collisions_A']}/{report['n_exact_collisions_B']}/"
             f"{report['n_exact_collisions_D']} exact A/B/C coincidences", **fields),
             ha="center", fontsize=txt["subtitle_size"], color=frame["muted"])
    footer = style["architectures"]["trpm_footer"] if ratio else txt["footer"]
    if footer and focal_limits(config, style):
        footer += "\n" + focal_limits(config, style)
    footer = caption(style, "note", footer)
    if not density and footer:
        fig.text(*txt["footer_position"], footer,
                 ha="center", fontsize=txt["footer_size"], color=frame["muted"])


DENSITY_OPTIONS = {"bins": 12, "method": "linear", "classes": 6, "geometry": "hex"}
"""Defaults of the ``density`` mapping of ``plot``: cells per side, frequency
scale, number of color classes, and ``hex`` or ``affine`` cells."""
LAYER_NAMES = ("crossing", "third_ratio", "outcome", "paths", "color_value")
"""Keys of the ``layers`` mapping of ``plot``."""


def density_options(density: bool | Mapping[str, Any] | None,
                    ) -> tuple[bool | None, dict[str, Any]]:
    """Split ``density`` into the on/off choice and the complete cell options.

    ``True``, ``False`` and ``None`` (automatic) keep the default cells. A mapping
    switches the layer on unless it gives ``"enabled"`` (``True``, ``False`` or
    ``None``) and overrides any key of ``DENSITY_OPTIONS``.
    """
    if density is None or isinstance(density, bool):
        return density, dict(DENSITY_OPTIONS)
    if not isinstance(density, Mapping):
        raise ValueError("density must be True, False, None or a mapping")
    unknown = set(density) - {"enabled", *DENSITY_OPTIONS}
    if unknown:
        raise ValueError(f"Unknown density option(s): {sorted(unknown)}")
    enabled = density.get("enabled", True)
    if enabled is not None and not isinstance(enabled, bool):
        raise ValueError("density.enabled must be True, False or None")
    return enabled, {**DENSITY_OPTIONS,
                     **{key: value for key, value in density.items() if key != "enabled"}}


def layer_options(layers):
    """Return the optional layer requests by name, rejecting unknown names."""
    if layers is None:
        return {}
    if not isinstance(layers, Mapping):
        raise ValueError("layers must be a mapping")
    unknown = set(layers) - set(LAYER_NAMES)
    if unknown:
        raise ValueError(f"Unknown layer(s): {sorted(unknown)}; use {list(LAYER_NAMES)}")
    return dict(layers)


def _resolve_density(density, *, n_rows, facies, interactive, selected, bins, geometry, dens):
    """Choose the density layer and reject combinations that would hide records."""
    if density is None:
        density = facies is None and n_rows > dens["auto_threshold"]
    if density and facies is not None:
        raise ValueError("response_facies requires density=False so every ID keeps its color")
    if interactive and density and not selected:
        raise ValueError("interactive density requires selected_ids, or use density=False")
    if not isinstance(bins, int) or bins < 2:
        raise ValueError("density bins must be an integer >= 2")
    if geometry not in ("hex", "affine"):
        raise ValueError("density geometry must be 'hex' or 'affine'")
    return density


def _plot_impl(data, config: Config, *, selected_ids=(), density: bool | None = None,
               density_bins: int = 12, density_method: str = "linear",
               density_classes: int = 6, density_geometry: str = "hex",
               group_by: str | None = None, response_facies=None,
               panel_gap: float | None = None,
               interactive: bool = False,
               figsize: tuple[float, float] | None = None, style=None,
               ratio: bool = False, crossing=None):
    """Plot supplied responses; density mode retains IDs in the companion table."""
    style = resolve_style(style)
    marks, legend = style["markers"], style["legend"]
    source_rows = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    report = validate(source_rows, config)
    panel_marks = [marker_style(style, panel) for panel in PANELS]
    if response_facies is not None and group_by is not None:
        raise ValueError("response_facies and group_by cannot be combined")
    facies = (response_facies_classes(source_rows, config, response_facies, style)
              if response_facies is not None else None)
    categories: dict = {}
    category_colors: list[dict] = [{}, {}, {}]
    if group_by is not None:
        categories, category_colors = category_palette(
            [{**row, "record_id": str(row[config.id]).strip()} for row in source_rows]
            if all(group_by in row for row in source_rows) else source_rows,
            group_by, panel_marks, marks["category_limit"])
    selected = set(selected_ids)
    known = {row["record_id"] for row in report["rows"]}
    if selected - known:
        raise ValueError(f"Unknown selected IDs: {sorted(selected - known)}")
    original_rows = [row for row in report["rows"] if not row["input_above_upper"]]
    display = apply_ratio_display if ratio else apply_axis_autoscale
    rows, axis_scale = display(original_rows, config, style["axis_autoscale"])
    magnitude = magnitude_scale(original_rows, config, style)
    density = _resolve_density(density, n_rows=len(rows), facies=facies, interactive=interactive,
                               selected=selected, bins=density_bins, geometry=density_geometry,
                               dens=style["density"])
    if not selected and not density and len(rows) <= marks["auto_select_max"]:
        selected = {row["record_id"] for row in rows}

    def color_for(group):
        """Return the ID-to-color rule of one panel: facies, selection, group, default."""
        mark = panel_marks[group]
        chosen = {record_id: mark["selected_colors"][i % len(mark["selected_colors"])]
                  for i, record_id in enumerate(sorted(selected))}

        def color(record_id):
            """Return the fill color of one record."""
            if facies:
                return facies["color_by_id"][record_id]
            if record_id in chosen:
                return chosen[record_id]
            return category_colors[group].get(categories.get(record_id), mark["color"])
        return color

    fig, axes = create_layout(figsize=figsize, style=style)
    fig.gpm.axis_scale = axis_scale
    fig.gpm.magnitude_scale = magnitude
    fig.gpm.architecture = "trpm" if ratio else "dtpm"
    points, batches, mappables, boundaries, id_labels = {}, [], [], [], []
    magnitude_legends = {}
    for group, ax in enumerate(axes):
        panel, keys = PANELS[group], _COORDINATES[group]
        _draw_panel_frame(ax, group, config, axis_scale, style, ratio)
        if group == 2 and facies is not None:
            boundaries = draw_facies_regions(ax, config, facies, axis_scale["R"]["bounds"], style)
        visible = [row for row in rows if np.isfinite(row[keys[0]]) and np.isfinite(row[keys[1]])
                   and (group < 2 or not row["response_outside_display"])]
        size_by: tuple | None = None
        if group < 2:
            if not density and magnitude[panel]["active"]:
                size_key = f"group_{panel}_magnitude"
                size_by = (size_key, magnitude[panel]["upper"])
                # Small markers last, so a large one cannot hide them.
                visible.sort(key=lambda row: -row[size_key])
        elif crossing is not None:
            # The response panel has no group sum, so its area is free for the crossing.
            visible = sorted(({**row, "crossing": crossing["by_id"][row["record_id"]]}
                              for row in visible), key=lambda row: -row["crossing"])
            size_by = ("crossing", crossing["upper"], "crossing")
        if group < 2:
            magnitude_legends[panel] = add_magnitude_legend(
                ax, panel, config.groups[group], magnitude[panel],
                [row["record_id"] for row in rows if row[f"group_{panel}_empty"]],
                panel_marks[group], style, ratio=ratio, sizes=not density)
        if density and visible:
            mappables.append((group, _draw_density_cells(
                ax, group, np.array([[row[key] for key in keys] for row in visible]), style,
                bins=density_bins, geometry=density_geometry, ratio=ratio)))
            visible = [row for row in visible if row["record_id"] in selected]
        drawn, joined = draw_records(
            ax, visible, keys, panel_marks[group], selected=selected,
            color_of=color_for(group), scale=size_by, style=style,
            batch_threshold=marks["batch_threshold"],
            undefined_key=f"{panel}_v_undefined" if ratio and group < 2 else None)
        points.update(drawn)
        batches.extend(joined)
        id_labels.extend(_label_selected(
            ax, [row for row in visible if row["record_id"] in selected], keys,
            color_for(group), style))
    density_bar = (_share_density_scale(fig, mappables, style, method=density_method,
                                        classes=density_classes) if mappables else None)
    if categories and not density and legend["show"]:
        fig.legend(handles=category_legend_handles(panel_marks, category_colors, legend),
                   loc=legend["location"], bbox_to_anchor=legend["anchor"],
                   frameon=legend["frame"], fontsize=legend["font_size"],
                   title=group_by, title_fontsize=legend["title_size"])
    if facies:
        facies_legend(fig, facies, panel_marks[2], style)
    _write_figure_texts(fig, report, config, style, density=density, ratio=ratio)
    if panel_gap is None:
        panel_gap = style["canvas"]["panel_gap"]
    if panel_gap is not None:
        set_panel_gap(fig, axes, panel_gap)
    fig.gpm.style = style
    fig.gpm.facies = facies
    fig.gpm.artists = {"points": points, "batches": batches, "axes": axes,
                        "density": mappables, "density_colorbar": density_bar,
                        "legend": fig.legends,
                        "facies_boundaries": boundaries, "id_labels": id_labels,
                        "magnitude_legends": magnitude_legends,
                        "texts": fig.texts,
                        "outlines": [ax.lines[0] for ax in axes if ax.lines],
                        "grid_lines": [line for ax in axes for line in ax.lines[1:]],
                        "fills": [ax.patches[0] for ax in axes if ax.patches],
                        "panel_texts": [item for ax in axes for item in ax.texts]}
    if interactive:
        attach_cursor(fig, axes, source_rows, config, panel_marks)
    apply_fontfamily(fig, style)
    if ratio:
        fig.gpm.validation = report
        fig.gpm.coordinates = trpm_coordinates(report, config)
        for row in rows:
            fig.gpm.coordinates[row["record_id"]]["R_xy"] = [float(row["D_x"]), float(row["D_y"])]
    if facies is not None:
        attach_facies_view(fig)
    return fig, axes


@close_on_error
def plot(data: Records, config: Config | MatrixConfig, *, architecture: str = "dtpm",
         selected_ids: RecordIds = (), density: bool | Mapping[str, Any] | None = None,
         group_by: str | None = None, response_facies: Mapping[str, Any] | None = None,
         target: Target | None = None,
         layers: Mapping[str, Any] | None = None, mode: str = "P",
         hybrid: Mapping[str, Any] | None = None, matrix_ids: RecordIds | None = None,
         panel_gap: float | None = None, interactive: bool = False,
         figsize: tuple[float, float] | None = None,
         style: StyleSource = None) -> tuple[Figure, tuple[Axes, ...]]:
    """Draw DTPM by default, or opt into TRPM/CMFM with supplied responses.

    Parameters
    ----------
    data : table or iterable of mappings
        One record per row. CMFM records hold their matrix in ``config.matrix_field``.
    config : Config or MatrixConfig
        ``Config`` for DTPM and TRPM; ``MatrixConfig`` for CMFM.
    selected_ids : iterable
        Record IDs to highlight.
    density : bool, None or mapping
        Density layer; None turns it on above ``style.density.auto_threshold``
        drawable records. A mapping turns it on and sets ``bins`` (cells per side,
        12), ``method`` (frequency scale, ``linear``), ``classes`` (color classes,
        6) and ``geometry`` (``hex`` or ``affine`` cells); ``"enabled": None`` keeps
        the automatic choice. Not available in CMFM.
    group_by : str
        Categorical column that colors the points; excludes ``response_facies``.
    response_facies : mapping
        Thresholds and labels for one or two supplied responses.
    panel_gap : float
        Gap between the lower panels divided by the panel side, 0 to 1. Not in CMFM.
    interactive : bool
        DTPM and TRPM show a record on click (needs mplcursors). In CMFM a click
        replaces the first matrix and needs no extra package.
    figsize : tuple
        Width and height in inches.
    style : mapping or JSON path
        Partial overrides of ``DEFAULT_STYLE``; see PARAMETERS.md for the keys
        specific to TRPM and CMFM.
    architecture : str
        ``dtpm``, ``trpm`` or ``cmfm``.
    mode : str
        ``P`` supplied responses, ``G`` descriptors, ``H`` descriptors colored by
        a supplied probability.
    hybrid : mapping
        Required by mode H: probability_column, support_column, calibration_source.
    matrix_ids : iterable
        CMFM only: records whose matrices are compared.
    target : sequence
        Two closed response intervals, ``[[low, high], [low, high]]``, drawn in the
        diamond; the matching records are outlined in every panel with points.
    layers : mapping
        Optional layers, by name (DTPM, TRPM and CMFM unless stated):

        crossing : str or True
            Show by marker area, in the diamond, how much of each joint matrix its
            totals hide (0 to 1; see ``crossing_index``). DTPM and TRPM take the name of
            the column that holds it; CMFM computes it from its cells with True.
        third_ratio : mapping
            TRPM only: ``panel`` (A or B), ``numerator`` and ``of`` name two columns, and
            the optional ``label`` the color scale. Colors that rhombus by their quotient.
        color_value : mapping
            DTPM and TRPM: ``column`` names one measured quantity that colors the markers of
            every panel; optional ``label`` and ``range``, the limits of the color scale.
        outcome : mapping
            With ``response_facies``: ``column`` and the value or values that count as
            ``positive``; optional ``label``, and ``unit``, a column with the independent
            unit of each record, such as its publication. Writes positive / reported in
            each facies region. Blank values are not counted.
        paths : sequence or mapping
            Lists of record IDs joined by arrows in that order, or a mapping with the
            columns ``group`` and ``order`` and an optional ``label``.

    Returns
    -------
    fig, axes
        Axes are (A, B, response) for DTPM and TRPM, and (matrices..., response)
        for CMFM.
    """
    if architecture not in ("dtpm", "trpm", "cmfm"):
        raise ValueError("architecture must be dtpm, trpm or cmfm")
    data = normalized_records(data, config)
    selected_ids = normalized_ids(selected_ids)
    if matrix_ids is not None:
        matrix_ids = normalized_ids(matrix_ids)
    from .modes import decorate_mode, prepare_mode
    by_id = prepare_mode(data, config, mode, hybrid)
    enabled, cells = density_options(density)
    requests = layer_options(layers)
    if mode == "H":
        if enabled is True:
            raise ValueError("H mode requires individual record markers; density must be off")
        enabled = False if architecture != "cmfm" else enabled
    resolved = resolve_style(style)
    layers = prepare_layers(data, config, resolved, architecture=architecture,
                            **requests, density=enabled,
                            has_facies=response_facies is not None,
                            grouped=group_by is not None)
    if layers and architecture != "cmfm":
        enabled = False  # These layers need the individual markers.
    if architecture == "cmfm":
        if enabled or panel_gap is not None:
            raise ValueError("CMFM has no density layer or panel_gap; "
                             "use style.architectures to place its matrices")
        from .matrix_view import plot_cmfm
        fig, axes = plot_cmfm(data, config, matrix_ids=matrix_ids, selected_ids=selected_ids,
                              response_facies=response_facies, group_by=group_by,
                              interactive=interactive, figsize=figsize, style=style,
                              crossing=layers.get("crossing"))
        decorate_mode(fig, mode, hybrid, by_id)
        if layers or resolved["markers"]["selected_legend"]:
            draw_layers(fig, axes, layers, config, fig.gpm.style)
            apply_fontfamily(fig, fig.gpm.style)
        if target is not None:
            draw_target(fig, axes, data, config, target, fig.gpm.style)
        finish_legends(fig, fig.gpm.style)
        return fig, axes
    if matrix_ids is not None:
        raise ValueError("matrix_ids requires architecture='cmfm'")
    if not isinstance(config, Config):
        raise TypeError("DTPM and TRPM need a Config; MatrixConfig is for CMFM")
    with mpl.rc_context(resolved["canvas"]["rc"]):
        fig, axes = _plot_impl(data, config, selected_ids=selected_ids, density=enabled,
                          density_bins=cells["bins"], density_method=cells["method"],
                          density_classes=cells["classes"],
                          density_geometry=cells["geometry"], group_by=group_by,
                          response_facies=response_facies,
                          panel_gap=panel_gap,
                          interactive=interactive, figsize=figsize, style=resolved,
                          ratio=architecture == "trpm",
                          crossing=layers.get("crossing"))
        decorate_mode(fig, mode, hybrid, by_id)
        if layers or resolved["markers"]["selected_legend"]:
            draw_layers(fig, axes, layers, config, resolved)
            apply_fontfamily(fig, resolved)
        if target is not None:
            draw_target(fig, axes, data, config, target, resolved)
            apply_fontfamily(fig, resolved)
        finish_legends(fig, resolved)
        return fig, axes


scatter = plot
