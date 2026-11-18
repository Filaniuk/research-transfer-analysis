import re
import threading

import pytest
from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Category
from report_generator.sections.phase_06_competition import service
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Check,
    Competition,
    Competitor,
    Feature,
    Finding,
    Findings,
    Market,
    Plan,
    Profile,
    Verdict,
    Verdicts,
)
from report_generator.sections.phase_06_competition.utils import product_page
from report_generator.sections.utils import Source, batches

BENTLEY = "https://www.bentley.com/software/itwin"
BENTLEY_FEATURES = "https://www.bentley.com/software/itwin/features"
BENTLEY_CRACKS = "https://www.bentley.com/software/itwin/cracks"
BENTLEY_SITE = [BENTLEY, BENTLEY_FEATURES, "https://www.bentley.com/logo.png", "https://other.example/partner"]
BENTLEY_SITE += ["https://www.bentley.com/blog/new-release"]
BENTLEY_SITE += [f"https://www.bentley.com/page{n}" for n in range(12)]
FRAUNHOFER = "https://www.iis.fraunhofer.de/bruecken"
NIPPON = "https://www.nippon-inspect.jp/"
RECONSTRUCT = "https://reconstructinc.com/"
NEWS = "https://news.example/inspection"
HM = "https://www.hm.edu/ainspect2twin"
SEEN = {
    BENTLEY: {"title": "iTwin", "content": "Software for bridges. Founded in 1984."},
    FRAUNHOFER: {"title": "Fraunhofer IIS", "content": "Research on bridges."},
    NIPPON: {"title": "Nippon Inspect", "content": "Bridge inspection in Japan."},
    RECONSTRUCT: {"title": "Reconstruct", "content": "Reality mapping."},
    NEWS: {"title": "Inspection news", "content": "Bentley offers automatic damage reports."},
    HM: {"title": "HM", "content": "Brücken prüfen"},
}
PROFILES = {
    "Bentley": Profile(
        headquarters="Exton, USA", founded=1984, offer="Entwickelt Software für Bauwerke.", customers="Betreiber"
    ),
    "Fraunhofer": Profile(
        headquarters="Erlangen, Deutschland", founded=1949, offer="Forscht an Brückenprüfung.", customers="Betreiber"
    ),
    "Nippon Inspect": Profile(
        country="at", headquarters="Wien, Österreich", offer="Prüft Brücken.", customers="Betreiber"
    ),
    "Reconstruct": Profile(headquarters="", offer=" ", customers=""),
}
OWN_PAGES = {
    BENTLEY: "iTwin plans drone flights automatically.\nCustomers bring their own inspection reports.",
    BENTLEY_FEATURES: "iTwin builds a 3D model of every bridge.",
    FRAUNHOFER: "Automatic crack detection for bridges.",
    NIPPON: "Nippon Inspect app.",
}
PAGE_FINDINGS = {
    "Bentley": [
        Finding(feature=4, quote="plans drone flights automatically"),
        Finding(feature=3, quote="Plans drone flights automatically."),
        Finding(feature=3, quote="Customers bring their\nown inspection reports"),
        Finding(feature=1, quote="builds a 3D model\nof every bridge"),
        Finding(feature=2, quote="detects cracks with AI"),
        Finding(feature=9, quote="iTwin"),
    ],
    "Fraunhofer": [Finding(feature=2, quote="automatic crack detection")],
    "Nippon Inspect": [Finding(feature=4, quote="Nippon Inspect app")],
}
SITE_HITS = [
    {"url": "https://www.bentley.com/blog/ai", "title": "Blog", "content": "A rival tool detects cracks with AI."},
    {"url": BENTLEY_CRACKS, "title": "Cracks", "content": "iTwin finds cracks in photos automatically."},
]
SITE_FINDINGS = [
    Finding(feature=2, quote="detects cracks with AI"),
    Finding(feature=2, quote="finds cracks in photos automatically"),
    Finding(feature=1, quote="iTwin"),
]
PLANS = {
    1: Plan(urls=[BENTLEY_FEATURES, "https://www.bentley.com/invented"], queries=["never in round one"]),
    2: Plan(urls=["https://www.bentley.com/page0"], queries=["crack detection", "crack detection", " "]),
}
FEATURES = [
    Feature(name="Mobile App", meaning="App fürs Handy.", kind="market"),
    Feature(name="3D-Modell", meaning="Zeigt das Bauwerk in 3D.", kind="asset"),
    Feature(name="Schadenserkennung", meaning="Findet Schäden selbst.", kind="asset"),
    Feature(name="3d-modell", meaning="Doppelt.", kind="market"),
    Feature(name="Prüfbericht", meaning="Erstellt den Bericht.", kind="unclear"),
]
UNCLEAR = ("Nippon Inspect app", "Customers bring their own inspection reports", "within seconds")
PAPER = "Cracks are found automatically in every photo within seconds."
PAGES = [
    Page(number=1, text="Title"),
    Page(number=2, text=f"{PAPER} Reports are"),
    Page(number=3, text="A.pdf 2026\nwritten."),
]
CONTEXT = Context(id="c1", title="x", files=[], documents=[Document(name="a.pdf", pages=PAGES)])
REPORT = Report(
    overview=Overview(
        title="AInspect2Twin",
        subtitle="KI-Bauwerkszwillinge",
        institutions=[Institution(name="Hochschule München", description="d")],
    ),
    business_models=BusinessModels(
        asset=Asset(name="Bauwerkszwilling", product="p", solution="s", quote="q", access="open"),
        categories=[Category(name=name) for name in ("Lizenz", "Abo")],
    ),
)


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


