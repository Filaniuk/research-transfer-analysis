import pytest
from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_00_profile.schemas import Concept, Profile, Source
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import Beneficiary, Introduction, Logic, Step
from report_generator.sections.phase_05_business_models import service
from report_generator.sections.phase_05_business_models.schemas import (
    Asset,
    Bullet,
    BusinessModels,
    Category,
    Evidence,
    Model,
    Models,
    Rationale,
    Revised,
    Revision,
)
from report_generator.sections.phase_05_business_models.utils import backed, doubted, flat, labelled, revised, timed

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


def reason(score):
    return Rationale(score=score, why="w")


def model(category, scores):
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
        entry=reason(entry),
        example_offer="e",
    )


def four():
    return [model(category, (2, 2, 2, 2, 2)) for category in (1, 2, 3, 4)]


def dump(items):
    return [it.model_dump() for it in items]


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )


MODELS = [
    model(3, (2, 1, 2, 2, 1)),
    model(2, (3, 3, 3, 3, 9)),
    model(9, (3, 3, 3, 3, 3)),
    model(1, (5, 2, 2, 2, 3)),
    model(3, (3, 3, 3, 3, 3)),
    model(5, (1, 1, 1, 1, 1)),
]
BACKED = Bullet(text="Brücken werden regelmäßig geprüft", quote="Brücken werden alle sechs  Jahre geprüft", source=BAST)
DOCUMENTED = Bullet(text="Der Code ist offen", quote="All code is released as open source", source="a.pdf")
INVENTED = Bullet(text="Erfunden", quote="Bridges are never inspected", source=BAST)
UNSEEN = Bullet(text="Unbekannt", quote="Digital twin platform", source="https://unseen.example")


def research(evidence=lambda task: Evidence()):
    """The models research, then one evidence research per model; returns the tasks given."""
    tasks = []

    def fake(task, schema, max_searches):
        tasks.append((schema, task))
        if schema is Evidence:
            return evidence(task), SEEN
        assert "Bauwerkszwilling (access: open)" in task
        assert "Bauwerksbetreiber: Schnellere Prüfung" in task
        return Models(categories=[*WAYS, Category(name="Neu")], models=[it.model_copy(deep=True) for it in MODELS]), {}

    return fake, tasks


def test_business_models_keep_category_order_bounded_scores_and_bullets_their_source_states(monkeypatch):
    def evidence(task):
        if "Option: Auftrag" not in task:
            return Evidence()
        return Evidence(relevance=[BACKED, INVENTED, UNSEEN, DOCUMENTED, BACKED], fit=[DOCUMENTED])

    fake, tasks = research(evidence)
    monkeypatch.setattr(
        service.llm, "complete", lambda messages, schema: ASSET.model_copy() if schema is Asset else schema()
    )
    monkeypatch.setattr(service.web, "research", fake)

    section = service.build(CONTEXT, REPORT)

    assert section.asset.access == "open"
    assert [it.category for it in section.models] == [1, 2, 3, 5]
    second = section.models[1]
    assert second.relevance.points == [BACKED, DOCUMENTED]
    assert second.fit.points == [DOCUMENTED]
    assert second.scalability.points == []
    evidence_tasks = [task for schema, task in tasks if schema is Evidence]
    assert len(evidence_tasks) == 4
    [auftrag] = [task for task in evidence_tasks if "Option: Auftrag" in task]
    assert "- relevance: 3/5, w" in auftrag
    assert PAPER in auftrag


def test_business_models_score_5_only_with_a_backed_bullet(monkeypatch):
    def evidence(task):
        return Evidence(entry=[BACKED]) if "Option: Auftrag" in task else Evidence()

    fake, _ = research(evidence)
    monkeypatch.setattr(
        service.llm, "complete", lambda messages, schema: ASSET.model_copy() if schema is Asset else schema()
    )
    monkeypatch.setattr(service.web, "research", fake)

    first, second, *_ = service.build(CONTEXT, REPORT).models

    assert [first.relevance.score, first.entry.score, second.fit.score, second.entry.score] == [4, 3, 3, 5]


def test_business_models_keep_their_scores_when_the_evidence_research_of_one_fails(monkeypatch):
    def evidence(task):
        if "Option: Auftrag" in task:
            raise TimeoutError("gateway")
        return Evidence(fit=[DOCUMENTED])

    fake, _ = research(evidence)
    monkeypatch.setattr(
        service.llm, "complete", lambda messages, schema: ASSET.model_copy() if schema is Asset else schema()
    )
    monkeypatch.setattr(service.web, "research", fake)

    section = service.build(CONTEXT, REPORT)

    assert [model.fit.points for model in section.models] == [[DOCUMENTED], [], [DOCUMENTED], [DOCUMENTED]]


