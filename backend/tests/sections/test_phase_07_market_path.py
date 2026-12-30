import threading
from urllib.error import HTTPError, URLError

import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import logos
from report_generator.sections.phase_00_profile.schemas import Concept, Fact, Profile, Source
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels
from report_generator.sections.phase_06_competition.schemas import Competition, Competitor
from report_generator.sections.phase_07_market_path import prompts, service
from report_generator.sections.phase_07_market_path import utils as phase_utils
from report_generator.sections.phase_07_market_path.schemas import (
    Bodies,
    Claim,
    Entry,
    Firms,
    Help,
    Here,
    MarketPath,
    Pick,
    Reached,
    Requote,
    Standing,
    Verdict,
)
from report_generator.sections.phase_07_market_path.utils import PUBLIC, UNION, acquainted, kept, supported
from report_generator.sections.schemas import Term

EXIST = "https://www.exist.example/"


EIC = "https://eic.example/"


BPI = "https://www.bpifrance.example/"


ICORPS = "https://www.nsf.example/icorps"


FUND = "https://fund.example/"


VC = "https://wagniskapital-fonds.example/"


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
            Fact(topic="status", value="Prototyp", source="antrag.pdf, S. 4", quote="Ein Prototyp läuft im Labor."),
        ]
    ),
    competition=Competition(competitors=[Competitor(name="Rival", url=RIVAL, business_model="b")]),
)


CONTEXT = Context(id="c1", title="x", files=[], documents=[])


STATE = "Ein erstes Muster läuft im Labor."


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


def agreeing(messages, schema, thinking=True):
    """The model agrees with every step and entry and answers all else with the defaults."""
    if schema is Claim:
        return Claim(fits=True, does="Fördert Gründungen aus der Forschung.")
    return Verdict(fits=True, summary=STATE) if schema is Verdict else schema()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html></html>")
    monkeypatch.setattr(service.web, "searched", lambda query, results, domains=(): [])
    monkeypatch.setattr(service.llm, "complete", agreeing)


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


NEWS = "https://news.example/projekt-gefoerdert/"


GRANT = "Die Förderung ist auf vier Jahre angelegt."


PILOT = "Das Team testet den Zwilling seit Mai an einer Autobahnbrücke."


NEWS_SEEN = {NEWS: {"url": NEWS, "title": "Projekt gefördert", "content": f"{GRANT} {PILOT}"}}


WEB_FACT = Fact(topic="budget", value="2 Mio. €", source="https://news.example/... p.1", quote=GRANT)


PAGE = "https://partner.example/projekt"


NOTE = "There are no publications at present."


PARTNER_SEEN = {PAGE: {"url": PAGE, "title": "Projekt", "content": f"Publications {NOTE} {PILOT}"}}


FUNDS = {
    f"https://fonds{n}.example/": {"title": f"Fonds{n}", "content": f"Fonds{n} investiert in Gründungen."}
    for n in range(5)
}


def researching(entries):
    """A fake web.research() that takes each kind's entries from its answer function; returns the tasks given."""
    tasks = {"public": [], "investor": [], "company": []}

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft im Labor."), {}
        kind = "company" if schema is Firms else "investor" if "important private investors" in task else "public"
        tasks[kind].append(" ".join(task.split()))
        picks = entries(kind, len(tasks[kind]), task)
        shown = {pick.url: {"title": pick.name, "content": f"{pick.name}: {pick.quote}."} for pick in picks}
        return schema.model_construct(entries=picks, glossary=[]), shown

    return research, tasks


def fund(n, kind="organisation"):
    return pick(f"Fonds{n}", f"https://fonds{n}.example/", "DE", f"Fonds{n} investiert in Gründungen", kind=kind)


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
        ("Muster Ventures", "https://www.fonds.example/", "investor", (EVIDENCE, False)),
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

    found = phase_utils.owned(entry(name, url, kind))

    assert (found.url, found.own) == linked


def test_an_entry_whose_home_page_does_not_name_it_is_dropped_only_when_its_quote_page_is_dead(monkeypatch):
    def fetched(address):
        if address in HOME_PAGES:
            return HOME_PAGES[address]
        raise URLError("Name or service not known")

    monkeypatch.setattr(service.web, "fetched", fetched)

    assert phase_utils.owned(entry("Stadtwerke Muster", "https://stadt.example/x", "company", DEAD)) is None


