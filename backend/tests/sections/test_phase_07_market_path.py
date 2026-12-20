import threading
from urllib.error import HTTPError, URLError

import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import logos
from report_generator.sections.phase_00_profile.schemas import Concept, Fact, Profile, Source
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels
from report_generator.sections.phase_06_competition.schemas import Competition, Competitor
from report_generator.sections.phase_07_market_path import prompts, service
from report_generator.sections.phase_07_market_path.schemas import (
    Bodies,
    Entry,
    Firms,
    Help,
    Here,
    MarketPath,
    Pick,
    Requote,
    Standing,
)
from report_generator.sections.phase_07_market_path.utils import PUBLIC, UNION, kept
from report_generator.sections.schemas import Term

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
    overview=Overview(title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge", institutions=[Institution(name="HM")]),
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
        steps=[Help(step=n, quote=quote) for n in steps],
        does="Fördert Gründungen aus der Forschung.",
        quote=quote,
    )


def body(name, url, country, quote, steps):
    return pick(name, url, country, quote, steps=steps)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html></html>")
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema, thinking=True: schema())


def test_entries_whose_link_does_not_answer_are_dropped_but_sites_refusing_scripts_are_kept(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=0), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        if "venture capital funds" in task:
            return Bodies(entries=[body("Wagniskapital", VC, "DE", "Der Fonds investiert in Deep-Tech", [5])]), SEEN
        return Bodies(entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]), SEEN

    def fetched(url):
        if url == VC:
            raise HTTPError(url, 301, "redirect loop", {}, None)
        if url == FUND:
            raise HTTPError(url, 403, "Forbidden", {}, None)
        return b"<html></html>"

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "fetched", fetched)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.bodies] == ["EXIST"]
    assert section.investors == []
    assert [it.name for it in section.companies] == ["Betreiber"]


EVIDENCE = "https://quelle.example/artikel"
DEAD = "https://weg.example/artikel"


def entry(name, url, kind, source=EVIDENCE):
    return Entry(name=name, url=url, kind=kind, country="DE", does="d", quote="q", source=source)


HOME_PAGES = {
    EVIDENCE: b"<html><title>Artikel</title></html>",
    "https://www.werke.example/": b"<html><title>Stadtwerke Muster: Strom &amp; W\xc3\xa4rme</title></html>",
    "https://stadt.example/": b"<html><title>Rathaus \xe2\x80\x93 Landeshauptstadt Muster</title></html>",
    "https://www.hafen.example/": b"<html><title>Der Musterhafener Hafen | Hafen Musterhafen</title></html>",
    "https://www.port.example/": b"<html><title>Port of Musterdam | De haven</title></html>",
    "https://agentur.example/programm/gruendung": b"<html><title>Projekttr\xc3\xa4ger</title></html>",
    "https://www.fonds.example/": b"<html><title>Home | </title></html>",
    "https://www.musterhafen-port-authority.example/": b"<html><title>MPA</title></html>",
    "https://www.musterbahn.example/": b"<html><title>\nMB Konzern\n</title></html>",
}


@pytest.mark.parametrize(
    ("name", "url", "kind", "linked"),
    [
        (
            "Stadtwerke Muster",
            "https://www.werke.example/bruecken/sanierung.html",
            "company",
            ("https://www.werke.example/", True),
        ),
        ("Stadtwerke Muster", "https://stadt.example/infos/bruecke.html", "company", (EVIDENCE, False)),
        ("Musterhafen Port Authority", "https://www.hafen.example/magazin/zwilling", "company", (EVIDENCE, False)),
        (
            "Port of Musterdam Authority",
            "https://www.port.example/en/smart",
            "company",
            ("https://www.port.example/", True),
        ),
        (
            "Gründerstipendium",
            "https://agentur.example/programm/gruendung",
            "programme",
            ("https://agentur.example/programm/gruendung", True),
        ),
        ("Muster Ventures", "https://www.fonds.example/", "investor", ("https://www.fonds.example/", True)),
        (
            "Musterhafen Port Authority",
            "https://www.musterhafen-port-authority.example/de/",
            "company",
            ("https://www.musterhafen-port-authority.example/", True),
        ),
        ("Muster Bahn AG", "https://www.musterbahn.example/de", "company", ("https://www.musterbahn.example/", True)),
    ],
)
def test_an_entry_links_its_own_home_page_whose_title_names_it_else_the_page_of_its_quote(
    monkeypatch, name, url, kind, linked
):
    monkeypatch.setattr(service.web, "fetched", lambda address: HOME_PAGES[address])

    found = service.owned(entry(name, url, kind))

    assert (found.url, found.own) == linked


