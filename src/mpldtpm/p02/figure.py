"""P02 example: proportional DTPM layout with optional linked mplcursors."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon
from matplotlib.transforms import Bbox
import numpy as np

from mpldtpm import (add_bottom_texts, add_reference_points, add_top_texts,
                     export_coordinates, export_facies_views, plot, resolve_style, validate)
from mpldtpm.axis_scale import AXIS_NAMES
from mpldtpm.export import save_figure
from mpldtpm.geometry import response_to_diamond
from mpldtpm.proportional import (label_responses, label_triangles, place_panels,
                                  place_response, ternary_note)
from mpldtpm.schema import Config, ResponseSpec, load_config
from mpldtpm.style import marker_style

CASE = Path(__file__).resolve().parent


def build_parser():
    """Describe the options of the P02 example."""
    parser = argparse.ArgumentParser(
        description="Reproduce the historical P02 observed-data figure and optional facies views.")
    add = parser.add_argument
    add("--show", action="store_true", help="Open interactive window with mplcursors")
    add("--ternary-backend", choices=("matplotlib", "mpltern"), default="matplotlib",
        help="Backend for both ternary panels")
    add("--scale", type=float, default=1.0, help="Proportional figure scale; default 1")
    add("--legend-side", choices=("left", "right"), default="right",
        help="Place the framed legend beside the diamond")
    add("--style", type=Path, default=CASE / "style_markers_by_panel.json",
        help="Core mpldtpm style JSON")
    add("--presentation", type=Path, default=CASE / "presentation.json",
        help="P02-specific labels, facies, legend and export JSON")
    add("--data", type=Path, default=CASE / "observed_data.csv",
        help="P02 observations with source run and six input columns")
    add("--facies", type=Path, help="Response facies JSON; defaults to bundled P02 rules")
    add("--reference-points", type=Path, default=CASE / "reference_points.json",
        help="JSON list of original-unit reference inputs and supplied responses")
    add("--output-dir", type=Path, default=Path.cwd() / "P02_output",
        help="Directory for figures, coordinate and facies exports")
    add("--output-stem", help="Output file stem; default depends on legend side")
    add("--hide-bottom-texts", action="store_true",
        help="Hide both lower texts and crop unused canvas space")
    add("--hide-top-texts", action="store_true",
        help="Hide both upper texts and crop unused canvas space")
    add("--hide-legend", action="store_true", help="Hide the legend box")
    add("--auto-axes", default="", help="Comma-separated A1,A2,A3,B1,B2,B3,R1,R2 or 'all'")
    add("--linked-facies", action="store_true",
        help="Color P02 observations by moisture facies and mark the published calculated optimum")
    add("--bivariate-facies", action="store_true",
        help="Show observed moisture and exploratory hardness-reference facies together")
    add("--facies-focus", help="Highlight one facies by its exact label")
    add("--export-facies-views", action="store_true",
        help="Export a matched-scale view per occupied facies and a contact sheet")
    add("--hide-facies-selector", action="store_true",
        help="Hide the facies radio control in the interactive window")
    return parser


def _parse(argv):
    """Return checked options, with the requested automatic axes as a set."""
    parser = build_parser()
    args = parser.parse_args(argv)
    args.linked_facies = args.linked_facies or args.bivariate_facies
    if (args.facies_focus or args.export_facies_views) and not args.linked_facies:
        parser.error("Facies focus and views require --linked-facies or --bivariate-facies")
    if not np.isfinite(args.scale) or args.scale <= 0:
        parser.error("--scale must be a positive finite number")
    args.axes = set(AXIS_NAMES) if args.auto_axes.strip().lower() == "all" else {
        name.strip().upper() for name in args.auto_axes.split(",") if name.strip()}
    if args.axes - set(AXIS_NAMES):
        parser.error(f"Unknown auto axes: {sorted(args.axes - set(AXIS_NAMES))}")
    args.p = json.loads(args.presentation.read_text(encoding="utf-8"))
    (low, high), cut = args.p["response_bounds"][0], args.p["facies_cut_pct"]
    if not low < cut < high:
        parser.error("facies_cut_pct must lie inside the first response bounds")
    return args


def _load(args):
    """Read the 68 observed runs and their configuration."""
    with args.data.open(newline="", encoding="utf-8-sig") as handle:
        data = list(csv.DictReader(handle))
    runs = [row.get("run", "") for row in data]
    if len(data) != 68 or any(not run for run in runs) or len(set(runs)) != len(runs):
        raise ValueError("P02 observed example expects 68 unique source run IDs")
    for row in data:
        row["record_id"] = f"P02-R{int(row['run']):03d}"
    p = args.p
    responses = tuple(
        ResponseSpec(column, unit, bounds, "published_observation", label)
        for column, unit, bounds, label in zip(("moisture_pct", "hardness_N"), ("%", "N"),
                                               p["response_bounds"], p["response_labels"]))
    return data, Config("record_id", load_config(CASE / "config.yaml").groups, responses,
                        tuple(p["group_labels"]))


def _facies_and_style(args):
    """Resolve the style and the facies rule requested by the options."""
    p, style, rule = args.p, resolve_style(args.style), None
    if args.hide_legend:
        style["magnitude"]["legend_visible"] = False
    for name in args.axes:
        style["axis_autoscale"][name]["enabled"] = True
    cut, facies = p["facies_cut_pct"], style["facies"]
    if args.linked_facies:
        rule = {"response": "moisture_pct", "kind": "published_observation",
                "thresholds": [cut], "labels": [f"≤{cut:g} %", f">{cut:g} %"]}
        facies["colors"] = [p["linked_facies"]["low_color"], p["linked_facies"]["high_color"]]
        facies["legend_show"] = False
        facies["boundary_styles"]["R1"].update(
            {"visible": True, "color": p["facies_boundary_color"],
             "linewidth": p["facies_boundary_width"]})
        style["facies_view"]["selector_visible"] = (
            args.show and p.get("facies_selector_visible", True) and not args.hide_facies_selector)
        style["facies_view"]["export_legend_anchor_shift"] = p.get(
            "facies_view_legend_shift", [0.0, 0.0])
    if args.bivariate_facies:
        chosen = p["bivariate_facies"]
        rule = json.loads((args.facies or CASE / "response_facies_bivariate_observed.json")
                          .read_text(encoding="utf-8"))
        facies.update(colors=chosen["colors"], fill_visible=True,
                      fill_colors=chosen["fill_colors"], fill_alpha=chosen["fill_alpha"])
        for axis_name, boundary in chosen["boundary_styles"].items():
            facies["boundary_styles"][axis_name].update(boundary)
    return rule, style


def _fill_moisture_regions(fig, diamond, p):
    """Shade the two moisture intervals and name them inside the diamond."""
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"])
    (first, last), (r2_min, r2_max) = bounds
    cut = p["facies_cut_pct"]
    for lower, upper, color in ((first, min(cut, last), p["facies_colors"][0]),
                                (max(cut, first), last, p["facies_colors"][1])):
        if upper <= lower:
            continue
        corners = np.array([[lower, r2_min], [upper, r2_min], [upper, r2_max], [lower, r2_max]])
        diamond.add_patch(Polygon(response_to_diamond(corners, bounds) * [1, p["diamond_stretch"]],
                                  closed=True, facecolor=color, edgecolor="none",
                                  alpha=p["facies_alpha"], zorder=.4))
    for label, position, color in zip(p["facies_text"], p["facies_text_positions"],
                                      p["facies_text_colors"]):
        diamond.text(*position, label, ha="center", va="center", fontsize=p["facies_text_size"],
                     color=color, zorder=6)


def _legend_items(fig, args, marks, distinct):
    """Build the legend entries for panels, facies, references and selection."""
    p, cut = args.p, args.p["facies_cut_pct"]

    def marker(index, label, selected=False):
        """Build a legend marker from the panel's configured point style."""
        mark, kind = marks[index], "selected_" if selected else ""
        return Line2D([], [], marker=mark["marker"], linestyle="None",
                      markersize=(np.sqrt(mark[kind + "size"]) if distinct else
                                  p["legend_selected_size" if selected else "legend_point_size"]),
                      markerfacecolor=(mark["selected_colors"][0] if selected else
                                       "#dce3e6" if args.linked_facies else mark["color"]),
                      markeredgecolor=mark[kind + "edgecolor"],
                      markeredgewidth=mark[kind + "linewidth"],
                      alpha=mark[kind + "alpha"], label=label)

    items = ([marker(i, name) for i, name in enumerate(p["legend_panel_labels"])] if distinct
             else [marker(0, p["legend_single_marker_label"])])
    if args.bivariate_facies:
        items = [Line2D([], [], marker=marks[2]["marker"], linestyle="none",
                        markersize=p["legend_point_size"], markerfacecolor=color,
                        markeredgecolor=marks[2]["edgecolor"],
                        markeredgewidth=marks[2]["linewidth"],
                        label=f"{label} (n={fig.dtpm_facies['counts'][label]})")
                 for label, color in zip(fig.dtpm_facies["labels"], fig.dtpm_facies["colors"])]
    elif args.linked_facies:
        items += [Line2D([], [], marker="o", linestyle="none", markersize=6,
                         markerfacecolor=p["linked_facies"][key], markeredgecolor="none",
                         label=f"Observed facies {sign}{cut:g} %")
                  for key, sign in (("low_color", "≤"), ("high_color", ">"))]
    if args.linked_facies:
        for reference in fig.dtpm_reference_points:
            mark = reference["marker"]
            items.append(Line2D([], [], marker=mark["marker"], linestyle="none",
                                markersize=np.sqrt(mark["size"]), markerfacecolor=mark["color"],
                                markeredgecolor=mark["edgecolor"],
                                markeredgewidth=mark["linewidth"], alpha=mark["alpha"],
                                label=reference["label"]))
    else:
        items += [Patch(facecolor=color, alpha=p["facies_alpha"], label=f"Moisture {sign}{cut:g} %")
                  for color, sign in zip(p["facies_colors"], ("≤", ">"))]
    if args.show:
        items.append(marker(0, "Selected ID (left triangle)" if distinct else "Selected ID",
                            selected=True))
    return items


