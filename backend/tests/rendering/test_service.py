import pymupdf

from report_generator.rendering.service import render
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person
from report_generator.sections.phase_02_introduction.schemas import (
    Beneficiary,
    Introduction,
    Item,
    Logic,
    Output,
    Start,
    Step,
    Term,
)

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
    introduction=Introduction(
        summary="Das Projekt baut eigene Prozessoren.",
        logic=Logic(problem="Kosten #x und $y$", approach="Eigene Kerne", goal="Autonomie"),
        status="Noch keine Ergebnisse.",
        glossary=[Term(term="Eigene Kerne", explanation="Selbst entwickelte Prozessoren")],
        starts=[Start(date="06/2024", project="Walk-the-Talk", quote="Start im Juni 2024")],
        steps=[Step(title="Im Simulator testen", text="Fußgänger laufen im Simulator.", technologies=["CARLA"])],
        outputs=[
            Output(
                label="Fachartikel",
                items=[Item(name="Walk-the-Talk", url="https://github.com/hm/walk-the-talk"), Item(name="HABIT")],
            ),
            Output(label="Prototyp", planned=True, items=[Item(name="Demo")]),
        ],
        website="https://iv.ee.hm.edu/walk-the-talk/",
        beneficiaries=[Beneficiary(group="Autohersteller", benefit="Sicherere Tests")],
    ),
)


def test_render_sets_all_content_as_plain_text_in_the_bundled_fonts():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second = (page.get_text() for page in pdf)
        links = {link["uri"] for link in pdf[0].get_links()}
        page_links = {link["uri"] for link in pdf[1].get_links() if "uri" in link}
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    expected = ("FORSCHUNGSBERICHT · 05/2023 – 04/2026", "PROJEKTE", "PROJEKTLEITUNG", "Professorin", "Prof. Bob")
    assert all(text in first for text in (*expected, "BETEILIGTE INSTITUTIONEN", "Seite 1 von 2"))
    assert all(text in first for text in ("ada@hm.edu", "linkedin.com/in/ada", "linkedin.com/company/barc…"))
    assert links == {"mailto:ada@hm.edu", "https://de.linkedin.com/in/ada/", LONG_LINKEDIN}
    figures = (
        "PROJEKTEINFÜHRUNG",
        "PROJEKTLOGIK",
        "AKTUELLER STAND",
        "2.3 SO GEHT DAS PROJEKT VOR",
        "2.4 WAS DABEI HERAUSKOMMT",
        "GEPLANT",
        "2.5 WER PROFITIERT",
        "Sicherere Tests",
        "06/2024",
        "Walk-the-Talk",
        "ENDE",
        "Walk-the-Talk ↗",
        "HABIT",
        "PROJEKTSEITE",
        "iv.ee.hm.edu/walk-the-talk",
        "Im Simulator testen",
        "CARLA",
    )
    assert all(
        text in second
        for text in (
            *figures,
            "Das Projekt baut",
            "Kosten #x und $y$",
            "Noch keine Ergebnisse.",
            "Selbst entwickelte Prozessoren",
        )
    )
    assert page_links == {"https://github.com/hm/walk-the-talk", "https://iv.ee.hm.edu/walk-the-talk/"}
    assert fonts == {"Carlito-Regular", "Carlito-Bold", "LiberationSerif", "LiberationSerif-Italic"}