def test_an_entry_whose_home_page_does_not_name_it_is_dropped_only_when_its_quote_page_is_dead(monkeypatch):
    def fetched(address):
        if address in HOME_PAGES:
            return HOME_PAGES[address]
        raise URLError("Name or service not known")

    monkeypatch.setattr(service.web, "fetched", fetched)

    assert service.owned(entry("Stadtwerke Muster", "https://stadt.example/x", "company", DEAD)) is None


def test_only_an_entry_on_its_own_site_gets_the_logo_of_that_site(monkeypatch):
    section = MarketPath(
        companies=[
            entry("Stadtwerke Muster", "https://www.werke.example/", "company"),
            entry("Fremd", EVIDENCE, "company").model_copy(update={"own": False}),
        ]
    )
    monkeypatch.setattr(logos, "logo", lambda url: f"logo of {url}")

    tidied = service.tidy(section, "Titel")

    assert [it.logo for it in tidied.companies] == ["logo of https://www.werke.example/", ""]


def test_terms_everyone_knows_are_not_explained_even_when_the_model_lists_them(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=0), {}
        terms = [
            Term(term="KI", explanation="Künstliche Intelligenz"),
            Term(term="Deep-Tech", explanation="Technik aus der Forschung"),
            Term(term="Spin-offs", explanation="Ausgründungen"),
            Term(term="PropTech", explanation="Technik für Immobilien"),
        ]
        quote = "EXIST fördert forschungsbasierte Gründungen"
        does = "Fördert KI-, Deep-Tech- und PropTech-Spin-offs."
        entries = [pick("EXIST", EXIST, "DE", quote, steps=[2]).model_copy(update={"does": does})]
        return (Firms if schema is Firms else Bodies)(entries=entries, glossary=terms), SEEN

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    assert [it.term for it in service.build(CONTEXT, REPORT).glossary] == ["PropTech"]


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


def test_an_entry_keeps_only_its_first_three_steps_in_order():
    picks = [body("EIC", EIC, "EU", "The EIC funds deep tech start-ups", [6, 5, 6, 2, 1])]

    assert kept(picks, SEEN, PUBLIC, 5)[0].steps == [2, 5, 6]


def test_a_step_counts_only_with_its_own_quote_on_the_pages_of_the_entry():
    picks = [
        body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", []).model_copy(
            update={
                "steps": [
                    Help(step=2, quote="EXIST fördert forschungsbasierte Gründungen aus Hochschulen"),
                    Help(step=5, quote="EXIST zahlt Wagniskapital"),
                    Help(step=3, quote="I-Corps pays customer interviews"),
                ]
            }
        )
    ]

    assert kept(picks, SEEN, PUBLIC, 5)[0].steps == [2]


def test_a_quote_counts_on_a_page_that_names_the_entry_without_its_legal_form():
    seen = {
        "https://ir.konzern.example/about": {
            "title": "About us",
            "content": "Muster InfraGO operates the largest rail network in the country.",
        },
        "https://www.muster.example/": {"title": "Startseite", "content": "Willkommen."},
    }
    picks = [
        pick(
            "Muster InfraGO AG", "https://www.muster.example/", "DE", "Muster InfraGO operates the largest rail network"
        )
    ]

    assert [it.name for it in kept(picks, seen, UNION, 5, "company")] == ["Muster InfraGO AG"]


def test_an_organisation_or_group_is_listed_once_with_the_first_of_its_entries():
    rows = [
        ("Deutsche Bahn AG", "https://www.bahn.example/"),
        ("DB Systemtechnik", "https://www.db-systemtechnik.example/"),
        ("Siemens", "https://www.siemens.example/"),
        ("Siemens Mobility", "https://www.mobility.example/"),
        ("UnternehmerTUM", "https://www.utum.example/"),
        ("XPRENEURS", "https://accelerator.utum.example/xpreneurs"),
        ("Bayern Innovativ", "https://www.innovativ.example/"),
        ("Bayern Kapital", "https://www.kapital.example/"),
    ]
    seen = {url: {"title": name, "content": f"{name} betreibt viele Brücken."} for name, url in rows}
    picks = [pick(name, url, "DE", f"{name} betreibt viele Brücken") for name, url in rows]

    assert [it.name for it in kept(picks, seen, UNION, 10, "company")] == [
        "Deutsche Bahn AG",
        "Siemens",
        "UnternehmerTUM",
        "Bayern Innovativ",
        "Bayern Kapital",
    ]


