"""Three ordinary Matplotlib axes with shared record IDs."""

import matplotlib as mpl
from matplotlib.axes import Axes
from collections.abc import Mapping
import itertools
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

from .diagram_style import (DIAMOND, TRI, create_layout, set_panel_gap,
                            triangle_display_transform,
                            draw_response_frame, draw_ternary_frame)
from .density import classify_occupancy, piper_cell_collection
from .axis_scale import apply_axis_autoscale
from .geometry import response_to_diamond
from .schema import Config
from .style import apply_fontfamily, marker_style, resolve_style
from .validation import normalized_ids, normalized_records, validate
from .export import close_on_error
from .facies_view import attach_facies_view
from .architectures import trpm_coordinates
from .ratio_view import apply_ratio_display, draw_ratio_frame, mark_undefined
from .magnitude import add_magnitude_legend, area_factor, magnitude_scale
from .categories import category_palette, category_legend_handles


def response_facies_classes(rows, config, specification, style):
    """Classify supplied response values; ties belong to the lower interval."""
    if not isinstance(specification, Mapping):
        raise ValueError("response_facies must be a mapping")
    if "axes" in specification:
        if set(specification) != {"axes"} or not isinstance(specification["axes"], (list, tuple)):
            raise ValueError("response_facies.axes must contain one or two response rules")
        rules = specification["axes"]
    else:
        rules = [specification]
    if not 1 <= len(rules) <= 2:
        raise ValueError("response_facies.axes must contain one or two response rules")
    resolved = []
    for rule in rules:
        required = {"response", "kind", "thresholds", "labels"}
        optional = {"class_count", "source", "uncertainty", "value_origin"}
        if not isinstance(rule, Mapping) or not required <= set(rule) or set(rule) - required - optional:
            raise ValueError("response_facies requires response, kind, thresholds and labels")
        response = next((item for item in config.responses
                         if item.column == rule["response"]), None)
        if response is None:
            raise ValueError("response_facies.response must name a configured response")
        if rule["kind"] != response.kind:
            raise ValueError("response_facies.kind must match the configured response kind")
        try:
            thresholds = np.asarray(rule["thresholds"], dtype=float)
        except (TypeError, ValueError) as exc:
            raise ValueError("response_facies.thresholds must be numeric") from exc
        labels = rule["labels"]
        if (thresholds.ndim != 1 or not np.isfinite(thresholds).all() or
                np.any(np.diff(thresholds) <= 0)):
            raise ValueError("response_facies.thresholds must be finite and strictly increasing")
        if (not isinstance(labels, (list, tuple)) or
                len(labels) != len(thresholds) + 1 or
                any(not isinstance(label, str) or not label for label in labels) or
                len(set(labels)) != len(labels)):
            raise ValueError("response_facies.labels must be unique and match the intervals")
        if "class_count" in rule and (type(rule["class_count"]) is not int or
                                      rule["class_count"] != len(labels)):
            raise ValueError("response_facies.class_count must equal thresholds + 1")
        for field in ("source", "value_origin"):
            if field in rule and (not isinstance(rule[field], str) or not rule[field]):
                raise ValueError(f"response_facies.{field} must be a nonempty string")
        resolved.append((response, thresholds, labels, rule))
    if len({item[0].column for item in resolved}) != len(resolved):
        raise ValueError("response_facies.axes must use distinct responses")
    combinations = list(itertools.product(*(item[2] for item in resolved)))
    labels = [" | ".join(parts) for parts in combinations]
    colors = style["facies"]["colors"]
    if len(colors) < len(labels):
        raise ValueError("facies.colors must cover every response facies")
    classes = [np.searchsorted(thresholds,
                               np.asarray([float(row[response.column]) for row in rows]),
                               side="left") for response, thresholds, _, _ in resolved]
    by_id = {str(row[config.id]): " | ".join(resolved[j][2][int(axis[i])]
                                             for j, axis in enumerate(classes))
             for i, row in enumerate(rows)}
    color_by_id = {record_id: colors[labels.index(label)]
                   for record_id, label in by_id.items()}
    counts = {label: list(by_id.values()).count(label) for label in labels}
    intervals = []
    for response, thresholds, axis_labels, _ in resolved:
        edges = [None, *thresholds.tolist(), None]
        intervals.append([{"label": label, "lower": edges[index],
                           "upper": edges[index+1],
                           "lower_inclusive": False,
                           "upper_inclusive": index < len(thresholds)}
                          for index, label in enumerate(axis_labels)])
    regions = []
    for parts, label in zip(itertools.product(*intervals), labels):
        member_rows = [row for row in rows if by_id[str(row[config.id])] == label]
        regions.append({"label": label, "count": len(member_rows),
                        "intervals": {resolved[index][0].column: part
                                      for index, part in enumerate(parts)},
                        "representative_mean": {
                            response.column: (float(np.mean([
                                float(row[response.column]) for row in member_rows]))
                                              if member_rows else None)
                            for response, _, _, _ in resolved}})
    return {"axes": [{"response": response.column, "kind": response.kind,
                      "unit": response.unit, "thresholds": thresholds.tolist(),
                      "class_count": len(axis_labels), "labels": list(axis_labels),
                      "source": rule.get("source"),
                      "uncertainty": rule.get("uncertainty"),
                      "value_origin": rule.get("value_origin")}
                     for response, thresholds, axis_labels, rule in resolved],
            "labels": labels, "colors": list(colors[:len(labels)]),
            "by_id": by_id, "color_by_id": color_by_id,
            "counts": counts, "facies_count": len(labels),
            "regions": regions,
            "occupied_facies_count": sum(count > 0 for count in counts.values()),
            "empty_facies": [label for label, count in counts.items() if count == 0],
            "tie_policy": "lower_interval"}


