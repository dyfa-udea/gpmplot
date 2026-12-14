# Code and output architecture

This document describes the current local implementation. The input panels (triangles in DTPM, ratio rhombi in TRPM, joint matrices in CMFM) and the response diamond share record IDs, but each panel has its own mathematical coordinates. The response diamond uses supplied response values; no response model is fitted by the plotting package.

| Module | Responsibility | Inputs and outputs |
| --- | --- | --- |
| `__init__.py` | Define the stable Python import surface. | Public functions and types from the modules below. |
| `api.py` | Provide concise encode/decode calls using validated configuration. | Original-unit input arrays and configuration to encoded inputs and back. |
| `schema.py` | Parse and validate the six-input/two-response configuration. | YAML to immutable configuration objects. |
| `encoding.py` | Normalize and close each input triplet; preserve group magnitude, empty-group status, and above-bound flags; decode to original units. | Six input columns to reversible arrays and back. |
| `geometry.py` | Convert ternary shares and two normalized responses to and from panel coordinates. | Dimensionless shares or original-unit responses to Cartesian coordinates. |
| `validation.py` | Validate IDs and supplied data, check the input round trip, and export exact coordinates. | CSV or records to a report and coordinate CSV. |
| `axis_scale.py` | Select display focus ranges and axis metadata without changing original values. | Validated rows and configuration to focused display positions. |
| `diagram_style.py` | Build the Matplotlib panels and draw frames, scales, grids, labels, and fills. | Style and configuration to Matplotlib artists. |
| `density.py` | For DTPM and TRPM, assign observations to affine cells and classify occupied-cell counts using a shared scale. | Panel coordinates to a patch collection and frequency summary. |
| `categories.py` | Assign deterministic category colors and build the category legend. | Record categories and marker styles to color maps and legend artists. |
| `points.py` | Draw the records of a panel one by one or as a batch, keeping order, area, color and ID. | Display rows and marker settings to artists and `PointBatch` objects. |
| `interaction.py` | Mark a clicked record in all panels and show its values. | A figure and its records to an mplcursors cursor. |
| `facies.py` | Classify supplied responses and draw facies regions, boundaries and legend. | Rows and rules to classes by ID and artists. |
| `target_view.py` | Draw a response target and outline its records. | Two intervals to artists and `fig.dtpm_target`. |
| `plotting.py` | Join validation, display coordinates, drawing, facies, density, and record-ID linkage. | Data/configuration/style to `(fig, axes)`. |
| `architectures.py` | Encode/decode TRPM ratios, validate and build joint matrices, derive EO six-class summaries, find hidden pairs. No drawing. | Records to arrays and dictionaries by ID. |
| `crossing.py` | Compute what the totals of a joint matrix hide: crossing index, expected cells, possible ranges, grouped matrices and their six totals. No drawing. | Matrices to arrays, records and configurations. |
| `layers.py` | Check and draw the optional crossing, third-ratio, outcome and path layers over a finished figure. | Layer requests to artists and `fig.dtpm_layers`. |
| `ratio_view.py` | TRPM positions, linear focus and rhombus frame, used by the DTPM drawing path in `plotting.py`. | Validated rows to display rows and frames. |
| `legends.py` | Draw the borders of the legend boxes and stack the color bars below them. | A finished figure and its style to adjusted artists. |
| `companions.py` | Write the coordinate, facies, target, density, matrix and probability files of a figure. | A figure and its records to CSV and JSON. |
| `export.py` | Write repeatable PNG, SVG and PDF files; close figures after an error. | Figure and path to file. |
| `magnitude.py` | Marker area for the group sum and the legend of records without a position. | Validated rows and style to area factors and legends. |
| `matrix_view.py` | CMFM figure: matrices linked to the response diamond through shared style, facies and legend helpers. | Matrix records to `(fig, axes)`. |
| `modes.py` | Enforce the opt-in G/P/H semantics; H colors supported response markers with a supplied probability and stores the calibration declaration. | Two declared descriptors and optional probability/support columns to figure metadata and a display-only layer. |
| `facies_view.py` | Highlight a selected facies in all panels and export matched-scale views. | A figure of any architecture to radio controls, figures, and an index JSON. |
| `reference.py` | Add sourced reference markers using original-unit inputs and supplied responses. | Reference specifications to linked artists and audit metadata. |
| `query.py` | Filter records of any architecture in two supplied-response intervals. | Target YAML and validated rows to exact memberships. |
| `style.py` | Merge and validate reproducible public visual settings. | Default and partial style to a resolved style. |
| `profiles.py` | Resolve five protected presentation profiles from the bundled Demo baseline and verify their source hashes. | Profile name to fresh style and presentation copies. |
| `proportional.py` | Place the panels and side scales of the proportional layout; shared by `demo_layout.py`, P02 and the case examples. | A plotted figure and a presentation to positioned axes and labels. |
| `demo_layout.py` | Render the proportional default figure for arbitrary cases. | Data, configuration, profile and output directory to PNG/SVG/PDF, coordinates and manifest. |
| `cli.py` | Expose Demo generation, validation, plotting, and target queries in the command line. | Files and options to English reports and exports. |
| `benchmark.py` | Produce deterministic comparison diagnostics for research checks. | Configured cases to metrics and figures. |
| `demo/generate.py`, `demo/figure.py` | Regenerate the synthetic reference data and export the capability gallery. | Fixed seed and bundled Demo configuration to reproducible files. |
| `p02/figure.py` | Reproduce the packaged P02 observed-data example. | Published observations and JSON settings to English figures and companion files. |