def test_a_quote_counts_on_the_own_page_read_in_full_but_that_page_does_not_make_its_link_shown():
    seen = {"https://news.example/a": {"title": "News", "content": "Siehe https://www.exist.example/ für mehr."}}
    read = {
        "https://www.exist.example/": {"title": "EXIST", "content": "EXIST fördert Ausgründungen aus Hochschulen."},
        "https://invented.example/": {"title": "Erfunden", "content": "Erfunden fördert Gründungen."},
    }
    picks = [
        pick("EXIST", "https://www.exist.example/", "DE", "EXIST fördert Ausgründungen", steps=[2]),
        pick("Erfunden", "https://invented.example/", "DE", "Erfunden fördert Gründungen"),
    ]

    bodies = kept(picks, seen, PUBLIC, 5, read=read)

    assert [(it.name, it.source, it.steps) for it in bodies] == [("EXIST", "https://www.exist.example/", [2])]


def test_the_own_pages_of_the_picks_are_read_as_text_for_the_checks(monkeypatch):
    pages = {
        "https://www.exist.example/": b"<html><head><title>EXIST &amp; mehr</title><script>var x = 1;</script>"
        b"<style>p {}</style></head><body><p>EXIST f\xc3\xb6rdert</p><p>Ausgr\xc3\xbcndungen.</p></body></html>"
    }

    def fetched(url):
        if url in pages:
            return pages[url]
        raise URLError("Name or service not known")

    monkeypatch.setattr(service.web, "fetched", fetched)
    picks = [pick("EXIST", "https://www.exist.example/", "DE", "q"), pick("Weg", "https://weg.example/", "DE", "q")]

    assert service.read(picks) == {
        "https://www.exist.example/": {"content": "EXIST & mehr EXIST fördert Ausgründungen."}
    }


def test_a_quote_not_found_is_taken_again_from_the_own_page_read_in_full_and_checked_like_any_other(monkeypatch):
    own = "https://www.eic.example/accelerator"
    picks = [
        pick("EIC Accelerator", own, "EU", "The EIC funds companies with up to 2.5 million."),
        pick("Erfunden", "https://invented.example/", "EU", "Erfunden pays everything."),
        pick("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen"),
    ]
    read = {
        own: {"url": own, "title": "EIC", "content": "The EIC Accelerator supports single companies. Apply now."},
        "https://invented.example/": {"url": "https://invented.example/", "title": "E", "content": "Nothing here."},
    }
    asked = []

    def complete(messages, schema):
        asked.append(messages[0]["content"])
        if "EIC Accelerator" in messages[0]["content"]:
            return Requote(quote="The EIC Accelerator supports single companies.")
        return Requote(quote="Erfunden pays everything.")

    monkeypatch.setattr(service.llm, "complete", complete)

    fixed = service.requoted(picks, SEEN, read)

    assert [it.quote for it in fixed] == [
        "The EIC Accelerator supports single companies.",
        "Erfunden pays everything.",
        "EXIST fördert forschungsbasierte Gründungen",
    ]
    assert len(asked) == 2
    assert "Apply now." in asked[0]
    seen = SEEN | {
        own: {"title": "EIC", "content": "Kurz."},
        "https://invented.example/": {"title": "E", "content": "x"},
    }
    assert [it.name for it in kept(fixed, seen, UNION, 5, read=read)] == ["EIC Accelerator", "EXIST"]


def test_a_page_naming_an_organisation_by_its_initials_holds_its_quotes():
    seen = {
        "https://eic.example/": {"title": "European Innovation Council", "content": "Start."},
        "https://news.example/eic": {"title": "News", "content": "The EIC funds start-ups to scale up."},
    }
    picks = [
        pick("European Innovation Council", "https://eic.example/", "EU", "The EIC funds start-ups", steps=[5]),
    ]

    assert kept(picks, seen, PUBLIC, 5)[0].steps == [5]


