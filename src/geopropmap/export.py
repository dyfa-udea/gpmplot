"""Repeatable figure files and figure cleanup after an error."""

from functools import wraps
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt


# Matplotlib otherwise writes the time and random element names into the files.
_NO_DATE = {"svg": {"Date": None}, "pdf": {"CreationDate": None}}


def save_figure(fig, path, **options):
    """Save a figure so that equal input gives an identical SVG, PDF or PNG file."""
    kind = Path(path).suffix.lower().lstrip(".")
    if kind in ("svg", "pdf"):
        options["metadata"] = {**_NO_DATE[kind], **(options.get("metadata") or {})}
    with mpl.rc_context({"svg.hashsalt": "geopropmap"}):
        fig.savefig(path, **options)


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
