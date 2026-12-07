import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile import service
from report_generator.sections.phase_00_profile.schemas import (
    Check,
    Fact,
    Findings,
    Profile,
    Reading,
    Rejection,
    Source,
)

TEXT = (
    "AInspect2Twin (KI-gestützte Bauwerkszwillinge) startete im September 2024. Wir nutzen DACL10k. "
    "Gefördert von der Nemetschek Innovations-\nstiftung. Wir danken den Stadtwerken für den Zugang."
)
DOCUMENTS = [Document(name="paper.pdf", pages=[Page(number=1, text=TEXT)])]
PAGE = "AInspect2Twin wird von der Nemetschek Innovationsstiftung gefördert. Laufzeit bis August 2028."
SITE = "https://www.hm.edu/ainspect2twin/"


def context(title, project_url):
    return Context(id="c1", title=title, project_url=project_url, files=[], documents=DOCUMENTS)


def reading(*facts):
    return Reading(documents=[Source(name="paper.pdf", kind="paper", about="Rissdetektion")], facts=list(facts))


NAME = Fact(topic="name", value="AInspect2Twin", source="paper.pdf, p. 1", quote="AInspect2Twin (KI-gestützte")
START = Fact(topic="period", value="09/2024 –", source="paper.pdf, p. 1", quote="startete im  September 2024.")
INVENTED = Fact(topic="budget", value="2 Mio. €", source="paper.pdf, p. 1", quote="Das Budget beträgt 2 Mio. €.")
SPONSOR = Fact(
    topic="funding", value="Nemetschek", source="paper.pdf, p. 1", quote="von der „Nemetschek Innovationsstiftung“"
)
THANKED = Fact(topic="partners", value="Stadtwerke", source="paper.pdf, p. 1", quote="Wir danken den Stadtwerken")
OFF_TOPIC = Fact(topic="method", value="YOLO", source="paper.pdf, p. 1", quote="Wir nutzen DACL10k.")


def test_profile_keeps_quoted_facts_and_researches_the_gaps_from_the_project_page(monkeypatch):
    tasks, checks = [], []

    def complete(messages, schema):
        [message] = messages
        if schema is Check:
            checks.append(message["content"])
            thanked = [line for line in message["content"].splitlines() if "partners: Stadtwerke" in line]
            return Check(
                rejected=[Rejection(number=int(line.split(".")[0]), reason="only thanked") for line in thanked]
            )
        assert 'which they call "AInspect2Twin Projekt"' in message["content"]
        return reading(NAME, START, SPONSOR, THANKED, INVENTED, OFF_TOPIC)

    def research(task, schema, max_searches):
        tasks.append(task)
        assert (schema, max_searches) == (Findings, 30)
        funding = Fact(topic="funding", value="Nemetschek", source=SITE, quote="von der Nemetschek Innovationsstiftung")
        guess = Fact(topic="team", value="Prof. X", source=SITE, quote="Prof. X leitet das Projekt.")
        return Findings(facts=[funding, guess]), {}

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", lambda url: (url == SITE or pytest.fail(url)) and PAGE)

    profile = service.build(context("AInspect2Twin Projekt", SITE), Report())

    assert len(tasks) == 1
    gaps = tasks[-1]
    assert 'research project "AInspect2Twin"' in gaps
    assert "  - budget:" in gaps
    # the thanked partner is rejected before the gaps, so the web is asked for partners
    assert "partners: Stadtwerke" in checks[0]
    assert "  - partners:" in gaps
    assert len(checks) == 2
    assert "  - funding:" not in gaps
    assert "  - period:" not in gaps
    assert f"# Project page {SITE}\n{PAGE}" in gaps
    assert [fact.topic for fact in profile.facts] == ["name", "period", "funding", "funding"]
    assert profile.website == SITE
    assert "budget" in profile.gaps
    assert "website" not in profile.gaps
    sheet = utils.sheet(profile)
    assert "- paper.pdf: paper, Rissdetektion" in sheet
    assert '- funding: Nemetschek [https://www.hm.edu/ainspect2twin/] "von der Nemetschek Innovationsstiftung"' in sheet


def test_the_stored_project_page_is_read_with_the_documents_and_facts_of_background_documents_are_dropped(monkeypatch):
    canvas = Document(name="canvas_rival.pdf", pages=[Page(number=1, text="Team: Max Rival leitet die Firma.")])
    rival = Fact(topic="team", value="Max Rival", source="canvas_rival.pdf, p. 1", quote="Max Rival leitet die Firma.")
    sources = [
        Source(name="paper.pdf", kind="paper", about="Rissdetektion"),
        Source(name="canvas_rival.pdf", kind="other", about="Geschäftsmodell eines Wettbewerbers", own=False),
    ]
    tasks = []

    def complete(messages, schema):
        if schema is Check:
            return Check()
        tasks.append(messages[0]["content"])
        return Reading(documents=sources, facts=[NAME, rival])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", lambda task, schema, max_searches: (Findings(), {}))
    monkeypatch.setattr(service.web, "extract", lambda url: pytest.fail("the stored page is read again"))
    stored = context("AInspect2Twin", SITE).model_copy(update={"project_page": PAGE, "documents": [*DOCUMENTS, canvas]})

    profile = service.build(stored, Report())

    assert f"# Project page {SITE}\n{PAGE}" in tasks[0]
    assert [fact.value for fact in profile.facts] == ["AInspect2Twin"]


def test_a_reading_without_any_document_is_asked_for_again(monkeypatch):
    readings = [Reading(), reading(NAME)]
    asked = []

    def complete(messages, schema):
        if schema is Check:
            return Check()
        asked.append([it["role"] for it in messages])
        return readings[len(asked) - 1]

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", lambda task, schema, max_searches: (Findings(), {}))

    profile = service.build(context("AInspect2Twin", None), Report())

    assert asked == [["user"], ["user", "assistant", "user"]]
    assert [it.name for it in profile.documents] == ["paper.pdf"]
    assert profile.facts == [NAME]


def test_a_context_stored_without_a_project_page_searches_for_none_and_reads_nothing(monkeypatch):
    replies = {Reading: reading(NAME), Check: Check()}
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: replies[schema])
    monkeypatch.setattr(
        service.web, "research", lambda task, schema, max_searches: ({Findings: Findings()}[schema], {})
    )
    monkeypatch.setattr(service.web, "extract", lambda url: pytest.fail("nothing to read"))

    profile = service.build(context("AInspect2Twin", None), Report())

    assert profile == Profile(documents=reading().documents, facts=[NAME], gaps=profile.gaps)
    assert "website" in profile.gaps
