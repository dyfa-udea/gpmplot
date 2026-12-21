"""What gpmplot records on a figure it draws, available as ``fig.gpm``.

Every figure made by ``plot`` (DTPM, TRPM or CMFM) carries one ``FigureState``.
Its fields hold the resolved style, the drawn artists, the exact coordinates by
record ID and the optional layers, so results can be inspected or exported
without recomputing them. A field is ``None`` when its feature was not drawn.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FigureState:
    """Data and artists of one gpmplot figure (``fig.gpm``)."""

    architecture: str = "dtpm"
    """``dtpm``, ``trpm`` or ``cmfm``."""
    style: dict[str, Any] | None = None
    """Resolved style used for the figure."""
    artists: dict[str, Any] = field(default_factory=dict)
    """Drawn artists: ``points`` (artist to record ID), ``axes``, ``batches`` and others."""
    coordinates: dict[str, Any] | None = None
    """Panel coordinates by record ID (TRPM and CMFM)."""
    validation: dict[str, Any] | None = None
    """Validation report of the drawn records (TRPM and CMFM)."""
    axis_scale: dict[str, Any] | None = None
    """Display windows of the panels; source values are not changed."""
    magnitude_scale: dict[str, Any] | None = None
    """Marker-area scale for the group sum."""
    density_scale: Any = None
    """Shared frequency scale when records are shown as density cells."""
    panel_gap: float | None = None
    """Dimensionless gap between the lower panels (fraction of a side)."""
    horizontal_gap: float | None = None
    """Horizontal gap between the lower panels (fraction of a side)."""
    facies: dict[str, Any] | None = None
    """Facies rules, classes by record ID, counts and regions."""
    active_facies: str | None = None
    """Facies highlighted with ``set_facies``; ``None`` shows all."""
    set_facies: Callable[[str | None], dict[str, Any]] | None = None
    """Highlight one facies in every panel, or restore the full view with ``None``."""
    facies_selector: Any = None
    """Radio-button widget added by ``add_facies_selector``."""
    facies_selector_state: tuple[Any, Any] | None = None
    facies_original_artists: dict[Any, Any] | None = None
    target: dict[str, Any] | None = None
    """Response target and the IDs of its records."""
    layers: dict[str, Any] | None = None
    """Optional layers drawn over the figure, by name."""
    reference_points: list[dict[str, Any]] | None = None
    """Reference markers with their inputs, responses and source."""
    mode: str = "P"
    """Display mode: ``P``, ``G`` or ``H``."""
    hybrid_by_id: dict[str, Any] | None = None
    """Mode H probabilities and support by record ID."""
    hybrid_calibration_source: str | None = None
    """Declared source of the mode H probabilities."""
    select_record: Callable[..., Any] | None = None
    """Mark a record in all panels (used by the interactive cursor)."""
    selected_record: str | None = None
    """ID of the record marked last (CMFM)."""
    cursor: Any = None
    """``mplcursors`` cursor when ``interactive=True``."""
    matrices: dict[str, Any] | None = None
    """Joint matrices by record ID (CMFM)."""
    matrix_ids: list[str] | None = None
    """IDs of the matrices shown (CMFM)."""
    records: dict[str, dict[str, Any]] | None = None
    """Source records by ID (CMFM)."""
    lift: Callable[..., Any] | None = None
    refresh_links: Callable[[], None] | None = None
    pick_connection: int | None = None


def figure_state(fig) -> FigureState | None:
    """Return ``fig.gpm``, or ``None`` for a figure that gpmplot did not draw."""
    state = getattr(fig, "gpm", None)
    return state if isinstance(state, FigureState) else None
