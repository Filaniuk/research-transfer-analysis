import pymupdf

from report_generator.rendering.service import render
from report_generator.report.schemas import Report, Section
from report_generator.sections.phase_01_overview.schemas import Kpi, Overview

REPORT = Report(
    footer="Forschungsradar 02/2026",
    overview=Overview(
        kicker="Forschungsradar 02/2026",
        title="RISC-V an der Hochschule München",
        subtitle="Evidenzlage über acht Projekte",
        kpis=[Kpi(label="Projekte", value="8", note="5 mit Ergebnissen")],
        summary=["**RISC-V ist offen.** Kosten #x und $y$"],
    ),
    sections=[Section(title="News", subtitle="Entwicklungen", paragraphs=["Text"])],
)


def test_render_sets_overview_and_sections_as_plain_text_with_bold_only():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second = (page.get_text() for page in pdf)
        spans = [
            span
            for block in pdf[0].get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    assert all(text in first for text in ("FORSCHUNGSRADAR 02/2026", "PROJEKTE", "8", "WORUM ES GEHT"))
    assert "Kosten #x und $y$" in first
    assert "**" not in first
    assert {span["text"].strip(): span["font"] for span in spans}["RISC-V ist offen."].endswith("LiberationSerif-Bold")
    assert "NEWS" in second
    assert {"Carlito-Bold", "LiberationSerif", "LiberationSerif-Bold"} <= fonts