def test_a_fact_its_quote_does_not_state_is_dropped_and_corrects_no_reason():
    option = model(1, (4, 4, 4, 5, 4))
    unproven = BACKED.model_copy(update={"text": "Zertifizierungen sind erforderlich."})
    option.entry.points, option.fit.points = [unproven, BACKED], [BACKED]

    revised(option, Revision(entry=Revised(unproven=[1], against=[1], why="Dauert lange.", score=3)))

    assert (option.entry.score, option.entry.why, option.entry.points) == (4, "w", [BACKED])
    assert option.fit.points == [BACKED]


def test_only_a_reason_its_facts_contradict_is_corrected_and_its_score_drops_by_one_at_most():
    option = model(1, (4, 4, 4, 5, 4))
    option.entry.points, option.relevance.points = [BACKED], [BACKED]
    corrected = Revised(against=[1], why="Aufträge brauchen oft eine Ausschreibung.", score=1)
    raised = Revised(against=[1], why="Eine Ausschreibung ist nötig.", score=5)
    unbacked = Revised(against=[1], why="Neu ohne Beleg.", score=1)
    reworded = Revised(why="Nur anders gesagt.", score=1)

    revised(option, Revision(entry=corrected, relevance=reworded))
    assert (option.entry.score, option.entry.why) == (3, "Aufträge brauchen oft eine Ausschreibung.")
    assert option.entry.points == [BACKED]
    assert (option.relevance.score, option.relevance.why, option.relevance.points) == (4, "w", [BACKED])

    revised(option, Revision(fit=unbacked))
    assert (option.fit.score, option.fit.why) == (4, "w")

    revised(option, Revision(entry=raised))
    assert (option.entry.score, option.entry.why) == (3, "Eine Ausschreibung ist nötig.")


@pytest.mark.parametrize(
    ("why", "score"),
    [
        ("Ausschreibungen dauern etwa ein Jahr.", 3),
        ("Der Verkauf braucht ein bis zwei Jahre.", 2),
        ("Kliniken entscheiden erst nach mehreren Jahren.", 2),
        ("Kunden kaufen in weniger als ein Jahr.", 5),
        ("Ausschreibungen gibt es alle zwei Jahre, Verträge folgen schnell.", 5),
        ("Das Jahresabo ist in Wochen gekauft.", 5),
    ],
)
def test_the_score_for_the_entry_fits_the_time_its_reason_names(why, score):
    option = model(1, (4, 4, 4, 4, 5))
    option.entry.why = why

    timed([option])

    assert (option.entry.score, option.fit.score) == (score, 4)


@pytest.mark.parametrize(
    ("why", "score"),
    [
        ("Kliniken zahlen aber selten für reine Beratung.", 3),
        ("Operators rarely buy it this way.", 3),
        ("Kliniken kaufen nicht selten so ein.", 5),
        ("Kliniken kaufen seltene Geräte regelmäßig so.", 5),
    ],
)
def test_the_score_for_the_relevance_fits_a_reason_that_customers_rarely_buy(why, score):
    option = model(1, (4, 5, 4, 4, 5))
    option.relevance.score, option.relevance.why = 5, why

    doubted([option])

    assert (option.relevance.score, option.entry.score) == (score, 5)


def test_a_failed_check_of_the_reasons_leaves_them_as_they_are(monkeypatch):
    def complete(messages, schema):
        if schema is Revision:
            raise TimeoutError("gateway")
        return ASSET.model_copy()

    fake, _ = research(lambda task: Evidence(fit=[DOCUMENTED]))
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", fake)

    assert all(it.fit.points == [DOCUMENTED] and it.fit.why == "w" for it in service.build(CONTEXT, REPORT).models)


def test_a_bullet_quoted_in_parts_counts_when_each_part_stands_in_its_source():
    seen = {BAST: {"title": "Bauwerksprüfung", "content": "Brücken werden alle sechs Jahre und nach Schäden geprüft."}}
    parts = Bullet(text="Regelmäßige Prüfung", quote="Brücken werden ... nach Schäden geprüft", source=BAST)
    wrong = Bullet(text="Erfunden", quote="Brücken werden ... nie geprüft", source=BAST)

    assert backed([parts, wrong], seen, {}) == [parts]


