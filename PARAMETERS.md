# Parameters

## Input scales and intensity (DTPM and TRPM)

**Share (%).** Three inputs with the `identity` transform and one shared unit, such as masses in g, are divided by their sum. The ticks show the actual share, also when `axis_autoscale` is on.

**Focal percentage (focal %).** Inputs with different units, such as mm, °C and min, cannot share a triangle directly. Each value is first scaled 0–1 between its declared limits, `z = (x − lower) / (upper − lower)`, and the three `z` are divided by their sum `S`. The focal percentage is `100 z / S`. It describes the balance among the three settings within those limits. It is not a percentage of temperature, time or thickness, and it changes if the limits change; the note below the figure therefore prints them.

**Intensity.** The focal percentage does not keep `S`: all inputs at their midpoint and all at their upper limit give the same position. Marker area shows `S`, from 0 to 3 for three scaled inputs. Position, area and limits together define the original values. A record with the three inputs at their lower limit has `S = 0` and no position; the legend lists it.

**Autoscale** is a separate function that spreads crowded points. It enlarges a window of the triangle equally in all directions.

| Key | Default | Meaning |
| --- | --- | --- |
| **`ternary_scale.autoscale_method`** | `subtriangle` | `subtriangle` keeps actual values on the ticks. `affine_closure` is the earlier method, which stretches each component; its axes read `display %`. |
| **`ternary_scale.share_label`** | `%` | Axis text for inputs in one shared unit. |
| **`ternary_scale.transformed_label`** | `focal %` | Axis text for inputs scaled 0–1. |
| **`ternary_scale.bounds_visible`** | `true` | Print the limits and unit of each scaled input in the note below the figure. Axis titles carry only the name and the kind of percentage. |
| **`ternary_scale.tick_format`** | `.3g` | Number format of the ternary ticks. |
| **`magnitude.visible`** | `true` | Show `S` as marker area. Density layers have no individual markers and ignore it. |
| **`magnitude.panels`** | `transformed` | `transformed` applies it to groups with scaled inputs; a list such as `["A", "B"]` selects panels. |
| **`magnitude.area_range`** | `[.2, 3.2]` | Factors applied to the marker size at `S = 0` and at the maximum. |
| **`magnitude.legend_visible`** | `true` | Show the intensity legend and the list of records without a position. |
| **`magnitude.legend_fractions`** | `[1/6, .5, 1]` | Legend samples as fractions of the maximum `S`. |
| **`magnitude.legend_title`** | `null` | Own legend title; `null` builds it. |
| **`magnitude.legend_size`** | `6.5` | Legend text size in points. |
| **`magnitude.legend_positions`** | `{"A": [.08, .80], "B": [.92, .80]}` | Legend position beside each triangle, in triangle side lengths. |
| **`magnitude.ratio_legend_positions`** | `{"A": [-.50, .52], "B": [.50, .52]}` | The same for each TRPM rhombus. |
| **`magnitude.empty_label`** | `null` | Own text for records without a position; `null` builds it. |
| **`magnitude.empty_id_limit`** | `3` | Largest number of IDs listed; above it, only the count is shown. |

## Target, batched markers, and names (all architectures)

