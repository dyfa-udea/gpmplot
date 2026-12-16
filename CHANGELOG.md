# Changelog

## 1.0.0 — first public release, 2026-12-16

- Version 1.0.0 of the code in 0.5.0.dev0, with no change to functions, defaults or outputs.
- Authors recorded in `CITATION.cff` and `pyproject.toml`.
- The two tests of interactive point picking are skipped when the optional extra `gpmplot[interactive]` is not installed, and the CI workflow installs that extra so they still run there.
- `.gitattributes` keeps the exact bytes of the bundled Demo `style.json`, `presentation.json` and `data.csv`. Git had converted their line endings on Linux checkouts, so their SHA-256 integrity check and the Demo regeneration test failed there.

## 0.5.0.dev0 — group-sum legend title, 2026-12-15

- The default marker-area legend for scaled groups is titled "Group sum (scaled inputs, 0–1 each)" instead of "Intensity (sum of 0–1 inputs)", the term the article uses. Only the default title changes; `magnitude.legend_title` still overrides it.

## 0.5.0.dev0 — documentation cleanup, 2026-12-15

- Documentation, docstrings and messages call the response panel a rhombus, as the article does. Style keys and functions keep `diamond` in their names, so configurations and code are unchanged.
- Remove references to internal research documents from docstrings, tests and example notes.
- Remove `p02_audit_output/`, a generated P02 output that no file used. `python -m gpmplot.p02.figure` regenerates it.

## 0.5.0.dev0 — round tick values, 2026-12-14

- Add `side_axes.round_ticks`. Ticks and grid lines are then placed at round values (for example 70, 75 and 80%) inside each display window, instead of at fixed fractions of the axis. Records keep their positions.
- The setting is off by default, so other figures are unchanged.

## 0.5.0.dev0 — legend borders, horizontal color bars and tight margins, 2026-12-14

- Add `legend.frame_all`, `border_color`, `border_width` and `border_square` for the borders of all legend boxes.
- Add the style block `colorbar`: `orientation`, `placement` (beside its panel or below the legend box), `legend_gap`, `thickness` and `length`. It applies to the density, matrix, third-ratio, measured-quantity and probability scales.
- Add `export.crop_to_content`, which removes the blank margins left by hidden texts.
- Fix a stray marker at the lower left corner of the canvas in figures with more than 200 records per panel. It was almost invisible, but it enlarged the exported figure.
- Fix density maps in PDF files: with Matplotlib 3.11 the hexagons at negative panel coordinates were missing. PNG and SVG files were complete.
- The new settings are off by default, so other figures are unchanged.

## 0.5.0.dev0 — new name, Matplotlib only, 2026-12-14

- The library, the import package and the command are now called `gpmplot` (geometric property mapping). They were `mpldtpm` until 2026-12-14 and `geopropmap` until 2026-12-15. There is no alias: change `import mpldtpm` or `import geopropmap` to `import gpmplot`. Diagram names, functions, data and coordinates are unchanged.
- Remove the optional second drawing backend: the argument `ternary_backend`, the option `--ternary-backend`, the style key `frame.native_title_pad` and the extras `ternary` and `p02`. Matplotlib already drew every panel by default, so default figures are unchanged.
- Fix the packaged P02 example, which stopped with a `NameError` while writing its captions.

## 0.5.0.dev0 — color by a measured quantity, 2026-12-14

- Add the argument `color_value` to `plot`, `render_profile` and the command line. It colors the markers of every DTPM or TRPM panel by one quantity and draws its color bar.
- The target legend can name the records inside and outside the target and carry a title and a border (`target.legend_member_label`, `legend_other_label`, `legend_title`, `legend_frame`).
- Both are off by default. Earlier figures and coordinates are unchanged.

## 0.5.0.dev0 — general diagram names, 2026-12-13

- The names are now dual-ternary property mapping (DTPM), triple-rhombus property mapping (TRPM) and composition matrix–facies mapping (CMFM). The default figure titles no longer say FOOD MAP. Acronyms, functions, files, data and coordinates are unchanged.

