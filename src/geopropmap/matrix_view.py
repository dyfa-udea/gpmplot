"""CMFM figure: observed joint matrices linked to the DTPM response diamond."""

from copy import deepcopy
import textwrap

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patheffects import withStroke
import numpy as np

from .axis_scale import fit_response_focus
from .crossing import describe_crossing
from .categories import category_legend_handles, category_palette
from .diagram_style import create_layout, draw_response_frame
from .facies import draw_facies_regions, facies_legend, response_facies_classes
from .facies_view import attach_facies_view
from .geometry import response_to_diamond
from .layers import matrix_note
from .legends import bar_orientation
from .magnitude import area_factor
from .points import label_placement
from .style import apply_fontfamily, caption, marker_style, resolve_style


def _colormap(style):
    """Use the named map, or derive one from the active profile's own colors."""
    name = style["architectures"]["matrix_cmap"]
    if name is not None:
        return mpl.colormaps.get_cmap(name)
    return LinearSegmentedColormap.from_list(
        "geopropmap_matrix", [style["architectures"]["matrix_zero_color"],
                           marker_style(style, "A")["color"], style["frame"]["ink"]])


def _cell_text(value, pattern):
    """Format a cell, keeping exact zero distinct from a small positive value."""
    if value == 0:
        return "0"
    text = format(value, pattern)
    return text if float(text) != 0 else "≈0"


def _luminance(rgba):
    """Return WCAG relative luminance for automatic annotation contrast."""
    rgb = np.asarray(rgba[:3], dtype=float)
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    return float(linear @ [.2126, .7152, .0722])


def _lifted(style, extra_inches):
    """Add canvas height for more matrix rows while the upper block keeps its size."""
    if extra_inches <= 0:
        return style, lambda rect: list(rect)
    result = deepcopy(style)
    width, height = style["canvas"]["figsize"]
    total = height + extra_inches

    def lift(rect):
        """Translate a figure rectangle or point upward without resizing it."""
        moved = [rect[0], (rect[1] * height + extra_inches) / total]
        return moved + [rect[2], rect[3] * height / total] if len(rect) == 4 else moved

    result["canvas"]["figsize"] = [width, total]
    result["canvas"]["axes_positions"][2] = lift(style["canvas"]["axes_positions"][2])
    result["legend"]["anchor"] = lift(style["legend"]["anchor"])
    for key in ("title_position", "subtitle_position"):
        result["text"][key] = lift(style["text"][key])
    result["modes"]["hybrid_colorbar_position"] = lift(style["modes"]["hybrid_colorbar_position"])
    x, y, w, h = style["architectures"]["matrix_region"]
    result["architectures"]["matrix_region"] = [x, y * height / total, w,
                                                (h * height + extra_inches) / total]
    region_top = y + h
    x, y, w, h = style["architectures"]["matrix_colorbar_position"]
    # Beside the diamond the bar moves with it; beside the matrices it grows with them.
    result["architectures"]["matrix_colorbar_position"] = (
        lift([x, y, w, h]) if y >= region_top else
        [x, y * height / total, w, (h * height + extra_inches) / total])
    return result, lift


def _matrix_axes(fig, count, settings):
    """Place equal matrix panels, centered, inside the configured region."""
    columns = min(settings["matrix_columns"], count)
    rows = int(np.ceil(count / columns))
    x, y, width, height = settings["matrix_region"]
    gap_x, gap_y = settings["matrix_gap"]
    w = min((width - gap_x * (columns - 1)) / columns, settings["matrix_max_panel_width"])
    h = (height - gap_y * (rows - 1)) / rows
    if w <= 0 or h <= 0:
        raise ValueError("architectures.matrix_region is too small for the requested matrices")
    axes = []
    for index in range(count):
        row, column = divmod(index, columns)
        in_row = min(columns, count - row * columns)
        left = x + (width - in_row * w - (in_row - 1) * gap_x) / 2
        axes.append(fig.add_axes([left + column * (w + gap_x),
                                  y + (rows - 1 - row) * (h + gap_y), w, h]))
    return axes, columns