def test_the_projects_own_institutions_and_funders_are_not_listed_as_bodies(monkeypatch):
    report = REPORT.model_copy(
        update={
            "overview": Overview(
                title="T",
                subtitle="s",
                institutions=[
                    Institution(name="Hochschule Muster University of Applied Sciences"),
                    Institution(name="Muster Stiftung", role="funder"),
                ],
            )
        }
    )
    seen = {
        "https://hs.example/": {"title": "Hochschule Muster", "content": "Hochschule Muster fördert Patente."},
        "https://stiftung.example/": {"title": "Muster Stiftung", "content": "Muster Stiftung fördert Forschung."},
        "https://gruender.example/": {"title": "Gründerzentrum", "content": "Gründerzentrum Muster berät Teams."},
    }

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=0), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        entries = [
            pick("Hochschule Muster", "https://hs.example/", "DE", "Hochschule Muster fördert Patente"),
            pick("Muster Stiftung", "https://stiftung.example/", "DE", "Muster Stiftung fördert Forschung"),
            pick("Gründerzentrum Muster", "https://gruender.example/", "DE", "Gründerzentrum Muster berät Teams"),
        ]
        return Bodies(entries=entries), seen

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    assert [it.name for it in service.build(CONTEXT, report).bodies] == ["Gründerzentrum Muster"]


def test_only_the_first_entries_up_to_the_limit_are_kept():
    seen = {f"https://eu{n}.example/": {"title": f"EU {n}", "content": f"Fonds{n} funds start-ups."} for n in range(8)}
    picks = [body(f"Fonds{n}", f"https://eu{n}.example/", "EU", f"Fonds{n} funds start-ups", [5]) for n in range(8)]

    assert len(kept(picks, seen, PUBLIC, 5)) == 5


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
    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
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

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: f"logo of {url}")

    section = service.build(CONTEXT, REPORT)

    assert [(it.name, it.steps, it.logo) for it in section.bodies] == [("EXIST", [2], f"logo of {EXIST}")]
    assert [(it.name, it.kind, it.steps) for it in section.investors] == [("Wagniskapital", "investor", [5, 6])]
    assert [(it.name, it.kind) for it in section.companies] == [("Betreiber", "company")]
    assert section.here == Here(stage=2, quote="Ein Prototyp läuft.", source="antrag.pdf, S. 4")
    assert len(prompts.STEPS) == 6


NEWS = "https://news.example/projekt-gefoerdert/"
GRANT = "Die Förderung ist auf vier Jahre angelegt."
PILOT = "Das Team testet den Zwilling seit Mai an einer Autobahnbrücke."
NEWS_SEEN = {NEWS: {"title": "Projekt gefördert", "content": f"{GRANT} {PILOT}"}}
WEB_FACT = Fact(topic="budget", value="2 Mio. €", source="https://news.example/... p.1", quote=GRANT)


def test_the_step_reads_the_project_page_and_own_documents_and_a_quote_from_the_page_places_it(monkeypatch):
    site, page = "https://uni.example/projekt", "Laufzeit: 2024 - 2030. Der Prototyp läuft beim Industriepartner."
    canvas = Document(name="canvas_rival.pdf", pages=[Page(number=1, text="Rival verkauft Kerne in Serie.")])
    documents = [canvas, Document(name=site, pages=[Page(number=1, text=page)])]
    context = CONTEXT.model_copy(update={"documents": documents, "project_url": site, "project_page": page})
    background = Source(name="canvas_rival.pdf", kind="other", about="Wettbewerber", own=False)
    report = REPORT.model_copy(update={"profile": REPORT.profile.model_copy(update={"documents": [background]})})
    tasks = []

    def research(task, schema, max_searches, results, thinking=True):
        tasks.append(task)
        return Standing(stage=2, quote="Der Prototyp läuft beim Industriepartner."), {}

    monkeypatch.setattr(service.web, "research", research)

    here = service.standing(context, report)

    assert f"# Project page {site}\n{page}" in tasks[0]
    assert "Rival verkauft" not in tasks[0]
    assert (here.stage, here.source) == (2, site)


