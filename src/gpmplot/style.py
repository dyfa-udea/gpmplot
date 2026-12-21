"""Declarative visual settings for DTPM; geometric data are never restyled."""

import json
from collections.abc import Mapping
from copy import deepcopy
from numbers import Real
from pathlib import Path
from typing import Any

import matplotlib as mpl
import numpy as np
from matplotlib.legend import Legend
from matplotlib.text import Text

from .axis_scale import AXIS_NAMES, RATIO_AXIS_NAMES
from .types import StyleSource

DEFAULT_STYLE: dict[str, Any] = {
    "modes": {"hybrid_cmap": "viridis", "hybrid_unsupported_color": "#9aa5ad",
              "hybrid_colorbar_visible": True,
              "hybrid_colorbar_position": [.94, .25, .012, .46],
              "hybrid_colorbar_label": "Supplied probability (calibration declared)"},
    # TRPM and CMFM inherit every other block; these keys have no DTPM equivalent.
    "architectures": {
        "trpm_title": "TRPM  |  TRIPLE RHOMBUS PROPERTY MAP",
        "trpm_footer": ("Right axis: share of the group. Left axis: share of what is left without it; "
                        "open markers: nothing left. Original values by ID."),
        "ratio_subtitle": "Conditional ratios of transformed inputs",
        "ratio_title_position": [0, .83], "ratio_subtitle_position": [0, .755],
        "ratio_labels_visible": True,
        "ratio_labels": {"A": [None, None], "B": [None, None]},
        "ratio_label_form": "name",
        "ratio_label_offset": .17,
        "ratio_undefined_facecolor": "none", "ratio_undefined_linewidth": 1.4,
        "cmfm_title": "CMFM  |  COMPOSITION MATRIX–FACIES MAP",
        "cmfm_footer": ("Cells are supplied joint values and are never inferred from totals; "
                        "Σ marks row and column totals."),
        "matrix_region": [.17, .10, .64, .27], "matrix_columns": 2,
        "matrix_gap": [.06, .07], "matrix_max_panel_width": .42,
        "matrix_extra_row_height": 2.3, "matrix_aspect": "auto",
        "matrix_cmap": None, "matrix_zero_color": "white",
        "matrix_vmin": 0.0, "matrix_vmax": None,
        "matrix_annotate": True, "matrix_annotation_format": ".2f",
        "matrix_annotation_size": 7.5,
        "matrix_annotation_light_color": "white",
        "matrix_annotation_dark_color": "#203544",
        "matrix_contrast_threshold": .30,
        "matrix_totals_visible": True, "matrix_total_size": 6.5,
        "matrix_tick_size": 7, "matrix_tick_wrap": 12, "matrix_title_pad": 15,
        "matrix_cell_edgecolor": "#cbd6dd", "matrix_cell_linewidth": .6,
        "matrix_link_colors": ["#087e8b", "#d95d39", "#7955a4", "#a76c14", "#175c9b"],
        "matrix_link_linewidth": 2.0, "matrix_id_labels_visible": True,
        "matrix_id_label_halo_width": 2.5, "matrix_id_label_halo_color": "white",
        "matrix_colorbar_visible": True, "matrix_colorbar_label": None,
        "matrix_colorbar_position": [.80, .43, .014, .20],
        "matrix_colorbar_orientation": "vertical",
        "matrix_outside_label": " (outside response range)"},
    "canvas": {"facecolor": "white", "figsize": [10.8, 8.8],
               "axes_positions": [[.06, .085, .42, .43], [.52, .085, .42, .43],
                                  [.28, .43, .44, .46]],
               "panel_gap": None, "rc": {}},
    "frame": {"ink": "#203544", "grid": "#cbd6dd", "muted": "#5b6e79",
              "fills": ["#eef6f4", "#fff6e8", "#f3f0f8"],
              "fill_visibles": [True, True, True],
              "fill_alphas": [1.0, 1.0, 1.0],
              "fill_hatches": [None, None, None],
              "fill_hatch_colors": ["#203544", "#203544", "#203544"],
              "fill_hatch_linewidths": [1.0, 1.0, 1.0],
              "fill_zorders": [0, 0, 0],
              "outline_width": 1.35, "grid_visible": True,
              "grid_width": .55, "grid_alpha": 1.0, "grid_zorder": 1,
              "grid_linestyle": [0, [3, 3]], "grid_levels": [.2, .4, .6, .8],
              "triangle_xlim": [-.18, 1.18], "triangle_ylim": [-.16, 1.18],
              "diamond_xlim": [-1.02, 1.02], "diamond_ylim": [-.97, 1.01],
              "triangle_ticks": True, "diamond_ticks": True,
              "vertex_labels": True, "vertex_units_visible": False,
              "panel_titles": True,
              "response_labels": True,
              "triangle_tick_bottom_gap": .045,
              "triangle_tick_side_gap": .025,
              "triangle_vertex_offsets": [[-.035, -.095], [.035, -.095], [0, .080]],
              "response_tick_x_gap": .045, "response_tick_y_gap": .045,
              "response_heading_position": [0, .92],
              "response_subheading_position": [0, .825],
              "response_bounds_position": [0, .755],
              "response_1_label_position": [.91, .20],
              "response_2_label_position": [-.91, .20]},
    "text": {"fontfamily": None, "title": "DTPM  |  DUAL TERNARY PROPERTY MAP",
             "title_size": 15, "title_position": [.5, .965],
             "subtitle_size": 8, "subtitle_position": [.5, .939],
             "footer": ("Ternary positions show transformed shares; original values and "
                        "group magnitudes are in the ID-keyed table."),
             "footer_size": 7, "footer_position": [.5, .025],
             "axis_titles": {"A": [None, None, None], "B": [None, None, None],
                             "R": [None, None]},
             "heading_weight": "bold", "axis_weight": "bold", "selected_id_weight": "bold",
             "panel_title_size": 10, "panel_title_y": 1.11,
             "panel_subtitle": "Transformed share (%) · each vertex = 100%",
             "panel_subtitle_size": 7, "panel_subtitle_y": 1.035,
             "axis_size": 8, "tick_size": 6.5,
             "response_bounds_size": 6.7,
             "selected_id_size": 7.5, "selected_id_offset": [5, 5],
             "response_heading": "C  |  SUPPLIED RESPONSES",
             "response_subheading": "Independent values, rotated for display"},
    # null writes the automatic text, "" hides it and any other text replaces it.
    "captions": {"title": None, "subtitle": None, "note": None, "facies_note": None},
    "markers": {"size": 22, "marker": "o", "color": "#57798a",
                "edgecolor": "none", "linewidth": 0,
                "clip_on": False,
                "selected_size": 56,
                "selected_colors": ["#087e8b", "#d95d39", "#7955a4", "#a76c14", "#175c9b"],
                "alpha": .55, "selected_alpha": 1.0,
                "selected_edgecolor": "white", "selected_linewidth": .7,
                "selected_by_id": {}, "selected_legend": False,
                "hover_edgecolor": "#111111", "hover_linewidth": 1.8,
                "category_cmap": "tab10", "category_limit": 10,
                "auto_select_max": 10, "batch_threshold": 200,
                "panels": {"A": {}, "B": {}, "R": {}}},
    "density": {"cmap": "cividis", "edgecolor": "white",
                "affine_linewidth": .18, "hex_linewidth": 0,
                "auto_threshold": 40,
                "colorbar_position": [.39, .41, .22, .012],
                "colorbar_orientation": "horizontal",
                "colorbar_label": "Records / cell · shared scale",
                "colorbar_label_size": 7, "colorbar_tick_size": 6,
                "colorbar_tick_length": 2, "colorbar_all_ticks_max_span": 8,
                "colorbar_sparse_tick_count": 5},
    "target": {"visible": True, "color": "#b3261e", "fill_alpha": .10,
               "linewidth": 1.6, "linestyle": "--", "zorder": 3.5,
               "members_visible": True, "member_linewidth": 1.2, "member_zorder": 5.5,
               "legend_visible": True, "legend_label": "Target", "legend_size": 7,
               "legend_location": "center right", "legend_position": [-.42, .64],
               # "" omits each entry; {n} is the number of records it describes.
               "legend_title": "", "legend_member_label": "", "legend_other_label": "",
               "legend_frame": False},
    "legend": {"show": True, "location": "upper right", "anchor": [.965, .93],
               "frame": False, "font_size": 7, "title_size": 7,
               "marker_size": 5,
               # Border of every framed legend; null keeps the Matplotlib look.
               "frame_all": False, "border_color": None, "border_width": None,
               "border_square": False},
    # Common to every color bar. Gap, thickness and length in points.
    "colorbar": {"orientation": None, "placement": "panel",
                 "legend_gap": 12, "thickness": 9, "length": None},
    "facies": {"colors": ["#278568", "#bc6a45", "#7756a0", "#b79835"],
               "fill_visible": False, "fill_colors": [], "fill_alpha": 0.62,
               "fill_zorder": 0.4,
               "legend_title": "Facies", "legend_show": True,
               "transition_mix": .6, "transition_legend": True,
               "transition_label": "Near a threshold",
               "boundary_styles": {
                   name: {"visible": False, "color": "#9c562b",
                          "linewidth": 1.8, "linestyle": "-", "alpha": 1.0,
                          "zorder": 3, "capstyle": "butt"}
                   for name in ("R1", "R2")}},
    "facies_view": {"dim_alpha_factor": 0.12,
                    "active_alpha_factor": 1.0,
                    "inactive_zorder": 2.5, "active_zorder": 6,
                    "selector_visible": False,
                    "selector_position": [0.025, 0.62, 0.21, 0.25],
                    "selector_title": "Facies", "selector_all_label": "All",
                    "selector_facecolor": "white", "selector_edgecolor": "#9aa9af",
                    "selector_activecolor": "#26334f", "selector_textcolor": "#203544",
                    "selector_fontsize": 8,
                    "export_formats": ["png", "svg", "pdf"],
                    "export_dpi": 160, "include_empty": False,
                    "contact_sheet": True, "contact_columns": 2,
                    "contact_figsize": [16, 14], "contact_dpi": 160,
                    "contact_title_fontsize": 10,
                    "contact_title_color": "#203544",
                    "export_legend_title": "Active facies",
                    "export_active_legend_weight": "bold",
                    "export_legend_anchor_shift": [0.0, 0.0]},
    "reference_marker": {"marker": "*", "size": 180, "color": "#26334f",
                         "edgecolor": "white", "linewidth": 1.1,
                         "alpha": 1.0, "zorder": 8, "clip_on": False},
    "side_axes": {"tick_offset_px": 14, "title_offset_px": 48,
                  "inner_tick_offset_px": 12, "inner_title_offset_px": 35,
                  "title_tick_gap_px": 23,
                  "tick_fractions": [.2, .4, .6, .8],
                  "round_ticks": False,
                  "tick_rotation": True, "title_rotation": True,
                  "tick_size": 6.5, "title_size": 8,
                  "title_weight": "bold"},
    "bottom_texts": {"gap_from_axes_px": 22, "line_gap_px": 12,
                     "auto_crop": True, "pad_inches": 0.1},
    "top_texts": {"gap_from_diamond_px": 20, "line_gap_px": 8,
                  "auto_crop": True, "pad_inches": 0.1},
    "axis_autoscale": {name: {"enabled": False, "padding_fraction": .08}
                       for name in (*AXIS_NAMES, *RATIO_AXIS_NAMES)},
    "ternary_scale": {"share_label": "%", "transformed_label": "focal %",
                      "bounds_visible": True, "limits_label": "Limits:",
                      "tick_format": ".3g"},
    "magnitude": {"visible": True, "panels": "transformed",
                  "area_range": [.2, 3.2], "legend_visible": True,
                  "legend_fractions": [1/6, .5, 1], "legend_title": None,
                  "legend_size": 6.5,
                  "legend_positions": {"A": [.08, .80], "B": [.92, .80]},
                  "ratio_legend_positions": {"A": [-.50, .52], "B": [.50, .52]},
                  "empty_label": None, "empty_id_limit": 3},
    # Optional layers; each one is drawn only when plot receives its argument.
    "layers": {"legend_visible": True, "legend_size": 6.5,
               "legend_location": "center right", "legend_position": [-.74, .52],
               "proportional_legend_position": [-.74, .42],
               "legend_spacing": 1.0,
               "selected_marker_size": 7, "selected_marker_linewidth": 1.5},
    "crossing": {"upper": None, "area_range": [.25, 3.0],
                 "legend_fractions": [0, .5, 1], "legend_label": "Crossing",
                 "legend_format": ".2f", "legend_linewidth": .7,
                 "title_format": ".2f",
                 "marks_visible": False, "marks_threshold": .05,
                 "mark_above": "+", "mark_below": "−", "mark_size": 10,
                 "mark_position": [.38, -.28],
                 "marks_note": "{above} / {below}: cell above / below the value expected from "
                               "its totals by at least {threshold} % of the matrix total.",
                 "bounds_visible": False, "bounds_format": ".2f", "bounds_size": 5.5,
                 "bounds_offset": .30, "bounds_label": "[{low}–{high}]",
                 "bounds_note": "[low–high]: range that the totals alone allow."},
    "third_ratio": {"cmap": "viridis", "undefined_color": "#9aa5ad",
                    "colorbar_visible": True,
                    "colorbar_positions": {"A": [.10, .66, .025, .30],
                                           "B": [.875, .66, .025, .30]},
                    "label_size": 7, "tick_size": 6, "tick_length": 2},
    "color_value": {"cmap": "viridis", "undefined_color": "#9aa5ad",
                    "colorbar_visible": True,
                    "colorbar_position": [1.16, .30, .025, .30],
                    "label_size": 7, "tick_size": 6, "tick_length": 2},
    "outcome": {"visible": True, "size": 9, "min_records": 10, "few_color": "#8d989e",
                "box_color": "white", "box_alpha": .6, "box_pad": .2, "zorder": 6.5, "positions": {},
                "weight": "bold", "count_label": "{positive}/{n}",
                "legend_label": "x/n: {label} / reported\n(gray: n < {few})"},
    "paths": {"visible": True, "color": "#203544", "linewidth": 1.0, "alpha": .75,
              "arrowstyle": "-|>", "head_size": 8, "gap": 2.5, "curvature": 0.0,
              "zorder": 5.2, "legend_label": "Change between records",
              "legend_marker": ">", "legend_marker_size": 4},
    "export": {"formats": ["svg", "png", "pdf"], "dpi": 160,
               "bbox_inches": None, "transparent": False,
               "crop_to_content": False},
}


