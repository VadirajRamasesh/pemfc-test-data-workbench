from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from pemfc_workbench.acquisition.canonical import EXPECTED_FC1_FILES, FC1_PREFIX, audit_archive
from pemfc_workbench.errors import EvidenceGapError


def test_complete_expected_inventory_is_accepted(tmp_path: Path) -> None:
    archive_path = tmp_path / "canonical-shape.zip"
    with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
        for name in sorted(EXPECTED_FC1_FILES):
            archive.writestr(FC1_PREFIX + name, b"verification fixture")
    manifest = audit_archive(archive_path, acquisition_method="test_fixture")
    assert manifest["archive"]["fc1_file_members"] == 42
    assert manifest["fc1_inventory"] == {
        "polarization_files": 8,
        "ageing_files": 3,
        "eis_files": 31,
    }


def test_missing_inventory_member_is_evidence_gap(tmp_path: Path) -> None:
    archive_path = tmp_path / "incomplete.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(FC1_PREFIX + "FC1_Pola_T000.xlsx", b"fixture")
    with pytest.raises(EvidenceGapError, match="inventory differs"):
        audit_archive(archive_path, acquisition_method="test_fixture")


def test_unsafe_archive_path_is_evidence_gap(tmp_path: Path) -> None:
    archive_path = tmp_path / "unsafe.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("../escape.xlsx", b"fixture")
    with pytest.raises(EvidenceGapError, match="unsafe ZIP member"):
        audit_archive(archive_path, acquisition_method="test_fixture")

