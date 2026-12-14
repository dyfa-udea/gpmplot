"""Repeatable figure files and figure cleanup after an error."""

from functools import wraps
from io import BytesIO
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
import numpy as np


# Matplotlib otherwise writes the time and random element names into the files.
_NO_DATE = {"svg": {"Date": None}, "pdf": {"CreationDate": None}}


def save_figure(fig, path, **options):
    """Save a figure so that equal input gives an identical SVG, PDF or PNG file."""
    kind = Path(path).suffix.lower().lstrip(".")
    if kind in ("svg", "pdf"):
        options["metadata"] = {**_NO_DATE[kind], **(options.get("metadata") or {})}
    with mpl.rc_context({"svg.hashsalt": "geopropmap"}):
        fig.savefig(path, **options)


def content_box(fig, pad_inches=.08, dpi=150):
    """Return the box, in inches, of what is really visible in a figure.

    The tight box of Matplotlib also counts hidden and empty artists, which leaves
    blank margins. Here the figure is drawn once and its background is cut away.
    """
    tight = fig.get_tightbbox(fig.canvas.get_renderer())
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=dpi, bbox_inches=tight)
    buffer.seek(0)
    pixels = plt.imread(buffer, format="png")
    back = np.array(mpl.colors.to_rgba(fig.get_facecolor()))
    rows, columns = np.nonzero(np.abs(pixels - back).max(axis=2) > .01)
    if not len(rows):
        return tight
    return Bbox([[tight.x0 + columns.min() / dpi - pad_inches,
                  tight.y1 - (rows.max() + 1) / dpi - pad_inches],
                 [tight.x0 + (columns.max() + 1) / dpi + pad_inches,
                  tight.y1 - rows.min() / dpi + pad_inches]])


def close_on_error(function):
    """Close the figures a call opened when that call fails."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        """Run the call and clean up only its own figures."""
        before = set(plt.get_fignums())
        try:
            return function(*args, **kwargs)
        except BaseException:
            for number in set(plt.get_fignums()) - before:
                plt.close(number)
            raise
    return wrapped
