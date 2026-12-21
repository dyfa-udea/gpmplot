"""Optional information layers drawn over a finished DTPM, TRPM or CMFM figure.

crossing     marker area in the response diamond: what the totals hide
third_ratio  marker color in one TRPM rhombus: a further conditional ratio
color_value  marker color in every DTPM or TRPM panel: one measured quantity
outcome      count of a recorded result inside each facies region
paths        arrows between records in a declared order

``prepare_layers`` checks every request before anything is drawn. ``draw_layers``
adds the artists and stores the numbers in ``fig.gpm.layers``. Positions of
records never change.
"""

from collections.abc import Mapping

import matplotlib as mpl
import numpy as np
from matplotlib.lines import Line2D

from .crossing import crossing_index
from .geometry import response_to_diamond
from .legends import bar_axes, bar_orientation
from .magnitude import area_factor
from .points import record_positions
from .style import marker_style

_Z95 = 1.959963984540054  # Normal quantile of the two-sided 95 % interval.


def _blank(value):
    """Recognize an unreported table value."""
    return value is None or (isinstance(value, float) and np.isnan(value)) or not str(value).strip()


def _number(row, column, name):
    """Read one finite number of a record and name the layer if it is missing."""
    try:
        value = float(row[column])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{name} needs a number in column {column!r} of every record") from exc
    if not np.isfinite(value):
        raise ValueError(f"{name} needs finite values in column {column!r}")
    return value


def _check_keys(spec, required, optional, name):
    """Require a mapping with the declared keys and no others."""
    if not isinstance(spec, Mapping) or not required <= set(spec) or \
            set(spec) - required - optional:
        raise ValueError(f"{name} requires {sorted(required)}; optional: {sorted(optional)}")


def _prepare_crossing(rows, config, crossing, architecture, style):
    """Return the index by ID, from a column or from the cells of CMFM."""
    if architecture == "cmfm":
        if crossing is not True:
            raise ValueError("CMFM computes crossing from its cells; use crossing=True")
        by_id = {row[config.id]: float(crossing_index(row[config.matrix_field])) for row in rows}
    else:
        if not isinstance(crossing, str):
            raise ValueError("crossing must name a column with the index of each record, "
                             "such as the one written by margin_records")
        by_id = {row[config.id]: _number(row, crossing, "crossing") for row in rows}
        if any(not 0 <= value <= 1 for value in by_id.values()):
            raise ValueError("crossing values must lie between 0 and 1")
    upper = style["crossing"]["upper"]
    return {"by_id": by_id, "upper": upper or max(by_id.values()) or 1.0}


def _prepare_ratio(rows, config, spec, architecture):
    """Return numerator / of by ID; None where the denominator is zero."""
    if architecture != "trpm":
        raise ValueError("third_ratio requires architecture='trpm'")
    _check_keys(spec, {"panel", "numerator", "of"}, {"label"}, "third_ratio")
    if spec["panel"] not in ("A", "B"):
        raise ValueError("third_ratio.panel must be A or B")
    by_id = {}
    for row in rows:
        part = _number(row, spec["numerator"], "third_ratio")
        whole = _number(row, spec["of"], "third_ratio")
        if part < 0 or part > whole + 1e-9 * max(1, abs(whole)):
            raise ValueError("third_ratio requires 0 <= numerator <= of in every record: "
                             f"{row[config.id]}")
        by_id[row[config.id]] = min(part / whole, 1.0) if whole > 0 else None
    return {"panel": spec["panel"], "numerator": spec["numerator"], "of": spec["of"],
            "label": spec.get("label") or f"{spec['numerator']} / {spec['of']} (%)",
            "by_id": by_id}


