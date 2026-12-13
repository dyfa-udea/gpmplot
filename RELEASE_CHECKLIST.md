# G6 release checklist

This candidate is local. Do not call it a public release until every external item is verified.

- [x] GPL-3.0 license and historical provenance recorded in `LICENSE` and `NOTICE.md`.
- [ ] Complete independent source provenance review before claiming clean-room status or changing license.
- [x] Wheel/sdist build recipe, examples, tutorial source and Windows/Linux CI definition.
- [x] Local rc15 wheel installed in a separate environment; Demo profiles, package files, documentation, and command help checked against source. This is a local check, not a public CI run.
- [ ] Build and install a 0.5.0 wheel: rc15 predates TRPM and CMFM.
- [ ] Verify the actual rightsholder names for `CITATION.cff`; replace the project placeholder before publication.
- [ ] Confirm `mpldtpm` name availability with the packaging index immediately before registration.
- [ ] Run CI on Windows and Linux for declared Python versions; claim macOS support only after testing it.
- [ ] Create a public source repository, tag the exact tested version and publish wheel/sdist to PyPI.
- [ ] Archive that exact tag and distributions in Zenodo or equivalent; record the real DOI.
- [ ] Reinstall the published distribution in a second clean environment and regenerate article figures from it.
- [ ] Update the manuscript with exact version, source URL, DOI, license and verified commands.
