"""Render an inspectable HTML report and the fixed Playwright PDF path."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from pemfc_workbench.errors import ReportDependencyError

PACKAGE_DIRECTORY = Path(__file__).resolve().parent


def render_html(context: dict[str, Any], destination: Path) -> Path:
    environment = Environment(
        loader=FileSystemLoader(PACKAGE_DIRECTORY / "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters["json_pretty"] = lambda value: json.dumps(
        value, ensure_ascii=False, indent=2, sort_keys=True
    )
    template = environment.get_template("demonstrationsbericht.html.j2")
    css = (PACKAGE_DIRECTORY / "static" / "report.css").read_text(encoding="utf-8")
    html = template.render(**context, inline_css=css)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


def render_pdf(html_path: Path, pdf_path: Path) -> Path:
    """Print the generated HTML with pinned Playwright/Chromium; never fall back."""
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ReportDependencyError(
            "PDF_DEPENDENCY_FAILURE: Playwright is not installed. HTML was preserved."
        ) from exc
    try:
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            page.pdf(
                path=str(pdf_path.resolve()),
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template=(
                    "<div style='width:100%;font-size:8px;color:#56636c;"
                    "text-align:center;'>PEMFC-Prüfdaten-Workbench · Demonstrationsbericht · "
                    "Seite <span class='pageNumber'></span> / "
                    "<span class='totalPages'></span></div>"
                ),
                margin={"top": "12mm", "right": "12mm", "bottom": "14mm", "left": "12mm"},
            )
            browser.close()
    except (PlaywrightError, OSError) as exc:
        raise ReportDependencyError(
            "PDF_DEPENDENCY_FAILURE: pinned Playwright/Chromium could not render the PDF. "
            f"HTML was preserved at {html_path}. Root cause: {exc}"
        ) from exc
    return pdf_path