| Key | Default | Meaning |
| --- | --- | --- |
| **`target.visible`** | `true` | Draw the region and the outlines when a target is supplied. The count is stored in either case. |
| **`target.color`** | `#b3261e` | Color of the region and of the outlines. |
| **`target.fill_alpha`** | `.10` | Opacity of the region fill, 0–1. |
| **`target.linewidth`**, **`target.linestyle`** | `1.6`, `--` | Border of the region, points. |
| **`target.zorder`** | `3.5` | Drawing order of the region; markers use 4 and 5. |
| **`target.members_visible`** | `true` | Outline the records inside the target in every panel. Records shown only as density cells have no outline. |
| **`target.member_linewidth`**, **`target.member_zorder`** | `1.2`, `5.5` | Width in points and drawing order of those outlines. |
| **`target.legend_visible`**, **`target.legend_label`** | `true`, `Target` | Show the legend and its text; the number of records is added. |
| **`target.legend_size`** | `7` | Legend text size in points. |
| **`target.legend_title`**, **`target.legend_frame`** | `""`, `false` | Title and border of the target legend. |
| **`target.legend_member_label`**, **`target.legend_other_label`** | `""`, `""` | Extra entries for the records inside and outside the target; `{n}` writes their number and `""` omits them. |
| **`target.legend_location`**, **`target.legend_position`** | `center right`, `[-.42, .64]` | Anchor name and position, in panel units before the proportional stretch. |
| **`markers.batch_threshold`** | `200` | Largest number of unselected records per panel drawn as separate artists; above it they share one collection. `0` always batches and `null` never does. DTPM and TRPM. |
| **`markers.selected_by_id`** | `{}` | Own look of selected records: `{"ID": {"edgecolor": color, "label_offset": [dx, dy]}}`, offset in points. A negative `dx` writes the ID to the left. The edge color also colors the ID; in CMFM both follow `matrix_link_colors`. |
| **`markers.selected_legend`** | `false` | List the IDs of `selected_by_id` with their edge color in the legend of the optional layers, for records too close to carry their name. |

Names are not style: use `label` in the YAML configuration, `with_labels(config, mapping)`, or `--labels`.

## Legend borders, color bars and margins (all architectures)

| Key | Default | Meaning |
| --- | --- | --- |
| **`legend.frame_all`** | `false` | Draw a border around every legend box, not only the main one. |
| **`legend.border_color`**, **`legend.border_width`** | `null`, `null` | Color and width in points of the borders. `null` keeps the Matplotlib look. |
| **`legend.border_square`** | `false` | Square corners instead of rounded ones. |
| **`colorbar.orientation`** | `null` | `horizontal` or `vertical` for every color bar; `null` keeps the orientation of each layer. |
| **`colorbar.placement`** | `panel` | `panel` uses the position of each layer. `legend` stacks the bars below the main legend box: facies or groups, else target, else optional layers. |
| **`colorbar.legend_gap`** | `12` | Space in points between the legend box and the bar, and between two bars. |
| **`colorbar.thickness`**, **`colorbar.length`** | `9`, `null` | Size of a stacked bar in points. A `null` length equals the width of the legend box. |
| **`export.crop_to_content`** | `false` | Cut the exported figure to what is visible, so hidden texts leave no blank margins. |

```python
plot(rows, config, color_value={"column": "hardness"}, target=target,
     style={"legend": {"frame_all": True, "border_color": "black"},
            "colorbar": {"orientation": "horizontal", "placement": "legend"}})
```

## Optional layers: what the totals hide, results, and changes

Each layer is drawn only when its argument is given to `plot` or `render_profile`. None of them moves a record. Their values are in `fig.dtpm_layers` and `layers.json`.

| Argument | Diagrams | What the reader sees |
| --- | --- | --- |
| **`crossing`** | all | Marker area in the diamond grows with the share of the joint matrix that its totals hide. |
| **`crossing.marks_visible`** (style) | CMFM | `+` or `−` in each cell that differs from the value expected from its totals. |
| **`crossing.bounds_visible`** (style) | CMFM | Under each cell, the range that the totals alone allow. |
| **`third_ratio`** | TRPM | Color of one rhombus: the quotient of two further columns. |
| **`color_value`** | DTPM, TRPM | Marker color in every panel: one measured quantity, with its color bar. |
| **`transition`** (in a facies rule) | all | Lighter markers near a facies threshold. |
| **`outcome`** | all, with `response_facies` | Positive / reported records in each facies region. |
| **`paths`** | all | Arrows between records in a declared order. |

**Crossing.** For a matrix `m` with total `T`, row totals `r` and column totals `c`, the expected cell is `r·c/T`. The index is half the sum of `|m − r·c/T|` divided by `T`, from 0 to below 1. At 0 the totals already give every cell, so DTPM and TRPM lose nothing. The index depends on how rows and columns were grouped; compare it only between matrices with the same labels. The expected cell is an arithmetic reference, not a model of the sample.

