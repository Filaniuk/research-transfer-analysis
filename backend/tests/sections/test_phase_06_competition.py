import re
import threading

import pytest
from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.evidence.service import plain
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic, Step
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Category
from report_generator.sections.phase_06_competition import service
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Capabilities,
    Check,
    Competition,
    Competitor,
    Feature,
    Finding,
    Findings,
    Market,
    MarketFeatures,
    Offered,
    Plan,
    Profile,
    Verdict,
    Verdicts,
)
from report_generator.sections.phase_06_competition.utils import (
    MAX_MARKET_FEATURES,
    comparable,
    displayed,
    distinct_logos,
    judged,
    product_page,
    profiled,
    ranked,
    regrouped,
)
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
INVENTED = "https://invented.example"
SEEN = {
    BENTLEY: {"title": "iTwin", "content": "Software for bridges. Founded in 1984."},
    FRAUNHOFER: {"title": "Fraunhofer IIS", "content": "Research on bridges."},
    RECONSTRUCT: {"title": "Reconstruct", "content": "Reality mapping."},
    NEWS: {"title": "Inspection news", "content": "Bentley offers automatic damage reports."},
    HM: {"title": "HM", "content": "Brücken prüfen"},
}
PROFILES = {
    "Bentley": Profile(
        headquarters="Exton, USA",
        founded=1984,
        business_model="Abo",
        offer="Entwickelt Software für Bauwerke.",
        customers="Betreiber",
    ),
    "Fraunhofer": Profile(
        headquarters="Erlangen, Deutschland", founded=1949, offer="Forscht an Brückenprüfung.", customers="Betreiber"
    ),
    "Nippon Inspect": Profile(
        country="at", headquarters="Wien, Österreich", offer="Prüft Brücken.", customers="Betreiber"
    ),
    "Reconstruct": Profile(headquarters="", offer=" ", customers=""),
    "Erfunden": Profile(offer="Erfindet Brückenprüfung.", customers="Betreiber"),
}
# Only the profile research of Nippon Inspect, which the market search did not show, finds its own site
PROFILE_RESULTS = {"Nippon Inspect": {NIPPON: {"title": "Nippon Inspect", "content": "Bridge inspection in Japan."}}}
OFFERS = {name: profile.offer for name, profile in PROFILES.items()} | {"the project": "Bauwerkszwilling: p s"}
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
        Finding(feature=2, quote="builds a 3D model\nof every bridge"),
        Finding(feature=1, quote="detects cracks with AI"),
        Finding(feature=9, quote="iTwin"),
    ],
    "Fraunhofer": [Finding(feature=1, quote="automatic crack detection")],
    "Nippon Inspect": [Finding(feature=4, quote="Nippon Inspect app")],
}
SITE_HITS = [
    {"url": "https://www.bentley.com/blog/ai", "title": "Blog", "content": "A rival tool detects cracks with AI."},
    {"url": BENTLEY_CRACKS, "title": "Cracks", "content": "iTwin finds cracks in photos automatically."},
]
SITE_FINDINGS = [
    Finding(feature=1, quote="detects cracks with AI"),
    Finding(feature=1, quote="finds cracks in photos automatically"),
    Finding(feature=2, quote="iTwin"),
]
FIRST_PLAN = Plan(urls=[BENTLEY_FEATURES, "https://www.bentley.com/invented"], queries=["never in round one"])
PLANS = {
    1: FIRST_PLAN,
    2: FIRST_PLAN,
    3: Plan(urls=["https://www.bentley.com/page0"], queries=["crack detection", "crack detection", " "]),
}
FEATURES = [
    Feature(name="Schadenserkennung", meaning="Findet Schäden selbst."),
    Feature(name="3D-Modell", meaning="Zeigt das Bauwerk in 3D."),
    Feature(name="3d-modell", meaning="Doppelt."),
]
CAPABILITIES = {"Fraunhofer": ["Risserkennung"], "Bentley": ["Drohnenflug", "3D-Modell", "Drohnenflug"]}
CAPABILITIES["Nippon Inspect"] = ["Prüf-App"]
LISTS = "1. Bentley: Drohnenflug; 3D-Modell\n2. Fraunhofer: Risserkennung\n3. Nippon Inspect: Prüf-App\n4. Reconstruct: none"
MARKET_FEATURES = MarketFeatures(
    features=[
        Offered(name="Mobile App", meaning="App fürs Handy.", offered_by=[1]),
        Offered(name="Prüfbericht", meaning="Erstellt den Bericht.", offered_by=[1, 3]),
        Offered(name="Drohnenflug", meaning="Plant Flüge.", offered_by=[9]),
        Offered(name="schadenserkennung", meaning="Doppelt.", offered_by=[1, 2, 3]),
    ]
)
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
    introduction=Introduction(
        summary="s",
        logic=Logic(problem="p", approach="a", goal="g"),
        status="s",
        steps=[Step(title="Scannen", text="t", technologies=["Pix4D", "Drohnen"])],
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
            assert "- Abo" not in task
            assert "AInspect2Twin, Hochschule München, Pix4D, Drohnen" in task
            assert f"exactly {service.CORE_FEATURES} capabilities" in task
            assert "The first one is its main job" in task
            assert "the 10 to 14 competitors" in task
            assert "split by a hyphen" not in task
            assert "# Project steps\n- Scannen: t\n" in task
            candidates = [
                Candidate(name="Bentley", url=BENTLEY, country="us"),
                Candidate(name="Erfunden", url=INVENTED, country="DE"),
                Candidate(name="Hochschule München Labor", url=HM, country="DE"),
                Candidate(name="Pix4D", url=NEWS, country="CH"),
                Candidate(name="bentley", url=BENTLEY, country="US"),
                Candidate(name="Fraunhofer", url=FRAUNHOFER, country="DE"),
                Candidate(name="Nippon Inspect", url=NIPPON, country="JP"),
                Candidate(name="Reconstruct", url=RECONSTRUCT, country="US"),
            ]
            return Market(features=FEATURES, competitors=candidates), SEEN
        assert schema is Profile
        assert max_searches == service.PROFILE_SEARCHES
        assert "Bauwerkszwilling: p s" in task
        profiled.append(task.split('"')[1])
        return PROFILES[profiled[-1]], PROFILE_RESULTS.get(profiled[-1], {})

    def extract_pages(urls):
        read.append(urls)
        return {url: OWN_PAGES[url] for url in urls if url in OWN_PAGES}

    def searched(query, results, domains):
        site_searches.append((query, domains))
        return SITE_HITS

    def complete(messages, schema, thinking=True):
        content = messages[0]["content"]
        assert thinking == (schema not in (Plan, Capabilities))
        if schema is Verdicts:
            judged = content.split("about ", 1)[1].split(" strictly", 1)[0]
            assert f"The offer of {judged} compared here: {OFFERS[judged]}" in content
            quotes = re.findall(r'^   Quote: "(.*)"$', content, re.MULTILINE)
            assert 0 < content.count('Page begins: "') == len(quotes) <= service.REVIEW_SIZE
            if "builds a 3D model of every bridge" in quotes:
                assert 'Passage: "iTwin builds a 3D model of every bridge."' in content
            verdicts = ["unclear" if quote in UNCLEAR else "offered" for quote in quotes]
            return Verdicts(verdicts=[Verdict(claim=n, verdict=verdict) for n, verdict in enumerate(verdicts, 1)])
        name = content.split('"')[1]
        if schema is Capabilities:
            assert f"The offer: {OFFERS[name]}\n" in content
            return Capabilities(capabilities=CAPABILITIES.get(name, []))
        if schema is MarketFeatures:
            assert f"up to {service.MAX_MARKET_FEATURES} capabilities" in content
            assert "split by a hyphen" not in content
            assert "# Core features\n1. Schadenserkennung: Findet Schäden selbst.\n2. 3D-Modell" in content
            assert content.endswith(f"their websites state\n{LISTS}")
            return MARKET_FEATURES
        if schema is Plan:
            if name != "Bentley":
                return Plan()
            plans.append(content)
            assert "logo.png" not in content
            assert "other.example" not in content
            assert "/blog/" not in content
            return PLANS.get(len(plans), Plan())
        assert schema is Findings
        offered = "the project" if "# Documents" in content else name
        assert f"{offered} itself offers with this offer: {OFFERS[offered]}\n" in content
        if "# Documents" in content:
            if "1. Schadenserkennung" not in content:
                return Findings(checks=[Finding(feature=3, quote="Reports are written")])
            checks = [
                Finding(feature=1, quote="cracks are found automatically"),
                Finding(feature=2, quote="a 3D model"),
                Finding(feature=4, quote="within seconds"),
            ]
            return Findings(checks=checks)
        if f"[{BENTLEY_CRACKS}]" in content:
            assert "1. Schadenserkennung: Findet Schäden selbst." in content
            assert "2. 3D-Modell" not in content
            return Findings(checks=SITE_FINDINGS)
        assert "1. Schadenserkennung: Findet Schäden selbst.\n2. 3D-Modell: Zeigt das Bauwerk in 3D." in content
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
        ("3D-Modell", "market"),
        ("Prüfbericht", "market"),
        ("Mobile App", "market"),
    ]
    facts = [(it.name, it.region, it.flag, it.founded, it.business_model) for it in section.competitors]
    assert facts == [
        ("Fraunhofer", "europe", "de", 0, ""),
        ("Bentley", "us", "us", 1984, "Abo"),
    ]
    fraunhofer, bentley = section.competitors
    assert [(check.feature, check.quote, check.url) for check in bentley.checks] == [
        (1, "finds cracks in photos automatically", BENTLEY_CRACKS),
        (2, "builds a 3D model of every bridge", BENTLEY_FEATURES),
        (4, "plans drone flights automatically", BENTLEY),
    ]
    assert "context" not in bentley.checks[0].model_dump()
    assert [(check.feature, check.url) for check in fraunhofer.checks] == [(1, FRAUNHOFER)]
    assert [it.pages for it in section.competitors] == [1, 2]
    assert [BENTLEY, BENTLEY_FEATURES] in read
    assert ["https://www.bentley.com/page0"] in read
    assert site_searches == [("crack detection", ("bentley.com",))]
    assert len(plans) == 4
    assert "3. Prüfbericht" not in plans[0]
    assert "3. Prüfbericht" in plans[1]
    assert f"# Pages already read\n{BENTLEY}\n{BENTLEY_FEATURES}" in plans[2]
    assert "1. Schadenserkennung" in plans[2]
    assert "2. 3D-Modell" not in plans[2]
    assert BENTLEY not in mapped
    assert mapped.count(FRAUNHOFER) == 1
    assert (bentley.headquarters, bentley.offer, bentley.logo) == (
        "Exton, USA",
        "Entwickelt Software für Bauwerke.",
        f"logo of {BENTLEY}",
    )
    assert sorted(profiled) == ["Bentley", "Erfunden", "Fraunhofer", "Nippon Inspect", "Reconstruct"]
    assert INVENTED not in mapped
    assert not any(url.startswith(INVENTED) for urls in read for url in urls)
    assert [(check.feature, check.quote, check.document, check.page) for check in section.project] == [
        (1, "cracks are found automatically", "a.pdf", 2),
        (3, "Reports are written", "a.pdf", 2),
    ]


