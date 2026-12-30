import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Concept, Profile
from report_generator.sections.phase_01_overview.schemas import Overview, Person
from report_generator.sections.phase_02_introduction.schemas import Introduction, Item, Logic, Output, Results, Step
from report_generator.sections.phase_03_relevant_articles.schemas import RelevantArticles
from report_generator.sections.phase_04_problems import prompts, service
from report_generator.sections.phase_04_problems import utils as phase_utils
from report_generator.sections.phase_04_problems.schemas import (
    Advice,
    Advices,
    Difficulties,
    Findings,
    Original,
    Problem,
    Problems,
    Remaining,
    Review,
    Risk,
)
from report_generator.sections.schemas import Glossary, Term

GUIDE = "https://bast.de/guideline"
OWN = "https://arxiv.org/html/2401.00001v1"
OTHER = "https://arxiv.org/abs/2410.16864"
SEEN = {
    GUIDE: {"title": "Data exchange in bridge inspection", "content": "Use one exchange format for all devices."},
    OWN: {"title": "CrackSet: Labelled bridge cracks", "content": "Process the images in batches."},
    OTHER: {"title": "Pedestrian motion prediction", "content": "Shadow removal before detection."},
}
PAPER = (
    "The scanner data cannot be read by the twin. We wrote a converter for the main formats. "
    "Labelled damage images are scarce. Next we will extend the method to 200 bridges."
)
DATASET = "https://bridges.example/dataset"
DATASET_PAGE = (
    "No public images of bridge cracks existed. We release 5,000 labelled crack images. "
    "Crack widths were never measured before; we measured every crack. Only daylight images were taken."
)
FINAL = "https://ainspect.example/final-report"
FINAL_PAGE = (
    "Shadows under the bridge still confuse the crack detector. A shade filter removes most shadows. "
    "Labelled damage images are scarce."
)
CLOSING = "https://press.example/closing"
CLOSING_PAGE = "Other cities will need new labels before the twin can be used there."
PAGES = {
    DATASET: DATASET_PAGE,
    GUIDE: "BASt guideline: use one exchange format for all devices.",
    OTHER: "Pedestrian motion prediction, by A. Smith. Shadow removal before detection.",
}
REPORT = Report(
    profile=Profile(),
    overview=Overview(
        title="AInspect2Twin",
        subtitle="KI-Bauwerkszwillinge",
        period="01/2022 – 12/2024",
        leads=[Person(name="Ludwig Hoegner")],
    ),
    introduction=Introduction(
        summary="s",
        logic=Logic(problem="Daten bleiben ungenutzt", approach="KI fusioniert Daten", goal="Schäden erkennen"),
        status="s",
        steps=[
            Step(title="Daten erfassen", text="Bilder werden aufgenommen.", technologies=["Drohne"]),
            Step(title="Schäden erkennen", text="KI findet Risse.", technologies=["YOLOv11"]),
        ],
        outputs=[
            Output(kind="datasets", items=[Item(kind="datasets", name="CrackSet", url=DATASET)]),
            Output(kind="prototypes", items=[Item(kind="prototypes", name="Drohne")]),
        ],
    ),
)
CONTEXT = Context(
    id="c1", title="x", files=[], documents=[Document(name="paper.pdf", pages=[Page(number=3, text=PAPER)])]
)


def problem(title, severity, evidence, status="open", done="", done_quote="", step=2, source="paper.pdf"):
    return Problem(
        title=title,
        impact="i",
        severity=severity,
        step=step,
        evidence=evidence,
        found_in=source,
        status=status,
        reason="r",
        done=done,
        done_quote=done_quote,
    )


def risk(title, severity, basis, step=None):
    return Risk(title=title, impact="i", severity=severity, step=step, basis=basis, found_in="paper.pdf")


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )


