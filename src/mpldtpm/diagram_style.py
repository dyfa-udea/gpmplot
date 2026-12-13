"""Matplotlib frame geometry for DTPM's three independent panels."""

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon
from matplotlib.transforms import Affine2D

from .geometry import response_to_diamond, ternary_to_xy
from .axis_scale import ternary_tick_values
from .style import axis_titles, resolve_style


TRI = np.array([[0, 0], [1, 0], [.5, np.sqrt(3)/2], [0, 0]])
DIAMOND = np.array([[0, -1/np.sqrt(2)], [1/np.sqrt(2), 0],
                    [0, 1/np.sqrt(2)], [-1/np.sqrt(2), 0], [0, -1/np.sqrt(2)]])


def triangle_display_transform(ax):
    """Map canonical Cartesian triangle coordinates to either backend's pixels."""
    if ax.name == "ternary":
        return Affine2D().scale(1, 2 / np.sqrt(3)) + ax.transAxes
    return ax.transData


def create_layout(ternary_backend="matplotlib", figsize=None, style=None):
    """Compact upper-diamond, lower-left/right-triangles layout."""
    s = resolve_style(style)
    if figsize is None:
        figsize = s["canvas"]["figsize"]
    if len(figsize) != 2 or not all(np.isfinite(v) and v > 0 for v in figsize):
        raise ValueError("figsize must contain two positive finite dimensions in inches")
    fig = plt.figure(figsize=figsize, facecolor=s["canvas"]["facecolor"])
    positions = s["canvas"]["axes_positions"]
    ax_d = fig.add_axes(positions[2])
    if ternary_backend == "mpltern":
        try:
            import mpltern  # noqa: F401  register ternary projection
        except ImportError as exc:
            raise ValueError("ternary_backend='mpltern' requires mpltern; install mpldtpm[ternary]") from exc
    elif ternary_backend != "matplotlib":
        raise ValueError("ternary_backend must be 'matplotlib' or 'mpltern'")
    projection = "ternary" if ternary_backend == "mpltern" else None
    ax_a = fig.add_axes(positions[0], projection=projection)
    ax_b = fig.add_axes(positions[1], projection=projection)
    fig.dtpm_style = s
    return fig, (ax_a, ax_b, ax_d)


def set_panel_gap(fig, axes, panel_gap: float):
    """Arrange equal-sided panels using a dimensionless inner-base gap."""
    if not np.isfinite(panel_gap) or not 0 <= panel_gap <= 1:
        raise ValueError("panel_gap must be a finite side-length fraction between 0 and 1")
    if getattr(fig, "dtpm_architecture", "dtpm") == "trpm":
        return _set_rhombus_gap(fig, axes, panel_gap)
    fig.canvas.draw()
    diamond_vertices = axes[2].patches[0].get_xy()
    diamond_side = np.linalg.norm(axes[2].transData.transform(diamond_vertices[1]) -
                                  axes[2].transData.transform(diamond_vertices[0]))
    for ax in axes[:2]:
        transform = triangle_display_transform(ax)
        tri_side = np.linalg.norm(transform.transform(TRI[1]) - transform.transform(TRI[0]))
        scale = diamond_side / tri_side
        box = ax.get_position()
        ax.set_position([box.x0, box.y0, box.width * scale, box.height * scale])
    fig.canvas.draw()
    to_figure = fig.transFigure.inverted()
    def fxy(ax, point):
        """Convert a panel point to figure fractions for layout alignment."""
        transform = triangle_display_transform(ax) if ax.name == "ternary" else ax.transData
        return to_figure.transform(transform.transform(point))
    side_x = diamond_side / fig.bbox.width
    side_y = diamond_side / fig.bbox.height
    center_x = fxy(axes[2], diamond_vertices[0])[0]
    base_y = min(fxy(ax, TRI[0])[1] for ax in axes[:2])
    targets = ((center_x - side_x * (1 + panel_gap / 2), base_y),
               (center_x + side_x * panel_gap / 2, base_y),
               (center_x, base_y + np.sqrt(3) * side_y * panel_gap / 2))
    for ax, point, target in zip(axes, (TRI[0], TRI[0], diamond_vertices[0]), targets):
        current = fxy(ax, point)
        box = ax.get_position()
        ax.set_position([box.x0 + target[0] - current[0], box.y0 + target[1] - current[1],
                         box.width, box.height])
    fig.canvas.draw()
    left_inner = fxy(axes[0], TRI[1])[0]
    right_inner = fxy(axes[1], TRI[0])[0]
    fig.dtpm_panel_gap = (right_inner - left_inner) / side_x
    fig.dtpm_horizontal_gap = fig.dtpm_panel_gap
    return fig.dtpm_panel_gap


