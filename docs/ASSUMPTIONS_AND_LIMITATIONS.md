# Assumptions and limitations

## Declared assumptions

- `A=0.026 V`, `B=0.01 V`, and `j_L=1.4 A/cm²` are fixed model inputs. They are not measurements fitted from FC1.
- `N=5` is a documented dataset fact supported by the five individual voltage columns.
- The primary measured per-cell series is computed as `Ustack/5`.
- Ordinary unweighted least squares is used because no defensible pointwise uncertainty weights are supplied.
- Exact duplicate current-density values are averaged only for diagnostic interpolation. Valid fit-domain rows remain in the fit.
- User criteria are external declarations. The supplied example contains null placeholders and cannot produce a verdict.

## Data limitations

- The polarization workbooks contain voltage, current, and current density but no ramp-time temperature, pressure, humidity, or flow columns.
- Missing ramp metadata are not inferred or fabricated.
- The measurements are continuous ramps, not stabilized galvanostatic dwell points.
- The available current-density range does not support a measured or extrapolated diagnostic result at `1.8 A/cm²`.
- All eight characterizations belong to one stack and one experimental protocol.

## Model limitations

- The compact equation is defined only for `j>0` and `j<j_L` and is not interpreted at zero current.
- `E_star` is an effective fitted voltage parameter, not OCV, Nernst voltage, or a directly measured reversible voltage.
- `R` is an effective area-specific ohmic curve-fit parameter, not automatically membrane resistance.
- `j_L` is a fixed declared value, not a fitted result.
- A parameter change cannot uniquely identify a physical fault from polarization curves alone.
- The model has not received independent physical-model validation. Fitting all eight curves demonstrates calibration and fit quality, not independent predictive validation.

## Uncertainty limitations

- Reported intervals are conditional linearized fit confidence intervals.
- Ramp measurements are temporally correlated.
- No pointwise measurement-uncertainty or autocorrelation model is available.
- The intervals are not total experimental or GUM-style measurement uncertainty.
- A narrow numerical interval does not prove physical certainty or model completeness.

## Classification limitations

- `PASS`, `WARNING`, and `INVESTIGATE` are workflow labels relative to user-declared demonstration criteria.
- The software contains no industry, manufacturer, marine, FAT, SAT, JRC pass/fail, certification, or safety limits.
- The labels are not certification, safety assessment, compliance determination, or an acceptance certificate.
- Without complete criteria, the only permitted status is `NO VERDICT — USER INPUT REQUIRED`.

## Scope exclusions

The MVP implements no EIS analysis, degradation extension, synthetic fault annex, machine learning, deep learning, PINNs, remaining-useful-life prediction, digital-twin claim, dashboard-first interface, hydrogen alarm logic, or second fuel-cell model.

