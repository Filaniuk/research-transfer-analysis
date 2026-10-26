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
    Step,
    Term,
)
from report_generator.sections.phase_03_relevant_articles.schemas import Article, RelevantArticles

SITE = "https://iv.ee.hm.edu/walk-the-talk/"
DACL = "https://openaccess.thecvf.com/dacl10k"
ARTICLE = Article(
    relevance="very_high",
    title="dacl10k: Benchmark for Bridge Damage",
    year="2024",
    why="Größter offener Datensatz zu Brückenschäden.",
    authors=["J. Flotzinger", "T. Braml"],
    url=DACL,
)
REPORT = Report(
    overview=Overview(
        period="05/2023 – 04/2026",
        title="RISC-V an der Hochschule München",
        subtitle="Evidenzlage über acht Projekte",
        website=SITE,
        kpis=[Kpi(label="Projekte", value="8")],
        leads=[
            Person(
                name="Prof. Ada",
                institution="Hochschule München",
                position="Professorin",
                email="ada@hm.edu",
                linkedin="https://de.linkedin.com/in/ada/",
            ),
            Person(name="Prof. Bob", page="https://hm.edu/kontakte_de/contact_detail_1241.de.html"),
        ],
        institutions=[Institution(name="BSC", description="Supercomputing-Zentrum in Barcelona", email="info@bsc.es")],
    ),
    introduction=Introduction(
        summary="Das Projekt baut eigene Prozessoren.",
        logic=Logic(problem="Kosten #x und $y$", approach="Eigene Kerne", goal="Autonomie"),
        status="Noch keine Ergebnisse.",
        glossary=[Term(term="Eigene Kerne", explanation="Selbst entwickelte Prozessoren")],
        steps=[Step(title="Im Simulator testen", text="Fußgänger laufen im Simulator.", technologies=["CARLA"])],
        outputs=[
            Output(
                label="Fachartikel",
                items=[Item(name="Walk-the-Talk", url="https://github.com/hm/walk-the-talk"), Item(name="HABIT")],
            ),
            Output(label="Prototyp", planned=True, items=[Item(name="Demo")]),
        ],
        beneficiaries=[Beneficiary(group="Autohersteller", benefit="Sicherere Tests")],
    ),
    relevant_articles=RelevantArticles(articles=[ARTICLE]),
)


def test_render_sets_all_content_as_plain_text_in_the_bundled_fonts():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second, third = (page.get_text() for page in pdf)
        article_links = {link["uri"] for link in pdf[2].get_links() if "uri" in link}
        links = {link["uri"] for link in pdf[0].get_links()}
        page_links = {link["uri"] for link in pdf[1].get_links() if "uri" in link}
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    expected = ("FORSCHUNGSBERICHT · 05/2023 – 04/2026", "PROJEKTE", "PROJEKTLEITUNG", "Professorin", "Prof. Bob")
    assert all(text in first for text in (*expected, "BETEILIGTE INSTITUTIONEN", "Seite 1 von 3"))
    contacts = ("ada@hm.edu", "linkedin.com/in/ada", "Profil auf hm.edu ↗", "info@bsc.es", "PROJEKTSEITE")
    assert all(text in first for text in contacts)
    bob = "https://hm.edu/kontakte_de/contact_detail_1241.de.html"
    assert links == {"mailto:ada@hm.edu", "https://de.linkedin.com/in/ada/", bob, "mailto:info@bsc.es", SITE}
    figures = (
        "PROJEKTEINFÜHRUNG",
        "PROJEKTLOGIK",
        "AKTUELLER STAND",
        "2.3 SO GEHT DAS PROJEKT VOR",
        "2.4 WAS DABEI HERAUSKOMMT",
        "GEPLANT",
        "2.5 WER PROFITIERT",
        "Sicherere Tests",
        "Walk-the-Talk",
        "Walk-the-Talk ↗",
        "HABIT",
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
    assert page_links == {"https://github.com/hm/walk-the-talk"}
    relevant_articles = (
        "03",
        "RELEVANTE ARBEITEN",
        "RELEVANZ",
        "SEHR HOCH",
        "dacl10k",
        "2024",
        "J. Flotzinger, T. Braml",
    )
    assert all(text in third for text in relevant_articles)
    assert article_links == {DACL}
    assert fonts == {"Carlito-Regular", "Carlito-Bold", "LiberationSerif", "LiberationSerif-Italic"}
