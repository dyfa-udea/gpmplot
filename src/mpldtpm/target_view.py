"""Draw a response target in the diamond and mark its records in every panel."""

import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon

from .diagram_style import triangle_display_transform
from .geometry import response_to_diamond
from .points import record_positions
from .query import query_target


def _record_handles(style, n_members, n_others):
    """Explain the ring of the target records and the markers of the others, if requested."""
    settings, handles = style["target"], []
    mark = {**style["markers"], **style["markers"]["panels"]["R"]}
    for label, n, edge, width in (
            (settings["legend_member_label"], n_members, settings["color"],
             settings["member_linewidth"]),
            (settings["legend_other_label"], n_others, style["frame"]["muted"],
             max(mark["linewidth"], .5))):
        if label:
            handles.append(Line2D([], [], linestyle="none", marker=mark["marker"],
                                  markersize=np.sqrt(mark["size"]), markerfacecolor="none",
                                  markeredgecolor=edge, markeredgewidth=width,
                                  label=label.format(n=n)))
    return handles


def draw_target(fig, axes, rows, config, target, style):
    """Add the target rectangle, its member rings and its count.

    Membership is the exact result of ``query_target``. The rectangle is cut at
    the displayed response range; ``fig.dtpm_target`` says whether that happened.
    """
    settings, frame = style["target"], style["frame"]
    matched = query_target(rows, config, target)
    ids = [row["record_id"] for row in matched["rows"]]
    intervals = np.asarray(target, dtype=float)
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"], dtype=float)
    low = np.maximum(intervals[:, 0], bounds[:, 0])
    high = np.minimum(intervals[:, 1], bounds[:, 1])
    inside = bool(np.all(high >= low))
    ax = axes[-1]
    region, rings = None, []
    look = {"facecolor": to_rgba(settings["color"], settings["fill_alpha"]),
            "edgecolor": settings["color"], "linewidth": settings["linewidth"],
            "linestyle": settings["linestyle"]}
    if settings["visible"] and inside:
        corners = np.array([[low[0], low[1]], [high[0], low[1]],
                            [high[0], high[1]], [low[0], high[1]]])
        region = ax.add_patch(Polygon(response_to_diamond(corners, bounds), closed=True,
                                      zorder=settings["zorder"], **look))
    shown = {}
    for name, panel in zip(("A", "B", "R"), axes) if len(axes) == 3 and \
            fig.dtpm_architecture != "cmfm" else (("R", ax),):
        positions = record_positions(fig, panel)
        members = [record_id for record_id in ids if record_id in positions]
        shown[name] = len(members)
        if not (settings["visible"] and settings["members_visible"] and members):
            continue
        mark = {**style["markers"], **style["markers"]["panels"][name]}
        transform = ({"transform": triangle_display_transform(panel)}
                     if panel.name == "ternary" else {})
        rings.append(panel.scatter(
            *np.array([positions[item][0] for item in members]).T,
            s=[positions[item][1] for item in members], marker=mark["marker"],
            facecolors="none", edgecolors=settings["color"],
            linewidths=settings["member_linewidth"], zorder=settings["member_zorder"],
            clip_on=mark["clip_on"], **transform))
    legend = None
    if settings["visible"] and settings["legend_visible"] and style["legend"]["show"]:
        note = "" if inside else ", outside the displayed range"
        extra = _record_handles(style, len(ids), len(rows) - len(ids))
        count = note.lstrip(", ") if extra else f"n = {len(ids)}{note}"
        label = settings["legend_label"] + (f" ({count})" if count else "")
        legend = ax.legend(handles=[Patch(label=label, **look), *extra],
                           title=settings["legend_title"] or None,
                           title_fontsize=settings["legend_size"],
                           loc=settings["legend_location"], frameon=settings["legend_frame"],
                           borderaxespad=0,
                           bbox_to_anchor=tuple(settings["legend_position"]),
                           bbox_transform=ax.transData, fontsize=settings["legend_size"],
                           labelcolor=frame["ink"])
    fig.dtpm_artists["target"] = {"region": region, "members": rings, "legend": legend}
    fig.dtpm_target = {
        "intervals": intervals.tolist(), "units": [spec.unit for spec in config.responses],
        "n_matches": len(ids), "ids": ids, "members_drawn_by_panel": shown,
        "n_above_upper_excluded": matched["n_above_upper_excluded"],
        "clipped_by_display": bool(np.any(low > intervals[:, 0]) or np.any(high < intervals[:, 1]))}
    return fig.dtpm_target
