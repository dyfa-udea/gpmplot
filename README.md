# mpldtpm 0.5.0.dev0 — local development version

`mpldtpm` draws three linked diagrams for two supplied responses: dual-ternary property mapping (DTPM), triple-rhombus property mapping (TRPM), and composition matrix–facies mapping (CMFM). Together they form geometric property mapping (GPM). DTPM shows two groups of three inputs in ternaries, TRPM shows the same groups as conditional ratios, and CMFM shows an observed joint matrix. The package does not fit a prediction model. The response diamond uses the two supplied response values; its position is independent of the positions in the input panels. The package retains original values, units, record IDs, and reversible input encoding.

This version is local. It has no public package release or DOI. Scientific precedents belong in the research article; source data and thresholds keep their own citations. [NOTICE.md](NOTICE.md) records the software provenance review, and [ARCHITECTURE.md](ARCHITECTURE.md) explains each module and its dependencies.

## Install and run

Install from this directory with `python -m pip install .`. Optional extras are `mpldtpm[ternary]` for native mpltern axes, `mpldtpm[interactive]` for point picking, and `mpldtpm[p02]` for the bundled P02 example. The default drawing backend is Matplotlib.

```bash
python -m mpldtpm.demo.figure --out Demo_output
mpldtpm demo --out Demo_output
python -m mpldtpm.cli plot --data src/mpldtpm/demo/data.csv --config src/mpldtpm/demo/config.yaml --out output
```

**Demo is the synthetic reference case for new tests and tutorials.** The CLI `plot` command uses its proportional presentation by default: tall response diamond, adjacent triangles, external side scales, panel markers and 220 dpi export. Selection, facies, category grouping, density, targets, modes, panel gap, and partial `--style` files keep this presentation. Use `--layout standard` for the generic layout; `--ternary-backend mpltern` selects it because the proportional layout draws its own scales. In the standard layout `--profile` supplies only the visual style. `--density auto` is off in the proportional layout and follows the 40-record rule in the standard one. Demo does not transfer its illustrative thresholds to other cases. The Python `plot()` API retains its existing Matplotlib artist layout.

## Visual profiles

Select a complete proportional-layout profile with `--profile NAME` or the `profile=` argument of `render_profile`. The proportional default is `demo`; the CLI standard layout without `--profile` uses the generic style defaults. The five built-in profiles are read-only: the API returns fresh copies, bundled Demo source files are checked against SHA-256, and profile outputs cannot be written inside the installed package. Each proportional render exports a `profile_manifest.json` with its resolved style, presentation geometry, export settings, and explicit facies status. For a custom visual configuration, pass `--style custom.json`: its partial changes apply to a copy of the Demo style, or of the generic style with `--layout standard`, and never overwrite a named profile. Operating-system permissions, not the library, control whether installed files can be deleted outside the application.

| Profile | Intended use | Main visual choices |
| --- | --- | --- |
| `demo` (default) | Synthetic reference and tutorials | Green and terracotta facies, vertical density colorbar, 220 dpi. |
| `journal` | Article figures | Muted blue/violet facies, lighter grid, 300 dpi. |
| `high_contrast` | Reading and projection | Saturated blue/yellow/magenta/turquoise facies, dark outlines, 220 dpi. |
| `grayscale` | Monochrome print | Gray fills and markers; circle, triangle, and diamond still distinguish panels; 300 dpi. |
| `exploratory` | Screen inspection | Violet/pink/turquoise/lime facies, larger markers, 160 dpi. |

For article submission, `journal` is the provisional recommendation over `demo`: its lighter grid and 300 dpi export should remain clearer after reduction. Check the target journal's figure dimensions and print reproduction before final selection. A profile changes presentation only; source data, units, coordinates, response bounds, and classifications remain tied to the case configuration. Facies thresholds and reference points require case-specific evidence and are never copied from Demo.

```bash
python -m mpldtpm.cli plot --data examples/cases/P06/data.csv --config examples/cases/P06/config.yaml --profile journal --out output/P06
```