@pytest.mark.usefixtures("no_logos")
def test_the_projects_documents_are_read_while_the_competitors_are_studied(monkeypatch):
    meeting = threading.Barrier(2, timeout=2)
    market = Market(features=FEATURES, competitors=[Candidate(name="Bentley", url=BENTLEY)])

    def study(competitor, lead, features):
        meeting.wait()
        competitor.offer = "Entwickelt Software für Bauwerke."
        competitor.checks = [Check(feature=1, quote="builds a 3D model", url=BENTLEY)]

    def standing(context, report, features, asset):
        meeting.wait()
        return [Check(feature=1, quote="cracks are found automatically", document="a.pdf", page=2)]

    monkeypatch.setattr(service.web, "research", lambda task, schema, searches, results: (market, SEEN))
    monkeypatch.setattr(service, "discovered", lambda competitor, seen, core, asset: None)
    monkeypatch.setattr(service, "market_features", lambda *args: [])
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

    upheld = service.review("Acme", "o", checks, FEATURES)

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

    assert len(service.review("Acme", "o", checks, FEATURES)) == 2


def test_the_batches_of_the_project_documents_are_read_at_the_same_time(monkeypatch):
    meeting = threading.Barrier(len(PAGES), timeout=2)

    def complete(messages, schema, thinking=True):
        meeting.wait()
        return Findings(checks=[])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service, "BATCH_CHARS", 1)

    assert service.standing(CONTEXT, REPORT, FEATURES, "a") == []


