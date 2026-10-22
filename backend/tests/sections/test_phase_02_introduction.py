import pytest

from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Kpi, Overview
from report_generator.sections.phase_02_introduction import service
from report_generator.sections.phase_02_introduction.schemas import (
    Beneficiary,
    Introduction,
    Item,
    Logic,
    Output,
    Results,
    Start,
    Step,
    Term,
    Timeline,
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


def test_introduction_is_cut_to_the_short_values_the_page_needs(monkeypatch):
    budgets = {}

    def research(task, schema, max_searches):
        budgets[schema] = max_searches
        assert "DARE stärkt Europas Autonomie" in task
        assert "duration 03/2024 – 02/2030" in task
        if schema is Timeline:
            starts = [
                Start(date="09/2025", project="DARE Chiplet Pilot Line Projekt", quote="Start  09/2025"),
                Start(date="03/2024", project="DARE", quote="DARE stärkt Europas Autonomie ab 2024"),
            ]
            return schema(starts=starts, sure=True), {}
        if schema is Results:
            papers = [
                Item(name="Cores Paper", url="https://invented.example/paper"),
                Item(name="DARE Cores", url=REPO + "/"),
                Item(name="Vektorkerne"),
                Item(name="DARE Cores"),
            ]
            outputs = [
                Output(label="Fachartikel", items=papers),
                Output(label="Patente", items=[Item(name="Patent X")]),
                Output(label="Chips", planned=True, items=[Item(name="DARE Cores")]),
            ]
            seen = {REPO: {"content": "Fachartikel: DARE Cores und Vektorkerne. Start 09/2025"}}
            return schema(website="https://www.github.com/dare-riscv/cores", outputs=outputs), seen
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

    introduction = service.build(DOCUMENTS, OVERVIEW)

    assert budgets == {Introduction: 10, Timeline: 12, Results: 15}
    assert "starts" not in Introduction.model_json_schema()["properties"]
    assert introduction.logic.problem.endswith("ab und will das möglichst …")
    assert introduction.status.endswith("nächsten Jahre und weitere Schritte")
    [chiplets] = introduction.glossary
    assert (chiplets.term, chiplets.explanation) == (
        "Chiplets",
        "Kleine Chip-Bausteine, die wie Lego zu einem großen Prozessor kombiniert werden und …",
    )
    assert [(start.date, start.project) for start in introduction.starts] == [
        ("03/2024", "DARE"),
        ("09/2025", "DARE Chiplet Pilot Line …"),
    ]
    assert len(introduction.steps) == 6
    assert introduction.steps[0].title == "Eigene Prozessoren entwerfen und …"
    assert introduction.steps[0].technologies == ["Vektorkerne", "Chiplets", "Beschleuniger", "Software"]
    papers, chips = introduction.outputs
    assert [(item.name, item.url) for item in papers.items] == [("DARE Cores", REPO + "/"), ("Vektorkerne", None)]
    assert chips.planned
    assert introduction.website == "https://www.github.com/dare-riscv/cores"
    assert len(introduction.beneficiaries) == 3
    assert introduction.beneficiaries[0].benefit.endswith("Anbietern außerhalb Europas …")


@pytest.mark.parametrize(
    ("sure", "quote"),
    [(False, "DARE stärkt Europas Autonomie ab 2024"), (True, "DARE startete im März 2024")],
)
def test_timeline_is_left_out_when_a_start_date_is_unsure(monkeypatch, sure, quote):
    def research(task, schema, max_searches):
        if schema is Timeline:
            return schema(starts=[Start(date="03/2024", project="DARE", quote=quote)], sure=sure), {}
        return (schema(summary="S", logic=LOGIC, status="S") if schema is Introduction else schema()), {}

    monkeypatch.setattr(service.web, "research", research)

    assert service.build(DOCUMENTS, OVERVIEW).starts == []


def test_planned_results_are_dropped_once_the_project_has_ended():
    outputs = [
        Output(label="Chips", planned=True, items=[Item(name="Chip")]),
        Output(label="Fachartikel", items=[Item(name="Paper")]),
    ]
    introduction = Introduction(summary="S", logic=LOGIC, status="S", outputs=outputs)

    tidied = service.tidy(introduction, "Chip Paper", "01/2020 – 06/2021")

    assert [output.label for output in tidied.outputs] == ["Fachartikel"]
