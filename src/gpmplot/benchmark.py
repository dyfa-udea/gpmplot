"""Matched, deterministic E3 graphic controls; no model fitting.

The caller must provide six-dimensional reference coordinates standardized
from the training fold. This prevents accidental fitting of a distance scale
on held-out observations. The synthetic G4 audit supplies an explicit fixture
reference and is not a predictive evaluation.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from .export import save_figure
from .diagram_style import create_layout, draw_ternary_frame
from .plotting import plot
from .schema import Config
from .style import apply_fontfamily, resolve_style
from .validation import validate


MARKER_AREA_PT2 = 22.0
FIGURE_DPI = 160


def _response_scatter(ax, rows, config: Config, selected_id: str | None, style=None):
    """Draw the Cartesian response-scatter comparison panel."""
    style = resolve_style(style)
    frame, txt, marks = style["frame"], style["text"], style["markers"]
    r1, r2 = config.responses
    bounds = config.response_bounds
    ax.set_facecolor(frame["fills"][2])
    ax.set_box_aspect(1)
    ax.set_xlim(*bounds[0])
    ax.set_ylim(*bounds[1])
    ax.grid(color=frame["grid"], linewidth=frame["grid_width"], linestyle=frame["grid_linestyle"])
    ax.set_xlabel(f"{r1.label or r1.column} ({r1.unit})", fontsize=txt["axis_size"])
    ax.set_ylabel(f"{r2.label or r2.column} ({r2.unit})", fontsize=txt["axis_size"])
    ax.set_title("SUPPLIED RESPONSES  |  Cartesian", fontsize=txt["panel_title_size"],
                 color=frame["ink"], fontweight="bold")
    ax.tick_params(labelsize=txt["tick_size"])
    for row in rows:
        if row["response_outside_display"]:
            continue
        x, y = row["response_1_value"], row["response_2_value"]
        selected = row["record_id"] == selected_id
        ax.scatter(x, y, s=marks["selected_size"] if selected else marks["size"],
                   c=marks["selected_colors"][0] if selected else marks["color"],
                   edgecolors=marks["selected_edgecolor"] if selected else "none",
                   linewidths=marks["selected_linewidth"] if selected else 0,
                   alpha=marks["selected_alpha"] if selected else marks["alpha"], zorder=3)
        if selected:
            ax.annotate(selected_id, (x, y), xytext=txt["selected_id_offset"],
                        textcoords="offset points", fontsize=txt["selected_id_size"],
                        color=marks["selected_colors"][0], fontweight="bold")


def _without_magnitude(style):
    """Keep the prespecified comparison: every view shows the same marker size."""
    resolved = resolve_style(style)
    resolved["magnitude"]["visible"] = False
    return resolved


def _unlinked_ternaries(fig, axes, rows, config: Config, style=None):
    """Draw separate input triangles for the unlinked comparison view."""
    style = resolve_style(style)
    frame, txt, marks = style["frame"], style["text"], style["markers"]
    for group in (0, 1):
        ax = axes[group]
        draw_ternary_frame(ax, config.groups[group],
                           f"{group + 1:02d}  |  {config.group_labels[group].upper()}",
                           fill=frame["fills"][group], style=style,
                           fill_index=group)
        xkey, ykey = (("A_x", "A_y"), ("B_x", "B_y"))[group]
        for row in rows:
            x, y = row[xkey], row[ykey]
            if np.isfinite(x) and np.isfinite(y):
                ax.scatter(x, y, s=marks["size"], c=marks["color"],
                           alpha=marks["alpha"], linewidths=0, zorder=3)
    fig.text(*txt["title_position"], "E3 CONTROL  |  UNLINKED TERNARIES + RESPONSE SCATTER",
             ha="center", fontsize=txt["title_size"], fontweight="bold", color=frame["ink"])
    fig.text(*txt["footer_position"], "Full ID-keyed numeric access is supplied in numeric_access.csv.",
             ha="center", fontsize=txt["footer_size"], color=frame["muted"])


def render_matched_views(source_rows, config: Config, *, selected_id: str | None = None,
                         style=None):
    """Return DTPM, unlinked triangles + scatter, and scatter + keyed table.

    Plot mode is fixed to individual points so exact-record graphic tasks have
    equivalent marks. Density is a separate visual sensitivity, not primary E3.
    """
    style = resolve_style(style)
    source_rows = list(source_rows)
    below_ids = set()
    drawable_source = []
    for source in source_rows:
        try:
            below = any(spec.transform == "minmax" and float(source[spec.name]) < spec.bounds[0]
                        for spec in config.input_specs)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid input row: {exc}") from exc
        if below:
            below_ids.add(str(source[config.id]))
        else:
            drawable_source.append(source)
    if not drawable_source:
        raise ValueError("No records remain within lower input bounds")
    report = validate(drawable_source, config)
    by_id = {row["record_id"]: row for row in report["rows"]}
    # Keep underflow records in the shared numeric table; their graphic
    # coordinates are deliberately undefined, rather than clipped or shifted.
    for source in source_rows:
        record_id = str(source[config.id])
        if record_id in below_ids:
            item = {"record_id": record_id,
                    "input_above_upper": False, "input_below_lower": True,
                    "group_A_magnitude": np.nan, "group_B_magnitude": np.nan,
                    "response_outside_display": False}
            item.update({f"input_{j}_value": float(source[spec.name])
                         for j, spec in enumerate(config.input_specs, start=1)})
            item.update({f"response_{j}_value": float(source[spec.column])
                         for j, spec in enumerate(config.responses, start=1)})
            if not np.isfinite([item["response_1_value"], item["response_2_value"]]).all():
                raise ValueError("Response columns contain nonfinite values")
            by_id[record_id] = item
    if len(by_id) != len(source_rows):
        raise ValueError("Record IDs must be unique")
    report["rows"] = [by_id[str(source[config.id])] for source in source_rows]
    report["n_records"] = len(source_rows)
    report["n_below_lower"] = len(below_ids)
    for row in report["rows"]:
        row.setdefault("input_below_lower", False)
    rows = [r for r in report["rows"] if not r["input_above_upper"] and
            not r["input_below_lower"]]
    ids = {r["record_id"] for r in rows}
    if selected_id is not None and selected_id not in ids:
        raise ValueError("selected_id must be visible and present")
    dtpm, dtpm_axes = plot(drawable_source, config, selected_ids=([selected_id] if selected_id else ()),
                           density=False, style=_without_magnitude(style))
    unlinked, unlinked_axes = create_layout(style=style)
    unlinked_axes[2].set_position([.35, .55, .30, .32])
    _unlinked_ternaries(unlinked, unlinked_axes, rows, config, style)
    _response_scatter(unlinked_axes[2], rows, config, selected_id, style)

    scatter_table, table_axes = create_layout(style=style)
    table_axes[0].axis("off")
    table_axes[1].axis("off")
    table_axes[2].set_position([.35, .55, .30, .32])
    _response_scatter(table_axes[2], rows, config, selected_id, style)
    scatter_table.text(.5, .965, "E3 CONTROL  |  RESPONSE SCATTER + KEYED INPUT TABLE",
                       ha="center", fontsize=style["text"]["title_size"], fontweight="bold",
                       color=style["frame"]["ink"])
    if selected_id:
        selected = next(r for r in rows if r["record_id"] == selected_id)
        values = [selected_id] + [f"{selected[f'input_{j}_value']:.4g}"
                                  for j in range(1, 7)]
        labels = ["ID"] + [s.name for s in config.input_specs]
        table_ax = scatter_table.add_axes([.08, .19, .84, .18])
        table_ax.axis("off")
        tab = table_ax.table(cellText=[values], colLabels=labels,
                             cellLoc="center", loc="center")
        tab.auto_set_font_size(False)
        tab.set_fontsize(style["text"]["tick_size"])
        tab.scale(1.0, 1.5)
    scatter_table.text(.5, .025, "All records and eight numeric values: numeric_access.csv.",
                       ha="center", fontsize=style["text"]["footer_size"],
                       color=style["frame"]["muted"])
    for fig in (unlinked, scatter_table):
        fig.dtpm_style = style
        apply_fontfamily(fig, style)
    return report, {
        "dtpm": (dtpm, dtpm_axes),
        "unlinked": (unlinked, unlinked_axes),
        "scatter_table": (scatter_table, (table_axes[2],)),
    }


def numeric_access_rows(report: dict) -> list[dict]:
    """Identical numeric information supplied alongside every E3 view."""
    result = []
    for row in report["rows"]:
        result.append({key: row[key] for key in
                       ["record_id"] + [f"input_{j}_value" for j in range(1, 7)] +
                       ["response_1_value", "response_2_value",
                        "group_A_magnitude", "group_B_magnitude",
                        "input_above_upper", "input_below_lower",
                        "response_outside_display"]})
    return result


def _panel_xy(rows, view: str, panel: int):
    """Extract coordinates for one panel of a benchmark view."""
    if view == "scatter_table" or panel == 2 and view == "unlinked":
        return np.array([[r["response_1_value"], r["response_2_value"]] for r in rows])
    keys = (("A_x", "A_y"), ("B_x", "B_y"), ("D_x", "D_y"))[panel]
    return np.array([[r[keys[0]], r[keys[1]]] for r in rows])


def _knn_jaccard(reference: np.ndarray, display: np.ndarray, k: int) -> float:
    """Mean per-record Jaccard of k-neighbor ID sets; self excluded."""
    if len(reference) <= k:
        return float("nan")
    ref_distance = np.linalg.norm(reference[:, None, :] - reference[None, :, :], axis=2)
    shown_distance = np.linalg.norm(display[:, None, :] - display[None, :, :], axis=2)
    np.fill_diagonal(ref_distance, np.inf)
    np.fill_diagonal(shown_distance, np.inf)
    ref_neighbors = np.argsort(ref_distance, axis=1, kind="stable")[:, :k]
    shown_neighbors = np.argsort(shown_distance, axis=1, kind="stable")[:, :k]
    return float(np.mean([len(set(a) & set(b))/len(set(a) | set(b))
                          for a, b in zip(ref_neighbors, shown_neighbors)]))


def measure_views(report: dict, views: dict, reference_x_scaled: np.ndarray,
                  *, dpi: int = FIGURE_DPI) -> dict:
    """Exact collisions, marker-disk overlaps and kNN against supplied 6-D X.

    ``reference_x_scaled`` must be fitted without held-out data for real E3.
    Synthetic fixture tests may explicitly use fixture-wide scaling.
    """
    rows = [r for r in report["rows"] if not r["input_above_upper"] and
            not r["input_below_lower"]]
    reference = np.asarray(reference_x_scaled, dtype=float)
    if reference.shape != (len(rows), 6) or not np.isfinite(reference).all():
        raise ValueError("reference_x_scaled must be finite visible-rows x 6")
    marker_area = views["dtpm"][0].dtpm_style["markers"]["size"]
    output = {"n_numeric_rows": len(report["rows"]), "n_visible_rows": len(rows),
              "n_excluded_input_bounds": report["n_above_upper"] + report["n_below_lower"],
              "n_below_lower": report["n_below_lower"],
              "marker_area_pt2": marker_area, "dpi": dpi, "views": {}}
    for name, (fig, axes) in views.items():
        fig.set_dpi(dpi)
        fig.canvas.draw()
        panel_stats = {}
        panels = (2,) if name == "scatter_table" else (0, 1, 2)
        for panel in panels:
            ax = axes[0] if name == "scatter_table" else axes[panel]
            xy = _panel_xy(rows, name, panel)
            finite = np.isfinite(xy).all(axis=1)
            # The same axis bounds used in the actual figure decide visibility.
            lo_x, hi_x = sorted(ax.get_xlim())
            lo_y, hi_y = sorted(ax.get_ylim())
            visible = finite & (xy[:, 0] >= lo_x) & (xy[:, 0] <= hi_x) & \
                      (xy[:, 1] >= lo_y) & (xy[:, 1] <= hi_y)
            if panel == 2:
                visible &= ~np.array([r["response_outside_display"] for r in rows], dtype=bool)
            ids = [r["record_id"] for r, keep in zip(rows, visible) if keep]
            xy = xy[visible]
            pixels = ax.transData.transform(xy) if len(xy) else np.empty((0, 2))
            radius_px = np.sqrt(marker_area/np.pi) * dpi/72
            if len(xy) > 1:
                pair_ix = np.triu_indices(len(xy), k=1)
                exact = int(np.count_nonzero(np.all(
                    xy[pair_ix[0]] == xy[pair_ix[1]], axis=1)))
                distance = np.linalg.norm(pixels[pair_ix[0]]-pixels[pair_ix[1]], axis=1)
                overlaps = int(np.count_nonzero(distance < 2*radius_px))
            else:
                exact = overlaps = 0
            reference_visible = reference[visible]
            neighbors = {str(k): _knn_jaccard(reference_visible, pixels, k)
                         if len(pixels) > k else None for k in (3, 5, 10)}
            panel_stats[str(panel)] = {"n_visible": len(ids), "n_hidden": len(rows)-len(ids),
                                       "exact_pair_collisions": exact,
                                       "marker_disk_overlap_pairs": overlaps,
                                       "knn_jaccard": neighbors}
        output["views"][name] = panel_stats
    output["id_lookup"] = {"n_unique_ids": len({r["record_id"] for r in report["rows"]}),
                           "numeric_lookup_complete": all(len(r) == 14 for r in numeric_access_rows(report))}
    return output


def save_fixture_audit(source_rows, config: Config, out: str | Path,
                       *, selected_id: str, reference_x_scaled: np.ndarray, style=None):
    """Write three matched views, one shared table and deterministic metrics."""
    destination = Path(out)
    destination.mkdir(parents=True, exist_ok=True)
    report, views = render_matched_views(source_rows, config, selected_id=selected_id,
                                         style=style)
    numeric = numeric_access_rows(report)
    with (destination / "numeric_access.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(numeric[0]))
        writer.writeheader()
        writer.writerows(numeric)
    export = resolve_style(style)["export"]
    metrics = measure_views(report, views, reference_x_scaled, dpi=export["dpi"])
    (destination / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False),
                                               encoding="utf-8")
    for name, (fig, _) in views.items():
        for fmt in export["formats"]:
            save_figure(fig, destination / f"{name}.{fmt}", dpi=export["dpi"],
                        bbox_inches=export["bbox_inches"], transparent=export["transparent"])
        plt.close(fig)
    return metrics
