import threading

import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.sections import logos, utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels
from report_generator.sections.phase_06_competition.schemas import Competition, Competitor
from report_generator.sections.phase_07_market_path import prompts, service
from report_generator.sections.phase_07_market_path.schemas import (
    Bodies,
    Firms,
    Here,
    MarketPath,
    Pick,
    Standing,
)
from report_generator.sections.phase_07_market_path.utils import PUBLIC, UNION, kept

EXIST = "https://www.exist.example/"
EIC = "https://eic.example/"
BPI = "https://www.bpifrance.example/"
ICORPS = "https://www.nsf.example/icorps"
FUND = "https://fund.example/"
VC = "https://vc.example/"
RIVAL = "https://rival.example/"
SEEN = {
    EXIST: {"title": "EXIST", "content": "EXIST fördert forschungsbasierte Gründungen aus Hochschulen."},
    EIC: {"title": "EIC", "content": "The EIC funds deep tech start-ups across the Union."},
    BPI: {"title": "BPI", "content": "BPI France finances French entrepreneurs."},
    ICORPS: {"title": "I-Corps", "content": "I-Corps pays customer interviews for research teams."},
    FUND: {"title": "Fund", "content": "Das Unternehmen betreibt viele Brücken und prüft sie regelmäßig."},
    VC: {"title": "VC", "content": "Der Fonds investiert in Deep-Tech-Gründungen aus der Forschung."},
    RIVAL: {"title": "Rival", "content": "Rival prüft Bauwerke mit KI."},
}
REPORT = Report(
    overview=Overview(
        title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge", institutions=[Institution(name="HM", description="d")]
    ),
    business_models=BusinessModels(asset=Asset(name="Zwilling", product="p", solution="s", quote="q", access="open")),
    profile=Profile(
        facts=[
            Fact(topic="goals", value="v", source="antrag.pdf, S. 1", quote="Ziel ist ein Zwilling."),
            Fact(topic="status", value="Prototyp", source="antrag.pdf, S. 4", quote="Ein Prototyp läuft."),
        ]
    ),
    competition=Competition(competitors=[Competitor(name="Rival", url=RIVAL, business_model="b")]),
)
CONTEXT = Context(id="c1", title="x", files=[], documents=[])


def pick(name, url, country, quote, kind="programme", steps=()):
    return Pick(
        name=name,
        url=url,
        country=country,
        kind=kind,
        steps=list(steps),
        does="Fördert Gründungen aus der Forschung.",
        quote=quote,
    )


def body(name, url, country, quote, steps):
    return pick(name, url, country, quote, steps=steps)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def test_bodies_keep_only_shown_german_or_union_wide_picks_with_a_quote_and_known_steps():
    picks = [
        body("EXIST", EXIST, "de", "EXIST fördert forschungsbasierte Gründungen", [5, 2, 9, 2]),
        body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [1]),
        body("EIC", EIC, "EU", "The EIC funds deep tech start-ups", [5]),
        body("BPI France", BPI, "FR", "BPI France finances French entrepreneurs", [5]),
        body("I-Corps", ICORPS, "US", "I-Corps pays customer interviews", [3]),
        body("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat", [1]),
        body("Transfer", EXIST, "DE", "Das steht nirgends", [1]),
        body("Ohne Land", EXIST, "", "EXIST fördert forschungsbasierte Gründungen", [1]),
    ]

    bodies = kept(picks, SEEN, PUBLIC, 7)

    assert [(it.name, it.country, it.steps, it.source) for it in bodies] == [
        ("EXIST", "DE", [2, 5], EXIST),
        ("EIC", "EU", [5], EIC),
    ]
    assert bodies[0].quote == "EXIST fördert forschungsbasierte Gründungen"


def test_only_the_first_entries_up_to_the_limit_are_kept():
    picks = [body(f"EIC {n}", EIC, "EU", "The EIC funds deep tech start-ups", [5]) for n in range(8)]

    assert len(kept(picks, SEEN, PUBLIC, 5)) == 5