**Possible range.** Given only the totals, a cell lies between `max(0, r + c − T)` and `min(r, c)` (Fréchet bounds). The range holds for one cell at a time.

**From a matrix to DTPM and TRPM.** `group_matrix` adds rows or columns, and `margin_records` turns 3 × 3 matrices into the six totals plus a `crossing` column:

```python
grouped, grouped_config = group_matrix(records, config, column_groups={
    "Class A": ["Class A"], "Class B": ["Class B"], "Class C + D": ["Class C", "Class D"]})
totals, six_inputs = margin_records(grouped, grouped_config)
plot(totals, six_inputs, crossing="crossing")                       # DTPM
plot(totals, six_inputs, crossing="crossing", architecture="trpm")  # TRPM
plot(grouped, grouped_config, crossing=True, architecture="cmfm")   # CMFM
```

**Transition.** Add `"transition": 1.5` to a rule of `response_facies`. It is a half-width in the unit of that response. Records that close to a threshold keep their class and their count; only their color is lighter. Choose it from the uncertainty of the response or from a source.

**Outcome.** `{"column": "active", "positive": "yes", "label": "active", "unit": "publication"}`. Blank cells count as not reported, never as negative. The optional `unit` adds the number of independent units per facies to `layers.json`, with a 95 % Wilson interval. That interval assumes independent records; with several records per publication it is too narrow. A count describes the records supplied and does not predict the result of a new one.

**Paths.** `[["ID-1", "ID-2"], ["ID-5", "ID-6", "ID-7"]]`, or `{"group": "batch", "order": "day"}` to join the records of each group by increasing number. `layers.json` counts the steps left out because a record has no position.

**Third ratio.** `{"panel": "B", "numerator": "phenols", "of": "hydroxyl", "label": "Phenols within hydroxyl (%)"}`. Records with `of = 0` use `undefined_color`.

**Color value.** `{"column": "hardness", "label": "Hardness (N)", "range": [0, 30]}`. The same color marks a record in the three panels, so a reader sees which inputs go with high or low values. Blank values use `undefined_color`. `range` must contain every value; without it the scale covers the data. It cannot be combined with `response_facies`, `group_by` or `third_ratio`, which also use marker color.

