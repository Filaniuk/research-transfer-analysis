import threading

import pytest
from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_00_profile.schemas import Concept
from report_generator.sections.phase_00_profile.schemas import Profile as FactSheet
from report_generator.sections.phase_00_profile.schemas import Source as DocumentSource
from report_generator.sections.phase_01_overview.schemas import Institution, Overview
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic, Step
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Category
from report_generator.sections.phase_06_competition import prompts, service
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Capabilities,
    Capability,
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
    Rivals,
)
from report_generator.sections.phase_06_competition.service import rivals as named_by_documents
from report_generator.sections.phase_06_competition.utils import (
    MAX_COMPETITORS,
    MAX_MARKET_FEATURES,
    apart,
    arranged,
    comparable,
    displayed,
    distinct_logos,
    located,
    numbered,
    own_sites,
    picked,
    product_page,
    profiled,
    ranked,
    regrouped,
    ticked,
    widened,
)
from report_generator.sections.utils import Source, batches, plain

BENTLEY = "https://www.bentley.com/software/itwin"
BENTLEY_FEATURES = "https://www.bentley.com/software/itwin/features"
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
    "Erfunden": Profile(offer="Erfindet Brückenprüfung.", customers="Betreiber"),
}
# only the profile research finds Nippon Inspect's site
PROFILE_RESULTS = {"Nippon Inspect": {NIPPON: {"title": "Nippon Inspect", "content": "Bridge inspection in Japan."}}}
OFFERS = {name: profile.offer for name, profile in PROFILES.items()} | {"the project": "Bauwerkszwilling: p s"}
OWN_PAGES = {
    BENTLEY: "iTwin plans drone flights automatically.",
    BENTLEY_FEATURES: "iTwin builds a 3D model of every bridge.\niTwin finds cracks in photos automatically.",
    FRAUNHOFER: "Automatic crack detection for bridges. Our scanner builds 3D models of bridges.",
    NIPPON: "Nippon Inspect app.",
}
PROJECT_SITE = "https://ainspect2twin.example/technology"
PAGE_FINDINGS = {
    "Bentley": [
        Finding(feature=4, quote="plans drone flights automatically"),
        Finding(feature=3, quote="Plans drone flights automatically."),
        Finding(feature=2, quote="builds a 3D model\nof every bridge"),
        Finding(feature=1, quote="detects cracks with AI"),
        Finding(feature=1, quote="finds cracks in photos automatically"),
        Finding(feature=9, quote="iTwin"),
    ],
    "Fraunhofer": [Finding(feature=1, quote="automatic crack detection"), Finding(feature=2, quote="builds 3D models")],
    "Nippon Inspect": [Finding(feature=4, quote="Nippon Inspect app")],
}
PLAN = Plan(urls=[BENTLEY_FEATURES, "https://www.bentley.com/invented"])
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
        institutions=[Institution(name="Hochschule München")],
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
    monkeypatch.setattr(
        service.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts]
    )


@pytest.fixture
def no_logos(monkeypatch):
    monkeypatch.setattr(service.logos, "logo", lambda url: f"logo of {url}")


@pytest.fixture(autouse=True)
def no_named_rivals(monkeypatch):
    """The documents name no competitors unless a test says so."""
    monkeypatch.setattr(service, "rivals", lambda context: [])


def test_the_competitors_the_documents_name_are_kept_only_as_written_there(monkeypatch):
    document = Document(name="pitch.pdf", pages=[Page(number=3, text="Workflow-Apps: m2ing, PlanRadar; Strucinspect")])
    context = CONTEXT.model_copy(update={"documents": [document]})
    named = Rivals(names=["m2ing", "PlanRadar", "planradar", "Invented Inspect"])
    monkeypatch.setattr(service.llm, "complete", lambda messages, schema, thinking=True, temperature=None: named)

    assert named_by_documents(context) == ["m2ing", "PlanRadar"]


@pytest.mark.usefixtures("no_logos")
def test_the_market_search_starts_from_the_competitors_the_documents_name(monkeypatch):
    tasks = []
    market = Market(features=[], competitors=[Candidate(name="Bentley", url=BENTLEY)])

    def research(task, schema, max_searches, results):
        tasks.append(task)
        if schema is Findings:
            return Findings(), {}
        return (market, SEEN) if schema is Market else (Profile(headquarters="h", offer="o", customers="c"), {})

    monkeypatch.setattr(service, "rivals", lambda context: ["m2ing", "Strucinspect"])
    monkeypatch.setattr(service.web, "research", research)

    service.build(CONTEXT, REPORT)

    assert "compare it with these offers: m2ing, Strucinspect." in " ".join(tasks[0].split())


