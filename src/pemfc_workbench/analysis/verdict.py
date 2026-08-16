"""Demonstration-only workflow classification with an explicit no-input state."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pemfc_workbench.analysis.diagnostics import DiagnosticComparison
from pemfc_workbench.analysis.fitting import FitResult
from pemfc_workbench.config import ToleranceConfig


class Verdict(StrEnum):
    NO_VERDICT_USER_INPUT_REQUIRED = "NO VERDICT — USER INPUT REQUIRED"
    PASS = "PASS"
    WARNING = "WARNING"
    INVESTIGATE = "INVESTIGATE"


@dataclass(frozen=True)
class VerdictResult:
    characterization_h: int
    verdict: Verdict
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "characterization_h": self.characterization_h,
            "verdict": self.verdict.value,
            "reasons": self.reasons,
        }


def _absolute_drift_percent(later: float, baseline: float) -> float:
    if baseline == 0:
        return float("inf")
    return abs((later - baseline) / baseline) * 100.0


def classify_comparison(
    comparisons: list[DiagnosticComparison],
    baseline_fit: FitResult,
    later_fit: FitResult,
    tolerances: ToleranceConfig,
) -> VerdictResult:
    if len(comparisons) != 2 or {item.target_j_A_per_cm2 for item in comparisons} != {
        0.1,
        0.8,
    }:
        raise ValueError("Verdict requires exactly the 0.1 and 0.8 A/cm² comparisons.")
    hour = later_fit.characterization_h
    if not tolerances.ready:
        return VerdictResult(
            characterization_h=hour,
            verdict=Verdict.NO_VERDICT_USER_INPUT_REQUIRED,
            reasons=("Benutzerdefinierte Demonstrationstoleranzen fehlen.",),
        )

    assert tolerances.tau_0_1_mV is not None
    assert tolerances.tau_0_8_mV is not None
    assert tolerances.E_star_drift_abs_percent is not None
    assert tolerances.R_drift_abs_percent is not None
    by_target = {item.target_j_A_per_cm2: item for item in comparisons}
    deviations = {
        0.1: abs(by_target[0.1].delta_mV_per_cell),
        0.8: abs(by_target[0.8].delta_mV_per_cell),
    }
    limits = {0.1: tolerances.tau_0_1_mV, 0.8: tolerances.tau_0_8_mV}

    investigate: list[str] = []
    if baseline_fit.fit_invalid or later_fit.fit_invalid:
        investigate.append("Mindestens ein Fit ist ungültig.")
    if baseline_fit.ci_spans_zero() or later_fit.ci_spans_zero():
        investigate.append("Ein Fit-Konfidenzintervall umfasst einen Vorzeichenwechsel.")
    if any(deviations[target] > 2.0 * limits[target] for target in deviations):
        investigate.append("Abweichung größer als die doppelte deklarierte Toleranz.")
    exceeded = [target for target in deviations if deviations[target] > limits[target]]
    if len(exceeded) == 2:
        investigate.append("Deklarierte Toleranz an beiden Diagnosepunkten überschritten.")
    if investigate:
        return VerdictResult(hour, Verdict.INVESTIGATE, tuple(investigate))

    warning: list[str] = []
    if len(exceeded) == 1:
        warning.append("Deklarierte Toleranz an genau einem Diagnosepunkt überschritten.")
    if baseline_fit.fit_quality_warning or later_fit.fit_quality_warning:
        warning.append("Deklarierter RMSE-Grenzwert überschritten.")
    if (
        _absolute_drift_percent(later_fit.E_star_V, baseline_fit.E_star_V)
        > tolerances.E_star_drift_abs_percent
    ):
        warning.append("Deklariertes E_star-Driftbudget überschritten.")
    if (
        _absolute_drift_percent(later_fit.R_ohm_cm2, baseline_fit.R_ohm_cm2)
        > tolerances.R_drift_abs_percent
    ):
        warning.append("Deklariertes R-Driftbudget überschritten.")
    if warning:
        return VerdictResult(hour, Verdict.WARNING, tuple(warning))
    return VerdictResult(
        hour,
        Verdict.PASS,
        ("Alle deklarierte Demonstrationskriterien eingehalten.",),
    )
