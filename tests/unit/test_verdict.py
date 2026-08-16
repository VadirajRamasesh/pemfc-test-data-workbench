from dataclasses import replace

import numpy as np

from pemfc_workbench.analysis.diagnostics import DiagnosticComparison, InterpolatedMeasurement
from pemfc_workbench.analysis.fitting import FitResult
from pemfc_workbench.analysis.verdict import Verdict, classify_comparison
from pemfc_workbench.config import SensitivityToleranceCase, ToleranceConfig


def _fit(hour: int, *, invalid=False, warning=False, e=1.05, r=0.06) -> FitResult:
    return FitResult(
        characterization_h=hour,
        E_star_V=e,
        R_ohm_cm2=r,
        E_star_CI95_V=(e - 0.001, e + 0.001),
        R_CI95_ohm_cm2=(r - 0.001, r + 0.001),
        covariance=((1.0, 0.0), (0.0, 1.0)),
        correlation=((1.0, 0.0), (0.0, 1.0)),
        rmse_V_per_cell=0.001,
        max_abs_residual_V_per_cell=0.002,
        residuals_V_per_cell=np.array([0.0]),
        fitted_voltage_V_per_cell=np.array([0.7]),
        fit_j_A_per_cm2=np.array([0.5]),
        optimizer_success=not invalid,
        optimizer_message="fixture",
        active_bounds=(0, 0),
        jacobian_rank=2,
        scaled_jacobian_condition_number=1.0,
        fit_quality_warning=warning,
        fit_invalid=invalid,
        invalid_reasons=("fixture",) if invalid else (),
    )


def _comparison(hour: int, target: float, delta_mV: float) -> DiagnosticComparison:
    measured = InterpolatedMeasurement(target, 0.7, target, target, (2,), (2,), True)
    return DiagnosticComparison(
        hour,
        target,
        0.7,
        0.7 + delta_mV / 1000,
        delta_mV / 1000,
        measured,
        measured,
    )


def _tolerances() -> ToleranceConfig:
    return ToleranceConfig(
        ready=True,
        missing_fields=(),
        declared_by="software verification fixture",
        declared_at="2026-08-11T12:00:00+02:00",
        tau_0_1_mV=10.0,
        tau_0_8_mV=10.0,
        fit_quality_max_rmse_mV=5.0,
        E_star_drift_abs_percent=10.0,
        R_drift_abs_percent=10.0,
        sensitivity_cases=(
            SensitivityToleranceCase("verification-a", 5.0, 5.0),
            SensitivityToleranceCase("verification-b", 10.0, 10.0),
            SensitivityToleranceCase("verification-c", 20.0, 20.0),
        ),
    )


def test_missing_user_values_produces_no_verdict() -> None:
    result = classify_comparison(
        [_comparison(48, 0.1, 0), _comparison(48, 0.8, 0)],
        _fit(0),
        _fit(48),
        ToleranceConfig.user_input_required(["tolerances.yaml"]),
    )
    assert result.verdict is Verdict.NO_VERDICT_USER_INPUT_REQUIRED


def test_boundaries_and_precedence() -> None:
    tolerance = _tolerances()
    baseline = _fit(0)
    assert classify_comparison(
        [_comparison(48, 0.1, 10), _comparison(48, 0.8, -10)], baseline, _fit(48), tolerance
    ).verdict is Verdict.PASS
    assert classify_comparison(
        [_comparison(48, 0.1, 20), _comparison(48, 0.8, 0)], baseline, _fit(48), tolerance
    ).verdict is Verdict.WARNING
    assert classify_comparison(
        [_comparison(48, 0.1, 20.01), _comparison(48, 0.8, 0)], baseline, _fit(48), tolerance
    ).verdict is Verdict.INVESTIGATE
    assert classify_comparison(
        [_comparison(48, 0.1, 10.01), _comparison(48, 0.8, 10.01)], baseline, _fit(48), tolerance
    ).verdict is Verdict.INVESTIGATE


def test_quality_warning_contributes_warning() -> None:
    result = classify_comparison(
        [_comparison(48, 0.1, 0), _comparison(48, 0.8, 0)],
        _fit(0),
        _fit(48, warning=True),
        _tolerances(),
    )
    assert result.verdict is Verdict.WARNING


def test_invalid_fit_forces_investigate() -> None:
    result = classify_comparison(
        [_comparison(48, 0.1, 0), _comparison(48, 0.8, 0)],
        _fit(0),
        _fit(48, invalid=True),
        _tolerances(),
    )
    assert result.verdict is Verdict.INVESTIGATE


def test_ci_spanning_zero_forces_investigate() -> None:
    later = replace(_fit(48), R_CI95_ohm_cm2=(-0.01, 0.02))
    result = classify_comparison(
        [_comparison(48, 0.1, 0), _comparison(48, 0.8, 0)],
        _fit(0),
        later,
        _tolerances(),
    )
    assert result.verdict is Verdict.INVESTIGATE