def draw_facies_regions(ax, config, facies, bounds, style):
    """Fill and divide the response diamond by the declared facies rules."""
    boundaries = []
    bounds = np.asarray(bounds, dtype=float)
    fill_style = style["facies"]
    if fill_style["fill_visible"]:
        fill_colors = fill_style["fill_colors"] or facies["colors"]
        if len(fill_colors) < facies["facies_count"]:
            raise ValueError("facies.fill_colors must cover every response facies")
        for rule in facies["axes"]:
            axis_index = next(index for index, spec in enumerate(config.responses)
                              if spec.column == rule["response"])
            if any(not bounds[axis_index, 0] < cut < bounds[axis_index, 1]
                   for cut in rule["thresholds"]):
                raise ValueError("facies fill thresholds must lie inside displayed response bounds")
        cuts = [bounds[index, 0:1].tolist() +
                next((rule["thresholds"] for rule in facies["axes"]
                      if rule["response"] == spec.column), []) +
                bounds[index, 1:2].tolist()
                for index, spec in enumerate(config.responses)]
        for first, second in itertools.product(
                range(len(cuts[0])-1), range(len(cuts[1])-1)):
            class_by_response = {config.responses[0].column: first,
                                 config.responses[1].column: second}
            index = 0
            for rule in facies["axes"]:
                index = index * rule["class_count"] + class_by_response[rule["response"]]
            low_1, high_1 = cuts[0][first:first+2]
            low_2, high_2 = cuts[1][second:second+2]
            if high_1 <= low_1 or high_2 <= low_2:
                continue
            xy = response_to_diamond(np.asarray([
                [low_1, low_2], [high_1, low_2],
                [high_1, high_2], [low_1, high_2]]), bounds)
            ax.add_patch(Polygon(xy, closed=True,
                                 facecolor=fill_colors[index], edgecolor="none",
                                 alpha=fill_style["fill_alpha"],
                                 zorder=fill_style["fill_zorder"]))
    for rule in facies["axes"]:
        response_index = next(i for i, spec in enumerate(config.responses)
                              if spec.column == rule["response"])
        boundary_style = style["facies"]["boundary_styles"][f"R{response_index+1}"]
        if not boundary_style["visible"]:
            continue
        other_index = 1 - response_index
        for threshold in rule["thresholds"]:
            if not bounds[response_index, 0] < threshold < bounds[response_index, 1]:
                continue
            endpoints = np.empty((2, 2), dtype=float)
            endpoints[:, response_index] = threshold
            endpoints[:, other_index] = bounds[other_index]
            xy = response_to_diamond(endpoints, bounds)
            line, = ax.plot(xy[:, 0], xy[:, 1],
                            color=boundary_style["color"],
                            linewidth=boundary_style["linewidth"],
                            linestyle=boundary_style["linestyle"],
                            alpha=boundary_style["alpha"],
                            zorder=boundary_style["zorder"],
                            solid_capstyle=boundary_style["capstyle"],
                            dash_capstyle=boundary_style["capstyle"])
            boundaries.append(line)
    return boundaries