def _set_rhombus_gap(fig, axes, panel_gap):
    """Give three equal rhombi the DTPM arrangement; lower panels replace triangles."""
    fig.canvas.draw()
    corners = [np.asarray(ax.patches[0].get_xy())[:4] for ax in axes]

    def side(panel):
        """Measure one rendered rhombus side in pixels."""
        points = axes[panel].transData.transform(corners[panel][:2])
        return np.linalg.norm(points[1] - points[0])

    target = side(2)
    for panel in (0, 1):
        box = axes[panel].get_position()
        scale = target / side(panel)
        axes[panel].set_position([box.x0, box.y0, box.width * scale, box.height * scale])
    fig.canvas.draw()
    to_figure = fig.transFigure.inverted().transform

    def at(panel, index):
        """Return one vertex in figure fractions."""
        return to_figure(axes[panel].transData.transform(corners[panel][index]))

    side_x, side_y = target / fig.bbox.width, target / fig.bbox.height
    width, height = np.ptp(corners[2], axis=0)
    center_x, base_y = at(2, 0)[0], min(at(panel, 1)[1] for panel in (0, 1))
    # Vertices: 0 bottom, 1 right, 2 top, 3 left. Facing sides stay parallel.
    targets = ((0, 1, (center_x - side_x * panel_gap / 2, base_y)),
               (1, 3, (center_x + side_x * panel_gap / 2, base_y)),
               (2, 0, (center_x, base_y + height / width * side_y * panel_gap / 2)))
    for panel, index, goal in targets:
        current, box = at(panel, index), axes[panel].get_position()
        axes[panel].set_position([box.x0 + goal[0] - current[0], box.y0 + goal[1] - current[1],
                                  box.width, box.height])
    fig.canvas.draw()
    fig.dtpm_panel_gap = (at(1, 3)[0] - at(0, 1)[0]) / side_x
    fig.dtpm_horizontal_gap = fig.dtpm_panel_gap
    return fig.dtpm_panel_gap


def _apply_fill(patch, fill, frame, index):
    """Style one panel background; the separate outline remains untouched."""
    patch.set_facecolor(fill if frame["fill_visibles"][index] else "none")
    patch.set_alpha(frame["fill_alphas"][index])
    patch.set_hatch(frame["fill_hatches"][index] if frame["fill_visibles"][index] else None)
    if hasattr(patch, "set_hatchcolor"):
        patch.set_hatchcolor(frame["fill_hatch_colors"][index])
    else:
        # Older Matplotlib versions use the patch edge color for hatch strokes.
        patch.set_edgecolor(frame["fill_hatch_colors"][index])
        patch.set_linewidth(0)
    if hasattr(patch, "set_hatch_linewidth"):
        patch.set_hatch_linewidth(frame["fill_hatch_linewidths"][index])
    elif frame["fill_hatches"][index] and frame["fill_hatch_linewidths"][index] != 1.0:
        raise ValueError("Custom fill_hatch_linewidths require a Matplotlib version with set_hatch_linewidth")
    patch.set_zorder(frame["fill_zorders"][index])


def _base(ax, outline, fill, style=None, fill_index=0):
    """Draw one filled outline and initialize equal-aspect panel geometry."""
    s = resolve_style(style)["frame"]
    patch = Polygon(outline, closed=True, facecolor=fill, edgecolor="none")
    _apply_fill(patch, fill, s, fill_index)
    ax.add_patch(patch)
    ax.plot(outline[:, 0], outline[:, 1], color=s["ink"], lw=s["outline_width"], zorder=2)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")


def ternary_axis_title(spec, specs, style, *, fitted=None, name=None):
    """Name what the ticks of one ternary axis measure.

    The title is the name and its kind of percentage. Three inputs in one shared
    unit give an actual share (%). Any other triplet was first put on a common
    dimensionless scale: its focal % is the share of the 0-1 scaled value. The
    limits that define it go in the note below the figure (``focal_limits``).
    """
    name = spec.display_name if name is None else name
    unit = "°C" if spec.unit == "degC" else spec.unit
    scale = style["ternary_scale"]
    if style["frame"]["vertex_units_visible"]:
        return f"{name} [{unit}]"
    if fitted is not None and any(fitted["enabled"]) and fitted["method"] == "affine_closure":
        return f"{name} (display %)"
    if all(s.transform == "identity" for s in specs) and len({s.unit for s in specs}) == 1:
        return f"{name} ({scale['share_label']})"
    return f"{name} ({scale['transformed_label']})"