def test_the_step_is_searched_with_the_facts_and_backed_by_the_document_of_the_fact_holding_its_quote(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        assert schema is Standing
        assert max_searches == service.STANDING_SEARCHES
        assert '- status: Prototyp [antrag.pdf, S. 4] "Ein Prototyp läuft."' in task
        assert "2. Validation:" in task
        return Standing(stage=2, quote="Ein  Prototyp läuft."), {}

    monkeypatch.setattr(service.web, "research", research)

    assert service.standing(CONTEXT, REPORT) == Here(stage=2, quote="Ein Prototyp läuft.", source="antrag.pdf, S. 4")


PAPER = Document(
    name="paper.pdf", pages=[Page(number=1, text="The framework is currently validated on real structures.")]
)


def test_the_step_may_quote_a_project_document_the_task_shows(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        assert "The framework is currently validated on real structures." in task
        return Standing(stage=2, quote="The framework is currently validated on real structures."), {}

    monkeypatch.setattr(service.web, "research", research)
    context = CONTEXT.model_copy(update={"documents": [PAPER]})

    here = service.standing(context, REPORT)

    assert here == Here(stage=2, quote="The framework is currently validated on real structures.", source="paper.pdf")


def test_a_link_written_after_the_quote_is_not_part_of_it(monkeypatch):
    quote = "Ein Prototyp läuft. [https://hm.example/projekt]"
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=2, quote=quote), {}))

    assert service.standing(CONTEXT, REPORT) == Here(stage=2, quote="Ein Prototyp läuft.", source="antrag.pdf, S. 4")


def test_companies_the_documents_name_also_by_initials_are_marked_as_contacts(monkeypatch):
    pitch = Document(name="pitch.pdf", pages=[Page(number=9, text="Bestehende Kontakte: DB, Max Bögl")])
    context = CONTEXT.model_copy(update={"documents": [pitch]})
    bahn = "https://www.bahn.example/"
    seen = SEEN | {bahn: {"title": "Deutsche Bahn", "content": "Die Bahn prüft ihre Brücken jedes Jahr."}}
    tasks = []

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Firms:
            tasks.append(task)
            entries = [
                pick("Deutsche Bahn", bahn, "DE", "Die Bahn prüft ihre Brücken jedes Jahr"),
                pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken"),
            ]
            return Firms(entries=entries), seen
        return Bodies(entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]), SEEN

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.llm, "complete", lambda *args, **kwargs: pytest.fail("contacts need no model call"))
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html><title>Deutsche Bahn</title></html>")
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(context, REPORT)

    assert "Max Bögl" not in tasks[0]
    assert [(it.name, it.contact) for it in section.companies] == [("Deutsche Bahn", True), ("Betreiber", False)]
    assert (service.RESULTS_PER_SEARCH, service.COMPANY_SEARCHES) == (5, 20)


def test_a_quote_of_a_web_fact_links_the_search_result_holding_it_not_the_address_the_fact_names(monkeypatch):
    report = REPORT.model_copy(update={"profile": Profile(facts=[WEB_FACT])})
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=3, quote=PILOT), NEWS_SEEN))

    assert service.standing(CONTEXT, report) == Here(stage=3, quote=PILOT, source=NEWS)


@pytest.mark.parametrize(
    "answer",
    [
        Standing(stage=0, quote=""),
        Standing(stage=7, quote=PILOT),
        Standing(stage=5, quote="Das Projekt hat Geld eingesammelt."),
        Standing(stage=5, quote=GRANT),
    ],
)
def test_the_project_is_placed_only_on_a_known_step_with_a_quote_from_a_document_fact_or_a_result(monkeypatch, answer):
    report = REPORT.model_copy(update={"profile": Profile(facts=[WEB_FACT])})
    monkeypatch.setattr(service.web, "research", lambda *args: (answer, {}))
    monkeypatch.setattr(service.llm, "complete", lambda *args, **kwargs: pytest.fail("the step is not asked again"))

    assert service.standing(CONTEXT, report) == Here()


def test_the_project_is_placed_from_the_web_without_facts(monkeypatch):
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=3, quote=PILOT), NEWS_SEEN))

    assert service.standing(CONTEXT, REPORT.model_copy(update={"profile": Profile()})).source == NEWS


def test_a_section_where_nothing_passed_the_checks_is_an_error_so_it_is_not_saved(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=0, quote=""), {}
        return schema(entries=[pick("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat")]) if (
            schema is Firms
        ) else Bodies(entries=[body("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat", [1])]), {}

    monkeypatch.setattr(service.web, "research", research)

    with pytest.raises(RuntimeError, match="nothing passed"):
        service.build(CONTEXT, REPORT)


def test_an_address_written_without_https_counts_as_the_web_address_the_results_show(monkeypatch):
    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", "fund.example/", "DE", "Das Unternehmen betreibt viele")]), SEEN
        return Bodies(entries=[body("EXIST", "www.exist.example", "DE", "EXIST fördert forschungsbasierte", [2])]), SEEN

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [(it.name, it.url) for it in section.bodies] == [("EXIST", "https://www.exist.example")]
    assert [(it.name, it.url) for it in section.companies] == [("Betreiber", FUND)]