def test_an_entry_from_an_article_links_the_own_site_one_search_finds(monkeypatch):
    found = ["https://stadt.example/x", "https://presse.example/muster", "https://www.stadtwerke-muster.example/start"]
    homes = HOME_PAGES | {
        "https://quelle.example/": b"<html><title>Quelle</title></html>",
        "https://presse.example/": b"<html><title>Stadtwerke Muster in der Presse</title></html>",
        "https://www.stadtwerke-muster.example/": b"<html><title>Stadtwerke Muster</title></html>",
    }
    queries = []

    def searched(query, results):
        queries.append(query)
        return [{"url": url} for url in found]

    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", searched)

    linked = phase_utils.owned(entry("Stadtwerke Muster", EVIDENCE, "company"))

    assert (linked.url, linked.own) == ("https://www.stadtwerke-muster.example/", True)
    assert queries == ["Stadtwerke Muster DE website"]


def test_a_copy_of_a_site_on_another_ones_subdomain_is_replaced_by_the_real_site(monkeypatch):
    homes = {
        "https://musterfonds3.kopien.example/": b"<html><title>Musterfonds</title></html>",
        "https://www.musterfonds.example/": b"<html><title>Musterfonds</title></html>",
    }
    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", lambda query, results: [{"url": url} for url in found])
    copied = entry("Musterfonds", "https://musterfonds3.kopien.example/feed", "investor")

    found = list(homes)
    assert phase_utils.owned(copied).url == "https://www.musterfonds.example/"
    found = []
    assert phase_utils.owned(copied).url == "https://musterfonds3.kopien.example/"
    assert phase_utils.addressed("Muster Ltd", "https://www.muster.co.uk/")
    assert not phase_utils.addressed("Muster", "https://muster.kopien.example/")


def test_a_site_without_a_title_or_with_letters_of_the_name_only_is_not_taken_for_the_own_one(monkeypatch):
    homes = {EVIDENCE: b"<html><title>Artikel</title></html>", "https://quelle.example/": b"<title>Quelle</title>"}
    homes |= {url: b"<html></html>" for url in ("https://www.u2valencia.example/", "https://u2v.example/")}
    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", lambda query, results: [{"url": url} for url in list(homes)[2:]])

    linked = phase_utils.owned(entry("U2V", EVIDENCE, "investor"))

    assert (linked.url, linked.own) == (EVIDENCE, False)
    assert not phase_utils.addressed("U2V", "https://www.u2valencia.example/")
    assert phase_utils.addressed("U2V", "https://u2v.example/")


@pytest.mark.parametrize(
    ("name", "site", "text", "own"),
    [
        ("MB i Ventures", "https://www.mbiventures.example/", "MB i Ventures finanziert Gründer", True),
        ("X2V (Muster2Ventures)", "https://x2v.example/", "Das Team von X2V", True),
        ("Muster PropTech Fund", "https://muster-proptech.example/", "Der Muster PropTech Fund", True),
        (
            "Musterstrom Ventures",
            "https://musterstrom.example/",
            "Musterstrom liefert Strom, Musterstrom Ventures",
            False,
        ),
        ("MB i Ventures", "https://www.mbiventures.example/", "Diese Adresse steht zum Verkauf", False),
    ],
)
def test_a_home_page_titled_with_a_slogan_is_the_own_one_if_its_address_is_the_whole_name(
    monkeypatch, name, site, text, own
):
    homes = {site: f"<title>Technik vom ersten Tag an</title><p>{text}</p>".encode(), EVIDENCE: HOME_PAGES[EVIDENCE]}
    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", lambda query, results: [])

    linked = phase_utils.owned(entry(name, site, "investor"))

    assert (linked.url, linked.own) == ((site, True) if own else (EVIDENCE, False))


