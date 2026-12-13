"""P02 example: proportional DTPM layout with optional linked mplcursors."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon

CASE = Path(__file__).resolve().parent
from mpldtpm import (add_bottom_texts, add_top_texts, export_coordinates,
                     add_reference_points, export_facies_views, plot,
                     resolve_style, validate)
from mpldtpm.axis_scale import AXIS_NAMES
from mpldtpm.demo_layout import ternary_note
from mpldtpm.export import save_figure
from mpldtpm.diagram_style import (annotate_side, set_panel_gap, ternary_axis_title,
                                   ternary_tick_text)
from mpldtpm.geometry import response_to_diamond
from mpldtpm.schema import Config, ResponseSpec, load_config
from mpldtpm.style import marker_style

parser = argparse.ArgumentParser(
    description="Reproduce the historical P02 observed-data figure and optional facies views.")
parser.add_argument("--show", action="store_true", help="Open interactive window with mplcursors")
parser.add_argument("--ternary-backend", choices=("matplotlib", "mpltern"),
                    default="matplotlib", help="Backend for both ternary panels")
parser.add_argument("--scale", type=float, default=1.0, help="Proportional figure scale; default 1")
parser.add_argument("--legend-side", choices=("left", "right"), default="right",
                    help="Place the framed legend beside the diamond")
parser.add_argument("--style", type=Path,
                    default=CASE / "style_markers_by_panel.json",
                    help="Core mpldtpm style JSON")
parser.add_argument("--presentation", type=Path,
                    default=CASE / "presentation.json",
                    help="P02-specific labels, facies, legend and export JSON")
parser.add_argument("--data", type=Path, default=CASE / "observed_data.csv",
                    help="P02 observations with source run and six input columns")
parser.add_argument("--facies", type=Path,
                    help="Response facies JSON; defaults to bundled P02 rules")
parser.add_argument("--reference-points", type=Path, default=CASE / "reference_points.json",
                    help="JSON list of original-unit reference inputs and supplied responses")
parser.add_argument("--output-dir", type=Path, default=Path.cwd() / "P02_output",
                    help="Directory for figures, coordinate and facies exports")
parser.add_argument("--output-stem", help="Output file stem; default depends on legend side")
parser.add_argument("--hide-bottom-texts", action="store_true",
                    help="Hide both lower texts and crop unused canvas space")
parser.add_argument("--hide-top-texts", action="store_true",
                    help="Hide both upper texts and crop unused canvas space")
parser.add_argument("--hide-legend", action="store_true", help="Hide the legend box")
parser.add_argument("--auto-axes", default="",
                    help="Comma-separated A1,A2,A3,B1,B2,B3,R1,R2 or 'all'")
parser.add_argument("--linked-facies", action="store_true",
                    help="Color P02 observations by moisture facies and mark the published calculated optimum")
parser.add_argument("--bivariate-facies", action="store_true",
                    help="Show observed moisture and exploratory hardness-reference facies together")
parser.add_argument("--facies-focus", help="Highlight one facies by its exact label")
parser.add_argument("--export-facies-views", action="store_true",
                    help="Export a matched-scale view per occupied facies and a contact sheet")
parser.add_argument("--hide-facies-selector", action="store_true",
                    help="Hide the facies radio control in the interactive window")
args = parser.parse_args()
if args.bivariate_facies:
    args.linked_facies = True
if (args.facies_focus or args.export_facies_views) and not args.linked_facies:
    parser.error("Facies focus and views require --linked-facies or --bivariate-facies")
if not np.isfinite(args.scale) or args.scale <= 0:
    parser.error("--scale must be a positive finite number")
p = json.loads(args.presentation.read_text(encoding="utf-8"))
core_style = resolve_style(args.style)
auto_axes = set(AXIS_NAMES) if args.auto_axes.strip().lower() == "all" else {
    name.strip().upper() for name in args.auto_axes.split(",") if name.strip()}
if auto_axes - set(AXIS_NAMES):
    parser.error(f"Unknown auto axes: {sorted(auto_axes - set(AXIS_NAMES))}")
if args.hide_legend:
    core_style["magnitude"]["legend_visible"] = False
for name in auto_axes:
    core_style["axis_autoscale"][name]["enabled"] = True
if not p["response_bounds"][0][0] < p["facies_cut_pct"] < p["response_bounds"][0][1]:
    parser.error("facies_cut_pct must lie inside the first response bounds")

with args.data.open(newline="", encoding="utf-8-sig") as handle:
    data = list(csv.DictReader(handle))
runs = [row.get("run", "") for row in data]
if len(data) != 68 or any(not run for run in runs) or len(set(runs)) != len(runs):
    raise ValueError("P02 observed example expects 68 unique source run IDs")
for row in data:
    row["record_id"] = f"P02-R{int(row['run']):03d}"
base = load_config(CASE / "config.yaml")
config = Config("record_id", base.groups,
                (ResponseSpec("moisture_pct", "%", p["response_bounds"][0],
                              "published_observation", p["response_labels"][0]),
                 ResponseSpec("hardness_N", "N", p["response_bounds"][1],
                              "published_observation", p["response_labels"][1])),
                tuple(p["group_labels"]))
linked_response_facies = None
if args.linked_facies:
    linked_response_facies = {
        "response": "moisture_pct", "kind": "published_observation",
        "thresholds": [p["facies_cut_pct"]],
        "labels": [f"≤{p['facies_cut_pct']:g} %", f">{p['facies_cut_pct']:g} %"]}
    core_style["facies"]["colors"] = [p["linked_facies"]["low_color"],
                                        p["linked_facies"]["high_color"]]
    core_style["facies"]["legend_show"] = False
    core_style["facies"]["boundary_styles"]["R1"].update(
        {"visible": True, "color": p["facies_boundary_color"],
         "linewidth": p["facies_boundary_width"]})
if args.bivariate_facies:
    linked_response_facies = json.loads((args.facies or
        CASE / "response_facies_bivariate_observed.json").read_text(encoding="utf-8"))
    core_style["facies"]["colors"] = p["bivariate_facies"]["colors"]
    core_style["facies"]["fill_visible"] = True
    core_style["facies"]["fill_colors"] = p["bivariate_facies"]["fill_colors"]
    core_style["facies"]["fill_alpha"] = p["bivariate_facies"]["fill_alpha"]
    for axis_name, boundary_style in p["bivariate_facies"]["boundary_styles"].items():
        core_style["facies"]["boundary_styles"][axis_name].update(boundary_style)
if args.linked_facies:
    core_style["facies_view"]["selector_visible"] = (
        args.show and p.get("facies_selector_visible", True) and not args.hide_facies_selector)
    core_style["facies_view"]["export_legend_anchor_shift"] = p.get(
        "facies_view_legend_shift", [0.0, 0.0])
fig, axes = plot(data, config, ternary_backend=args.ternary_backend, density=False,
                 selected_ids=[p["selected_id"]] if args.show else [], interactive=args.show,
                 figsize=tuple(v * args.scale for v in core_style["canvas"]["figsize"]),
                 response_facies=linked_response_facies, style=core_style)
if args.facies_focus:
    fig.dtpm_set_facies(args.facies_focus)
if args.linked_facies:
    reference_points = json.loads(args.reference_points.read_text(encoding="utf-8"))
    add_reference_points(fig, axes, config, reference_points, style=core_style)
if args.linked_facies and not args.bivariate_facies:
    low_count = sum(float(row["moisture_pct"]) <= p["facies_cut_pct"] for row in data)
    assert fig.dtpm_facies["counts"] == {
        f"≤{p['facies_cut_pct']:g} %": low_count,
        f">{p['facies_cut_pct']:g} %": len(data) - low_count}
base_fig_texts = list(fig.texts)
diamond = axes[2]
display_bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"])
stretch = p["diamond_stretch"]
for line in diamond.lines:
    x, y = line.get_data()
    line.set_data(x, np.asarray(y) * stretch)
for patch in diamond.patches:
    patch.set_xy(np.asarray(patch.get_xy()) * [1, stretch])
for collection in diamond.collections:
    collection.set_offsets(np.asarray(collection.get_offsets()) * [1, stretch])
for label in diamond.texts:
    x, y = label.get_position()
    label.set_position((x, y * stretch))
    label.set_visible(False)
diamond.set_ylim(*p["diamond_ylim"])
diamond.set_position(p["diamond_position"])

def coords(values):
    """Place original-unit P02 responses in the vertically stretched diamond."""
    return response_to_diamond(np.asarray(values), display_bounds) * [1, stretch]

cutoff = p["facies_cut_pct"]
r2_min, r2_max = display_bounds[1]
if args.bivariate_facies:
    hardness_cut = p["bivariate_facies"]["hardness_reference_N"]
else:
    for lower, upper, color in ((display_bounds[0, 0], min(cutoff, display_bounds[0, 1]), p["facies_colors"][0]),
                                (max(cutoff, display_bounds[0, 0]), display_bounds[0, 1], p["facies_colors"][1])):
        if upper <= lower:
            continue
        corners = coords([[lower, r2_min], [upper, r2_min], [upper, r2_max], [lower, r2_max]])
        diamond.add_patch(Polygon(corners, closed=True, facecolor=color,
                                  edgecolor="none", alpha=p["facies_alpha"], zorder=.4))
if not args.bivariate_facies:
    for label, pos, color in zip(p["facies_text"], p["facies_text_positions"],
                                 p["facies_text_colors"]):
        diamond.text(*pos, label, ha="center", va="center", fontsize=p["facies_text_size"],
                     color=color, zorder=6)

set_panel_gap(fig, axes, p["panel_gap"])
for ax in axes[:2]:
    for label in ax.texts:
        label.set_visible(False)
    if ax.name == "ternary":
        # P02 places its focal percent scales and titles outside the panels.
        # Keep mpltern's native grid while omitting duplicate native labels.
        ax.set_title("")
        ax.set_tlabel("")
        ax.set_llabel("")
        ax.set_rlabel("")
        for native_axis in (ax.taxis, ax.laxis, ax.raxis):
            native_axis.set_tick_params(label1On=False, label2On=False)
for ax in axes:
    box = ax.get_position()
    ax.set_position([box.x0, box.y0 + p["panel_shift_y"], box.width, box.height])

tri = np.array([[0, 0], [1, 0], [.5, np.sqrt(3)/2]])
bottom_titles = []
for panel, (ax, titles) in enumerate(zip(axes[:2], p["triangle_axis_titles"])):
    show_percent = not core_style["frame"]["vertex_units_visible"]
    fitted = fig.dtpm_axis_scale["AB"[panel]]
    titles = [ternary_axis_title(spec, config.groups[panel], core_style, fitted=fitted, name=title)
              for title, spec in zip(titles, config.groups[panel])]
    for edge, (start, end, title) in enumerate(zip((tri[0], tri[1], tri[2]),
                                                (tri[1], tri[2], tri[0]), titles)):
        inner = (panel == 0 and edge == 1) or (panel == 1 and edge == 2)
        artists = annotate_side(fig, ax, start, end, title,
                                ternary_tick_text(fitted, edge, [100 * (1 - f) for f in
                                                  core_style["side_axes"]["tick_fractions"]], core_style),
                                center=(.5, .29), inward=False, style=core_style,
                                tick_offset_px=(core_style["side_axes"]["inner_tick_offset_px"]
                                                if inner else None))
        if not show_percent:
            for tick in artists[:-1]:
                tick.set_visible(False)
        if edge == 0:
            bottom_titles.append(artists[-1])

dv = np.asarray(diamond.patches[0].get_xy())[:4]
for start, end, title, bounds, ascending in ((dv[1], dv[2], p["diamond_axis_titles"][0], display_bounds[1], True),
                                              (dv[2], dv[3], p["diamond_axis_titles"][1], display_bounds[0], False)):
    annotate_side(fig, diamond, start, end, title,
                  tuple(f"{bounds[0]+(bounds[1]-bounds[0])*fraction:.3g}"
                        for fraction in (core_style["side_axes"]["tick_fractions"] if ascending else
                                         [1 - f for f in core_style["side_axes"]["tick_fractions"]])),
                  center=(0, 0), style=core_style)

panel_marker_styles = [marker_style(core_style, name) for name in ("A", "B", "R")]
panel_marker_differences = any(panel_marker_styles[i] != panel_marker_styles[0]
                               for i in (1, 2))
def marker_handle(panel_index, label, selected=False):
    """Build a legend marker from the panel's configured point style."""
    settings = panel_marker_styles[panel_index]
    return Line2D([], [], marker=settings["marker"], linestyle="None",
                  markersize=(np.sqrt(settings["selected_size" if selected else "size"])
                              if panel_marker_differences else
                              p["legend_selected_size" if selected else "legend_point_size"]),
                  markerfacecolor=(settings["selected_colors"][0] if selected else
                                   "#dce3e6" if args.linked_facies else settings["color"]),
                  markeredgecolor=(settings["selected_edgecolor"] if selected else settings["edgecolor"]),
                  markeredgewidth=(settings["selected_linewidth"] if selected else settings["linewidth"]),
                  alpha=settings["selected_alpha" if selected else "alpha"], label=label)
