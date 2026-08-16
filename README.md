# PEMFC Test-Data Workbench

**Public-data engineering demonstrator for reproducible PEMFC polarization-curve parsing, fitting, uncertainty analysis, and reporting.**

Author: [Vadiraja Ramasesh](https://github.com/VadirajRamasesh) (`VadirajRamasesh`)

```text
Public canonical dataset
  → provenance verification
  → polarization parser
  → baseline comparison
  → semi-empirical curve fitting
  → conditional fit uncertainty
  → user-declared workflow criteria
  → technical report
```

> Independent public-data engineering demonstrator. Not affiliated with, endorsed by, or produced for thyssenkrupp Marine Systems (TKMS). No proprietary or confidential information was used.

## 1. Why this project exists

Engineering data workflows need more than a curve fit. They need provenance, defensive parsing, explicit assumptions, numerical guardrails, traceable calculations, reviewable outputs, and honest limits on interpretation.

This project demonstrates that complete workflow using the public FC1 polarization data from the IEEE PHM Data Challenge 2014. The scientific durability experiment is treated as a software and engineering-method demonstrator. It is not presented as operational experience or as evidence from a real acceptance activity.

## 2. What it does

- Obtains or audits the canonical DOI archive and records its SHA-256 and inventory.
- Parses all eight FC1 polarization workbooks using positional schema checks, tolerant header normalization, and ramp-direction detection.
- Uses the `t=0 h` characterization as a baseline reference for later curves.
- Interpolates measured per-cell voltage at `0.1` and `0.8 A/cm²` without model extrapolation.
- Fits one declared semi-empirical polarization model to each curve.
- Reports `E_star`, `R`, residual metrics, 95% conditional linearized fit confidence intervals, and parameter correlation.
- Applies classifications only when a user supplies explicit demonstration criteria.
- Generates inspectable HTML before optional PDF generation.

## 3. Engineering workflow

The workflow separates four kinds of information:

1. **Measured public data:** workbook voltages, current, and current density.
2. **Computed results:** per-cell voltage, interpolations, fitted values, residuals, RMSE, covariance, correlation, and classifications.
3. **Declared assumptions:** fixed model parameters, fit bounds, fit domain, and user criteria.
4. **Unavailable information:** ramp-time temperature, pressure, humidity, and a pointwise measurement-uncertainty model are not fabricated.

Any canonical inventory or schema mismatch stops processing as an `EVIDENCE GAP` instead of silently adapting the input.

## 4. Dataset and provenance

The production dataset is obtained separately from the canonical record:

- Creator: Fabien Harel
- Title: *IEEE PHM Data Challenge 2014*
- Publisher: dataUBFC
- DOI: [10.25666/DATAUBFC-2021-07-19](https://doi.org/10.25666/DATAUBFC-2021-07-19)
- Licence stated by the canonical repository: [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)
- Canonical archive SHA-256 used by the verified build: `DE09222C60674B9625D2EB45B0BDEC4B890E9C1D98645CF4501CA8D3BC29D992`

The raw ZIP and extracted workbooks are not distributed in this repository. See [DATA_NOTICE.md](DATA_NOTICE.md) and place the separately obtained archive at `data/raw/FC1_FC2_Excel.zip`.

The included provenance manifest records archive inventory and member hashes without containing raw measurements.

## 5. Model

For current density `j` in `A/cm²`:

```text
V cell(j) = E_star - A*ln(j) - R*j + B*ln(1 - j/j_L)
V_stack   = N * V_cell
```

The sign before the `B` term is **plus**. Since `ln(1-j/j_L)` is negative inside the valid domain, this term contributes a voltage loss.

| Quantity | Treatment | Unit | Value or role |
|---|---|---|---|
| `E_star` | fitted | V | effective fitted voltage parameter |
| `R` | fitted | Ω·cm² | effective area-specific ohmic curve-fit parameter |
| `A` | fixed, declared | V | `0.026` |
| `B` | fixed, declared | V | `0.01` |
| `j_L` | fixed, declared | A/cm² | `1.4` |
| `N` | documented stack fact | cells | `5` |

The mathematical domain is `j > 0` and `j < j_L`; fitting is restricted to `j > 0.02` and `j <= 1.0 A/cm²`.

`E_star` is not OCV, Nernst voltage, or a directly measured reversible voltage. `R` is not automatically membrane resistance. Both are effective parameters of this compact ramp-curve model.

## 6. Reference comparison

The `T000` curve is a baseline reference. For each later characterization, the workbench linearly interpolates the measured signal `Ustack/5` at `0.1` and `0.8 A/cm²` and calculates:

```text
ΔV(j) = V_later(j) - V_T000(j)
```

The diagnostic points are reporting locations, not imported acceptance criteria. The dataset does not support `1.8 A/cm²`; neither data nor model results are extrapolated there.

## 7. Conditional fit uncertainty

The fit uses bounded ordinary least squares for `E_star` and `R`. The Jacobian and residual variance produce a linearized covariance estimate, 95% confidence intervals, and the parameter-correlation matrix.

Every interval is labelled a **conditional linearized fit confidence interval**. Ramp measurements are temporally correlated and no pointwise measurement-uncertainty model is available. These intervals are therefore not total experimental uncertainty, not GUM-style measurement uncertainty, and not proof of physical certainty.

## 8. Workflow classification logic

Without a complete user declaration, the result is:

```text
NO VERDICT — USER INPUT REQUIRED
```

When criteria are supplied, the engine applies this precedence:

1. `INVESTIGATE` for an invalid fit, a fitted-parameter interval spanning zero, a deviation above twice its declared limit, or both diagnostic limits exceeded.
2. `WARNING` for exactly one diagnostic limit exceeded, an RMSE quality warning, or a declared `E_star`/`R` drift budget exceeded.
3. `PASS` only when none of the preceding conditions applies.

These are demonstration workflow classifications. They are not a real FAT/SAT/acceptance decision, an industry acceptance limit, certification, a safety assessment, or a statement about a real installation.

## 9. Software architecture

```mermaid
flowchart LR
    A["Canonical DOI archive"] --> B["Archive audit and provenance"]
    B --> C["FC1 extraction"]
    C --> D["Position-based polarization parser"]
    D --> E["Measured diagnostic interpolation"]
    D --> F["Two-parameter curve fit"]
    F --> G["Conditional CI and correlation"]
    E --> H["Baseline comparison"]
    G --> I["Fit-status guards"]
    H --> J["User-declared classification"]
    I --> J
    J --> K["HTML technical report"]
    K --> L["Optional PDF"]
```

| Area | Package |
|---|---|
| Canonical acquisition and ZIP audit | `pemfc_workbench.acquisition` |
| Polarization schema and parsing | `pemfc_workbench.data` |
| Model equation | `pemfc_workbench.model` |
| Diagnostics, fitting, sensitivity, verdicts | `pemfc_workbench.analysis` |
| HTML/PDF reporting | `pemfc_workbench.reporting` |
| End-to-end orchestration | `pemfc_workbench.pipeline` |

## 10. Reproducibility / installation

Python `3.11` or newer is required.

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

POSIX shell:

```bash
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

The software licence has not yet been selected; see [LICENSING_STATUS.md](LICENSING_STATUS.md).

## 11. Running dataset-independent tests

These checks use only synthetic software-verification fixtures and do not download the dataset:

```text
ruff check .
pytest -m "not canonical and not pdf"
```

The prepared GitHub Actions workflow runs only these dataset-independent checks.

## 12. Running canonical-data tests after obtaining the dataset

Option A—attempt acquisition only through the canonical DOI record:

```text
pemfc-workbench acquire
```

Option B—download `FC1_FC2_Excel.zip` in a browser from the DOI record and place it at `data/raw/FC1_FC2_Excel.zip`, then audit it:

```text
pemfc-workbench audit --acquisition-method manual_canonical_browser_download
```

The audit must reproduce the expected SHA-256 and inventory before parsing. Then run:

```text
pytest -m canonical
pemfc-workbench run --acquisition-method manual_canonical_browser_download --skip-pdf
```

Omit `--skip-pdf` only after installing the supported Chromium backend with `python -m playwright install chromium`. A user-created tolerance file may be passed with `--tolerances`; the shipped null example never supplies defaults.

## 13. Verification status

The codebase includes unit tests for model sign and domain, stack/cell consistency, parser behaviour, interpolation, parameter recovery, conditional covariance and correlation, fit-status flags, verdict boundaries, reporting text, ZIP safety, and acquisition failure handling.

A separate canonical test checks the archive hash, inventory, eight-curve schema, descending ramps, five-cell voltage construction, approved fit domain, fixed configuration, and the exact T000 software-regression anchor. It skips when the separately obtained archive is absent.

See [docs/SOFTWARE_VERIFICATION.md](docs/SOFTWARE_VERIFICATION.md) for executed public-export checks and the boundary between software verification and physical-model validation.

## 14. Assumptions and limitations

- `Ustack/5` is the primary measured per-cell signal.
- Duplicate measured current-density values are averaged only for diagnostic interpolation; fitting retains valid rows.
- Fits are unweighted because no defensible pointwise uncertainty weights are supplied.
- Temperature, pressure, and humidity are absent from the polarization workbooks and are not invented.
- The measurements are continuous ramps, not stabilized dwell points.
- The compact model has not received independent physical-model validation.
- Eight characterizations from one stack and one protocol cannot establish general predictive adequacy.

See [docs/ASSUMPTIONS_AND_LIMITATIONS.md](docs/ASSUMPTIONS_AND_LIMITATIONS.md).

## 15. What this project does NOT claim

This repository is not:

- a real FAT, SAT, acceptance, or commissioning system;
- a certification or compliance tool;
- a safety assessment, hydrogen-alarm system, or control system;
- an analysis of an employer, customer, naval, or submarine system;
- evidence of hands-on stack operation or commissioning work;
- a validated diagnostic method that uniquely identifies physical faults;
- a machine-learning, RUL, PINN, digital-twin, EIS, or dashboard-first product.

The generated report is a **Demonstrationsbericht** based on public research data.

## 16. AI-assisted development disclosure

AI coding tools accelerated implementation and documentation. Engineering specifications, source selection, review gates, canonical-data verification, algebraic regression checks, automated tests, assumptions, and limitations were explicitly documented and reviewed. The repository does not claim that every line was manually authored.

See [docs/AI_ASSISTED_DEVELOPMENT.md](docs/AI_ASSISTED_DEVELOPMENT.md).

## 17. References / citation

The implemented equation, dataset rules, and terminology are traced in [docs/METHOD.md](docs/METHOD.md) and [docs/SOURCES.md](docs/SOURCES.md). Citation metadata are provided in [CITATION.cff](CITATION.cff).

The raw dataset and all generated data-derived report assets remain outside this initial public export pending separate publication review.
