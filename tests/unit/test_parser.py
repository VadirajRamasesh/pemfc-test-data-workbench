from pathlib import Path

import pytest
from openpyxl import Workbook

from pemfc_workbench.data import parse_polarization_file
from pemfc_workbench.errors import DataSchemaError


def _write_workbook(path: Path, rows: list[list[object]], *, populated_extra=False) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    for row in rows:
        sheet.append(row)
    extra = workbook.create_sheet("Sheet2")
    workbook.create_sheet("Sheet3")
    if populated_extra:
        extra["A1"] = "unexpected"
    workbook.save(path)


def _valid_rows(descending: bool = True) -> list[list[object]]:
    header = [
        "U1 (V)", "U2 (V)", "U3 (V)", "U4 (V)", "U5 (V)",
        "Ustack (V)", "I (A)", "J (A/cmｲ)",
    ]
    currents = [1.0, 0.8, 0.1, 0.025]
    if not descending:
        currents.reverse()
    rows = [header]
    for j in currents:
        cell = 0.95 - 0.2 * j
        rows.append([cell] * 5 + [5 * cell, 100 * j, j])
    return rows


def test_position_parser_tolerates_mojibake_and_detects_descending(tmp_path: Path) -> None:
    path = tmp_path / "FC1_Pola_T000.xlsx"
    _write_workbook(path, _valid_rows())
    curve = parse_polarization_file(path)
    assert curve.row_count == 4
    assert curve.raw_direction == "descending"
    assert curve.stack_sum_abs_error_max_V == pytest.approx(0.0)


def test_parser_detects_ascending_fixture(tmp_path: Path) -> None:
    path = tmp_path / "FC1_Pola_T048.xlsx"
    _write_workbook(path, _valid_rows(descending=False))
    assert parse_polarization_file(path).raw_direction == "ascending"


def test_wrong_column_roles_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "FC1_Pola_T000.xlsx"
    rows = _valid_rows()
    rows[0][6], rows[0][7] = rows[0][7], rows[0][6]
    _write_workbook(path, rows)
    with pytest.raises(DataSchemaError, match="header roles"):
        parse_polarization_file(path)


def test_populated_auxiliary_sheet_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "FC1_Pola_T000.xlsx"
    _write_workbook(path, _valid_rows(), populated_extra=True)
    with pytest.raises(DataSchemaError, match="populated sheet"):
        parse_polarization_file(path)


def test_partial_numeric_row_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "FC1_Pola_T000.xlsx"
    rows = _valid_rows()
    rows[2][5] = None
    _write_workbook(path, rows)
    with pytest.raises(DataSchemaError, match="partial row"):
        parse_polarization_file(path)

