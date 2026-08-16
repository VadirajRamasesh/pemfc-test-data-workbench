"""Deterministic figures derived only from measured and computed MVP results."""

from __future__ import annotations

import base64
from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from pemfc_workbench.analysis.diagnostics import DiagnosticComparison
from pemfc_workbench.analysis.fitting import FitResult
from pemfc_workbench.data import PolarizationCurve


def _encode_current_figure() -> str:
    buffer = BytesIO()
    plt.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
    plt.close()
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def curve_figure(curves: list[PolarizationCurve]) -> str:
    plt.figure(figsize=(8.2, 4.8))
    for curve in curves:
        order = np.argsort(curve.current_density_A_per_cm2)
        plt.plot(
            curve.current_density_A_per_cm2[order],
            curve.measured_cell_voltage_V[order],
            linewidth=1.1,
            label=f"T{curve.characterization_h:03d}",
        )
    plt.xlabel("Stromdichte j [A/cm²]")
    plt.ylabel("Gemessene Zellspannung Ustack/5 [V]")
    plt.xlim(0.0, 1.02)
    plt.grid(alpha=0.25)
    plt.legend(ncol=4, fontsize=8)
    plt.title("Öffentliche Messdaten: Polarisationskurven FC1")
    return _encode_current_figure()


def residual_figure(fits: list[FitResult]) -> str:
    figure, axes = plt.subplots(4, 2, figsize=(8.2, 9.0), sharex=True)
    for axis, fit in zip(axes.flat, fits, strict=True):
        axis.plot(fit.fit_j_A_per_cm2, fit.residuals_V_per_cell * 1000.0, linewidth=0.7)
        axis.axhline(0.0, color="black", linewidth=0.6)
        axis.set_title(f"T{fit.characterization_h:03d}; RMSE={fit.rmse_mV_per_cell:.2f} mV")
        axis.grid(alpha=0.2)
    figure.supxlabel("Stromdichte j [A/cm²]")
    figure.supylabel("Residuum Messung − Modell [mV/Zelle]")
    figure.suptitle("Residuen im freigegebenen Fitbereich", y=1.0)
    figure.tight_layout()
    return _encode_current_figure()


def diagnostic_figure(comparisons: list[DiagnosticComparison]) -> str:
    hours = sorted({item.characterization_h for item in comparisons})
    plt.figure(figsize=(8.2, 4.2))
    for target, marker in ((0.1, "o"), (0.8, "s")):
        rows = [item for item in comparisons if item.target_j_A_per_cm2 == target]
        by_hour = {item.characterization_h: item.delta_mV_per_cell for item in rows}
        plt.plot(
            hours,
            [by_hour[hour] for hour in hours],
            marker=marker,
            label=f"j={target:.1f} A/cm²",
        )
    plt.axhline(0.0, color="black", linewidth=0.7)
    plt.xlabel("Charakterisierungszeit [h]")
    plt.ylabel("ΔV gegenüber T000 [mV/Zelle]")
    plt.title("Aus Messdaten interpolierte Diagnosepunkt-Abweichungen")
    plt.grid(alpha=0.25)
    plt.legend()
    return _encode_current_figure()

