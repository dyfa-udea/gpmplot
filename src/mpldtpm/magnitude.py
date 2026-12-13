"""Group magnitude shown by marker area, and the note for records without a position.

Closing three inputs to 100 % keeps their balance and drops their sum S. Two
records with the same balance share one position; marker area separates them.
"""

import numpy as np
from matplotlib.lines import Line2D

from .diagram_style import triangle_display_transform


PANELS = ("A", "B")


def group_is_composition(specs):
    """Return True when three untransformed inputs share one original unit."""
    return (all(spec.transform == "identity" for spec in specs) and
            len({spec.unit for spec in specs}) == 1)


def magnitude_scale(rows, config, style):
    """Return, per input panel, whether marker area encodes S and its upper value."""
    settings = style["magnitude"]
    result = {}
    for panel, specs in zip(PANELS, config.groups):
        chosen = settings["panels"]
        active = settings["visible"] and (not group_is_composition(specs)
                                          if chosen == "transformed" else panel in chosen)
        values = [float(row[f"group_{panel}_magnitude"]) for row in rows]
        # Three 0-1 inputs have a fixed maximum, so figures remain comparable.
        upper = 3.0 if all(s.transform == "minmax" for s in specs) else max(values, default=0.0)
        result[panel] = {"active": bool(active and upper > 0), "upper": upper}
    return result


def area_factor(value, upper, style, block="magnitude"):
    """Return the marker-area multiplier, linear between the two limits of a style block."""
    low, high = style[block]["area_range"]
    return low + (high - low) * float(np.clip(value / upper, 0, 1))


def _empty_text(specs, ids, settings):
    """Describe records whose three transformed inputs are zero."""
    if settings["empty_label"] is not None:
        text = settings["empty_label"]
    elif all(spec.transform == "minmax" for spec in specs):
        text = "No position,\nall at lower limit"
    else:
        text = "No position,\ngroup total is zero"
    shown = f"n = {len(ids)}" if len(ids) > settings["empty_id_limit"] else ", ".join(ids)
    return f"{text}\n({shown})"


def add_magnitude_legend(ax, panel, specs, scale, empty_ids, mark, style, *,
                         ratio=False, sizes=True):
    """Explain marker area beside one input panel and list its empty records."""
    settings = style["magnitude"]
    if not settings["legend_visible"] or not style["legend"]["show"]:
        return None
    handles, title = [], None
    common = {"linestyle": "none", "marker": mark["marker"],
              "markeredgewidth": max(mark["linewidth"], .5)}
    edge = mark["color"] if mark["edgecolor"] == "none" else mark["edgecolor"]
    if scale["active"] and sizes:
        for fraction in settings["legend_fractions"]:
            value = fraction * scale["upper"]
            area = mark["size"] * area_factor(value, scale["upper"], style)
            handles.append(Line2D([], [], markersize=np.sqrt(area), alpha=mark["alpha"],
                                  markerfacecolor=mark["color"], markeredgecolor=edge,
                                  label=f"{value:.3g}", **common))
        title = settings["legend_title"]
        if title is None:
            title = ("Intensity\n(sum of 0–1 inputs)" if not group_is_composition(specs)
                     else f"Group total ({specs[0].unit})")
    if empty_ids:
        handles.append(Line2D([], [], markersize=np.sqrt(mark["size"]), markerfacecolor="none",
                              markeredgecolor=edge, label=_empty_text(specs, empty_ids, settings),
                              **common))
    if not handles:
        return None
    position = settings["ratio_legend_positions" if ratio else "legend_positions"][panel]
    legend = ax.legend(handles=handles, title=title,
                       loc="center right" if panel == "A" else "center left",
                       bbox_to_anchor=tuple(position),
                       bbox_transform=triangle_display_transform(ax), frameon=False,
                       fontsize=settings["legend_size"], title_fontsize=settings["legend_size"],
                       labelcolor=style["frame"]["muted"], borderaxespad=0,
                       alignment="left")
    legend.get_title().set_color(style["frame"]["ink"])
    return legend