def test_problems_come_from_the_sources_and_suggestions_from_the_web(monkeypatch):
    def complete(messages, schema, thinking=True):
        [message] = messages
        if schema is Original:
            return Original(passage="")
        if schema is Review:
            assert "P3. [solved] Keine Rissbilder: i Solved by: Eigene Bilder veröffentlicht." in message["content"]
            assert "P2. [open] Schatten stören: i" in message["content"]
            assert FINAL_PAGE in message["content"]
            assert DATASET_PAGE in message["content"]
            items = [
                Remaining(
                    key="P3", partial=True, reason="Nachtbilder fehlen.", quote="Only daylight images were taken."
                ),
                Remaining(
                    key="p2",
                    partial=True,
                    reason="Tiefe Schatten stören weiter.",
                    done="Ein Filter entfernt die meisten Schatten.",
                    approach="Schattenfilter",
                    quote="A shade filter removes most shadows",
                ),
                Remaining(
                    key="P4", partial=True, reason="x", done="x", quote="We wrote a converter for the main formats"
                ),
                Remaining(key="P6", partial=False, reason="x", quote="Crack widths were never measured before"),
            ]
            return Review(items=items)
        assert schema is Glossary
        assert not thinking
        assert "# Terms\nIFC\nSuperGlue\n" in message["content"]
        explained = [Term(term="IFC", explanation="Offenes Format"), Term(term="SuperGlue", explanation="Abgleich")]
        return Glossary(terms=explained)

    def difficulties(task):
        assert prompts.PAST_RISKS in task
        assert "- Formate passen nicht: i" in task
        risks = [
            risk("Viele Brücken", 3, "extend the method to 200 bridges", step=2),
            risk("Erfunden", 5, "rain"),
            risk("Schatten bleiben", 4, "Shadows under the bridge still confuse the crack detector."),
            risk("Rost später", 2, "Labelled damage"),
            risk("Andere Städte", 2, "Other cities will need new labels"),
            risk("Kleine Gefahr", 1, "Next we will extend the method"),
        ]
        return Difficulties(risks=risks), {CLOSING: {"content": CLOSING_PAGE}}

    def found(task):
        assert PAPER in task
        assert f"# Page: {DATASET}\n{DATASET_PAGE}" in task
        assert "# Results of the project\n- datasets: CrackSet\n- prototypes: Drohne\n" in task
        assert prompts.PAST in task
        problems = [
            problem(
                "Wenige Bilder",
                3,
                "Labelled damage images are scarce",
                status="solved",
                done="Mehr Fotos",
                step=None,
                source=FINAL,
            ),
            problem(
                "Formate passen nicht",
                9,
                "„The scanner data … read by the twin.“ (paper.pdf, S. 3)",
                status="partial",
                done="Ein Umwandler übersetzt die Formate.",
                done_quote="We wrote a converter... main formats",
                step=1,
            ),
            problem("Zusammengesetzt", 4, "The scanner data … crack images", step=1),
            problem(
                "Keine Rissbilder",
                4,
                "No public images of bridge cracks existed",
                status="solved",
                done="Eigene Bilder veröffentlicht.",
                done_quote="We release 5,000 labelled crack images",
                source=DATASET,
            ),
            problem("Erfunden", 4, "The drone crashed twice"),
            problem("Schatten stören", 4, "Shadows under the bridge still confuse", source="https://wrong.example"),
            problem("Rost und Schmutz", 2, "Labelled damage"),
            problem(
                "Scanner",
                2,
                "The scanner data cannot be read",
                status="partial",
                done="Alte Scanner angebunden.",
                done_quote="We connected the old scanners",
                step=None,
            ),
            problem("Konverter", 1, "We wrote a converter", step=None),
            problem(
                "Keine Labels",
                1,
                "We release 5,000 labelled crack images",
                status="solved",
                done="Bilder beschriftet.",
                done_quote="We release 5,000 labelled crack images",
                step=1,
                source=DATASET,
            ),
            problem(
                "Keine Rissbreiten",
                1,
                "Crack widths were never measured before",
                status="solved",
                done="Jeden Riss vermessen.",
                done_quote="we measured every crack",
                step=1,
                source=DATASET,
            ),
        ]
        glossary = [Term(term="Zwilling", explanation="e"), Term(term="Umwandler", explanation="e")]
        return Findings(problems=problems, glossary=glossary), {FINAL: {"content": FINAL_PAGE}}

    def research(task, schema, max_searches):
        if schema is Findings:
            return found(task)
        if schema is Difficulties:
            return difficulties(task)
        assert "Ludwig Hoegner" in task
        assert (
            "P1. Formate passen nicht: i Current approach: Ein Umwandler übersetzt die Formate. Still missing: r"
            in task
        )
        assert (
            "P2. Schatten stören: i Current approach: Ein Filter entfernt die meisten Schatten. "
            "Still missing: Tiefe Schatten stören weiter." in task
        )
        assert (
            "P3. Keine Rissbilder: i Current approach: Eigene Bilder veröffentlicht. "
            "Still missing: Nachtbilder fehlen." in task
        )
        assert "P4. Wenige Bilder: i\n" in task
        assert "Keine Labels" not in task
        assert "Rost und Schmutz" in task
        assert "R1. Viele Brücken: i\nR2. Andere Städte: i\nR3. Kleine Gefahr: i" in task
        advice = [
            Advice(
                key="P1",
                suggestion="Ein Austauschformat nach IFC festlegen.",
                approach="Austauschformat",
                source="BASt",
                url=GUIDE,
            ),
            Advice(
                key="p4",
                suggestion="Bilder anderer Brücken nutzen.",
                approach="SuperGlue",
                url="https://github.com/x",
            ),
            Advice(key="P3", suggestion="Mehr Bilder.", approach="Mehr"),
            Advice(
                key="P2",
                suggestion="Schatten vorher ausgleichen.",
                approach="Schattenausgleich",
                source="Kocabas et al. 2024",
                url=OTHER,
            ),
            Advice(
                key="R1",
                suggestion="Daten schrittweise verarbeiten.",
                approach="Stapelverarbeitung",
                source="Hoegner et al. 2024",
                url=OWN,
            ),
            Advice(key="R2", suggestion="Beschriftungen je Stadt sammeln.", approach="Stadtweise Beschriftung"),
        ]
        return Advices(advice=advice, glossary=[Term(term="Umwandler", explanation="e2")]), SEEN

    read = []
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", lambda url: read.append(url) or PAGES[url])

    section = service.build(CONTEXT, REPORT)

    assert sorted(read) == sorted([DATASET, GUIDE, OTHER])
    assert [it.title for it in section.problems] == [
        "Formate passen nicht",
        "Schatten stören",
        "Keine Rissbilder",
        "Wenige Bilder",
        "Scanner",
        "Rost und Schmutz",
        "Keine Rissbreiten",
        "Keine Labels",
    ]
    first, second, third, fourth, fifth, _, sixth, seventh = section.problems
    assert [(it.status, it.reason, it.done) for it in (fourth, fifth)] == [("open", "", ""), ("open", "r", "")]
    assert (first.title, first.severity, first.status, first.affects, first.approach, first.url, first.origin) == (
        "Formate passen nicht",
        5,
        "partial",
        "Daten erfassen",
        "Austauschformat",
        GUIDE,
        "paper.pdf",
    )
    assert (second.status, second.done, second.done_quote, second.origin, second.suggestion, second.url) == (
        "partial",
        "Ein Filter entfernt die meisten Schatten.",
        "A shade filter removes most shadows",
        FINAL,
        "Schatten vorher ausgleichen.",
        None,
    )
    assert (third.status, third.done, third.reason, third.origin, third.suggestion) == (
        "partial",
        "Eigene Bilder veröffentlicht.",
        "Nachtbilder fehlen.",
        DATASET,
        "Mehr Bilder.",
    )
    assert (fourth.title, fourth.status, fourth.done, fourth.suggestion, fourth.url, fourth.origin) == (
        "Wenige Bilder",
        "open",
        "",
        "Bilder anderer Brücken nutzen.",
        None,
        FINAL,
    )
    assert [(it.status, it.origin, it.suggestion) for it in (sixth, seventh)] == [("solved", DATASET, "")] * 2
    first_risk, second_risk = section.risks
    assert (first_risk.title, first_risk.affects, first_risk.approach, first_risk.origin, first_risk.url) == (
        "Viele Brücken",
        "Schäden erkennen",
        "Stapelverarbeitung",
        "paper.pdf",
        None,
    )
    assert (second_risk.title, second_risk.origin) == ("Andere Städte", CLOSING)
    assert [entry.term for entry in section.glossary] == ["Umwandler", "IFC", "SuperGlue"]


