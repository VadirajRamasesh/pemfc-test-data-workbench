"""Thin command-line interface for the MVP."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pemfc_workbench.acquisition import (
    audit_archive,
    download_canonical_archive,
    write_manifest,
)
from pemfc_workbench.errors import EvidenceGapError, ReportDependencyError, WorkbenchError
from pemfc_workbench.pipeline import run_mvp


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PEMFC Test-Data Workbench MVP")
    subparsers = parser.add_subparsers(dest="command", required=True)

    acquire = subparsers.add_parser("acquire", help="Download and audit the canonical DOI ZIP")
    acquire.add_argument("--archive", type=Path, default=Path("data/raw/FC1_FC2_Excel.zip"))
    acquire.add_argument(
        "--manifest", type=Path, default=Path("data/provenance/canonical_manifest.json")
    )

    audit = subparsers.add_parser("audit", help="Audit an existing canonical DOI ZIP")
    audit.add_argument("--archive", type=Path, default=Path("data/raw/FC1_FC2_Excel.zip"))
    audit.add_argument(
        "--manifest", type=Path, default=Path("data/provenance/canonical_manifest.json")
    )
    audit.add_argument(
        "--acquisition-method",
        choices=("automated_canonical_doi_download", "manual_canonical_browser_download"),
        required=True,
    )

    run = subparsers.add_parser("run", help="Run the complete authorized MVP")
    run.add_argument("--archive", type=Path, default=Path("data/raw/FC1_FC2_Excel.zip"))
    run.add_argument(
        "--extracted", type=Path, default=Path("data/extracted/FC1_Without_Ripples_Excel")
    )
    run.add_argument(
        "--manifest", type=Path, default=Path("data/provenance/canonical_manifest.json")
    )
    run.add_argument("--model-config", type=Path, default=Path("config/model.yaml"))
    run.add_argument("--tolerances", type=Path)
    run.add_argument("--output", type=Path, default=Path("outputs/latest"))
    run.add_argument(
        "--acquisition-method",
        choices=("automated_canonical_doi_download", "manual_canonical_browser_download"),
        required=True,
    )
    run.add_argument("--skip-pdf", action="store_true", help="Development-only HTML path")
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        if arguments.command == "acquire":
            metadata = download_canonical_archive(arguments.archive)
            manifest = audit_archive(
                arguments.archive, acquisition_method=metadata["acquisition_method"]
            )
            manifest["resolved_canonical_urls"] = metadata
            write_manifest(manifest, arguments.manifest)
            print(json.dumps(manifest["archive"], indent=2))
            return 0
        if arguments.command == "audit":
            manifest = audit_archive(
                arguments.archive, acquisition_method=arguments.acquisition_method
            )
            write_manifest(manifest, arguments.manifest)
            print(json.dumps(manifest["archive"], indent=2))
            return 0
        result = run_mvp(
            archive_path=arguments.archive,
            extracted_directory=arguments.extracted,
            manifest_path=arguments.manifest,
            model_config_path=arguments.model_config,
            tolerances_path=arguments.tolerances,
            output_directory=arguments.output,
            acquisition_method=arguments.acquisition_method,
            generate_pdf=not arguments.skip_pdf,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except ReportDependencyError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except EvidenceGapError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except WorkbenchError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