_FREE_LENGTH = {"grid_levels", "tick_fractions", "legend_fractions"}
_NULLABLE = {"title_tick_gap_px", "matrix_tick_wrap", "bbox_inches", "batch_threshold"}
_COLOR_KEYS = {"ink", "grid", "muted"}
_COLOR_LISTS = {"fills", "fill_hatch_colors", "selected_colors", "colors", "fill_colors",
                "matrix_link_colors"}
_NONNEGATIVE = ("width", "size", "alpha", "dpi", "_length")


def _is_number(value):
    """Accept finite real numbers, not booleans or text."""
    return isinstance(value, Real) and not isinstance(value, bool) and np.isfinite(value)


def _check_values(values, defaults, path):
    """Compare each setting with the kind of its default and name it if invalid."""
    for key, value in values.items():
        name, default = f"{path}.{key}", defaults.get(key)
        if key == "rc" or (value is None and (default is None or key in _NULLABLE)):
            continue
        if isinstance(default, Mapping):
            if not isinstance(value, Mapping):
                raise ValueError(f"{name} must be a mapping")
            _check_values(value, default, name)
        elif isinstance(default, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{name} must be boolean")
        elif _is_number(default):
            if not _is_number(value):
                raise ValueError(f"{name} must be a finite number")
            if value < 0 and any(word in key for word in _NONNEGATIVE):
                raise ValueError(f"{name} must be nonnegative")
            if key.endswith("alpha") and value > 1:
                raise ValueError(f"{name} must be between 0 and 1")
        elif key.endswith("color") or key in _COLOR_KEYS:
            if not mpl.colors.is_color_like(value):
                raise ValueError(f"{name} must be a Matplotlib color")
        elif key in _COLOR_LISTS:
            if (not isinstance(value, (list, tuple)) or len(value) < (3 if key.startswith("fill") and
                    default else 0) or not all(mpl.colors.is_color_like(v) for v in value)):
                raise ValueError(f"{name} must be a list of Matplotlib colors")
        elif isinstance(default, str) and not isinstance(value, (str, tuple, list, Mapping)):
            raise ValueError(f"{name} has an invalid type: {type(value).__name__}")
        elif isinstance(default, (list, tuple)) and default:
            kind = (_is_number if all(_is_number(v) for v in default) else
                    (lambda v: isinstance(v, bool)) if all(isinstance(v, bool) for v in default)
                    else None)
            if kind is not None and (
                    not isinstance(value, (list, tuple, np.ndarray)) or
                    not all(kind(v) for v in value) or
                    (key not in _FREE_LENGTH and len(value) != len(default))):
                raise ValueError(f"{name} must match the form of its default, {default}")
            if key in ("grid_levels", "tick_fractions") and any(not 0 <= v <= 1 for v in value):
                raise ValueError(f"{name} must lie between 0 and 1")


def _check_architectures(a):
    """Validate the TRPM and CMFM settings that have no DTPM equivalent."""
    def numbers(key, count, positive=()):
        """Require a fixed number of finite values, some strictly positive."""
        value = a[key] if count > 1 else [a[key]]
        if (not isinstance(value, (list, tuple)) or len(value) != count or
                not all(isinstance(v, (int, float)) and np.isfinite(v) for v in value) or
                any(value[i] <= 0 for i in positive)):
            raise ValueError(f"architectures.{key} must contain {count} valid finite number(s)")
    for key in ("ratio_title_position", "ratio_subtitle_position"):
        numbers(key, 2)
    for key in ("matrix_region", "matrix_colorbar_position"):
        numbers(key, 4, (2, 3))
    numbers("matrix_gap", 2)
    if min(a["matrix_gap"]) < 0:
        raise ValueError("architectures.matrix_gap must be nonnegative")
    for key in ("matrix_max_panel_width", "matrix_annotation_size", "matrix_total_size",
                "matrix_tick_size"):
        numbers(key, 1, (0,))
    for key in ("ratio_label_offset", "ratio_undefined_linewidth", "matrix_extra_row_height",
                "matrix_contrast_threshold", "matrix_title_pad", "matrix_cell_linewidth",
                "matrix_link_linewidth", "matrix_id_label_halo_width"):
        numbers(key, 1)
        if a[key] < 0:
            raise ValueError(f"architectures.{key} must be nonnegative")
    numbers("matrix_vmin", 1)
    if a["matrix_vmax"] is not None:
        numbers("matrix_vmax", 1)
        if a["matrix_vmax"] <= a["matrix_vmin"]:
            raise ValueError("architectures matrix color limits must be finite and increasing")
    if type(a["matrix_columns"]) is not int or a["matrix_columns"] < 1:
        raise ValueError("architectures.matrix_columns must be a positive integer")
    if a["matrix_tick_wrap"] is not None and (type(a["matrix_tick_wrap"]) is not int or
                                              a["matrix_tick_wrap"] < 1):
        raise ValueError("architectures.matrix_tick_wrap must be a positive integer or null")
    for key in ("ratio_labels_visible", "matrix_annotate", "matrix_totals_visible",
                "matrix_id_labels_visible", "matrix_colorbar_visible"):
        if not isinstance(a[key], bool):
            raise ValueError(f"architectures.{key} must be boolean")
    labels = a["ratio_labels"]
    if (not isinstance(labels, Mapping) or set(labels) != {"A", "B"} or
            any(not isinstance(pair, (list, tuple)) or len(pair) != 2 or
                any(v is not None and not isinstance(v, str) for v in pair)
                for pair in labels.values())):
        raise ValueError("architectures.ratio_labels must map A and B to [u, v] strings or nulls")
    for key in ("ratio_undefined_facecolor", "matrix_zero_color", "matrix_annotation_light_color",
                "matrix_annotation_dark_color", "matrix_cell_edgecolor",
                "matrix_id_label_halo_color"):
        if not mpl.colors.is_color_like(a[key]):
            raise ValueError(f"architectures.{key} must be a Matplotlib color")
    if not a["matrix_link_colors"] or any(not mpl.colors.is_color_like(v)
                                          for v in a["matrix_link_colors"]):
        raise ValueError("architectures.matrix_link_colors must contain Matplotlib colors")
    if a["matrix_aspect"] not in ("auto", "equal"):
        raise ValueError("architectures.matrix_aspect must be auto or equal")
    if a["matrix_colorbar_orientation"] not in ("horizontal", "vertical"):
        raise ValueError("architectures.matrix_colorbar_orientation must be horizontal or vertical")
    try:
        float(format(.5, a["matrix_annotation_format"]))
    except (TypeError, ValueError) as exc:
        raise ValueError("architectures.matrix_annotation_format must be a numeric format") from exc
    if a["matrix_cmap"] is not None:
        try:
            mpl.colormaps.get_cmap(a["matrix_cmap"])
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError("architectures.matrix_cmap must name a Matplotlib colormap") from exc


def _check_input_scales(scale, magnitude):
    """Validate share labels and marker-area settings."""
    if any(not isinstance(scale[key], str) or not scale[key]
           for key in ("share_label", "transformed_label")):
        raise ValueError("ternary_scale labels must be nonempty strings")
    try:
        float(format(12.5, scale["tick_format"]))
    except (TypeError, ValueError) as exc:
        raise ValueError("ternary_scale.tick_format must be a numeric format") from exc
    for block, name, keys in ((scale, "ternary_scale", ("bounds_visible",)),
                              (magnitude, "magnitude", ("visible", "legend_visible"))):
        for key in keys:
            if not isinstance(block[key], bool):
                raise ValueError(f"{name}.{key} must be boolean")
    panels = magnitude["panels"]
    if panels != "transformed" and (not isinstance(panels, (list, tuple)) or
                                    set(panels) - {"A", "B"}):
        raise ValueError("magnitude.panels must be 'transformed' or a list with A and B")
    area = magnitude["area_range"]
    if len(area) != 2 or not np.isfinite(area).all() or not 0 < area[0] <= area[1]:
        raise ValueError("magnitude.area_range must contain two increasing positive factors")
    fractions = magnitude["legend_fractions"]
    if not len(fractions) or any(not 0 <= value <= 1 for value in fractions):
        raise ValueError("magnitude.legend_fractions must lie between 0 and 1")
    if not np.isfinite(magnitude["legend_size"]) or magnitude["legend_size"] <= 0:
        raise ValueError("magnitude.legend_size must be positive")
    for key in ("legend_title", "empty_label"):
        if magnitude[key] is not None and not isinstance(magnitude[key], str):
            raise ValueError(f"magnitude.{key} must be a string or null")
    if type(magnitude["empty_id_limit"]) is not int or magnitude["empty_id_limit"] < 0:
        raise ValueError("magnitude.empty_id_limit must be a nonnegative integer")
    for key in ("legend_positions", "ratio_legend_positions"):
        value = magnitude[key]
        if (not isinstance(value, Mapping) or set(value) != {"A", "B"} or
                any(len(pair) != 2 or not np.isfinite(pair).all() for pair in value.values())):
            raise ValueError(f"magnitude.{key} must map A and B to finite [x, y] pairs")


def _check_target(target, markers):
    """Validate the target appearance and the limit for batched markers."""
    try:
        mpl.lines.Line2D([], [], linestyle=target["linestyle"])
    except (TypeError, ValueError) as exc:
        raise ValueError("target.linestyle must be a valid Matplotlib linestyle") from exc
    if not isinstance(target["legend_label"], str) or not target["legend_label"]:
        raise ValueError("target.legend_label must be a nonempty string")
    if target["legend_location"] not in Legend.codes:
        raise ValueError("target.legend_location must be a Matplotlib legend location")
    for record_id, look in markers["selected_by_id"].items():
        if not isinstance(look, Mapping) or set(look) - {"edgecolor", "label_offset"}:
            raise ValueError("markers.selected_by_id accepts edgecolor and label_offset for each ID")
        offset = look.get("label_offset", [0, 0])
        if ("edgecolor" in look and not mpl.colors.is_color_like(look["edgecolor"])) or \
                not isinstance(offset, (list, tuple)) or len(offset) != 2 or \
                not all(map(_is_number, offset)):
            raise ValueError(f"markers.selected_by_id has an invalid value for {record_id}")
    limit = markers["batch_threshold"]
    if limit is not None and (type(limit) is not int or limit < 0):
        raise ValueError("markers.batch_threshold must be a nonnegative integer or null")


_TEMPLATES = {("crossing", "marks_note"): ("above", "below", "threshold"),
              ("crossing", "bounds_label"): ("low", "high"),
              ("outcome", "count_label"): ("positive", "n"),
              ("outcome", "legend_label"): ("label", "few"),
              ("target", "legend_member_label"): ("n",),
              ("target", "legend_other_label"): ("n",),
              ("captions", "title"): ("case", "n_records"),
              ("captions", "subtitle"): ("case", "n_records")}


def _check_texts(result):
    """Validate replaceable texts, the fields of their templates and font weights."""
    for (block, key), fields in _TEMPLATES.items():
        if result[block][key] is None:
            continue
        try:
            result[block][key].format(**dict.fromkeys(fields, "0"))
        except (AttributeError, KeyError, IndexError, ValueError) as exc:
            raise ValueError(f"{block}.{key} must be text that uses only the fields "
                             f"{', '.join('{' + field + '}' for field in fields)}") from exc
    for key, value in result["captions"].items():
        if value is not None and not isinstance(value, str):
            raise ValueError(f"captions.{key} must be a string or null")
    counts = {name: len(names) for name, names in DEFAULT_STYLE["text"]["axis_titles"].items()}
    for panel, names in result["text"]["axis_titles"].items():
        if (panel not in counts or not isinstance(names, (list, tuple)) or
                len(names) != counts[panel] or
                any(name is not None and not isinstance(name, str) for name in names)):
            raise ValueError("text.axis_titles must map A and B to three strings or nulls, "
                             "and R to two")
    for block, key in (("text", "heading_weight"), ("text", "axis_weight"),
                       ("text", "selected_id_weight"), ("outcome", "weight")):
        try:
            mpl.font_manager.FontProperties(weight=result[block][key])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{block}.{key} must be a Matplotlib font weight") from exc
    try:
        mpl.markers.MarkerStyle(result["paths"]["legend_marker"])
    except (TypeError, ValueError) as exc:
        raise ValueError("paths.legend_marker must be a valid Matplotlib marker") from exc


def axis_titles(style, panel, defaults):
    """Return the axis titles of one panel; names in ``text.axis_titles`` win."""
    own = style["text"]["axis_titles"].get(panel) or [None] * len(defaults)
    return [default if name is None else name for name, default in zip(own, defaults, strict=True)]


def caption(style, key, default, **fields):
    """Return the text of one caption: automatic, replaced, or empty when hidden."""
    value = style["captions"][key]
    return default if value is None else value.format(**fields) if fields else value


def _check_layers(result):
    """Validate the settings of the optional layers."""
    crossing = result["crossing"]
    area, upper = crossing["area_range"], crossing["upper"]
    if not 0 < area[0] <= area[1]:
        raise ValueError("crossing.area_range must contain two increasing positive factors")
    if upper is not None and (not _is_number(upper) or not 0 < upper <= 1):
        raise ValueError("crossing.upper must be null or a number above 0 and up to 1")
    if any(not 0 <= value <= 1 for value in crossing["legend_fractions"]):
        raise ValueError("crossing.legend_fractions must lie between 0 and 1")
    if not 0 < crossing["marks_threshold"] < 1:
        raise ValueError("crossing.marks_threshold must be a share of the total between 0 and 1")
    for key in ("title_format", "bounds_format", "legend_format"):
        try:
            float(format(.5, crossing[key]))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"crossing.{key} must be a numeric format") from exc
    if not 0 <= result["facies"]["transition_mix"] <= 1:
        raise ValueError("facies.transition_mix must be between 0 and 1")
    if result["architectures"]["ratio_label_form"] not in ("name", "formula"):
        raise ValueError("architectures.ratio_label_form must be name or formula")
    if result["layers"]["legend_location"] not in Legend.codes:
        raise ValueError("layers.legend_location must be a Matplotlib legend location")
    ratio = result["third_ratio"]
    for block in ("third_ratio", "color_value"):
        try:
            mpl.colormaps.get_cmap(result[block]["cmap"])
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"{block}.cmap must name a Matplotlib colormap") from exc
    if set(ratio["colorbar_positions"]) != {"A", "B"}:
        raise ValueError("third_ratio.colorbar_positions must map A and B to [x, y, w, h]")
    few = result["outcome"]["min_records"]
    if type(few) is not int or few < 0:
        raise ValueError("outcome.min_records must be a nonnegative integer")
    if any(not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(map(_is_number, pair))
           for pair in result["outcome"]["positions"].values()):
        raise ValueError("outcome.positions must map facies labels to two response values")
    if result["paths"]["arrowstyle"].split(",")[0] not in mpl.patches.ArrowStyle.get_styles():
        raise ValueError("paths.arrowstyle must be a Matplotlib arrow style")


