"""Offline Demo, validate, plot and exact supplied-response target lookup."""

import argparse
import json
from pathlib import Path

from .export import save_figure
from .plotting import plot
from .facies_view import export_facies_views
from .query import load_target, query_target
from .schema import load_config
from .architectures import load_matrix_config, validate_matrix
from .validation import export_coordinates, read_csv, validate


def main(argv=None) -> int:
    """Run Demo generation, validation, plotting, or target lookup."""
    parser = argparse.ArgumentParser(
        prog="mpldtpm",
        description="Linked DTPM, TRPM and CMFM diagrams for supplied responses; no model fitting.")
    sub = parser.add_subparsers(dest="command", required=True)
    demo_cmd = sub.add_parser("demo", help="Generate the bundled synthetic gallery for DTPM, TRPM and CMFM")
    demo_cmd.add_argument("--out", default="Demo_output",
                          help="Gallery directory (default: Demo_output)")
    for name in ("validate", "plot", "query-target"):
        cmd = sub.add_parser(name, help={
            "validate": "Validate records and report coordinate checks",
            "plot": "Export a DTPM, TRPM or CMFM figure and coordinates",
            "query-target": "Find records inside supplied response intervals"}[name])
        cmd.add_argument("--data", required=True, help=("UTF-8 CSV with record IDs and values" if name == "query-target" else
                               "UTF-8 CSV with record IDs and values; JSON records for cmfm"))
        cmd.add_argument("--config", required=True, help=("Six-input, two-response YAML configuration" if name == "query-target" else
                               "YAML configuration: six inputs (dtpm, trpm) or matrix labels (cmfm), and two responses"))
        if name != "validate":
            cmd.add_argument("--out", required=True, help="Output directory")
        if name != "query-target":
            cmd.add_argument("--architecture", choices=("dtpm", "trpm", "cmfm"), default="dtpm",
                             help="Diagram architecture; default is dtpm (cmfm reads JSON records)")
        if name == "plot":
            cmd.add_argument("--matrix-ids", default="",
                             help="CMFM only: comma-separated IDs whose matrices are compared")
            cmd.add_argument("--mode", choices=("P", "G", "H"), default="P",
                             help="P supplied responses (default), G geometric descriptors, H descriptors with supplied calibrated probabilities")
            cmd.add_argument("--hybrid", help="H-mode JSON: probability_column, support_column, calibration_source")
            cmd.add_argument("--layout", choices=("demo", "standard"), default="demo",
                             help="Proportional Demo or standard layout; some plot options use standard")
            from .profiles import PROFILE_NAMES
            cmd.add_argument("--profile", choices=PROFILE_NAMES, default=None,
                             help="Protected visual style; proportional default is demo, standard default is generic")
            cmd.add_argument("--select", default="", help="Comma-separated IDs to highlight")
            cmd.add_argument("--density", choices=("auto", "on", "off"), default="auto",
                             help="Density layer, not for cmfm: auto above 40 drawable records, on, or off")
            cmd.add_argument("--density-bins", type=int, default=12,
                             help="Density resolution per side (default: 12)")
            cmd.add_argument("--density-method", choices=("linear", "geometric", "quantile", "standard_deviation", "log"), default="linear",
                             help="Shared three-panel frequency scale (default: linear)")
            cmd.add_argument("--density-classes", type=int, default=6,
                             help="Number of density color classes (default: 6)")
            cmd.add_argument("--density-geometry", choices=("hex", "piper"), default="hex",
                             help="Hexagons or local affine cells; 'piper' is a compatibility name")
            cmd.add_argument("--group-by", help="Optional categorical column for point colors")
            cmd.add_argument("--response-facies", help="JSON classification of one or two supplied responses, linked by ID")
            cmd.add_argument("--facies-focus", help="Facies label to highlight in every panel with points")
            cmd.add_argument("--export-facies-views", action="store_true",
                             help="Export one matched-scale figure per occupied facies")
            cmd.add_argument("--panel-gap", type=float, help="Gap between the lower panels divided by the panel side length (0 to 1); not for cmfm")
            cmd.add_argument("--ternary-backend", choices=("matplotlib", "mpltern"), default="matplotlib",
                             help="Input-triangle backend, dtpm only (default: matplotlib)")
            cmd.add_argument("--style", help="Partial visual-style JSON for the standard layout (keys in PARAMETERS.md); cannot combine with --profile")
        if name == "query-target":
            cmd.add_argument("--target", required=True,
                             help="YAML with two closed original-unit response intervals")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            from .demo.figure import build
            print(json.dumps(build(Path(args.out)), indent=2))
            return 0
        is_matrix = args.command in ("plot", "validate") and args.architecture == "cmfm"
        cfg = load_matrix_config(args.config) if is_matrix else load_config(args.config)
        data = json.loads(Path(args.data).read_text(encoding="utf-8")) if is_matrix else read_csv(args.data)
        report = validate_matrix(data, cfg) if is_matrix else validate(data, cfg)
        if args.command == "validate":
            hidden = ("rows", "matrices", "responses")
            summary = {key: val for key, val in report.items() if key not in hidden}
            if is_matrix:
                summary = {"n_records": len(summary.pop("ids")), **summary}
            print(json.dumps(summary, indent=2))
            return 0
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        if args.command == "plot":
            hybrid = json.loads(Path(args.hybrid).read_text(encoding="utf-8")) if args.hybrid else None
            arch = args.architecture
            matrix_ids = [item.strip() for item in args.matrix_ids.split(",") if item.strip()] or None
            if matrix_ids and not is_matrix:
                raise ValueError("--matrix-ids requires --architecture cmfm")
            if args.profile is not None and args.style is not None:
                raise ValueError("Named profiles are read-only; --profile cannot be combined with --style")
            active_profile = args.profile or "demo"
            demo_compatible = not (
                args.select or args.group_by or args.response_facies or args.facies_focus or
                args.export_facies_views or args.style or args.panel_gap is not None or
                args.mode != "P" or hybrid is not None or
                args.ternary_backend != "matplotlib" or args.density != "auto")
            if args.layout == "demo" and demo_compatible:
                from .demo_layout import render
                render(data, cfg, out, Path(args.data).parent.name,
                       profile=active_profile, architecture=arch, matrix_ids=matrix_ids,
                       stem=None if arch == "dtpm" else arch.upper())
                return 0
            density = {"auto": None, "on": True, "off": False}[args.density]
            selected = [item.strip() for item in args.select.split(",") if item.strip()]
            response_facies = (json.loads(Path(args.response_facies).read_text(encoding="utf-8"))
                               if args.response_facies else None)
            if (args.facies_focus or args.export_facies_views) and response_facies is None:
                raise ValueError("Facies focus and export require --response-facies")
            visual_style = args.style
            if active_profile != "demo":
                from .profiles import resolve_profile
                visual_style, _ = resolve_profile(active_profile, arch)
            fig, _ = plot(data, cfg, selected_ids=selected, density=density,
                          density_bins=args.density_bins,
                          density_method=args.density_method,
                          density_classes=args.density_classes,
                          density_geometry=args.density_geometry,
                          group_by=args.group_by, response_facies=response_facies,
                          panel_gap=args.panel_gap,
                          ternary_backend=args.ternary_backend, style=visual_style,
                          mode=args.mode, hybrid=hybrid, architecture=arch,
                          matrix_ids=matrix_ids)
            if args.facies_focus:
                if fig.dtpm_facies is None:
                    raise ValueError("--facies-focus requires --response-facies")
                fig.dtpm_set_facies(args.facies_focus)
            export = fig.dtpm_style["export"]
            for fmt in export["formats"]:
                save_figure(fig, out / f"{arch.upper()}.{fmt}", dpi=export["dpi"],
                            bbox_inches=export["bbox_inches"], transparent=export["transparent"])
            if hasattr(fig, "dtpm_density_scale"):
                scale = fig.dtpm_density_scale
                (out / "density_summary.json").write_text(json.dumps({
                    "geometry": args.density_geometry,
                    "bins_per_side": args.density_bins,
                    "method": scale.method, "breaks": scale.breaks,
                    "occupied_cells_by_class": scale.cell_counts,
                    "occupied_cells_three_panels": scale.occupied_cells,
                    "record_panel_occurrences": scale.observations,
                    "interpretation": "Each visible record may contribute once in each panel."
                }, indent=2), encoding="utf-8")
            if not is_matrix:
                export_coordinates(report, out / "coordinates.csv")
            if arch != "dtpm":
                from .demo_layout import export_architecture_records
                export_architecture_records(fig, data, cfg, out)
            if fig.dtpm_facies is not None:
                (out / "facies_by_id.json").write_text(
                    json.dumps(fig.dtpm_facies, indent=2, ensure_ascii=False), encoding="utf-8")
            if args.mode == "H":
                (out / "hybrid_by_id.json").write_text(json.dumps({
                    "calibration_source": fig.dtpm_hybrid_calibration_source,
                    "values_by_id": fig.dtpm_hybrid_by_id
                }, indent=2), encoding="utf-8")
            if args.export_facies_views:
                export_facies_views(fig, out / "facies_views", prefix="DTPM_facie" if arch == "dtpm" else f"{arch.upper()}_facies")
            return 0
        target = load_target(args.target)
        matched = query_target(data, cfg, target)
        export_coordinates(matched, out / "target_matches.csv") if matched["rows"] else (out / "target_matches.csv").write_text("record_id\n", encoding="utf-8")
        (out / "target_summary.json").write_text(json.dumps({key: val for key, val in matched.items() if key != "rows"}, indent=2), encoding="utf-8")
        return 0
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
