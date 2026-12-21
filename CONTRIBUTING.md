# Contributing to gpmplot: design rule

Every new visual feature must be a public, reproducible parameter. Put defaults in `src/gpmplot/style.py`, allow partial overrides through `plot(..., style=...)` and CLI JSON where applicable, document units and meaning, and preserve default compatibility. Add a test that verifies the visible effect without changing coordinates or numerical results. Do not hide colors, fonts, positions, distances, grids, lines, markers, titles, legends, or export settings inside drawing functions. Identify mathematical invariants as such in code and documentation.

Return Matplotlib artists and axes for adjustments without a dedicated DTPM setting; do not block `Artist.set(...)`. Do not use Pylustrator as a runtime dependency or as a source of truth for geometry or data.

Software tests use the bundled Demo data, never a research case. When Demo lacks a needed situation, edit a copy of its records inside the test. `tests/demo_cases.py` loads Demo and builds those edited copies.

Before a commit, run the checks of the continuous integration: `ruff check src tests examples`, `mypy` and `python -m pytest -n auto --dist loadfile tests`. `pip install -e ".[interactive,test,dev]"` installs their tools. Annotate every new public function; the package ships `py.typed`, so its annotations are part of the API.

`tests/test_visual.py` compares the Demo gallery with reduced reference images in `tests/baseline`. The references hold for the Matplotlib version in `tests/baseline/matplotlib_version.txt`, because the layout follows measured text sizes; other versions skip the test. After an intended visual change, install that version, run `GPMPLOT_UPDATE_BASELINES=1 python -m pytest tests/test_visual.py`, inspect the new images and commit them. To move the references to a new Matplotlib release, run the same command with that release installed.