@pytest.mark.usefixtures("no_logos")
def test_the_market_search_keeps_what_is_new_and_never_lists_a_tool_the_project_builds_on(monkeypatch):
    tasks = []
    candidates = [Candidate(name="Bentley", url=BENTLEY), Candidate(name="Reconstruct", url=RECONSTRUCT)]
    concept = Concept(novelty="photos update the bridge model", novelty_quote="q", tools=["Reconstruct"])
    report = REPORT.model_copy(update={"profile": FactSheet(concept=concept)})

    def research(task, schema, max_searches, results):
        tasks.append(task)
        if schema is Findings:
            return Findings(), {}
        return (Market(features=[], competitors=candidates), SEEN) if schema is Market else (PROFILES["Bentley"], {})

    monkeypatch.setattr(service.web, "research", research)

    service.build(CONTEXT, report)

    market = " ".join(tasks[0].split())
    assert "What is new: photos update the bridge model" in market
    assert "The second one is what is new about the project" in market
    assert "never competitors AInspect2Twin, Hochschule München, Reconstruct, Pix4D, Drohnen" in market
    assert not any('company "Reconstruct"' in task for task in tasks)
    assert any('company "Bentley"' in task for task in tasks)


@pytest.mark.usefixtures("no_logos")
def test_competition_reads_product_pages_once_and_keeps_only_verbatim_evidence_grouped_by_the_project(monkeypatch):
    profiled, read, mapped, plans, project_reads, project_searches = [], [], [], [], [], []

    def research(task, schema, max_searches, results):
        assert results == service.RESULTS_PER_SEARCH > 5
        if schema is Findings:
            assert max_searches == service.PROJECT_SEARCHES == 12
            assert "its own\nweb pages" in task
            assert (
                "the pages show that the project itself has that capability\n  with this offer: Bauwerkszwilling: p s"
                in task
            )
            project_searches.append(task)
            seen = {PROJECT_SITE: {"title": "AInspect2Twin", "content": "AInspect2Twin builds 3D twins of bridges."}}
            return Findings(checks=[Finding(feature=2, quote="builds 3D twins of bridges")]), seen
        if schema is Market:
            assert "- Abo" not in task
            assert "AInspect2Twin, Hochschule München, Pix4D, Drohnen" in task
            assert f"exactly {service.CORE_FEATURES} capabilities" in task
            assert "The first one is its main job" in task
            assert "nor when or for whom it is done" in task
            assert "never narrowed to the project's own focus" in task
            assert "broadly as the competitors' offers do it" in task
            assert "the 12 to 16 competitors" in task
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
        if profiled[-1] == "Reconstruct":
            Profile(offer=" ", customers="")
        return PROFILES[profiled[-1]], PROFILE_RESULTS.get(profiled[-1], {})

    def extract_pages(urls):
        read.append(urls)
        return {url: OWN_PAGES[url] for url in urls if url in OWN_PAGES}

    def complete(messages, schema, thinking=True, temperature=None):
        content = messages[0]["content"]
        assert thinking == (schema not in (Plan, Capabilities, MarketFeatures))
        assert temperature == service.TEMPERATURE
        name = content.split('"')[1]
        if schema is Capabilities:
            assert f"The offer: {OFFERS[name]}\n" in content
            return Capabilities(capabilities=CAPABILITIES.get(name, []))
        if schema is MarketFeatures:
            assert f"up to {service.MAX_MARKET_FEATURES} capabilities" in content
            assert "a detail of one sensor, effect or signal" in content
            assert "check it against each core feature" in content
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
            return PLAN
        assert schema is Findings
        offered = "the project" if "# Documents" in content else name
        assert f"{offered} itself has that capability\n  with this offer: {OFFERS[offered]}; quote" in content
        assert "No quote, no yes" in content
        assert (
            f"# Questions\n1. Does {offered} offer 'Schadenserkennung': Findet Schäden selbst?\n"
            f"2. Does {offered} offer '3D-Modell': Zeigt das Bauwerk in 3D?"
        ) in content
        if "# Documents" in content:
            project_reads.append(content)
            checks = [
                Finding(feature=1, quote="cracks are found automatically"),
                Finding(feature=2, quote="a 3D model"),
                Finding(feature=3, quote="Reports are written"),
            ]
            return Findings(checks=checks)
        return Findings(checks=PAGE_FINDINGS.get(name, []))

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: BENTLEY_SITE if url == BENTLEY else [])
    monkeypatch.setattr(service.web, "crawled_pages", lambda url: mapped.append(url) or [])
    monkeypatch.setattr(service.web, "extract_pages", extract_pages)
    monkeypatch.setattr(service.web, "searched", lambda *args: pytest.fail("no site searches"))
    monkeypatch.setattr(service.llm, "complete", complete)

    section = service.build(CONTEXT, REPORT)

    assert [(feature.name, feature.kind) for feature in section.features] == [
        ("Schadenserkennung", "asset"),
        ("3D-Modell", "asset"),
        ("Prüfbericht", "market"),
        ("Mobile App", "market"),
    ]
    facts = [(it.name, it.region, it.flag, it.founded, it.business_model) for it in section.competitors]
    assert facts == [("Fraunhofer", "europe", "de", 0, ""), ("Bentley", "us", "us", 1984, "Abo")]
    fraunhofer, bentley = section.competitors
    assert [(check.feature, check.quote, check.url) for check in bentley.checks] == [
        (1, "finds cracks in photos automatically", BENTLEY_FEATURES),
        (2, "builds a 3D model of every bridge", BENTLEY_FEATURES),
        (4, "plans drone flights automatically", BENTLEY),
    ]
    assert [(check.feature, check.url) for check in fraunhofer.checks] == [(1, FRAUNHOFER), (2, FRAUNHOFER)]
    assert [it.pages for it in section.competitors] == [1, 2]
    assert [BENTLEY, BENTLEY_FEATURES] in read
    assert len(plans) == 2
    assert "3. Prüfbericht" not in plans[0]
    assert "3. Prüfbericht" in plans[1]
    assert len(project_reads) == 1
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
    assert len(project_searches) == 1
    assert [(check.feature, check.quote, check.document, check.page, check.url) for check in section.project] == [
        (1, "cracks are found automatically", "a.pdf", 2, ""),
        (2, "builds 3D twins of bridges", "", 0, PROJECT_SITE),
        (3, "Reports are written", "a.pdf", 2, ""),
    ]