| Key | Default | Meaning |
| --- | --- | --- |
| **`layers.legend_visible`** | `true` | Show the legend that explains the active layers. |
| **`layers.legend_size`**, **`layers.legend_spacing`** | `6.5`, `1.0` | Text size in points and line spacing in font sizes. |
| **`layers.legend_location`** | `center right` | Corner of the legend placed at its position. |
| **`layers.legend_position`**, **`layers.proportional_legend_position`** | `[-.74, .52]`, `[-.74, .42]` | Position in each layout, in diamond units before the proportional stretch. |
| **`crossing.upper`** | `null` | Index with the largest marker; `null` uses the largest supplied. Set it to compare figures. |
| **`crossing.area_range`** | `[.25, 3.0]` | Factors applied to the marker size at 0 and at `upper`. |
| **`crossing.legend_fractions`**, **`crossing.legend_label`** | `[0, .5, 1]`, `Crossing` | Legend samples as fractions of `upper`, and their text. |
| **`crossing.title_format`** | `.2f` | Number format of the index above each CMFM matrix. |
| **`crossing.marks_visible`** | `false` | Mark cells away from their expected value. |
| **`crossing.marks_threshold`** | `.05` | Smallest marked difference, as a share of the matrix total (0–1). |
| **`crossing.mark_above`**, **`crossing.mark_below`**, **`crossing.mark_size`** | `+`, `−`, `10` | Symbols and size in points. |
| **`crossing.mark_position`** | `[.38, -.28]` | Offset from the cell center, in cells; negative is up. |
| **`crossing.bounds_visible`** | `false` | Write the possible range of each cell. |
| **`crossing.bounds_format`**, **`crossing.bounds_size`**, **`crossing.bounds_offset`** | `.2f`, `5.5`, `.30` | Number format, size in points, and distance below the cell center, in cells. |
| **`third_ratio.cmap`**, **`third_ratio.undefined_color`** | `viridis`, `#9aa5ad` | Color scale, 0–100 %, and color where the ratio is undefined. |
| **`third_ratio.colorbar_visible`** | `true` | Show the color scale. |
| **`third_ratio.colorbar_positions`** | A: `[.10, .66, .025, .30]`; B: `[.875, .66, .025, .30]` | `[left, bottom, width, height]` as fractions of the panel axes. |
| **`third_ratio.label_size`**, **`third_ratio.tick_size`** | `7`, `6` | Text sizes in points. |
| **`color_value.cmap`**, **`color_value.undefined_color`** | `viridis`, `#9aa5ad` | Color scale, and color of records without a value. |
| **`color_value.colorbar_visible`** | `true` | Show the color scale. |
| **`color_value.colorbar_position`** | `[1.16, .30, .025, .30]` | `[left, bottom, width, height]` as fractions of the diamond axes. |
| **`color_value.label_size`**, **`color_value.tick_size`**, **`color_value.tick_length`** | `7`, `6`, `2` | Text sizes and tick length in points. |
| **`facies.transition_mix`** | `.6` | Share of white added near a threshold, 0–1. |
| **`facies.transition_legend`**, **`facies.transition_label`** | `true`, `Near a threshold` | Legend entry with the number of those records. |
| **`outcome.visible`**, **`outcome.size`**, **`outcome.zorder`** | `true`, `9`, `6.5` | Show the counts, size in points and drawing order. |
| **`outcome.min_records`**, **`outcome.few_color`** | `10`, `#8d989e` | Counts with fewer reported records use this gray. |
| **`outcome.positions`** | `{}` | Own place for a count: facies label to the two response values. The default is the center of the region. |
| **`outcome.box_color`**, **`outcome.box_alpha`** | `white`, `.6` | Background of the counts. |
| **`paths.visible`**, **`paths.color`**, **`paths.alpha`**, **`paths.linewidth`** | `true`, `#203544`, `.75`, `1.0` | Arrow appearance; width in points. |
| **`paths.arrowstyle`**, **`paths.head_size`** | `-\|>`, `8` | Matplotlib arrow style and head size in points. |
| **`paths.gap`**, **`paths.curvature`** | `2.5`, `0` | Space between arrow and record in points; bend as a fraction of its length. |
| **`paths.zorder`**, **`paths.legend_label`** | `5.2`, `Change between records` | Drawing order, and legend text when `paths` has no `label`. |

| **`layers.selected_marker_size`**, **`layers.selected_marker_linewidth`** | `7`, `1.5` | Markers of `selected_by_id` in the legend: size and smallest edge width, in points. |
| **`crossing.legend_format`**, **`crossing.legend_linewidth`** | `.2f`, `.7` | Number format and edge width, in points, of the legend samples. |
| **`crossing.marks_note`**, **`crossing.bounds_note`** | see `style.py` | Sentences of the note below the matrices. `marks_note` accepts `{above}`, `{below}` and `{threshold}`; `""` omits the sentence. |
| **`crossing.bounds_label`** | `[{low}–{high}]` | Text of the range in each cell. |
| **`third_ratio.tick_length`** | `2` | Tick length of the color scale, in points. |
| **`outcome.count_label`**, **`outcome.weight`**, **`outcome.box_pad`** | `{positive}/{n}`, `bold`, `.2` | Text of each count, its font weight, and the padding of its box in font sizes. |
| **`outcome.legend_label`** | `x/n: {label} / reported`, then `(gray: n < {few})` | Legend text; `""` omits it. |
| **`paths.legend_marker`**, **`paths.legend_marker_size`** | `>`, `4` | Arrow head in the legend: Matplotlib marker and size in points. |

## Texts of the figure (all architectures)

Each automatic text has three states: `null` writes it, `""` hides it, and any other text replaces it. Both layouts use these keys, except `facies_note`, which only the proportional layout draws.

