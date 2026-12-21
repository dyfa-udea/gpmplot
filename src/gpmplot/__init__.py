"""Linked DTPM, TRPM and CMFM diagrams for supplied responses.

DTPM uses two ternaries, TRPM two conditional-ratio rhombi, and CMFM observed
joint matrices. The three share one response diamond, style and profile system.

The package draws provided responses and does not fit a prediction model.
"""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

from .api import decode, encode
from .architectures import (
    MatrixConfig,
    aggregate_eo_matrix,
    find_hidden_pairs,
    load_matrix_config,
    matrix_records,
    trpm_coordinates,
    trpm_ratios,
    trpm_to_shares,
    validate_matrix,
)
from .axis_scale import AXIS_NAMES, RATIO_AXIS_NAMES, inverse_ternary_focus, ternary_focus
from .crossing import (
    crossing_index,
    describe_crossing,
    expected_matrix,
    group_matrix,
    margin_records,
    marginal_bounds,
)
from .demo_layout import render as render_profile
from .diagram_style import add_bottom_texts, add_top_texts, annotate_side
from .encoding import EncodedInputs, VariableSpec, decode_inputs, encode_inputs
from .facies_view import add_facies_selector, export_facies_views
from .geometry import diamond_to_response, response_to_diamond, ternary_to_xy, xy_to_ternary
from .layers import wilson_interval
from .plotting import plot, scatter
from .profiles import DEFAULT_PROFILE, PROFILE_NAMES, resolve_profile
from .query import load_target, query_target
from .reference import add_reference_points
from .schema import Config, ResponseSpec, load_config, with_labels
from .state import FigureState
from .style import DEFAULT_STYLE, resolve_style
from .validation import export_coordinates, read_csv, validate

try:
    __version__ = _version("gpmplot")
except PackageNotFoundError:  # Imported from a source tree that is not installed.
    __version__ = "0+unknown"

__all__ = [
    "__version__",
    "VariableSpec",
    "encode", "decode",
    "EncodedInputs",
    "encode_inputs",
    "decode_inputs",
    "ternary_to_xy",
    "xy_to_ternary",
    "response_to_diamond",
    "diamond_to_response",
    "Config", "ResponseSpec", "load_config", "with_labels", "validate", "plot", "scatter",
    "read_csv", "export_coordinates", "load_target", "query_target",
    "DEFAULT_STYLE", "resolve_style",
    "annotate_side",
    "add_bottom_texts",
    "add_top_texts",
    "AXIS_NAMES", "RATIO_AXIS_NAMES", "ternary_focus", "inverse_ternary_focus",
    "add_facies_selector", "export_facies_views",
    "add_reference_points",
    "PROFILE_NAMES", "DEFAULT_PROFILE", "resolve_profile", "render_profile",
    "MatrixConfig", "load_matrix_config", "validate_matrix",
    "aggregate_eo_matrix", "trpm_ratios", "trpm_to_shares",
    "trpm_coordinates", "matrix_records", "find_hidden_pairs",
    "crossing_index", "expected_matrix", "marginal_bounds", "describe_crossing",
    "group_matrix", "margin_records", "wilson_interval", "FigureState",
]
