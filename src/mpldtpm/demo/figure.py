"""Generate the self-contained synthetic Demo capability gallery."""

import argparse
import json
from pathlib import Path
import shutil

from ..architectures import load_matrix_config
from ..demo_layout import render
from ..profiles import PROFILE_NAMES
from ..query import load_target, query_target
from ..schema import load_config
from ..validation import export_coordinates, read_csv, validate


CASE = Path(__file__).resolve().parent


def build(out: Path) -> dict:
    """Export visual and numeric demonstrations from one fixed synthetic input."""
    rows = read_csv(CASE / "data.csv")
    config = load_config(CASE / "config.yaml")
    report = validate(rows, config)
    out.mkdir(parents=True, exist_ok=True)
    export_coordinates(report, out / "coordinates.csv")
    facies = json.loads((CASE / "facies.json").read_text(encoding="utf-8"))
    first = rows[0]
    reference = [{"id": "DEMO-REFERENCE", "label": "Synthetic reference row",
                  "status": "proposed",
                  "inputs": {spec.name: float(first[spec.name]) for spec in config.input_specs},
                  "responses": {spec.column: float(first[spec.column])
                                for spec in config.responses}}]
    for profile in PROFILE_NAMES:
        render(rows, config, out / "profiles" / profile, "Demo",
               profile=profile, response_facies=facies,
               reference_points=reference, view_label="four illustrative facies")

    # The same data, facies and profiles under the two alternative architectures.
    matrix_rows = json.loads((CASE / "matrix_data.json").read_text(encoding="utf-8"))
    matrix_config = load_matrix_config(CASE / "matrix_config.yaml")
    pair = ["MATRIX-01", "MATRIX-02"]
    for profile in PROFILE_NAMES:
        render(rows, config, out / "trpm" / profile, "Demo", profile=profile,
               response_facies=facies, reference_points=reference, architecture="trpm",
               view_label="four illustrative facies")
        render(matrix_rows, matrix_config, out / "cmfm" / profile, "Demo", profile=profile,
               response_facies=facies, architecture="cmfm", matrix_ids=pair,
               view_label="two records with equal summary classes")

    facies_dir = out / "facies"
    facies_result = render(rows, config, facies_dir, "Demo",
                           response_facies=facies, reference_points=reference,
                           export_views=True, view_label="four illustrative facies")
    shutil.copyfile(facies_dir / "Demo_Demo_layout.png",
                    facies_dir / "facies_and_reference.png")
    facies_summary = {key: value for key, value in facies_result["facies"].items()
                      if key in ("labels", "counts", "facies_count", "occupied_facies_count")}

    density_dir = out / "density"
    density_result = render(rows, config, density_dir, "Demo", density=True,
                            view_label="shared density scale")
    shutil.copyfile(density_dir / "Demo_Demo_layout.png", density_dir / "density.png")
    shutil.copyfile(density_dir / "density_summary.json", density_dir / "summary.json")

    selection_dir = out / "selection"
    render(rows, config, selection_dir, "Demo", selected_ids=["DEMO-001"],
           response_facies=facies, reference_points=reference,
           view_label="record DEMO-001 selected")
    shutil.copyfile(selection_dir / "Demo_Demo_layout.png",
                    selection_dir / "selected_and_focused.png")

    group_dir = out / "groups"
    render(rows, config, group_dir, "Demo", group_by="scenario",
           view_label="three synthetic scenarios")
    shutil.copyfile(group_dir / "Demo_Demo_layout.png", group_dir / "scenarios.png")

    target = load_target(CASE / "target.yaml")
    matches = query_target(rows, config, target)
    target_dir = out / "target"
    render(rows, config, target_dir, "Demo", response_facies=facies, target=target,
           view_label="records inside a synthetic target")
    shutil.copyfile(target_dir / "Demo_Demo_layout.png", target_dir / "target.png")
    render(matrix_rows, matrix_config, out / "target_cmfm", "Demo", response_facies=facies,
           architecture="cmfm", target=target, view_label="records inside a synthetic target")
    if matches["rows"]:
        export_coordinates(matches, target_dir / "matches.csv")
    (target_dir / "summary.json").write_text(json.dumps({
        "target": target, "n_matches": matches["n_matches"]}, indent=2),
        encoding="utf-8")
    manifest = {
        "case": "Demo", "synthetic": True,
        "generator": "numpy.default_rng", "seed": 20261208,
        "n_records": report["n_records"], "n_input_exclusions": report["n_above_upper"],
        "max_normalized_roundtrip_error": report["max_normalized_roundtrip_error"],
        "profiles": list(PROFILE_NAMES), "facies": facies_summary,
        "density_occurrences": density_result["density_occurrences"],
        "target_matches": matches["n_matches"],
        "architectures": ["dtpm", "trpm", "cmfm"], "n_matrix_records": len(matrix_rows),
        "capabilities": ["reversible coordinates", "five profiles", "density",
                         "categorical groups", "illustrative bivariate facies",
                         "linked facies views", "synthetic reference point",
                         "record selection", "display-axis focus",
                         "exact supplied-response target query",
                         "target region with its records outlined"],
        "warning": "All values and thresholds are synthetic demonstrations.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv=None):
    """Build the five-profile gallery and companion outputs from bundled Demo data."""
    parser = argparse.ArgumentParser(
        description="Build the five-profile synthetic mpldtpm Demo gallery")
    parser.add_argument("--out", type=Path, default=Path.cwd() / "Demo_output",
                        help="Gallery directory (default: ./Demo_output)")
    args = parser.parse_args(argv)
    print(json.dumps(build(args.out), indent=2))


if __name__ == "__main__":
    main()