@pytest.fixture
def no_logos(monkeypatch):
    monkeypatch.setattr(service.logos, "logo", lambda url: f"logo of {url}")


@pytest.mark.usefixtures("no_logos")
def test_competition_reads_product_pages_in_rounds_and_keeps_only_reviewed_evidence_grouped_by_the_project(monkeypatch):
    profiled, read, site_searches, mapped, plans = [], [], [], [], []

    def research(task, schema, max_searches, results):
        assert results == service.RESULTS_PER_SEARCH > 5
        if schema is Market:
            assert "- Abo" in task
            assert "AInspect2Twin, Hochschule München" in task
            candidates = [
                Candidate(name="Bentley", url=BENTLEY, business_model="Abo", country="us"),
                Candidate(name="Erfunden", url="https://invented.example", business_model="Abo", country="DE"),
                Candidate(name="Hochschule München Labor", url=HM, business_model="Abo", country="DE"),
                Candidate(name="bentley", url=BENTLEY, business_model="Abo", country="US"),
                Candidate(name="Fraunhofer", url=FRAUNHOFER, business_model="Forschung", country="DE"),
                Candidate(name="Nippon Inspect", url=NIPPON, business_model="Dienstleistung", country="JP"),
                Candidate(name="Reconstruct", url=RECONSTRUCT, business_model="Abo", country="US"),
            ]
            return Market(features=FEATURES, competitors=candidates), SEEN
        assert schema is Profile
        assert max_searches == service.PROFILE_SEARCHES
        profiled.append(task.split('"')[1])
        return PROFILES[profiled[-1]], {}

    def extract_pages(urls):
        read.append(urls)
        return {url: OWN_PAGES[url] for url in urls if url in OWN_PAGES}

    def searched(query, results, domains):
        site_searches.append((query, domains))
        return SITE_HITS

    def complete(messages, schema, thinking=True):
        content = messages[0]["content"]
        assert thinking == (schema is not Plan)
        if schema is Verdicts:
            quotes = re.findall(r'^   Quote: "(.*)"$', content, re.MULTILINE)
            assert 0 < content.count('Page begins: "') == len(quotes) <= service.REVIEW_SIZE
            if "builds a 3D model of every bridge" in quotes:
                assert 'Passage: "iTwin builds a 3D model of every bridge."' in content
            verdicts = ["unclear" if quote in UNCLEAR else "offered" for quote in quotes]
            return Verdicts(verdicts=[Verdict(claim=n, verdict=verdict) for n, verdict in enumerate(verdicts, 1)])
        name = content.split('"')[1]
        if schema is Plan:
            if name != "Bentley":
                return Plan()
            plans.append(content)
            assert "logo.png" not in content
            assert "other.example" not in content
            assert "/blog/" not in content
            return PLANS.get(len(plans), Plan())
        assert schema is Findings
        if "# Documents" in content:
            if "2. Schadenserkennung" not in content:
                return Findings(checks=[Finding(feature=3, quote="Reports are written")])
            checks = [
                Finding(feature=2, quote="cracks are found automatically"),
                Finding(feature=1, quote="a 3D model"),
                Finding(feature=4, quote="within seconds"),
            ]
            return Findings(checks=checks)
        if f"[{BENTLEY_CRACKS}]" in content:
            assert "2. Schadenserkennung: Findet Schäden selbst." in content
            assert "1. 3D-Modell" not in content
            return Findings(checks=SITE_FINDINGS)
        assert "1. 3D-Modell: Zeigt das Bauwerk in 3D.\n2. Schadenserkennung: Findet Schäden selbst." in content
        return Findings(checks=PAGE_FINDINGS.get(name, []))

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: BENTLEY_SITE if url == BENTLEY else [])
    monkeypatch.setattr(service.web, "crawled_pages", lambda url: mapped.append(url) or [])
    monkeypatch.setattr(service.web, "extract_pages", extract_pages)
    monkeypatch.setattr(service.web, "searched", searched)
    monkeypatch.setattr(service.llm, "complete", complete)

    section = service.build(CONTEXT, REPORT)

    assert [(feature.name, feature.kind) for feature in section.features] == [
        ("Schadenserkennung", "asset"),
        ("Prüfbericht", "asset"),
        ("3D-Modell", "market"),
        ("Mobile App", "market"),
    ]
    facts = [(it.name, it.region, it.flag, it.founded) for it in section.competitors]
    assert facts == [
        ("Fraunhofer", "europe", "de", 0),
        ("Nippon Inspect", "europe", "at", 0),
        ("Bentley", "us", "us", 1984),
    ]
    fraunhofer, nippon, bentley = section.competitors
    assert [(check.feature, check.quote, check.url) for check in bentley.checks] == [
        (1, "finds cracks in photos automatically", BENTLEY_CRACKS),
        (3, "builds a 3D model of every bridge", BENTLEY_FEATURES),
        (4, "plans drone flights automatically", BENTLEY),
    ]
    assert "context" not in bentley.checks[0].model_dump()
    assert [(check.feature, check.url) for check in fraunhofer.checks] == [(1, FRAUNHOFER)]
    assert nippon.checks == []
    assert [it.pages for it in section.competitors] == [1, 1, 2]
    assert [BENTLEY, BENTLEY_FEATURES] in read
    assert ["https://www.bentley.com/page0"] in read
    assert site_searches == [("crack detection", ("bentley.com",))]
    assert len(plans) == 3
    assert f"# Pages already read\n{BENTLEY}\n{BENTLEY_FEATURES}" in plans[1]
    assert "2. Schadenserkennung" in plans[1]
    assert "1. 3D-Modell" not in plans[1]
    assert BENTLEY not in mapped
    assert FRAUNHOFER in mapped
    assert (bentley.headquarters, bentley.offer, bentley.logo) == (
        "Exton, USA",
        "Entwickelt Software für Bauwerke.",
        f"logo of {BENTLEY}",
    )
    assert sorted(profiled) == ["Bentley", "Fraunhofer", "Nippon Inspect", "Reconstruct"]
    assert [(check.feature, check.quote, check.document, check.page) for check in section.project] == [
        (1, "cracks are found automatically", "a.pdf", 2),
        (2, "Reports are written", "a.pdf", 2),
    ]


