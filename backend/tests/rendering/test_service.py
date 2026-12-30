import pymupdf

from report_generator.rendering.service import render
from report_generator.report.schemas import Report
from report_generator.sections import logos
from report_generator.sections.phase_01_overview.schemas import Institution, Kpi, Overview, Person
from report_generator.sections.phase_02_introduction.schemas import (
    Beneficiary,
    Introduction,
    Item,
    Logic,
    Output,
    Step,
)
from report_generator.sections.phase_03_relevant_articles.schemas import Article, RelevantArticles
from report_generator.sections.phase_04_problems.schemas import Problem, Problems, Risk
from report_generator.sections.phase_05_business_models.schemas import (
    Asset,
    Bullet,
    BusinessModels,
    Category,
    Model,
    Rationale,
)
from report_generator.sections.phase_06_competition.schemas import Check, Competition, Competitor, Feature
from report_generator.sections.phase_07_market_path.schemas import Entry, Here, MarketPath
from report_generator.sections.schemas import Term

SITE = "https://iv.ee.hm.edu/walk-the-talk/"
DACL = "https://openaccess.thecvf.com/dacl10k"
SIFIVE = "https://www.sifive.com/cores"
CODASIP = "https://codasip.com/"
INFINEON = "https://www.infineon.com/"
IESE = "https://www.iese.fraunhofer.de/"
FUND = "https://fund.example/"
LOGO = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 64, 64), False)
LOGO.set_rect(LOGO.irect, (40, 120, 200))
ARTICLE = Article(
    relevance="very_high",
    title="dacl10k: Benchmark for Bridge Damage",
    year="2024",
    why="Größter offener Datensatz zu Brückenschäden.",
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
            Person(name="Prof. Ada", institution="Hochschule München", position="Professorin", email="ada@hm.edu"),
            Person(name="Prof. Bob", page="https://hm.edu/kontakte_de/contact_detail_1241.de.html"),
        ],
        institutions=[Institution(name="BSC", email="info@bsc.es")],
        partners=["Firma Eins", "Firma Zwei"],
    ),
    introduction=Introduction(
        summary="Das Projekt baut eigene Prozessoren.",
        logic=Logic(problem="Kosten #x und $y$", approach="Eigene Kerne", goal="Autonomie"),
        status="Noch keine Ergebnisse.",
        glossary=[Term(term="Eigene Kerne", explanation="Selbst entwickelte Prozessoren")],
        steps=[Step(title="Im Simulator testen", text="Fußgänger laufen im Simulator.", technologies=["CARLA"])],
        outputs=[
            Output(
                kind="publications",
                items=[
                    Item(kind="publications", name="Walk-the-Talk", url="https://github.com/hm/walk-the-talk"),
                    Item(kind="publications", name="HABIT", year="2025"),
                ],
            ),
            Output(
                kind="prototypes", items=[Item(kind="prototypes", name="Demo", about="Erster Aufbau", planned=True)]
            ),
        ],
        beneficiaries=[
            Beneficiary(kind="government", group="Kommunen", benefits=["Bessere Planung"]),
            Beneficiary(kind="organizations", group="Autohersteller", benefits=["Sicherere Tests", "Weniger Kosten"]),
        ],
    ),
    relevant_articles=RelevantArticles(articles=[ARTICLE]),
    problems=Problems(
        problems=[
            Problem(
                title="Formate passen nicht zusammen",
                impact="Messdaten erreichen das Modell nicht vollständig.",
                severity=5,
                evidence="e",
                status="partial",
                reason="Zwei Gerätetypen fehlen noch.",
                done="Ein Umwandler übersetzt die wichtigsten Formate.",
                done_quote="d",
                approach="Adapter für Datenformate",
                suggestion="Ein gemeinsames Austauschformat für alle Geräte festlegen.",
                source="BASt 2023",
                url=DACL,
                origin="https://ainspect.example/final-report",
            ),
            Problem(
                title="Wenige Bilder",
                impact="i",
                severity=2,
                evidence="e",
                status="solved",
                reason="r",
                done="d",
                origin="paper.pdf",
            ),
        ],
        risks=[
            Risk(
                title="Mehr Brücken, mehr Daten",
                impact="Die Auswertung wird langsam.",
                severity=3,
                step=1,
                affects="Im Simulator testen",
                basis="b",
                suggestion="Daten schrittweise verarbeiten.",
                approach="Stapelverarbeitung",
            )
        ],
    ),
    business_models=BusinessModels(
        asset=Asset(
            name="Offene Prozessorkerne",
            product="Geprüfte Prozessorkerne zum Einbau in eigene Chips",
            solution="Erspart Herstellern teure Lizenzen für Prozessorkerne",
            quote="q",
            access="open",
        ),
        categories=[Category(name=name) for name in ("Lizenz", "Chipverkauf", "Dienstleistung")],
        models=[
            Model(
                category=3,
                meaning="Kunden erhalten Anpassung und Support für die offenen Kerne.",
                payer="Chiphersteller",
                revenue="Projekte und Support",
                relevance=Rationale(
                    score=3,
                    why="Der Markt für offene Kerne wächst stark.",
                    points=[Bullet(text="Offene Kerne werden stark nachgefragt", quote="q", source=DACL)],
                ),
                scalability=Rationale(score=1, why="Jedes Projekt braucht eigene Leute."),
                fit=Rationale(score=3, why="Offene Kerne brauchen Anpassung."),
                feasibility=Rationale(score=3, why="Nur Schulungsunterlagen sind nötig."),
                entry=Rationale(
                    score=2,
                    why="Ein kleines Team reicht.",
                    points=[Bullet(text="Das Team baute schon Testchips", quote="q", source="paper.pdf")],
                ),
                example_offer="Einrichtung und Schulung für das erste Projekt",
            )
        ],
    ),
    competition=Competition(
        features=[
            Feature(name="Offener Bauplan", meaning="Der Bauplan ist frei.", kind="asset"),
            Feature(name="Support", meaning="Hilfe bei Fragen.", kind="market"),
        ],
        competitors=[
            Competitor(
                name="Codasip",
                url=CODASIP,
                business_model="Kern-Lizenz",
                headquarters="Brno, Tschechien",
                offer="Anpassbare Prozessorkerne mit eigenen Werkzeugen.",
                customers="Chiphersteller",
                region="europe",
                flag="cz",
                logo=logos.wrapped(LOGO.tobytes("png")),
            ),
            Competitor(
                name="SiFive",
                url=SIFIVE,
                business_model="Kern-Lizenz",
                headquarters="San Mateo, USA",
                founded=2015,
                offer="Fertige Prozessorkerne mit Lizenz",
                customers="Chiphersteller",
                checks=[
                    Check(feature=2, quote="Поддержка круглосуточно", translation="Support rund um die Uhr", url=SIFIVE)
                ],
                region="us",
                pages=7,
                flag="us",
            ),
        ],
        project=[Check(feature=1, quote="Alle Kerne sind offen", document="paper.pdf", page=3)],
    ),
    market_path=MarketPath(
        here=Here(
            stage=2, status="Ein erster Aufbau läuft im Labor.", quote="It runs on FPGA.", source="paper.pdf, S. 3"
        ),
        bodies=[
            Entry(
                name="Fraunhofer IESE",
                url=IESE,
                kind="organisation",
                country="DE",
                logo=logos.wrapped(LOGO.tobytes("png")),
                steps=[2, 5],
                does="Hilft bei Proof-of-Concepts für digitale Zwillinge.",
                quote="q",
                source=IESE,
            )
        ],
        investors=[
            Entry(
                name="Wagnisfonds",
                url=FUND,
                kind="investor",
                country="NL",
                steps=[5, 6],
                does="Investiert in Gründungen aus der Forschung.",
                quote="q",
                source=FUND,
            )
        ],
        companies=[
            Entry(
                name="Infineon",
                url=INFINEON,
                kind="company",
                country="DE",
                does="Stellt Testchips für erste Prototypen bereit.",
                quote="q",
                source=INFINEON,
                contact=True,
            )
        ],
    ),
)