def _prepare_color(rows, config, spec, architecture, has_facies, grouped):
    """Return one measured quantity by ID and the limits of its color scale."""
    if architecture == "cmfm":
        raise ValueError("color_value requires architecture='dtpm' or 'trpm'")
    if has_facies or grouped:
        raise ValueError("color_value cannot be combined with response_facies or group_by, "
                         "which also use marker color")
    _check_keys(spec, {"column"}, {"label", "range"}, "color_value")
    if any(spec["column"] not in row for row in rows):
        raise ValueError(f"color_value column is missing: {spec['column']}")
    by_id = {row[config.id]: None if _blank(row[spec["column"]]) else
             _number(row, spec["column"], "color_value") for row in rows}
    known = [value for value in by_id.values() if value is not None]
    if not known:
        raise ValueError("color_value needs at least one reported value")
    low, high = spec.get("range") or (min(known), max(known))
    if not (np.isfinite([low, high]).all() and low < high):
        raise ValueError("color_value.range must be two increasing finite values")
    if min(known) < low or max(known) > high:
        raise ValueError("color_value.range must contain every reported value")
    return {"column": spec["column"], "label": spec.get("label") or spec["column"],
            "range": [float(low), float(high)], "by_id": by_id}


def wilson_interval(successes: int, n: int) -> list[float] | None:
    """Return the 95 % Wilson interval of ``successes`` out of ``n``, or None when n is 0.

    It treats records as independent. Records of one publication are not, so for
    them the interval is too narrow.
    """
    if n == 0:
        return None
    p, z = successes / n, _Z95
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(max(0, center - half)), float(min(1, center + half))]


def _prepare_outcome(rows, config, spec, has_facies):
    """Return the recorded result by ID; None where it was not reported."""
    if not has_facies:
        raise ValueError("outcome is counted by facies and requires response_facies")
    _check_keys(spec, {"column", "positive"}, {"label", "unit"}, "outcome")
    positive = spec["positive"] if isinstance(spec["positive"], (list, tuple)) else [spec["positive"]]
    accepted = {str(value).strip() for value in positive}
    if any(spec["column"] not in row for row in rows):
        raise ValueError(f"outcome column is missing: {spec['column']}")
    if "unit" in spec and any(_blank(row.get(spec["unit"])) for row in rows):
        raise ValueError(f"outcome.unit needs a value in every record: {spec['unit']}")
    by_id = {row[config.id]: None if _blank(row[spec["column"]]) else
             str(row[spec["column"]]).strip() in accepted for row in rows}
    if not any(by_id.values()):
        raise ValueError("outcome.positive matches no record; check its spelling")
    return {"column": spec["column"], "positive": sorted(accepted),
            "label": spec.get("label") or ", ".join(sorted(accepted)), "by_id": by_id,
            "unit": spec.get("unit"),
            "unit_by_id": ({row[config.id]: str(row[spec["unit"]]).strip() for row in rows}
                           if "unit" in spec else None)}


def _prepare_paths(rows, config, paths):
    """Return lists of IDs in order, given directly or by a group and an order column."""
    known = [row[config.id] for row in rows]
    label = None
    if isinstance(paths, Mapping):
        _check_keys(paths, {"group", "order"}, {"label"}, "paths")
        label, found = paths.get("label"), {}
        for row in rows:
            if _blank(row.get(paths["group"])):
                continue
            found.setdefault(str(row[paths["group"]]).strip(), []).append(
                (_number(row, paths["order"], "paths"), row[config.id]))
        for name, steps in found.items():
            if len({order for order, _ in steps}) != len(steps):
                raise ValueError(f"paths.order repeats a value within group {name!r}")
        lists = [[record_id for _, record_id in sorted(steps)]
                 for steps in found.values() if len(steps) > 1]
    else:
        if isinstance(paths, str) or not all(isinstance(path, (list, tuple)) for path in paths):
            raise ValueError("paths must be lists of IDs, or a mapping with group and order")
        lists = [[str(item).strip() for item in path] for path in paths]
    if not lists or any(len(path) < 2 for path in lists):
        raise ValueError("every path needs at least two records")
    unknown = sorted({item for path in lists for item in path} - set(known))
    if unknown:
        raise ValueError(f"Unknown path IDs: {unknown}")
    return {"lists": lists, "label": label}


