import pymupdf

from report_generator.rendering.service import render
from report_generator.report.schemas import Report, Section
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person

LONG_LINKEDIN = "https://www.linkedin.com/company/barcelona-supercomputing-center"
REPORT = Report(
    footer="DARE",
    overview=Overview(
        period="05/2023 – 04/2026",
        title="RISC-V an der Hochschule München",
        subtitle="Evidenzlage über acht Projekte",
        kpis=[Kpi(label="Projekte", value="8")],
        leads=[
            Person(
                name="Prof. Ada",
                institution="Hochschule München",
                position="Professorin",
                email="ada@hm.edu",
                linkedin="https://de.linkedin.com/in/ada/",
            ),
            Person(name="Prof. Bob"),
        ],
        institutions=[
            Institution(name="BSC", description="Supercomputing-Zentrum in Barcelona", linkedin=LONG_LINKEDIN)
        ],
    ),
    sections=[Section(title="News", subtitle="Entwicklungen", paragraphs=["**Fett gesetzt.** Kosten #x und $y$"])],
)


def test_render_sets_overview_and_sections_as_plain_text_with_bold_only():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second = (page.get_text() for page in pdf)
        links = {link["uri"] for link in pdf[0].get_links()}
        spans = [
            span
            for block in pdf[1].get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    expected = ("FORSCHUNGSBERICHT · 05/2023 – 04/2026", "PROJEKTE", "PROJEKTLEITUNG", "Professorin", "Prof. Bob")
    assert all(text in first for text in (*expected, "BETEILIGTE INSTITUTIONEN", "Seite 1 von 2"))
    assert all(text in first for text in ("ada@hm.edu", "linkedin.com/in/ada", "linkedin.com/company/barc…"))
    assert links == {"mailto:ada@hm.edu", "https://de.linkedin.com/in/ada/", LONG_LINKEDIN}
    assert "NEWS" in second
    assert "Kosten #x und $y$" in second
    assert "**" not in second
    assert {span["text"].strip(): span["font"] for span in spans}["Fett gesetzt."].endswith("LiberationSerif-Bold")
    assert {"Carlito-Bold", "LiberationSerif", "LiberationSerif-Bold"} <= fonts