def test_at_most_thirteen_problems_and_four_risks_are_kept():
    texts = {f"source{n}.pdf": utils.plain(f"Obstacle number {n} slowed the work.") for n in range(15)}
    problems = [
        problem(f"Problem {n}", 3, f"Obstacle number {n} slowed the work.", step=n % 4 + 1, source=f"source{n}.pdf")
        for n in range(15)
    ]
    risks = [risk(f"Risk {n}", 3, f"Obstacle number {n} slowed the work.") for n in range(6)]
    for it in risks:
        it.found_in = "source0.pdf"
    steps = ["a", "b", "c", "d"]

    assert len(phase_utils.grounded_problems(problems, texts, steps)) == 13
    assert len(phase_utils.grounded_risks(risks, texts, steps, [])) == 4


def test_problems_skip_the_review_and_advice_when_the_sources_show_nothing(monkeypatch):
    asked = []

    def research(task, schema, max_searches):
        assert schema in (Findings, Difficulties), "nothing to search a solution for"
        asked.append(schema)
        return schema(), {}

    monkeypatch.setattr(service.llm, "complete", lambda *args, **kwargs: pytest.fail("no model call without research"))
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", lambda url: "")

    assert service.build(CONTEXT, REPORT) == Problems()
    assert asked == [Findings, Findings, Difficulties]


@pytest.mark.parametrize(
    "schema", [Concept, Findings, Difficulties, Review, Advices, Results, Introduction, RelevantArticles]
)
def test_the_model_must_fill_in_every_field_it_is_asked_for(schema):
    fields = schema.model_json_schema()

    assert set(fields["required"]) == set(fields["properties"])