def facies_legend(fig, facies, response_mark, style):
    """Add the common facies legend with observed counts."""
    legend = style["legend"]
    if legend["show"] and style["facies"]["legend_show"]:
        handles = [Line2D([], [], marker=response_mark["marker"], linestyle="None",
                          markersize=legend["marker_size"], markerfacecolor=color,
                          markeredgecolor=response_mark["edgecolor"],
                          markeredgewidth=response_mark["linewidth"],
                          label=f"{label} (n={facies['counts'][label]})")
                   for label, color in zip(facies["labels"], facies["colors"])]
        fig.legend(handles=handles, loc=legend["location"],
                   bbox_to_anchor=legend["anchor"], frameon=legend["frame"],
                   fontsize=legend["font_size"],
                   title=style["facies"]["legend_title"],
                   title_fontsize=legend["title_size"])


def _plot_impl(data, config: Config, *, selected_ids=(), density: bool | None = None,
         density_bins: int = 12, density_method: str = "linear",
         density_classes: int = 6, density_geometry: str = "hex",
         group_by: str | None = None, response_facies=None,
         panel_gap: float | None = None,
         ternary_backend: str = "matplotlib", interactive: bool = False,
         figsize: tuple[float, float] | None = None, style=None,
         ratio: bool = False):
    """Plot supplied responses; density mode retains IDs in the companion table."""
    style = resolve_style(style)
    frame, txt, marks = style["frame"], style["text"], style["markers"]
    dens, legend = style["density"], style["legend"]
    source_rows = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    report = validate(source_rows, config)
    panel_marks = [marker_style(style, panel) for panel in ("A", "B", "R")]
    if response_facies is not None and group_by is not None:
        raise ValueError("response_facies and group_by cannot be combined")
    facies = (response_facies_classes(source_rows, config, response_facies, style)
              if response_facies is not None else None)
    categories = {}
    category_colors = [{}, {}, {}]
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
    if ratio and ternary_backend != "matplotlib":
        raise ValueError("TRPM has no ternary panels; ternary_backend must be 'matplotlib'")
    display = apply_ratio_display if ratio else apply_axis_autoscale
    extra = {} if ratio else {"method": style["ternary_scale"]["autoscale_method"]}
    rows, axis_scale = display(original_rows, config, style["axis_autoscale"], **extra)
    magnitude = magnitude_scale(original_rows, config, style)
    if density is None:
        density = facies is None and len(rows) > dens["auto_threshold"]
    if density and facies is not None:
        raise ValueError("response_facies requires density=False so every ID keeps its color")
    if interactive and density and not selected:
        raise ValueError("interactive density requires selected_ids, or use density=False")
    if not isinstance(density_bins, int) or density_bins < 2:
        raise ValueError("density_bins must be an integer >= 2")
    if density_geometry not in ("hex", "piper"):
        raise ValueError("density_geometry must be 'hex' or 'piper'")
    if not selected and not density and len(rows) <= marks["auto_select_max"]:
        selected = {row["record_id"] for row in rows}
    fig, axes = create_layout(ternary_backend=ternary_backend, figsize=figsize, style=style)
    fig.dtpm_axis_scale = axis_scale
    fig.dtpm_magnitude_scale = magnitude
    magnitude_legends = {}
    fig.dtpm_architecture = "trpm" if ratio else "dtpm"
    selected_colors = []
    for panel_mark in panel_marks:
        colors = panel_mark["selected_colors"]
        selected_colors.append({record_id: colors[i % len(colors)]
                                for i, record_id in enumerate(sorted(selected))})
    density_mappables = []
    point_artists = {}
    facies_boundary_artists = []
    for group, ax in enumerate(axes):
        panel_mark = panel_marks[group]
        panel_selected_colors = selected_colors[group]
        outline = TRI if group < 2 and not ratio else DIAMOND
        if group < 2 and ratio:
            draw_ratio_frame(ax, config.groups[group],
                             f"{group + 1:02d}  |  {config.group_labels[group].upper()}",
                             axis_scale["AB"[group]]["bounds"],
                             fill=frame["fills"][group], style=style, fill_index=group)
        elif group < 2:
            panel = "A" if group == 0 else "B"
            focused = any(axis_scale[panel]["enabled"])
            panel_style = style
            stretched = focused and axis_scale[panel]["method"] == "affine_closure"
            if focused:
                panel_style = dict(style)
                panel_style["text"] = dict(txt)
                panel_style["text"]["panel_subtitle"] = (
                    "Stretched display positions · original values and units in ID table"
                    if stretched else "Autoscaled window · tick labels keep their actual values")
            draw_ternary_frame(ax, config.groups[group],
                               f"{group + 1:02d}  |  {config.group_labels[group].upper()}" +
                               (" [AUTOSCALE]" if focused else ""),
                               fill=frame["fills"][group], style=panel_style,
                               fill_index=group, fitted=axis_scale[panel])
        else:
            draw_response_frame(ax, config.responses, np.asarray(axis_scale["R"]["bounds"]),
                                fill=frame["fills"][group], style=style,
                                fill_index=group)
            if facies is not None:
                facies_boundary_artists.extend(
                    draw_facies_regions(ax, config, facies, axis_scale["R"]["bounds"], style))
        xkey, ykey = (("A_x", "A_y"), ("B_x", "B_y"), ("D_x", "D_y"))[group]
        visible = [row for row in rows if np.isfinite(row[xkey]) and np.isfinite(row[ykey])
                   and (group < 2 or not row["response_outside_display"])]
        sized = group < 2 and not density and magnitude["AB"[group]]["active"]
        if sized:  # Small markers last, so a large one cannot hide them.
            visible.sort(key=lambda row: -row[f"group_{'AB'[group]}_magnitude"])
        if group < 2:
            panel = "AB"[group]
            magnitude_legends[panel] = add_magnitude_legend(
                ax, panel, config.groups[group], magnitude[panel],
                [row["record_id"] for row in rows if row[f"group_{panel}_empty"]],
                panel_mark, style, ratio=ratio, sizes=not density)
        if density and visible:
            xy = np.array([[row[xkey], row[ykey]] for row in visible])
            if density_geometry == "piper":
                cells = piper_cell_collection(xy, panel=2 if ratio else group, bins=density_bins,
                                              cmap=dens["cmap"], edgecolor=dens["edgecolor"],
                                              linewidth=dens["piper_linewidth"])
                ax.add_collection(cells)
            else:
                extent = (*frame["triangle_xlim"], *frame["triangle_ylim"]) if group < 2 and not ratio else (*frame["diamond_xlim"], *frame["diamond_ylim"])
                cells = Axes.hexbin(ax, xy[:, 0], xy[:, 1], gridsize=density_bins,
                                    extent=extent, mincnt=1, cmap=dens["cmap"],
                                    linewidths=dens["hex_linewidth"], zorder=3)
                cells.set_clip_path(Polygon(outline, closed=True, transform=ax.transData))
            density_mappables.append((group, cells))
        for row in visible if not density else [row for row in visible if row["record_id"] in selected]:
            chosen = row["record_id"] in selected
            xy_transform = {"transform": triangle_display_transform(ax)} if ax.name == "ternary" else {}
            factor = (area_factor(row[f"group_{'AB'[group]}_magnitude"],
                                  magnitude["AB"[group]]["upper"], style) if sized else 1)
            artist = ax.scatter(row[xkey], row[ykey],
                       s=factor * (panel_mark["selected_size"] if chosen else panel_mark["size"]),
                       marker=panel_mark["marker"],
                       c=[(facies["color_by_id"][row["record_id"]] if facies else
                           panel_selected_colors.get(row["record_id"],
                           category_colors[group].get(categories.get(row["record_id"]), panel_mark["color"])))],
                       alpha=panel_mark["selected_alpha"] if chosen else panel_mark["alpha"],
                       edgecolors=panel_mark["selected_edgecolor"] if chosen else panel_mark["edgecolor"],
                       linewidths=panel_mark["selected_linewidth"] if chosen else panel_mark["linewidth"],
                       zorder=5 if chosen else 4,
                       clip_on=panel_mark["clip_on"], **xy_transform)
            if ratio and group < 2 and row["AB"[group] + "_v_undefined"]:
                mark_undefined(artist, artist.get_facecolor(), style)
            point_artists[artist] = row["record_id"]
            if chosen:
                ax.annotate(row["record_id"], (row[xkey], row[ykey]),
                            xycoords=triangle_display_transform(ax) if ax.name == "ternary" else "data",
                            xytext=txt["selected_id_offset"],
                            textcoords="offset points", fontsize=txt["selected_id_size"],
                            color=(facies["color_by_id"][row["record_id"]] if facies else
                                   panel_selected_colors[row["record_id"]]), fontweight="bold")
    if density_mappables:
        scale = classify_occupancy((hb.get_array() for _, hb in density_mappables),
                                   method=density_method, classes=density_classes)
        fig.dtpm_density_scale = scale
        for _, hb in density_mappables:
            hb.set_norm(scale.norm)
        cb = fig.colorbar(density_mappables[0][1],
                          cax=fig.add_axes(dens["colorbar_position"]),
                          orientation=dens["colorbar_orientation"])
        low, high = int(np.ceil(scale.breaks[0])), int(np.floor(scale.breaks[-1]))
        ticks = (np.arange(low, high + 1) if high - low <= dens["colorbar_all_ticks_max_span"] else
                 np.unique(np.rint(np.linspace(low, high, dens["colorbar_sparse_tick_count"])).astype(int)))
        cb.set_ticks(ticks)
        cb.ax.tick_params(labelsize=dens["colorbar_tick_size"], length=dens["colorbar_tick_length"])
        cb.set_label(dens["colorbar_label"], fontsize=dens["colorbar_label_size"])
    if categories and not density and legend["show"]:
        handles = category_legend_handles(panel_marks, category_colors, legend)
        fig.legend(handles=handles, loc=legend["location"], bbox_to_anchor=legend["anchor"],
                   frameon=legend["frame"], fontsize=legend["font_size"],
                   title=group_by, title_fontsize=legend["title_size"])
    if facies:
        facies_legend(fig, facies, panel_marks[2], style)
    if ratio:
        fig.suptitle(style["architectures"]["trpm_title"], x=txt["title_position"][0],
                     y=txt["title_position"][1], fontsize=txt["title_size"],
                     fontweight="bold", color=frame["ink"], va="baseline")
    elif txt["title"]:
        fig.text(*txt["title_position"], txt["title"], ha="center",
                 fontsize=txt["title_size"], fontweight="bold", color=frame["ink"])
    fig.text(*txt["subtitle_position"],
             f"{report['n_records']} records  ·  {report['n_above_upper']} input-bound exclusions  ·  "
             f"{report['n_response_outside_display']} response-display omissions  ·  "
             f"{report['n_exact_collisions_A']}/{report['n_exact_collisions_B']}/"
             f"{report['n_exact_collisions_D']} exact A/B/C coincidences",
             ha="center", fontsize=txt["subtitle_size"], color=frame["muted"])
    footer = style["architectures"]["trpm_footer"] if ratio else txt["footer"]
    if not density and footer:
        fig.text(*txt["footer_position"], footer,
                 ha="center", fontsize=txt["footer_size"], color=frame["muted"])
    if panel_gap is None:
        panel_gap = style["canvas"]["panel_gap"]
    if panel_gap is not None:
        set_panel_gap(fig, axes, panel_gap)
    if interactive:
        try:
            import mplcursors
        except ImportError as exc:
            raise ValueError("interactive=True requires mplcursors; install mpldtpm[interactive]") from exc
        by_id = {str(row[config.id]): row for row in source_rows}
        by_artist = {}
        for artist, record_id in point_artists.items():
            by_artist.setdefault(record_id, []).append(artist)
        original_styles = {artist: (artist.get_edgecolors().copy(), artist.get_linewidths().copy())
                           for artist in point_artists}
        cursor = mplcursors.cursor(list(point_artists), hover=False)
        current = [None]

        def on_select(selection):
            """Highlight one selected ID in every panel and show original values."""
            record_id = point_artists[selection.artist]
            if current[0] is not None:
                for old in by_artist[current[0]]:
                    edge, width = original_styles[old]
                    old.set_edgecolors(edge)
                    old.set_linewidths(width)
            for marker in by_artist[record_id]:
                group = next(i for i, ax in enumerate(axes) if marker.axes is ax)
                marker.set_edgecolors(panel_marks[group]["hover_edgecolor"])
                marker.set_linewidths(panel_marks[group]["hover_linewidth"])
            current[0] = record_id
            original = by_id[record_id]
            labels = [f"{record_id}"]
            for spec in config.input_specs:
                labels.append(f"{spec.name}: {original[spec.name]} {spec.unit}")
            for spec in config.responses:
                labels.append(f"{spec.label or spec.column}: {original[spec.column]} {spec.unit} ({spec.kind})")
            selection.annotation.set_text("\n".join(labels))
            fig.canvas.draw_idle()

        cursor.connect("add", on_select)
        fig.dtpm_cursor = cursor
        fig.dtpm_select_record = on_select
    fig.dtpm_style = style
    fig.dtpm_facies = facies
    apply_fontfamily(fig, style)
    fig.dtpm_artists = {"points": point_artists, "axes": axes,
                        "density": density_mappables, "legend": fig.legends,
                        "facies_boundaries": facies_boundary_artists,
                        "magnitude_legends": magnitude_legends,
                        "texts": fig.texts,
                        "outlines": [ax.lines[0] for ax in axes if ax.lines],
                        "grid_lines": [line for ax in axes for line in ax.lines[1:]],
                        "fills": [ax.patches[0] for ax in axes if ax.patches],
                        "panel_texts": [item for ax in axes for item in ax.texts]}
    if ratio:
        fig.dtpm_validation = report
        fig.dtpm_coordinates = trpm_coordinates(report, config)
        for record_id, row in ((row["record_id"], row) for row in rows):
            fig.dtpm_coordinates[record_id]["R_xy"] = [float(row["D_x"]), float(row["D_y"])]
    if facies is not None:
        attach_facies_view(fig)
    return fig, axes


