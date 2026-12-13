# P02 release example

G5 outer repeat 1, fold 0, linear OLS predictions. These are held-out rows; response bounds come exclusively from the corresponding outer training set. Original source: Natocho et al., DOI 10.1002/fsn3.4167, Table 2. Moisture basis is not explicit in the table. Source article/data license: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: selected one held-out fold, retained six input columns, assigned stable IDs, and added linear OLS out-of-fold predictions. The original source remains authoritative. The full extraction and validation audit is in the research project, not bundled here. This example demonstrates installed plotting, not prospective prediction or model fitting.

The full 68-run **observed-response facies figure** is packaged separately at
`src/mpldtpm/p02/`. It uses measured Table 2 responses, not this fold-0 OLS
example. Its `figure.py`, source-data copy, config, presentation and styles
are included in the wheel; run `python -m mpldtpm.p02.figure --help` after
installation. The project-level `Scripts/example_p02_mpltern_interactive.py`
is a compatibility launcher for that packaged figure.
