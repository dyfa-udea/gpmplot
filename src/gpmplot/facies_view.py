"""Linked facies focus and matched-scale exports for supplied response classes."""

import json
from os import PathLike
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from matplotlib.widgets import RadioButtons

from .export import save_figure
from .state import figure_state


def attach_facies_view(fig):
    """Expose fig.gpm.set_facies(label|None) for the three ID-linked panels."""
    state = figure_state(fig)
    facies = None if state is None else state.facies
    if facies is None:
        raise ValueError("Facies view requires response_facies")
    settings = fig.gpm.style["facies_view"]
    points = fig.gpm.artists["points"]
    batches = fig.gpm.artists.get("batches", ())
    original = {artist: (artist.get_alpha(), artist.get_zorder()) for artist in points}
    selector = [None]
    syncing = [False]

    def set_facies(label=None):
        """Update alpha and draw order for all linked record markers."""
        if label is not None and label not in facies["labels"]:
            raise ValueError(f"Unknown facies: {label}")
        for artist, record_id in points.items():
            alpha, zorder = original[artist]
            if label is None:
                artist.set_alpha(alpha)
                artist.set_zorder(zorder)
            elif facies["by_id"][record_id] == label:
                artist.set_alpha(min(1.0, alpha * settings["active_alpha_factor"]))
                artist.set_zorder(settings["active_zorder"])
            else:
                artist.set_alpha(alpha * settings["dim_alpha_factor"])
                artist.set_zorder(settings["inactive_zorder"])
        active = None if label is None else {
            record_id for record_id, assigned in facies["by_id"].items() if assigned == label}
        for batch in batches:
            batch.focus(active, settings)
        fig.gpm.active_facies = label
        widget = selector[0]
        if widget is not None and not syncing[0]:
            selected_text = settings["selector_all_label"] if label is None else label
            if widget.value_selected != selected_text:
                syncing[0] = True
                try:
                    widget.set_active([item.get_text() for item in widget.labels].index(selected_text))
                finally:
                    syncing[0] = False
        if fig.canvas is not None:
            fig.canvas.draw_idle()
        return {"label": label, "count": len(facies["by_id"]) if label is None else
                facies["counts"][label],
                "ids": [record_id for record_id in facies["by_id"]
                        if label is None or facies["by_id"][record_id] == label]}

    fig.gpm.set_facies = set_facies
    fig.gpm.active_facies = None
    fig.gpm.facies_original_artists = original
    fig.gpm.facies_selector_state = (selector, syncing)
    if settings["selector_visible"]:
        add_facies_selector(fig)
    return set_facies


def _attached(fig: Figure) -> Any:
    """Return ``fig.gpm`` once a facies view is attached; its fields are then set."""
    state = figure_state(fig)
    if state is None or state.set_facies is None:
        raise ValueError("Facies view has not been attached")
    return state


def add_facies_selector(fig: Figure) -> RadioButtons:
    """Add a Matplotlib radio control; retain the widget on the figure."""
    gpm = _attached(fig)
    if gpm.facies_selector is not None:
        return gpm.facies_selector
    settings = gpm.style["facies_view"]
    all_label = settings["selector_all_label"]
    if all_label in gpm.facies["labels"]:
        raise ValueError("facies_view.selector_all_label conflicts with a facies label")
    labels = [all_label, *gpm.facies["labels"]]
    ax = fig.add_axes(settings["selector_position"])
    ax.set_in_layout(False)
    ax.set_facecolor(settings["selector_facecolor"])
    for spine in ax.spines.values():
        spine.set_edgecolor(settings["selector_edgecolor"])
    ax.set_title(settings["selector_title"], fontsize=settings["selector_fontsize"],
                 color=settings["selector_textcolor"])
    widget = RadioButtons(ax, labels, active=0,
                          activecolor=settings["selector_activecolor"])
    for text in widget.labels:
        text.set_fontsize(settings["selector_fontsize"])
        text.set_color(settings["selector_textcolor"])
    selector, syncing = gpm.facies_selector_state
    selector[0] = widget

    def changed(value):
        """Apply a radio-button choice unless an API call is syncing it."""
        if not syncing[0]:
            gpm.set_facies(None if value == all_label else value)

    widget.on_clicked(changed)
    gpm.facies_selector = widget
    gpm.artists["facies_selector"] = widget
    return widget