def test_companies_may_sit_in_any_member_state_but_never_outside_the_union_or_be_rivals():
    picks = [
        pick("Brückenbetreiber", FUND, "NL", "Das Unternehmen betreibt viele Brücken", kind="organisation"),
        pick("Rival", RIVAL, "DE", "Rival prüft Bauwerke mit KI"),
        pick("Rival Neu", RIVAL, "DE", "Rival prüft Bauwerke mit KI"),
        pick("I-Corps", ICORPS, "US", "I-Corps pays customer interviews"),
    ]

    firms = kept(picks, SEEN, UNION, 7, "company", {"rival", "rival.example"})

    assert [(it.name, it.kind, it.country) for it in firms] == [("Brückenbetreiber", "company", "NL")]


def test_market_path_has_public_bodies_investors_and_companies_with_logos_and_the_step_the_facts_show(monkeypatch):
    def research(task, schema, max_searches, results):
        if schema is Firms:
            assert "Rival" in task
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        assert schema is Bodies
        assert "2. Validation:" in task
        if "venture capital funds" in task:
            entries = [
                body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [5]),
                body("Wagniskapital", VC, "DE", "Der Fonds investiert in Deep-Tech-Gründungen", [5, 6]),
            ]
            return Bodies(entries=entries), SEEN
        return Bodies(entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]), SEEN

    def complete(messages, schema):
        assert schema is Standing
        assert '2. - status: Prototyp [antrag.pdf, S. 4] "Ein Prototyp läuft."' in messages[0]["content"]
        return Standing(stage=2, fact=2)

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(logos, "logo", lambda url: f"logo of {url}")

    section = service.build(CONTEXT, REPORT)

    assert [(it.name, it.steps, it.logo) for it in section.bodies] == [("EXIST", [2], f"logo of {EXIST}")]
    assert [(it.name, it.kind, it.steps) for it in section.investors] == [("Wagniskapital", "investor", [5, 6])]
    assert [(it.name, it.kind) for it in section.companies] == [("Betreiber", "company")]
    assert section.here == Here(stage=2, quote="Ein Prototyp läuft.", source="antrag.pdf, S. 4")
    assert len(prompts.STEPS) == 6


@pytest.mark.parametrize("answer", [Standing(stage=0, fact=0), Standing(stage=7, fact=1), Standing(stage=2, fact=3)])
def test_the_project_is_placed_only_when_a_known_step_and_a_listed_fact_are_given(monkeypatch, answer):
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: answer)

    assert service.standing(REPORT) == Here()


def test_the_project_is_not_placed_without_facts(monkeypatch):
    monkeypatch.setattr(service.llm, "complete", lambda *args: pytest.fail("no facts to read"))

    assert service.standing(REPORT.model_copy(update={"profile": Profile()})) == Here()


def test_a_section_where_nothing_passed_the_checks_is_an_error_so_it_is_not_saved(monkeypatch):
    def research(task, schema, max_searches, results):
        return schema(entries=[pick("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat")]) if (
            schema is Firms
        ) else Bodies(entries=[body("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat", [1])]), {}

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema: Standing(stage=0, fact=0))

    with pytest.raises(RuntimeError, match="nothing passed"):
        service.build(CONTEXT, REPORT)


def test_the_projects_facts_are_read_while_the_web_is_searched(monkeypatch):
    meeting = threading.Barrier(4, timeout=2)

    def research(task, schema, max_searches, results):
        meeting.wait()
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        return Bodies(entries=[body("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat", [1])]), SEEN

    def standing(report):
        meeting.wait()
        return Here(stage=2, quote="Ein Prototyp läuft.", source="antrag.pdf, S. 4")

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service, "standing", standing)
    monkeypatch.setattr(logos, "logo", lambda url: None)

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.companies] == ["Betreiber"]
    assert section.here.stage == 2


def test_market_path_needs_a_core_asset(monkeypatch):
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("nothing to search for"))

    assert service.build(CONTEXT, REPORT.model_copy(update={"business_models": BusinessModels()})) == MarketPath()
