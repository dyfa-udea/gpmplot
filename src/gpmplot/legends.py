"""Borders of the legend boxes, and color bars stacked below a legend box."""

from matplotlib.legend import Legend


# Color bars that a figure may carry, in stacking order.
BARS = ("density_colorbar", "colorbar", "third_ratio_colorbar", "color_value_colorbar",
        "hybrid_colorbar")


def bar_orientation(style, default="vertical"):
    """Return the common orientation of the color bars, or the one of the layer."""
    return style["colorbar"]["orientation"] or default


def bar_axes(fig, style, position, parent=None):
    """Create the axes of a color bar.

    ``position`` is a rectangle in fractions of ``parent``, or of the figure. A bar
    that goes below the legend starts there and ``finish_legends`` moves it.
    """
    if parent is None or style["colorbar"]["placement"] == "legend":
        return fig.add_axes([.01, .01, .1, .02] if parent is not None else position)
    return parent.inset_axes(position)


def _main_legend(fig):
    """Return the legend that heads the stack: facies or groups, then target, then layers."""
    target = fig.dtpm_artists.get("target") or {}
    for legend in (*fig.legends, target.get("legend"), fig.dtpm_artists.get("layer_legend")):
        if legend is not None and legend.get_visible():
            return legend
    return None


def finish_legends(fig, style):
    """Draw the legend borders and place the color bars; call it after the panels moved.

    Gap, thickness and length are in points, so they do not depend on the canvas.
    """
    look = style["legend"]
    for legend in fig.findobj(Legend):
        if look["frame_all"]:
            legend.set_frame_on(True)
        if legend.get_frame_on():
            frame = legend.get_frame()
            if look["border_color"] is not None:
                frame.set_edgecolor(look["border_color"])
                frame.set_alpha(1)
            if look["border_width"] is not None:
                frame.set_linewidth(look["border_width"])
            if look["border_square"]:
                frame.set_boxstyle("square", pad=0)
    settings = style["colorbar"]
    bars = [fig.dtpm_artists[name] for name in BARS if fig.dtpm_artists.get(name) is not None]
    if settings["placement"] != "legend" or not bars:
        return
    legend = _main_legend(fig)
    if legend is None:
        raise ValueError("colorbar.placement='legend' needs a visible legend; use 'panel'")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    point = fig.dpi / 72
    box = legend.get_window_extent(renderer)
    top = box.y0
    for bar in bars:
        horizontal = bar.orientation == "horizontal"
        length = box.width if settings["length"] is None else settings["length"] * point
        width, height = ((length, settings["thickness"] * point) if horizontal else
                         (settings["thickness"] * point, length))
        bottom = top - settings["legend_gap"] * point - height
        bar.ax.set_position([box.x0 / fig.bbox.width, bottom / fig.bbox.height,
                             width / fig.bbox.width, height / fig.bbox.height])
        fig.canvas.draw()
        top = bar.ax.get_tightbbox(renderer).y0
