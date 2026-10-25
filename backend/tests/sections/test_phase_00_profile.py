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
    ProjectPage,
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


@pytest.mark.parametrize("given", [SITE, None])
def test_profile_keeps_quoted_facts_and_researches_the_gaps_from_the_project_page(monkeypatch, given):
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
        if schema is ProjectPage:
            return schema(url=SITE), {SITE: {"url": SITE, "title": "Projekt", "content": "AInspect2Twin an der HM"}}
        funding = Fact(topic="funding", value="Nemetschek", source=SITE, quote="von der Nemetschek Innovationsstiftung")
        guess = Fact(topic="team", value="Prof. X", source=SITE, quote="Prof. X leitet das Projekt.")
        return Findings(facts=[funding, guess]), {}

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", lambda url: (url == SITE or pytest.fail(url)) and PAGE)

    profile = service.build(context("AInspect2Twin Projekt", given), Report())

    assert len(tasks) == (1 if given else 2)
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


def test_profile_without_a_found_page_reads_nothing(monkeypatch):
    replies = {Reading: reading(NAME), Check: Check()}
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: replies[schema])
    pages = {ProjectPage: ProjectPage(url="https://invented.example"), Findings: Findings()}
    monkeypatch.setattr(service.web, "research", lambda task, schema, max_searches: (pages[schema], {}))
    monkeypatch.setattr(service.web, "extract", lambda url: pytest.fail("nothing to read"))

    profile = service.build(context("AInspect2Twin", None), Report())

    assert profile == Profile(documents=reading().documents, facts=[NAME], gaps=profile.gaps)
    assert "website" in profile.gaps