def test_a_source_written_as_the_material_labels_it_still_finds_its_text():
    seen = {BAST: {"title": "Bauwerksprüfung", "content": "Brücken werden alle sechs Jahre geprüft."}}
    documents = {"a.pdf": "allcodeisreleasedasopensourceongithub"}
    web = BACKED.model_copy(update={"source": f"[{BAST}]"})
    labelled_document = DOCUMENTED.model_copy(update={"source": "Document: a.pdf"})

    assert [it.source for it in backed([web, labelled_document], seen, documents)] == [BAST, "a.pdf"]


def test_an_option_named_like_a_sentence_loses_its_full_stop():
    categories = [Category(name="Kunden nutzen Software."), Category(name="Prüfsoftware im Abo")]

    labelled(categories)

    assert [it.name for it in categories] == ["Kunden nutzen Software", "Prüfsoftware im Abo"]


def test_a_criterion_on_which_all_models_score_the_same_is_logged(caplog):
    models = [model(category, (4, 2, n, 2, 2)) for n, category in enumerate((1, 2, 3, 4), 1)]

    flat(models)

    assert "relevance" in caplog.text
    assert "scalability" in caplog.text
    assert "fit" not in caplog.text


def test_business_models_need_a_core_asset_the_documents_show(monkeypatch):
    invented = ASSET.model_copy(update={"quote": "a flying inspection robot"})
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: invented)
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("no asset, nothing to search for"))

    assert service.build(CONTEXT, REPORT) == BusinessModels()


def test_the_core_asset_is_read_from_the_projects_own_documents_only(monkeypatch):
    canvas = Document(name="canvas_rival.pdf", pages=[Page(number=1, text="Rival lizenziert fertige Kerne.")])
    context = CONTEXT.model_copy(update={"documents": [*CONTEXT.documents, canvas]})
    background = Source(name="canvas_rival.pdf", kind="other", about="Wettbewerber", own=False)
    report = REPORT.model_copy(update={"profile": Profile(documents=[background])})
    tasks = []
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: tasks.append(messages[0]["content"]) or ASSET)
    found = Models(categories=WAYS, models=four())
    monkeypatch.setattr(
        service.web, "research", lambda task, schema, searches: (found if schema is Models else Evidence(), {})
    )

    service.build(context, report)

    assert PAPER in tasks[0]
    assert "Rival lizenziert" not in tasks[0]


def test_the_core_asset_and_the_models_are_chosen_with_how_the_project_works_as_a_whole(monkeypatch):
    concept = Concept(novelty="damage photos update the bridge model", novelty_quote="q")
    report = REPORT.model_copy(update={"profile": Profile(concept=concept)})
    tasks = []
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: tasks.append(messages[0]["content"]) or ASSET)
    found = Models(categories=WAYS, models=four())

    def research(task, schema, searches):
        tasks.append(task)
        return found if schema is Models else Evidence(), {}

    monkeypatch.setattr(service.web, "research", research)

    service.build(CONTEXT, report)

    assert "What is new: damage photos update the bridge model" in tasks[0]
    assert "never only one of its parts or one partner's share" in " ".join(tasks[0].split())
    assert "What is new: damage photos update the bridge model" in tasks[1]


def test_business_models_answer_may_name_its_own_categories_and_rate_any_of_them():
    categories = [*WAYS, Category(name="Geräteverkauf"), Category(name="Prüfsiegel")]
    models = [*four()[1:], model(8, (2, 2, 2, 2, 2))]

    answer = Models.model_validate({"categories": dump(categories), "models": dump(models)})

    assert [it.category for it in answer.models] == [2, 3, 4, 8]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("categories", WAYS[:5]),
        ("categories", WAYS + WAYS[:5]),
        ("models", four()[:3]),
        ("models", [*four()[:3], model(3, (2, 2, 2, 2, 2))]),
        ("models", [*four()[:3], model(7, (2, 2, 2, 2, 2))]),
    ],
)
def test_business_models_answer_needs_6_to_10_categories_and_four_different_models(field, value):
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
    monkeypatch.setattr(
        service.web, "research", lambda task, schema, searches: (found if schema is Models else Evidence(), {})
    )

    section = service.build(CONTEXT, REPORT)

    assert section.asset.quote == ASSET.quote
    assert "a digital twin of all bridges" in asked[1][-1]["content"]