def test_render_sets_all_content_as_plain_text_in_the_bundled_fonts():
    with pymupdf.open(stream=render(REPORT)) as pdf:
        first, second, third, fourth, fifth, sixth, table, *rest, reasons, last = (page.get_text() for page in pdf)
        seventh = "".join(rest)
        market_links = {link["uri"] for pdf_page in pdf[7:-2] for link in pdf_page.get_links() if "uri" in link}
        market_areas = [link["from"] for pdf_page in pdf[7:-2] for link in pdf_page.get_links() if "uri" in link]
        reason_links = {link["uri"] for link in pdf[-2].get_links() if "uri" in link}
        competition_links = {link["uri"] for pdf_page in pdf[5:7] for link in pdf_page.get_links() if "uri" in link}
        ticks = [link["page"] for link in pdf[6].get_links() if link["kind"] == pymupdf.LINK_GOTO]
        backs = [link["page"] for link in pdf[-1].get_links() if link["kind"] == pymupdf.LINK_GOTO]
        reason_backs = [link["page"] for link in pdf[-2].get_links() if link["kind"] == pymupdf.LINK_GOTO]
        titles = {
            page: next(line for line in pdf[page].get_text("dict")["blocks"] if "lines" in line) for page in (-2, -1)
        }
        width = pdf[-1].rect.width
        evidence_links = {link["uri"] for link in pdf[-1].get_links() if "uri" in link}
        evidence_page = pdf.page_count - 1
        matrix_images = len(pdf[6].get_images())
        business_links = {link["uri"] for link in pdf[4].get_links() if "uri" in link}
        problem_links = {link["uri"] for link in pdf[3].get_links() if "uri" in link}
        article_links = {link["uri"] for link in pdf[2].get_links() if "uri" in link}
        links = {link["uri"] for link in pdf[0].get_links()}
        page_links = {link["uri"] for link in pdf[1].get_links() if "uri" in link}
        fonts = {font[3].split("+")[-1] for page in pdf for font in page.get_fonts()}

    expected = ("FORSCHUNGSBERICHT · 05/2023 – 04/2026", "PROJEKTE", "PROJEKTLEITUNG", "Professorin", "Prof. Bob")
    assert all(text in first for text in (*expected, "BETEILIGTE INSTITUTIONEN", "Seite 1 von 10"))
    contacts = ("ada@hm.edu", "Profil auf hm.edu ↗", "info@bsc.es", "PROJEKTSEITE")
    assert all(text in first for text in contacts)
    assert all(
        text in first for text in ("BETEILIGTE INSTITUTIONEN · 3", "WEITERE INSTITUTIONEN · 2", "Firma Eins · Firma")
    )
    bob = "https://hm.edu/kontakte_de/contact_detail_1241.de.html"
    assert links == {"mailto:ada@hm.edu", bob, "mailto:info@bsc.es", SITE}
    figures = (
        "PROJEKTEINFÜHRUNG",
        "PROJEKTLOGIK",
        "AKTUELLER STAND",
        "2.3 SO GEHT DAS PROJEKT VOR",
        "2.4 WAS DABEI HERAUSKOMMT",
        "PROTOTYPEN · 1+",
        "Demo – Erster Aufbau (kein Link gefunden)",
        "PUBLIKATIONEN · 2+",
        "2.5 WER PROFITIERT",
        "STAAT",
        "ORGANISATIONEN",
        "Kommunen",
        "Autohersteller",
        "Sicherere Tests",
        "Weniger Kosten",
        "Walk-the-Talk ↗",
        "HABIT (kein Link gefunden)",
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
    assert "GEPLANT" not in second
    relevant_articles = (
        "03",
        "RELEVANTE ARBEITEN",
        "RELEVANZ",
        "SEHR HOCH",
        "dacl10k",
        "2024",
    )
    assert all(text in third for text in relevant_articles)
    assert article_links == {DACL}
    problems = (
        "04",
        "PROBLEME UND LÖSUNGEN",
        "4.1 PROBLEME IM PROJEKT",
        "TEILWEISE GELÖST",
        "Zwei Gerätetypen fehlen noch.",
        "ANSATZ",
        "LÖSUNG",
        "Formate passen nicht zusammen",
        "Adapter für Datenformate",
        "BASt 2023 ↗",
        "Quelle: ainspect.example ↗",
        "Quelle: paper.pdf",
        "4.2 MÖGLICHE SCHWIERIGKEITEN",
        "BETRIFFT: IM SIMULATOR TESTEN",
        "VORBEUGEN",
        "Stapelverarbeitung",
    )
    assert all(text in fourth for text in problems)
    assert problem_links == {DACL, "https://ainspect.example/final-report"}
    business = (
        "05",
        "TRANSFER-GESCHÄFTSMODELL",
        "KERNASSET",
        "OPEN SOURCE",
        "PRODUKT",
        "PROBLEMLÖSUNG",
        "5.1 WIE WIRD DAMIT GELD VERDIENT?",
        "Chipverkauf",
        "Chiphersteller",
        "RELEVANZ",
        "SKALIERBARKEIT",
        "UMSETZBARKEIT",
        "5.2 BEWERTUNG",
        "Kunden erhalten Anpassung und Support für die offenen Kerne.",
        "Beispielangebot: Einrichtung und Schulung",
    )
    assert all(text in fifth for text in business)
    hidden = ("Einschätzung", "BELEGE ZUR BEWERTUNG", "Der Markt für offene Kerne wächst stark.")
    assert not any(text in fifth for text in (*hidden, "EMPFEHLUNG", "FAZIT", "/21", "POTENZIAL", "WETTBEWERB"))
    assert business_links == set()
    evidence_of_scores = (
        "BELEGE ZUR BEWERTUNG",
        "(Begründung des Modells)",
        "zur Bewertung ↑",
        "Der Markt für offene Kerne wächst stark.",
        "– Offene Kerne werden stark nachgefragt",
        "openaccess.thecvf.com ↗",
        "– Das Team baute schon Testchips",
        "paper.pdf",
        "keine Belege gefunden",
    )
    assert all(text in reasons for text in evidence_of_scores)
    assert reason_links == {DACL}
    assert reason_backs == [4]
    competition = (
        "06",
        "WETTBEWERB",
        "6.1 WER BIETET ÄHNLICHES AN",
        "Europa (1)",
        "Codasip ↗",
        "Brno, Tschechien",
        "USA (1)",
        "SiFive ↗",
        "KERN-LIZENZ",
        "SEIT 2015",
        "KUNDEN Chiphersteller",
    )
    assert all(text in sixth for text in competition)
    assert not any(text in sixth for text in ("OPTION", "STÄRKE", "Preis"))
    matrix = (
        "6.2 FUNKTIONEN IM VERGLEICH",
        "Leistung",
        "KERN DES PROJEKTS",
        "WEITERE LEISTUNGEN AM MARKT",
        "Offener Bauplan\nDer Bauplan ist frei.",
        "Support\nHilfe bei Fragen.",
        "Dieses",
        "Codasip ↗",
        "durch eine Quelle belegt",
        "keine Angabe gefunden",
    )
    assert all(text in table for text in matrix)
    assert "6.2" not in sixth
    assert not any(text in table for text in ("6.3", "BELEGE", "Alle Kerne sind offen", "paper.pdf", "angeboten"))
    assert competition_links == {CODASIP, SIFIVE}
    assert matrix_images == 1
    assert ticks == [evidence_page] * 2
    evidence = ("BELEGE ZUR TABELLE", "(Websuche und Projektdokumente)", "zur Tabelle ↑", "Dieses Projekt")
    assert all(text in last for text in (*evidence, "„Alle Kerne sind offen“", "paper.pdf, Seite 3", "SiFive"))
    assert all(text in last for text in ("„Support rund um die Uhr“", "Offener Bauplan"))
    assert not any(text in last for text in ("Dieses Projekt ↑", "SiFive ↑", "Поддержка", "Codasip"))
    assert backs == [6]
    for block in titles.values():
        left, _, right, _ = block["bbox"]
        assert abs((left + right) / 2 - width / 2) < 5
    assert evidence_links == {SIFIVE}
    path = (
        "07",
        "WEG IN DEN MARKT",
        "7.1 BEREITS BETEILIGT",
        "7.2 VON DER FORSCHUNG ZUM MARKT",
        "Rechte und Reife klären",
        "Technik prüfen und vorführen",
        "AKTUELLER STAND",
        "Ein erster Aufbau läuft im Labor.",
        "Quelle: paper.pdf, S. 3",
        "Die Symbole zeigen die Schritte oben",
        "7.3 ÖFFENTLICHE FÖRDERER UND PROGRAMME",
        "ORGANISATION",
        "ANGEBOT",
        "SCHRITTE",
        "Fraunhofer IESE ↗",
        "ORGANISATION · DE",
        "7.4 PRIVATE GELDGEBER",
        "Wagnisfonds ↗",
        "GELDGEBER · NL",
        "7.5 UNTERNEHMEN, DIE DAS PRODUKT POTENZIELL NUTZEN WÜRDEN",
        "WAS DAS UNTERNEHMEN TUT",
        "Infineon ↗",
        "UNTERNEHMEN · DE",
        "Stellt Testchips für erste Prototypen bereit.",
        "Verkauf und Wachstum",
        "BEREITS IM KONTAKT",
    )
    assert all(text in seventh for text in path)
    assert seventh.count("BEREITS IM KONTAKT") == 1
    assert not any(
        text in seventh
        for text in ("BELEG", "It runs on FPGA", "HIER STEHT", "WER GEBRAUCHT", "GELD UND FÖRDERUNG", "BESCHRIEBEN")
    )
    assert {IESE, FUND, INFINEON} <= market_links
    assert all(area.width > 100 and area.height > 20 for area in market_areas)
    assert fonts == {"Carlito-Regular", "Carlito-Bold", "LiberationSerif", "LiberationSerif-Italic"}


def test_a_project_on_no_step_shows_its_state_above_the_steps():
    path = REPORT.market_path.model_copy(update={"here": Here(status="Das Projekt läuft seit Mai.")})

    with pymupdf.open(stream=render(Report(overview=REPORT.overview, market_path=path)), filetype="pdf") as pdf:
        text = "".join(page.get_text() for page in pdf)

    assert text.index("AKTUELLER STAND") < text.index("Das Projekt läuft seit Mai.") < text.index("Rechte und Reife")
    assert "Quelle" not in text


def test_an_introduction_without_results_says_none_were_found():
    introduction = REPORT.introduction.model_copy(update={"outputs": []})
    report = Report(overview=REPORT.overview, introduction=introduction)

    with pymupdf.open(stream=render(report), filetype="pdf") as pdf:
        second = pdf[1].get_text()

    assert "2.4 WAS DABEI HERAUSKOMMT" in second
    assert "Keine veröffentlichten Ergebnisse gefunden." in second


def competition_pages(count: int, rows: int = 4) -> list[str]:
    """The page texts of a report with only a competition section."""
    competitors = [
        Competitor(name=f"Firma {n}", url=f"https://firma{n}.example", offer=f"Angebot {n}.", region="europe")
        for n in range(1, count + 1)
    ]
    meaning = "Findet verborgene Schäden am Bauwerk auf Wärmebildern"
    features = [Feature(name=f"Leistung {n}", meaning=meaning, kind="market") for n in range(1, rows + 1)]
    report = Report(
        overview=Overview(title="T", subtitle="s"),
        competition=Competition(features=features, competitors=competitors),
    )
    with pymupdf.open(stream=render(report), filetype="pdf") as pdf:
        return [page.get_text() for page in pdf]


def test_the_feature_table_has_a_page_of_its_own_and_is_never_split():
    for count, rows in ((2, 4), (9, 4), (12, 15)):
        texts = competition_pages(count, rows)
        table = next(number for number, text in enumerate(texts) if "6.2 FUNKTIONEN IM VERGLEICH" in text)

        assert f"Angebot {count}." in texts[table - 1]
        assert all(f"Firma{n}↗" in "".join(texts[table].split()) for n in range(1, count + 1))
        assert f"Leistung {rows}\n" in texts[table]
        assert "keine Angabe gefunden" in texts[table]


def test_every_narrow_problem_tile_shows_its_title():
    titles = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta"]
    problems = [
        Problem(title=title, impact="i", severity=severity, evidence="e", status="partial", reason="r")
        for title, severity in zip(titles, [5, 5, 4, 4, 3, 3, 3])
    ]
    risks = [
        Risk(title=f"Schwierigkeit {mark}", impact="i", severity=severity, basis="b")
        for mark, severity in zip("ABCD", [4, 3, 4, 3])
    ]
    report = Report(overview=Overview(title="T", subtitle="s"), problems=Problems(problems=problems, risks=risks))

    with pymupdf.open(stream=render(report), filetype="pdf") as pdf:
        text = "".join(page.get_text() for page in pdf)

    assert {title: text.count(title) for title in titles} == dict.fromkeys(titles, 2)


LONG_FILE = "13_An_Overview_of_Critical_Architectural_and_Systemic_Considerations_for_Modern_RISC-V_Development.pdf"
LONG_TITLES = [
    "Mangelnde Software-Ökosystem-Reife im Hochleistungsrechnen",
    "Fehlende Erfahrung bei fortgeschrittenen Fertigungsknoten",
    "Fragmentierte Vektorerweiterungen in der Hardware",
    "Stille Datenkorruption in KI-Beschleunigern",
    "Skalierung der formalen Verifikation bei Chiplet-Kombinationen",
    "Unsichere Chiplet-Lieferketten und Angriffsflächen",
    "Speicherdurchsatz begrenzt KI-Inferenz auf RISC-V",
    "Komplexität der Simulation beschleunigerreicher Systeme",
    "Portabilität bei dünnbesetzten Tensor-Berechnungen",
]


def test_a_long_source_name_stays_in_its_column_and_every_tile_shows_its_whole_title():
    problems = [
        Problem(title=title, impact="i", severity=3, evidence="e", status="open", reason="r", origin=LONG_FILE)
        for title in LONG_TITLES
    ]
    risks = [Risk(title=f"Compiler-Optimierungslücken {n}", impact="i", severity=3, basis="b") for n in range(4)]
    report = REPORT.model_copy(update={"problems": Problems(problems=problems, risks=risks)})

    with pymupdf.open(stream=render(report)) as pdf:
        page = next(it for it in pdf if "PROBLEME UND LÖSUNGEN" in it.get_text())
        parts = [word for word in page.get_text("words") if word[4].startswith(("Quelle", "13_", "Architectural"))]
        column = next(word[0] for word in page.get_text("words") if word[4] == "OFFEN")
        legend = next(word[1] for word in page.get_text("words") if word[4] == "offen")
        tiles = page.get_text("text", clip=pymupdf.Rect(0, 0, page.rect.width, legend)).replace("­", "")

    assert len(parts) > 2
    assert all(word[2] < column for word in parts)
    letters = "".join(tiles.replace("-\n", "").replace("-", "").split())
    assert [it for it in LONG_TITLES if "".join(it.replace("-", "").split()) not in letters] == []


def test_a_company_row_never_breaks_across_pages():
    companies = [
        Entry(
            name=f"Ferrovie dello Stato Italiane {n}",
            url=f"https://firma{n}.example/",
            kind="company",
            country="IT",
            does=f"Wartet das Netz Nummer {n} mit über 16.700 Kilometern Gleisen und vielen Brücken.",
            quote="q",
            source=f"https://firma{n}.example/",
        )
        for n in range(1, 31)
    ]
    report = Report(overview=Overview(title="T", subtitle="s"), market_path=MarketPath(companies=companies))

    with pymupdf.open(stream=render(report), filetype="pdf") as pdf:
        pages = [" ".join(page.get_text().split()) for page in pdf]

    for n in range(1, 31):
        assert any(f"Italiane {n} " in page and f"Nummer {n} mit" in page for page in pages), n