def prepare_layers(rows, config, style, *, architecture, crossing=None, third_ratio=None,
                   outcome=None, paths=None, color_value=None, density=None,
                   has_facies=False, grouped=False):
    """Validate the requested layers and return their values by record ID."""
    if density and any(item is not None for item in (crossing, third_ratio, paths, color_value)):
        raise ValueError("crossing, third_ratio, paths and color_value need individual markers; "
                         "density must be off")
    layers = {}
    if crossing is not None and crossing is not False:
        layers["crossing"] = _prepare_crossing(rows, config, crossing, architecture, style)
    if third_ratio is not None:
        layers["third_ratio"] = _prepare_ratio(rows, config, third_ratio, architecture)
    if color_value is not None:
        if third_ratio is not None:
            raise ValueError("color_value and third_ratio both use marker color")
        layers["color_value"] = _prepare_color(rows, config, color_value, architecture,
                                               has_facies, grouped)
    if outcome is not None:
        layers["outcome"] = _prepare_outcome(rows, config, outcome, has_facies)
    if paths is not None:
        layers["paths"] = _prepare_paths(rows, config, paths)
    return layers


def _draw_third_ratio(fig, axes, layer, style):
    """Color the markers of one rhombus by the ratio and add its scale."""
    settings = style["third_ratio"]
    ax = axes["AB".index(layer["panel"])]
    cmap = mpl.colormaps.get_cmap(settings["cmap"])
    color = {record_id: settings["undefined_color"] if value is None else cmap(value)
             for record_id, value in layer["by_id"].items()}
    flags = fig.gpm.coordinates
    for artist, record_id in fig.gpm.artists["points"].items():
        if artist.axes is ax:
            if flags[record_id][f"{layer['panel']}_v_undefined"]:
                artist.set_edgecolor(color[record_id])  # Keep the open marker of TRPM.
            else:
                artist.set_facecolor(color[record_id])
    for batch in fig.gpm.artists["batches"]:
        if batch.axes is ax:
            batch.recolor(color)
    if settings["colorbar_visible"]:
        scale = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(0, 100), cmap=cmap)
        # Placed in axes fractions, so it follows the panel in every layout.
        direction = bar_orientation(style)
        bar = fig.colorbar(scale, orientation=direction, cax=bar_axes(
            fig, style, settings["colorbar_positions"][layer["panel"]], ax))
        if layer["panel"] == "A" and direction == "vertical" and style["colorbar"]["placement"] == "panel":
            bar.ax.yaxis.set_ticks_position("left")
            bar.ax.yaxis.set_label_position("left")
        bar.set_label(layer["label"], fontsize=settings["label_size"], color=style["frame"]["ink"])
        bar.ax.tick_params(labelsize=settings["tick_size"], length=settings["tick_length"],
                           labelcolor=style["frame"]["muted"])
        bar.outline.set_edgecolor(style["frame"]["ink"])
        fig.gpm.artists["third_ratio_colorbar"] = bar


def _draw_color(fig, axes, layer, style):
    """Color the markers of every panel by one quantity and add its scale beside the diamond."""
    settings = style["color_value"]
    cmap = mpl.colormaps.get_cmap(settings["cmap"])
    norm = mpl.colors.Normalize(*layer["range"])
    color = {record_id: settings["undefined_color"] if value is None else cmap(norm(value))
             for record_id, value in layer["by_id"].items()}
    open_key = {axes[0]: "A_v_undefined", axes[1]: "B_v_undefined"}
    flags = fig.gpm.coordinates if fig.gpm.architecture == "trpm" else {}
    for artist, record_id in fig.gpm.artists["points"].items():
        if flags and artist.axes in open_key and flags[record_id][open_key[artist.axes]]:
            artist.set_edgecolor(color[record_id])  # Keep the open marker of TRPM.
        else:
            artist.set_facecolor(color[record_id])
    for batch in fig.gpm.artists["batches"]:
        batch.recolor(color)
    if settings["colorbar_visible"]:
        bar = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap),
                           orientation=bar_orientation(style),
                           cax=bar_axes(fig, style, settings["colorbar_position"], axes[-1]))
        bar.set_label(layer["label"], fontsize=settings["label_size"], color=style["frame"]["ink"])
        bar.ax.tick_params(labelsize=settings["tick_size"], length=settings["tick_length"],
                           labelcolor=style["frame"]["muted"])
        bar.outline.set_edgecolor(style["frame"]["ink"])
        fig.gpm.artists["color_value_colorbar"] = bar