def plot_cmfm(data, config, *, matrix_ids=None, selected_ids=(), response_facies=None,
              group_by=None, interactive=False, figsize=None, style=None, crossing=None):
    """Draw one or more supplied joint matrices below the common response diamond.

    ``matrix_ids`` lists the records to compare. It defaults to ``selected_ids``
    and then to the first record. Returned axes are the matrices, then responses.
    The other arguments follow ``plot``. ``fig.dtpm_select_record(id, panel)``
    changes the matrix shown in one panel. ``crossing`` comes prepared by ``plot``.
    """
    from .architectures import validate_matrix
    style = resolve_style(style)
    report = validate_matrix(data, config)
    source = data.to_dict(orient="records") if hasattr(data, "columns") else list(data)
    ids = report["ids"]
    selected = [str(item) for item in selected_ids]
    shown = [str(item) for item in matrix_ids] if matrix_ids is not None else list(selected)
    shown = shown or [ids[0]]
    unknown = sorted(set(shown + selected) - set(ids))
    if unknown:
        raise ValueError(f"Unknown selected IDs: {unknown}")
    if len(set(shown)) != len(shown):
        raise ValueError("matrix_ids must be distinct")
    if response_facies is not None and group_by is not None:
        raise ValueError("response_facies and group_by cannot be combined")
    if figsize is not None:
        style["canvas"]["figsize"] = list(figsize)
    columns = min(style["architectures"]["matrix_columns"], len(shown))
    extra = 0 if figsize is not None else (
        (int(np.ceil(len(shown) / columns)) - 1) * style["architectures"]["matrix_extra_row_height"])
    style, lift = _lifted(style, extra)
    a, text, frame = style["architectures"], style["text"], style["frame"]
    mark = marker_style(style, "R")
    facies = (response_facies_classes(source, config, response_facies, style)
              if response_facies is not None else None)
    groups, group_colors = {}, [{}]
    if group_by is not None:
        groups, group_colors = category_palette(
            [{**row, "record_id": str(row[config.id]).strip()} for row in source],
            group_by, [mark], style["markers"]["category_limit"])
    full = config.response_bounds
    y = report["responses"]
    outside = np.any((y < full[:, 0]) | (y > full[:, 1]), axis=1)
    rows = [{"record_id": rid, "response_1_value": y[i, 0], "response_2_value": y[i, 1],
             "response_outside_display": bool(outside[i])} for i, rid in enumerate(ids)]
    response_scale = fit_response_focus(rows, full, [style["axis_autoscale"]["R1"],
                                                     style["axis_autoscale"]["R2"]])
    bounds = np.asarray(response_scale["bounds"])
    response_xy = response_to_diamond(y, bounds)

    with mpl.rc_context(style["canvas"]["rc"]):
        fig, unused = create_layout(style=style)
        for ax in unused[:2]:
            ax.remove()
        response_ax = unused[2]
        matrix_axes, columns = _matrix_axes(fig, len(shown), a)
        draw_response_frame(response_ax, config.responses, bounds,
                            fill=frame["fills"][2], style=style)
        boundaries = (draw_facies_regions(response_ax, config, facies, bounds, style)
                      if facies else [])
        points = {}

        def factor(rid):
            """Return the marker-area multiplier of one record."""
            return (area_factor(crossing["by_id"][rid], crossing["upper"], style, "crossing")
                    if crossing else 1)

        for i in sorted(range(len(ids)), key=lambda index: -factor(ids[index])):
            rid = ids[i]
            if outside[i]:
                continue
            color = (facies["color_by_id"][rid] if facies else
                     group_colors[0].get(groups.get(rid), mark["color"]))
            artist = response_ax.scatter(*response_xy[i], marker=mark["marker"], c=[color],
                                         s=mark["size"] * factor(rid), alpha=mark["alpha"],
                                         edgecolors=mark["edgecolor"],
                                         linewidths=mark["linewidth"],
                                         clip_on=mark["clip_on"], zorder=4)
            points[artist] = rid
        base_faces = {artist: artist.get_facecolor().copy() for artist in points}

        # Color range: never saturate silently when a basis such as % exceeds one.
        vmin = a["matrix_vmin"]
        largest = float(report["matrices"].max())
        vmax = a["matrix_vmax"]
        if vmax is None:
            vmax = 1.0 if config.basis == "fraction" else max(largest, vmin + 1e-12)
        norm, cmap = Normalize(vmin, vmax), _colormap(style)
        n_rows, n_columns = len(config.row_labels), len(config.column_labels)
        images = []
        wrap = a["matrix_tick_wrap"]
        column_labels = [textwrap.fill(item, wrap) if wrap else item
                         for item in config.column_labels]
        for index, ax in enumerate(matrix_axes):
            image = ax.imshow(np.zeros((n_rows, n_columns)), cmap=cmap, norm=norm,
                              aspect=a["matrix_aspect"])
            images.append(image)
            bottom = index + columns >= len(matrix_axes)
            ax.set_xticks(range(n_columns), column_labels if bottom else [])
            ax.set_yticks(range(n_rows), config.row_labels if index % columns == 0 else [])
            ax.tick_params(length=0, labelsize=a["matrix_tick_size"], labelcolor=frame["ink"])
            for edge in np.arange(1, n_columns) - .5:
                ax.axvline(edge, color=a["matrix_cell_edgecolor"], lw=a["matrix_cell_linewidth"])
            for edge in np.arange(1, n_rows) - .5:
                ax.axhline(edge, color=a["matrix_cell_edgecolor"], lw=a["matrix_cell_linewidth"])
            for spine in ax.spines.values():
                spine.set_color(frame["ink"])
                spine.set_linewidth(frame["outline_width"])
        colorbar = None
        if a["matrix_colorbar_visible"]:
            colorbar = fig.colorbar(images[0], cax=fig.add_axes(a["matrix_colorbar_position"]),
                                    orientation=bar_orientation(style, a["matrix_colorbar_orientation"]),
                                    extend="max" if largest > vmax else "neither")
            colorbar.set_label(a["matrix_colorbar_label"] if a["matrix_colorbar_label"] is not None
                               else f"Joint composition ({config.basis})",
                               fontsize=style["density"]["colorbar_label_size"],
                               color=frame["ink"])
            colorbar.outline.set_edgecolor(frame["ink"])
            colorbar.ax.tick_params(labelsize=style["density"]["colorbar_tick_size"],
                                    length=style["density"]["colorbar_tick_length"],
                                    labelcolor=frame["muted"])

        link_colors = a["matrix_link_colors"]
        annotations = [[] for _ in shown]
        id_labels = []

        def refresh_links():
            """Match each shown matrix with its marker by color, size and ID."""
            for label in id_labels:
                label.remove()
            id_labels.clear()
            originals = getattr(fig, "dtpm_facies_original_artists", None)
            keep_fill = (facies is not None or bool(groups) or
                         getattr(fig, "dtpm_mode", "P") == "H")
            for artist, rid in points.items():
                linked = rid in shown
                chosen = linked or rid in selected
                color = link_colors[shown.index(rid) % len(link_colors)] if linked else None
                artist.set_sizes([(mark["selected_size"] if chosen else mark["size"]) * factor(rid)])
                if not keep_fill:
                    artist.set_facecolor(color if linked else base_faces[artist])
                artist.set_edgecolor(color if linked and keep_fill else
                                     mark["selected_edgecolor"] if chosen else mark["edgecolor"])
                artist.set_linewidth(a["matrix_link_linewidth"] if linked and keep_fill else
                                     mark["selected_linewidth"] if chosen else mark["linewidth"])
                alpha = mark["selected_alpha"] if chosen else mark["alpha"]
                artist.set_alpha(alpha)
                artist.set_zorder(5 if chosen else 4)
                if originals is not None:
                    originals[artist] = (alpha, 5 if chosen else 4)
                if linked and a["matrix_id_labels_visible"]:
                    id_labels.append(response_ax.annotate(
                        rid, artist.get_offsets()[0],
                        textcoords="offset points", fontsize=text["selected_id_size"],
                        fontweight=text["selected_id_weight"], zorder=6,
                        **{**label_placement(rid, color, style), "color": color},
                        path_effects=[withStroke(linewidth=a["matrix_id_label_halo_width"],
                                                 foreground=a["matrix_id_label_halo_color"])]))
            if text["fontfamily"] is not None:
                for label in id_labels:
                    label.set_fontfamily(text["fontfamily"])
            if getattr(fig, "dtpm_active_facies", None) is not None:
                fig.dtpm_set_facies(fig.dtpm_active_facies)

        def describe_cells(ax, values):
            """Mark cells away from their expected value and write their possible range."""
            c = style["crossing"]
            if not (c["marks_visible"] or c["bounds_visible"]):
                return []
            found, written = describe_crossing(values), []
            for j in range(n_rows):
                for k in range(n_columns):
                    light = _luminance(cmap(norm(values[j, k]))) < a["matrix_contrast_threshold"]
                    options = {"ha": "center", "va": "center", "color": a[
                        "matrix_annotation_light_color" if light else "matrix_annotation_dark_color"]}
                    excess = found["excess"][j, k]
                    if c["marks_visible"] and abs(excess) >= c["marks_threshold"]:
                        dx, dy = c["mark_position"]
                        written.append(ax.text(
                            k + dx, j + dy, c["mark_above"] if excess > 0 else c["mark_below"],
                            fontsize=c["mark_size"], fontweight="bold", **options))
                    if c["bounds_visible"]:
                        limits = [_cell_text(found[side][j, k], c["bounds_format"])
                                  for side in ("low", "high")]
                        written.append(ax.text(k, j + c["bounds_offset"], c["bounds_label"].format(
                                                   low=limits[0], high=limits[1]),
                                               fontsize=c["bounds_size"], **options))
            return written

        def select_record(record_id, panel=0):
            """Show a supplied matrix in one panel; cells are never reconstructed."""
            rid = str(record_id)
            if rid not in ids:
                raise ValueError(f"Unknown record ID: {rid}")
            if not 0 <= panel < len(shown):
                raise ValueError("panel must index an existing matrix panel")
            if rid in shown and shown.index(rid) != panel:
                raise ValueError(f"Record is already shown in another panel: {rid}")
            shown[panel] = rid
            ax, values = matrix_axes[panel], report["matrices"][ids.index(rid)]
            images[panel].set_data(values)
            for artist in annotations[panel]:
                artist.remove()
            annotations[panel].clear()
            if a["matrix_annotate"]:
                for j in range(n_rows):
                    for k in range(n_columns):
                        light = _luminance(cmap(norm(values[j, k]))) < a["matrix_contrast_threshold"]
                        annotations[panel].append(ax.text(
                            k, j, _cell_text(values[j, k], a["matrix_annotation_format"]),
                            ha="center", va="center", fontsize=a["matrix_annotation_size"],
                            color=a["matrix_annotation_light_color" if light else
                                    "matrix_annotation_dark_color"]))
            if a["matrix_totals_visible"]:
                options = dict(fontsize=a["matrix_total_size"], color=frame["muted"],
                               style="italic")
                for k, total in enumerate(values.sum(axis=0)):
                    annotations[panel].append(ax.annotate(
                        "Σ " + _cell_text(total, a["matrix_annotation_format"]), (k, -.5),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom",
                        **options))
                for j, total in enumerate(values.sum(axis=1)):
                    annotations[panel].append(ax.annotate(
                        "Σ " + _cell_text(total, a["matrix_annotation_format"]),
                        (n_columns - .5, j), xytext=(4, 0), textcoords="offset points",
                        ha="left", va="center", **options))
            annotations[panel].extend(describe_cells(ax, values))
            note = a["matrix_outside_label"] if outside[ids.index(rid)] else ""
            if crossing:
                note += (f"  ·  {style['crossing']['legend_label'].lower()} "
                         f"{crossing['by_id'][rid]:{style['crossing']['title_format']}}")
            title = ax.set_title(rid + note, fontsize=text["panel_title_size"],
                                 fontweight=text["heading_weight"], pad=a["matrix_title_pad"],
                                 color=link_colors[panel % len(link_colors)])
            if text["fontfamily"] is not None:
                for item in (title, *annotations[panel]):
                    item.set_fontfamily(text["fontfamily"])
            refresh_links()
            fig.dtpm_selected_record = rid
            fig.canvas.draw_idle()
            return values.copy()

        for panel, rid in enumerate(list(shown)):
            select_record(rid, panel)
        fig.dtpm_selected_record = shown[0]

        fields = {"case": "", "n_records": len(ids)}
        fig.suptitle(caption(style, "title", a["cmfm_title"], **fields),
                     x=text["title_position"][0], y=text["title_position"][1],
                     fontsize=text["title_size"], fontweight=text["heading_weight"], color=frame["ink"], va="baseline")
        fig.text(*text["subtitle_position"], caption(
                 style, "subtitle", f"{len(ids)} records  ·  {int(outside.sum())} response-display omissions  ·  "
                 f"{len(shown)} supplied joint {'matrix' if len(shown) == 1 else 'matrices'} shown", **fields),
                 ha="center", fontsize=text["subtitle_size"], color=frame["muted"])
        footer = caption(style, "note", matrix_note(style))
        if footer:
            fig.text(*text["footer_position"], footer, ha="center",
                     fontsize=text["footer_size"], color=frame["muted"])
        legend = style["legend"]
        if groups and legend["show"]:
            fig.legend(handles=category_legend_handles([mark], group_colors, legend),
                       loc=legend["location"], bbox_to_anchor=legend["anchor"],
                       frameon=legend["frame"], fontsize=legend["font_size"],
                       title=group_by, title_fontsize=legend["title_size"])
        if facies:
            facies_legend(fig, facies, mark, style)

        fig.dtpm_style = style
        fig.dtpm_architecture = "cmfm"
        fig.dtpm_lift = lift
        fig.dtpm_axis_scale = {"R": response_scale, "response_bounds": bounds.tolist(),
                               "response_units": [spec.unit for spec in config.responses]}
        fig.dtpm_facies = facies
        fig.dtpm_artists = {"points": points, "axes": (*matrix_axes, response_ax),
                            "matrix": images[0], "matrices": images, "colorbar": colorbar,
                            "facies_boundaries": boundaries, "id_labels": id_labels,
                            "legend": fig.legends, "texts": fig.texts}
        fig.dtpm_matrix_ids = shown
        fig.dtpm_select_record = select_record
        fig.dtpm_refresh_links = refresh_links
        fig.dtpm_matrices = {rid: report["matrices"][i].copy() for i, rid in enumerate(ids)}
        fig.dtpm_records = {rid: dict(row) for rid, row in zip(ids, source)}
        fig.dtpm_validation = report
        fig.dtpm_coordinates = {rid: {"R_xy": response_xy[i].tolist(),
                                      "matrix_total": float(report["matrices"][i].sum()),
                                      "response_outside_display": bool(outside[i])}
                                for i, rid in enumerate(ids)}
        if facies:
            attach_facies_view(fig)
        if interactive:
            for artist in points:
                artist.set_picker(True)

            def on_pick(event):
                """Replace the first matrix by the clicked record."""
                rid = points.get(event.artist)
                if rid is not None and rid not in shown:
                    select_record(rid, 0)

            fig.dtpm_pick_connection = fig.canvas.mpl_connect("pick_event", on_pick)
        apply_fontfamily(fig, style)
        return fig, (*matrix_axes, response_ax)