legend_items = ([marker_handle(i, name)
                 for i, name in enumerate(p["legend_panel_labels"])]
                if panel_marker_differences else
                [marker_handle(0, p["legend_single_marker_label"])])
if args.linked_facies:
    if args.bivariate_facies:
        legend_items = [
            Line2D([], [], marker=panel_marker_styles[2]["marker"], linestyle="none",
                   markersize=p["legend_point_size"], markerfacecolor=color,
                   markeredgecolor=panel_marker_styles[2]["edgecolor"],
                   markeredgewidth=panel_marker_styles[2]["linewidth"],
                   label=f"{label} (n={fig.dtpm_facies['counts'][label]})")
            for label, color in zip(fig.dtpm_facies["labels"],
                                    fig.dtpm_facies["colors"])]
    else:
        legend_items.extend([
        Line2D([], [], marker="o", linestyle="none", markersize=6,
               markerfacecolor=p["linked_facies"]["low_color"], markeredgecolor="none",
               label=f"Observed facies ≤{cutoff:g} %"),
        Line2D([], [], marker="o", linestyle="none", markersize=6,
               markerfacecolor=p["linked_facies"]["high_color"], markeredgecolor="none",
               label=f"Observed facies >{cutoff:g} %")])
    for reference in fig.dtpm_reference_points:
        marker = reference["marker"]
        legend_items.append(Line2D([], [], marker=marker["marker"], linestyle="none",
                                   markersize=np.sqrt(marker["size"]),
                                   markerfacecolor=marker["color"],
                                   markeredgecolor=marker["edgecolor"],
                                   markeredgewidth=marker["linewidth"],
                                   alpha=marker["alpha"], label=reference["label"]))
