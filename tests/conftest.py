from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from pemfc_workbench.data import PolarizationCurve
from pemfc_workbench.model import cell_voltage


@pytest.fixture
def curve_factory():
    def make_curve(
        *,
        hour: int = 0,
        E_star: float = 1.05,
        R: float = 0.06,
        noise_scale_V: float = 0.0005,
        points: int = 300,
    ) -> PolarizationCurve:
        j = np.linspace(1.0, 0.025, points)
        voltage = np.asarray(cell_voltage(j, E_star, R))
        voltage = voltage + noise_scale_V * np.sin(np.arange(points) * 0.37)
        stack = 5.0 * voltage
        cells = np.column_stack([voltage] * 5)
        return PolarizationCurve(
            source_path=Path(f"FC1_Pola_T{hour:03d}.xlsx"),
            characterization_h=hour,
            headers=(
                "U1 (V)",
                "U2 (V)",
                "U3 (V)",
                "U4 (V)",
                "U5 (V)",
                "Ustack (V)",
                "I (A)",
                "J (A/cm²)",
            ),
            raw_row_numbers=np.arange(2, points + 2, dtype=np.int64),
            cell_voltages_V=cells,
            stack_voltage_V=stack,
            current_A=100.0 * j,
            current_density_A_per_cm2=j,
            raw_direction="descending",
            stack_sum_abs_error_max_V=0.0,
            stack_sum_abs_error_mean_V=0.0,
        )

    return make_curve

