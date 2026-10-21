from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_01_overview.schemas import Kpi, Overview
from report_generator.sections.phase_02_introduction import service
from report_generator.sections.phase_02_introduction.schemas import Area, Introduction, Logic, Milestone

DOCUMENTS = [Document(name="antrag.pdf", pages=[Page(number=1, text="DARE stärkt Europas Autonomie")])]
OVERVIEW = Overview(
    title="DARE",
    subtitle="RISC-V für Supercomputing",
    period="03/2024 – 02/2030",
    kpis=[Kpi(label="Partner", value="38")],
)
CORDIS = "https://cordis.europa.eu/project/id/101202459"


def test_introduction_keeps_short_values_and_only_sources_that_exist(monkeypatch):
    def research(task, schema, max_searches):
        assert "DARE stärkt Europas Autonomie" in task
        assert "duration 03/2024 – 02/2030" in task
        assert "Partner 38" in task
        introduction = Introduction(
            logic=Logic(
                situation="Europa hängt bei Hochleistungsprozessoren von außereuropäischen Anbietern ab und will das "
                "möglichst schnell ändern",
                approach="Eigene Kerne",
                goal="Autonomie",
                status="Noch keine Ergebnisse",
            ),
            milestones=[
                Milestone(date="06/2026", text="Erster Chip"),
                Milestone(date="Sommer 2025", text="Tape-out"),
                Milestone(date="03/2025", text="Start der Verifikation in allen Arbeitspaketen"),
            ],
            areas=[Area(title="Prozessoren", items=["Vektorkerne", "Chiplets", "Beschleuniger", "Software"])] * 4,
            sources=["antrag.pdf, S. 1", "erfunden.pdf, S. 2", f"CORDIS, {CORDIS}.", "https://invented.example/dare"],
        )
        return introduction, {CORDIS: {"content": "DARE"}}

    monkeypatch.setattr(service.web, "research", research)

    introduction = service.build(DOCUMENTS, OVERVIEW)

    assert (
        introduction.logic.situation
        == "Europa hängt bei Hochleistungsprozessoren von außereuropäischen Anbietern ab und will das möglichst …"
    )
    assert [(m.date, m.text) for m in introduction.milestones] == [
        ("03/2025", "Start der Verifikation in allen …"),
        ("06/2026", "Erster Chip"),
    ]
    assert len(introduction.areas) == 3
    assert introduction.areas[0].items == ["Vektorkerne", "Chiplets", "Beschleuniger"]
    assert introduction.sources == ["antrag.pdf, S. 1", CORDIS]