@pytest.mark.usefixtures("no_logos")
def test_the_projects_documents_are_read_while_the_competitors_are_studied(monkeypatch):
    meeting = threading.Barrier(2, timeout=2)
    market = Market(features=FEATURES, competitors=[Candidate(name="Bentley", url=BENTLEY)])

    def study(competitor, lead, features):
        meeting.wait()
        competitor.offer = "Entwickelt Software für Bauwerke."
        competitor.checks = [Check(feature=n, quote=f"quote {n}", url=BENTLEY) for n in (1, 2)]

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


def test_the_batches_of_the_project_documents_are_read_at_the_same_time(monkeypatch):
    meeting = threading.Barrier(len(PAGES), timeout=2)

    def complete(messages, schema, thinking=True, temperature=None):
        meeting.wait()
        return Findings(checks=[])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", lambda *args: (Findings(), {}))
    monkeypatch.setattr(service, "BATCH_CHARS", 1)

    assert service.standing(CONTEXT, REPORT, FEATURES, "a") == []


def test_the_project_column_reads_only_the_projects_own_documents(monkeypatch):
    canvas = Document(name="canvas_rival.pdf", pages=[Page(number=1, text="Rival liefert anpassbare Kerne.")])
    context = CONTEXT.model_copy(update={"documents": [*CONTEXT.documents, canvas]})
    background = DocumentSource(name="canvas_rival.pdf", kind="other", about="Wettbewerber", own=False)
    report = REPORT.model_copy(update={"profile": FactSheet(documents=[background])})
    tasks = []

    def complete(messages, schema, thinking=True, temperature=None):
        tasks.append(messages[0]["content"])
        return Findings(checks=[])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", lambda *args: (Findings(), {}))

    service.standing(context, report, FEATURES, "a")

    assert tasks
    assert not any("Rival liefert" in task for task in tasks)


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


def test_a_competitor_on_a_site_of_the_project_and_ticks_quoting_such_a_site_are_dropped():
    project = [
        Check(feature=1, quote="q", url="https://clinicalepi.de/projects/twinchain.html"),
        Check(feature=2, quote="q", url="https://github.com/project/code"),
        Check(feature=3, quote="q", document="a.pdf", page=1),
    ]
    partner = Competitor(name="EpiPredict", url="https://www.clinicalepi.de/projects/spaceImpact.html")
    rival = Competitor(
        name="Rival",
        url="https://github.com/rival/sim",
        checks=[
            Check(feature=1, quote="q", url="https://rival.example/"),
            Check(feature=2, quote="q", url="https://clinicalepi.de/projects/twinchain.html"),
        ],
    )
    sub = Competitor(name="Sub", url="https://cs.hm.edu/tool")

    sites = own_sites(project, "https://www.hm.edu/twinchain")
    kept = apart([partner, rival, sub], sites)

    assert sites == {"clinicalepi.de", "hm.edu"}
    assert [it.name for it in kept] == ["Rival"]
    assert [check.url for check in rival.checks] == ["https://rival.example/"]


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
    assert MAX_MARKET_FEATURES == 4
    assert [feature.name for feature in features] == ["Wärmebild", "Bericht", "App", *extras]
    assert {feature.kind for feature in features} == {"market"}


