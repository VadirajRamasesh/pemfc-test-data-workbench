import numpy as np
import pytest

from pemfc_workbench.analysis.diagnostics import compare_with_baseline, interpolate_measured
from pemfc_workbench.errors import EvidenceGapError


def test_exact_measured_target(curve_factory) -> None:
    curve = curve_factory(points=41)
    index = 10
    target = 0.8
    curve.current_density_A_per_cm2[index] = target
    result = interpolate_measured(curve, target)
    assert result.exact_measurement
    assert result.voltage_V_per_cell == pytest.approx(curve.measured_cell_voltage_V[index])


def test_linear_measured_interpolation(curve_factory) -> None:
    curve = curve_factory(points=40)
    result = interpolate_measured(curve, 0.1)
    j = curve.current_density_A_per_cm2
    v = curve.measured_cell_voltage_V
    order = np.argsort(j)
    expected = np.interp(0.1, j[order], v[order])
    assert result.voltage_V_per_cell == pytest.approx(expected)


def test_comparison_delta_uses_later_minus_baseline(curve_factory) -> None:
    baseline = curve_factory(hour=0, E_star=1.05)
    later = curve_factory(hour=48, E_star=1.04)
    comparisons = compare_with_baseline(baseline, later)
    assert len(comparisons) == 2
    for comparison in comparisons:
        assert comparison.delta_mV_per_cell == pytest.approx(-10.0, abs=0.05)


def test_no_extrapolation(curve_factory) -> None:
    curve = curve_factory()
    curve.current_density_A_per_cm2[:] = np.linspace(1.0, 0.2, curve.row_count)
    with pytest.raises(EvidenceGapError, match="not bracketed"):
        interpolate_measured(curve, 0.1)
