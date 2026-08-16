"""MVP analysis: measured diagnostics, fit, uncertainty, and verdict."""

from .diagnostics import DiagnosticComparison, compare_with_baseline, interpolate_measured
from .fitting import FitResult, fit_curve
from .verdict import Verdict, VerdictResult, classify_comparison

__all__ = [
    "DiagnosticComparison",
    "FitResult",
    "Verdict",
    "VerdictResult",
    "classify_comparison",
    "compare_with_baseline",
    "fit_curve",
    "interpolate_measured",
]