`demo/` contains the 60-row synthetic CSV, 24 synthetic joint matrices, generator, configuration, illustrative facies and target JSON/YAML, and protected presentation sources. `p02/` retains the published observational example and its provenance as historical research material. `tests/` checks reversible encoding, geometry, styling, density, facies linkage, the CLI, and generated English Demo output. `examples/` contains older synthetic fixtures, a tutorial, and source-attributed research cases.

The generic plotting defaults live in `style.py`. `demo/style.json` and `demo/presentation.json` define the protected proportional baseline; `profiles.py` applies distinct color and marker overrides to four alternative profiles. The `geopropmap demo` gallery applies each profile to its main facies figure and uses the default profile for companion layers. The CLI `plot` route and `render_profile()` use the same proportional geometry with every layer; `--layout standard` uses the generic geometry, where a named profile supplies only style settings.

The modules use Python standard-library code, NumPy, Matplotlib, and PyYAML. Interactive point picking optionally uses mplcursors. P02 reads CSV through Python's standard library. SciPy, scikit-learn, and pandas are not runtime dependencies of the package. No D-Piper module is imported or bundled. The public name `piper_cell_collection` and CLI choice `piper` are compatibility identifiers for the local affine-cell implementation.

[PARAMETERS.md](PARAMETERS.md) documents the style keys specific to TRPM and CMFM.

The software remains GPL-3.0-only while its historical provenance is reviewed; see [NOTICE.md](NOTICE.md). This architecture inventory is not a legal clean-room certification. Scientific antecedents, source data, and externally sourced thresholds remain attributed in research materials.

## Numerical invariants

- Each valid source record has one stable ID and retains the original input and response values.
- In DTPM and TRPM, input triplet closure is reversible when the group magnitude is retained.
- Each nonempty input group maps inside its equilateral triangle (DTPM) or ratio rhombus (TRPM); each supplied response pair maps independently into the diamond.
- Display focus changes coordinates shown on the figure, not archived source values.
- Every valid observation belongs to exactly one density cell per visible panel. The sum of cell counts equals the number of displayed observations for that panel.
- A facies changes point color or opacity by ID, not a response value or panel position.
- TRPM retains both group magnitudes and explicit undefined-ratio flags; the display sentinel at `u=1` does not represent an observed `v`.
- A cell never leaves the range given by its totals; the crossing index is 0 when rows and columns combine in proportion. Both are computed from supplied cells and are never used to fill a missing one.
- Optional layers change marker area, color or annotations, not positions, classes or counts.
- CMFM displays measured or traceably supplied joint cells; equal marginals or six-class aggregates do not imply equal matrices.
- Mode G shows input descriptors, and mode H shows supplied per-record probabilities only. Neither mode infers antimicrobial activity or a continuous probability surface.

## Output language

Default figure titles, axis labels, legends, selectors, explanatory text, and generated companion filenames use English. Original column names, IDs, units, source titles, and scientific names are data and retain their source spelling. User-supplied configuration may intentionally specify a different language.
