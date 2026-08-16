"""Approved fixed-parameter and declared-tolerance sensitivity exhibits."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from pemfc_workbench.analysis.diagnostics import DiagnosticComparison
from pemfc_workbench.analysis.fitting import FitResult, fit_curve
from pemfc_workbench.analysis.verdict import classify_comparison
from pemfc_workbench.config import ToleranceConfig
from pemfc_workbench.data import PolarizationCurve
from pemfc_workbench.model import DEFAULT_MODEL_CONFIG


@dataclass(frozen=True)
class ModelSensitivityResult:
    characterization_h: int
    varied_parameter: str
    varied_value: float
    E_star_V: float
    R_ohm_cm2: float
    rmse_mV_per_cell: float
    fit_invalid: bool
    classification: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def calculate_model_sensitivity(
    curves: list[PolarizationCurve],
    comparisons_by_hour: dict[int, list[DiagnosticComparison]],
    tolerances: ToleranceConfig,
) -> list[ModelSensitivityResult]:
    results: list[ModelSensitivityResult] = []
    for name, values in {
        "A_V": (0.017, 0.026, 0.035),
        "j_L_A_per_cm2": (1.3, 1.4, 1.8),
    }.items():
        for value in values:
            config = replace(DEFAULT_MODEL_CONFIG, **{name: value})
            initial = (1.0, 0.06)
            fits: list[FitResult] = []
            threshold = tolerances.fit_quality_max_rmse_mV if tolerances.ready else None
            for curve in curves:
                fit = fit_curve(
                    curve,
                    config=config,
                    initial=initial,
                    fit_quality_max_rmse_mV=threshold,
                )
                fits.append(fit)
                if not fit.fit_invalid:
                    initial = (fit.E_star_V, fit.R_ohm_cm2)
            baseline_fit = fits[0]
            for curve, fit in zip(curves, fits, strict=True):
                classification = (
                    "baseline_reference"
                    if curve.characterization_h == 0
                    else classify_comparison(
                        comparisons_by_hour[curve.characterization_h],
                        baseline_fit,
                        fit,
                        tolerances,
                    ).verdict.value
                )
                results.append(
                    ModelSensitivityResult(
                        characterization_h=curve.characterization_h,
                        varied_parameter=name,
                        varied_value=value,
                        E_star_V=fit.E_star_V,
                        R_ohm_cm2=fit.R_ohm_cm2,
                        rmse_mV_per_cell=fit.rmse_mV_per_cell,
                        fit_invalid=fit.fit_invalid,
                        classification=classification,
                    )
                )
    return results


def calculate_tolerance_sensitivity(
    comparisons_by_hour: dict[int, list[DiagnosticComparison]],
    fits_by_hour: dict[int, FitResult],
    tolerances: ToleranceConfig,
) -> list[dict[str, object]]:
    if not tolerances.ready:
        return []
    baseline = fits_by_hour[0]
    rows: list[dict[str, object]] = []
    for case in tolerances.sensitivity_cases:
        case_config = replace(
            tolerances,
            tau_0_1_mV=case.tau_0_1_mV,
            tau_0_8_mV=case.tau_0_8_mV,
        )
        for hour, comparisons in comparisons_by_hour.items():
            verdict = classify_comparison(comparisons, baseline, fits_by_hour[hour], case_config)
            rows.append(
                {
                    "case": case.name,
                    "characterization_h": hour,
                    "tau_0_1_mV": case.tau_0_1_mV,
                    "tau_0_8_mV": case.tau_0_8_mV,
                    "verdict": verdict.verdict.value,
                    "reasons": verdict.reasons,
                }
            )
    return rows
