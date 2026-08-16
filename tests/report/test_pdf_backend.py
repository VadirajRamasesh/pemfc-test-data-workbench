from pathlib import Path

import pytest
from pypdf import PdfReader

from pemfc_workbench.reporting import render_pdf


@pytest.mark.pdf
def test_playwright_chromium_generates_pdf(tmp_path: Path) -> None:
    html = tmp_path / "input.html"
    html.write_text(
        "<html><meta charset='utf-8'><body><h1>PEMFC Test-Data Workbench</h1>"
        "<p>Demonstrationsbericht</p></body></html>",
        encoding="utf-8",
    )
    pdf = render_pdf(html, tmp_path / "output.pdf")
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert pdf.stat().st_size > 1000
    reader = PdfReader(pdf)
    assert len(reader.pages) == 1
    extracted = reader.pages[0].extract_text()
    assert "PEMFC Test-Data Workbench" in extracted
    assert "Demonstrationsbericht" in extracted
