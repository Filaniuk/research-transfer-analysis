import pymupdf

from report_generator.rendering.service import render
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person
from report_generator.sections.phase_02_introduction.schemas import Area, Introduction, Logic, Milestone

LONG_LINKEDIN = "https://www.linkedin.com/company/barcelona-supercomputing-center"
CORDIS = "https://cordis.europa.eu/project/id/101202459"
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
    introduction=Introduction(
        logic=Logic(situation="Kosten #x und $y$", approach="Ansatz", goal="Ziel", status="Noch keine Ergebnisse"),
        milestones=[Milestone(date="06/2024", text="Paper veröffentlicht")],
        areas=[Area(title="Simulation", items=["CARLA-Retargeting"])],
        sources=["antrag.pdf, S. 1", CORDIS],
    ),
)


def test_render_sets_all_content_as_plain_text_in_the_bundled_fonts():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second = (page.get_text() for page in pdf)
        links = {link["uri"] for link in pdf[0].get_links()}
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    expected = ("FORSCHUNGSBERICHT · 05/2023 – 04/2026", "PROJEKTE", "PROJEKTLEITUNG", "Professorin", "Prof. Bob")
    assert all(text in first for text in (*expected, "BETEILIGTE INSTITUTIONEN", "Seite 1 von 2"))
    assert all(text in first for text in ("ada@hm.edu", "linkedin.com/in/ada", "linkedin.com/company/barc…"))
    assert links == {"mailto:ada@hm.edu", "https://de.linkedin.com/in/ada/", LONG_LINKEDIN}
    figures = ("PROJEKTEINFÜHRUNG", "PROJEKTLOGIK", "ZEITPLAN", "ARBEITSFELDER", "06/2024", "CARLA-Retargeting")
    assert all(text in second for text in (*figures, "Kosten #x und $y$", "[1] antrag.pdf, S. 1", f"[2] {CORDIS}"))
    assert fonts == {"Carlito-Regular", "Carlito-Bold", "LiberationSerif", "LiberationSerif-Italic"}