The same operations are available through `load_config`, `read_csv`, `encode`, `decode`, `validate`, `plot`, `export_coordinates`, `query_target`, and the other public functions in `src/mpldtpm/__init__.py`. `plot` returns `(fig, axes)` in `(A, B, R)` order. `fig.dtpm_artists`, `fig.dtpm_style`, and the Matplotlib axes allow further editing. `scatter` is an alias of `plot`.

## Data and coordinates

Configuration declares three inputs per group, two responses, units, response origin, and explicit bounds. The encoder normalizes each input against its configured bounds, closes each group to a ternary proportion, and stores the group magnitude separately. Empty groups retain magnitude zero and are omitted from their triangle. Values above the configured input bounds remain in the coordinate export but are omitted from the default plot and target query. Validation rejects duplicate IDs, missing columns, invalid inputs, and nonfinite responses.

Ternary axes use two percentages. Inputs in one shared unit show their actual share (`%`). Inputs with different units are scaled 0–1 between declared limits before closure and show a focal percentage (`focal %`), with the limits in the axis title; it is not a physical percentage of temperature, time, or thickness. Marker area shows the sum of the scaled inputs, which the closure removes, and a legend lists any record without a position. See [PARAMETERS.md](PARAMETERS.md). Original values and units are recoverable by record ID. The response diamond keeps the configured physical response units. The coordinate export includes original inputs, units, group magnitudes, three panel coordinates, and exclusion flags.

`--auto-axes all` or a comma-separated list from `A1,A2,A3,B1,B2,B3,R1,R2` enlarges the occupied display window, keeps actual values on the ticks, and does not alter source values. `panel_gap` specifies the horizontal gap between the two inner triangle bases divided by the common panel side length. `figsize` is in inches. Plot widths and fonts use Matplotlib points; marker area uses points squared.

## Visual configuration

### Three architectures, one visual system

`plot(..., architecture=...)`, `render_profile(..., architecture=...)` and `--architecture` accept `dtpm` (default), `trpm` and `cmfm`. All three use the same response diamond, colors, markers, fonts, legends, facies, groups, modes and five named profiles; the proportional layout defaults to `demo` for each of them.

- **TRPM** takes the same data and configuration as DTPM. Each input triangle becomes a rhombus with two conditional ratios, `u = z₁/(z₁+z₂+z₃)` and `v = z₂/(z₂+z₃)`, shown as percentages. The order of the three variables in the configuration therefore defines the ratios. TRPM accepts selection, density, groups, facies, reference points, `panel_gap`, `figsize` and interaction; it has no mpltern backend. If `z₂+z₃ = 0`, `v` is undefined: the record is drawn as an open marker at the middle of the edge and is flagged in `coordinates.json`. Ratio axes can be focused with `axis_autoscale` keys `AU`, `AV`, `BU`, `BV`; the focus is linear, so its ticks remain true ratios.
- **CMFM** takes one observed joint matrix per record through `MatrixConfig` (JSON records and YAML). `matrix_ids=[...]` or `--matrix-ids` selects the matrices to compare; each one shares its color and ID with its marker in the response diamond. Cells must be finite and nonnegative, with a total of at most one when `basis` is `fraction`. For another basis the color range follows the largest supplied cell. The library never infers cells from totals. With `interactive=True`, clicking a marker replaces the first matrix. CMFM has no density layer.

`matrix_records(...)` builds CMFM records from a long table with one component per line and rejects unreported cells unless `missing="zero"` is stated. `find_hidden_pairs(...)` lists records that a summary makes alike but whose matrices differ; its limits are descriptive choices and its pairs are not independent. Its default summary requires a 3 × 4 matrix; pass `summary=` for another shape.

`plot(..., mode="P")` retains the prior supplied-response behavior. `mode="G"` requires both configured upper coordinates to be tagged `descriptor` or `geometric`; their labels describe chemical or other input descriptors and do not imply efficacy. `mode="H"` uses the same descriptor axes plus a `hybrid` mapping with `probability_column`, `support_column`, and `calibration_source`. It colors upper record markers by a supplied 0–1 probability, marks unsupported records separately, and exports the declaration and values by ID. The library checks ranges and IDs but cannot verify the declared calibration; no probability surface is interpolated. CLI users pass `--mode` and, for H, `--hybrid path.json`. Style keys under `modes` control the color scale, unsupported color, and colorbar. Mode P remains the default for all legacy calls.