@pytest.mark.parametrize(
    ("name", "site", "text", "own"),
    [
        ("Musa Kliniken", "https://www.musa.example/", "Die Musa Kliniken betreiben 40 Häuser", True),
        ("Musa Deutschland", "https://www.musa.example/", "Musa pflegt Menschen", True),
        ("Quirómusa", "https://www.quiromusa.example/", "Quirómusa, grupo hospitalario", True),
        ("Musa Kliniken", "https://www.musa.example/", "Musa Biotechnology", False),
        ("Musa Kliniken", "https://www.kliniken.example/", "Portal für Musa Kliniken und andere", False),
        ("Musa Kliniken", "https://www.amusant.example/", "Musa Kliniken", False),
    ],
)
def test_a_company_is_linked_to_the_site_named_after_its_first_word_that_names_it(monkeypatch, name, site, text, own):
    homes = {site: f"<title>Startseite für alle</title><p>{text}</p>".encode(), EVIDENCE: HOME_PAGES[EVIDENCE]}
    homes["https://quelle.example/"] = b"<title>Quelle</title>"
    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", lambda query, results: [{"url": site}])

    linked = phase_utils.owned(entry(name, EVIDENCE, "company"))

    assert (linked.url, linked.own) == ((site, True) if own else (EVIDENCE, False))


def test_a_programme_links_the_page_that_names_it_instead_of_another_topic_of_the_same_site(monkeypatch):
    ocean, news, right = (f"https://eic.union.example/{it}" for it in ("ocean", "news-of-the-year-2026", "accelerator"))
    pages = {
        ocean: b"<title>Restore our Ocean</title>",
        news: b"<title>News on the EIC Accelerator</title>",
        right: b"<title>EIC Accelerator</title>",
    }
    asked = []

    def searched(query, results, domains=()):
        asked.append((query, domains))
        return [{"url": url} for url in found]

    monkeypatch.setattr(service.web, "fetched", lambda address: pages[address])
    monkeypatch.setattr(service.web, "searched", searched)

    found = [ocean, news, right]
    assert phase_utils.owned(entry("EIC Accelerator", ocean, "programme")).url == right
    assert asked == [("EIC Accelerator", ("union.example",))]
    assert phase_utils.owned(entry("EIC Accelerator", right, "programme")).url == right
    assert len(asked) == 1
    found = []
    assert phase_utils.owned(entry("EIC Accelerator", ocean, "programme")).url == ocean


def test_a_company_no_search_finds_is_linked_to_the_site_named_after_it_if_that_shows_its_full_name(monkeypatch):
    shown = "<title>Startseite</title><p>Impressum: Musterwerke Süd AG</p>".encode()
    homes = {EVIDENCE: HOME_PAGES[EVIDENCE], "https://quelle.example/": b"<title>Quelle</title>"}
    homes["https://www.musterwerkesued.de/"] = shown
    blocked = "https://www.musterkliniken.de/"

    def fetched(address):
        if address == blocked:
            raise HTTPError(address, 403, "Forbidden", {}, None)
        if address in homes:
            return homes[address]
        raise URLError("Name or service not known")

    monkeypatch.setattr(service.web, "fetched", fetched)
    monkeypatch.setattr(service.web, "searched", lambda query, results: [])

    assert phase_utils.owned(entry("Musterwerke Süd AG", EVIDENCE, "company")).url == "https://www.musterwerkesued.de/"
    assert not phase_utils.owned(entry("Musterkliniken GmbH", EVIDENCE, "company")).own
    homes["https://www.musterwerkesued.de/"] = b"<title>Domain zu verkaufen</title>"
    assert not phase_utils.owned(entry("Musterwerke Süd AG", EVIDENCE, "company")).own


def test_a_site_found_by_search_counts_when_it_blocks_us_and_is_linked_at_its_main_address(monkeypatch):
    main, press, dead = (
        f"https://{it}/" for it in ("www.musterauto.example", "presse.musterauto.example", "x.example")
    )

    def fetched(address):
        if address in (main, press):
            raise HTTPError(address, 403, "Forbidden", {}, None)
        raise URLError("Name or service not known")

    monkeypatch.setattr(service.web, "fetched", fetched)
    monkeypatch.setattr(service.web, "searched", lambda query, results: [{"url": dead}, {"url": f"{press}news"}])

    assert phase_utils.homepage(entry("Muster Auto", EVIDENCE, "company")) == main


