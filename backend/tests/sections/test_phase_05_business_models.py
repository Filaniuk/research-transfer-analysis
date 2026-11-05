import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Beneficiary, Introduction, Logic, Step
from report_generator.sections.phase_05_business_models import service
from report_generator.sections.phase_05_business_models.schemas import (
    Asset,
    BusinessModels,
    Category,
    Link,
    Model,
    Models,
    Rationale,
)

BENTLEY = "https://www.bentley.com/software/itwin"
BAST = "https://www.bast.de/pruefung"
SEEN = {
    BENTLEY: {"title": "Bentley iTwin", "content": "Digital twin platform for infrastructure."},
    BAST: {"title": "Bauwerksprüfung", "content": "Brücken werden alle sechs Jahre geprüft."},
}
PAPER = "We build a digital twin of bridges that detects cracks. All code is released as open source on GitHub."
REPORT = Report(
    profile=Profile(),
    overview=Overview(title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge"),
    introduction=Introduction(
        summary="s",
        logic=Logic(problem="p", approach="a", goal="g"),
        status="s",
        steps=[Step(title="Schäden erkennen", text="KI findet Risse.")],
        beneficiaries=[Beneficiary(group="Bauwerksbetreiber", benefit="Schnellere Prüfung")],
    ),
)
CONTEXT = Context(id="c1", title="x", files=[], documents=[Document(name="a.pdf", pages=[Page(number=1, text=PAPER)])])
ASSET = Asset(
    name="Bauwerkszwilling",
    product="Online-Software, die Schäden im 3D-Modell markiert",
    solution="Erspart manuelle Begehungen bei der Schadensbewertung",
    quote="a digital twin of bridges that detects cracks",
    access="open",
    access_quote="released as open source",
)


def reason(score, *sources):
    return Rationale(score=score, why="w", sources=list(sources))


def model(category, scores, sources=()):
    relevance, scalability, fit, feasibility, entry, competition = scores
    return Model(
        category=category,
        meaning="m",
        payer="p",
        revenue="r",
        relevance=reason(relevance, *sources),
        scalability=reason(scalability),
        fit=reason(fit),
        feasibility=reason(feasibility),
        entry=reason(entry),
        competition=reason(competition, *sources),
        example_offer="e",
        verdict="v",
    )


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def test_business_models_are_scored_in_code_and_keep_only_sources_the_search_showed(monkeypatch):
    def research(task, schema, max_searches):
        assert "Bauwerkszwilling (access: open)" in task
        assert "Bauwerksbetreiber: Schnellere Prüfung" in task
        categories = [Category(name=name) for name in ("Lizenz", "Abo", "Dienstleistung")]
        sources = [
            Link(name="BASt", url=BAST),
            Link(name="Blog", url="https://invented.example"),
            Link(name="AInspect2Twin", url=BENTLEY),
        ]
        models = [
            model(3, (2, 1, 2, 2, 3, 1)),
            model(2, (3, 3, 3, 3, 2, 9), sources),
            model(9, (3, 3, 3, 3, 3, 3)),
            model(1, (3, 2, 2, 2, 3, 2)),
            model(3, (3, 3, 3, 3, 3, 3)),
        ]
        return Models(categories=categories, models=models), SEEN

    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: ASSET.model_copy())
    monkeypatch.setattr(service.web, "research", research)

    section = service.build(CONTEXT, REPORT)

    assert section.asset.access == "open"
    assert [(it.category, it.score, it.potential, it.best) for it in section.models] == [
        (2, 20, "high", True),
        (1, 17, "high", False),
        (3, 13, "medium", False),
    ]
    assert section.weights["relevance"] == 2
    best = section.models[0]
    assert (best.competition.score, [source.name for source in best.competition.sources]) == (3, ["BASt"])
    assert best.fit.sources == []


def test_business_models_need_a_core_asset_the_documents_show(monkeypatch):
    invented = ASSET.model_copy(update={"quote": "a flying inspection robot"})
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: invented)
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("no asset, nothing to search for"))

    assert service.build(CONTEXT, REPORT) == BusinessModels()
