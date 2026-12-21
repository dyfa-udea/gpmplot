"""Display geometry of the two TRPM conditional-ratio rhombi.

TRPM shares the DTPM drawing path in ``plotting.py``; this module only supplies
the positions, the display range and the frame of its two lower panels.
"""

import numpy as np

from .axis_scale import apply_axis_autoscale, linear_grid_levels
from .diagram_style import ternary_axis_title
from .encoding import encode_inputs
from .geometry import response_to_diamond

PANELS = ("A", "B")


def ratio_label_text(specs, style, panel):
    """Return the two axis titles: short names, or formulas; explicit overrides win."""
    settings = style["architectures"]
    override = settings["ratio_labels"][panel]
    first, second, third = (spec.display_name for spec in specs)
    default = (tuple(ternary_axis_title(spec, specs, style) for spec in specs[:2])
               if settings["ratio_label_form"] == "name" else
               (f"{first} / group total (%)", f"{second} / ({second} + {third}) (%)"))
    return tuple(default[i] if override[i] is None else override[i] for i in (0, 1))


def fit_ratio_focus(ratios, undefined, axis_settings):
    """Fit independent linear display bounds to u and v; v ignores undefined rows."""
    values = np.asarray(ratios, dtype=float)
    flags = np.asarray(undefined, dtype=bool)
    bounds, observed, enabled = [], [], []
    for axis, setting in enumerate(axis_settings):
        column = values[:, axis]
        usable = column[np.isfinite(column) & (~flags if axis == 1 else True)]
        enabled.append(bool(setting["enabled"]))
        if not len(usable):
            bounds.append([0.0, 1.0])
            observed.append([None, None])
            continue
        low, high = float(usable.min()), float(usable.max())
        observed.append([low, high])
        if setting["enabled"]:
            # The floor keeps a constant ratio from producing a zero-width axis.
            pad = max(float(setting["padding_fraction"]) * (high - low), .005)
            bounds.append([max(0.0, low - pad), min(1.0, high + pad)])
        else:
            bounds.append([0.0, 1.0])
    return {"enabled": enabled, "bounds": bounds, "original_bounds": [[0.0, 1.0]] * 2,
            "observed": observed, "method": "independent_linear_bounds"}


def ratio_display_xy(ratios, undefined, bounds):
    """Map (u,v) to the rhombus; undefined v uses the axis midpoint as a sentinel."""
    uv = np.array(ratios, dtype=float)
    limits = np.asarray(bounds, dtype=float)
    uv[np.asarray(undefined, dtype=bool), 1] = limits[1].mean()
    xy = np.full_like(uv, np.nan)
    good = np.isfinite(uv).all(axis=1)
    if good.any():
        xy[good] = response_to_diamond(uv[good], limits)
    return xy


def apply_ratio_display(rows, config, settings):
    """Return display rows whose A/B positions are ratio coordinates, plus scales."""
    from .architectures import trpm_ratios
    off = {"enabled": False, "padding_fraction": .08}
    response_only = {name: (value if name.startswith("R") else off)
                     for name, value in settings.items()}
    displayed, fitted = apply_axis_autoscale(rows, config, response_only)
    x = np.asarray([[row[f"input_{j+1}_value"] for j in range(6)] for row in rows],
                   dtype=float).reshape(-1, 6)
    if len(x):
        encoded = encode_inputs(x, config.input_specs)
        ratios, undefined = trpm_ratios(encoded)
    else:
        ratios, undefined = np.empty((0, 2, 2)), np.empty((0, 2), dtype=bool)
    for group, panel in enumerate(PANELS):
        meta = fit_ratio_focus(ratios[:, group], undefined[:, group],
                               [settings[f"{panel}U"], settings[f"{panel}V"]])
        fitted[panel] = meta
        xy = ratio_display_xy(ratios[:, group], undefined[:, group], meta["bounds"])
        for i, row in enumerate(displayed):
            row[f"{panel}_x"], row[f"{panel}_y"] = xy[i]
            row[f"{panel}_u"] = float(ratios[i, group, 0])
            row[f"{panel}_v"] = (float("nan") if undefined[i, group]
                                 else float(ratios[i, group, 1]))
            row[f"{panel}_v_undefined"] = bool(undefined[i, group])
    return displayed, fitted


def draw_ratio_frame(ax, specs, title, bounds, *, fill, style, fill_index):
    """Draw one rhombus with percentage ticks and titles along its lower sides."""
    from .diagram_style import DIAMOND, _base, zip_levels
    frame, text, ratio = style["frame"], style["text"], style["architectures"]
    limits = np.asarray(bounds, dtype=float)
    _base(ax, DIAMOND, fill, style, fill_index)
    unit = np.array([[0, 1], [0, 1]])
    levels = [linear_grid_levels(*(100 * limits[k]), style, frame["grid_levels"]) for k in (0, 1)]
    for t, axis in zip_levels(levels):
        if frame["grid_visible"]:
            uv = np.array([[t, 0], [t, 1]] if axis == 0 else [[0, t], [1, t]])
            xy = response_to_diamond(uv, unit)
            ax.plot(xy[:, 0], xy[:, 1], color=frame["grid"], lw=frame["grid_width"],
                    linestyle=frame["grid_linestyle"], alpha=frame["grid_alpha"],
                    zorder=frame["grid_zorder"])
        if frame["diamond_ticks"]:
            xy = response_to_diamond(np.array([t, 0] if axis == 0 else [0, t], dtype=float), unit)
            value = 100 * (limits[axis, 0] + t * (limits[axis, 1] - limits[axis, 0]))
            sign = 1 if axis == 0 else -1
            ax.text(xy[0] + sign * frame["response_tick_x_gap"],
                    xy[1] - frame["response_tick_y_gap"], f"{value:.3g}",
                    color=frame["muted"], fontsize=text["tick_size"],
                    ha="left" if axis == 0 else "right", va="center")
    if ratio["ratio_labels_visible"]:
        labels = ratio_label_text(specs, style, PANELS[fill_index])
        offset = ratio["ratio_label_offset"]
        for axis, sign in ((0, 1), (1, -1)):
            middle = response_to_diamond(np.array([.5, 0.] if axis == 0 else [0., .5]), unit)
            ax.text(middle[0] + sign * offset, middle[1] - offset, labels[axis],
                    rotation=45 * sign, rotation_mode="anchor", ha="center", va="center",
                    fontsize=text["axis_size"], fontweight=text["axis_weight"], color=frame["ink"])
    if frame["panel_titles"]:
        ax.text(*ratio["ratio_title_position"], title, ha="center", va="bottom",
                fontsize=text["panel_title_size"], fontweight=text["heading_weight"], color=frame["ink"])
    if ratio["ratio_subtitle"]:
        ax.text(*ratio["ratio_subtitle_position"], ratio["ratio_subtitle"], ha="center",
                va="bottom", fontsize=text["panel_subtitle_size"], color=frame["muted"])
    ax.set_xlim(*frame["diamond_xlim"])
    ax.set_ylim(*frame["diamond_ylim"])


def mark_undefined(artist, color, style):
    """Show a record whose v is undefined (u = 100 %) as an open marker."""
    ratio = style["architectures"]
    artist.set_facecolor(ratio["ratio_undefined_facecolor"])
    artist.set_edgecolor(color)
    artist.set_linewidth(ratio["ratio_undefined_linewidth"])
