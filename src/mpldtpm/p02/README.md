# P02 observed facies figure

This directory contains the inputs and code needed to regenerate the P02 figure
with four observed moisture/hardness facies. Run from an installed package:

```powershell
python -m mpldtpm.p02.figure --ternary-backend mpltern --style PATH_TO_INSTALLED_PACKAGE/mpldtpm/p02/style_markers_by_panel.json --auto-axes all --bivariate-facies --output-stem P02_DTPM_moisture_hardness_facies --output-dir P02_output
```

`--style` may be omitted: the panel-marker style used for the article figure,
`style_markers_by_panel.json`, is the bundled default. The script accepts
`--data`, `--presentation`, `--style`, and `--output-dir` for controlled variants.
`--facies` accepts a response-rule JSON; the default bivariate rule is
`response_facies_bivariate_observed.json`. The number of regions is derived from
the class counts of the two selected responses. Set `bivariate_facies.colors`
and `bivariate_facies.fill_colors` in the presentation to one color per region.
The facies JSON export contains interval limits, counts, and observed means.
Figure legends abbreviate moisture as `M` and hardness as `Hd`; both thresholds
retain their original units (`%` and `N`).
`--reference-points` accepts a JSON list of named original-unit values for all
six inputs and both supplied responses. The bundled `reference_points.json`
provides the published calculated optimum with observed validation responses.
Its label is "Calculated optimum"; no response is inferred from the input values.
Use `style.reference_marker` or a point's optional `marker` mapping to set its
shape, size, color, edge, alpha, draw order, and clipping. The figure also
exports a `_reference_points.json` audit record with values and units.
Its default data, configuration, and presentation resolve relative to this
directory, so it does not require the research project checkout.

`observed_data.csv` is a byte-for-byte copy of the curated Table 2 data in the
research project, sourced from Natocho, Mugabi, and Muyonga (2024),
DOI 10.1002/fsn3.4167, CC BY 4.0. The source article is authoritative.
CSV SHA-256: `deee193498ba0055cbb820e6262d8db0e40b609891bd7bdef0cb67e82a9f9fb`. The 68
source runs receive IDs `P02-R001` through `P02-R068` at plot time. The facies
are based on measured moisture and dry-strand three-point-bending force. The
14% moisture threshold is conditional on the Codex category of non-fried instant
noodles; 11.14 N is the article's observed optimum hardness (95% confidence
interval ±0.93 N), used only as an exploratory reference, not a hardness standard.

The figure script uses NumPy, Matplotlib, PyYAML, and Python's CSV reader; mpltern is required
when `--ternary-backend mpltern` is selected. Install `mpldtpm[p02]` for its P02
example dependencies. The script does not train models or alter source values.

Facies can be selected across all three panels. `--show --bivariate-facies`
opens a radio control with "All" and one option per facies; its default
visibility is `presentation.json:facies_selector_visible`. Use
`--hide-facies-selector` to suppress that control, or `--facies-focus "LABEL"`
to start with one facies highlighted. `--export-facies-views` writes one PNG,
SVG and PDF per occupied facies, a contact sheet PNG, and an index JSON. Every
view uses the same full P02 data and axis bounds; unselected IDs are dimmed,
not removed. The appearance and export settings are in `style.facies_view`.
The individual view marks its active facies in the legend; the extra rightward
space used for P02 is set by `presentation.json:facies_view_legend_shift`.