`style.architectures` holds only what DTPM has no equivalent for: titles, footers, ratio labels and their positions, the undefined-ratio marker, and the matrix region, columns, gaps, colors, number format, totals, links and colorbar. `matrix_cmap: null` derives the color scale from the active profile. [PARAMETERS.md](PARAMETERS.md) lists every key with its default, unit and meaning. Everything else comes from the shared style blocks. `render_profile` also accepts `style_overrides` and `presentation_overrides` as partial mappings; they act on a copy, and the manifest marks the figure as `customized`.

Generic visual defaults are in `src/mpldtpm/style.py`; the protected proportional Demo baseline is in `src/mpldtpm/demo/style.json` and `presentation.json`, with named-profile changes in `profiles.py`. A partial mapping in `plot(..., style=...)` or JSON passed with `--style` overrides selected generic keys; unknown keys are rejected. The blocks include `canvas`, `frame`, `text`, `markers`, `density`, `target`, `legend`, `facies`, `facies_view`, `reference_marker`, `side_axes`, `top_texts`, `bottom_texts`, and `export`. `examples/style_custom.json` shows a partial override. Frame and side-axis parameters control fills, outlines, grids, ticks, labels, positions, colors, and line styles without changing data coordinates. `legend.anchor` uses dimensionless figure fractions and marks the corner named by `legend.location`; all five built-in profiles place the legend's upper-left corner at `[0.61, 0.82]` beside the diamond. `density.colorbar_position` gives `[left, bottom, width, height]` in figure fractions and `density.colorbar_orientation` accepts `horizontal` or `vertical`; the Demo baseline uses `[0.755, 0.45, 0.014, 0.30]` and `vertical`, while the generic default remains horizontal. `annotate_side()` draws a scale and title parallel to a panel side.

With more than 40 drawable records, `plot` uses a density display by default. Set `density=True/False` or `--density on/off` to override it. `density_bins` defaults to 12. The default geometry is Matplotlib hexagons. `--density-geometry piper` is a retained compatibility name for an affine cell grid that follows the two triangles and response diamond. The current implementation is local to DTPM. `linear`, `geometric`, `quantile`, `standard_deviation`, and `log` frequency scales use one shared three-panel scale; colors never change stored coordinates or record counts. The density summary exports breaks, occupied cells, and observations. `--select ID` highlights one record in all three panels.

Above 200 unselected records, each panel draws them as one Matplotlib collection instead of one artist per record. Positions, areas, colors, order, facies focus and clicks are the same; `style.markers.batch_threshold` sets the limit, and `null` disables it. `fig.dtpm_artists["points"]` maps individual artists to IDs, and `fig.dtpm_artists["batches"]` holds the collections with their IDs. CMFM always uses individual markers.

`--target target.yaml` or `plot(..., target=[[low, high], [low, high]])` draws two closed response intervals in the diamond and outlines the records inside them in every panel with individual or batched points. Membership is the exact result of `query_target`, which also accepts CMFM records; no optimization or inference is involved. `target_by_id.json` stores the intervals and IDs.

Variables appear with their optional `label` from the configuration, or with the column name without underscores. `with_labels(config, {...})` and `--labels names.json` change the names shown without editing the configuration.

`--group-by COLUMN` assigns deterministic colors to observed categories. A legend shows categories and, when marker styles differ, the panel marker for each category. `group_by` and `response_facies` cannot be combined.

### Layers that link the three diagrams

DTPM and TRPM show row and column totals; CMFM shows the cells. `crossing` tells how much each record loses in the totals, so the reader knows when the matrix is needed. `third_ratio`, `outcome`, `paths` and the facies `transition` add a further ratio, a recorded result, changes between records, and the records near a threshold.