def test_competitors_with_fewer_than_two_ticks_show_too_little_to_compare(monkeypatch):
    competitors = [Competitor(name=f"C{n}", url=f"https://c{n}.example", offer="o") for n in range(3)]
    competitors[1].checks = [Check(feature=1, quote="q"), Check(feature=2, quote="r")]
    competitors[2].checks = [Check(feature=1, quote="q")]

    assert [it.name for it in ticked(competitors)] == ["C1"]
    assert (MAX_COMPETITORS, service.SHOWN) == (12, 10)


def test_each_feature_is_given_with_its_test_where_it_has_one():
    features = [Feature(name="Offen", meaning="Offene Kerne.", test="States its cores are open source."), FEATURES[1]]

    assert (
        numbered(features)
        == "1. Offen: Offene Kerne. Test: States its cores are open source.\n2. 3D-Modell: Zeigt das Bauwerk in 3D."
    )


def test_the_first_10_competitors_with_a_tick_are_shown_by_region():
    regions = ["other", "us", "europe", "other", "us", *["other"] * 8]
    competitors = [
        Competitor(
            name=f"C{n}", url=f"https://c{n}.example", offer="o", region=region, checks=[Check(feature=1, quote="q")]
        )
        for n, region in enumerate(regions)
    ]
    competitors[0].checks = []
    competitors[3].offer = " "

    names = [it.name for it in displayed(competitors, service.SHOWN)]

    assert names == ["C2", "C1", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11"]


def test_a_competitor_site_given_without_a_scheme_is_found_in_the_results_it_appears_in():
    seen = {"https://www.h3zoom.ai/company": {"title": "H3 Zoom", "content": "Facade inspection."}}
    candidates = [Candidate(name="H3 Zoom", url="h3zoom.ai"), Candidate(name="Other", url="other.example")]

    picked_ = picked(candidates, seen, [])

    assert [(it.url, it.unverified) for it in picked_] == [
        ("https://h3zoom.ai", False),
        ("https://other.example", True),
    ]


def test_competitors_with_more_ticks_are_shown_before_closer_ones_with_fewer():
    ticks = [1, 4, 0, 2, 4]
    competitors = [
        Competitor(name=f"C{n}", url=f"https://c{n}.example", offer="o", checks=[Check(feature=1, quote="q")] * count)
        for n, count in enumerate(ticks)
    ]

    assert [it.name for it in displayed(competitors, 3)] == ["C1", "C4", "C3"]


def test_competitors_without_a_tick_fill_the_table_only_where_too_few_have_one():
    competitors = [Competitor(name=f"C{n}", url=f"https://c{n}.example", offer="o") for n in range(8)]
    competitors[5].checks = [Check(feature=1, quote="q")]

    assert [it.name for it in displayed(competitors, 3)] == ["C5", "C0", "C1"]


def test_a_competitor_found_on_a_news_page_is_read_on_its_own_site_once_its_profile_shows_it(monkeypatch):
    own, invented = "https://www.e4company.example/", "https://invented.example/"
    results = {own: {"title": "E4", "content": "Server"}}
    read = []
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: read.append(url) or [])
    monkeypatch.setattr(service.web, "crawled_pages", lambda url: [])
    monkeypatch.setattr(service.web, "extract_pages", lambda urls: {})

    def found(url, site):
        profile = Profile(site=site, offer="o", customers="c")
        monkeypatch.setattr(service.web, "research", lambda *args: (profile, results))
        competitor = Competitor(name="E4", url=url)
        service.discovered(competitor, {}, FEATURES, "a")
        return competitor.url

    product = "https://www.e4company.example/rsv10"
    assert found(NEWS, own) == own
    assert found(product, own) == product
    assert found(NEWS, invented) == NEWS
    assert found(NEWS, "") == NEWS
    assert read == [own, product, NEWS, NEWS]


def test_a_general_statement_about_a_standard_shows_no_feature():
    assert "a general statement about a technology, standard or market" in " ".join(prompts.CHECKS.split())


