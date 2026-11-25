import pytest
from pydantic import ValidationError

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
    Support,
    Supports,
)

BENTLEY = "https://www.bentley.com/software/itwin"
BAST = "https://www.bast.de/pruefung"
SEEN = {
    BENTLEY: {"title": "Bentley iTwin", "content": "Digital twin platform for infrastructure."},
    BAST: {"title": "Bauwerksprüfung", "content": "Brücken werden alle sechs Jahre geprüft."},
}
WAYS = [Category(name=name) for name in ("Abo", "Auftrag", "Betrieb", "Lizenz", "Daten", "Partner")]
PAPER = "We build a digital twin of bridges that detects cracks. All code is released as open source on GitHub."
REPORT = Report(
    profile=Profile(),
    overview=Overview(title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge"),
    introduction=Introduction(
        summary="s",
        logic=Logic(problem="p", approach="a", goal="g"),
        status="s",
        steps=[Step(title="Schäden erkennen", text="KI findet Risse.")],
        beneficiaries=[Beneficiary(group="Bauwerksbetreiber", benefits=["Schnellere Prüfung"])],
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
    relevance, scalability, fit, feasibility, entry = scores
    return Model(
        category=category,
        meaning="m",
        payer="p",
        revenue="r",
        relevance=reason(relevance),
        scalability=reason(scalability),
        fit=reason(fit),
        feasibility=reason(feasibility),
        entry=reason(entry, *sources),
        example_offer="e",
    )


def four():
    return [model(category, (2, 2, 2, 2, 2)) for category in (1, 2, 3, 4)]


def dump(items):
    return [it.model_dump() for it in items]


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def research(task, schema, max_searches):
    assert "Bauwerkszwilling (access: open)" in task
    assert "Bauwerksbetreiber: Schnellere Prüfung" in task
    sources = [
        Link(name="BASt", url=BAST),
        Link(name="Blog", url="https://invented.example"),
        Link(name="AInspect2Twin", url=BENTLEY),
        Link(name="Bentley", url=BENTLEY),
    ]
    models = [
        model(3, (2, 1, 2, 2, 1)),
        model(2, (3, 3, 3, 3, 9), sources),
        model(9, (3, 3, 3, 3, 3)),
        model(1, (5, 2, 2, 2, 3)),
        model(3, (3, 3, 3, 3, 3)),
        model(5, (1, 1, 1, 1, 1)),
    ]
    return Models(categories=WAYS, models=models), SEEN


def answers(review):
    """A fake model: the asset, then the given review of the sources."""
    asked = []

    def complete(messages, schema):
        asked.append(messages[-1]["content"])
        return ASSET.model_copy() if schema is Asset else review()

    return complete, asked


def test_business_models_keep_category_order_bounded_scores_and_sources_whose_result_states_the_reason(monkeypatch):
    quotes = [
        Support(key="S1", quote="Brücken werden alle sechs Jahre geprüft"),
        Support(key="s2", quote="Market leader"),
    ]
    complete, asked = answers(lambda: Supports(items=quotes))
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)

    section = service.build(CONTEXT, REPORT)

    assert section.asset.access == "open"
    assert [it.category for it in section.models] == [1, 2, 3, 5]
    second = section.models[1]
    assert (second.entry.score, [source.name for source in second.entry.sources]) == (5, ["BASt"])
    assert second.fit.sources == []
    assert "Digital twin platform for infrastructure." in asked[1]


def test_business_models_score_5_only_with_a_source(monkeypatch):
    complete, _ = answers(lambda: Supports(items=[Support(key="S1", quote="Brücken werden alle sechs Jahre geprüft")]))
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)

    first, second, *_ = service.build(CONTEXT, REPORT).models

    assert [first.relevance.score, first.entry.score, second.fit.score, second.entry.score] == [4, 3, 3, 5]


def test_business_models_keep_the_shown_sources_when_their_review_fails(monkeypatch):
    def review():
        raise TimeoutError("gateway")

    complete, _ = answers(review)
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)

    section = service.build(CONTEXT, REPORT)

    assert [source.name for source in section.models[1].entry.sources] == ["BASt", "Bentley"]


def test_business_models_need_a_core_asset_the_documents_show(monkeypatch):
    invented = ASSET.model_copy(update={"quote": "a flying inspection robot"})
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: invented)
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("no asset, nothing to search for"))

    assert service.build(CONTEXT, REPORT) == BusinessModels()


def test_business_models_answer_may_name_its_own_categories_and_rate_any_of_them_with_software():
    categories = [*WAYS, Category(name="Geräteverkauf"), Category(name="Prüfsiegel")]
    models = [*four()[:3], model(8, (2, 2, 2, 2, 2))]

    answer = Models.model_validate({"categories": dump(categories), "models": dump(models)})

    assert [it.category for it in answer.models] == [1, 2, 3, 8]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("categories", WAYS[:5]),
        ("categories", WAYS + WAYS[:5]),
        ("models", four()[:3]),
        ("models", [*four()[:3], model(3, (2, 2, 2, 2, 2))]),
        ("models", [*four()[:3], model(7, (2, 2, 2, 2, 2))]),
        ("models", [*four()[1:], model(5, (2, 2, 2, 2, 2))]),
    ],
)
def test_business_models_answer_needs_6_to_10_categories_and_four_different_models_including_software(field, value):
    answer = {"categories": dump(WAYS), "models": dump(four()), field: dump(value)}

    with pytest.raises(ValidationError):
        Models.model_validate(answer)


def test_business_models_ask_once_more_for_a_quote_the_documents_show(monkeypatch):
    answers = [ASSET.model_copy(update={"quote": "a digital twin of all bridges"}), ASSET.model_copy()]
    asked = []

    def complete(messages, schema):
        asked.append(messages)
        return answers[len(asked) - 1]

    monkeypatch.setattr(service.llm, "complete", complete)
    found = Models(categories=WAYS, models=four())
    monkeypatch.setattr(service.web, "research", lambda *args: (found, {}))

    section = service.build(CONTEXT, REPORT)

    assert section.asset.quote == ASSET.quote
    assert "a digital twin of all bridges" in asked[1][-1]["content"]