else:
    legend_items.extend([
        Patch(facecolor=p["facies_colors"][0], alpha=p["facies_alpha"], label=f"Moisture ≤{cutoff:g} %"),
        Patch(facecolor=p["facies_colors"][1], alpha=p["facies_alpha"], label=f"Moisture >{cutoff:g} %")])
if args.show:
    legend_items.append(marker_handle(0, "Selected ID (left triangle)"
                                      if panel_marker_differences else "Selected ID",
                                      selected=True))
if p["legend_visible"] and core_style["legend"]["show"] and not args.hide_legend:
    fig.legend(handles=legend_items,
               title=(p["legend_panel_title"]
                      if panel_marker_differences else p["legend_title"]),
               loc=(p["bivariate_facies"]["legend_location"] if args.bivariate_facies else
                    p["linked_facies"]["legend_location"] if args.linked_facies else
                    "upper right" if args.legend_side == "right" else "upper left"),
               bbox_to_anchor=(p["bivariate_facies"]["legend_anchor"] if args.bivariate_facies else
                               p["linked_facies"]["legend_anchor"] if args.linked_facies else
                               (p["legend_panel_anchors"] if panel_marker_differences
                                else p["legend_anchors"])[args.legend_side]), frameon=True,
               facecolor="white", edgecolor=p["legend_frame_color"],
               fontsize=p["legend_font_size"], title_fontsize=p["legend_title_size"])