```json
{"captions": {"title": "Essential oils, {n_records} records", "subtitle": ""},
 "text": {"axis_titles": {"A": ["Hydrocarbons", null, null], "R": [null, "log MIC"]}}}
```

| Key | Default | Meaning |
| --- | --- | --- |
| **`captions.title`**, **`captions.subtitle`** | `null` | Lines above the response diamond. They accept `{n_records}` and `{case}`; `{case}` is empty in the generic layout. |
| **`captions.note`** | `null` | Note below the panels: kind of percentage, limits, and meaning of the marks. Replacing it also removes the limits of scaled inputs, so state them in the caption of the article. |
| **`captions.facies_note`** | `null` | Line that says which thresholds define the facies. |
| **`text.axis_titles`** | all `null` | Complete axis titles: three for `A`, three for `B` and two for `R`. They replace name, percentage and unit. In TRPM, `A` and `B` use `architectures.ratio_labels`. Panels may be omitted. |
| **`text.heading_weight`**, **`text.axis_weight`**, **`text.selected_id_weight`** | `bold` | Font weight of titles, of axis titles in the generic layout, and of record IDs. The proportional layout uses `side_axes.title_weight` for its axes. |
| **`ternary_scale.limits_label`** | `Limits:` | Word before the limits of the scaled inputs. |

# TRPM and CMFM parameters

TRPM also uses `magnitude`. TRPM and CMFM inherit the DTPM style blocks `canvas`, `frame`, `text`, `markers`, `density`, `target`, `legend`, `facies`, `facies_view`, `reference_marker`, `side_axes`, `top_texts`, `bottom_texts`, `modes` and `export`. The keys below exist only because DTPM has no equivalent. None of them changes source values.

Set them through `plot(..., style={"architectures": {...}})`, `render_profile(..., style_overrides={"architectures": {...}})`, or a JSON file passed with `--style`. Unknown keys and invalid values are rejected.

Units: *figure* = fraction of figure width or height; *panel* = panel data units, where a square rhombus has side 1; *pt* = points; *in* = inches.

## TRPM

| Key in `architectures` | Default | Meaning |
| --- | --- | --- |
| `trpm_title` | `TRPM  \|  TRIPLE RHOMBUS PROPERTY MAP` | Figure title. The proportional layout shows the case name and the text after the last `\|`. |
| `trpm_footer` | explanatory sentence | Note below the panels; an empty string hides it in the standard layout. |
| `ratio_subtitle` | `Conditional ratios of transformed inputs` | Line under each panel title, standard layout. |
| `ratio_title_position` | `[0, .83]` | Panel title position, *panel*, standard layout. |
| `ratio_subtitle_position` | `[0, .755]` | Panel subtitle position, *panel*, standard layout. |
| `ratio_labels_visible` | `true` | Show the two ratio titles, standard layout. |
| `ratio_labels` | `{"A": [null, null], "B": [null, null]}` | Own titles for `[u, v]` in each panel; `null` builds them from the variable names. |
| `ratio_label_form` | `name` | `name` writes only the variable, as in `starch (%)`; the footer explains that the left axis is the share of what is left. `formula` writes `first / group total (%)`. `ratio_labels` wins over both. |
| `ratio_label_offset` | `.17` | Distance from the side to its title, *panel*, standard layout. |
| `ratio_undefined_facecolor` | `none` | Fill of a marker whose second ratio is undefined. |
| `ratio_undefined_linewidth` | `1.4` | Edge width of that marker, *pt*. |

The focus of each ratio axis is set in another block: `axis_autoscale.AU`, `AV`, `BU` and `BV`, each with `enabled` and `padding_fraction`. A and B name the panel; U and V name the first and second ratio.

## CMFM