def test_only_pages_of_the_own_site_that_can_show_the_product_count():
    acme = Competitor(name="Acme", url="https://www.acme.example/product", business_model="Abo")
    pages = ("/features", "/use-cases/bridges", "/solutions/inspection/")
    asides = ("/blog/ai", "/insights/why-twins", "/resources/guide", "/news", "/bridge-case-study", "/logo.png")
    asides += ("/12-best-inspection-tools", "/customers/acme-rail", "/careers", "/de/faq-items/was-ist-ein-zwilling")
    asides += ("/wissen-praxis/ki-gestuetzte-sanierung", "/ratgeber/risse", "/knowledge-base/twins", "/academy/intro")
    asides += ("/post/restoring-buildings-after-disasters", "/posts/scan-tips")

    assert all(product_page(f"https://acme.example{path}", acme) for path in pages)
    assert product_page("https://docs.acme.example/reports", acme)
    assert not product_page("https://blog.acme.example/smartphones-and-twins", acme)
    assert not any(product_page(f"https://acme.example{path}", acme) for path in asides)
    assert not product_page("https://other.example/features", acme)


def test_a_market_answer_without_competitors_or_feature_meanings_is_invalid_so_the_model_is_asked_again():
    candidates = [Candidate(name="Bentley", url=BENTLEY)]

    with pytest.raises(ValidationError):
        Market(features=FEATURES, competitors=[])
    with pytest.raises(ValidationError, match="Dashboard"):
        Market(features=[*FEATURES, Feature(name="Dashboard", meaning=" ", kind="market")], competitors=candidates)


