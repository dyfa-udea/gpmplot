"""Click a record in one panel to mark it in all panels and read its values."""

import numpy as np

from .diagram_style import triangle_display_transform
from .points import record_positions


def attach_cursor(fig, axes, source_rows, config, panel_marks):
    """Link mplcursors to every record marker, including batched ones."""
    try:
        import mplcursors
    except ImportError as exc:
        raise ValueError("interactive=True requires mplcursors; install mpldtpm[interactive]") from exc
    points, batches = fig.dtpm_artists["points"], fig.dtpm_artists["batches"]
    by_id = {str(row[config.id]): row for row in source_rows}
    by_artist = {}
    for artist, record_id in points.items():
        by_artist.setdefault(record_id, []).append(artist)
    batch_of = {artist: batch for batch in batches for artist in batch.artists}
    original_styles = {artist: (artist.get_edgecolors().copy(), artist.get_linewidths().copy())
                       for artist in points}
    cursor = mplcursors.cursor([*points, *batch_of], hover=False)
    current, rings = [None], []

    def mark_batched(record_id):
        """Outline a batched record; its collection itself stays unchanged."""
        for ring in rings:
            ring.remove()
        rings.clear()
        for ax, mark in zip(axes, panel_marks):
            if not any(record_id in batch.ids for batch in batches if batch.axes is ax):
                continue
            xy, size = record_positions(fig, ax)[record_id]
            transform = ({"transform": triangle_display_transform(ax)}
                         if ax.name == "ternary" else {})
            rings.append(ax.scatter(*xy, s=size, marker=mark["marker"], facecolors="none",
                                    edgecolors=mark["hover_edgecolor"],
                                    linewidths=mark["hover_linewidth"], zorder=7,
                                    clip_on=mark["clip_on"], **transform))

    def on_select(selection):
        """Highlight one selected ID in every panel and show original values."""
        batch = batch_of.get(selection.artist)
        record_id = (points[selection.artist] if batch is None else
                     batch.record_id(selection.artist, np.ravel(selection.index)[0]))
        for old in by_artist.get(current[0], ()):
            edge, width = original_styles[old]
            old.set_edgecolors(edge)
            old.set_linewidths(width)
        for marker in by_artist.get(record_id, ()):
            group = next(i for i, ax in enumerate(axes) if marker.axes is ax)
            marker.set_edgecolors(panel_marks[group]["hover_edgecolor"])
            marker.set_linewidths(panel_marks[group]["hover_linewidth"])
        mark_batched(record_id)
        current[0] = record_id
        original = by_id[record_id]
        labels = [f"{record_id}"]
        for spec in config.input_specs:
            labels.append(f"{spec.label or spec.name}: {original[spec.name]} {spec.unit}")
        for spec in config.responses:
            labels.append(f"{spec.label or spec.column}: {original[spec.column]} {spec.unit} ({spec.kind})")
        selection.annotation.set_text("\n".join(labels))
        fig.canvas.draw_idle()

    cursor.connect("add", on_select)
    fig.dtpm_cursor = cursor
    fig.dtpm_select_record = on_select