def test_a_programme_linked_to_a_ministrys_home_page_gets_the_page_on_the_site_named_after_it(monkeypatch):
    ministry, blog = "https://www.ministerium.example/", "https://blog.example/exist-gruenderstipendium"
    right = "https://www.exist.example/gruenderstipendium"
    title = "<title>EXIST-Gründerstipendium</title>".encode()
    pages = {ministry: b"<title>Ministerium</title>", blog: title, right: title}
    monkeypatch.setattr(service.web, "fetched", lambda address: pages[address])
    monkeypatch.setattr(
        service.web, "searched", lambda query, results, domains=(): [] if domains else [{"url": it} for it in pages]
    )

    assert phase_utils.owned(entry("EXIST-Gründerstipendium", ministry, "programme")).url == right

    monkeypatch.setattr(service.web, "searched", lambda query, results, domains=(): [])
    assert phase_utils.owned(entry("EXIST-Gründerstipendium", ministry, "programme", blog)).url == blog


def test_a_page_without_a_title_is_the_own_one_only_if_its_address_names_the_entry(monkeypatch):
    homes = {"https://startportal.example/": b"<html></html>", EVIDENCE: HOME_PAGES[EVIDENCE]}
    homes |= dict.fromkeys(("https://ananda.example/", "https://www.htgf.example/"), b"<html></html>")
    monkeypatch.setattr(service.web, "fetched", lambda address: homes[address])
    monkeypatch.setattr(service.web, "searched", lambda query, results: [])

    linked = phase_utils.owned(entry("Ananda Impact Ventures", "https://startportal.example/fund", "investor"))

    assert (linked.url, linked.own) == (EVIDENCE, False)
    assert phase_utils.owned(entry("Ananda Impact Ventures", "https://ananda.example/", "investor")).own
    assert phase_utils.owned(entry("High-Tech Gründerfonds", "https://www.htgf.example/", "investor")).own


def test_a_failed_new_quote_keeps_the_pick_and_never_stops_the_run(monkeypatch):
    def complete(messages, schema):
        raise TimeoutError("gateway")

    monkeypatch.setattr(service.llm, "complete", complete)
    chosen = pick("Fonds", VC, "DE", "steht nirgends")

    assert service.requote(chosen, {}, {VC: {"content": "Der Fonds investiert."}}) == chosen


def test_companies_without_a_site_of_their_own_only_fill_up_a_short_list(monkeypatch):
    kind = service.COMPANIES._replace(least=3, most=4)
    first, second = ["Eigen A", "Fremd B", "Fremd C"], ["Eigen D"]
    answers = [Firms(entries=[pick(name, FUND, "DE", "q") for name in names]) for names in (first, second)]
    tasks = []

    def researched(kind, focus, searches, base):
        tasks.append(base)
        return answers[len(tasks) - 1], {}

    def listed(picks, seen, kind, skip, base):
        return [entry(it.name, f"https://{it.name[-1]}.example/", "company") for it in picks]

    monkeypatch.setattr(service, "researched", researched)
    monkeypatch.setattr(service, "checked", listed)
    monkeypatch.setattr(phase_utils, "owned", lambda it: it.model_copy(update={"own": it.name.startswith("Eigen")}))

    entries, _ = service.gathered(kind, ["Kliniken"], {}, set())

    assert [it.name for it in entries] == ["Eigen A", "Eigen D", "Fremd B"]
    assert tasks[1]["tried"] == "Eigen A, Fremd B, Fremd C"


def test_an_investor_without_a_site_of_its_own_is_not_listed(monkeypatch):
    monkeypatch.setattr(phase_utils, "owned", lambda it: it.model_copy(update={"own": it.name == "Fonds"}))
    entries = [entry("Fonds", EVIDENCE, "investor"), entry("Aktion", EVIDENCE, "investor")]
    entries.append(entry("Werke", EVIDENCE, "company"))

    assert [it.name for it in phase_utils.live(entries)] == ["Fonds", "Werke"]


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
        entries = [pick("EXIST", EXIST, "DE", quote, steps=[2])]
        return (Firms if schema is Firms else Bodies)(entries=entries, glossary=terms), SEEN

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    claim = Claim(fits=True, does="Fördert KI-, Deep-Tech- und PropTech-Spin-offs.")
    monkeypatch.setattr(
        service.llm,
        "complete",
        lambda messages, schema: claim if schema is Claim else agreeing(messages, schema),
    )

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