## 0.5.0.dev0 — layers that link the three diagrams, 2026-12-13

- Axis titles now carry only the variable name and the kind of percentage in every diagram. The limits of scaled inputs and the meaning of the TRPM axes moved to the note below the figure. This changes the text of earlier DTPM and TRPM figures, not their data.
- Add `crossing.py`: the share of a joint matrix that its totals hide, the expected cells and the range each cell can take. `group_matrix` adds rows or columns and `margin_records` turns 3 × 3 matrices into DTPM and TRPM records.
- Add the arguments `crossing`, `third_ratio`, `outcome` and `paths` to `plot`, `render_profile` and the command line, and `transition` to the facies rules.
- CMFM can mark cells above or below their expected value and write their possible range.
- `markers.selected_by_id` gives a selected record its own edge color and label side, so two close records stay legible.
- Every text and size added by the layers is now a style key. The block `captions` replaces or hides the title, subtitle and notes, and `text.axis_titles` replaces any axis title. The defaults keep the figures unchanged.
- Every layer is off by default. Earlier figures and coordinates are unchanged. The gallery adds `layers/`.

## 0.5.0.dev0 — CMFM color bar, 2026-12-13

- The matrix color bar is now to the right of the response diamond. `architectures.matrix_colorbar_position` still moves it.

## 0.5.0.dev0 — batched markers, drawn targets, one command-line presentation, 2026-12-13

- Draw more than 200 unselected records per panel as one collection. Exporting 5000 synthetic records took 0.6 s instead of 17.8 s on the development computer. `markers.batch_threshold` sets the limit.
- The command line keeps the proportional Demo presentation with selection, facies, groups, density, modes, panel gap and `--style`. Before, those options changed to the generic layout, which remains available with `--layout standard`.
- `plot`, `render_profile` and `--target` draw a response target and outline its records. `query_target` and `query-target` accept CMFM.
- Inputs accept an optional `label`; add `with_labels` and `--labels`. The names of one research case no longer live in the library; they are in `examples/cases/labels.json`.
- Split the drawing code into `points.py`, `interaction.py`, `facies.py`, `target_view.py`, `companions.py` and `proportional.py`. `p02/figure.py` has a `main()` function and no longer runs when imported.
- `density_summary.json` has the same fields from Python and the command line; `occupied_cells` is now `occupied_cells_three_panels`.
- All earlier Demo images and coordinates are byte-identical. The gallery adds `target/` and `target_cmfm/`.

## 0.5.0.dev0 — corrections from the code review, 2026-12-13

- Density cells and their clip now stretch with the response diamond and the TRPM rhombi in the proportional layout; they no longer appear separated or cut.
- The note on synthetic thresholds appears only in Demo. Other cases state that facies follow the declared thresholds.
- Axis numbers in the proportional layout are computed from `side_axes.tick_fractions`. The presentation key `triangle_axis_values` can no longer be overridden.
- Record IDs are compared as stripped text in every layer, so numeric IDs and IDs with surrounding spaces work with selection, facies, and groups.
- `resolve_style` rejects wrong types, negative sizes, invalid colors, and lists of the wrong length, and names the setting.
- Equal input now gives identical SVG and PDF files, as was already the case for PNG.
- `plot` and `render_profile` close the figures they opened when they fail.

## 0.5.0.dev0 — focal percentage, intensity, and actual shares, 2026-12-13

- Separate the focal percentage from axis autoscale. Scaled inputs always read `focal %` with their limits; inputs in one shared unit read `%`.
- Ternary autoscale now enlarges a window equally in all directions, so its ticks show actual values. The earlier method remains as `ternary_scale.autoscale_method="affine_closure"`.
- Marker area shows the group sum removed by closure in DTPM and TRPM, with a legend that also lists records without a position.
- Add the style blocks `ternary_scale` and `magnitude`. This changes the default appearance of DTPM and TRPM; source values, exported coordinates, and facies are unchanged.

## 0.5.0.dev0 — TRPM and CMFM on the DTPM visual system, 2026-12-12