def focal_limits(config, style):
    """Return one sentence with the limits of the scaled inputs, or an empty string."""
    if not style["ternary_scale"]["bounds_visible"]:
        return ""
    parts = [f"{spec.display_name} {spec.bounds[0]:g}–{spec.bounds[1]:g} "
             f"{'°C' if spec.unit == 'degC' else spec.unit}"
             for spec in config.input_specs if spec.bounds is not None]
    return f"{style['ternary_scale']['limits_label']} {', '.join(parts)}.".strip() if parts else ""


def ternary_tick_text(fitted, component, percents, style):
    """Format the tick percentages of one ternary axis."""
    return [format(value, style["ternary_scale"]["tick_format"])
            for value in ternary_tick_values(fitted, component, percents)]


def draw_ternary_frame(ax, specs, title: str, *, fill: str, style=None, fill_index=0,
                       fitted=None):
    """Draw the ternary grid, with tick values from the fitted window if supplied."""
    style = resolve_style(style)
    s, txt = style["frame"], style["text"]
    panel_name = "A" if fill_index == 0 else "B"
    levels = [100 * t for t in s["grid_levels"]]
    ticks = [ternary_tick_text(fitted, i, levels, style) for i in range(3)]
    titles = axis_titles(style, panel_name, [
        ternary_axis_title(spec, specs, style, fitted=fitted) for spec in specs])
    show_percent = not s["vertex_units_visible"]
    if ax.name == "ternary":
        _apply_fill(ax.patch, fill, s, fill_index)
        for axis, component in ((ax.taxis, 2), (ax.laxis, 0), (ax.raxis, 1)):
            if s["triangle_ticks"]:
                axis.set_ticks(s["grid_levels"], labels=ticks[component])
            else:
                axis.set_ticks([])
            axis.set_tick_params(labelsize=txt["tick_size"], colors=s["muted"], length=2)
            if not show_percent:
                axis.set_tick_params(label1On=False, label2On=False)
        ax.grid(s["grid_visible"] and bool(s["grid_levels"]),
                color=s["grid"], linewidth=s["grid_width"],
                linestyle=s["grid_linestyle"], alpha=s["grid_alpha"],
                zorder=s["grid_zorder"])
        if s["vertex_labels"]:
            ax.set_tlabel(titles[2], fontsize=txt["axis_size"], color=s["ink"])
            ax.set_llabel(titles[0], fontsize=txt["axis_size"], color=s["ink"])
            ax.set_rlabel(titles[1], fontsize=txt["axis_size"], color=s["ink"])
        if s["panel_titles"]:
            ax.set_title(title, fontsize=txt["panel_title_size"], color=s["ink"],
                         fontweight=txt["heading_weight"], pad=s["native_title_pad"])
        return
    _base(ax, TRI, fill, style, fill_index)
    for level, t in enumerate(s["grid_levels"]):
        lines = (
            np.array([[t, 1-t, 0], [t, 0, 1-t]]),
            np.array([[1-t, t, 0], [0, t, 1-t]]),
            np.array([[1-t, 0, t], [0, 1-t, t]]),
        )
        if s["grid_visible"]:
            for bary in lines:
                xy = ternary_to_xy(bary)
                ax.plot(xy[:, 0], xy[:, 1], color=s["grid"], lw=s["grid_width"],
                        linestyle=s["grid_linestyle"], alpha=s["grid_alpha"],
                        zorder=s["grid_zorder"])
        if s["triangle_ticks"] and show_percent:
            ax.text(t, -s["triangle_tick_bottom_gap"], ticks[1][level],
                    color=s["muted"], fontsize=txt["tick_size"],
                    ha="center", va="top")
            ax.text(1-t/2+s["triangle_tick_side_gap"], np.sqrt(3)*t/2,
                    ticks[2][level], color=s["muted"],
                    fontsize=txt["tick_size"], ha="left", va="center")
    if s["vertex_labels"]:
        for i, spec in enumerate(specs):
            label = titles[i]
            offset = s["triangle_vertex_offsets"][i]
            # Keep labels at the two inner base vertices inside their own panels.
            # Long original-unit names otherwise collide across the panel gap.
            align = ("right", "left", "center")[i]
            if (panel_name, i) == ("A", 1):
                align = "right"
            elif (panel_name, i) == ("B", 0):
                align = "left"
            below = "\n" in label and i < 2  # Start a two-line title under the ticks.
            ax.text(TRI[i, 0]+offset[0], TRI[i, 1]+offset[1]+(.01 if below else 0), label,
                    ha=align, va="top" if below else "center", color=s["ink"], fontsize=txt["axis_size"], fontweight=txt["axis_weight"])
    if s["panel_titles"]:
        ax.text(.5, txt["panel_title_y"], title, ha="center", va="bottom", color=s["ink"],
                fontsize=txt["panel_title_size"], fontweight=txt["heading_weight"])
    if txt["panel_subtitle"]:
        ax.text(.5, txt["panel_subtitle_y"], txt["panel_subtitle"], ha="center",
                va="bottom", color=s["muted"], fontsize=txt["panel_subtitle_size"])
    ax.set_xlim(*s["triangle_xlim"])
    ax.set_ylim(*s["triangle_ylim"])


