"""Linked facies focus and matched-scale exports for supplied response classes."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.widgets import RadioButtons
import numpy as np

from .export import save_figure


def attach_facies_view(fig):
    """Expose fig.dtpm_set_facies(label|None) for the three ID-linked panels."""
    facies = getattr(fig, "dtpm_facies", None)
    if facies is None:
        raise ValueError("Facies view requires response_facies")
    settings = fig.dtpm_style["facies_view"]
    points = fig.dtpm_artists["points"]
    batches = fig.dtpm_artists.get("batches", ())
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
        fig.dtpm_active_facies = label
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

    fig.dtpm_set_facies = set_facies
    fig.dtpm_active_facies = None
    fig.dtpm_facies_original_artists = original
    fig.dtpm_facies_selector_state = (selector, syncing)
    if settings["selector_visible"]:
        add_facies_selector(fig)
    return set_facies


def add_facies_selector(fig):
    """Add a Matplotlib radio control; retain the widget on the figure."""
    if not hasattr(fig, "dtpm_set_facies"):
        raise ValueError("Facies view has not been attached")
    if getattr(fig, "dtpm_facies_selector", None) is not None:
        return fig.dtpm_facies_selector
    settings = fig.dtpm_style["facies_view"]
    all_label = settings["selector_all_label"]
    if all_label in fig.dtpm_facies["labels"]:
        raise ValueError("facies_view.selector_all_label conflicts with a facies label")
    labels = [all_label, *fig.dtpm_facies["labels"]]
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
    selector, syncing = fig.dtpm_facies_selector_state
    selector[0] = widget

    def changed(value):
        """Apply a radio-button choice unless an API call is syncing it."""
        if not syncing[0]:
            fig.dtpm_set_facies(None if value == all_label else value)

    widget.on_clicked(changed)
    fig.dtpm_facies_selector = widget
    fig.dtpm_artists["facies_selector"] = widget
    return widget


def export_facies_views(fig, output_dir, *, prefix="facies"):
    """Save one matched-scale full figure per facies and an optional sheet."""
    if not hasattr(fig, "dtpm_set_facies"):
        raise ValueError("Facies view has not been attached")
    settings = fig.dtpm_style["facies_view"]
    if not isinstance(prefix, str) or not prefix:
        raise ValueError("prefix must be a nonempty string")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    labels = [label for label in fig.dtpm_facies["labels"]
              if settings["include_empty"] or fig.dtpm_facies["counts"][label] > 0]
    previous = fig.dtpm_active_facies
    selector = getattr(fig, "dtpm_facies_selector", None)
    if selector is not None:
        selector.ax.set_visible(False)
    legend = fig.legends[-1] if fig.legends else None
    original_legend_title = legend.get_title().get_text() if legend is not None else None
    legend_weights = {text: text.get_fontweight() for text in legend.get_texts()} if legend else {}
    legend_anchor = (fig.transFigure.inverted().transform(
        legend.get_bbox_to_anchor().get_points())[0] if legend is not None else None)
    if legend is not None:
        dx, dy = settings["export_legend_anchor_shift"]
        legend.set_bbox_to_anchor((legend_anchor[0] + dx, legend_anchor[1] + dy),
                                  transform=fig.transFigure)
    entries = []
    try:
        for index, label in enumerate(labels, 1):
            fig.dtpm_set_facies(label)
            if legend is not None:
                legend.set_title(settings["export_legend_title"])
                active_text = f"{label} (n={fig.dtpm_facies['counts'][label]})"
                for text, weight in legend_weights.items():
                    text.set_fontweight(settings["export_active_legend_weight"]
                                        if text.get_text() == active_text else weight)
            paths = []
            for fmt in settings["export_formats"]:
                path = out / f"{prefix}_{index:02d}.{fmt}"
                save_figure(fig, path, dpi=settings["export_dpi"], bbox_inches="tight")
                paths.append(str(path))
            entries.append({"index": index, "label": label,
                            "count": fig.dtpm_facies["counts"][label],
                            "ids": [rid for rid, assigned in fig.dtpm_facies["by_id"].items()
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
            for ax, entry in zip(np.atleast_1d(axes).flat, entries):
                png = next(path for path in entry["files"] if path.endswith(".png"))
                ax.imshow(plt.imread(png))
                ax.set_title(f"{entry['label']} (n={entry['count']})",
                             fontsize=settings["contact_title_fontsize"],
                             color=settings["contact_title_color"])
            contact = out / f"{prefix}_contact_sheet.png"
            save_figure(sheet, contact, dpi=settings["contact_dpi"], bbox_inches="tight")
            plt.close(sheet)
    finally:
        fig.dtpm_set_facies(previous)
        if legend is not None:
            legend.set_title(original_legend_title)
            for text, weight in legend_weights.items():
                text.set_fontweight(weight)
            legend.set_bbox_to_anchor(tuple(legend_anchor), transform=fig.transFigure)
        if selector is not None:
            selector.ax.set_visible(True)
    summary = {"facies": entries, "contact_sheet": str(contact) if contact else None,
               "axis_scale": fig.dtpm_axis_scale,
               "interpretation": "Each view retains all records and the same axes; other facies are dimmed."}
    (out / f"{prefix}_index.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
