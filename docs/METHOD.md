# Method

## Scope

The workbench implements one reproducible workflow for the public PHM-2014 FC1 polarization curves:

```text
canonical archive audit
  → strict FC1 polarization parsing
  → T000 baseline comparison
  → measured interpolation at 0.1 and 0.8 A/cm²
  → one two-parameter semi-empirical fit
  → conditional linearized fit uncertainty and correlation
  → user-declared workflow classification
  → German HTML/PDF Demonstrationsbericht
```

Ageing-series analysis, EIS analysis, prognostics, safety logic, machine learning, and a second polarization model are outside this implementation.

## Canonical data gate

Production input must originate from DOI `10.25666/DATAUBFC-2021-07-19`. The archive is not bundled.

Before extraction, the acquisition module:

1. checks ZIP integrity and rejects unsafe member paths;
2. records archive size and SHA-256;
3. requires the complete expected FC1 inventory;
4. inventories eight polarization, three ageing, and 31 EIS files;
5. extracts only the expected FC1 members;
6. refuses to overwrite a mismatching extracted file.

The canonical archive used for regression verification has SHA-256 `DE09222C60674B9625D2EB45B0BDEC4B890E9C1D98645CF4501CA8D3BC29D992`. A different archive, file inventory, or schema is an `EVIDENCE GAP`, not an invitation to substitute a mirror.

## Polarization parser

Each `FC1_Pola_T###.xlsx` workbook is expected to contain one populated sheet and eight columns in this positional order:

1. `U1` through `U5` in volts;
2. `Ustack` in volts;
3. `I` in amperes;
4. `J` in amperes per square centimetre.

Position is primary because canonical headers contain encoding artefacts. Normalized header roles provide a secondary check. Every data row must be complete, numeric, finite, and have positive `J`. The parser detects whether a ramp is ascending or descending rather than assuming direction.

The primary measured per-cell signal is:

```text
V_measured = Ustack / 5
```

The individual cell columns are retained for stack-sum quality checks.

## Measured diagnostic values

For reporting current density `j_target` at `0.1` and `0.8 A/cm²`, duplicate recorded `J` values are averaged only for interpolation. Linear interpolation then uses the two neighbouring measured points. Extrapolation is rejected.

For a later characterization:

```text
ΔV(j_target) = V_later(j_target) - V_T000(j_target)
```

These are measured-data comparisons, not model predictions. The workbench does not evaluate or extrapolate to `1.8 A/cm²`.

## Production model

The single implemented per-cell equation is:

```text
V_cell(j) = E_star - A*ln(j) - R*j + B*ln(1 - j/j_L)
V_stack   = N*V_cell
```

The sign before `B` is plus. Inside the valid domain, `ln(1-j/j_L)` is negative and therefore represents a voltage loss.

| Symbol | Treatment | Unit | Binding value or meaning |
|---|---|---|---|
| `E_star` | fitted | V | effective fitted voltage parameter |
| `R` | fitted | Ω·cm² | effective area-specific ohmic curve-fit parameter |
| `A` | fixed | V | `0.026` |
| `B` | fixed | V | `0.01` |
| `j_L` | fixed | A/cm² | `1.4` |
| `N` | fixed from dataset documentation | cells | `5` |

The equation requires `j > 0` and `j < j_L`. The fit view is restricted to:

```text
j > 0.02 A/cm²
j <= 1.0 A/cm²
```

`E_star` is not OCV, Nernst voltage, or a measured reversible voltage. `R` is not automatically membrane resistance. The equation is invalid at `j=0`, so no zero-current analytical interpretation is used.

## Least-squares fit

Only `E_star` and `R` are optimized. Fixed values do not become fit parameters.

The bounded objective is:

```text
minimize  Σ [V_measured(j_i) - V_cell(j_i; E_star, R)]²
```

with bounds:

```text
0.7 <= E_star <= 1.2 V
0.01 <= R <= 0.5 Ω·cm²
```

SciPy `least_squares` uses the trust-region reflective method, linear loss, Jacobian scaling, and strict numerical tolerances. The first curve starts from `(1.0 V, 0.06 Ω·cm²)`; each later valid fit starts from the preceding result.

Residuals are defined as measured minus fitted voltage. Fit quality is summarized by:

```text
RMSE = sqrt((1/n) * Σ residual_i²)
```

and the maximum absolute residual.

## Conditional linearized fit uncertainty

For `n` fit points and `p=2` fitted parameters, the implementation uses the optimizer Jacobian `J` and residual sum of squares:

```text
s²   = SSE / (n - p)
Cov  = s² * (JᵀJ)⁻¹
SE_k = sqrt(Cov_kk)
CI_k = estimate_k ± t_(0.975,n-p) * SE_k
corr_ij = Cov_ij / sqrt(Cov_ii * Cov_jj)
```

These outputs are always described as **95% conditional linearized fit confidence intervals**. The ramp samples are temporally correlated, and neither pointwise measurement uncertainty nor an autocorrelation model is available. Consequently, the intervals are not total experimental uncertainty or GUM-style measurement uncertainty. A numerically narrow interval does not establish physical certainty.

## Fit-status guards

`fit_quality_warning` is separate from `fit_invalid`.

`fit_quality_warning` is true only when the optimizer succeeds and RMSE exceeds a user-declared fit-quality threshold.

`fit_invalid` is true if any of the following occurs:

- optimizer failure;
- non-finite parameters or residuals;
- an active fitting bound;
- rank-deficient Jacobian;
- severe scaled-Jacobian degeneracy;
- covariance, standard error, or correlation cannot be estimated.

An invalid fit takes precedence over ordinary threshold classification.

## Workflow classification

No numerical criteria are built into the software as defaults. An incomplete or absent user file produces `NO VERDICT — USER INPUT REQUIRED`.

With complete declarations, precedence is:

1. **INVESTIGATE** if either fit is invalid, either fitted-parameter confidence interval spans zero, either voltage deviation exceeds twice its own declared limit, or both diagnostic limits are exceeded.
2. **WARNING** if exactly one diagnostic limit is exceeded, either fit has an RMSE quality warning, or declared absolute drift budgets for `E_star` or `R` are exceeded.
3. **PASS** otherwise.

Every classification is relative to the supplied demonstration inputs. It is not certification, safety assessment, compliance, or a real acceptance decision.

## Reporting

The pipeline writes machine-readable JSON/CSV results and generates HTML first. PDF generation uses Playwright/Chromium only; dependency failure is reported rather than silently switching backends.

Generated reports and data-derived figures are intentionally excluded from this initial public export.

## Requirement traceability

| Requirement | Code | Principal tests |
|---|---|---|
| Canonical DOI-only acquisition and ZIP audit | `acquisition/canonical.py` | `test_acquisition.py`, canonical archive test |
| Positional schema and ramp detection | `data/polarization.py` | `test_parser.py`, canonical archive test |
| Plus-`B` equation and domain | `model/polarization.py` | `test_model.py` |
| Measured interpolation without extrapolation | `analysis/diagnostics.py` | `test_diagnostics.py` |
| Two-parameter fit, CI, correlation and flags | `analysis/fitting.py` | `test_fitting.py`, canonical archive test |
| Classification precedence and no-input state | `analysis/verdict.py` | `test_verdict.py` |
| Human-facing report wording | `reporting/` | `test_html_report.py`, optional PDF test |