def draw_response_frame(ax, responses, bounds, *, fill: str, style=None, fill_index=2):
    """20% isoresponse grid and physical-unit ticks on independent axes."""
    style = resolve_style(style)
    s, txt = style["frame"], style["text"]
    _base(ax, DIAMOND, fill, style, fill_index)
    for t in s["grid_levels"]:
        if s["grid_visible"]:
            for uv in (np.array([[t, 0], [t, 1]]), np.array([[0, t], [1, t]])):
                y = uv * (bounds[:, 1]-bounds[:, 0]) + bounds[:, 0]
                xy = response_to_diamond(y, bounds)
                ax.plot(xy[:, 0], xy[:, 1], color=s["grid"], lw=s["grid_width"],
                        linestyle=s["grid_linestyle"], alpha=s["grid_alpha"],
                        zorder=s["grid_zorder"])
        if not s["diamond_ticks"]:
            continue
        for direction, axis in (("R1", 0), ("R2", 1)):
            uv = np.array([t, 0]) if axis == 0 else np.array([0, t])
            y = uv * (bounds[:, 1]-bounds[:, 0]) + bounds[:, 0]
            xy = response_to_diamond(y, bounds)
            label = f"{y[axis]:g}"
            dx = s["response_tick_x_gap"] if axis == 0 else -s["response_tick_x_gap"]
            ax.text(xy[0]+dx, xy[1]-s["response_tick_y_gap"], label, color=s["muted"],
                    fontsize=txt["tick_size"], ha="left" if axis == 0 else "right", va="center")
    names = [(r.display_name, r.unit) for r in responses]
    if s["panel_titles"]:
        ax.text(*s["response_heading_position"], txt["response_heading"], ha="center", va="bottom",
                fontsize=txt["panel_title_size"], fontweight=txt["heading_weight"], color=s["ink"])
    if txt["response_subheading"]:
        ax.text(*s["response_subheading_position"], txt["response_subheading"],
                ha="center", fontsize=txt["panel_subtitle_size"], color=s["muted"])
    if s["response_labels"]:
        ax.text(*s["response_bounds_position"],
                f"R1 {bounds[0, 0]:g}–{bounds[0, 1]:g} {names[0][1]}"
                f"   |   R2 {bounds[1, 0]:g}–{bounds[1, 1]:g} {names[1][1]}",
                ha="center", fontsize=txt["response_bounds_size"], color=s["muted"])
        titles = axis_titles(style, "R", [f"R{i} ↑ {name} ({unit})"
                                          for i, (name, unit) in enumerate(names, 1)])
        for i, align in ((1, "left"), (2, "right")):
            ax.text(*s[f"response_{i}_label_position"], titles[i - 1], ha=align,
                    fontsize=txt["axis_size"], color=s["ink"], fontweight=txt["axis_weight"])
    ax.set_xlim(*s["diamond_xlim"])
    ax.set_ylim(*s["diamond_ylim"])


