"""Classify supplied responses into facies and draw their regions and legend."""

import itertools
from collections.abc import Mapping

import numpy as np
from matplotlib.colors import to_hex, to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

from .geometry import response_to_diamond


def _lightened(color, mix):
    """Blend a color with white; 0 keeps it and 1 gives white."""
    return to_hex((1 - mix) * np.asarray(to_rgb(color)) + mix)


def response_facies_classes(rows, config, specification, style):
    """Classify supplied response values; ties belong to the lower interval.

    A rule may declare ``transition``, a half-width in the response unit. Records
    that close to one of its thresholds keep their class and get a lighter color.
    """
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
        optional = {"class_count", "source", "uncertainty", "value_origin", "transition"}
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
        width = rule.get("transition")
        if width is not None and (isinstance(width, bool) or not isinstance(width, (int, float)) or
                                  not np.isfinite(width) or width <= 0):
            raise ValueError("response_facies.transition must be a positive half-width "
                             "in the response unit")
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
    widths = [rule.get("transition") for _, _, _, rule in resolved]
    near = {}
    if any(width is not None for width in widths):
        near = {str(row[config.id]): any(
            width is not None and len(thresholds) and
            np.abs(thresholds - float(row[response.column])).min() <= width
            for (response, thresholds, _, _), width in zip(resolved, widths, strict=True)) for row in rows}
        mix = style["facies"]["transition_mix"]
        color_by_id = {record_id: _lightened(color, mix) if near[record_id] else color
                       for record_id, color in color_by_id.items()}
    intervals = []
    for _response, thresholds, axis_labels, _ in resolved:
        edges = [None, *thresholds.tolist(), None]
        intervals.append([{"label": label, "lower": edges[index],
                           "upper": edges[index+1],
                           "lower_inclusive": False,
                           "upper_inclusive": index < len(thresholds)}
                          for index, label in enumerate(axis_labels)])
    regions = []
    for parts, label in zip(itertools.product(*intervals), labels, strict=True):
        member_rows = [row for row in rows if by_id[str(row[config.id])] == label]
        regions.append({"label": label, "count": len(member_rows),
                        "intervals": {resolved[index][0].column: part
                                      for index, part in enumerate(parts)},
                        "representative_mean": {
                            response.column: (float(np.mean([
                                float(row[response.column]) for row in member_rows]))
                                              if member_rows else None)
                            for response, _, _, _ in resolved}})
    # These keys appear only when a rule declares a transition.
    transition = {} if not near else {
        "transition_half_widths": {response.column: width for (response, _, _, _), width
                                   in zip(resolved, widths, strict=True)},
        "transition_by_id": near, "transition_count": sum(near.values()),
        "transition_counts": {label: sum(near[record_id] for record_id, assigned in by_id.items()
                                         if assigned == label) for label in labels}}
    return {**transition,
            "axes": [{"response": response.column, "kind": response.kind,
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
                   for label, color in zip(facies["labels"], facies["colors"], strict=True)]
        if "transition_count" in facies and style["facies"]["transition_legend"]:
            light = _lightened(style["frame"]["muted"], style["facies"]["transition_mix"])
            handles.append(Line2D([], [], marker=response_mark["marker"], linestyle="None",
                                  markersize=legend["marker_size"], markerfacecolor=light,
                                  markeredgecolor=response_mark["edgecolor"],
                                  markeredgewidth=response_mark["linewidth"],
                                  label=f"{style['facies']['transition_label']} "
                                        f"(n={facies['transition_count']})"))
        fig.legend(handles=handles, loc=legend["location"],
                   bbox_to_anchor=legend["anchor"], frameon=legend["frame"],
                   fontsize=legend["font_size"],
                   title=style["facies"]["legend_title"],
                   title_fontsize=legend["title_size"])