def test_a_body_on_the_site_of_the_union_counts_as_one_of_the_union_and_a_dropped_one_says_why(caplog):
    site = "https://eic.ec.europa.eu/"
    seen = {site: {"title": "EIC", "content": "The EIC funds deep tech start-ups."}}
    caplog.set_level("INFO")

    assert [it.country for it in kept([body("EIC", site, "BE", "The EIC funds deep tech", [])], seen, PUBLIC, 5)] == [
        "EU"
    ]
    assert (
        kept(
            [body("BPI", BPI, "FR", "BPI France finances", []), body("EXIST", EXIST, "DE", "Fehlt hier", [])],
            SEEN,
            PUBLIC,
            5,
        )
        == []
    )
    assert "dropped 'BPI', its country is 'FR'" in caplog.text
    assert "dropped 'EXIST', 'Fehlt hier' is in no source on it" in caplog.text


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


def test_companies_named_in_one_article_are_all_kept_but_a_body_and_its_programme_are_one():
    article = "https://presse.example/groesste-ketten"
    names = ["Muster Kliniken", "Beispiel Kliniken", "Muster Kliniken GmbH"]
    seen = {article: {"title": "Die Größten", "content": " ".join(f"{name} betreibt viele Häuser." for name in names)}}
    picks = [pick(name, article, "DE", f"{name} betreibt viele Häuser") for name in names]

    assert [it.name for it in kept(picks, seen, UNION, 10, "company")] == names[:2]
    assert [it.name for it in kept(picks, seen, PUBLIC, 10)] == names[:1]


def test_an_entry_is_described_from_its_passage_and_dropped_if_that_does_not_support_it(monkeypatch):
    content = "Vorher. Messer AG hat einen digitalen Campus mit Kantine. Nachher."
    seen = {RIVAL: {"title": "Karriere", "content": content}, FUND: {"title": "Bahn", "content": "Bahn SE fährt Züge."}}
    picks = [
        pick("Messer AG", RIVAL, "DE", "Messer AG hat einen digitalen Campus"),
        pick("Bahn SE", FUND, "DE", "Bahn SE fährt Züge"),
    ]
    asked = []

    def complete(messages, schema):
        asked.append(messages[0]["content"])
        return Claim(fits="Messer AG" not in asked[-1], does="Fährt Züge.")

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html>Seite im Ganzen</html>")

    found = service.checked(picks, seen, service.COMPANIES, set(), {"asset": "Zwilling für Brücken"})

    assert [(it.name, it.does) for it in found] == [("Bahn SE", "Fährt Züge.")]
    assert all("Zwilling für Brücken" in task and "Fördert Gründungen" not in task for task in asked)
    assert any("mit Kantine. Nachher." in task for task in asked)
    assert all("Seite im Ganzen" in task.split("# Start of the page")[1] for task in asked)


def test_a_public_body_is_checked_against_the_product(monkeypatch):
    seen = {FUND: {"title": "Umwelt", "content": "Die Stiftung Umwelt fördert nur Umweltschutz."}}
    asked = []

    def complete(messages, schema):
        asked.append(messages[0]["content"])
        return Claim(fits=False, does="Fördert Umweltschutz.")

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html>Seite</html>")
    picks = [pick("Stiftung Umwelt", FUND, "DE", "Die Stiftung Umwelt fördert nur Umweltschutz", "organisation")]

    assert service.checked(picks, seen, service.BODIES, set(), {"asset": "Zwilling für Kliniken"}) == []
    assert "Zwilling für Kliniken" in asked[-1]
    assert "supports only one field" in asked[-1]