def annotate_side(fig, ax, start, end, title, values, *, center,
                  inward=False, style=None, tick_offset_px=None,
                  title_offset_px=None):
    """Place scale then title parallel to a side; distances are display pixels.

    Returns the created figure-level Text artists for further Matplotlib edits.
    Call after layout operations and before exporting the figure.
    """
    resolved = resolve_style(style)
    s = resolved["side_axes"]
    frame = resolved["frame"]
    if len(values) != len(s["tick_fractions"]):
        raise ValueError("values must match side_axes.tick_fractions")
    transform = triangle_display_transform(ax) if ax.name == "ternary" else ax.transData
    p, q = transform.transform([start, end])
    tangent = (q-p) / np.linalg.norm(q-p)
    normal = np.array([-tangent[1], tangent[0]])
    midpoint = (p+q)/2
    if np.dot(normal, transform.transform(center)-midpoint) > 0:
        normal *= -1
    if inward:
        normal *= -1
    angle = np.degrees(np.arctan2(tangent[1], tangent[0]))
    if angle > 90:
        angle -= 180
    elif angle < -90:
        angle += 180
    tick_gap = tick_offset_px if tick_offset_px is not None else (
        s["inner_tick_offset_px"] if inward else s["tick_offset_px"])
    if title_offset_px is not None:
        title_gap = title_offset_px
    elif s["title_tick_gap_px"] is not None:
        title_gap = tick_gap + s["title_tick_gap_px"]
    else:
        title_gap = s["inner_title_offset_px"] if inward else s["title_offset_px"]
    to_figure = fig.transFigure.inverted().transform
    artists = []
    for fraction, value in zip(s["tick_fractions"], values):
        pos = to_figure(p + fraction*(q-p) + tick_gap*normal)
        artists.append(fig.text(*pos, str(value), ha="center", va="center",
                                rotation=angle if s["tick_rotation"] else 0,
                                rotation_mode="anchor", fontsize=s["tick_size"],
                                color=frame["muted"]))
    pos = to_figure(midpoint + title_gap*normal)
    artists.append(fig.text(*pos, title, ha="center", va="center",
                            rotation=angle if s["title_rotation"] else 0,
                            rotation_mode="anchor", fontsize=s["title_size"],
                            fontweight=s["title_weight"], color=frame["ink"]))
    return artists


def add_bottom_texts(fig, anchor_artists, entries, *, style=None):
    """Stack visible figure texts below the supplied artists with pixel gaps.

    Each entry accepts Matplotlib Text options plus ``text``, ``visible`` and
    ``x`` (figure fraction). Hidden entries create no artists, so a tight export
    crops the canvas to the remaining DTPM content.
    """
    if not anchor_artists:
        raise ValueError("anchor_artists must contain the lower axis titles")
    settings = resolve_style(style)["bottom_texts"]
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    y = min(item.get_window_extent(renderer).y0 for item in anchor_artists)
    made = []
    for entry in entries:
        if not entry.get("visible", True):
            continue
        y -= settings["gap_from_axes_px"] if not made else settings["line_gap_px"]
        payload = dict(entry)
        content = payload.pop("text")
        payload.pop("visible", None)
        x = payload.pop("x", .5)
        payload.setdefault("ha", "center")
        payload["va"] = "top"
        position = fig.transFigure.inverted().transform((x*fig.bbox.width, y))
        artist = fig.text(*position, content, **payload)
        made.append(artist)
        fig.canvas.draw()
        y = artist.get_window_extent(fig.canvas.get_renderer()).y0
    return made


def add_top_texts(fig, diamond_ax, diamond_tip, entries, *, style=None):
    """Stack visible top texts above the diamond tip with configurable gaps.

    ``entries`` are ordered from highest title to lowest subtitle. Positions
    are calculated from the visible tip after all panel layout operations.
    """
    settings = resolve_style(style)["top_texts"]
    fig.canvas.draw()
    y = diamond_ax.transData.transform(diamond_tip)[1]
    made_reversed = []
    for entry in reversed(entries):
        if not entry.get("visible", True):
            continue
        y += settings["gap_from_diamond_px"] if not made_reversed else settings["line_gap_px"]
        payload = dict(entry)
        content = payload.pop("text")
        payload.pop("visible", None)
        x = payload.pop("x", .5)
        payload.setdefault("ha", "center")
        payload["va"] = "bottom"
        position = fig.transFigure.inverted().transform((x*fig.bbox.width, y))
        artist = fig.text(*position, content, **payload)
        made_reversed.append(artist)
        fig.canvas.draw()
        y = artist.get_window_extent(fig.canvas.get_renderer()).y1
    return list(reversed(made_reversed))
