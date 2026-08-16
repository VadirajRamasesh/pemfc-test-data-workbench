# Sources

This register lists the public sources that directly support the exported MVP. It excludes internal research notes and sources used only for rejected or out-of-scope features.

## Dataset and protocol

1. **Harel, Fabien.** *IEEE PHM Data Challenge 2014.* dataUBFC, 2021. DOI: [10.25666/DATAUBFC-2021-07-19](https://doi.org/10.25666/DATAUBFC-2021-07-19). Canonical dataset record, archive, characterization schedule, and stated licence.
2. **FCLAB/FEMTO-ST.** *IEEE PHM 2014 Data Challenge — Details for participants.* 2014. Dataset-creator documentation for the five-cell stack, `1 A/cm²` maximum current density, workbook schemas, operating protocol, and characterization sequence.
3. **Pahon, E.; Péra, M.-C.; Bouquain, D.; Hissel, D.** “Impact of current ripples on the durability of proton exchange membrane fuel cells based on two ageing datasets.” *Data in Brief* 45 (2022), 108601. DOI: [10.1016/j.dib.2022.108601](https://doi.org/10.1016/j.dib.2022.108601). Experimental context and periodic characterization design.

Only the canonical DOI archive is admitted as production data. Public mirrors are not acquisition fallbacks and are not referenced by the production code.

## Polarization-model basis and identifiability

4. **Lechartier, E.; Laffly, E.; Péra, M.-C.; Gouriveau, R.; Hissel, D.; Zerhouni, N.** “Proton exchange membrane fuel cell behavioral model suitable for prognostics.” *International Journal of Hydrogen Energy* 40 (2015), 8384–8397. HAL: [hal-02963404](https://hal.science/hal-02963404). Published modelling precedent on FC1/FC2; the exported implementation deliberately uses a smaller model.
5. **Bressel, M.; Hilairet, M.; Hissel, D.; Ould Bouamama, B.** “Extended Kalman Filter for prognostic of Proton Exchange Membrane Fuel Cell.” *Applied Energy* 164 (2016), 220–227. HAL: [hal-01558212](https://hal.science/hal-01558212). Supports the semi-empirical model family and the need to avoid separately interpreting correlated parameters.
6. **OPEM documentation.** “Larminie–Dicks static model.” [ecsim.site/opem/doc/Static/Larminie_Dicks.html](https://www.ecsim.site/opem/doc/Static/Larminie_Dicks.html). Used only to confirm the `+B·ln(1-i/i_L)` sign convention and a software-regression precedent; its teaching parameter set is not an FC1 expectation.

The production implementation fits only `E_star` and `R`; it does not implement the complete models described by these papers.

## Diagnostic-location terminology and uncertainty framing

7. **European Commission Joint Research Centre.** *EU Harmonised Test Protocols for PEMFC MEA Testing in Single Cell Configuration for Automotive Applications.* JRC99115. Supports the reporting vocabulary for `0.1` and `0.8 A/cm²` and explains why stabilized single-cell dwell criteria must not be applied to continuous stack ramps.

The project adopts diagnostic-location vocabulary only. It does not adopt JRC acceptance criteria, and it does not claim JRC protocol compliance.

## Implementation evidence

The exact production equation, configuration, parser behaviour, canonical archive hash, and regression guards are directly executable in `src/`, `config/model.yaml`, `data/provenance/canonical_manifest.json`, and `tests/`. See [METHOD.md](METHOD.md) for source-to-code-to-test traceability.