@close_on_error
def plot(data, config: Config, *, selected_ids=(), density: bool | None = None,
         density_bins: int = 12, density_method: str = "linear",
         density_classes: int = 6, density_geometry: str = "hex",
         group_by: str | None = None, response_facies=None,
         panel_gap: float | None = None,
         ternary_backend: str = "matplotlib", interactive: bool = False,
         figsize: tuple[float, float] | None = None, style=None,
         architecture: str = "dtpm", mode: str = "P", hybrid=None, matrix_ids=None):
    """Draw DTPM by default, or opt into TRPM/CMFM with supplied responses.

    Parameters
    ----------
    data : table or iterable of mappings
        One record per row. CMFM records hold their matrix in ``config.matrix_field``.
    config : Config or MatrixConfig
        ``Config`` for DTPM and TRPM; ``MatrixConfig`` for CMFM.
    selected_ids : iterable
        Record IDs to highlight.
    density : bool or None
        Density layer; None turns it on above ``style.density.auto_threshold``
        drawable records. Not available in CMFM.
    density_bins, density_method, density_classes, density_geometry
        Cells per side, frequency scale, number of color classes, and ``hex`` or
        ``piper`` (local affine) cells.
    group_by : str
        Categorical column that colors the points; excludes ``response_facies``.
    response_facies : mapping
        Thresholds and labels for one or two supplied responses.
    panel_gap : float
        Gap between the lower panels divided by the panel side, 0 to 1. Not in CMFM.
    ternary_backend : str
        ``matplotlib`` or ``mpltern``; the latter only for DTPM.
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
    if mode == "H":
        if density is True:
            raise ValueError("H mode requires individual record markers; density must be off")
        density = False if architecture != "cmfm" else density
    if architecture == "cmfm":
        if density or panel_gap is not None or ternary_backend != "matplotlib":
            raise ValueError("CMFM has no density layer, panel_gap or ternary backend; "
                             "use style.architectures to place its matrices")
        from .matrix_view import plot_cmfm
        fig, axes = plot_cmfm(data, config, matrix_ids=matrix_ids, selected_ids=selected_ids,
                              response_facies=response_facies, group_by=group_by,
                              interactive=interactive, figsize=figsize, style=style)
        decorate_mode(fig, mode, hybrid, by_id)
        return fig, axes
    if matrix_ids is not None:
        raise ValueError("matrix_ids requires architecture='cmfm'")
    resolved = resolve_style(style)
    with mpl.rc_context(resolved["canvas"]["rc"]):
        fig, axes = _plot_impl(data, config, selected_ids=selected_ids, density=density,
                          density_bins=density_bins, density_method=density_method,
                          density_classes=density_classes,
                          density_geometry=density_geometry, group_by=group_by,
                          response_facies=response_facies,
                          panel_gap=panel_gap, ternary_backend=ternary_backend,
                          interactive=interactive, figsize=figsize, style=resolved,
                          ratio=architecture == "trpm")
        decorate_mode(fig, mode, hybrid, by_id)
        return fig, axes


scatter = plot