def test_batches_keep_texts_together_up_to_the_character_limit():
    sources = [Source("a" * 6), Source("b" * 6), Source("c" * 30), Source("d" * 2)]

    assert [[source.text[0] for source in batch] for batch in batches(sources, 12)] == [["a", "b"], ["c"], ["d"]]


@pytest.mark.usefixtures("no_logos")
def test_competition_without_features_still_shows_the_competitors(monkeypatch):
    market = Market(features=[], competitors=[Candidate(name="Bentley", url=BENTLEY)])
    profile = Profile(headquarters="h", offer="o", customers="c")

    def research(task, schema, max_searches, results):
        return (market, SEEN) if schema is Market else (profile, {})

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: pytest.fail("no features to look for"))
    monkeypatch.setattr(service.llm, "complete", lambda *args: pytest.fail("no features to look for"))

    section = service.build(CONTEXT, REPORT)

    assert [(it.name, it.checks) for it in section.competitors] == [("Bentley", [])]
    assert (section.features, section.project) == ([], [])


def test_regrouping_moves_core_features_the_project_lacks_to_the_market_and_keeps_the_market_ones_there():
    features = [
        Feature(name="Scan", meaning="m", kind="asset"),
        Feature(name="Modell", meaning="m", kind="asset"),
        Feature(name="Bericht", meaning="m", kind="market"),
    ]
    project = [Check(feature=1, quote="a"), Check(feature=3, quote="b")]
    rival = [Check(feature=2, quote="c"), Check(feature=3, quote="d")]

    regrouped(features, [project, rival])

    assert [(feature.name, feature.kind) for feature in features] == [
        ("Scan", "asset"),
        ("Modell", "market"),
        ("Bericht", "market"),
    ]
    assert [check.feature for check in project] == [1, 3]
    assert [check.feature for check in rival] == [2, 3]


def test_market_features_more_competitors_offer_come_first_and_one_no_listed_competitor_offers_is_dropped():
    found = [
        Offered(name="Bericht", meaning="m", offered_by=[1]),
        Offered(name="Wärmebild", meaning="m", offered_by=[1, 2]),
        Offered(name="Unbekannt", meaning="m", offered_by=[3]),
        Offered(name="Leer", meaning="m"),
        Offered(name="App", meaning="m", offered_by=[2, 2]),
        *(Offered(name=f"Extra {n}", meaning="m", offered_by=[1]) for n in range(12)),
    ]

    features = ranked(found, competitors=2)

    extras = [f"Extra {n}" for n in range(MAX_MARKET_FEATURES - 3)]
    assert MAX_MARKET_FEATURES == 10
    assert [feature.name for feature in features] == ["Wärmebild", "Bericht", "App", *extras]
    assert {feature.kind for feature in features} == {"market"}