def resolve_style(style: StyleSource = None) -> dict:
    """Return a validated copy of defaults with a strict partial override.

    ``style`` is a nested mapping or a JSON file. Unknown keys are rejected,
    preventing a misspelled setting from silently changing a publication plot.
    """
    if isinstance(style, (str, Path)):
        style = json.loads(Path(style).read_text(encoding="utf-8"))
    if style is None:
        style = {}
    if not isinstance(style, Mapping):
        raise ValueError("style must be a mapping or JSON file path")
    result = deepcopy(DEFAULT_STYLE)
    for section, changes in style.items():
        if section not in result or not isinstance(changes, Mapping):
            raise ValueError(f"Unknown or invalid style section: {section}")
        for key, value in changes.items():
            if key not in result[section]:
                raise ValueError(f"Unknown style parameter: {section}.{key}")
            if section == "markers" and key == "panels":
                if not isinstance(value, Mapping):
                    raise ValueError("markers.panels must be a mapping")
                allowed = {"size", "marker", "color", "edgecolor", "linewidth", "alpha",
                           "clip_on",
                           "selected_size", "selected_colors", "selected_alpha",
                           "selected_edgecolor", "selected_linewidth",
                           "hover_edgecolor", "hover_linewidth", "category_cmap"}
                for panel, overrides in value.items():
                    if panel not in ("A", "B", "R") or not isinstance(overrides, Mapping):
                        raise ValueError(f"Unknown or invalid marker panel: {panel}")
                    for field, field_value in overrides.items():
                        if field not in allowed:
                            raise ValueError(f"Unknown marker panel parameter: {panel}.{field}")
                        result[section][key][panel][field] = deepcopy(field_value)
            elif section == "axis_autoscale":
                if not isinstance(value, Mapping):
                    raise ValueError(f"axis_autoscale.{key} must be a mapping")
                for field, field_value in value.items():
                    if field not in result[section][key]:
                        raise ValueError(f"Unknown style parameter: {section}.{key}.{field}")
                    result[section][key][field] = deepcopy(field_value)
            elif section == "facies" and key == "boundary_styles":
                if not isinstance(value, Mapping):
                    raise ValueError("facies.boundary_styles must be a mapping")
                for axis_name, overrides in value.items():
                    if axis_name not in ("R1", "R2") or not isinstance(overrides, Mapping):
                        raise ValueError(f"Unknown facies boundary axis: {axis_name}")
                    for field, field_value in overrides.items():
                        if field not in result[section][key][axis_name]:
                            raise ValueError(f"Unknown facies boundary parameter: {axis_name}.{field}")
                        result[section][key][axis_name][field] = deepcopy(field_value)
            else:
                result[section][key] = deepcopy(value)
    side_changes = style.get("side_axes", {})
    if ("title_offset_px" in side_changes or "inner_title_offset_px" in side_changes) and \
            "title_tick_gap_px" not in side_changes:
        result["side_axes"]["title_tick_gap_px"] = None
    for section, values in result.items():
        _check_values(values, DEFAULT_STYLE[section], section)
        if section == "markers":
            for panel, overrides in values["panels"].items():
                _check_values(overrides, DEFAULT_STYLE["markers"], f"markers.panels.{panel}")
    _check_input_scales(result["ternary_scale"], result["magnitude"])
    _check_target(result["target"], result["markers"])
    _check_layers(result)
    _check_texts(result)
    canvas = result["canvas"]
    if len(canvas["figsize"]) != 2 or any(not np.isfinite(float(v)) or float(v) <= 0
                                            for v in canvas["figsize"]):
        raise ValueError("canvas.figsize must contain two positive dimensions in inches")
    if len(canvas["axes_positions"]) != 3 or any(len(p) != 4 or
            not all(np.isfinite(float(v)) for v in p) or p[2] <= 0 or p[3] <= 0
            for p in canvas["axes_positions"]):
        raise ValueError("canvas.axes_positions must contain three [x,y,w,h] rectangles")
    if canvas["panel_gap"] is not None and (not np.isfinite(canvas["panel_gap"]) or
                                             not 0 <= canvas["panel_gap"] <= 1):
        raise ValueError("canvas.panel_gap must be between 0 and 1")
    for key in ("grid_levels",):
        if any(not np.isfinite(float(v)) or not 0 < float(v) < 1
               for v in result["frame"][key]):
            raise ValueError(f"frame.{key} values must lie strictly between 0 and 1")
    frame = result["frame"]
    if not isinstance(frame["vertex_units_visible"], bool):
        raise ValueError("frame.vertex_units_visible must be boolean")
    if not isinstance(frame["grid_visible"], bool):
        raise ValueError("frame.grid_visible must be boolean")
    if not mpl.colors.is_color_like(frame["grid"]):
        raise ValueError("frame.grid must be a Matplotlib color")
    if not np.isfinite(frame["grid_width"]) or frame["grid_width"] < 0:
        raise ValueError("frame.grid_width must be nonnegative and finite")
    if not np.isfinite(frame["grid_alpha"]) or not 0 <= frame["grid_alpha"] <= 1:
        raise ValueError("frame.grid_alpha must be between 0 and 1")
    if not np.isfinite(frame["grid_zorder"]):
        raise ValueError("frame.grid_zorder must be finite")
    if len(result["frame"]["fills"]) != 3 or any(not mpl.colors.is_color_like(v)
                                                   for v in result["frame"]["fills"]):
        raise ValueError("frame.fills must contain three Matplotlib colors")
    mode_style = result["modes"]
    try:
        mpl.colormaps.get_cmap(mode_style["hybrid_cmap"])
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError("modes.hybrid_cmap must name a Matplotlib colormap") from exc
    if not mpl.colors.is_color_like(mode_style["hybrid_unsupported_color"]):
        raise ValueError("modes.hybrid_unsupported_color must be a Matplotlib color")
    if not isinstance(mode_style["hybrid_colorbar_visible"], bool):
        raise ValueError("modes.hybrid_colorbar_visible must be boolean")
    position = mode_style["hybrid_colorbar_position"]
    if (len(position) != 4 or not all(np.isfinite(v) for v in position)
            or position[2] <= 0 or position[3] <= 0):
        raise ValueError("modes.hybrid_colorbar_position must be [x,y,width,height]")
    if not isinstance(mode_style["hybrid_colorbar_label"], str):
        raise ValueError("modes.hybrid_colorbar_label must be a string")
    _check_architectures(result["architectures"])
    for key in ("fill_visibles", "fill_alphas", "fill_hatches",
                "fill_hatch_colors", "fill_hatch_linewidths", "fill_zorders"):
        if not isinstance(frame[key], (list, tuple)) or len(frame[key]) != 3:
            raise ValueError(f"frame.{key} must have three values (A, B, diamond)")
    if any(not isinstance(v, bool) for v in frame["fill_visibles"]):
        raise ValueError("frame.fill_visibles must contain booleans")
    if any(not np.isfinite(v) or not 0 <= v <= 1 for v in frame["fill_alphas"]):
        raise ValueError("frame.fill_alphas values must be in [0, 1]")
    if any(v is not None and not isinstance(v, str) for v in frame["fill_hatches"]):
        raise ValueError("frame.fill_hatches values must be hatch strings or null")
    if any(not mpl.colors.is_color_like(v) for v in frame["fill_hatch_colors"]):
        raise ValueError("frame.fill_hatch_colors must contain Matplotlib colors")
    if any(not np.isfinite(v) or v < 0 for v in frame["fill_hatch_linewidths"]):
        raise ValueError("frame.fill_hatch_linewidths must be nonnegative and finite")
    if any(not np.isfinite(v) for v in frame["fill_zorders"]):
        raise ValueError("frame.fill_zorders must be finite")
    for panel in (None, "A", "B", "R"):
        marks = marker_style(result, panel)
        prefix = "markers" if panel is None else f"markers.panels.{panel}"
        if not marks["selected_colors"] or any(
                not mpl.colors.is_color_like(v) for v in marks["selected_colors"]):
            raise ValueError(f"{prefix}.selected_colors must contain Matplotlib colors")
        try:
            mpl.markers.MarkerStyle(marks["marker"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{prefix}.marker must be a valid Matplotlib marker") from exc
        for key in ("color", "edgecolor", "selected_edgecolor", "hover_edgecolor"):
            if not mpl.colors.is_color_like(marks[key]):
                raise ValueError(f"{prefix}.{key} must be a Matplotlib color")
        for key in ("size", "selected_size"):
            if not np.isfinite(marks[key]) or marks[key] <= 0:
                raise ValueError(f"{prefix}.{key} must be positive and finite")
        for key in ("linewidth", "selected_linewidth", "hover_linewidth"):
            if not np.isfinite(marks[key]) or marks[key] < 0:
                raise ValueError(f"{prefix}.{key} must be nonnegative and finite")
        for key in ("alpha", "selected_alpha"):
            if not np.isfinite(marks[key]) or not 0 <= marks[key] <= 1:
                raise ValueError(f"{prefix}.{key} must be between 0 and 1")
        if not isinstance(marks["clip_on"], bool):
            raise ValueError(f"{prefix}.clip_on must be boolean")
        try:
            mpl.colormaps.get_cmap(marks["category_cmap"])
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"{prefix}.category_cmap must be a Matplotlib colormap") from exc
    if result["density"]["colorbar_orientation"] not in ("horizontal", "vertical"):
        raise ValueError("density.colorbar_orientation must be horizontal or vertical")
    facies = result["facies"]
    if (not isinstance(facies["colors"], (list, tuple)) or
            not facies["colors"] or
            any(not mpl.colors.is_color_like(color) for color in facies["colors"])):
        raise ValueError("facies.colors must contain Matplotlib colors")
    if not isinstance(facies["fill_visible"], bool):
        raise ValueError("facies.fill_visible must be boolean")
    if (not isinstance(facies["fill_colors"], (list, tuple)) or
            any(not mpl.colors.is_color_like(color) for color in facies["fill_colors"])):
        raise ValueError("facies.fill_colors must contain Matplotlib colors")
    if not np.isfinite(facies["fill_alpha"]) or not 0 <= facies["fill_alpha"] <= 1:
        raise ValueError("facies.fill_alpha must be in [0,1]")
    if not np.isfinite(facies["fill_zorder"]):
        raise ValueError("facies.fill_zorder must be finite")
    if not isinstance(facies["legend_title"], str):
        raise ValueError("facies.legend_title must be a string")
    if not isinstance(facies["legend_show"], bool):
        raise ValueError("facies.legend_show must be boolean")
    for axis_name, boundary in facies["boundary_styles"].items():
        prefix = f"facies.boundary_styles.{axis_name}"
        if not isinstance(boundary["visible"], bool):
            raise ValueError(f"{prefix}.visible must be boolean")
        if not mpl.colors.is_color_like(boundary["color"]):
            raise ValueError(f"{prefix}.color must be a Matplotlib color")
        if not np.isfinite(boundary["linewidth"]) or boundary["linewidth"] < 0:
            raise ValueError(f"{prefix}.linewidth must be nonnegative and finite")
        if not isinstance(boundary["linestyle"], str):
            raise ValueError(f"{prefix}.linestyle must be a Matplotlib linestyle string")
        try:
            # Any string is tried here: Matplotlib itself rejects an unknown linestyle.
            mpl.lines.Line2D([], [], linestyle=boundary["linestyle"])  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{prefix}.linestyle must be a valid Matplotlib linestyle") from exc
        if not np.isfinite(boundary["alpha"]) or not 0 <= boundary["alpha"] <= 1:
            raise ValueError(f"{prefix}.alpha must be in [0,1]")
        if not np.isfinite(boundary["zorder"]):
            raise ValueError(f"{prefix}.zorder must be finite")
        if boundary["capstyle"] not in ("butt", "projecting", "round"):
            raise ValueError(f"{prefix}.capstyle must be butt, projecting or round")
    view = result["facies_view"]
    for key in ("dim_alpha_factor", "active_alpha_factor"):
        if not np.isfinite(view[key]) or not 0 <= view[key] <= 1:
            raise ValueError(f"facies_view.{key} must be in [0,1]")
    for key in ("inactive_zorder", "active_zorder", "selector_fontsize",
                "export_dpi", "contact_dpi", "contact_title_fontsize"):
        if not np.isfinite(view[key]) or view[key] <= 0:
            raise ValueError(f"facies_view.{key} must be positive and finite")
    for key in ("selector_visible", "include_empty", "contact_sheet"):
        if not isinstance(view[key], bool):
            raise ValueError(f"facies_view.{key} must be boolean")
    if (len(view["selector_position"]) != 4 or
            not all(np.isfinite(v) for v in view["selector_position"]) or
            view["selector_position"][2] <= 0 or view["selector_position"][3] <= 0):
        raise ValueError("facies_view.selector_position must be [x,y,width,height]")
    if (len(view["contact_figsize"]) != 2 or
            any(not np.isfinite(v) or v <= 0 for v in view["contact_figsize"])):
        raise ValueError("facies_view.contact_figsize must have two positive dimensions")
    if type(view["contact_columns"]) is not int or view["contact_columns"] < 1:
        raise ValueError("facies_view.contact_columns must be a positive integer")
    for key in ("selector_facecolor", "selector_edgecolor", "selector_activecolor",
                "selector_textcolor", "contact_title_color"):
        if not mpl.colors.is_color_like(view[key]):
            raise ValueError(f"facies_view.{key} must be a Matplotlib color")
    for key in ("selector_title", "selector_all_label"):
        if not isinstance(view[key], str) or not view[key]:
            raise ValueError(f"facies_view.{key} must be a nonempty string")
    if (not isinstance(view["export_legend_title"], str) or
            not isinstance(view["export_active_legend_weight"], str)):
        raise ValueError("facies_view export legend settings must be strings")
    try:
        mpl.font_manager.FontProperties(weight=view["export_active_legend_weight"])
    except (TypeError, ValueError) as exc:
        raise ValueError("facies_view.export_active_legend_weight must be valid") from exc
    if (len(view["export_legend_anchor_shift"]) != 2 or
            any(not np.isfinite(value) for value in view["export_legend_anchor_shift"])):
        raise ValueError("facies_view.export_legend_anchor_shift must contain two finite offsets")
    if (not isinstance(view["export_formats"], (list, tuple)) or
            not view["export_formats"] or
            any(fmt not in ("png", "svg", "pdf") for fmt in view["export_formats"])):
        raise ValueError("facies_view.export_formats must contain png, svg or pdf")
    if view["contact_sheet"] and "png" not in view["export_formats"]:
        raise ValueError("facies_view.contact_sheet requires png export")
    gap = result["side_axes"]["title_tick_gap_px"]
    if gap is not None and (not np.isfinite(gap) or gap < 0):
        raise ValueError("side_axes.title_tick_gap_px must be nonnegative and finite")
    for key in ("gap_from_axes_px", "line_gap_px", "pad_inches"):
        value = result["bottom_texts"][key]
        if not np.isfinite(value) or value < 0:
            raise ValueError(f"bottom_texts.{key} must be nonnegative and finite")
    for key in ("gap_from_diamond_px", "line_gap_px", "pad_inches"):
        value = result["top_texts"][key]
        if not np.isfinite(value) or value < 0:
            raise ValueError(f"top_texts.{key} must be nonnegative and finite")
    for name, spec in result["axis_autoscale"].items():
        if not isinstance(spec["enabled"], bool):
            raise ValueError(f"axis_autoscale.{name}.enabled must be boolean")
        pad = spec["padding_fraction"]
        if not np.isfinite(pad) or not 0 < pad <= 1:
            raise ValueError(f"axis_autoscale.{name}.padding_fraction must be in (0, 1]")
    bars = result["colorbar"]
    if bars["orientation"] not in (None, "horizontal", "vertical"):
        raise ValueError("colorbar.orientation must be horizontal, vertical or null")
    if bars["placement"] not in ("panel", "legend"):
        raise ValueError("colorbar.placement must be panel or legend")
    for name, value, low in (("colorbar.legend_gap", bars["legend_gap"], 0),
                             ("colorbar.thickness", bars["thickness"], 1),
                             ("colorbar.length", bars["length"], 1),
                             ("legend.border_width", result["legend"]["border_width"], 0)):
        if value is not None and (not _is_number(value) or value < low):
            raise ValueError(f"{name} must be a number of points, at least {low}")
    if not result["export"]["formats"] or any(
            fmt not in ("png", "svg", "pdf", "eps", "ps") for fmt in result["export"]["formats"]):
        raise ValueError("export.formats contains an unsupported format")
    line_style = result["frame"]["grid_linestyle"]
    if isinstance(line_style, list):
        if len(line_style) != 2 or not isinstance(line_style[1], (list, tuple)):
            raise ValueError("frame.grid_linestyle must be a Matplotlib linestyle or [offset, dashes]")
        result["frame"]["grid_linestyle"] = (line_style[0], tuple(line_style[1]))
    try:
        mpl.lines.Line2D([], [], linestyle=result["frame"]["grid_linestyle"])
    except (TypeError, ValueError) as exc:
        raise ValueError("frame.grid_linestyle must be a valid Matplotlib linestyle") from exc
    for key, value in canvas["rc"].items():
        if key not in mpl.rcParams:
            raise ValueError(f"Unknown Matplotlib rcParam: {key}")
        mpl.rcParams.validate[key](value)
    return result


def marker_style(style, panel=None):
    """Resolve one panel's marker appearance over the shared marker defaults."""
    base = {key: value for key, value in style["markers"].items() if key != "panels"}
    if panel is not None:
        base.update(style["markers"]["panels"][panel])
    return base


def apply_fontfamily(fig, style):
    """Apply the chosen font to every text artist without changing global rcParams."""
    family = style["text"]["fontfamily"]
    if family is not None:
        for artist in fig.findobj(match=Text):
            artist.set_fontfamily(family)
