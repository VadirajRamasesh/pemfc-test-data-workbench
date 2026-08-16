"""Single approved semi-empirical PEMFC polarization model.

Production equation, with j numerically expressed in A/cm²:
    V_cell = E_star - A*ln(j) - R*j + B*ln(1 - j/j_L)

The plus sign before B is binding. The model is undefined at j <= 0 and j >= j_L.
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray


@dataclass(frozen=True)
class ModelConfig:
    """Approved fixed model values and numerical fit bounds."""

    A_V: float = 0.026
    B_V: float = 0.01
    j_L_A_per_cm2: float = 1.4
    N_cells: int = 5
    E_star_bounds_V: tuple[float, float] = (0.7, 1.2)
    R_bounds_ohm_cm2: tuple[float, float] = (0.01, 0.5)
    fit_j_lower_exclusive_A_per_cm2: float = 0.02
    fit_j_upper_inclusive_A_per_cm2: float = 1.0


DEFAULT_MODEL_CONFIG = ModelConfig()


def _validated_current(j: ArrayLike, j_L: float) -> tuple[NDArray[np.float64], bool]:
    values = np.asarray(j, dtype=float)
    scalar = values.ndim == 0
    if not np.all(np.isfinite(values)):
        raise ValueError("Current density j must contain only finite values.")
    if np.any(values <= 0):
        raise ValueError("Model domain requires j > 0 A/cm².")
    if np.any(values >= j_L):
        raise ValueError("Model domain requires j < j_L.")
    return values, scalar


def cell_voltage(
    j_A_per_cm2: ArrayLike,
    E_star_V: float,
    R_ohm_cm2: float,
    *,
    A_V: float = DEFAULT_MODEL_CONFIG.A_V,
    B_V: float = DEFAULT_MODEL_CONFIG.B_V,
    j_L_A_per_cm2: float = DEFAULT_MODEL_CONFIG.j_L_A_per_cm2,
) -> float | NDArray[np.float64]:
    """Calculate per-cell voltage in the strict mathematical domain."""
    for name, value in {
        "E_star_V": E_star_V,
        "R_ohm_cm2": R_ohm_cm2,
        "A_V": A_V,
        "B_V": B_V,
        "j_L_A_per_cm2": j_L_A_per_cm2,
    }.items():
        if not np.isfinite(value):
            raise ValueError(f"{name} must be finite.")
    if A_V <= 0 or B_V <= 0 or R_ohm_cm2 <= 0 or j_L_A_per_cm2 <= 0:
        raise ValueError("A, B, R, and j_L must be positive for the approved model.")

    j, scalar = _validated_current(j_A_per_cm2, j_L_A_per_cm2)
    voltage = (
        E_star_V
        - A_V * np.log(j)
        - R_ohm_cm2 * j
        + B_V * np.log(1.0 - j / j_L_A_per_cm2)
    )
    if scalar:
        return float(voltage)
    return voltage


def stack_voltage(
    j_A_per_cm2: ArrayLike,
    E_star_V: float,
    R_ohm_cm2: float,
    *,
    config: ModelConfig = DEFAULT_MODEL_CONFIG,
) -> float | NDArray[np.float64]:
    """Calculate stack voltage as exactly N times the approved cell model."""
    voltage = cell_voltage(
        j_A_per_cm2,
        E_star_V,
        R_ohm_cm2,
        A_V=config.A_V,
        B_V=config.B_V,
        j_L_A_per_cm2=config.j_L_A_per_cm2,
    )
    return config.N_cells * voltage
