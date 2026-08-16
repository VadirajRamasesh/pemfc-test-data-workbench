"""Canonical DOI acquisition and provenance validation."""

from .canonical import (
    CANONICAL_DOI,
    CANONICAL_LANDING_URL,
    EXPECTED_FC1_FILES,
    audit_archive,
    download_canonical_archive,
    extract_fc1,
    write_manifest,
)

__all__ = [
    "CANONICAL_DOI",
    "CANONICAL_LANDING_URL",
    "EXPECTED_FC1_FILES",
    "audit_archive",
    "download_canonical_archive",
    "extract_fc1",
    "write_manifest",
]

