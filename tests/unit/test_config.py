from pathlib import Path

import pytest

from pemfc_workbench.config import load_model_config, load_tolerances
from pemfc_workbench.errors import ConfigurationError
from pemfc_workbench.model import DEFAULT_MODEL_CONFIG


def test_binding_model_configuration_loads() -> None:
    assert load_model_config(Path("config/model.yaml")) == DEFAULT_MODEL_CONFIG


def test_null_example_requires_user_input() -> None:
    config = load_tolerances(Path("config/tolerances.example.yaml"))
    assert not config.ready
    assert config.missing_fields
    assert config.tau_0_1_mV is None


def test_user_declared_demonstration_tolerances_load(tmp_path: Path) -> None:
    path = tmp_path / "tolerances.yaml"
    path.write_text(
        """
schema_version: 1
declaration:
  status: DECLARED_BY_USER
  declared_by: software verification fixture
  declared_at: '2026-08-16'
  purpose: demonstration_only
  source_note: Synthetic configuration-loading test values.
diagnostic_voltage_abs_tolerance_mV_per_cell:
  '0.1_A_per_cm2': 1
  '0.8_A_per_cm2': 2
fit_quality: {max_rmse_mV_per_cell: 3}
parameter_drift_abs_tolerance_percent: {E_star: 4, R: 5}
verdict_sensitivity_cases:
  - name: CASE_A
    diagnostic_voltage_abs_tolerance_mV_per_cell:
      '0.1_A_per_cm2': 1
      '0.8_A_per_cm2': 2
  - name: CASE_B
    diagnostic_voltage_abs_tolerance_mV_per_cell:
      '0.1_A_per_cm2': 2
      '0.8_A_per_cm2': 3
  - name: CASE_C
    diagnostic_voltage_abs_tolerance_mV_per_cell:
      '0.1_A_per_cm2': 3
      '0.8_A_per_cm2': 4
""",
        encoding="utf-8",
    )
    config = load_tolerances(path)
    assert config.ready
    assert config.declared_by == "software verification fixture"
    assert config.declared_at == "2026-08-16"
    assert config.purpose == "demonstration_only"
    assert config.tau_0_1_mV == 1.0
    assert config.tau_0_8_mV == 2.0
    assert config.fit_quality_max_rmse_mV == 3.0
    assert config.E_star_drift_abs_percent == 4.0
    assert config.R_drift_abs_percent == 5.0
    assert [case.name for case in config.sensitivity_cases] == [
        "CASE_A",
        "CASE_B",
        "CASE_C",
    ]
    assert [(case.tau_0_1_mV, case.tau_0_8_mV) for case in config.sensitivity_cases] == [
        (1.0, 2.0),
        (2.0, 3.0),
        (3.0, 4.0),
    ]


def test_missing_tolerance_file_requires_user_input(tmp_path: Path) -> None:
    config = load_tolerances(tmp_path / "missing.yaml")
    assert not config.ready
    assert config.missing_fields == ("tolerances.yaml",)


def test_negative_declared_tolerance_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "tolerances.yaml"
    path.write_text(
        """
schema_version: 1
declaration:
  declared_by: reviewer
  declared_at: 2026-08-11T12:00:00+02:00
  purpose: demonstration_only
diagnostic_voltage_abs_tolerance_mV_per_cell:
  '0.1_A_per_cm2': -1
  '0.8_A_per_cm2': 1
fit_quality: {max_rmse_mV_per_cell: 1}
parameter_drift_abs_tolerance_percent: {E_star: 1, R: 1}
verdict_sensitivity_cases: []
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError, match="must be positive"):
        load_tolerances(path)


def test_unknown_tolerance_keys_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "tolerances.yaml"
    path.write_text("schema_version: 1\nunapproved_default: 5\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="Unknown tolerance"):
        load_tolerances(path)
