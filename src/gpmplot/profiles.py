"""Five reproducible visual profiles shared by DTPM, TRPM and CMFM."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from .style import resolve_style

PROFILE_NAMES = ("demo", "journal", "high_contrast", "grayscale", "exploratory")
DEFAULT_PROFILE = "demo"
_DEMO = Path(__file__).resolve().parent / "demo"
_BASE_SHA256 = {
    "style.json": "4a93b66e363613026dc313d077712e772038151ea343ed05ead3fbed8f4d1237",
    "presentation.json": "1710d1118d7e36b4aa3bee4b9ae132e50bd75c962725dc1813230cbae124ae81",
}

# Values here are presentation choices, never data transforms or facies rules.
_OVERRIDES = {
    "demo": ({}, {}),
    "journal": (
        {"frame": {"grid": "#9aaac1", "grid_alpha": .55,
                   "fills": ["#e8f0f8", "#f0edf8", "#eaf0f7"],
                   "outline_width": 1.15, "grid_width": .55},
         "facies": {"colors": ["#244b78", "#547dad", "#6e4b91", "#a36b9d"],
                    "fill_colors": ["#b8cde8", "#d4e1f2", "#c9b8df", "#e5c6df"],
                    "boundary_styles": {"R1": {"color": "#394c70"},
                                        "R2": {"color": "#394c70"}}},
         "markers": {"panels": {
             "A": {"color": "#244b78", "size": 23, "alpha": .8},
             "B": {"color": "#6e4b91", "size": 27, "alpha": .8},
             "R": {"color": "#547dad", "size": 26, "alpha": .8}}},
         "text": {"axis_size": 7.5}},
        {"export_dpi": 300}),
    "high_contrast": (
        {"frame": {"ink": "#111111", "grid": "#59646b", "muted": "#303b40",
                   "grid_alpha": .8, "grid_width": .9,
                   "fills": ["#e8f0ff", "#fff6d7", "#fce5ef"],
                   "outline_width": 1.7},
         "facies": {"colors": ["#0057b8", "#c68a00", "#bd1550", "#008b87"],
                    "fill_colors": ["#76a9ed", "#ffdb52", "#f28dae", "#65cfca"],
                    "boundary_styles": {"R1": {"color": "#2b2130", "linewidth": 2.2},
                                        "R2": {"color": "#2b2130", "linewidth": 2.2}}},
         "markers": {"panels": {
             "A": {"color": "#0057b8", "edgecolor": "#002c3a", "alpha": 1.0},
             "B": {"color": "#c68a00", "edgecolor": "#3f1e00", "alpha": 1.0},
             "R": {"color": "#bd1550", "edgecolor": "#211039", "alpha": 1.0}}},
         "side_axes": {"tick_size": 7.5, "title_size": 9}},
        {"export_dpi": 220}),
    "grayscale": (
        {"frame": {"ink": "#202020", "grid": "#a0a0a0", "muted": "#444444",
                   "fills": ["#f0f0f0", "#f8f8f8", "#e8e8e8"],
                   "grid_alpha": .75},
         "facies": {"colors": ["#303030", "#606060", "#909090", "#bcbcbc"],
                    "fill_colors": ["#e8e8e8", "#bdbdbd", "#969696", "#656565"],
                    "boundary_styles": {"R1": {"color": "#303030"},
                                        "R2": {"color": "#303030"}}},
         "markers": {"panels": {
             "A": {"color": "#333333", "edgecolor": "#111111", "alpha": .8},
             "B": {"color": "#777777", "edgecolor": "#222222", "alpha": .85},
             "R": {"color": "#555555", "edgecolor": "#111111", "alpha": .8}}}},
        {"export_dpi": 300}),
    "exploratory": (
        {"frame": {"grid": "#8d8ab0", "grid_alpha": .8,
                   "fills": ["#f1e5fa", "#e3f5f2", "#f5f8dc"]},
         "facies": {"colors": ["#8738b8", "#d52683", "#168f89", "#7a9d00"],
                    "fill_colors": ["#cda2f2", "#f4a4cb", "#83d9d0", "#d8e679"],
                    "boundary_styles": {"R1": {"color": "#5e338c"},
                                        "R2": {"color": "#5e338c"}}},
         "markers": {"panels": {
             "A": {"color": "#8738b8", "size": 42, "alpha": .72},
             "B": {"color": "#168f89", "size": 48, "alpha": .72},
             "R": {"color": "#d52683", "size": 46, "alpha": .72}}}},
        {"export_dpi": 160}),
}


# Canvas room for panels taller than triangles. Colors, markers, fonts and the
# response diamond always come from the selected DTPM profile.
_ARCHITECTURE_OVERRIDES = {
    "dtpm": ({}, {}),
    "trpm": (
        {"canvas": {"figsize": [10.8, 10.8]},
         "legend": {"anchor": [.61, .853]},
         "density": {"colorbar_position": [.755, .552, .014, .2444]},
         "modes": {"hybrid_colorbar_position": [.94, .42, .012, .375]}},
        {"diamond_position": [.28, .4785, .44, .4563], "panel_shift_y": .19}),
    "cmfm": (
        {"canvas": {"figsize": [10.8, 8.8]},
         "architectures": {"matrix_region": [.17, .10, .64, .25],
                           "matrix_colorbar_position": [.755, .42, .014, .24]}},
        {"diamond_position": [.28, .36, .44, .56], "panel_shift_y": .02}),
}


def _merge(target, changes):
    """Apply nested partial changes in place and return the target."""
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _merge(target[key], value)
        else:
            target[key] = deepcopy(value)
    return target


def _verified_base(name):
    """Detect accidental removal or editing of a bundled profile source."""
    path = _DEMO / name
    try:
        payload = path.read_bytes()
    except FileNotFoundError as exc:
        raise ValueError(f"Bundled profile source is missing: {name}") from exc
    if hashlib.sha256(payload).hexdigest() != _BASE_SHA256[name]:
        raise ValueError(f"Bundled profile source failed integrity check: {name}")
    return json.loads(payload)


def resolve_profile(profile: str = DEFAULT_PROFILE, architecture: str = "dtpm") -> tuple[dict, dict]:
    """Return fresh, validated copies of a protected named profile.

    ``architecture`` only adjusts canvas room; the visual identity is shared.
    """
    if architecture not in _ARCHITECTURE_OVERRIDES:
        raise ValueError("architecture must be dtpm, trpm or cmfm")
    if profile not in PROFILE_NAMES:
        raise ValueError(f"Unknown profile {profile!r}; choose from {PROFILE_NAMES}")
    core = _verified_base("style.json")
    presentation = _verified_base("presentation.json")
    core_changes, presentation_changes = _OVERRIDES[profile]
    _merge(core, core_changes)
    _merge(presentation, presentation_changes)
    canvas_changes, layout_changes = _ARCHITECTURE_OVERRIDES[architecture]
    _merge(core, canvas_changes)
    _merge(presentation, layout_changes)
    return resolve_style(core), presentation