def test_a_renamed_ministry_gets_its_current_name_and_is_still_known_as_the_projects_funder():
    seen = {
        "https://www.bmbf.example/": {"title": "BMBF", "content": "Das BMBF fördert Ausgründungen aus Hochschulen."},
        "https://www.bmwk.example/": {"title": "BMWK", "content": "Das BMWK fördert Gründungen mit EXIST."},
    }
    picks = [
        pick("BMBF", "https://www.bmbf.example/", "DE", "Das BMBF fördert Ausgründungen", "organisation"),
        pick("BMWK", "https://www.bmwk.example/", "DE", "Das BMWK fördert Gründungen", "organisation"),
    ]
    funder = "Bundesministerium für Forschung, Technologie und Raumfahrt (BMFTR)"

    assert [it.name for it in kept(picks, seen, PUBLIC, 5)] == ["BMFTR", "BMWE"]
    assert [it.name for it in kept(picks, seen, PUBLIC, 5, skip={funder})] == ["BMWE"]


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


def test_an_entry_whose_site_no_result_shows_links_the_result_with_its_quote_instead():
    article = "https://presse.example/fonds"
    seen = {article: {"title": "Fonds", "content": "Muster Capital investiert in junge Firmen aus der Forschung."}}
    quote = "investiert in junge Firmen aus der Forschung"
    picks = [
        pick("Muster Capital", "https://www.muster.example/", "DE", quote),
        pick("Andere Capital", "https://www.andere.example/", "DE", quote),
    ]

    assert [(it.name, it.url) for it in kept(picks, seen, UNION, 5, "investor")] == [("Muster Capital", article)]
    programme = picks[0].model_copy(update={"kind": "programme"})
    assert kept([programme], seen, PUBLIC, 5) == []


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

    assert phase_utils.read_pages(picks) == {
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

    fixed = [service.requote(it, SEEN, read) for it in picks]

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
            return Standing(stage=2, quote="Ein Prototyp läuft im Labor."), {}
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
    assert section.here == Here(stage=2, status=STATE, quote="Ein Prototyp läuft im Labor.", source="antrag.pdf, S. 4")
    assert len(prompts.STEPS) == 6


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
        assert '- status: Prototyp [antrag.pdf, S. 4] "Ein Prototyp läuft im Labor."' in task
        assert "2. Validation:" in task
        return Standing(stage=2, quote="Ein  Prototyp läuft im Labor."), {}

    monkeypatch.setattr(service.web, "research", research)

    assert service.standing(CONTEXT, REPORT) == Here(
        stage=2, status=STATE, quote="Ein Prototyp läuft im Labor.", source="antrag.pdf, S. 4"
    )


def test_a_link_written_after_the_quote_is_not_part_of_it(monkeypatch):
    quote = "Ein Prototyp läuft im Labor. [https://hm.example/projekt]"
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=2, quote=quote), {}))

    assert service.standing(CONTEXT, REPORT) == Here(
        stage=2, status=STATE, quote="Ein Prototyp läuft im Labor.", source="antrag.pdf, S. 4"
    )


def test_only_a_name_or_at_least_three_initials_in_the_documents_make_a_contact():
    documents = "Watts DJ, Strogatz SH: Collective dynamics. Kontakte: Max Bögl, BVG. Wir der Reihe nach."

    assert acquainted("Max Bögl", documents)
    assert acquainted("Berliner Verkehrs Gesellschaft", documents)
    assert not acquainted("Siemens Healthineers", documents)
    assert acquainted("Max Bögl Group", documents)
    assert not acquainted("ZWILLING", "Ein digitaler Zwilling der Brücke")
    assert not acquainted("Deutsche Bahn", "Die deutsche Forschung nutzt eine Bahn")
    assert not acquainted("Daimler Energie Rohre", documents)


def test_companies_the_documents_name_are_marked_as_contacts(monkeypatch):
    pitch = Document(name="pitch.pdf", pages=[Page(number=9, text="Bestehende Kontakte: Deutsche Bahn, Max Bögl")])
    context = CONTEXT.model_copy(update={"documents": [pitch]})
    bahn = "https://www.bahn.example/"
    seen = SEEN | {bahn: {"title": "Deutsche Bahn", "content": "Die Bahn prüft ihre Brücken jedes Jahr."}}
    tasks = []

    def research(task, schema, max_searches, results, thinking=True):
        if schema is Standing:
            return Standing(stage=2, quote="Ein Prototyp läuft im Labor."), {}
        if schema is Firms:
            tasks.append(task)
            entries = [
                pick("Deutsche Bahn", bahn, "DE", "Die Bahn prüft ihre Brücken jedes Jahr"),
                pick("Betreiber", FUND, "DE", "Das Unternehmen betreibt viele Brücken"),
            ]
            return Firms(entries=entries), seen
        return Bodies(entries=[body("EXIST", EXIST, "DE", "EXIST fördert forschungsbasierte Gründungen", [2])]), SEEN

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "fetched", lambda url: b"<html><title>Deutsche Bahn</title></html>")
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(context, REPORT)

    assert "Max Bögl" not in tasks[0]
    assert [(it.name, it.contact) for it in section.companies] == [("Deutsche Bahn", True), ("Betreiber", False)]
    assert (service.RESULTS_PER_SEARCH, service.SEARCHES) == (5, 9)