def _add_legend(fig, args, style):
    """Place the framed legend beside the diamond."""
    p = args.p
    if not p["legend_visible"] or not style["legend"]["show"] or args.hide_legend:
        return
    marks = [marker_style(style, name) for name in ("A", "B", "R")]
    distinct = any(mark != marks[0] for mark in marks[1:])
    block = (p["bivariate_facies"] if args.bivariate_facies else
             p["linked_facies"] if args.linked_facies else None)
    fig.legend(handles=_legend_items(fig, args, marks, distinct),
               title=p["legend_panel_title" if distinct else "legend_title"],
               loc=block["legend_location"] if block else f"upper {args.legend_side}",
               bbox_to_anchor=(block["legend_anchor"] if block else
                               p["legend_panel_anchors" if distinct else "legend_anchors"]
                               [args.legend_side]),
               frameon=True, facecolor="white", edgecolor=p["legend_frame_color"],
               fontsize=p["legend_font_size"], title_fontsize=p["legend_title_size"])


def _captions(fig, args, data, style):
    """Return the title block and the notes as Matplotlib text options."""
    p, cut = args.p, args.p["facies_cut_pct"]
    n_low = sum(float(row["moisture_pct"]) <= cut for row in data)
    top = [dict(entry) for entry in p["top_texts"]]
    for entry in top:
        entry["text"] = entry["text"].format(n=len(data), low=n_low, high=len(data) - n_low,
                                             cutoff=cut)
    if args.linked_facies:
        top[0]["text"] = "P02 | LINKED FACIES"
    if args.axes:
        top[0]["text"] += " | AUTO SCALE"
    bottom = [dict(entry) for entry in p["bottom_texts"]]
    bottom[0]["text"] = ternary_note(style, config)
    if args.bivariate_facies:
        top[0]["text"] = "P02 | MOISTURE AND HARDNESS FACIES"
        top[1]["text"] = (
            f"{len(data)} runs · {fig.dtpm_facies['facies_count']} possible facies · "
            f"{fig.dtpm_facies['occupied_facies_count']} occupied · interactive ID selection available")
        bottom[1]["text"] = (
            f"Moisture {cut:g}%: conditional Codex reference; hardness "
            f"{p['bivariate_facies']['hardness_reference_N']:g} N: exploratory P02 optimum "
            "reference, not a standard." if args.facies is None else
            "Facies thresholds and provenance in JSON; verify applicability to the studied system.")
    for entries, hidden in ((top, args.hide_top_texts), (bottom, args.hide_bottom_texts)):
        for entry in entries:
            if hidden:
                entry["visible"] = False
    return top, bottom


