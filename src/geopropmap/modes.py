"""Optional geometric and calibrated-probability display contracts."""

from collections.abc import Mapping

import matplotlib as mpl
import numpy as np

from .legends import bar_orientation


def prepare_mode(data, config, mode, hybrid):
    """Validate explicit G/H semantics before any renderer draws supplied values."""
    if mode not in ("P", "G", "H"):
        raise ValueError("mode must be P, G or H")
    if mode == "P":
        if hybrid is not None:
            raise ValueError("hybrid settings require mode H")
        return None
    if any(spec.kind not in ("descriptor", "geometric") for spec in config.responses):
        raise ValueError("G/H modes require two descriptor or geometric response specifications")
    if mode == "G":
        if hybrid is not None:
            raise ValueError("hybrid settings require mode H")
        return None
    if not isinstance(hybrid, Mapping) or set(hybrid) != {
        "probability_column", "support_column", "calibration_source"
    } or not all(isinstance(v, str) and v.strip() for v in hybrid.values()):
        raise ValueError("H requires probability_column, support_column and calibration_source")
    rows = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    by_id = {}
    for row in rows:
        try:
            record_id = str(row[config.id])
            probability = float(row[hybrid["probability_column"]])
            raw_support = row[hybrid["support_column"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid H-mode record: {exc}") from exc
        if not np.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("H-mode probabilities must be finite and in [0,1]")
        if raw_support in (True, "true", "True", "1", 1):
            support = True
        elif raw_support in (False, "false", "False", "0", 0):
            support = False
        else:
            raise ValueError("H-mode support must be a boolean")
        if record_id in by_id:
            raise ValueError("H-mode record IDs must be unique")
        by_id[record_id] = {"probability": probability, "supported": support}
    return by_id


def decorate_mode(fig, mode, hybrid, by_id):
    """Color only the response panel with supplied probabilities in H mode."""
    fig.dtpm_mode = mode
    if mode != "H":
        return
    settings = fig.dtpm_style["modes"]
    cmap = mpl.colormaps.get_cmap(settings["hybrid_cmap"])
    response_ax = fig.dtpm_artists["axes"][-1]
    colored = 0
    for artist, record_id in fig.dtpm_artists["points"].items():
        if artist.axes is not response_ax:
            continue
        info = by_id[record_id]
        artist.set_facecolor(cmap(info["probability"]) if info["supported"]
                             else settings["hybrid_unsupported_color"])
        colored += 1
    for batch in fig.dtpm_artists.get("batches", ()):
        if batch.axes is response_ax:
            batch.recolor({record_id: (cmap(by_id[record_id]["probability"])
                                       if by_id[record_id]["supported"]
                                       else settings["hybrid_unsupported_color"])
                           for record_id in batch.ids})
            colored += len(batch.ids)
    if colored != len(by_id):
        raise ValueError("H-mode response markers do not match the supplied IDs")
    if settings["hybrid_colorbar_visible"]:
        normalizer = mpl.colors.Normalize(0, 1)
        mappable = mpl.cm.ScalarMappable(norm=normalizer, cmap=cmap)
        colorbar = fig.colorbar(mappable,
                                cax=fig.add_axes(settings["hybrid_colorbar_position"]),
                                orientation=bar_orientation(fig.dtpm_style))
        colorbar.set_label(settings["hybrid_colorbar_label"])
        fig.dtpm_artists["hybrid_colorbar"] = colorbar
    fig.dtpm_hybrid_by_id = by_id
    fig.dtpm_hybrid_calibration_source = hybrid["calibration_source"]