def test_a_competitor_whose_pages_show_no_quote_for_the_main_job_is_dropped(caplog):
    caplog.set_level("INFO")
    main_job = Competitor(name="Inspekt", url="https://a.example", offer="o", checks=[Check(feature=1, quote="q")])
    other = Competitor(name="FMX", url="https://b.example", offer="o", checks=[Check(feature=2, quote="q")])

    assert [comparable(it, FEATURES) for it in (main_job, other)] == [True, False]
    assert "'FMX', its pages show no quote for the main job 'Schadenserkennung'" in caplog.text


def test_the_closest_comparable_competitors_are_shown_by_region_at_most_12():
    regions = ["other", "us", "europe", *["other"] * 12]
    competitors = [
        Competitor(
            name=f"C{n}", url=f"https://c{n}.example", offer="o", region=region, checks=[Check(feature=1, quote="q")]
        )
        for n, region in enumerate(regions)
    ]
    competitors[1].checks = []

    names = [it.name for it in displayed(competitors, FEATURES)]

    assert names == ["C2", "C0", *(f"C{n}" for n in range(3, 13))]


def test_a_capability_list_is_capped_so_a_looping_answer_cannot_run_on():
    with pytest.raises(ValidationError):
        Capabilities(capabilities=[f"Fähigkeit {n}" for n in range(31)])


def test_a_failed_capability_listing_costs_only_its_batch(monkeypatch, caplog):
    def complete(messages, schema, thinking=True):
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.stated("Acme", "o", [Source("text", "https://acme.example")]) == []
    assert "capabilities of 'Acme' not listed" in caplog.text


def test_the_review_upholds_only_quotes_it_calls_offered():
    checks = [Check(feature=1, quote=quote) for quote in ("done", "goal", "slogan")]
    verdicts = [Verdict(claim=1, verdict="offered"), Verdict(claim=2, verdict="planned")]

    assert [check.quote for check in judged(checks, verdicts)] == ["done"]


def test_market_features_no_one_shows_are_dropped_from_the_end_while_three_remain():
    names = ["Scan", "Bericht", "Wärmebild", "Sensoren", "Portfolio", "Prognose"]
    features = [Feature(name=name, meaning="m", kind="asset" if name == "Scan" else "market") for name in names]
    project = [Check(feature=1, quote="a")]
    rival = [Check(feature=2, quote="b"), Check(feature=5, quote="c")]

    regrouped(features, [project, rival])

    assert [feature.name for feature in features] == ["Scan", "Bericht", "Wärmebild", "Portfolio"]
    assert [check.feature for check in rival] == [2, 4]


def test_a_competitor_its_results_show_closed_is_dropped_but_not_on_an_unfounded_claim(caplog):
    caplog.set_level("INFO")
    profile = Profile(offer="Prüft Brücken.", customers="c", closed="Twinsity slides into insolvency")
    closed, rumored = (Competitor(name=name, url=f"https://{name}.example") for name in ("Twinsity", "Other"))

    profiled(closed, profile, plain("News: Twinsity slides\ninto insolvency."))
    profiled(rumored, profile, plain("No such news."))
    for it in (closed, rumored):
        it.checks = [Check(feature=1, quote="q")]

    assert [comparable(it, FEATURES) for it in (closed, rumored)] == [False, True]
    assert "'Twinsity', a result says it closed" in caplog.text
    assert "closing of 'Other', not in its results" in caplog.text


def test_fewer_than_three_market_features_are_logged(caplog):
    features = [Feature(name="Scan", meaning="m", kind="asset"), Feature(name="Bericht", meaning="m", kind="market")]

    regrouped(features, [[Check(feature=1, quote="a")]])

    assert "only 1 market features" in caplog.text


def test_a_logo_shared_by_competitors_is_no_ones_logo():
    competitors = [
        Competitor(name=name, url=f"https://{name}.example", logo=logo)
        for name, logo in (("a", "react"), ("b", "own"), ("c", "react"), ("d", ""))
    ]

    distinct_logos(competitors)

    assert [it.logo for it in competitors] == ["", "own", "", ""]


def test_competition_needs_a_core_asset(monkeypatch):
    monkeypatch.setattr(service.web, "research", lambda *args: pytest.fail("nothing to search for"))

    assert service.build(CONTEXT, REPORT.model_copy(update={"business_models": BusinessModels()})) == Competition()
