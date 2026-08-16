"""End-to-end orchestration of the strictly limited MVP."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from pemfc_workbench import __version__
from pemfc_workbench.acquisition import audit_archive, extract_fc1, write_manifest
from pemfc_workbench.analysis.diagnostics import DiagnosticComparison, compare_with_baseline
from pemfc_workbench.analysis.fitting import FitResult, fit_curve
from pemfc_workbench.analysis.sensitivity import (
    calculate_model_sensitivity,
    calculate_tolerance_sensitivity,
)
from pemfc_workbench.analysis.verdict import Verdict, classify_comparison
from pemfc_workbench.config import ToleranceConfig, load_model_config, load_tolerances
from pemfc_workbench.data import parse_polarization_set
from pemfc_workbench.reporting import render_html, render_pdf
from pemfc_workbench.reporting.figures import (
    curve_figure,
    diagnostic_figure,
    residual_figure,
)


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _summarize_model_sensitivity(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, float], list[dict[str, object]]] = {}
    for row in rows:
        key = (str(row["varied_parameter"]), float(row["varied_value"]))
        grouped.setdefault(key, []).append(row)
    summary: list[dict[str, object]] = []
    for (parameter, value), group in grouped.items():
        summary.append(
            {
                "varied_parameter": parameter,
                "varied_value": value,
                "E_star_min_V": min(float(item["E_star_V"]) for item in group),
                "E_star_max_V": max(float(item["E_star_V"]) for item in group),
                "R_min_ohm_cm2": min(float(item["R_ohm_cm2"]) for item in group),
                "R_max_ohm_cm2": max(float(item["R_ohm_cm2"]) for item in group),
                "rmse_min_mV_per_cell": min(
                    float(item["rmse_mV_per_cell"]) for item in group
                ),
                "rmse_max_mV_per_cell": max(
                    float(item["rmse_mV_per_cell"]) for item in group
                ),
                "invalid_fit_count": sum(bool(item["fit_invalid"]) for item in group),
                "classification": " / ".join(
                    sorted(
                        {
                            str(item["classification"])
                            for item in group
                            if item["classification"] != "baseline_reference"
                        }
                    )
                ),
            }
        )
    return summary


def _absolute_deviation_summary(
    comparisons: list[dict[str, object]],
) -> list[dict[str, float]]:
    summary: list[dict[str, float]] = []
    for target in (0.1, 0.8):
        values = sorted(
            abs(float(row["delta_mV_per_cell"]))
            for row in comparisons
            if float(row["target_j_A_per_cm2"]) == target
        )
        summary.append(
            {
                "target_j_A_per_cm2": target,
                "minimum_abs_delta_mV_per_cell": min(values),
                "median_abs_delta_mV_per_cell": float(median(values)),
                "maximum_abs_delta_mV_per_cell": max(values),
            }
        )
    return summary


def _tolerance_sensitivity_matrix(
    rows: list[dict[str, object]], case_names: list[str]
) -> list[dict[str, object]]:
    by_case_hour = {
        (str(row["case"]), int(row["characterization_h"])): row for row in rows
    }
    hours = sorted({int(row["characterization_h"]) for row in rows})
    return [
        {
            "characterization_h": hour,
            "results": [by_case_hour[(case, hour)] for case in case_names],
        }
        for hour in hours
    ]


def _verdict_detail_rows(
    comparisons_by_hour: dict[int, list[DiagnosticComparison]],
    fits_by_hour: dict[int, FitResult],
    verdict_rows: list[dict[str, object]],
    tolerances: ToleranceConfig,
) -> list[dict[str, object]]:
    if not tolerances.ready:
        return []
    baseline_fit = fits_by_hour[0]
    verdict_by_hour = {int(row["characterization_h"]): row for row in verdict_rows}
    rows: list[dict[str, object]] = []
    for hour in sorted(comparisons_by_hour):
        comparisons = {
            item.target_j_A_per_cm2: item for item in comparisons_by_hour[hour]
        }
        fit = fits_by_hour[hour]
        e_drift = 100.0 * (fit.E_star_V - baseline_fit.E_star_V) / baseline_fit.E_star_V
        r_drift = 100.0 * (fit.R_ohm_cm2 - baseline_fit.R_ohm_cm2) / baseline_fit.R_ohm_cm2
        delta_0_1 = abs(comparisons[0.1].delta_mV_per_cell)
        delta_0_8 = abs(comparisons[0.8].delta_mV_per_cell)
        verdict = verdict_by_hour[hour]
        rows.append(
            {
                "characterization_h": hour,
                "delta_0_1_mV_per_cell": comparisons[0.1].delta_mV_per_cell,
                "delta_0_8_mV_per_cell": comparisons[0.8].delta_mV_per_cell,
                "abs_delta_0_1_mV_per_cell": delta_0_1,
                "abs_delta_0_8_mV_per_cell": delta_0_8,
                "delta_0_1_exceeded": delta_0_1 > tolerances.tau_0_1_mV,
                "delta_0_8_exceeded": delta_0_8 > tolerances.tau_0_8_mV,
                "E_star_drift_percent": e_drift,
                "R_drift_percent": r_drift,
                "abs_E_star_drift_percent": abs(e_drift),
                "abs_R_drift_percent": abs(r_drift),
                "E_star_drift_exceeded": (
                    abs(e_drift) > tolerances.E_star_drift_abs_percent
                ),
                "R_drift_exceeded": abs(r_drift) > tolerances.R_drift_abs_percent,
                "rmse_mV_per_cell": fit.rmse_mV_per_cell,
                "rmse_exceeded": (
                    fit.rmse_mV_per_cell > tolerances.fit_quality_max_rmse_mV
                ),
                "fit_quality_warning": fit.fit_quality_warning,
                "fit_invalid": fit.fit_invalid,
                "verdict": verdict["verdict"],
                "reasons": verdict["reasons"],
            }
        )
    return rows


def run_mvp(
    *,
    archive_path: Path,
    extracted_directory: Path,
    manifest_path: Path,
    model_config_path: Path,
    tolerances_path: Path | None,
    output_directory: Path,
    acquisition_method: str,
    generate_pdf: bool = True,
) -> dict[str, object]:
    """Run canonical audit through German Demonstrationsbericht generation."""
    generated_at = datetime.now(UTC).isoformat()
    model_config = load_model_config(model_config_path)
    tolerances = load_tolerances(tolerances_path)
    provenance = audit_archive(archive_path, acquisition_method=acquisition_method)
    extract_fc1(archive_path, extracted_directory)
    curves = parse_polarization_set(extracted_directory)
    parser_qa = [curve.qa_dict() for curve in curves]
    provenance["canonical_polarization_audit"] = parser_qa
    provenance["research_anchor_comparison"] = {
        "status": "MATCHES_DOCUMENTED_STRUCTURE",
        "basis": (
            "Eight expected FC1 polarization filenames; positional 8-column schema; "
            "five cell-voltage columns; descending recorded ramps; recorded maximum "
            "current density approximately 1.003 A/cm²."
        ),
        "note": "Actual canonical counts and extrema are recorded above; no mirror hash is used.",
    }
    write_manifest(provenance, manifest_path)

    fit_threshold = (
        tolerances.fit_quality_max_rmse_mV if tolerances.ready else None
    )
    fits = []
    initial = (1.0, 0.06)
    for curve in curves:
        fit = fit_curve(
            curve,
            config=model_config,
            initial=initial,
            fit_quality_max_rmse_mV=fit_threshold,
        )
        fits.append(fit)
        if not fit.fit_invalid:
            initial = (fit.E_star_V, fit.R_ohm_cm2)
    fits_by_hour = {fit.characterization_h: fit for fit in fits}

    comparisons_by_hour = {
        curve.characterization_h: compare_with_baseline(curves[0], curve)
        for curve in curves[1:]
    }
    comparisons = [
        comparison
        for hour in sorted(comparisons_by_hour)
        for comparison in comparisons_by_hour[hour]
    ]
    verdicts = [
        classify_comparison(
            comparisons_by_hour[hour], fits_by_hour[0], fits_by_hour[hour], tolerances
        )
        for hour in sorted(comparisons_by_hour)
    ]
    model_sensitivity = calculate_model_sensitivity(
        curves, comparisons_by_hour, tolerances
    )
    tolerance_sensitivity = calculate_tolerance_sensitivity(
        comparisons_by_hour, fits_by_hour, tolerances
    )
    overall_status = (
        Verdict.NO_VERDICT_USER_INPUT_REQUIRED.value
        if not tolerances.ready
        else "DEMONSTRATION CLASSIFICATIONS AVAILABLE"
    )

    output_directory.mkdir(parents=True, exist_ok=True)
    fit_rows = [fit.to_dict() for fit in fits]
    comparison_rows = [comparison.to_dict() for comparison in comparisons]
    verdict_rows = [verdict.to_dict() for verdict in verdicts]
    sensitivity_rows = [result.to_dict() for result in model_sensitivity]
    sensitivity_summary = _summarize_model_sensitivity(sensitivity_rows)
    deviation_summary = _absolute_deviation_summary(comparison_rows)
    tolerance_cases = [
        {
            "name": case.name,
            "tau_0_1_mV": case.tau_0_1_mV,
            "tau_0_8_mV": case.tau_0_8_mV,
        }
        for case in tolerances.sensitivity_cases
    ]
    tolerance_declaration = {
        "declared_by": tolerances.declared_by,
        "declared_at": tolerances.declared_at,
        "purpose": tolerances.purpose,
        "source_note": tolerances.source_note,
        "tau_0_1_mV": tolerances.tau_0_1_mV,
        "tau_0_8_mV": tolerances.tau_0_8_mV,
        "fit_quality_max_rmse_mV": tolerances.fit_quality_max_rmse_mV,
        "E_star_drift_abs_percent": tolerances.E_star_drift_abs_percent,
        "R_drift_abs_percent": tolerances.R_drift_abs_percent,
        "sensitivity_cases": tolerance_cases,
    }
    verdict_details = _verdict_detail_rows(
        comparisons_by_hour, fits_by_hour, verdict_rows, tolerances
    )
    sensitivity_matrix = _tolerance_sensitivity_matrix(
        tolerance_sensitivity, [case["name"] for case in tolerance_cases]
    )
    analysis = {
        "schema_version": 1,
        "generated_at_utc": generated_at,
        "tool_version": __version__,
        "scope": "MVP_ONLY",
        "overall_status": overall_status,
        "tolerance_input_ready": tolerances.ready,
        "tolerance_missing_fields": tolerances.missing_fields,
        "tolerance_declaration": tolerance_declaration,
        "absolute_voltage_deviation_summary": deviation_summary,
        "model": {
            "equation": "V_cell = E_star - A*ln(j) - R*j + B*ln(1 - j/j_L)",
            "fixed": {
                "A_V": model_config.A_V,
                "B_V": model_config.B_V,
                "j_L_A_per_cm2": model_config.j_L_A_per_cm2,
                "N_cells": model_config.N_cells,
            },
            "fitted": ["E_star_V", "R_ohm_cm2"],
        },
        "parser_qa": parser_qa,
        "fits": fit_rows,
        "comparisons": comparison_rows,
        "verdicts": verdict_rows,
        "verdict_details": verdict_details,
        "model_sensitivity": sensitivity_rows,
        "tolerance_sensitivity": tolerance_sensitivity,
        "confidence_interval_statement": (
            "The ramp measurements are temporally correlated and no pointwise measurement "
            "uncertainty model is available. These are conditional linearized fit confidence "
            "intervals, not total experimental or GUM-style measurement uncertainty; a "
            "numerically narrow interval does not establish physical certainty."
        ),
    }
    _write_json(output_directory / "analysis.json", analysis)
    _write_rows(
        output_directory / "fit_results.csv",
        [
            {
                "characterization_h": row["characterization_h"],
                "E_star_V": row["E_star_V"],
                "E_star_conditional_linearized_fit_CI95_V": row[
                    "E_star_conditional_linearized_fit_CI95_V"
                ],
                "R_ohm_cm2": row["R_ohm_cm2"],
                "R_conditional_linearized_fit_CI95_ohm_cm2": row[
                    "R_conditional_linearized_fit_CI95_ohm_cm2"
                ],
                "correlation_E_star_R": (
                    row["correlation"][0][1] if row["correlation"] else None
                ),
                "rmse_mV_per_cell": row["rmse_mV_per_cell"],
                "fit_quality_warning": row["fit_quality_warning"],
                "fit_invalid": row["fit_invalid"],
            }
            for row in fit_rows
        ],
    )
    _write_rows(
        output_directory / "diagnostic_comparisons.csv",
        [
            {
                "characterization_h": row["characterization_h"],
                "target_j_A_per_cm2": row["target_j_A_per_cm2"],
                "baseline_voltage_V_per_cell": row["baseline_voltage_V_per_cell"],
                "later_voltage_V_per_cell": row["later_voltage_V_per_cell"],
                "delta_mV_per_cell": row["delta_mV_per_cell"],
            }
            for row in comparison_rows
        ],
    )

    context = {
        "tool_version": __version__,
        "generated_at_utc": generated_at,
        "overall_status": overall_status,
        "tolerance_input_ready": tolerances.ready,
        "tolerance_declaration": tolerance_declaration,
        "absolute_voltage_deviation_summary": deviation_summary,
        "provenance": provenance,
        "parser_qa": parser_qa,
        "comparisons": comparison_rows,
        "fits": fit_rows,
        "verdicts": verdict_rows,
        "verdict_details": verdict_details,
        "model_sensitivity": sensitivity_summary,
        "tolerance_sensitivity": tolerance_sensitivity,
        "tolerance_sensitivity_matrix": sensitivity_matrix,
        "tolerance_cases": tolerance_cases,
        "tolerance_missing_fields": tolerances.missing_fields,
        "figures": {
            "curves": curve_figure(curves),
            "diagnostics": diagnostic_figure(comparisons),
            "residuals": residual_figure(fits),
        },
    }
    html_path = render_html(
        context, output_directory / "PEMFC-Pruefdaten-Workbench_Demonstrationsbericht.html"
    )
    pdf_path: Path | None = None
    if generate_pdf:
        pdf_path = render_pdf(
            html_path,
            output_directory / "PEMFC-Pruefdaten-Workbench_Demonstrationsbericht.pdf",
        )
    return {
        "overall_status": overall_status,
        "html_path": str(html_path.resolve()),
        "pdf_path": str(pdf_path.resolve()) if pdf_path else None,
        "analysis_path": str((output_directory / "analysis.json").resolve()),
        "manifest_path": str(manifest_path.resolve()),
    }
