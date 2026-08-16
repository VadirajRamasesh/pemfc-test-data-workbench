"""Strict, position-based parser for canonical FC1 polarization workbooks."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from openpyxl import load_workbook

from pemfc_workbench.acquisition.canonical import CHARACTERIZATION_HOURS
from pemfc_workbench.errors import DataSchemaError

EXPECTED_HEADER_ROLES = ("u1", "u2", "u3", "u4", "u5", "ustack", "i", "j")
FILENAME_PATTERN = re.compile(r"^FC1_Pola_T(?P<hours>\d{3})\.xlsx$")


@dataclass(frozen=True)
class PolarizationCurve:
    source_path: Path
    characterization_h: int
    headers: tuple[str, ...]
    raw_row_numbers: NDArray[np.int64]
    cell_voltages_V: NDArray[np.float64]
    stack_voltage_V: NDArray[np.float64]
    current_A: NDArray[np.float64]
    current_density_A_per_cm2: NDArray[np.float64]
    raw_direction: str
    stack_sum_abs_error_max_V: float
    stack_sum_abs_error_mean_V: float

    @property
    def row_count(self) -> int:
        return int(self.current_density_A_per_cm2.size)

    @property
    def measured_cell_voltage_V(self) -> NDArray[np.float64]:
        return self.stack_voltage_V / 5.0

    def fit_view(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        mask = (self.current_density_A_per_cm2 > 0.02) & (
            self.current_density_A_per_cm2 <= 1.0
        )
        j = self.current_density_A_per_cm2[mask]
        v = self.measured_cell_voltage_V[mask]
        order = np.argsort(j, kind="stable")
        return j[order], v[order]

    def qa_dict(self) -> dict[str, object]:
        j = self.current_density_A_per_cm2
        return {
            "filename": self.source_path.name,
            "characterization_h": self.characterization_h,
            "parsed_data_rows": self.row_count,
            "raw_direction": self.raw_direction,
            "j_min_A_per_cm2": float(np.min(j)),
            "j_max_A_per_cm2": float(np.max(j)),
            "stack_sum_abs_error_max_V": self.stack_sum_abs_error_max_V,
            "stack_sum_abs_error_mean_V": self.stack_sum_abs_error_mean_V,
            "headers": list(self.headers),
        }


def _normalise_header(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value)).casefold()
    return "".join(character for character in text if character.isalnum())


def _header_role(value: object) -> str:
    normal = _normalise_header(value)
    if normal.startswith("ustack"):
        return "ustack"
    for role in ("u1", "u2", "u3", "u4", "u5"):
        if normal.startswith(role):
            return role
    if normal.startswith("i"):
        return "i"
    if normal.startswith("j"):
        return "j"
    return normal


def _sheet_has_data(sheet: object) -> bool:
    return any(
        any(value is not None for value in row)
        for row in sheet.iter_rows(values_only=True)
    )


def _detect_direction(j: NDArray[np.float64]) -> str:
    differences = np.diff(j)
    nonzero = differences[differences != 0]
    if nonzero.size == 0:
        raise DataSchemaError("EVIDENCE GAP: polarization current density is constant.")
    median = float(np.median(nonzero))
    negatives = int(np.count_nonzero(nonzero < 0))
    positives = int(np.count_nonzero(nonzero > 0))
    if j[0] > j[-1] and median < 0 and negatives > positives:
        return "descending"
    if j[0] < j[-1] and median > 0 and positives > negatives:
        return "ascending"
    raise DataSchemaError(
        "EVIDENCE GAP: ramp direction evidence is internally inconsistent."
    )


def parse_polarization_file(path: Path) -> PolarizationCurve:
    path = path.resolve()
    match = FILENAME_PATTERN.fullmatch(path.name)
    if match is None:
        raise DataSchemaError(f"Unexpected polarization filename: {path.name}")
    hours = int(match.group("hours"))
    if hours not in CHARACTERIZATION_HOURS:
        raise DataSchemaError(f"Unexpected characterization time in {path.name}")

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if "Sheet1" not in workbook.sheetnames:
            raise DataSchemaError(f"EVIDENCE GAP: Sheet1 is missing in {path.name}")
        for sheet_name in workbook.sheetnames:
            if sheet_name != "Sheet1" and _sheet_has_data(workbook[sheet_name]):
                raise DataSchemaError(
                    f"EVIDENCE GAP: unexpected populated sheet {sheet_name} in {path.name}"
                )
        sheet = workbook["Sheet1"]
        rows = list(sheet.iter_rows(values_only=True))
    finally:
        workbook.close()

    if len(rows) < 3:
        raise DataSchemaError(f"EVIDENCE GAP: insufficient rows in {path.name}")
    if len(rows[0]) != 8:
        raise DataSchemaError(f"EVIDENCE GAP: expected 8 columns in {path.name}")
    headers = tuple(str(value) for value in rows[0])
    roles = tuple(_header_role(value) for value in rows[0])
    if roles != EXPECTED_HEADER_ROLES:
        raise DataSchemaError(
            f"EVIDENCE GAP: positional header roles differ in {path.name}: {roles}"
        )

    numeric_rows: list[list[float]] = []
    raw_row_numbers: list[int] = []
    seen_data = False
    seen_trailing_blank = False
    for row_number, row in enumerate(rows[1:], start=2):
        values = tuple(row[:8])
        if all(value is None for value in values):
            if seen_data:
                seen_trailing_blank = True
            continue
        if seen_trailing_blank:
            raise DataSchemaError(
                f"EVIDENCE GAP: internal blank row before row {row_number} in {path.name}"
            )
        if len(values) != 8 or any(value is None for value in values):
            raise DataSchemaError(f"EVIDENCE GAP: partial row {row_number} in {path.name}")
        try:
            converted = [float(value) for value in values]
        except (TypeError, ValueError) as exc:
            raise DataSchemaError(
                f"EVIDENCE GAP: non-numeric row {row_number} in {path.name}"
            ) from exc
        if not np.all(np.isfinite(converted)):
            raise DataSchemaError(f"EVIDENCE GAP: non-finite row {row_number} in {path.name}")
        numeric_rows.append(converted)
        raw_row_numbers.append(row_number)
        seen_data = True

    data = np.asarray(numeric_rows, dtype=float)
    if data.ndim != 2 or data.shape[1] != 8:
        raise DataSchemaError(f"EVIDENCE GAP: malformed numeric matrix in {path.name}")
    j = data[:, 7]
    if np.any(j <= 0):
        raise DataSchemaError(f"EVIDENCE GAP: non-positive measured J in {path.name}")
    direction = _detect_direction(j)
    cell_sum = np.sum(data[:, :5], axis=1)
    stack_error = np.abs(data[:, 5] - cell_sum)
    return PolarizationCurve(
        source_path=path,
        characterization_h=hours,
        headers=headers,
        raw_row_numbers=np.asarray(raw_row_numbers, dtype=np.int64),
        cell_voltages_V=data[:, :5],
        stack_voltage_V=data[:, 5],
        current_A=data[:, 6],
        current_density_A_per_cm2=j,
        raw_direction=direction,
        stack_sum_abs_error_max_V=float(np.max(stack_error)),
        stack_sum_abs_error_mean_V=float(np.mean(stack_error)),
    )


def parse_polarization_set(directory: Path) -> list[PolarizationCurve]:
    paths = sorted(directory.resolve().glob("FC1_Pola_T*.xlsx"))
    if len(paths) != len(CHARACTERIZATION_HOURS):
        raise DataSchemaError(
            f"EVIDENCE GAP: expected 8 polarization files, found {len(paths)}."
        )
    curves = [parse_polarization_file(path) for path in paths]
    hours = [curve.characterization_h for curve in curves]
    if hours != list(CHARACTERIZATION_HOURS):
        raise DataSchemaError(f"EVIDENCE GAP: characterization sequence differs: {hours}")
    return curves
