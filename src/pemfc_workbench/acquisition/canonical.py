"""Acquire and audit the canonical IEEE PHM 2014 archive.

No mirror URL exists in this module. A browser-downloaded canonical ZIP may be
placed at data/raw/FC1_FC2_Excel.zip and passed through the same audit path.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

from pemfc_workbench.errors import EvidenceGapError

CANONICAL_DOI = "10.25666/DATAUBFC-2021-07-19"
CANONICAL_LANDING_URL = f"https://doi.org/{CANONICAL_DOI}"
CANONICAL_ARCHIVE_NAME = "FC1_FC2_Excel.zip"
FC1_PREFIX = "FC1_FC2_Excel/FC1_Without_Ripples_Excel/"
CHARACTERIZATION_HOURS = (0, 48, 185, 348, 515, 658, 823, 991)

EXPECTED_POLARIZATION_FILES = {
    f"FC1_Pola_T{hour:03d}.xlsx" for hour in CHARACTERIZATION_HOURS
}
EXPECTED_AGEING_FILES = {f"FC1_Ageing_part{part}.xlsx" for part in (1, 2, 3)}
EXPECTED_POST_EIS_FILES = {
    f"FC1_EIS{current}A_postpola_T{hour:03d}.xlsx"
    for current in (20, 45, 70)
    for hour in CHARACTERIZATION_HOURS
}
EXPECTED_PRE_EIS_FILES = {
    f"FC1_EIS70A_prepola_T{hour:03d}.xlsx" for hour in CHARACTERIZATION_HOURS[1:]
}
EXPECTED_FC1_FILES = (
    EXPECTED_POLARIZATION_FILES
    | EXPECTED_AGEING_FILES
    | EXPECTED_POST_EIS_FILES
    | EXPECTED_PRE_EIS_FILES
)


@dataclass(frozen=True)
class ArchiveMember:
    path: str
    size_bytes: int
    crc32: str
    sha256: str


class _ArchiveLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._href: str | None = None
        self._text: list[str] = []
        self.links: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None
            self._text = []


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def _resolve_download_url(timeout_seconds: int = 30) -> tuple[str, str]:
    request = urllib.request.Request(
        CANONICAL_LANDING_URL,
        headers={"User-Agent": "PEMFC-Test-Data-Workbench/0.1 canonical-acquisition"},
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        final_landing_url = response.geturl()
        html = response.read().decode("utf-8", errors="strict")
    parser = _ArchiveLinkParser()
    parser.feed(html)
    candidates = [
        urllib.parse.urljoin(final_landing_url, href)
        for href, text in parser.links
        if text == CANONICAL_ARCHIVE_NAME
    ]
    if len(candidates) != 1:
        raise EvidenceGapError(
            "EVIDENCE GAP: canonical DOI page did not expose exactly one "
            f"{CANONICAL_ARCHIVE_NAME} link."
        )
    return final_landing_url, candidates[0]


def download_canonical_archive(
    destination: Path,
    *,
    timeout_seconds: int = 300,
) -> dict[str, str]:
    """Download only the archive linked by the canonical DOI landing page."""
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing archive: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_suffix(destination.suffix + ".part")
    final_landing_url, download_url = _resolve_download_url()
    request = urllib.request.Request(
        download_url,
        headers={"User-Agent": "PEMFC-Test-Data-Workbench/0.1 canonical-acquisition"},
    )
    try:
        with (
            urllib.request.urlopen(request, timeout=timeout_seconds) as response,
            part.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
        with ZipFile(part) as archive:
            if archive.testzip() is not None:
                raise BadZipFile("CRC failure in downloaded canonical archive")
        os.replace(part, destination)
    except Exception as exc:
        part.unlink(missing_ok=True)
        raise EvidenceGapError(
            "MANUAL CANONICAL DATA DOWNLOAD REQUIRED: automated DOI acquisition failed. "
            f"Download {CANONICAL_ARCHIVE_NAME} from {CANONICAL_LANDING_URL} and place it at "
            f"{destination}. Root cause: {exc}"
        ) from exc
    return {
        "acquisition_method": "automated_canonical_doi_download",
        "canonical_doi": CANONICAL_DOI,
        "landing_url": final_landing_url,
        "download_url": download_url,
    }


def _safe_member_name(name: str) -> None:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise EvidenceGapError(f"EVIDENCE GAP: unsafe ZIP member path: {name}")


def audit_archive(archive_path: Path, *, acquisition_method: str) -> dict[str, object]:
    """Verify ZIP integrity and the complete expected FC1 inventory."""
    archive_path = archive_path.resolve()
    if not archive_path.is_file():
        raise EvidenceGapError(f"Canonical archive is missing: {archive_path}")
    members: list[ArchiveMember] = []
    try:
        with ZipFile(archive_path) as archive:
            corrupt = archive.testzip()
            if corrupt is not None:
                raise EvidenceGapError(f"EVIDENCE GAP: corrupt archive member: {corrupt}")
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            for name in names:
                _safe_member_name(name)
            if len({name.casefold() for name in names}) != len(names):
                raise EvidenceGapError("EVIDENCE GAP: duplicate/case-colliding ZIP member names.")

            fc1_infos = [
                info
                for info in archive.infolist()
                if not info.is_dir() and info.filename.startswith(FC1_PREFIX)
            ]
            actual_fc1 = {PurePosixPath(info.filename).name for info in fc1_infos}
            if actual_fc1 != EXPECTED_FC1_FILES:
                missing = sorted(EXPECTED_FC1_FILES - actual_fc1)
                unexpected = sorted(actual_fc1 - EXPECTED_FC1_FILES)
                raise EvidenceGapError(
                    "EVIDENCE GAP: canonical FC1 inventory differs from the approved schema. "
                    f"Missing={missing}; unexpected={unexpected}"
                )
            for info in sorted(fc1_infos, key=lambda item: item.filename):
                digest = hashlib.sha256(archive.read(info.filename)).hexdigest().upper()
                members.append(
                    ArchiveMember(
                        path=info.filename,
                        size_bytes=info.file_size,
                        crc32=f"{info.CRC:08X}",
                        sha256=digest,
                    )
                )
            total_members = len(names)
    except BadZipFile as exc:
        raise EvidenceGapError(f"EVIDENCE GAP: invalid canonical ZIP: {exc}") from exc

    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "canonical_doi": CANONICAL_DOI,
        "canonical_landing_url": CANONICAL_LANDING_URL,
        "acquisition_method": acquisition_method,
        "archive": {
            "filename": archive_path.name,
            "size_bytes": archive_path.stat().st_size,
            "sha256": _sha256_file(archive_path),
            "total_file_members": total_members,
            "fc1_file_members": len(members),
        },
        "fc1_inventory": {
            "polarization_files": len(EXPECTED_POLARIZATION_FILES),
            "ageing_files": len(EXPECTED_AGEING_FILES),
            "eis_files": len(EXPECTED_POST_EIS_FILES | EXPECTED_PRE_EIS_FILES),
        },
        "members": [asdict(member) for member in members],
    }


def extract_fc1(archive_path: Path, destination: Path) -> list[Path]:
    """Safely extract only the expected FC1 files, idempotently."""
    archive_path = archive_path.resolve()
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    with ZipFile(archive_path) as archive:
        info_by_basename = {
            PurePosixPath(info.filename).name: info
            for info in archive.infolist()
            if not info.is_dir() and info.filename.startswith(FC1_PREFIX)
        }
        if set(info_by_basename) != EXPECTED_FC1_FILES:
            raise EvidenceGapError("EVIDENCE GAP: extraction requested before inventory approval.")
        for basename in sorted(EXPECTED_FC1_FILES):
            target = (destination / basename).resolve()
            if destination not in target.parents:
                raise EvidenceGapError(f"Unsafe extraction target: {target}")
            data = archive.read(info_by_basename[basename])
            digest = hashlib.sha256(data).hexdigest()
            if target.exists():
                existing = hashlib.sha256(target.read_bytes()).hexdigest()
                if existing != digest:
                    raise EvidenceGapError(
                        f"EVIDENCE GAP: extracted file differs from canonical archive: {target}"
                    )
            else:
                target.write_bytes(data)
            extracted.append(target)
    return extracted


def write_manifest(manifest: dict[str, object], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
