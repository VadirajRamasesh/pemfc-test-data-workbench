from dataclasses import replace

import numpy as np
import pytest

from pemfc_workbench.analysis.fitting import fit_curve
from pemfc_workbench.model import DEFAULT_MODEL_CONFIG


def test_fit_recovers_only_e_star_and_r_with_ci_and_correlation(curve_factory) -> None:
    curve = curve_factory(E_star=1.05, R=0.06)
    result = fit_curve(curve)
    assert not result.fit_invalid
    assert result.E_star_V == pytest.approx(1.05, abs=1e-4)
    assert result.R_ohm_cm2 == pytest.approx(0.06, abs=2e-4)
    assert result.E_star_CI95_V is not None
    assert result.R_CI95_ohm_cm2 is not None
    assert result.correlation is not None
    assert result.correlation[0][0] == pytest.approx(1.0)
    assert result.correlation[1][1] == pytest.approx(1.0)
    assert result.confidence_interval_label == "conditional linearized fit confidence intervals"


def test_rmse_is_root_mean_square_of_returned_residuals(curve_factory) -> None:
    result = fit_curve(curve_factory())
    expected = float(np.sqrt(np.mean(result.residuals_V_per_cell**2)))
    assert result.rmse_V_per_cell == pytest.approx(expected)


def test_quality_warning_is_strictly_above_declared_threshold(curve_factory) -> None:
    curve = curve_factory(noise_scale_V=0.002)
    base = fit_curve(curve)
    at_threshold = fit_curve(curve, fit_quality_max_rmse_mV=base.rmse_mV_per_cell)
    below_threshold = fit_curve(curve, fit_quality_max_rmse_mV=base.rmse_mV_per_cell / 2)
    assert not at_threshold.fit_quality_warning
    assert below_threshold.fit_quality_warning


def test_bound_hit_is_fit_invalid(curve_factory) -> None:
    curve = curve_factory(R=0.8)
    result = fit_curve(curve)
    assert result.fit_invalid
    assert "parameter_at_fitting_bound" in result.invalid_reasons


def test_rank_deficiency_is_fit_invalid(curve_factory) -> None:
    curve = curve_factory()
    curve.current_density_A_per_cm2[:] = 0.5
    result = fit_curve(curve)
    assert result.fit_invalid
    assert "jacobian_rank_deficient" in result.invalid_reasons


def test_fit_domain_excludes_002_and_above_one(curve_factory) -> None:
    curve = curve_factory(points=20)
    curve.current_density_A_per_cm2[0] = 1.003
    curve.current_density_A_per_cm2[-1] = 0.02
    result = fit_curve(curve)
    assert np.all(result.fit_j_A_per_cm2 > 0.02)
    assert np.all(result.fit_j_A_per_cm2 <= 1.0)


def test_model_config_cannot_turn_b_into_fitted_parameter(curve_factory) -> None:
    config = replace(DEFAULT_MODEL_CONFIG, B_V=0.02)
    result = fit_curve(curve_factory(), config=config)
    assert result.E_star_V > 0
    assert result.R_ohm_cm2 > 0
    assert not hasattr(result, "B_V")
