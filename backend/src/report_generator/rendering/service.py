from pathlib import Path

import typst

from report_generator.report.schemas import Report

PACKAGE = Path(__file__).parents[1]
TEMPLATE = PACKAGE / "rendering" / "report.typ"
FONTS = PACKAGE / "rendering" / "fonts"


def render(report: Report) -> bytes:
    """The report as PDF; only the bundled fonts are used, so it looks the same on every machine."""
    return typst.compile(
        TEMPLATE,
        root=PACKAGE,
        font_paths=[FONTS],
        ignore_system_fonts=True,
        sys_inputs={"report": report.model_dump_json()},
    )
