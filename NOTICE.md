# Code provenance and historical record

The current DTPM density implementation defines its cell grid from the affine
coordinates of the two triangular domains and the response rhombus. Frequency
breaks use explicit arithmetic, geometric, empirical quantile, standard
deviation, or logarithmic formulas. The current implementation does not import
or bundle D-Piper code. The public option `density_geometry="piper"` and the
function name `piper_cell_collection` remain for compatibility with saved
configurations; they do not select an external implementation.
Category color assignment and legend construction are implemented in
`src/gpmplot/categories.py` from the supplied record labels and Matplotlib
artists; this module does not import or bundle D-Piper code.

Earlier project revisions described the density routines and grouped-point
display as adaptations of D-Piper (Moreno Merino et al., 2021, DOI
10.1016/j.envsoft.2021.104979). This notice records that historical
provenance; the git history keeps the earlier revisions. The present rewrite does not by itself
establish a legal clean-room finding or authorize relicensing. The package
continues to use GPL-3.0-only pending a separate provenance review.