def test_a_failed_search_of_the_projects_web_pages_leaves_its_documents_evidence(monkeypatch, caplog):
    def research(*args):
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(
        service.llm,
        "complete",
        lambda messages, schema, thinking=True, temperature=None: Findings(
            checks=[Finding(feature=1, quote="cracks are found automatically")]
        ),
    )

    checks = service.standing(CONTEXT, REPORT, FEATURES, "a")

    assert [(check.feature, check.document) for check in checks] == [(1, "a.pdf")]
    assert any("web pages not read" in message for message in caplog.messages)


def test_a_quote_in_another_language_is_checked_as_written_and_keeps_its_translation():
    source = Source("Система находит трещины на мостах.", "https://sodis.example/")
    finding = Finding(feature=1, quote="Система находит трещины на мостах", translation="The system finds cracks.")

    [check] = located([finding], [source], 1)

    assert (check.quote, check.translation) == ("Система находит трещины на мостах", "The system finds cracks.")
    assert "translation" in prompts.CHECKS


def test_a_translation_that_only_says_none_is_needed_is_dropped():
    source = Source("Automated generation of a custom compiler.", "https://codasip.example/studio")
    finding = Finding(
        feature=1,
        quote="Automated generation of a custom compiler",
        translation="empty (English text provided in source)",
    )

    [check] = located([finding], [source], 1)

    assert check.translation == ""


def test_a_translation_of_several_lines_is_the_models_notes_and_dropped():
    source = Source("We will have RISC-V platforms at TRL 7.", "https://isolde.example/d6.5.pdf")
    notes = '1. Systembereitstellung: ✔️\nQuote: "We will have RISC-V platforms"\nTranslation: \nSource: x'
    finding = Finding(feature=1, quote="We will have RISC-V platforms", translation=notes)

    [check] = located([finding], [source], 1)

    assert check.translation == ""


def test_a_placeholder_quote_shows_no_feature_even_where_its_letters_occur():
    source = Source("National bridges: none. The app finds cracks automatically.", "https://acme.example")
    findings = [Finding(feature=1, quote="N/A"), Finding(feature=2, quote="None"), Finding(feature=3, quote="")]
    findings.append(Finding(feature=3, quote="finds cracks automatically"))

    assert [(check.feature, check.quote) for check in located(findings, [source], 3)] == [
        (3, "finds cracks automatically")
    ]


def test_an_answer_of_no_shows_no_feature_even_with_a_quote_in_the_source():
    source = Source("The app finds cracks automatically.", "https://acme.example")
    findings = [Finding(feature=1, offered=False, quote="finds cracks automatically")]

    assert located(findings, [source], 1) == []


def test_core_features_take_the_broader_wording_but_what_is_new_stays():
    core = [
        Feature(name="Schadenserkennung", meaning="Findet Risse an Spannbetonbrücken.", test="t1"),
        Feature(name="Bildkopplung", meaning="Trägt Bildschäden ins Bauwerksmodell.", test="t2"),
    ]
    worded = [Capability(name="x", meaning="Findet Schäden am Bauwerk.", test="b1"), Capability(name="y", meaning="z")]

    widened(core, worded)

    assert [(it.name, it.meaning, it.test) for it in core] == [
        ("Schadenserkennung", "Findet Schäden am Bauwerk.", "b1"),
        ("Bildkopplung", "Trägt Bildschäden ins Bauwerksmodell.", "t2"),
    ]
    widened(core, worded[:1])
    assert core[0].meaning == "Findet Schäden am Bauwerk."


def test_features_without_a_limit_are_all_kept_and_none_is_logged_as_dropped(caplog):
    caplog.set_level("DEBUG")

    assert [feature.name for feature in arranged(FEATURES[:2])] == ["Schadenserkennung", "3D-Modell"]
    assert "dropped" not in caplog.text


def test_a_capability_list_is_capped_so_a_looping_answer_cannot_run_on():
    with pytest.raises(ValidationError):
        Capabilities(capabilities=[f"Fähigkeit {n}" for n in range(31)])


def test_the_list_of_named_competitors_is_capped_so_a_looping_answer_cannot_run_on():
    assert Rivals.model_json_schema()["properties"]["names"]["maxItems"] == 20
    with pytest.raises(ValidationError):
        Rivals(names=[f"Firma {n}" for n in range(21)])


def test_a_failed_capability_listing_costs_only_its_batch(monkeypatch, caplog):
    def complete(messages, schema, thinking=True, temperature=None):
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.llm, "complete", complete)

    assert service.stated("Acme", "o", [Source("text", "https://acme.example")]) == []
    assert "capabilities of 'Acme' not listed" in caplog.text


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

    assert [comparable(it) for it in (closed, rumored)] == [False, True]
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
