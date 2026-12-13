"""Deterministic category colors and legend artists for observed records."""

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def category_palette(rows, column, panel_markers, limit):
    """Return record labels and an independent color map for each panel."""
    if not all(column in row for row in rows):
        raise ValueError(f"Missing group column: {column}")
    labels_by_id = {str(row["record_id"]): str(row[column]) for row in rows}
    labels = sorted(set(labels_by_id.values()))
    if len(labels) > limit:
        raise ValueError(f"group_by supports at most {limit} distinct categories")
    colors = []
    for marker in panel_markers:
        colormap = plt.get_cmap(marker["category_cmap"])
        colors.append({label: colormap(index % limit)
                       for index, label in enumerate(labels)})
    return labels_by_id, colors


def category_legend_handles(panel_markers, colors, legend_style):
    """Represent each distinct panel marker and category combination."""
    panels = range(3) if any(marker != panel_markers[0]
                             for marker in panel_markers[1:]) else range(1)
    handles = []
    for panel in panels:
        marker = panel_markers[panel]
        for label, color in colors[panel].items():
            handles.append(Line2D([], [], marker=marker["marker"], linestyle="None",
                                  markersize=legend_style["marker_size"],
                                  markerfacecolor=color,
                                  markeredgecolor=marker["edgecolor"],
                                  markeredgewidth=marker["linewidth"],
                                  alpha=marker["alpha"],
                                  label=f"{('A', 'B', 'R')[panel]}: {label}"
                                        if len(panels) == 3 else label))
    return handles
