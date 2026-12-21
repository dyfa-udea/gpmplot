"""Offline Demo, validate, plot and exact supplied-response target lookup."""

import argparse
import json
from pathlib import Path

from . import __version__
from .architectures import MatrixConfig, load_matrix_config, validate_matrix
from .companions import export_companions
from .demo_layout import render
from .export import content_box, save_figure
from .facies_view import export_facies_views
from .plotting import plot
from .profiles import PROFILE_NAMES, resolve_profile
from .query import load_target, query_target
from .schema import load_config, with_labels
from .validation import export_coordinates, read_csv, validate

_HELP = {"validate": "Validate records and report coordinate checks",
         "plot": "Export a DTPM, TRPM or CMFM figure and coordinates",
         "query-target": "Find records inside supplied response intervals"}


def _add_plot_options(cmd):
    """Declare the options that only ``plot`` accepts."""
    add = cmd.add_argument
    add("--matrix-ids", default="",
        help="CMFM only: comma-separated IDs whose matrices are compared")
    add("--mode", choices=("P", "G", "H"), default="P",
        help="P supplied responses (default), G geometric descriptors, "
             "H descriptors with supplied calibrated probabilities")
    add("--hybrid", help="H-mode JSON: probability_column, support_column, calibration_source")
    add("--layout", choices=("demo", "standard"), default="demo",
        help="Proportional Demo layout (default, with every option) or the generic one")
    add("--profile", choices=PROFILE_NAMES, default=None,
        help="Protected visual style; proportional default is demo, standard default is generic")
    add("--select", default="", help="Comma-separated IDs to highlight")
    add("--target", help="YAML with two closed response intervals: draws the target and outlines its records")
    add("--crossing", metavar="COLUMN",
        help="Marker area shows how much the totals hide (0 to 1): column name, or 'cells' for cmfm")
    add("--third-ratio", metavar="JSON",
        help="trpm only: file with panel, numerator and of; colors that rhombus by the quotient")
    add("--color-value", metavar="JSON",
        help="dtpm and trpm: file with column; colors every marker by that measured quantity")
    add("--outcome", metavar="JSON",
        help="File with column and positive; writes positive / reported in each facies")
    add("--paths", metavar="JSON",
        help="File with lists of IDs, or with group and order columns; draws arrows between records")
    add("--density", choices=("auto", "on", "off"), default="auto",
        help="Density layer, not for cmfm: on, off, or auto "
             "(off in the demo layout; above 40 drawable records in the standard one)")
    add("--density-bins", type=int, default=12,
        help="Density resolution per side (default: 12)")
    add("--density-method", choices=("linear", "geometric", "quantile", "standard_deviation", "log"),
        default="linear", help="Shared three-panel frequency scale (default: linear)")
    add("--density-classes", type=int, default=6,
        help="Number of density color classes (default: 6)")
    add("--density-geometry", choices=("hex", "affine"), default="hex",
        help="Hexagons or local affine cells")
    add("--group-by", help="Optional categorical column for point colors")
    add("--response-facies", help="JSON classification of one or two supplied responses, linked by ID")
    add("--facies-focus", help="Facies label to highlight in every panel with points")
    add("--export-facies-views", action="store_true",
        help="Export one matched-scale figure per occupied facies")
    add("--panel-gap", type=float,
        help="Gap between the lower panels divided by the panel side length (0 to 1); "
             "the demo layout needs about 0.3 to keep its inner titles clear; not for cmfm")
    add("--style", help="JSON with partial style changes over the chosen layout "
                        "(keys in PARAMETERS.md); cannot combine with --profile")


def build_parser():
    """Describe every command and option."""
    parser = argparse.ArgumentParser(
        prog="gpmplot",
        description="Linked DTPM, TRPM and CMFM diagrams for supplied responses; no model fitting.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    demo_cmd = sub.add_parser("demo", help="Generate the bundled synthetic gallery for DTPM, TRPM and CMFM")
    demo_cmd.add_argument("--out", default="Demo_output",
                          help="Gallery directory (default: Demo_output)")
    for name, text in _HELP.items():
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--data", required=True,
                         help="UTF-8 CSV with record IDs and values; JSON records for cmfm")
        cmd.add_argument("--config", required=True,
                         help="YAML configuration: six inputs (dtpm, trpm) or matrix labels "
                              "(cmfm), and two responses")
        cmd.add_argument("--architecture", choices=("dtpm", "trpm", "cmfm"), default="dtpm",
                         help="Diagram architecture; default is dtpm (cmfm reads JSON records)")
        if name != "validate":
            cmd.add_argument("--out", required=True, help="Output directory")
        if name == "plot":
            cmd.add_argument("--labels", help="JSON mapping of column names to the names shown in the figure")
            _add_plot_options(cmd)
        if name == "query-target":
            cmd.add_argument("--target", required=True,
                             help="YAML with two closed original-unit response intervals")
    return parser