def _draw_outcome(fig, ax, layer, config, style):
    """Write positive / reported inside each facies region; gray when there are few."""
    settings = style["outcome"]
    bounds = np.asarray(fig.gpm.axis_scale["R"]["bounds"], dtype=float)
    notes, table = [], []
    unknown = set(settings["positions"]) - set(fig.gpm.facies["labels"])
    if unknown:
        raise ValueError(f"outcome.positions names unknown facies: {sorted(unknown)}")
    for region in fig.gpm.facies["regions"]:
        members = [record_id for record_id, label in fig.gpm.facies["by_id"].items()
                   if label == region["label"] and layer["by_id"][record_id] is not None]
        positive = sum(layer["by_id"][record_id] for record_id in members)
        n = len(members)
        low, high = bounds.T.copy()
        for axis, spec in enumerate(config.responses):
            part = region["intervals"].get(spec.column, {})
            if part.get("lower") is not None:
                low[axis] = max(low[axis], part["lower"])
            if part.get("upper") is not None:
                high[axis] = min(high[axis], part["upper"])
        enough = n >= settings["min_records"]
        entry = {"facies": region["label"], "positive": positive, "reported": n,
                 "not_reported": region["count"] - n,
                 "fraction": positive / n if n else None,
                 "wilson_95": wilson_interval(positive, n), "enough_records": enough}
        if layer["unit_by_id"] is not None:
            entry["independent_units"] = len({layer["unit_by_id"][item] for item in members})
        table.append(entry)
        if settings["visible"] and np.all(high > low) and n:
            place = np.asarray(settings["positions"].get(region["label"], (low + high) / 2),
                               dtype=float)
            xy = response_to_diamond(place[None], bounds)[0]
            notes.append(ax.annotate(
                settings["count_label"].format(positive=positive, n=n), tuple(xy),
                xytext=(0, 0), textcoords="offset points",
                ha="center", va="center", fontsize=settings["size"],
                fontweight=settings["weight"],
                color=style["frame"]["ink"] if enough else settings["few_color"],
                zorder=settings["zorder"],
                bbox={"boxstyle": f"round,pad={settings['box_pad']}", "facecolor": settings["box_color"],
                      "edgecolor": "none", "alpha": settings["box_alpha"]}))
    layer["regions"] = table
    return notes


def _draw_paths(fig, axes, layer, style):
    """Draw one arrow per step in every panel where both records have a position."""
    settings = style["paths"]
    names = ("R",) if fig.gpm.architecture == "cmfm" else ("A", "B", "R")
    notes, counts = [], {}
    for name, ax in zip(names, axes[-len(names):], strict=True):
        positions = record_positions(fig, ax)
        counts[name] = {"drawn": 0, "without_position": 0, "same_position": 0}
        for path in layer["lists"]:
            for start, end in zip(path[:-1], path[1:], strict=True):
                if start not in positions or end not in positions:
                    counts[name]["without_position"] += 1
                    continue
                a, b = np.asarray(positions[start][0]), np.asarray(positions[end][0])
                if np.allclose(a, b, atol=1e-9):
                    counts[name]["same_position"] += 1
                    continue
                counts[name]["drawn"] += 1
                if settings["visible"]:
                    notes.append(ax.annotate(
                        "", xy=tuple(b), xytext=tuple(a), xycoords="data",
                        textcoords="data", annotation_clip=False, zorder=settings["zorder"],
                        arrowprops={"arrowstyle": settings["arrowstyle"], "color": settings["color"],
                                    "linewidth": settings["linewidth"], "alpha": settings["alpha"],
                                    "mutation_scale": settings["head_size"],
                                    "shrinkA": settings["gap"], "shrinkB": settings["gap"],
                                    "connectionstyle": f"arc3,rad={settings['curvature']}"}))
    layer["steps_by_panel"] = counts
    return notes