def test_a_problem_the_review_finds_to_have_the_cause_of_an_earlier_one_is_dropped():
    first, second, third = (
        problem(title, 4, "e") for title in ("Keine Hardware-Synchronisation", "Synchronisation nur danach", "Schatten")
    )
    items = [
        Remaining(key="P2", partial=False, same_as="p1"),
        Remaining(key="P1", partial=False, same_as="P3"),
        Remaining(key="P3", partial=False, same_as="P3"),
    ]

    assert phase_utils.merged([first, second, third], items) == [first, third]


def test_problems_without_a_word_in_common_are_not_merged():
    slow, short, exact = (
        problem(title, 4, "e") for title in ("Rechnung zu langsam", "Kurze Beobachtung", "Unklare Genauigkeit")
    )
    slow.reason = "Die Genauigkeit des Netzes ist offen."
    items = [Remaining(key=key, partial=False, same_as="P1") for key in ("P2", "P3")]

    assert phase_utils.merged([slow, short, exact], items) == [slow, short]


def test_a_reason_that_only_repeats_the_solution_is_left_out():
    done = "Ein Netz ersetzt die langsame Strömungsrechnung."
    same = problem("A", 3, "e", status="partial", done=done)
    same.reason = done
    close = same.model_copy(update={"reason": "Ein Netz ersetzt die Strömungsrechnung bereits."})
    other = same.model_copy(update={"reason": "Die Genauigkeit in großen Räumen ist offen."})
    unsolved = problem("B", 3, "e")

    section = service.tidy(Problems(problems=[same, close, other, unsolved]), "T")

    assert [it.reason for it in section.problems] == ["", "", "Die Genauigkeit in großen Räumen ist offen.", "r"]


def test_the_review_sees_what_is_still_open_of_a_problem():
    half = problem("Rechnung zu langsam", 3, "e", status="partial", done="Ein Netz rechnet schneller")
    half.reason = "Ob es genau genug ist"

    assert phase_utils.under_review(("P1", half)).endswith("Still open: Ob es genau genug ist")


@pytest.mark.parametrize(
    ("source", "url", "credited"),
    [
        (
            f"Ke & Kanade 2003. Robust Ego-Motion Estimation. {OTHER}",
            None,
            "Ke & Kanade 2003. Robust Ego-Motion Estimation.",
        ),
        ("Meiser et al. 2022 (arXiv)", OTHER, "Meiser et al. 2022"),
        ("BMV law", OTHER, "arxiv.org"),
    ],
)
def test_advice_names_its_source_without_link_or_note_and_without_a_year_its_site(source, url, credited):
    entry = problem("Kamera bewegt sich", 3, "e")
    advice = Advice(key="P1", suggestion="Prüfen.", approach="Prüfung", source=source, url=url)

    phase_utils.advise({"P1": entry}, [advice], {OTHER: {"title": "Paper", "content": "c"}}, [])

    assert (entry.source, entry.url) == (credited, OTHER)


def test_advice_keeps_a_link_that_only_shares_a_word_with_an_own_result():
    page = "https://proceedings.example/muratore18a.html"
    entry = problem("Simulation weicht ab", 3, "e")
    advice = Advice(key="P1", suggestion="Variieren.", approach="Variation", source="Muratore et al. 2018", url=page)
    title = "Domain Randomization for Simulation-Based Policy Optimization"

    phase_utils.advise({"P1": entry}, [advice], {page: {"title": title, "content": "c"}}, ["VR-Simulation", "HABIT"])

    assert entry.url == page


def test_a_link_stays_when_its_page_names_the_authors():
    entry = problem("Kamera bewegt sich", 3, "e")
    entry.source, entry.url = "Schnider et al. 2023", "https://workshop.example/flow.pdf"

    phase_utils.credited([entry], {entry.url: "Neuromorphic Optical Flow. Yannick Schnider1,2, Luca Benini2"})

    assert entry.url == "https://workshop.example/flow.pdf"


def test_a_translated_quote_is_replaced_by_the_original_passage(monkeypatch):
    asked = []

    def complete(messages, schema, thinking=True):
        [message] = messages
        assert schema is Original
        asked.append(message["content"])
        return Original(passage="A shade filter removes most shadows.")

    monkeypatch.setattr(service.llm, "complete", complete)
    translated = problem("Schatten", 3, "Ein Schattenfilter entfernt die meisten Schatten.", source=FINAL)
    found = problem("Scanner", 3, "The scanner data cannot be read", source="paper.pdf")
    unknown = risk("Regen", 3, "Regen stört die Kamera.")
    unknown.found_in = "https://nowhere.example"

    service.originals([translated, found, unknown], {FINAL: FINAL_PAGE, "paper.pdf": PAPER})

    [question] = asked
    assert "Ein Schattenfilter entfernt die meisten Schatten." in question
    assert FINAL_PAGE in question
    assert translated.evidence == "A shade filter removes most shadows."
    assert (found.evidence, unknown.basis) == ("The scanner data cannot be read", "Regen stört die Kamera.")
