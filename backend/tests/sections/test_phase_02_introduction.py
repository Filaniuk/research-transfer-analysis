import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview.schemas import Kpi, Overview
from report_generator.sections.phase_02_introduction import service
from report_generator.sections.phase_02_introduction.schemas import (
    Beneficiary,
    Introduction,
    Item,
    Logic,
    Output,
    Results,
    Step,
    Term,
)

DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text="DARE stärkt Europas Autonomie ab 2024")])]
OVERVIEW = Overview(
    title="DARE",
    subtitle="RISC-V für Supercomputing",
    period="03/2024 – 02/2030",
    kpis=[Kpi(label="Partner", value="38")],
)
REPO = "https://github.com/dare-riscv/cores"
LOGIC = Logic(problem="P", approach="A", goal="Z")
FACT = Fact(
    topic="outputs",
    value="WayMoCo",
    source="https://dare-riscv.eu",
    quote="WayMoCo erschien 2025. RissNet ist unsere Software.",
)
PROFILE = Profile(website="https://dare-riscv.eu", facts=[FACT])


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    """Offline stand-in for the model's rewrite: the first words that fit."""
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def test_introduction_is_cut_to_the_short_values_the_page_needs(monkeypatch):
    budgets = {}

    def research(task, schema, max_searches):
        budgets[schema] = max_searches
        assert "DARE stärkt Europas Autonomie" in task
        assert "duration 03/2024 – 02/2030" in task
        assert "# Project fact sheet\nDocuments:" in task
        if schema is Results:
            papers = [
                Item(name="Cores Paper", url="https://invented.example/paper", year="2025"),
                Item(name="DARE Cores", url=REPO + "/", year="2025"),
                Item(name="Vektorkerne", year="2024"),
                Item(name="DARE Cores", year="2025"),
                Item(name="DACL10k", year="2023"),
                Item(name="Vektorkerne Demo"),
                Item(name="WayMoCo", year="2025"),
                Item(name="RissNet"),
            ]
            outputs = [
                Output(label="Fachartikel", items=papers),
                Output(label="Patente", items=[Item(name="Patent X")]),
                Output(label="Chips", planned=True, items=[Item(name="DARE Cores")]),
            ]
            seen = {REPO: {"content": "Fachartikel: DARE Cores und Vektorkerne Demo. DACL10k genutzt. Start 09/2025"}}
            return schema(outputs=outputs), seen
        assert "Partner 38" in task
        introduction = Introduction(
            summary="DARE baut europäische Prozessoren.",
            logic=Logic(
                problem="Europa hängt bei Hochleistungsprozessoren von außereuropäischen Anbietern ab und will das "
                "möglichst schnell ändern",
                approach="Eigene Kerne",
                goal="Autonomie",
            ),
            status="Die Dokumente nennen bisher keine veröffentlichten Ergebnisse, nur Pläne für die nächsten Jahre und weitere Schritte",
            steps=[
                Step(
                    title="Eigene Prozessoren entwerfen und bauen",
                    text="Entwurf.",
                    technologies=["Vektorkerne", "Chiplets", "Beschleuniger", "Software", "RTL"],
                )
            ]
            * 7,
            beneficiaries=[
                Beneficiary(
                    group="Rechenzentren",
                    benefit="Eigene Prozessoren ohne Abhängigkeit von Anbietern außerhalb Europas und Asiens",
                )
            ]
            * 4,
            glossary=[
                Term(
                    term="Chiplets",
                    explanation="Kleine Chip-Bausteine, die wie Lego zu einem großen Prozessor kombiniert werden und zusammenarbeiten",
                ),
                Term(term="RISC-V", explanation="Offener Bauplan für Prozessoren"),
            ],
        )
        return introduction, {}

    monkeypatch.setattr(service.web, "research", research)

    context = Context(id="c1", title="DARE", files=[], documents=DOCUMENTS)
    introduction = service.build(context, Report(overview=OVERVIEW, profile=PROFILE))

    assert budgets == {Introduction: 10, Results: 15}
    assert "outputs" not in Introduction.model_json_schema()["properties"]
    assert introduction.logic.problem.endswith("ab und will das möglichst")
    assert introduction.status.endswith("nächsten Jahre und weitere Schritte")
    [chiplets] = introduction.glossary
    assert (chiplets.term, chiplets.explanation) == (
        "Chiplets",
        "Kleine Chip-Bausteine, die wie Lego zu einem großen Prozessor kombiniert werden und",
    )
    assert len(introduction.steps) == 6
    assert introduction.steps[0].title == "Eigene Prozessoren entwerfen und"
    assert introduction.steps[0].technologies == ["Vektorkerne", "Chiplets", "Beschleuniger", "Software"]
    papers, chips = introduction.outputs
    assert [(item.name, item.url) for item in papers.items] == [
        ("DARE Cores", REPO + "/"),
        ("Vektorkerne", None),
        ("WayMoCo", None),
        ("RissNet", None),
    ]
    assert chips.planned
    assert len(introduction.beneficiaries) == 3
    assert introduction.beneficiaries[0].benefit.endswith("Anbietern außerhalb Europas")


def test_planned_results_are_dropped_once_the_project_has_ended():
    outputs = [
        Output(label="Chips", planned=True, items=[Item(name="Chip")]),
        Output(label="Fachartikel", items=[Item(name="Paper", year="2020")]),
    ]
    introduction = Introduction(summary="S", logic=LOGIC, status="S", outputs=outputs)

    tidied = service.tidy(introduction, "Chip Paper", "01/2020 – 06/2021")

    assert [output.label for output in tidied.outputs] == ["Fachartikel"]