@pytest.mark.usefixtures("no_logos")
def test_the_projects_documents_are_read_while_the_competitors_are_studied(monkeypatch):
    meeting = threading.Barrier(2, timeout=2)
    market = Market(features=FEATURES, competitors=[Candidate(name="Bentley", url=BENTLEY, business_model="Abo")])

    def study(competitor, features, seen):
        meeting.wait()
        competitor.offer = "Entwickelt Software für Bauwerke."

    def standing(context, report, features):
        meeting.wait()
        return [Check(feature=1, quote="cracks are found automatically", document="a.pdf", page=2)]

    monkeypatch.setattr(service.web, "research", lambda task, schema, searches, results: (market, SEEN))
    monkeypatch.setattr(service, "study", study)
    monkeypatch.setattr(service, "standing", standing)
    monkeypatch.setattr(service, "tidy", lambda section, title: section)

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.competitors] == ["Bentley"]
    assert [check.quote for check in section.project] == ["cracks are found automatically"]


def test_a_review_reads_at_most_a_few_claims_at_a_time(monkeypatch):
    groups = []

    def complete(messages, schema, thinking=True):
        groups.append(messages[0]["content"].count("Quote: "))
        return Verdicts(verdicts=[Verdict(claim=1, verdict="offered")])

    monkeypatch.setattr(service.llm, "complete", complete)
    checks = [Check(feature=1, quote=f"quote {n}") for n in range(service.REVIEW_SIZE * 2 + 1)]

    upheld = service.review("Acme", checks, FEATURES)

    assert sorted(groups) == [1, service.REVIEW_SIZE, service.REVIEW_SIZE]
    assert [check.quote for check in upheld] == [
        "quote 0",
        f"quote {service.REVIEW_SIZE}",
        f"quote {service.REVIEW_SIZE * 2}",
    ]


