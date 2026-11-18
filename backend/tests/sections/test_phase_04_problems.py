import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview, Person
from report_generator.sections.phase_02_introduction.schemas import Glossary, Introduction, Logic, Step, Term
from report_generator.sections.phase_04_problems import service
from report_generator.sections.phase_04_problems.schemas import Advice, Advices, Problem, Problems, Risk

GUIDE = "https://bast.de/guideline"
SEEN = {GUIDE: {"title": "Data exchange in bridge inspection", "content": "Use one exchange format for all devices."}}
PAPER = (
    "The scanner data cannot be read by the twin. We wrote a converter for the main formats. "
    "Labelled damage images are scarce. Next we will extend the method to 200 bridges."
)
REPORT = Report(
    profile=Profile(),
    overview=Overview(title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge", leads=[Person(name="Ludwig Hoegner")]),
    introduction=Introduction(
        summary="s",
        logic=Logic(problem="Daten bleiben ungenutzt", approach="KI fusioniert Daten", goal="Schäden erkennen"),
        status="s",
        steps=[
            Step(title="Daten erfassen", text="Bilder werden aufgenommen.", technologies=["Drohne"]),
            Step(title="Schäden erkennen", text="KI findet Risse.", technologies=["YOLOv11"]),
        ],
    ),
)
CONTEXT = Context(
    id="c1", title="x", files=[], documents=[Document(name="paper.pdf", pages=[Page(number=3, text=PAPER)])]
)


def problem(title, severity, evidence, status="open", done="", done_quote="", step=2):
    return Problem(
        title=title,
        impact="i",
        severity=severity,
        step=step,
        evidence=evidence,
        status=status,
        reason="r",
        done=done,
        done_quote=done_quote,
    )


def risk(title, severity, basis, step=None):
    return Risk(title=title, impact="i", severity=severity, step=step, basis=basis)


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def test_problems_come_from_the_documents_and_suggestions_from_the_web(monkeypatch):
    def complete(messages, schema, thinking=True):
        [message] = messages
        assert thinking == (schema is not Glossary)
        if schema is Glossary:
            assert "# Terms\nIFC\nSuperGlue\n" in message["content"]
            explained = [Term(term="IFC", explanation="Offenes Format"), Term(term="SuperGlue", explanation="Abgleich")]
            return Glossary(terms=explained)
        assert PAPER in message["content"]
        problems = [
            problem("Wenige Bilder", 3, "Labelled damage images are scarce", status="solved", done="Mehr Fotos"),
            problem(
                "Formate passen nicht",
                9,
                "The scanner data cannot be read by the twin",
                status="partial",
                done="Ein Umwandler übersetzt die Formate.",
                done_quote="We wrote a converter for the main formats",
                step=1,
            ),
            problem("Erfunden", 4, "The drone crashed twice"),
            problem("Schatten stören", 4, "damage images are scarce"),
            problem("Rost und Schmutz", 2, "Labelled damage"),
        ]
        risks = [risk("Viele Brücken", 3, "extend the method to 200 bridges", step=2), risk("Erfunden", 5, "rain")]
        glossary = [Term(term="Zwilling", explanation="e"), Term(term="Umwandler", explanation="e")]
        return Problems(problems=problems, risks=risks, glossary=glossary)

    def research(task, schema, max_searches):
        assert "Ludwig Hoegner" in task
        assert (
            "P1. Formate passen nicht: i Current approach: Ein Umwandler übersetzt die Formate. Still missing: r"
            in task
        )
        assert "P2. Schatten stören: i" in task
        assert "P3. Wenige Bilder: i" in task
        assert "Rost und Schmutz" not in task
        assert "R1. Viele Brücken: i" in task
        advice = [
            Advice(
                key="P1",
                suggestion="Ein Austauschformat nach IFC festlegen.",
                approach="Austauschformat",
                source="BASt",
                url=GUIDE,
            ),
            Advice(
                key="p3",
                suggestion="Bilder anderer Brücken nutzen.",
                approach="SuperGlue",
                url="https://github.com/x",
            ),
            Advice(key="R1", suggestion="Daten schrittweise verarbeiten.", approach="Stapelverarbeitung"),
        ]
        return Advices(advice=advice, glossary=[Term(term="Umwandler", explanation="e2")]), SEEN

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)

    section = service.build(CONTEXT, REPORT)

    first, second, third = section.problems
    assert (first.title, first.severity, first.status, first.affects, first.approach, first.url) == (
        "Formate passen nicht",
        5,
        "partial",
        "Daten erfassen",
        "Austauschformat",
        GUIDE,
    )
    assert second.title == "Schatten stören"
    assert (third.title, third.status, third.done, third.suggestion, third.url) == (
        "Wenige Bilder",
        "open",
        "",
        "Bilder anderer Brücken nutzen.",
        None,
    )
    [only] = section.risks
    assert (only.title, only.affects, only.approach) == ("Viele Brücken", "Schäden erkennen", "Stapelverarbeitung")
    assert [entry.term for entry in section.glossary] == ["Umwandler", "IFC", "SuperGlue"]


def test_problems_skip_the_web_when_the_documents_show_nothing(monkeypatch):
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: Problems())
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("nothing to search for"))

    assert service.build(CONTEXT, REPORT) == Problems()