def _split(text):
    """Return the nonempty items of a comma-separated option."""
    return [item.strip() for item in text.split(",") if item.strip()]


def _read_json(path):
    """Read an optional JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None


def _plot_command(args, data, cfg, out):
    """Export one figure in the proportional or the generic layout."""
    arch, is_matrix = args.architecture, args.architecture == "cmfm"
    matrix_ids, selected = _split(args.matrix_ids) or None, _split(args.select)
    if matrix_ids and not is_matrix:
        raise ValueError("--matrix-ids requires --architecture cmfm")
    if args.profile is not None and args.style is not None:
        raise ValueError("Named profiles are read-only; --profile cannot be combined with --style")
    if (args.facies_focus or args.export_facies_views) and not args.response_facies:
        raise ValueError("Facies focus and export require --response-facies")
    if is_matrix and args.panel_gap is not None:
        raise ValueError("CMFM has no panel_gap; use style.architectures.matrix_gap")
    if args.labels:
        cfg = with_labels(cfg, args.labels)
    views_prefix = "DTPM_facie" if arch == "dtpm" else f"{arch.upper()}_facies"
    requested = {
        "crossing": True if is_matrix and args.crossing == "cells" else args.crossing,
        "third_ratio": _read_json(args.third_ratio), "outcome": _read_json(args.outcome),
        "paths": _read_json(args.paths), "color_value": _read_json(args.color_value)}
    common = dict(selected_ids=selected, group_by=args.group_by, matrix_ids=matrix_ids,
                  response_facies=_read_json(args.response_facies), mode=args.mode,
                  hybrid=_read_json(args.hybrid), architecture=arch,
                  layers={name: value for name, value in requested.items() if value is not None},
                  target=load_target(args.target) if args.target else None)
    density = {"auto": None, "on": True, "off": False}[args.density]
    cells = {"bins": args.density_bins, "method": args.density_method,
             "classes": args.density_classes, "geometry": args.density_geometry}
    if args.layout == "demo":
        plain = not (selected or args.group_by or args.response_facies or args.target or
                     args.style or args.panel_gap is not None or args.mode != "P" or density or
                     args.crossing or args.outcome or args.paths or args.color_value)
        render(data, cfg, out, Path(args.data).resolve().parent.name,
               profile=args.profile or "demo", density={"enabled": bool(density), **cells},
               label_selected=True,
               facies_focus=args.facies_focus, export_views=args.export_facies_views,
               views_folder="facies_views", views_prefix=views_prefix,
               style_overrides=args.style,
               presentation_overrides=(None if args.panel_gap is None else
                                       {"panel_gap": args.panel_gap}),
               stem=None if plain and arch == "dtpm" else arch.upper(), **common)
        return
    style = args.style
    if args.profile not in (None, "demo"):
        style, _ = resolve_profile(args.profile, arch)
    fig, _ = plot(data, cfg, density={"enabled": density, **cells}, panel_gap=args.panel_gap,
                  style=style, **common)
    if args.facies_focus:
        fig.gpm.set_facies(args.facies_focus)
    export = fig.gpm.style["export"]
    box = content_box(fig) if export["crop_to_content"] else export["bbox_inches"]
    for fmt in export["formats"]:
        save_figure(fig, out / f"{arch.upper()}.{fmt}", dpi=export["dpi"],
                    bbox_inches=box, transparent=export["transparent"])
    export_companions(fig, data, cfg, out, density_geometry=args.density_geometry,
                      density_bins=args.density_bins)
    if args.export_facies_views:
        export_facies_views(fig, out / "facies_views", prefix=views_prefix)


def _target_command(args, data, cfg, out):
    """Write the records inside the supplied response intervals."""
    matched = query_target(data, cfg, load_target(args.target))
    table = out / "target_matches.csv"
    if matched["rows"]:
        export_coordinates(matched, table)
    else:
        table.write_text("record_id\n", encoding="utf-8")
    (out / "target_summary.json").write_text(json.dumps(
        {key: val for key, val in matched.items() if key != "rows"}, indent=2), encoding="utf-8")


def main(argv=None) -> int:
    """Run Demo generation, validation, plotting, or target lookup."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            from .demo.figure import build
            print(json.dumps(build(Path(args.out)), indent=2))
            return 0
        is_matrix = args.architecture == "cmfm"
        cfg = load_matrix_config(args.config) if is_matrix else load_config(args.config)
        data = _read_json(args.data) if is_matrix else read_csv(args.data)
        report = (validate_matrix(data, cfg) if isinstance(cfg, MatrixConfig)
                  else validate(data, cfg))
        if args.command == "validate":
            hidden = ("rows", "matrices", "responses")
            summary = {key: val for key, val in report.items() if key not in hidden}
            if is_matrix:
                summary = {"n_records": len(summary.pop("ids")), **summary}
            print(json.dumps(summary, indent=2))
            return 0
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (_plot_command if args.command == "plot" else _target_command)(args, data, cfg, out)
        return 0
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
