from pathlib import Path

import typst

from report_generator.report.schemas import Report

PACKAGE = Path(__file__).parents[1]
TEMPLATE = PACKAGE / "rendering" / "report.typ"
FONTS = PACKAGE / "rendering" / "fonts"


def render(report: Report) -> bytes:
    """Renders the report as PDF with the bundled fonts."""
    return typst.compile(
        TEMPLATE,
        root=PACKAGE,
        font_paths=[FONTS],
        ignore_system_fonts=True,
        sys_inputs={"report": report.model_dump_json()},
    )