def test_a_quote_of_a_web_fact_links_the_search_result_holding_it_not_the_address_the_fact_names(monkeypatch):
    report = REPORT.model_copy(update={"profile": Profile(facts=[WEB_FACT])})
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=3, quote=PILOT), NEWS_SEEN))

    assert service.standing(CONTEXT, report) == Here(stage=3, status=STATE, quote=PILOT, source=NEWS)


def test_the_project_is_placed_from_the_web_without_facts(monkeypatch):
    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=3, quote=PILOT), NEWS_SEEN))

    assert service.standing(CONTEXT, REPORT.model_copy(update={"profile": Profile()})).source == NEWS


@pytest.mark.parametrize(
    "answer",
    [
        Standing(stage=0, quote=""),
        Standing(stage=7, quote=PILOT),
        Standing(stage=5, quote="Das Projekt hat Geld eingesammelt."),
        Standing(stage=5, quote=GRANT),
    ],
)
def test_a_step_without_a_quote_from_a_source_is_asked_again_once_then_the_state_of_section_2_is_shown(
    monkeypatch, answer
):
    introduction = Introduction(summary="s", logic=Logic(problem="p", approach="a", goal="g"), status="Läuft seit Mai.")
    report = REPORT.model_copy(update={"profile": Profile(facts=[WEB_FACT]), "introduction": introduction})
    asked = []

    def complete(messages, schema):
        assert schema is Standing
        asked.append(messages[0]["content"])
        return answer

    monkeypatch.setattr(service.web, "research", lambda *args: (answer, {}))
    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.standing(CONTEXT, report) == Here(status="Läuft seit Mai.")
    assert len(asked) == 1


def test_a_quote_that_does_not_show_its_step_is_replaced_by_one_that_does(monkeypatch):
    checks, again = [], []

    def complete(messages, schema):
        content = messages[0]["content"]
        if schema is Verdict:
            checks.append(content)
            return Verdict(
                fits=NOTE not in content.split("# The passage")[0],
                reason="it is only about publications",
                summary=STATE,
            )
        again.append(content)
        return Standing(stage=3, quote=PILOT)

    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=1, quote=NOTE), PARTNER_SEEN))
    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.standing(CONTEXT, REPORT) == Here(stage=3, status=STATE, quote=PILOT, source=PAGE)
    assert f"Publications {NOTE}" in checks[0].split("# The passage")[1]
    assert "is now in step 3 on the way" in checks[1]
    assert "it is only about publications" in again[0]
    assert PILOT in again[0].split("# Search results")[1]


def test_the_latest_step_that_passes_the_check_counts_whatever_the_model_names_first(monkeypatch):
    early = "Das Team entwickelt einen Zwilling."
    seen = {PAGE: {"url": PAGE, "title": "Projekt", "content": f"{early} {PILOT} {GRANT}"}}
    others = [
        Reached(stage=5, quote=GRANT),
        Reached(stage=3, quote=PILOT),
        Reached(stage=6, quote="Erfunden ist das hier."),
    ]
    checked = []

    def complete(messages, schema):
        assert schema is Verdict
        checked.append(messages[0]["content"].split("# Quote")[1].split("# The passage")[0].strip())
        return Verdict(fits=checked[-1] != GRANT, reason="only the grant", summary=STATE)

    monkeypatch.setattr(service.web, "research", lambda *args: (Standing(stage=1, quote=early, others=others), seen))
    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.standing(CONTEXT, REPORT) == Here(stage=3, status=STATE, quote=PILOT, source=PAGE)
    assert checked == [GRANT, PILOT]