```python
from mpldtpm import group_matrix, margin_records, plot

totals, six_inputs = margin_records(*group_matrix(records, config, column_groups=groups))
plot(totals, six_inputs, crossing="crossing", response_facies=facies,
     outcome={"column": "active", "positive": "yes"}, paths=[["S-1", "S-2"]])
```

From the command line: `--crossing`, `--third-ratio`, `--outcome` and `--paths`. Definitions, limits and settings are in [PARAMETERS.md](PARAMETERS.md#optional-layers-what-the-totals-hide-results-and-changes); `mpldtpm demo` writes an example in `layers/`.

## Response facies and reference points

`response_facies` classifies one or two **supplied** responses. Each axis rule gives `response`, `kind`, strictly increasing `thresholds` in the original unit, and one `label` per resulting interval. A value equal to a threshold belongs to the lower interval. Optional `source`, `value_origin`, and `uncertainty` fields document provenance. The total facies count is the product of the selected axis class counts. `fig.dtpm_facies` and the JSON export contain labels, ID assignments, counts, occupied and empty facies, intervals, and observed means. These are classifications of supplied records, not estimated continuous regions.

`style.facies.colors` gives one color per combination; `fill_colors`, `fill_alpha`, and `boundary_styles` control diamond regions and dividing lines. Linked records keep the same facies color in A, B, and R. A user-defined `add_reference_points(fig, axes, config, points, style=...)` accepts original-unit inputs, supplied responses, source, status, label, and a configurable marker. It does not calculate the response from inputs.

With facies enabled, `fig.dtpm_set_facies(label)` highlights one class in all panels and dims the others; `None` restores the full view. `add_facies_selector(fig)` shows a Matplotlib radio control with `All` and each class. `style.facies_view` controls alpha, z-order, selector appearance, and export settings. `export_facies_views(fig, directory)` saves a matched-scale PNG/SVG/PDF view for each occupied class, a contact sheet, and an index with record IDs. The active class is highlighted in the exported legend. The independent reference marker remains visible in each view.

## Demo and historical P02

The bundled [Demo case](src/mpldtpm/demo/README.md) is the reference for functionality and tests. It generates 60 artificial rows from a fixed seed and demonstrates the five profiles, reversible coordinates, density, scenario groups, illustrative facies, matched facies views, a synthetic reference marker, record selection, display-axis focus, and exact target lookup. Run `mpldtpm demo --out Demo_output` to export the gallery and manifest. All five main profile figures show the four illustrative facies. The companion facies views, density, groups, and selection share the proportional layout and default `demo` profile; `render_profile(...)` can apply any named profile to these layers. Density and category layers intentionally encode different information, so they do not color their points by facies. The generated responses have no predictive relationship to the inputs. P02 remains a historical research example and no longer serves as a software test fixture.

The bundled [P02 example](src/mpldtpm/p02/README.md) contains 68 published observations, original-unit input and response configuration, four observed moisture/hardness facies, presentation settings, and a calculated optimum reference. The 14% moisture line is conditional on the specified Codex product category. The 11.14 N hardness line is an exploratory reference from the source study, not an instrumental standard. These thresholds must be reassessed for any other product or measurement method.

```bash
python -m mpldtpm.p02.figure --ternary-backend mpltern --auto-axes all --bivariate-facies --export-facies-views --output-dir P02_output
python -m mpldtpm.p02.figure --show --bivariate-facies
```

The second command requires a graphical Matplotlib backend and enables interactive ID selection and the facies selector. `--facies-focus LABEL` selects a class for a static output. `--hide-facies-selector`, `--hide-legend`, `--hide-top-texts`, and `--hide-bottom-texts` control visible elements. `--presentation` accepts a JSON override for P02 labels, layout, legend, and export. Every generated figure label and companion output filename uses English by default.

The other example cases under `examples/cases/` demonstrate held-out data from their cited sources. Their examples do not establish prospective prediction accuracy. The tutorial is in `examples/tutorial.ipynb`. See [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) for remaining publication and provenance tasks.