| Key in `architectures` | Default | Meaning |
| --- | --- | --- |
| `cmfm_title` | `CMFM  \|  COMPOSITION MATRIX–FACIES MAP` | Figure title, with the same rule as `trpm_title`. |
| `cmfm_footer` | explanatory sentence | Note below the matrices; an empty string hides it in the standard layout. |
| `matrix_region` | `[.17, .10, .64, .27]` | `[left, bottom, width, height]` shared by all matrices, *figure*. |
| `matrix_columns` | `2` | Matrices per row. |
| `matrix_gap` | `[.06, .07]` | Horizontal and vertical gap between matrices, *figure*. |
| `matrix_max_panel_width` | `.42` | Largest width of one matrix, *figure*. |
| `matrix_extra_row_height` | `2.3` | Height added to the canvas for each extra row of matrices, *in*; ignored when `figsize` is given. |
| `matrix_aspect` | `auto` | `auto` fills the region; `equal` draws square cells. |
| `matrix_cmap` | `null` | Matplotlib colormap name; `null` derives the scale from the active profile. |
| `matrix_zero_color` | `white` | Lowest color of the derived scale. |
| `matrix_vmin` | `0.0` | Value at the low end of the color scale, matrix basis. |
| `matrix_vmax` | `null` | Value at the high end; `null` uses 1 for `fraction` and the largest supplied cell for another basis. |
| `matrix_annotate` | `true` | Write the value in each cell. |
| `matrix_annotation_format` | `.2f` | Number format. Exact zero is written `0`; a positive value that rounds to zero is written `≈0`. |
| `matrix_annotation_size` | `7.5` | Cell text size, *pt*. |
| `matrix_annotation_light_color` | `white` | Text color on dark cells. |
| `matrix_annotation_dark_color` | `#203544` | Text color on light cells. |
| `matrix_contrast_threshold` | `.30` | Relative luminance (0–1) below which a cell counts as dark. |
| `matrix_totals_visible` | `true` | Write row and column totals, marked Σ. |
| `matrix_total_size` | `6.5` | Totals text size, *pt*. |
| `matrix_tick_size` | `7` | Row and column label size, *pt*. |
| `matrix_tick_wrap` | `12` | Characters per line in column labels; `null` disables wrapping. |
| `matrix_title_pad` | `15` | Space between a matrix and its record ID, *pt*. |
| `matrix_cell_edgecolor` | `#cbd6dd` | Color of the lines between cells. |
| `matrix_cell_linewidth` | `.6` | Width of those lines, *pt*. |
| `matrix_link_colors` | five colors | Color shared by a matrix title and its marker, in order; they repeat after the last one. |
| `matrix_link_linewidth` | `2.0` | Edge width of a linked marker when its fill already encodes facies, group or probability, *pt*. |
| `matrix_id_labels_visible` | `true` | Write the record ID beside each linked marker. |
| `matrix_id_label_halo_width` | `2.5` | Width of the outline around those IDs, *pt*. |
| `matrix_id_label_halo_color` | `white` | Color of that outline. |
| `matrix_colorbar_visible` | `true` | Show the color scale. |
| `matrix_colorbar_label` | `null` | Own label; `null` writes the declared basis. |
| `matrix_colorbar_position` | `[.80, .43, .014, .20]` | `[left, bottom, width, height]`, *figure*. The default is to the right of the diamond; `[.885, .10, .014, .27]` places it beside the matrices. |
| `matrix_colorbar_orientation` | `vertical` | `vertical` or `horizontal`. |
| `matrix_outside_label` | ` (outside response range)` | Text added to the ID of a matrix whose responses fall outside the displayed range. |

The proportional layout uses its own `matrix_region`, with height `.25`, and `matrix_colorbar_position`, `[.755, .42, .014, .24]`.

## Example

```python
from geopropmap import load_matrix_config, plot
import json

config = load_matrix_config("src/geopropmap/demo/matrix_config.yaml")
records = json.load(open("src/geopropmap/demo/matrix_data.json", encoding="utf-8"))
fig, axes = plot(records, config, architecture="cmfm",
                 matrix_ids=["MATRIX-01", "MATRIX-02"],
                 style={"architectures": {"matrix_totals_visible": False,
                                          "matrix_annotation_format": ".3f"}})
```
