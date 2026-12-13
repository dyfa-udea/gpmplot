"""Render another case with the proportional presentation of the final P02 figure."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from mpldtpm import (add_bottom_texts, add_top_texts, export_coordinates,
                     load_config, plot, read_csv, resolve_style, validate)
from mpldtpm.demo_layout import ternary_note
from mpldtpm.export import save_figure
from mpldtpm.diagram_style import (annotate_side, set_panel_gap, ternary_axis_title,
                                   ternary_tick_text)


HERE = Path(__file__).resolve().parent
P02 = Path(__file__).resolve().parents[2] / "src" / "mpldtpm" / "p02"
DISPLAY_NAMES = {
    "solvent_mL_per_0p5g": "Solvent volume",
    "methanol_pct": "Methanol",
    "amplitude_pct": "Amplitude",
    "temperature_C": "Temperature",
    "cycle_s": "Cycle",
    "anthocyanins_mg_g_pred": "Anthocyanins",
    "phenolics_mg_g_pred": "Phenolics",
}


def render(case: str, output: Path) -> None:
    source = HERE / case
    config = load_config(source / "config.yaml")
    data = read_csv(source / "data.csv")
    presentation = json.loads((P02 / "presentation.json").read_text(encoding="utf-8"))
    style = resolve_style(P02 / "style_markers_by_panel.json")
    for name in style["axis_autoscale"]:
        style["axis_autoscale"][name]["enabled"] = True
    fig, axes = plot(data, config, density=False, style=style)
    diamond = axes[2]
    stretch = presentation["diamond_stretch"]
    for line in diamond.lines:
        x, y = line.get_data()
        line.set_data(x, np.asarray(y) * stretch)
    for patch in diamond.patches:
        patch.set_xy(np.asarray(patch.get_xy()) * [1, stretch])
    for collection in diamond.collections:
        collection.set_offsets(np.asarray(collection.get_offsets()) * [1, stretch])
    for label in diamond.texts:
        label.set_visible(False)
    diamond.set_ylim(*presentation["diamond_ylim"])
    diamond.set_position(presentation["diamond_position"])
    set_panel_gap(fig, axes, presentation["panel_gap"])
    for ax in axes[:2]:
        for label in ax.texts:
            label.set_visible(False)
    for ax in axes:
        box = ax.get_position()
        ax.set_position([box.x0, box.y0 + presentation["panel_shift_y"], box.width, box.height])
    for item in list(fig.texts):
        item.set_visible(False)

    tri = np.array([[0, 0], [1, 0], [.5, np.sqrt(3)/2]])
    bottom_titles = []
    for panel, (ax, specs) in enumerate(zip(axes[:2], config.groups)):
        for edge, (start, end, spec) in enumerate(zip(
                (tri[0], tri[1], tri[2]), (tri[1], tri[2], tri[0]), specs)):
            inner = (panel == 0 and edge == 1) or (panel == 1 and edge == 2)
            fitted = fig.dtpm_axis_scale["AB"[panel]]
            title = ternary_axis_title(spec, specs, style, fitted=fitted,
                                       name=DISPLAY_NAMES.get(spec.name, spec.name.replace("_", " ")))
            artists = annotate_side(
                fig, ax, start, end, title,
                ternary_tick_text(fitted, edge, [100 * (1 - f) for f in
                                                  style["side_axes"]["tick_fractions"]], style), center=(.5, .29),
                inward=False, style=style,
                tick_offset_px=(style["side_axes"]["inner_tick_offset_px"] if inner else None))
            if edge == 0:
                bottom_titles.append(artists[-1])

    vertices = np.asarray(diamond.patches[0].get_xy())[:4]
    bounds = np.asarray(fig.dtpm_axis_scale["R"]["bounds"])
    for start, end, response, limits, ascending in (
        (vertices[1], vertices[2], config.responses[1], bounds[1], True),
        (vertices[2], vertices[3], config.responses[0], bounds[0], False),
    ):
        ticks = style["side_axes"]["tick_fractions"]
        fractions = ticks if ascending else [1 - f for f in ticks]
        annotate_side(fig, diamond, start, end,
                      f"{DISPLAY_NAMES.get(response.column, response.label or response.column)} ({response.unit})",
                      tuple(f"{limits[0] + (limits[1]-limits[0])*f:.3g}" for f in fractions),
                      center=(0, 0), style=style)

    top = [dict(item) for item in presentation["top_texts"]]
    top[0]["text"] = f"{case} | DUAL TERNARY FOOD MAP"
    top[1]["text"] = f"{len(data)} held-out records · six inputs · two supplied predictions"
    add_top_texts(fig, diamond, vertices[2], top, style=style)
    bottom = [dict(item) for item in presentation["bottom_texts"]]
    bottom[0]["text"] = ternary_note(style)
    bottom[1]["text"] = "Responses are supplied out-of-fold predictions; no case-specific facies thresholds were applied."
    add_bottom_texts(fig, bottom_titles, bottom, style=style)

    output.mkdir(parents=True, exist_ok=True)
    for fmt in presentation["export_formats"]:
        save_figure(fig, output / f"{case}_P02_layout.{fmt}", dpi=presentation["export_dpi"],
                    bbox_inches="tight", pad_inches=0.08)
    export_coordinates(validate(data, config), output / "coordinates.csv")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=("P06", "MAQUI"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    render(args.case, args.out)
