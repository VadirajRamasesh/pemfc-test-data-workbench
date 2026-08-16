"""Bounded least-squares fit and conditional linearized fit uncertainty."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import t as student_t

from pemfc_workbench.data import PolarizationCurve
from pemfc_workbench.model import DEFAULT_MODEL_CONFIG, ModelConfig, cell_voltage


@dataclass(frozen=True)
class FitResult:
    characterization_h: int
    E_star_V: float
    R_ohm_cm2: float
    E_star_CI95_V: tuple[float, float] | None
    R_CI95_ohm_cm2: tuple[float, float] | None
    covariance: tuple[tuple[float, float], tuple[float, float]] | None
    correlation: tuple[tuple[float, float], tuple[float, float]] | None
    rmse_V_per_cell: float
    max_abs_residual_V_per_cell: float
    residuals_V_per_cell: np.ndarray
    fitted_voltage_V_per_cell: np.ndarray
    fit_j_A_per_cm2: np.ndarray
    optimizer_success: bool
    optimizer_message: str
    active_bounds: tuple[int, int]
    jacobian_rank: int
    scaled_jacobian_condition_number: float
    fit_quality_warning: bool
    fit_invalid: bool
    invalid_reasons: tuple[str, ...]
    confidence_interval_label: str = "conditional linearized fit confidence intervals"

    @property
    def rmse_mV_per_cell(self) -> float:
        return self.rmse_V_per_cell * 1000.0

    def ci_spans_zero(self) -> bool:
        intervals = (self.E_star_CI95_V, self.R_CI95_ohm_cm2)
        return any(
            interval is not None and interval[0] <= 0 <= interval[1]
            for interval in intervals
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "characterization_h": self.characterization_h,
            "E_star_V": self.E_star_V,
            "R_ohm_cm2": self.R_ohm_cm2,
            "E_star_conditional_linearized_fit_CI95_V": self.E_star_CI95_V,
            "R_conditional_linearized_fit_CI95_ohm_cm2": self.R_CI95_ohm_cm2,
            "covariance": self.covariance,
            "correlation": self.correlation,
            "rmse_V_per_cell": self.rmse_V_per_cell,
            "rmse_mV_per_cell": self.rmse_mV_per_cell,
            "max_abs_residual_V_per_cell": self.max_abs_residual_V_per_cell,
            "optimizer_success": self.optimizer_success,
            "optimizer_message": self.optimizer_message,
            "active_bounds": self.active_bounds,
            "jacobian_rank": self.jacobian_rank,
            "scaled_jacobian_condition_number": self.scaled_jacobian_condition_number,
            "fit_quality_warning": self.fit_quality_warning,
            "fit_invalid": self.fit_invalid,
            "invalid_reasons": self.invalid_reasons,
            "confidence_interval_label": self.confidence_interval_label,
        }


def _tuple_matrix(matrix: np.ndarray) -> tuple[tuple[float, float], tuple[float, float]]:
    return (
        (float(matrix[0, 0]), float(matrix[0, 1])),
        (float(matrix[1, 0]), float(matrix[1, 1])),
    )


def fit_curve(
    curve: PolarizationCurve,
    *,
    config: ModelConfig = DEFAULT_MODEL_CONFIG,
    initial: tuple[float, float] = (1.0, 0.06),
    fit_quality_max_rmse_mV: float | None = None,
) -> FitResult:
    """Fit only E_star and R; fixed A, B, and j_L are never optimized."""
    j, measured = curve.fit_view()
    if j.size <= 2:
        raise ValueError("At least three approved-domain measurements are required.")

    def residual(parameters: np.ndarray) -> np.ndarray:
        predicted = cell_voltage(
            j,
            float(parameters[0]),
            float(parameters[1]),
            A_V=config.A_V,
            B_V=config.B_V,
            j_L_A_per_cm2=config.j_L_A_per_cm2,
        )
        return measured - predicted

    result = least_squares(
        residual,
        x0=np.asarray(initial, dtype=float),
        bounds=(
            np.asarray([config.E_star_bounds_V[0], config.R_bounds_ohm_cm2[0]]),
            np.asarray([config.E_star_bounds_V[1], config.R_bounds_ohm_cm2[1]]),
        ),
        method="trf",
        loss="linear",
        x_scale="jac",
        ftol=1e-12,
        xtol=1e-12,
        gtol=1e-12,
    )
    parameters = result.x
    residuals = residual(parameters)
    fitted = measured - residuals
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    max_abs = float(np.max(np.abs(residuals)))
    invalid_reasons: list[str] = []
    if not result.success:
        invalid_reasons.append("optimizer_failure")
    if not np.all(np.isfinite(parameters)) or not np.all(np.isfinite(residuals)):
        invalid_reasons.append("non_finite_fit")
    active_bounds = tuple(int(value) for value in result.active_mask)
    if any(value != 0 for value in active_bounds):
        invalid_reasons.append("parameter_at_fitting_bound")

    jacobian = np.asarray(result.jac, dtype=float)
    column_norms = np.linalg.norm(jacobian, axis=0)
    if np.any(column_norms == 0) or not np.all(np.isfinite(column_norms)):
        scaled = jacobian
        condition = float("inf")
    else:
        scaled = jacobian / column_norms
        condition = float(np.linalg.cond(scaled))
    rank = int(np.linalg.matrix_rank(scaled))
    condition_limit = float(np.finfo(float).eps ** -0.5)
    if rank < 2:
        invalid_reasons.append("jacobian_rank_deficient")
    if not np.isfinite(condition) or condition >= condition_limit:
        invalid_reasons.append("severe_numerical_degeneracy")

    covariance_matrix: np.ndarray | None = None
    correlation_matrix: np.ndarray | None = None
    ci_e: tuple[float, float] | None = None
    ci_r: tuple[float, float] | None = None
    degrees_of_freedom = j.size - 2
    try:
        if degrees_of_freedom <= 0 or rank < 2:
            raise np.linalg.LinAlgError("insufficient covariance degrees of freedom")
        residual_variance = float(np.dot(residuals, residuals) / degrees_of_freedom)
        normal_matrix = jacobian.T @ jacobian
        covariance_matrix = residual_variance * np.linalg.inv(normal_matrix)
        diagonal = np.diag(covariance_matrix)
        if not np.all(np.isfinite(covariance_matrix)) or np.any(diagonal < 0):
            raise np.linalg.LinAlgError("non-finite or negative covariance")
        standard_errors = np.sqrt(diagonal)
        if np.any(standard_errors == 0) or not np.all(np.isfinite(standard_errors)):
            raise np.linalg.LinAlgError("invalid standard errors")
        correlation_matrix = covariance_matrix / np.outer(standard_errors, standard_errors)
        if not np.all(np.isfinite(correlation_matrix)):
            raise np.linalg.LinAlgError("invalid parameter correlation")
        critical = float(student_t.ppf(0.975, degrees_of_freedom))
        ci_e = (
            float(parameters[0] - critical * standard_errors[0]),
            float(parameters[0] + critical * standard_errors[0]),
        )
        ci_r = (
            float(parameters[1] - critical * standard_errors[1]),
            float(parameters[1] + critical * standard_errors[1]),
        )
    except (np.linalg.LinAlgError, ValueError, FloatingPointError):
        invalid_reasons.append("covariance_cannot_be_estimated")
        covariance_matrix = None
        correlation_matrix = None
        ci_e = None
        ci_r = None

    quality_warning = bool(
        result.success
        and np.isfinite(rmse)
        and fit_quality_max_rmse_mV is not None
        and rmse * 1000.0 > fit_quality_max_rmse_mV
    )
    return FitResult(
        characterization_h=curve.characterization_h,
        E_star_V=float(parameters[0]),
        R_ohm_cm2=float(parameters[1]),
        E_star_CI95_V=ci_e,
        R_CI95_ohm_cm2=ci_r,
        covariance=_tuple_matrix(covariance_matrix) if covariance_matrix is not None else None,
        correlation=(
            _tuple_matrix(correlation_matrix) if correlation_matrix is not None else None
        ),
        rmse_V_per_cell=rmse,
        max_abs_residual_V_per_cell=max_abs,
        residuals_V_per_cell=residuals,
        fitted_voltage_V_per_cell=fitted,
        fit_j_A_per_cm2=j,
        optimizer_success=bool(result.success),
        optimizer_message=str(result.message),
        active_bounds=active_bounds,
        jacobian_rank=rank,
        scaled_jacobian_condition_number=condition,
        fit_quality_warning=quality_warning,
        fit_invalid=bool(invalid_reasons),
        invalid_reasons=tuple(dict.fromkeys(invalid_reasons)),
    )