for item in base_fig_texts:
    item.set_visible(False)
n_low = sum(float(row["moisture_pct"]) <= cutoff for row in data)
top_entries = [dict(entry) for entry in p["top_texts"]]
for entry in top_entries:
    entry["text"] = entry["text"].format(n=len(data), low=n_low,
                                           high=len(data)-n_low, cutoff=cutoff)
    if args.hide_top_texts:
        entry["visible"] = False
if auto_axes:
    top_entries[0]["text"] += " | AUTO SCALE"
if args.linked_facies:
    top_entries[0]["text"] = "P02 | LINKED FACIES | AUTO SCALE" if auto_axes else "P02 | LINKED FACIES"
if args.bivariate_facies:
    top_entries[0]["text"] = "P02 | MOISTURE AND HARDNESS FACIES"
    top_entries[1]["text"] = (
        f"{len(data)} runs · {fig.dtpm_facies['facies_count']} possible facies · "
        f"{fig.dtpm_facies['occupied_facies_count']} occupied · interactive ID selection available")
top_artists = add_top_texts(fig, diamond, dv[2], top_entries, style=core_style)
bottom_entries = [dict(entry) for entry in p["bottom_texts"]]
bottom_entries[0]["text"] = ternary_note(core_style)
if args.bivariate_facies:
    if args.facies is None:
        bottom_entries[1]["text"] = (f"Moisture {cutoff:g}%: conditional Codex reference; "
                                      f"hardness {hardness_cut:g} N: exploratory P02 optimum reference, not a standard.")
    else:
        bottom_entries[1]["text"] = "Facies thresholds and provenance in JSON; verify applicability to the studied system."
