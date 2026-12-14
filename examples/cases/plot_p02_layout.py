"""Render another case with the proportional presentation of the final P02 figure."""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt

from geopropmap import (add_bottom_texts, add_top_texts, export_coordinates,
                     load_config, plot, read_csv, resolve_style, validate, with_labels)
from geopropmap.export import save_figure
from geopropmap.proportional import (label_responses, label_triangles, place_panels,
                                  place_response, ternary_note)


HERE = Path(__file__).resolve().parent
P02 = Path(__file__).resolve().parents[2] / "src" / "geopropmap" / "p02"


def render(case: str, output: Path) -> None:
    source = HERE / case
    names = json.loads((HERE / "labels.json").read_text(encoding="utf-8"))[case]
    config = with_labels(load_config(source / "config.yaml"), names)
    data = read_csv(source / "data.csv")
    presentation = json.loads((P02 / "presentation.json").read_text(encoding="utf-8"))
    style = resolve_style(P02 / "style_markers_by_panel.json")
    for name in style["axis_autoscale"]:
        style["axis_autoscale"][name]["enabled"] = True
    fig, axes = plot(data, config, density=False, style=style)
    diamond = axes[2]
    place_response(diamond, presentation)
    place_panels(fig, axes, presentation)
    for item in list(fig.texts):
        item.set_visible(False)
    bottom_titles = label_triangles(fig, axes, config, style)
    corners = label_responses(fig, diamond, config, style)

    top = [dict(item) for item in presentation["top_texts"]]
    top[0]["text"] = f"{case} | DUAL TERNARY PROPERTY MAP"
    top[1]["text"] = f"{len(data)} held-out records · six inputs · two supplied predictions"
    add_top_texts(fig, diamond, corners[2], top, style=style)
    bottom = [dict(item) for item in presentation["bottom_texts"]]
    bottom[0]["text"] = ternary_note(style, config)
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
