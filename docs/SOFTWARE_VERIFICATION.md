# Software verification

## Verification boundary

Software verification checks that the implementation follows its declared equations, domains, schemas, numerical rules, and classification precedence. It does not establish independent physical-model validation, measurement-system uncertainty, certification, safety suitability, or fitness for a real acceptance process.

The compact model has not received independent physical-model validation. The available canonical curves belong to one stack and one protocol and are used for calibration and regression checking.

## Public-export verification

Executed from a newly created Python environment inside the clean public export on 2026-08-16:

| Check | Result |
|---|---|
| Python environment | Python 3.12.10 |
| Editable installation with public `.[dev]` dependencies | Passed |
| Package import and version smoke test | Passed; version `0.1.0` |
| CLI smoke test | Passed; `acquire`, `audit`, and `run` available |
| Ruff | `All checks passed!` |
| Dataset-independent Pytest selection | 42 passed, 2 deselected, 10.96 s |

Command used for the public CI-equivalent test subset:

```text
ruff check .
pytest -m "not canonical and not pdf"
```

The two deselected tests are deliberately environment-gated:

- the canonical integration/regression test requires the separately obtained canonical archive;
- the PDF backend test requires a Playwright Chromium installation.

Neither canonical data nor browser binaries were copied into or used to make the public-export test pass.

## Dataset-independent coverage

The selected suite verifies:

- model sign, numerical regression, domain guards, monotonicity, and five-cell stack consistency;
- strict model configuration and user-declared/null tolerance loading;
- measured interpolation, duplicate handling, and no-extrapolation behaviour;
- parameter recovery, RMSE, conditional covariance and correlation, fit-quality warnings, and invalid-fit flags;
- positional parser behaviour, mojibake-tolerant headers, ramp direction, and schema failures;
- verdict precedence, exact tolerance boundaries, and the no-input state;
- archive safety and acquisition failure handling without downloading production data;
- employer-neutral report positioning, uncertainty limitations, effective-parameter wording, classification sensitivity, and HTML generation using synthetic fixtures.

## Canonical local verification

After lawful separate acquisition, `pytest -m canonical` checks the exact archive SHA-256, complete FC1 inventory, eight-curve schema, descending recorded ramps, five-cell `Ustack/5` construction, fit domain, binding fixed values, and the stored T000 software-regression anchor.

The canonical test skips when `data/raw/FC1_FC2_Excel.zip` is absent. The GitHub Actions workflow does not download or execute against the dataset.

## Optional PDF verification

The application always renders HTML first. The PDF test can be run after installing Chromium:

```text
python -m playwright install chromium
pytest -m pdf
```

If the required backend is unavailable, the implementation reports the dependency failure and does not silently select a different reporting architecture.

## CI preparation

`.github/workflows/ci.yml` targets Python 3.11, installs the public development dependencies, runs Ruff, and runs the same dataset-independent/non-PDF test selection. It contains no canonical download step and has not been activated or pushed.

