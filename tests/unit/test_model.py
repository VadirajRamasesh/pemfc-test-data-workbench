import inspect

import numpy as np
import pytest

from pemfc_workbench.model import DEFAULT_MODEL_CONFIG, cell_voltage, polarization, stack_voltage


def test_binding_numerical_regression() -> None:
    value = cell_voltage(0.8, E_star_V=1.05, R_ohm_cm2=0.06)
    assert value == pytest.approx(0.9993287537302974, abs=1e-12)


@pytest.mark.parametrize("j", [0.0, -0.1, [0.1, 0.0]])
def test_non_positive_current_is_rejected(j) -> None:
    with pytest.raises(ValueError, match="j > 0"):
        cell_voltage(j, 1.05, 0.06)


@pytest.mark.parametrize("j", [1.4, 1.5, [0.1, 1.4]])
def test_current_at_or_above_j_l_is_rejected(j) -> None:
    with pytest.raises(ValueError, match="j < j_L"):
        cell_voltage(j, 1.05, 0.06)


def test_voltage_is_finite_and_decreasing_in_approved_fit_domain() -> None:
    j = np.linspace(0.0200001, 1.0, 1000)
    voltage = np.asarray(cell_voltage(j, 1.05, 0.06))
    assert np.all(np.isfinite(voltage))
    assert np.all(np.diff(voltage) < 0)


def test_stack_voltage_is_exactly_five_times_cell_voltage() -> None:
    j = np.array([0.1, 0.8, 1.0])
    cell = np.asarray(cell_voltage(j, 1.05, 0.06))
    stack = np.asarray(stack_voltage(j, 1.05, 0.06))
    np.testing.assert_allclose(stack, 5.0 * cell, rtol=0, atol=0)
    assert DEFAULT_MODEL_CONFIG.N_cells == 5


def test_production_source_contains_plus_b_term() -> None:
    source = inspect.getsource(polarization.cell_voltage)
    assert "+ B_V * np.log" in source
