import json
from pathlib import Path

import typst

TEMPLATE = Path(__file__).parent / "report.typ"
FONTS = Path(__file__).parent / "fonts"


def render(report: dict) -> bytes:
    """The report as PDF; only the bundled fonts are used, so it looks the same on every machine."""
    return typst.compile(
        TEMPLATE, font_paths=[FONTS], ignore_system_fonts=True, sys_inputs={"report": json.dumps(report)}
    )
