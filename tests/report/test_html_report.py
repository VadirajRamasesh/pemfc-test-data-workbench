from pathlib import Path

from pemfc_workbench.reporting import render_html


def _context() -> dict:
    return {
        "tool_version": "test",
        "generated_at_utc": "2026-08-11T00:00:00+00:00",
        "overall_status": "NO VERDICT — USER INPUT REQUIRED",
        "tolerance_input_ready": False,
        "provenance": {
            "archive": {
                "sha256": "CANONICAL-FIXTURE",
                "filename": "FC1_FC2_Excel.zip",
                "size_bytes": 1,
                "total_file_members": 76,
                "fc1_file_members": 42,
            },
            "acquisition_method": "software_verification_fixture",
            "fc1_inventory": {"polarization_files": 8, "ageing_files": 3, "eis_files": 31},
        },
        "parser_qa": [],
        "comparisons": [],
        "fits": [],
        "verdicts": [],
        "verdict_details": [],
        "model_sensitivity": [],
        "tolerance_sensitivity": [],
        "tolerance_sensitivity_matrix": [],
        "tolerance_cases": [],
        "tolerance_declaration": {},
        "absolute_voltage_deviation_summary": [],
        "tolerance_missing_fields": ("tolerances.yaml",),
        "figures": {"curves": "", "diagnostics": "", "residuals": ""},
    }


def test_html_contains_required_positioning_and_uncertainty_language(tmp_path: Path) -> None:
    path = render_html(_context(), tmp_path / "report.html")
    text = path.read_text(encoding="utf-8")
    assert "PEMFC Test-Data Workbench" in text
    assert "Demonstrationsbericht auf Grundlage eines öffentlichen Forschungsdatensatzes" in text
    assert "Kein realer FAT-/SAT-/Abnahmebericht" in text
    assert "KEINE BEWERTUNG - BENUTZEREINGABE ERFORDERLICH" in text
    assert "Erstellt ausschließlich auf Grundlage öffentlich zugänglicher" in text
    assert "keine proprietären oder vertraulichen" in text
    assert "Software-Verifikationsdatensatz" in text
    assert "software_verification_fixture" not in text
    assert "bedingte linearisierte Fit-Konfidenzintervalle" in text
    assert "GUM-konforme Messunsicherheit" in text
    assert "+ B·ln(1 - j/j_L)" in text
    assert "E_star ist ein effektiver Fitparameter" in text
    assert "weder Nernst-Spannung noch Leerlaufspannung" in text
    assert "effektiver flächenspezifischer ohmscher Kurvenparameter" in text
    assert "nicht automatisch ein Membranwiderstand" in text
    assert "Eine unabhängige Modellvalidierung war" in text
    assert "nicht möglich" in text


def test_html_shows_declared_tolerances_and_side_by_side_sensitivity(tmp_path: Path) -> None:
    context = _context()
    context.update(
        {
            "overall_status": "DEMONSTRATION CLASSIFICATIONS AVAILABLE",
            "tolerance_input_ready": True,
            "provenance": {
                **context["provenance"],
                "acquisition_method": "automated_canonical_doi_download",
            },
            "tolerance_declaration": {
                "declared_by": "human project owner",
                "declared_at": "2026-08-12",
                "purpose": "public-dataset workflow demonstration",
                "source_note": "Synthetische Eingaben für einen Software-Verifikationsfall.",
                "tau_0_1_mV": 12.0,
                "tau_0_8_mV": 24.0,
                "fit_quality_max_rmse_mV": 6.0,
                "E_star_drift_abs_percent": 3.0,
                "R_drift_abs_percent": 25.0,
            },
            "verdict_details": [
                {
                    "characterization_h": 48,
                    "delta_0_1_mV_per_cell": -1.0,
                    "delta_0_8_mV_per_cell": -2.0,
                    "delta_0_1_exceeded": False,
                    "delta_0_8_exceeded": False,
                    "abs_E_star_drift_percent": 0.5,
                    "abs_R_drift_percent": 5.0,
                    "E_star_drift_exceeded": False,
                    "R_drift_exceeded": False,
                    "rmse_mV_per_cell": 2.0,
                    "rmse_exceeded": False,
                    "verdict": "PASS",
                    "reasons": ("Alle deklarierten Demonstrationskriterien eingehalten.",),
                }
            ],
            "tolerance_cases": [
                {"name": "STRICT", "tau_0_1_mV": 8.0, "tau_0_8_mV": 16.0},
                {"name": "NOMINAL", "tau_0_1_mV": 12.0, "tau_0_8_mV": 24.0},
                {"name": "LENIENT", "tau_0_1_mV": 18.0, "tau_0_8_mV": 36.0},
            ],
            "tolerance_sensitivity_matrix": [
                {
                    "characterization_h": 48,
                    "results": [
                        {"verdict": "INVESTIGATE"},
                        {"verdict": "WARNING"},
                        {"verdict": "PASS"},
                    ],
                }
            ],
            "model_sensitivity": [
                {
                    "varied_parameter": "A_V",
                    "varied_value": 0.026,
                    "E_star_min_V": 0.9,
                    "E_star_max_V": 0.91,
                    "R_min_ohm_cm2": 0.1,
                    "R_max_ohm_cm2": 0.11,
                    "rmse_min_mV_per_cell": 1.0,
                    "rmse_max_mV_per_cell": 2.0,
                    "invalid_fit_count": 0,
                    "classification": "INVESTIGATE / PASS / WARNING",
                }
            ],
        }
    )
    path = render_html(context, tmp_path / "report.html")
    text = path.read_text(encoding="utf-8")
    assert "Benutzerdefinierte Demonstrationstoleranzen" in text
    assert "Benutzerdefinierte Demonstrationskriterien" in text
    assert (
        "keine FAT-, SAT-, Industrie-, Hersteller-, Marine-, Zertifizierungs- "
        "oder Sicherheitsgrenzwerte"
    ) in text
    assert "Toleranz-Sensitivitätsanalyse" in text
    assert "STRICT" in text and "NOMINAL" in text and "LENIENT" in text
    assert "keine Validierung eines Abnahmekriteriums" in text
    assert "verdict-investigate" in text
    assert "verdict-warning" in text
    assert "verdict-pass" in text
    assert "Automatischer Download über die kanonische DOI-Quelle" in text
    assert "automated_canonical_doi_download" not in text
    assert "Menschlicher Projektverantwortlicher" in text
    assert "human project owner" not in text
    assert "Demonstration des Auswertungsablaufs mit einem öffentlichen Datensatz" in text
    assert "public-dataset workflow demonstration" not in text
    assert "Synthetische Eingaben für einen Software-Verifikationsfall" in text
    assert "Provenienz der deklarierten Kriterien" in text
    assert "Beobachtete Workflow-Klassifikationen über T048-T991" in text
    assert "keine gleichzeitigen Klassifikationen" in text
    assert "A [V]" in text
    assert "A_V" not in text
