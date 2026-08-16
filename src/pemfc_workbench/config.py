"""Strict model and user-tolerance configuration loading."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from pemfc_workbench.errors import ConfigurationError
from pemfc_workbench.model import DEFAULT_MODEL_CONFIG, ModelConfig


@dataclass(frozen=True)
class SensitivityToleranceCase:
    name: str
    tau_0_1_mV: float
    tau_0_8_mV: float


@dataclass(frozen=True)
class ToleranceConfig:
    ready: bool
    missing_fields: tuple[str, ...]
    declared_by: str | None = None
    declared_at: str | None = None
    purpose: str | None = None
    source_note: str | None = None
    tau_0_1_mV: float | None = None
    tau_0_8_mV: float | None = None
    fit_quality_max_rmse_mV: float | None = None
    E_star_drift_abs_percent: float | None = None
    R_drift_abs_percent: float | None = None
    sensitivity_cases: tuple[SensitivityToleranceCase, ...] = ()

    @classmethod
    def user_input_required(cls, missing_fields: list[str]) -> ToleranceConfig:
        return cls(ready=False, missing_fields=tuple(missing_fields))


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"Cannot read YAML configuration {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ConfigurationError(f"YAML root must be a mapping: {path}")
    return value


def load_model_config(path: Path) -> ModelConfig:
    """Load and enforce the binding production configuration."""
    raw = _load_yaml_mapping(path)
    expected_root = {
        "schema_version",
        "model_name",
        "equation",
        "fixed",
        "fitted",
        "fit_domain_A_per_cm2",
        "bounds",
        "sensitivity",
    }
    if unknown := set(raw) - expected_root:
        raise ConfigurationError(f"Unknown model configuration keys: {sorted(unknown)}")
    try:
        fixed = raw["fixed"]
        domain = raw["fit_domain_A_per_cm2"]
        bounds = raw["bounds"]
        fitted = raw["fitted"]
        config = ModelConfig(
            A_V=float(fixed["A_V"]),
            B_V=float(fixed["B_V"]),
            j_L_A_per_cm2=float(fixed["j_L_A_per_cm2"]),
            N_cells=int(fixed["N_cells"]),
            E_star_bounds_V=tuple(float(v) for v in bounds["E_star_V"]),
            R_bounds_ohm_cm2=tuple(float(v) for v in bounds["R_ohm_cm2"]),
            fit_j_lower_exclusive_A_per_cm2=float(domain["lower_exclusive"]),
            fit_j_upper_inclusive_A_per_cm2=float(domain["upper_inclusive"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError(f"Malformed production model configuration: {exc}") from exc
    if config != DEFAULT_MODEL_CONFIG:
        raise ConfigurationError(
            "Production model configuration differs from the binding public specification."
        )
    if fitted != ["E_star_V", "R_ohm_cm2"]:
        raise ConfigurationError("The MVP may fit only E_star and R.")
    expected_equation = "V_cell = E_star - A*ln(j) - R*j + B*ln(1 - j/j_L)"
    if raw.get("equation") != expected_equation:
        raise ConfigurationError(
            "Production equation text/sign differs from the binding public specification."
        )
    return config


def _positive_or_missing(value: Any, field: str, missing: list[str]) -> float | None:
    if value is None:
        missing.append(field)
        return None
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{field} must be numeric or null.") from exc
    if result <= 0:
        raise ConfigurationError(f"{field} must be positive.")
    return result


def load_tolerances(path: Path | None) -> ToleranceConfig:
    """Load user declarations without ever supplying fallback values."""
    if path is None or not path.exists():
        return ToleranceConfig.user_input_required(["tolerances.yaml"])
    raw = _load_yaml_mapping(path)
    expected_root = {
        "schema_version",
        "declaration",
        "diagnostic_voltage_abs_tolerance_mV_per_cell",
        "fit_quality",
        "parameter_drift_abs_tolerance_percent",
        "verdict_sensitivity_cases",
    }
    if unknown := set(raw) - expected_root:
        raise ConfigurationError(f"Unknown tolerance configuration keys: {sorted(unknown)}")
    missing: list[str] = []
    try:
        declaration = raw["declaration"]
        point_values = raw["diagnostic_voltage_abs_tolerance_mV_per_cell"]
        fit_quality = raw["fit_quality"]
        drift = raw["parameter_drift_abs_tolerance_percent"]
        cases_raw = raw["verdict_sensitivity_cases"]
    except KeyError as exc:
        raise ConfigurationError(f"Missing tolerance configuration section: {exc}") from exc

    declared_by = declaration.get("declared_by")
    declared_at = declaration.get("declared_at")
    source_note = declaration.get("source_note")
    if not declared_by:
        missing.append("declaration.declared_by")
    if not declared_at:
        missing.append("declaration.declared_at")
    else:
        try:
            datetime.fromisoformat(str(declared_at).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ConfigurationError("declaration.declared_at must be ISO-8601.") from exc
    purpose = declaration.get("purpose")
    allowed_purposes = {
        "demonstration_only",
        "public-dataset workflow demonstration",
    }
    if purpose not in allowed_purposes:
        raise ConfigurationError(
            "Tolerance purpose must identify an approved demonstration-only use."
        )

    tau_0_1 = _positive_or_missing(
        point_values.get("0.1_A_per_cm2"),
        "diagnostic_voltage_abs_tolerance_mV_per_cell.0.1_A_per_cm2",
        missing,
    )
    tau_0_8 = _positive_or_missing(
        point_values.get("0.8_A_per_cm2"),
        "diagnostic_voltage_abs_tolerance_mV_per_cell.0.8_A_per_cm2",
        missing,
    )
    rmse = _positive_or_missing(
        fit_quality.get("max_rmse_mV_per_cell"),
        "fit_quality.max_rmse_mV_per_cell",
        missing,
    )
    e_drift = _positive_or_missing(
        drift.get("E_star"),
        "parameter_drift_abs_tolerance_percent.E_star",
        missing,
    )
    r_drift = _positive_or_missing(
        drift.get("R"),
        "parameter_drift_abs_tolerance_percent.R",
        missing,
    )

    cases: list[SensitivityToleranceCase] = []
    if not isinstance(cases_raw, list) or len(cases_raw) < 3:
        missing.append("verdict_sensitivity_cases[minimum_3]")
    else:
        for index, case_raw in enumerate(cases_raw):
            if not isinstance(case_raw, dict):
                raise ConfigurationError(f"Sensitivity case {index} must be a mapping.")
            name = case_raw.get("name")
            values = case_raw.get("diagnostic_voltage_abs_tolerance_mV_per_cell") or {}
            if not name:
                missing.append(f"verdict_sensitivity_cases[{index}].name")
            case_tau_0_1 = _positive_or_missing(
                values.get("0.1_A_per_cm2"),
                f"verdict_sensitivity_cases[{index}].0.1_A_per_cm2",
                missing,
            )
            case_tau_0_8 = _positive_or_missing(
                values.get("0.8_A_per_cm2"),
                f"verdict_sensitivity_cases[{index}].0.8_A_per_cm2",
                missing,
            )
            if name and case_tau_0_1 is not None and case_tau_0_8 is not None:
                cases.append(
                    SensitivityToleranceCase(str(name), case_tau_0_1, case_tau_0_8)
                )

    if missing:
        return ToleranceConfig(
            ready=False,
            missing_fields=tuple(missing),
            declared_by=str(declared_by) if declared_by else None,
            declared_at=str(declared_at) if declared_at else None,
            purpose=str(purpose),
            source_note=str(source_note) if source_note else None,
        )
    return ToleranceConfig(
        ready=True,
        missing_fields=(),
        declared_by=str(declared_by),
        declared_at=str(declared_at),
        purpose=str(purpose),
        source_note=str(source_note) if source_note else None,
        tau_0_1_mV=tau_0_1,
        tau_0_8_mV=tau_0_8,
        fit_quality_max_rmse_mV=rmse,
        E_star_drift_abs_percent=e_drift,
        R_drift_abs_percent=r_drift,
        sensitivity_cases=tuple(cases),
    )