def _legend_handles(layers, style):
    """Explain the layers present in the figure."""
    handles, frame = [], style["frame"]
    if style["markers"]["selected_legend"]:
        mark = marker_style(style, "R")
        handles += [Line2D([], [], linestyle="none", marker=mark["marker"],
                           markersize=style["layers"]["selected_marker_size"],
                           markerfacecolor="none", markeredgecolor=look["edgecolor"],
                           markeredgewidth=max(mark["selected_linewidth"],
                                               style["layers"]["selected_marker_linewidth"]),
                           label=record_id)
                    for record_id, look in style["markers"]["selected_by_id"].items()
                    if "edgecolor" in look]
    if "crossing" in layers:
        settings, mark = style["crossing"], marker_style(style, "R")
        for fraction in settings["legend_fractions"]:
            value = fraction * layers["crossing"]["upper"]
            area = mark["size"] * area_factor(value, layers["crossing"]["upper"], style, "crossing")
            handles.append(Line2D([], [], linestyle="none", marker=mark["marker"],
                                  markersize=np.sqrt(area), markerfacecolor="none",
                                  markeredgecolor=frame["ink"],
                                  markeredgewidth=settings["legend_linewidth"],
                                  label=f"{settings['legend_label']} "
                                        f"{value:{settings['legend_format']}}"))
    if "outcome" in layers and style["outcome"]["visible"]:
        text = style["outcome"]["legend_label"].format(
            label=layers["outcome"]["label"], few=style["outcome"]["min_records"])
        if text:
            handles.append(Line2D([], [], linestyle="none", label=text))
    if "paths" in layers and style["paths"]["visible"]:
        settings = style["paths"]
        handles.append(Line2D([], [], color=settings["color"], linewidth=settings["linewidth"],
                              alpha=settings["alpha"], marker=settings["legend_marker"],
                              markevery=[-1], markersize=settings["legend_marker_size"],
                              label=layers["paths"]["label"] or settings["legend_label"]))
    return handles


def draw_layers(fig, axes, layers, config, style):
    """Draw the prepared layers and store their values in ``fig.gpm.layers``."""
    notes = []
    if "third_ratio" in layers:
        _draw_third_ratio(fig, axes, layers["third_ratio"], style)
    if "color_value" in layers:
        _draw_color(fig, axes, layers["color_value"], style)
    if "paths" in layers:
        notes += _draw_paths(fig, axes, layers["paths"], style)
    if "outcome" in layers:
        notes += _draw_outcome(fig, axes[-1], layers["outcome"], config, style)
    settings, legend = style["layers"], None
    handles = _legend_handles(layers, style)
    if handles and settings["legend_visible"] and style["legend"]["show"]:
        # A separate artist, so it does not replace the legend of the target.
        ax = axes[-1]
        legend = mpl.legend.Legend(
            ax, handles, [handle.get_label() for handle in handles],
            loc=settings["legend_location"], frameon=False, borderaxespad=0,
            bbox_to_anchor=tuple(settings["legend_position"]), bbox_transform=ax.transData,
            fontsize=settings["legend_size"], labelspacing=settings["legend_spacing"],
            labelcolor=style["frame"]["ink"])
        legend.set_clip_on(False)
        ax.add_artist(legend)
    fig.gpm.artists["layer_notes"] = notes
    fig.gpm.artists["layer_legend"] = legend
    fig.gpm.layers = layers


def restore_layers(fig, axes, stretch):
    """Show arrows and counts again at their place after the rhombi were stretched."""
    rhombi = axes if fig.gpm.architecture == "trpm" else axes[-1:]
    for note in fig.gpm.artists.get("layer_notes", ()):
        if note.axes in rhombi:
            note.xy = (note.xy[0], note.xy[1] * stretch)
            if note.arrow_patch is not None:
                x, y = note.xyann
                note.xyann = (x, y * stretch)
        note.set_visible(True)
    legend = fig.gpm.artists.get("layer_legend")
    if legend is not None:
        x, y = fig.gpm.style["layers"]["proportional_legend_position"]
        legend.set_bbox_to_anchor((x, y * stretch), transform=axes[-1].transData)


def matrix_note(style):
    """Return the CMFM footer with the meaning of the marks and ranges in use."""
    settings, parts = style["crossing"], [style["architectures"]["cmfm_footer"]]
    if settings["marks_visible"]:
        parts.append(settings["marks_note"].format(
            above=settings["mark_above"], below=settings["mark_below"],
            threshold=f"{100 * settings['marks_threshold']:.3g}"))
    if settings["bounds_visible"]:
        parts.append(settings["bounds_note"])
    return "\n".join(part for part in parts if part)
