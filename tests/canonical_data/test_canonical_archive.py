from pathlib import Path

import numpy as np
import pytest

from pemfc_workbench.acquisition import audit_archive, extract_fc1
from pemfc_workbench.analysis import fit_curve
from pemfc_workbench.config import load_model_config
from pemfc_workbench.data import parse_polarization_set

CANONICAL_ARCHIVE_SHA256 = (
    "DE09222C60674B9625D2EB45B0BDEC4B890E9C1D98645CF4501CA8D3BC29D992"
)
EXPECTED_T000_E_STAR_V = 0.797263745115864
EXPECTED_T000_R_OHM_CM2 = 0.169646759873963
EXPECTED_T000_RMSE_MV_PER_CELL = 2.157299061069313
REGRESSION_ABS_TOLERANCE = 1e-9


@pytest.mark.canonical
def test_canonical_fc1_inventory_schema_and_t000_fit_regression(tmp_path: Path) -> None:
    """Guard this canonical dataset/configuration, not universal physical values."""
    archive = Path("data/raw/FC1_FC2_Excel.zip")
    if not archive.exists():
        pytest.skip("Canonical DOI ZIP is not locally available.")
    manifest = audit_archive(archive, acquisition_method="canonical_test")
    assert manifest["archive"]["sha256"] == CANONICAL_ARCHIVE_SHA256
    assert manifest["archive"]["fc1_file_members"] == 42
    extracted = tmp_path / "fc1"
    extract_fc1(archive, extracted)
    curves = parse_polarization_set(extracted)
    assert len(curves) == 8
    assert all(curve.raw_direction == "descending" for curve in curves)
    assert all(curve.row_count > 0 for curve in curves)
    assert max(curve.current_density_A_per_cm2.max() for curve in curves) < 1.01
    assert min(curve.current_density_A_per_cm2.min() for curve in curves) > 0

    config = load_model_config(Path("config/model.yaml"))
    assert config.A_V == 0.026
    assert config.B_V == 0.01
    assert config.j_L_A_per_cm2 == 1.4
    assert config.N_cells == 5
    assert config.fit_j_lower_exclusive_A_per_cm2 == 0.02
    assert config.fit_j_upper_inclusive_A_per_cm2 == 1.0

    t000 = curves[0]
    assert t000.characterization_h == 0
    assert np.array_equal(t000.measured_cell_voltage_V, t000.stack_voltage_V / 5.0)
    fit_j, _ = t000.fit_view()
    assert fit_j.size == 4_882
    assert np.all(fit_j > 0.02)
    assert np.all(fit_j <= 1.0)

    result = fit_curve(t000, config=config)
    assert result.E_star_V == pytest.approx(
        EXPECTED_T000_E_STAR_V, rel=0.0, abs=REGRESSION_ABS_TOLERANCE
    )
    assert result.R_ohm_cm2 == pytest.approx(
        EXPECTED_T000_R_OHM_CM2, rel=0.0, abs=REGRESSION_ABS_TOLERANCE
    )
    assert result.rmse_mV_per_cell == pytest.approx(
        EXPECTED_T000_RMSE_MV_PER_CELL,
        rel=0.0,
        abs=REGRESSION_ABS_TOLERANCE,
    )