- TRPM now uses the DTPM drawing path. It gains axis ticks and named ratio titles, density, groups, legends, selection labels, facies regions, reference points, panel gap, figure size, interaction, linear ratio focus, and an open marker for undefined ratios. It now omits the same out-of-range records as DTPM; the earlier version drew them.
- CMFM now compares several matrices linked by color and ID to the response diamond, with totals, automatic text contrast, profile-derived colors, facies regions, groups, and optional click selection. Percent or other bases no longer saturate silently at one.
- Both architectures use the five named profiles and the proportional layout, from Python and the command line. `render_profile` accepts partial overrides.
- Add `matrix_records`, `find_hidden_pairs`, `trpm_coordinates`, and a synthetic matrix fixture. `mpldtpm demo` also exports `trpm/` and `cmfm/`.
- Document every TRPM and CMFM key in `PARAMETERS.md`, the arguments of `plot` and `render_profile`, and the command help; extend the tutorial. A test fails if a key or argument lacks its description.
- Unreleased `style.architectures` keys for ratio text and the CMFM canvas were replaced.
- DTPM figures and coordinates are unchanged: 44 Demo PNG, CSV and JSON files are byte-identical to the previous code.

## 0.4.0rc15 — embedded descriptions and command help, 2026-12-10

- Replace the obsolete G3 package description, document the Demo entry point, and clarify CLI help for profile/layout fallback, density options, and the P02 calculated reference. Keep help text legible in Windows consoles. No numerical or plotting behavior changed.

## 0.4.0rc13–rc14 — documentation synchronized with the verified local build, 2026-12-10

- Document the five current palettes, the protected Demo baseline, the shared legend position, the vertical Demo density scale, and the CLI layout boundary. No plotting or numerical behavior changed from rc12.

## 0.4.0rc12 — distinct visual profiles, 2026-12-10

- Keep the accepted `demo` baseline and monochrome `grayscale` profile; give `journal` muted blue/violet, `high_contrast` saturated blue/yellow/magenta/turquoise, and `exploratory` violet/pink/turquoise/lime facies palettes.
- Regenerate the synthetic gallery from the installed wheel and verify five distinct palettes, visible right-side legends, identical coordinates, and 49 passing tests.

## 0.4.0rc7–rc11 — synthetic Demo and visual completion, 2026-12-10

- Make the deterministic 60-record Demo the software test and tutorial reference, add `mpldtpm demo`, and export four illustrative facies, density, groups, selection, target matches, and five protected profiles.
- Use the proportional Demo presentation for the main and companion figures. Move the shared legend beside the diamond and make the Demo density colorbar vertical. Keep the generic colorbar orientation configurable.
- Retain P02 as a historical observed-data example; preserve its source attribution and case-specific thresholds.

## 0.4.0rc4–rc6 — provenance and profile foundations, 2026-12-10

- Replace the formerly adapted density and category implementation with local code; keep compatibility names and the historical provenance notice.
- Add protected profile definitions with bundled-source hash checks and reproducible output manifests.
- Add linked facies focus and matched-scale per-facies exports; draw boundary markers without clipping by default.

## 0.4.0rc3 — English output and documentation audit, 2026-12-10

- Converted bundled P02 figure labels, legends, annotations, selector text, facies labels, reference label, companion filenames, and package documentation to English.
- Documented every public top-level function and class and added an architecture and dependency inventory.
- Replaced pandas use in the packaged P02 example with Python's CSV reader; removed unused analysis extras for pandas, SciPy, and scikit-learn.
- Added an end-to-end test that regenerates P02 and checks English SVG labels and companion filenames.

## 0.4.0rc1 — release candidate, 2026-12-08

- Package the six-input, two-response numerical encoding and Matplotlib figure API for offline use.
- Include deterministic G4 comparison utilities and GPL-3.0 D-Piper adaptation notices.
- Add a source-distribution tutorial, example data, release checks and Windows/Linux CI.
- Keep the one-response and three-response design sketches outside the release API; they are unvalidated proposals.

This is a local release candidate. No PyPI publication, repository tag or archival DOI has been assigned.