def test_the_groups_of_a_review_are_read_at_the_same_time(monkeypatch):
    meeting = threading.Barrier(2, timeout=2)

    def complete(messages, schema, thinking=True):
        meeting.wait()
        return Verdicts(verdicts=[Verdict(claim=1, verdict="offered")])

    monkeypatch.setattr(service.llm, "complete", complete)
    checks = [Check(feature=1, quote=f"quote {n}") for n in range(service.REVIEW_SIZE + 1)]

    assert len(service.review("Acme", checks, FEATURES)) == 2


def test_the_batches_of_the_project_documents_are_read_at_the_same_time(monkeypatch):
    meeting = threading.Barrier(len(PAGES), timeout=2)

    def complete(messages, schema, thinking=True):
        meeting.wait()
        return Findings(checks=[])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service, "BATCH_CHARS", 1)

    assert service.standing(CONTEXT, REPORT, FEATURES) == []


def test_only_pages_of_the_own_site_that_can_show_the_product_count():
    acme = Competitor(name="Acme", url="https://www.acme.example/product", business_model="Abo")
    pages = ("/features", "/use-cases/bridges", "/solutions/inspection/")
    asides = ("/blog/ai", "/insights/why-twins", "/resources/guide", "/news", "/bridge-case-study", "/logo.png")
    asides += ("/12-best-inspection-tools", "/customers/acme-rail", "/careers", "/de/faq-items/was-ist-ein-zwilling")

    assert all(product_page(f"https://acme.example{path}", acme) for path in pages)
    assert product_page("https://docs.acme.example/reports", acme)
    assert not product_page("https://blog.acme.example/smartphones-and-twins", acme)
    assert not any(product_page(f"https://acme.example{path}", acme) for path in asides)
    assert not product_page("https://other.example/features", acme)


def test_a_market_answer_without_competitors_or_feature_meanings_is_invalid_so_the_model_is_asked_again():
    candidates = [Candidate(name="Bentley", url=BENTLEY, business_model="Abo")]

    with pytest.raises(ValidationError):
        Market(features=FEATURES, competitors=[])
    with pytest.raises(ValidationError, match="Dashboard"):
        Market(features=[*FEATURES, Feature(name="Dashboard", meaning=" ", kind="market")], competitors=candidates)


def test_batches_keep_texts_together_up_to_the_character_limit():
    sources = [Source("a" * 6), Source("b" * 6), Source("c" * 30), Source("d" * 2)]

    assert [[source.text[0] for source in batch] for batch in batches(sources, 12)] == [["a", "b"], ["c"], ["d"]]


@pytest.mark.usefixtures("no_logos")
def test_competition_without_features_still_shows_the_competitors(monkeypatch):
    market = Market(features=[], competitors=[Candidate(name="Bentley", url=BENTLEY, business_model="Abo")])
    profile = Profile(headquarters="h", offer="o", customers="c")

    def research(task, schema, max_searches, results):
        return (market, SEEN) if schema is Market else (profile, {})

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: pytest.fail("no features to look for"))
    monkeypatch.setattr(service.llm, "complete", lambda *args: pytest.fail("no features to look for"))

    section = service.build(CONTEXT, REPORT)

    assert [(it.name, it.checks) for it in section.competitors] == [("Bentley", [])]
    assert (section.features, section.project) == ([], [])


def test_competition_needs_a_core_asset(monkeypatch):
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("nothing to search for"))

    assert service.build(CONTEXT, REPORT.model_copy(update={"business_models": BusinessModels()})) == Competition()
