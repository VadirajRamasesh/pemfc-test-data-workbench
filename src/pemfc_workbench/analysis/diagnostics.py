"""Measured-data interpolation at the two approved reporting locations."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from pemfc_workbench.data import PolarizationCurve
from pemfc_workbench.errors import EvidenceGapError

DIAGNOSTIC_CURRENT_DENSITIES = (0.1, 0.8)


@dataclass(frozen=True)
class InterpolatedMeasurement:
    target_j_A_per_cm2: float
    voltage_V_per_cell: float
    lower_j_A_per_cm2: float
    upper_j_A_per_cm2: float
    lower_raw_rows: tuple[int, ...]
    upper_raw_rows: tuple[int, ...]
    exact_measurement: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class DiagnosticComparison:
    characterization_h: int
    target_j_A_per_cm2: float
    baseline_voltage_V_per_cell: float
    later_voltage_V_per_cell: float
    delta_V_per_cell: float
    baseline_measurement: InterpolatedMeasurement
    later_measurement: InterpolatedMeasurement

    @property
    def delta_mV_per_cell(self) -> float:
        return self.delta_V_per_cell * 1000.0

    def to_dict(self) -> dict[str, object]:
        return {
            "characterization_h": self.characterization_h,
            "target_j_A_per_cm2": self.target_j_A_per_cm2,
            "baseline_voltage_V_per_cell": self.baseline_voltage_V_per_cell,
            "later_voltage_V_per_cell": self.later_voltage_V_per_cell,
            "delta_V_per_cell": self.delta_V_per_cell,
            "delta_mV_per_cell": self.delta_mV_per_cell,
            "baseline_measurement": self.baseline_measurement.to_dict(),
            "later_measurement": self.later_measurement.to_dict(),
        }


def _unique_measured_series(
    curve: PolarizationCurve,
) -> tuple[np.ndarray, np.ndarray, list[tuple[int, ...]]]:
    order = np.argsort(curve.current_density_A_per_cm2, kind="stable")
    j = curve.current_density_A_per_cm2[order]
    voltage = curve.measured_cell_voltage_V[order]
    row_numbers = curve.raw_row_numbers[order]
    unique_j, start_indices, counts = np.unique(j, return_index=True, return_counts=True)
    mean_voltage = np.add.reduceat(voltage, start_indices) / counts
    grouped_rows = [
        tuple(int(value) for value in row_numbers[start : start + count])
        for start, count in zip(start_indices, counts, strict=True)
    ]
    return unique_j, mean_voltage, grouped_rows


def interpolate_measured(
    curve: PolarizationCurve, target_j_A_per_cm2: float
) -> InterpolatedMeasurement:
    """Linearly interpolate measured Ustack/5 without model extrapolation."""
    if target_j_A_per_cm2 not in DIAGNOSTIC_CURRENT_DENSITIES:
        raise ValueError("Only the approved 0.1 and 0.8 A/cm² locations are supported.")
    j, voltage, rows = _unique_measured_series(curve)
    if target_j_A_per_cm2 < j[0] or target_j_A_per_cm2 > j[-1]:
        raise EvidenceGapError(
            "EVIDENCE GAP: diagnostic current density is not bracketed by measured data."
        )
    index = int(np.searchsorted(j, target_j_A_per_cm2, side="left"))
    if index < j.size and j[index] == target_j_A_per_cm2:
        return InterpolatedMeasurement(
            target_j_A_per_cm2=target_j_A_per_cm2,
            voltage_V_per_cell=float(voltage[index]),
            lower_j_A_per_cm2=float(j[index]),
            upper_j_A_per_cm2=float(j[index]),
            lower_raw_rows=rows[index],
            upper_raw_rows=rows[index],
            exact_measurement=True,
        )
    if index == 0 or index == j.size:
        raise EvidenceGapError(
            "EVIDENCE GAP: diagnostic point cannot be interpolated without extrapolation."
        )
    lower = index - 1
    upper = index
    fraction = (target_j_A_per_cm2 - j[lower]) / (j[upper] - j[lower])
    interpolated = voltage[lower] + fraction * (voltage[upper] - voltage[lower])
    return InterpolatedMeasurement(
        target_j_A_per_cm2=target_j_A_per_cm2,
        voltage_V_per_cell=float(interpolated),
        lower_j_A_per_cm2=float(j[lower]),
        upper_j_A_per_cm2=float(j[upper]),
        lower_raw_rows=rows[lower],
        upper_raw_rows=rows[upper],
        exact_measurement=False,
    )


def compare_with_baseline(
    baseline: PolarizationCurve, later: PolarizationCurve
) -> list[DiagnosticComparison]:
    if baseline.characterization_h != 0:
        raise ValueError("The baseline reference must be the t=0 curve.")
    if later.characterization_h == 0:
        raise ValueError("A later comparison curve must have characterization_h > 0.")
    comparisons: list[DiagnosticComparison] = []
    for target in DIAGNOSTIC_CURRENT_DENSITIES:
        baseline_value = interpolate_measured(baseline, target)
        later_value = interpolate_measured(later, target)
        comparisons.append(
            DiagnosticComparison(
                characterization_h=later.characterization_h,
                target_j_A_per_cm2=target,
                baseline_voltage_V_per_cell=baseline_value.voltage_V_per_cell,
                later_voltage_V_per_cell=later_value.voltage_V_per_cell,
                delta_V_per_cell=(
                    later_value.voltage_V_per_cell - baseline_value.voltage_V_per_cell
                ),
                baseline_measurement=baseline_value,
                later_measurement=later_value,
            )
        )
    return comparisons

