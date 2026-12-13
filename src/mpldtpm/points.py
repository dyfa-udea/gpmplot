"""Record markers of one panel, drawn one by one or as a single collection.

Small figures keep one Matplotlib artist per record. Above
``markers.batch_threshold`` the unselected records of a panel share one
collection, which draws the same markers in the same order much faster.
"""

import matplotlib as mpl
import numpy as np

from .diagram_style import triangle_display_transform
from .magnitude import area_factor
from .ratio_view import mark_undefined


class PointBatch:
    """Many record markers in one collection, still addressable by record ID.

    ``main`` holds every marker. ``focus`` moves one part to ``front``, so a
    facies can be raised above the others while its record order is preserved.
    """

    def __init__(self, ax, ids, xy, sizes, colors, mark, transform):
        """Draw the markers in the given order; the last one lies on top."""
        self.ids = list(ids)
        self.axes = ax
        self.sizes = np.asarray(sizes, dtype=float)
        self.colors = mpl.colors.to_rgba_array(colors)
        self.alpha, self.zorder = mark["alpha"], 4
        options = dict(marker=mark["marker"], edgecolors=mark["edgecolor"],
                       linewidths=mark["linewidth"], clip_on=mark["clip_on"], **transform)
        self.main = ax.scatter(*np.asarray(xy, dtype=float).T, s=self.sizes, c=self.colors,
                               alpha=self.alpha, zorder=self.zorder, **options)
        self.front = ax.scatter([], [], s=[], alpha=self.alpha, zorder=self.zorder, **options)
        self.in_front = np.zeros(len(self.ids), dtype=bool)

    @property
    def artists(self):
        """Return the two collections of this batch."""
        return self.main, self.front

    def offsets(self):
        """Return current marker positions in the order of ``ids``."""
        xy = np.empty((len(self.ids), 2))
        xy[~self.in_front] = self.main.get_offsets()
        xy[self.in_front] = self.front.get_offsets()
        return xy

    def record_id(self, artist, index):
        """Return the ID of marker ``index`` within one of the two collections."""
        members = np.flatnonzero(self.in_front if artist is self.front else ~self.in_front)
        return self.ids[members[int(index)]]

    def _share(self, in_front):
        """Split the markers between the two collections without reordering them."""
        xy = self.offsets()
        self.in_front = np.asarray(in_front, dtype=bool)
        for artist, part in ((self.main, ~self.in_front), (self.front, self.in_front)):
            artist.set_offsets(xy[part].reshape(-1, 2))
            artist.set_sizes(self.sizes[part])
            artist.set_facecolor(self.colors[part])

    def focus(self, active, settings):
        """Raise the IDs in ``active`` and dim the rest; None restores all."""
        if active is None:
            self._share(np.zeros(len(self.ids), dtype=bool))
            for artist in self.artists:
                artist.set_alpha(self.alpha)
                artist.set_zorder(self.zorder)
            return
        self._share([record_id in active for record_id in self.ids])
        self.front.set_alpha(min(1.0, self.alpha * settings["active_alpha_factor"]))
        self.front.set_zorder(settings["active_zorder"])
        self.main.set_alpha(self.alpha * settings["dim_alpha_factor"])
        self.main.set_zorder(settings["inactive_zorder"])

    def recolor(self, color_by_id):
        """Replace the fill of every record."""
        self.colors = mpl.colors.to_rgba_array([color_by_id[item] for item in self.ids])
        self._share(self.in_front)


def draw_records(ax, rows, keys, mark, *, selected, color_of, scale, batch_threshold,
                 undefined_key=None, style=None):
    """Draw the records of one panel and return (artist to ID, batches).

    Parameters
    ----------
    rows : list
        Display rows in drawing order.
    keys : tuple
        Names of the x and y display columns.
    mark : mapping
        Resolved marker settings of the panel.
    selected : set
        Highlighted IDs; they always remain individual artists.
    color_of : callable
        Record ID to fill color.
    scale : tuple or None
        (column, upper value[, style block]) when marker area shows a quantity;
        the block holds its ``area_range`` and defaults to ``magnitude``.
    batch_threshold : int or None
        Largest number of unselected records drawn one by one; None never batches.
    undefined_key : str
        TRPM flag column; flagged records are individual open markers.
    """
    transform = {"transform": triangle_display_transform(ax)} if ax.name == "ternary" else {}

    def factor(row):
        """Return the marker-area multiplier of one record."""
        return area_factor(row[scale[0]], scale[1], style, *scale[2:]) if scale else 1

    special = style["markers"]["selected_by_id"] if style else {}
    points, batches = {}, []
    undefined = {row["record_id"] for row in rows if undefined_key and row[undefined_key]}
    plain = [row for row in rows if row["record_id"] not in selected]
    single = rows
    if batch_threshold is not None and len(plain) > batch_threshold:
        together = [row for row in plain if row["record_id"] not in undefined]
        if together:
            batches.append(PointBatch(
                ax, [row["record_id"] for row in together],
                [[row[keys[0]], row[keys[1]]] for row in together],
                [factor(row) * mark["size"] for row in together],
                [color_of(row["record_id"]) for row in together], mark, transform))
        drawn = {row["record_id"] for row in together}
        single = [row for row in rows if row["record_id"] not in drawn]
    for row in single:
        record_id = row["record_id"]
        kind = "selected_" if record_id in selected else ""
        artist = ax.scatter(row[keys[0]], row[keys[1]], s=factor(row) * mark[kind + "size"],
                            marker=mark["marker"], c=[color_of(record_id)],
                            alpha=mark[kind + "alpha"],
                            edgecolors=(special.get(record_id, {}) if kind else {}).get(
                                "edgecolor", mark[kind + "edgecolor"]),
                            linewidths=mark[kind + "linewidth"], zorder=5 if kind else 4,
                            clip_on=mark["clip_on"], **transform)
        if record_id in undefined:
            mark_undefined(artist, artist.get_facecolor(), style)
        points[artist] = record_id
    return points, batches


def label_placement(record_id, color, style):
    """Return offset, alignment and color of the ID written beside a selected record."""
    look = style["markers"]["selected_by_id"].get(record_id, {})
    offset = look.get("label_offset", style["text"]["selected_id_offset"])
    return {"xytext": tuple(offset), "ha": "right" if offset[0] < 0 else "left",
            "color": look.get("edgecolor", color)}


def record_positions(fig, ax):
    """Return {record ID: (position, marker area)} for the markers drawn in one panel."""
    found = {}
    for batch in fig.dtpm_artists.get("batches", ()):
        if batch.axes is ax:
            found.update({record_id: (xy, size) for record_id, xy, size in
                          zip(batch.ids, batch.offsets(), batch.sizes)})
    for artist, record_id in fig.dtpm_artists["points"].items():
        if artist.axes is ax:
            found[record_id] = (np.asarray(artist.get_offsets())[0], artist.get_sizes()[0])
    return found