def _crop_box(fig, diamond, tip, top_artists, style):
    """Crop to the drawing when some upper texts are hidden."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    automatic = fig.get_tightbbox(renderer)
    tip_y = diamond.transData.transform(tip)[1]
    top_y = max([tip_y] + [artist.get_window_extent(renderer).y1
                           for artist in top_artists]) / fig.dpi
    pad = max(style["bottom_texts"]["pad_inches"], style["top_texts"]["pad_inches"])
    return Bbox.from_extents(automatic.x0 - pad, automatic.y0 - pad,
                             automatic.x1 + pad, min(automatic.y1, top_y) + pad)


def _write_json(path, payload):
    """Write one companion JSON file."""
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _export(fig, diamond, args, data, config, style, tip, top_artists, n_top):
    """Write figures, coordinates and facies files."""
    out, p = args.output_dir, args.p
    out.mkdir(parents=True, exist_ok=True)
    if args.linked_facies:
        stem = args.output_stem or "P02_interactive"
        _write_json(out / f"{stem}_facies_by_id.json", fig.dtpm_facies)
        _write_json(out / f"{stem}_reference_points.json", fig.dtpm_reference_points)
    if args.axes:
        export_coordinates(validate(data, config), out / "P02_original_coordinates.csv")
    stem = args.output_stem or ("P02_interactive" if args.legend_side == "right"
                                else "P02_interactive_left_legend")
    crop = style["bottom_texts"]["auto_crop"] and style["top_texts"]["auto_crop"]
    for suffix in p["export_formats"]:
        bbox = "tight" if crop else None
        if crop and len(top_artists) < n_top:
            bbox = _crop_box(fig, diamond, tip, top_artists, style)
        save_figure(fig, out / f"{stem}.{suffix}", dpi=p["export_dpi"], bbox_inches=bbox,
                    pad_inches=max(style["bottom_texts"]["pad_inches"],
                                   style["top_texts"]["pad_inches"]) if crop else None)
    if args.axes:
        _write_json(out / f"{stem}_axis_autoscale.json", fig.dtpm_axis_scale)
    if args.export_facies_views:
        export_facies_views(fig, out / f"{stem}_facies_views", prefix=stem)


def main(argv=None):
    """Draw and export the P02 example; return 0 when it finishes."""
    args = _parse(argv)
    p = args.p
    data, config = _load(args)
    rule, style = _facies_and_style(args)
    fig, axes = plot(data, config, ternary_backend=args.ternary_backend, density=False,
                     selected_ids=[p["selected_id"]] if args.show else [], interactive=args.show,
                     figsize=tuple(v * args.scale for v in style["canvas"]["figsize"]),
                     response_facies=rule, style=style)
    if args.facies_focus:
        fig.dtpm_set_facies(args.facies_focus)
    if args.linked_facies:
        add_reference_points(fig, axes, config, style=style, points=json.loads(
            args.reference_points.read_text(encoding="utf-8")))
    generic_texts = list(fig.texts)
    diamond = axes[2]
    place_response(diamond, p)
    if not args.bivariate_facies:
        _fill_moisture_regions(fig, diamond, p)
    place_panels(fig, axes, p)
    bottom_titles = label_triangles(fig, axes, config, style, names=p["triangle_axis_titles"])
    # The presentation lists the diamond titles from left to right.
    corners = label_responses(fig, diamond, config, style,
                              titles=p["diamond_axis_titles"][::-1])
    _add_legend(fig, args, style)
    for item in generic_texts:
        item.set_visible(False)
    top, bottom = _captions(fig, args, data, style)
    top_artists = add_top_texts(fig, diamond, corners[2], top, style=style)
    add_bottom_texts(fig, bottom_titles, bottom, style=style)
    _export(fig, diamond, args, data, config, style, corners[2], top_artists, len(top))
    print(f"P02 proportional layout: interactive={args.show}; output={args.output_dir}")
    if args.show:
        plt.show()
    else:
        plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
