# Code provenance and historical record

The current DTPM density implementation defines its cell grid from the affine
coordinates of the two triangular domains and the response diamond. Frequency
breaks use explicit arithmetic, geometric, empirical quantile, standard
deviation, or logarithmic formulas. The current implementation does not import
or bundle D-Piper code. The public option `density_geometry="piper"` and the
function name `piper_cell_collection` remain for compatibility with saved
configurations; they do not select an external implementation.
Category color assignment and legend construction are implemented in
`src/geopropmap/categories.py` from the supplied record labels and Matplotlib
artists; this module does not import or bundle D-Piper code.

Earlier project revisions described the density routines and grouped-point
display as adaptations of D-Piper (Moreno Merino et al., 2021, DOI
10.1016/j.envsoft.2021.104979). That historical provenance remains recorded in
the project changelog and methods log. The present rewrite does not by itself
establish a legal clean-room finding or authorize relicensing. The package
continues to use GPL-3.0-only pending a separate provenance review.

Scientific antecedents for multi-panel diagrams and frequency displays belong
in the research article. P02 data and externally sourced thresholds retain
their own citations independently of this software provenance record.