def test_the_text_for_the_reader_never_says_something_is_missing_unless_the_source_does():
    summary = "Das Team baut ein Werkzeug. Bisher liegen noch keine getesteten Ergebnisse vor."

    assert supported(summary, "Im Projekt werden Zwillinge entwickelt.") == "Das Team baut ein Werkzeug."
    assert supported(summary, "Results are not available yet.") == summary
    assert supported("Es gibt keine Ergebnisse.", "Zwillinge werden entwickelt.") == ""


def test_the_text_for_the_reader_is_written_from_the_passage_alone_and_no_step_is_shown_without_it(monkeypatch):
    introduction = Introduction(summary="s", logic=Logic(problem="p", approach="a", goal="g"), status="Drei Studien.")
    report = REPORT.model_copy(update={"introduction": introduction})
    answer, texts, checks = Standing(stage=3, quote=PILOT), ["", STATE], []

    def complete(messages, schema):
        if schema is Standing:
            return answer
        checks.append(messages[0]["content"])
        return Verdict(fits=True, summary=texts[len(checks) - 1])

    monkeypatch.setattr(service.web, "research", lambda *args: (answer, PARTNER_SEEN))
    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.standing(CONTEXT, report) == Here(stage=3, status=STATE, quote=PILOT, source=PAGE)
    assert len(checks) == 2
    assert "Drei Studien." not in "".join(checks)


def test_a_failed_search_for_the_step_shows_the_state_of_section_2_and_never_fails_the_report(monkeypatch):
    def research(*args):
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.web, "research", research)

    assert service.standing(CONTEXT, REPORT) == Here()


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


def test_too_few_entries_of_any_kind_are_searched_again_without_the_names_tried(monkeypatch):
    offset = {"public": 0, "investor": 100, "company": 200}

    def entries(kind, call, task):
        if "never list them: none" in task:
            return [fund(offset[kind] + 1)]
        return [fund(offset[kind] + n) for n in (1, 2, 3)]

    research, tasks = researching(entries)
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.bodies] == ["Fonds1", "Fonds2", "Fonds3"]
    assert [it.name for it in section.investors] == ["Fonds101", "Fonds102", "Fonds103"]
    assert [it.name for it in section.companies] == ["Fonds201", "Fonds202", "Fonds203"]
    assert {kind: len(asked) for kind, asked in tasks.items()} == {"public": 4, "investor": 3, "company": 3}
    assert "never list them: Fonds1." in tasks["public"][-1]
    assert "never list them: Fonds201." in tasks["company"][-1]
    assert (service.MIN_BODIES, service.MIN_INVESTORS, service.MIN_COMPANIES) == (5, 5, 8)


def test_companies_are_searched_in_germany_and_in_the_union_and_enough_of_them_need_no_third_search(monkeypatch):
    offset = {"public": 100, "investor": 200, "company": 300}
    research, tasks = researching(lambda kind, call, task: [fund(offset[kind] + n) for n in range(14)])
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert {kind: len(asked) for kind, asked in tasks.items()} == {"public": 3, "investor": 2, "company": 2}
    assert [it.name for it in section.companies] == [f"Fonds{300 + n}" for n in range(service.MAX_COMPANIES)]
    assert (service.MAX_COMPANIES, service.COMPANIES.searches) == (12, 12)
    assert all(focus in "\n".join(tasks["company"]) for focus in service.prompts.COMPANY_FOCUSES)


def test_a_partner_company_may_be_a_customer_but_never_the_projects_own_clinic_or_university(monkeypatch):
    partners = [Institution(name="Uniklinik Muster"), Institution(name="Muster Motoren GmbH")]
    overview = REPORT.overview.model_copy(update={"institutions": partners})
    rows = [("Uniklinik Muster", "https://klinik.example/"), ("Muster Motoren", "https://motoren.example/")]
    picks = [pick(name, url, "DE", f"{name} betreibt viele Werke", "organisation") for name, url in rows]
    research, _ = researching(lambda kind, call, task: picks if kind == "company" else [fund(len(kind))])
    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT.model_copy(update={"overview": overview}))

    assert [it.name for it in section.companies] == ["Muster Motoren"]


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