if args.hide_bottom_texts:
    for entry in bottom_entries:
        entry["visible"] = False
add_bottom_texts(fig, bottom_titles, bottom_entries, style=core_style)

out = args.output_dir
out.mkdir(parents=True, exist_ok=True)
if args.linked_facies:
    stem = args.output_stem or "P02_interactive"
    (out / f"{stem}_facies_by_id.json").write_text(
        json.dumps(fig.dtpm_facies, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / f"{stem}_reference_points.json").write_text(
        json.dumps(fig.dtpm_reference_points, ensure_ascii=False, indent=2), encoding="utf-8")
if auto_axes:
    report = validate(data, config)
    export_coordinates(report, out / "P02_original_coordinates.csv")
for suffix in p["export_formats"]:
    stem = args.output_stem or ("P02_interactive" if args.legend_side == "right"
                                else "P02_interactive_left_legend")
    crop = core_style["bottom_texts"]["auto_crop"] and core_style["top_texts"]["auto_crop"]
    bbox = "tight" if crop else None
    if crop and len(top_artists) < len(top_entries):
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        automatic = fig.get_tightbbox(renderer)
        tip_y = diamond.transData.transform(dv[2])[1]
        top_y = max([tip_y] + [artist.get_window_extent(renderer).y1
                                for artist in top_artists]) / fig.dpi
        pad = max(core_style["bottom_texts"]["pad_inches"],
                  core_style["top_texts"]["pad_inches"])
        bbox = Bbox.from_extents(automatic.x0-pad, automatic.y0-pad,
                                 automatic.x1+pad, min(automatic.y1, top_y)+pad)
    save_figure(fig, out / f"{stem}.{suffix}", dpi=p["export_dpi"],
                bbox_inches=bbox,
                pad_inches=max(core_style["bottom_texts"]["pad_inches"],
                               core_style["top_texts"]["pad_inches"]) if crop else None)
if auto_axes:
    (out / f"{stem}_axis_autoscale.json").write_text(
        json.dumps(fig.dtpm_axis_scale, ensure_ascii=False, indent=2), encoding="utf-8")
if args.export_facies_views:
    export_facies_views(fig, out / f"{stem}_facies_views", prefix=stem)
print(f"P02 proportional layout: interactive={args.show}; output={out}")
if args.show:
    plt.show()
else:
    plt.close(fig)