def export_facies_views(fig: Figure, output_dir: str | PathLike[str], *,
                        prefix: str = "facies") -> dict:
    """Save one matched-scale full figure per facies and an optional sheet."""
    gpm = _attached(fig)
    settings = gpm.style["facies_view"]
    if not isinstance(prefix, str) or not prefix:
        raise ValueError("prefix must be a nonempty string")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    labels = [label for label in gpm.facies["labels"]
              if settings["include_empty"] or gpm.facies["counts"][label] > 0]
    previous = gpm.active_facies
    selector = gpm.facies_selector
    if selector is not None:
        selector.ax.set_visible(False)
    legend = fig.legends[-1] if fig.legends else None
    original_legend_title = ""
    legend_weights = {}
    legend_anchor = (0.0, 0.0)
    if legend is not None:
        original_legend_title = legend.get_title().get_text()
        legend_weights = {text: text.get_fontweight() for text in legend.get_texts()}
        x, y = fig.transFigure.inverted().transform(legend.get_bbox_to_anchor().get_points())[0]
        legend_anchor = (float(x), float(y))
        dx, dy = settings["export_legend_anchor_shift"]
        legend.set_bbox_to_anchor((legend_anchor[0] + dx, legend_anchor[1] + dy),
                                  transform=fig.transFigure)
    entries = []
    try:
        for index, label in enumerate(labels, 1):
            gpm.set_facies(label)
            if legend is not None:
                legend.set_title(settings["export_legend_title"])
                active_text = f"{label} (n={gpm.facies['counts'][label]})"
                for text, weight in legend_weights.items():
                    text.set_fontweight(settings["export_active_legend_weight"]
                                        if text.get_text() == active_text else weight)
            paths = []
            for fmt in settings["export_formats"]:
                path = out / f"{prefix}_{index:02d}.{fmt}"
                save_figure(fig, path, dpi=settings["export_dpi"], bbox_inches="tight")
                paths.append(str(path))
            entries.append({"index": index, "label": label,
                            "count": gpm.facies["counts"][label],
                            "ids": [rid for rid, assigned in gpm.facies["by_id"].items()
                                    if assigned == label], "files": paths})
        contact = None
        if settings["contact_sheet"] and entries:
            if "png" not in settings["export_formats"]:
                raise ValueError("contact_sheet requires png in export_formats")
            columns = settings["contact_columns"]
            rows = int(np.ceil(len(entries) / columns))
            sheet, axes = plt.subplots(rows, columns, figsize=settings["contact_figsize"])
            for ax in np.atleast_1d(axes).flat:
                ax.axis("off")
            # The grid may have spare axes, so the shorter list ends the loop.
            for ax, entry in zip(np.atleast_1d(axes).flat, entries, strict=False):
                png = next(path for path in entry["files"] if path.endswith(".png"))
                ax.imshow(plt.imread(png))
                ax.set_title(f"{entry['label']} (n={entry['count']})",
                             fontsize=settings["contact_title_fontsize"],
                             color=settings["contact_title_color"])
            contact = out / f"{prefix}_contact_sheet.png"
            save_figure(sheet, contact, dpi=settings["contact_dpi"], bbox_inches="tight")
            plt.close(sheet)
    finally:
        gpm.set_facies(previous)
        if legend is not None:
            legend.set_title(original_legend_title)
            for text, weight in legend_weights.items():
                text.set_fontweight(weight)
            legend.set_bbox_to_anchor(legend_anchor, transform=fig.transFigure)
        if selector is not None:
            selector.ax.set_visible(True)
    summary = {"facies": entries, "contact_sheet": str(contact) if contact else None,
               "axis_scale": gpm.axis_scale,
               "interpretation": "Each view retains all records and the same axes; other facies are dimmed."}
    (out / f"{prefix}_index.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