FUNDS = {
    f"https://fonds{n}.example/": {"title": f"Fonds{n}", "content": f"Fonds{n} investiert in Gründungen."}
    for n in range(5)
}


def fund(n):
    return pick(
        f"Fonds{n}", f"https://fonds{n}.example/", "DE", f"Fonds{n} investiert in Gründungen", kind="organisation"
    )


def test_fewer_than_three_investors_are_searched_again_without_the_names_tried_and_never_fail(monkeypatch):
    asked = []

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        if "venture capital funds" not in task:
            return Bodies(
                entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]
            ), SEEN
        asked.append(task)
        if len(asked) == 1:
            return Bodies(entries=[fund(0), pick("Erfunden", "https://invented.example", "DE", "Erfunden")]), FUNDS
        return Bodies(entries=[fund(0), fund(1)]), FUNDS

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.investors] == ["Fonds0", "Fonds1"]
    assert len(asked) == 2
    assert "Fonds0, Erfunden" in asked[1]
    assert "suggested before, never list them: none." in " ".join(asked[0].split())


def test_fewer_than_six_companies_are_searched_again_without_the_names_tried(monkeypatch):
    asked = []
    firms = {
        f"https://firma{n}.example/": {"title": f"Firma{n}", "content": f"Firma{n} betreibt Brücken."} for n in (1, 2)
    }

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Bodies:
            return Bodies(
                entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]
            ), SEEN
        asked.append(task)
        if len(asked) == 1:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        again = [pick(f"Firma{n}", url, "DE", f"Firma{n} betreibt Brücken") for n, url in zip((1, 2), firms)]
        return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken"), *again]), firms

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "opened", lambda url: "<title></title>")
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.companies] == ["Betreiber", "Firma1", "Firma2"]
    assert len(asked) == 2
    assert "suggested before, never list them: Betreiber." in " ".join(asked[1].split())
    assert service.MIN_COMPANIES == 6


def test_a_list_the_model_fails_on_is_searched_again_or_left_out_and_never_fails_the_report(monkeypatch):
    asked = []

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        if "venture capital funds" in task:
            asked.append(task)
            if len(asked) == 2:
                return Bodies(entries=[fund(0), fund(1), fund(2)]), FUNDS
        raise TimeoutError("more than 70000 characters")

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert section.bodies == []
    assert [it.name for it in section.investors] == ["Fonds0", "Fonds1", "Fonds2"]
    assert "suggested before, never list them: none." in " ".join(asked[1].split())


def test_every_entry_says_in_german_what_it_does():
    for task in (service.prompts.BODY_TASK, service.prompts.INVESTOR_TASK, service.prompts.COMPANY_TASK):
        assert "does (" in task
        assert "in German" in task.split("does (", 1)[1].split(")", 1)[0]


def test_enough_investors_need_no_second_search(monkeypatch):
    asked = []

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        if "venture capital funds" not in task:
            return Bodies(
                entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]
            ), SEEN
        asked.append(task)
        return Bodies(entries=[fund(0), fund(1), fund(2)]), FUNDS

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    assert len(service.build(CONTEXT, REPORT).investors) == 3
    assert len(asked) == 1


def test_bodies_investors_and_companies_are_searched_for_how_the_project_works_as_a_whole(monkeypatch):
    asked = []
    concept = Concept(novelty="photos update the bridge model", novelty_quote="q")
    report = REPORT.model_copy(update={"profile": REPORT.profile.model_copy(update={"concept": concept})})

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft."), {}
        asked.append(" ".join(task.split()))
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        return Bodies(entries=[fund(0), fund(1), fund(2)]), FUNDS

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    service.build(CONTEXT, report)

    assert len(asked) >= 3
    assert all("What is new: photos update the bridge model" in task for task in asked)
    assert all("never for only one of its parts" in task for task in asked)


def test_the_projects_facts_are_read_while_the_web_is_searched(monkeypatch):
    meeting = threading.Barrier(4, timeout=2)
    first_round = iter(range(3))

    def research(task, schema, max_searches, results, thinking=True):
        if next(first_round, None) is not None:
            meeting.wait()
        if schema is Firms:
            return Firms(entries=[pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken")]), SEEN
        return Bodies(entries=[body("Erfunden", "https://invented.example", "DE", "Erfundenes Zitat", [1])]), SEEN

    def standing(context, report):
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
