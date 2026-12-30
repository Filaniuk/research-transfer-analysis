import threading

import pytest
from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections.phase_00_profile.schemas import Concept
from report_generator.sections.phase_00_profile.schemas import Profile as FactSheet
from report_generator.sections.phase_00_profile.schemas import Source as DocumentSource
from report_generator.sections.phase_01_overview.schemas import Institution, Overview, Person
from report_generator.sections.phase_02_introduction.schemas import Introduction, Logic, Step
from report_generator.sections.phase_04_problems.schemas import Problem, Problems
from report_generator.sections.phase_05_business_models.schemas import Asset, BusinessModels, Category
from report_generator.sections.phase_06_competition import prompts, service
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Capabilities,
    Capability,
    Check,
    Competition,
    Competitor,
    Description,
    Feature,
    Finding,
    Findings,
    Market,
    MarketFeatures,
    Offered,
    Overlaps,
    Plan,
    Profile,
    Rivals,
    Scouted,
)
from report_generator.sections.phase_06_competition.service import rivals as named_by_documents
from report_generator.sections.phase_06_competition.utils import (
    CORE_FEATURES,
    MARKET_CANDIDATES,
    MAX_COMPETITORS,
    MAX_MARKET_FEATURES,
    apart,
    arranged,
    comparable,
    displayed,
    distinct_logos,
    located,
    makers,
    numbered,
    own_sites,
    picked,
    placed,
    product_page,
    profiled,
    ranked,
    regrouped,
    related,
    ticked,
    widened,
)
from report_generator.sections.utils import Source, batches, mixed, plain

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
    BENTLEY: {"title": "iTwin", "content": "Software for bridges. Founded in 1984. Based in Exton, Pennsylvania."},
    FRAUNHOFER: {"title": "Fraunhofer IIS", "content": "Research on bridges."},
    RECONSTRUCT: {"title": "Reconstruct", "content": "Reality mapping."},
    NEWS: {"title": "Inspection news", "content": "Bentley offers automatic damage reports."},
    HM: {"title": "HM", "content": "Brücken prüfen"},
}


PROFILES = {
    "Bentley": Profile(
        headquarters="Exton, USA",
        founded=1984,
        founded_quote="Founded in 1984.",
        country_quote="Based in Exton, Pennsylvania",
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


PROFILE_RESULTS = {"Nippon Inspect": {NIPPON: {"title": "Nippon Inspect", "content": "Bridge inspection in Japan."}}}


OFFERS = {name: profile.offer for name, profile in PROFILES.items()} | {"the project": "Bauwerkszwilling: p s"}


OWN_PAGES = {
    BENTLEY: "iTwin plans drone flights automatically.",
    BENTLEY_FEATURES: "iTwin builds a 3D model of every bridge.\niTwin finds cracks in photos automatically.",
    FRAUNHOFER: "Automatic crack detection for bridges. Our scanner builds 3D models of bridges. An app shows them.",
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
    "Fraunhofer": [
        Finding(feature=1, quote="automatic crack detection"),
        Finding(feature=2, quote="builds 3D models"),
        Finding(feature=4, quote="An app shows them"),
    ],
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

    def research(task, schema, max_searches, results, temperature=None):
        if schema is Scouted:
            return Scouted(), {}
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

    def research(task, schema, max_searches, results, temperature=None):
        if schema is Scouted:
            return Scouted(), {}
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

    def research(task, schema, max_searches, results, temperature=None):
        assert results == service.RESULTS_PER_SEARCH > 5
        finding = {Market: service.TEMPERATURE, Scouted: service.TEMPERATURE, Findings: service.CHECK_TEMPERATURE}
        assert temperature == finding.get(schema)
        if schema is Scouted:
            return Scouted(), {}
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
            assert "the 8 to 12 competitors" in task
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
        low = schema in (Findings, Overlaps, Description, MarketFeatures)
        assert temperature == (service.CHECK_TEMPERATURE if low else service.TEMPERATURE)
        if schema is Overlaps:
            return Overlaps()
        name = content.split('"')[1]
        if schema is Capabilities:
            assert f"The offer: {OFFERS[name]}\n" in content
            return Capabilities(capabilities=CAPABILITIES.get(name, []))
        if schema is MarketFeatures:
            assert f"{service.MARKET_CANDIDATES} capabilities beyond the core" in content
            assert "a detail of one sensor, effect or signal" in content
            assert "check it against each core feature" in content
            assert "split by a hyphen" not in content
            assert "# Core features\n1. Schadenserkennung: Findet Schäden selbst.\n2. 3D-Modell" in content
            assert content.endswith(f"their websites state\n{LISTS}")
            return MARKET_FEATURES
        if schema is Description:
            assert "Zwilling" not in content
            return Description(business_model="0")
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
        ("Mobile App", "market"),
    ]
    facts = [(it.name, it.region, it.flag, it.founded, it.business_model) for it in section.competitors]
    assert facts == [("Bentley", "us", "us", 1984, "Abo"), ("Fraunhofer", "europe", "de", 0, "")]
    bentley, fraunhofer = section.competitors
    assert [(check.feature, check.quote, check.url) for check in bentley.checks] == [
        (1, "finds cracks in photos automatically", BENTLEY_FEATURES),
        (2, "builds a 3D model of every bridge", BENTLEY_FEATURES),
        (3, "plans drone flights automatically", BENTLEY),
    ]
    assert [(check.feature, check.url) for check in fraunhofer.checks] == [(n, FRAUNHOFER) for n in (1, 2, 3)]
    assert [it.pages for it in section.competitors] == [2, 1]
    assert [BENTLEY, BENTLEY_FEATURES] in read
    assert len(plans) == 2
    assert "3. Prüfbericht" not in plans[0]
    assert "3. Prüfbericht" in plans[1]
    assert len(project_reads) == 2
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

    monkeypatch.setattr(
        service.web, "research", lambda task, schema, searches, results, temperature=None: (market, SEEN)
    )
    monkeypatch.setattr(service, "scouted", lambda *args: ([], {}))
    monkeypatch.setattr(service, "discovered", lambda competitor, seen, core, asset, institutes: None)
    monkeypatch.setattr(service, "compared", lambda *args: FEATURES)
    monkeypatch.setattr(service, "study", study)
    monkeypatch.setattr(service, "standing", standing)
    monkeypatch.setattr(service, "tidy", lambda section, title: section)

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.competitors] == ["Bentley"]
    assert [check.quote for check in section.project] == ["cracks are found automatically"]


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
    monkeypatch.setattr(service.web, "research", lambda *args, **options: (Findings(), {}))

    service.standing(context, report, FEATURES, "a")

    assert tasks
    assert not any("Rival liefert" in task for task in tasks)


def test_the_project_column_is_checked_with_the_problems_still_open(monkeypatch):
    def problem(title, status):
        return Problem(title=title, impact="Fehlt.", severity=3, evidence="e", status=status, reason="r")

    problems = Problems(problems=[problem("Lüftung fehlt", "open"), problem("Daten fehlen", "solved")])
    tasks = []

    def complete(messages, schema, thinking=True, temperature=None):
        tasks.append(messages[0]["content"])
        return Findings(checks=[])

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "research", lambda task, *args, **options: tasks.append(task) or (Findings(), {}))

    service.standing(CONTEXT, REPORT.model_copy(update={"problems": problems}), FEATURES, "a")

    assert len(tasks) > 1
    assert all("- Lüftung fehlt: Fehlt.\n" in task and "Daten fehlen" not in task for task in tasks)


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

    def research(task, schema, max_searches, results, temperature=None):
        return {Market: (market, SEEN), Scouted: (Scouted(), {})}.get(schema, (profile, {}))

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

    extras = [f"Extra {n}" for n in range(MARKET_CANDIDATES - 3)]
    assert (MARKET_CANDIDATES, MAX_MARKET_FEATURES) == (10, 6)
    assert [feature.name for feature in features] == ["Wärmebild", "Bericht", "App", *extras]
    assert {feature.kind for feature in features} == {"market"}


def test_competitors_with_fewer_than_two_ticks_show_too_little_to_compare(monkeypatch):
    competitors = [Competitor(name=f"C{n}", url=f"https://c{n}.example", offer="o") for n in range(3)]
    competitors[1].checks = [Check(feature=1, quote="q"), Check(feature=2, quote="r")]
    competitors[2].checks = [Check(feature=1, quote="q")]

    assert [it.name for it in ticked(competitors)] == ["C1"]
    assert (MAX_COMPETITORS, service.SHOWN) == (20, 10)


def test_each_feature_is_given_with_its_test_where_it_has_one():
    features = [Feature(name="Offen", meaning="Offene Kerne.", test="States its cores are open source."), FEATURES[1]]

    assert (
        numbered(features)
        == "1. Offen: Offene Kerne. Test: States its cores are open source.\n2. 3D-Modell: Zeigt das Bauwerk in 3D."
    )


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
        monkeypatch.setattr(service.web, "research", lambda *args, **options: (profile, results))
        competitor = Competitor(name="E4", url=url)
        service.discovered(competitor, {}, FEATURES, "a", [])
        return competitor.url

    product = "https://www.e4company.example/rsv10"
    assert found(NEWS, own) == own
    assert found(product, own) == product
    assert found(NEWS, invented) == NEWS
    assert found(NEWS, "") == NEWS
    assert read == [own, product, NEWS, NEWS]


def test_a_general_statement_about_a_standard_shows_no_feature():
    assert "a general statement about a technology, standard or market" in " ".join(prompts.CHECKS.split())


def test_a_site_no_result_shows_counts_only_if_its_address_and_home_page_name_the_competitor(monkeypatch):
    pages = {
        "https://www.gama-platform.example": "<html><p>The GAMA Platform simulates cities.</p></html>",
        "https://gama.example": "<html><p>A radio station</p></html>",
        "https://platform.example": None,
    }
    monkeypatch.setattr(service.web, "opened", lambda url: pages[url])
    monkeypatch.setattr(service.web, "research", lambda *args, **options: (profile, {}))

    def found(site):
        nonlocal profile
        profile = Profile(site=site, offer="o", customers="c")
        competitor = Competitor(name="GAMA Platform", url="https://ieeexplore.ieee.org/9247632", unverified=True)
        service.discovered(competitor, {}, [], "a", [])
        return competitor.url, competitor.unverified

    profile = None

    assert found("www.gama-platform.example") == ("https://www.gama-platform.example", False)
    assert found("https://gama.example") == ("https://ieeexplore.ieee.org/9247632", True)
    assert found("https://platform.example") == ("https://ieeexplore.ieee.org/9247632", True)
    assert found("https://other.example") == ("https://ieeexplore.ieee.org/9247632", True)


def test_market_features_that_repeat_another_row_are_dropped_while_enough_are_left(monkeypatch):
    more = [Feature(name=name, meaning="m", kind="market") for name in ("App", "Karte", "Bericht", "Export")]
    asked = []

    def complete(messages, schema, temperature=None):
        asked.append(messages[0]["content"])
        return Overlaps(repeats=repeats)

    monkeypatch.setattr(service.llm, "complete", complete)
    first = len(FEATURES) + 1

    core = ["Schadenserkennung", "3D-Modell", "3d-modell"]
    repeats = [1, first + 1]
    assert [it.name for it in service.distinct(FEATURES, more)] == [*core, "App", "Bericht", "Export"]
    repeats = [first, first + 1]
    assert service.distinct(FEATURES, more) == [*FEATURES, *more]
    repeats = [1, 2, 3]
    assert [it.name for it in service.distinct(FEATURES, more)] == [*core[:2], "App", "Karte", "Bericht", "Export"]
    assert "the numbers from 3 on" in asked[0]
    assert f"{first + 3}. Export: m" in asked[0]


def test_a_competitor_is_described_from_its_own_pages_and_quotes_alone(monkeypatch):
    competitor = Competitor(
        name="VIRIS", url="https://viris.example", offer="Koppelt Mikrodaten.", customers="Ämter", business_model="Abo"
    )
    competitor.checks = [Check(feature=1, quote="computes the airborne risk", url=competitor.url)]
    replies = [
        Description(
            offer="Berechnet das Risiko in Räumen.", customers="keine Angabe", business_model="kostenlos, quelloffen"
        ),
        TimeoutError("gateway"),
    ]
    asked = []

    def complete(messages, schema, thinking=True, temperature=None):
        asked.append(messages[0]["content"])
        if isinstance(reply := replies.pop(0), Exception):
            raise reply
        return reply

    monkeypatch.setattr(service.llm, "complete", complete)

    for _ in range(2):
        service.presented(competitor, [Source("MIT licence", competitor.url)])
        assert (competitor.offer, competitor.customers) == ("Berechnet das Risiko in Räumen.", "Ämter")
        assert competitor.business_model == "kostenlos, quelloffen"
    assert "- computes the airborne risk" in asked[0]
    assert "MIT licence" in asked[0]
    assert "Koppelt Mikrodaten" not in asked[0]


def test_a_search_that_lists_none_of_its_results_is_asked_once_more(monkeypatch):
    base = {"title": "t", "subtitle": "s", "asset": "a", "concept": "c", "own": "o"}
    asked = []

    def complete(messages, schema, temperature):
        assert temperature == service.TEMPERATURE
        asked.append(messages[0]["content"])
        return Scouted(competitors=[Candidate(name="Bentley", url=BENTLEY)])

    monkeypatch.setattr(service.web, "research", lambda *args, **options: (Scouted(), seen))
    monkeypatch.setattr(service.llm, "complete", complete)

    seen = {BENTLEY: {"url": BENTLEY, "title": "Bentley iTwin", "content": "Bridges"}}
    assert [it.name for it in service.scouted("tools", base)[0]] == ["Bentley"]
    assert "Bentley iTwin" in asked[0].split("# Search results")[1]
    seen = {}
    assert service.scouted("tools", base) == ([], {})
    assert len(asked) == 1


def test_publishers_and_code_hosts_count_as_sites_many_projects_share():
    urls = ["https://link.springer.com/article/1", "https://github.com/acme/sim", "https://www.acme.example/"]

    assert [service.shared(url) for url in urls] == [True, True, False]


def test_a_failed_search_of_the_projects_web_pages_leaves_its_documents_evidence(monkeypatch, caplog):
    def research(*args, **options):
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


def test_an_answer_of_no_shows_no_feature_even_with_a_quote_in_the_source():
    source = Source("The app finds cracks automatically.", "https://acme.example")
    findings = [Finding(feature=1, offered=False, quote="finds cracks automatically")]

    assert located(findings, [source], 1) == []


@pytest.mark.parametrize(
    ("translation", "kept"),
    [
        ("The system finds cracks.", "The system finds cracks."),
        ("empty (English text provided in source)", ""),
        ('1. Systembereitstellung: ✔️\nQuote: "We will have RISC-V platforms"\nTranslation: \nSource: x', ""),
    ],
)
def test_a_quote_is_checked_as_written_and_keeps_only_a_real_translation(translation, kept):
    quote = "Система находит трещины на мостах"
    finding = Finding(feature=1, quote=quote, translation=translation)

    [check] = located([finding], [Source(f"{quote}.", "https://sodis.example/")], FEATURES[:1])

    assert (check.quote, check.translation) == (quote, kept)


def test_a_placeholder_quote_or_an_answer_of_no_shows_no_feature():
    source = Source("National bridges: none. The app finds cracks automatically.", "https://acme.example")
    findings = [Finding(feature=1, quote="N/A"), Finding(feature=2, quote="None"), Finding(feature=3, quote="")]
    findings.append(Finding(feature=1, offered=False, quote="finds cracks automatically"))
    findings.append(Finding(feature=3, quote="finds cracks automatically"))

    assert [(check.feature, check.quote) for check in located(findings, [source], FEATURES[:3])] == [
        (3, "finds cracks automatically")
    ]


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


def test_a_market_feature_stays_only_where_two_competitors_back_it_and_the_most_backed_comes_first():
    names = ["Scan", "Bericht", "Wärmebild", "Sensoren", "Portfolio"]
    features = [Feature(name=name, meaning="m", kind="asset" if name == "Scan" else "market") for name in names]
    project = [Check(feature=1, quote="a"), Check(feature=4, quote="only the project shows it")]
    rows = [[2, 3, 5], [3, 5], [5]]
    rivals = [[Check(feature=number, quote="q") for number in row] for row in rows]

    regrouped(features, [project, *rivals])

    assert [feature.name for feature in features] == ["Scan", "Portfolio", "Wärmebild"]
    assert [[check.feature for check in row] for row in [project, *rivals]] == [[1], [2, 3], [2, 3], [2]]


@pytest.mark.parametrize("core", [5, 2])
def test_the_table_holds_at_most_eleven_rows_with_more_of_the_market_where_the_core_is_small(core):
    features = [Feature(name=f"F{n}", meaning="m", kind="asset" if n < core else "market") for n in range(15)]
    project = [Check(feature=n, quote="q") for n in range(1, core + 1)]
    rows = [[Check(feature=n, quote="q") for n in range(1, 16)] for _ in range(2)]

    regrouped(features, [project, *rows])

    assert [feature.name for feature in features] == [f"F{n}" for n in range(CORE_FEATURES + MAX_MARKET_FEATURES)]
    assert [len(row) for row in rows] == [11, 11]


def test_a_link_to_a_file_or_to_the_projects_own_tool_becomes_the_home_page():
    links = {
        "A": "https://www.acme.example/pdfs/simulation.pdf",
        "B": "https://sim.example/approaches/crowdtool.html",
        "C": "https://tool.example/product",
        "D": "https://github.com/lab/crowdtool-viewer",
    }

    kept = picked([Candidate(name=name, url=url) for name, url in links.items()], {}, ["Projekt", "CrowdTool"])

    assert [it.url for it in kept] == ["https://www.acme.example/", "https://sim.example/", links["C"], links["D"]]


def test_a_competitor_described_like_the_project_itself_gets_no_such_description(monkeypatch):
    asset = "Ein System, das Simulationsmodelle verbindet, um Ausbreitung vorherzusagen. Vermeidet Fehlentscheidungen."

    def offer_of(offer):
        monkeypatch.setattr(service.web, "research", lambda *args, **options: (Profile(offer=offer, customers="c"), {}))
        competitor = Competitor(name="Sim", url="https://sim.example/")
        return service.discovered(competitor, {}, [], asset, []).profile.offer

    assert (
        offer_of("Verbindet Simulationsmodelle zur Vorhersage der Ausbreitung und vermeidet Fehlentscheidungen.") == ""
    )
    other = "Bietet Simulationssoftware zur Vorhersage der globalen Ausbreitung für Behörden."
    assert offer_of(other) == other


def test_a_founding_year_needs_the_passage_that_states_it():
    cited = "epiworld (Vega Yon 2026) is a fast framework, see Vega Yon et al. 2026"
    venue, chinese = "[KDD 2026] FRED code, published 2026, © 2026 GitHub, Inc.", "协会成立于2022年2月18日"
    page = plain(f"FRED uses census data of 2001. FRED was first released in 2010. {cited}. FRED (since 2010)")
    page += plain(venue) + plain(chinese)

    def founded(year, quote):
        competitor = Competitor(name="FRED", url="https://fred.example/")
        profiled(competitor, Profile(offer="o", customers="c", founded=year, founded_quote=quote), page)
        return competitor.founded

    assert founded(2010, "FRED was first released in 2010") == 2010
    assert founded(2001, "") == 0
    assert founded(2001, "FRED was first released in 2010") == 0
    assert founded(2001, "FRED was founded in 2001") == 0
    assert founded(2026, cited) == 0
    assert founded(2010, "FRED (since 2010)") == 2010
    assert founded(2026, venue) == 0
    assert founded(2022, chinese) == 2022


def test_a_country_needs_a_passage_or_the_address_of_the_site():
    def seat(url, quote, country="us"):
        competitor = placed(Competitor(name="Sim", url=url, country=country))
        found = Profile(offer="o", customers="c", headquarters="Sitz", country_quote=quote)
        profiled(competitor, found, plain("Sim is built at the University of Pittsburgh."))
        return competitor.country, competitor.region, competitor.flag, competitor.headquarters

    shown, unknown = ("US", "us", "us", "Sitz"), ("", "other", "", "")
    assert seat("https://github.com/lab/sim", "built at the University of Pittsburgh") == shown
    assert seat("https://github.com/lab/sim", "built in Boston") == unknown
    assert seat("https://github.com/lab/sim", "") == unknown
    assert seat("https://github.com/lab/sim", "", country="") == unknown
    assert seat("https://sim.pitt.edu/", "") == shown
    assert seat("https://www.sim.co.uk/", "", country="uk") == ("GB", "europe", "gb", "Sitz")


def test_a_quote_on_synthetic_data_shows_no_use_of_real_data():
    real = Feature(name="Messdaten", meaning="Bindet reale Daten ein.", test="States that it uses real-world data.")
    synthetic = "a synthetic population based on official statistics"
    mixed_data = "synthetic populations built from real-world data"
    source = Source(f"{synthetic}. {mixed_data}. Модель города", "https://acme.example")

    def kept(feature, **found):
        return [it.quote for it in located([Finding(feature=1, **found)], [source], [feature])]

    assert kept(real, quote=synthetic) == []
    assert kept(real, quote="Модель города", translation="A synthetic city model") == []
    assert kept(real, quote=mixed_data) == [mixed_data]
    assert kept(FEATURES[0], quote=synthetic) == [synthetic]


def test_a_competitor_whose_page_says_it_is_not_finished_is_not_shown(monkeypatch):
    def shown_with(passage):
        competitor = Competitor(name="Verband", url="https://verband.example", offer="Plant eine Simulation.")
        reply = Description(offer="Plant eine Simulation.", unfinished=passage)
        monkeypatch.setattr(service.llm, "complete", lambda messages, schema, temperature: reply)
        service.presented(competitor, [Source("Simulation (under construction)", competitor.url)])
        return comparable(competitor)

    assert not shown_with("Simulation (under construction)")
    assert shown_with("Simulation is planned for 2030")
    assert shown_with("")


def test_a_placeholder_in_a_profile_is_no_fact_and_closes_no_competitor():
    empty = {"headquarters": "keine Angabe", "business_model": "0", "customers": "n/a", "closed": "0"}
    profile = Profile(offer="Simuliert Epidemien.", **empty)
    competitor = Competitor(name="GradABM", url="https://github.com/lab/gradabm")

    profiled(competitor, profile, plain("GradABM since 2020, none closed"))

    assert (competitor.headquarters, competitor.business_model, competitor.customers) == ("", "", "")
    assert comparable(competitor)
    free = Profile(offer="o", customers="Forschende", business_model="kostenlos, quelloffen")
    assert (free.business_model, free.customers) == ("kostenlos, quelloffen", "Forschende")
    assert Description(business_model="Geschäftsmodell nicht ersichtlich.").business_model == ""
    told = "Findet Schäden, die bisher nicht bekannt waren."
    assert Description(offer=told).offer == told
    with pytest.raises(ValidationError):
        Profile(offer="0", customers="c")


def test_a_tool_stays_on_its_repository_unless_a_site_of_its_own_name_is_found(monkeypatch):
    maker, own = "https://www.maker.example/", "https://www.epirust.example/"
    seen = {url: {"title": "t", "content": "EpiRust"} for url in (maker, own)}
    monkeypatch.setattr(
        service.web, "research", lambda *args, **options: (Profile(site=site, offer="o", customers="c"), seen)
    )

    def linked():
        competitor = Competitor(name="EpiRust", url="https://github.com/maker/epirust")
        service.discovered(competitor, {}, [], "a", [])
        return competitor.url

    site = maker
    assert linked() == "https://github.com/maker/epirust"
    site = own
    assert linked() == own


def test_a_competitor_left_with_one_tick_after_rows_are_dropped_is_not_shown(monkeypatch):
    ticks = {"A": (1, 2, 3), "B": (1, 2, 3), "C": (2, 4)}
    market = Market(
        features=FEATURES[:2], competitors=[Candidate(name=it, url=f"https://{it}.example") for it in ticks]
    )
    more = [Feature(name=name, meaning="m", kind="market") for name in ("Karte", "Export")]

    def study(competitor, lead, features):
        competitor.offer = "o"
        competitor.checks = [Check(feature=n, quote=f"q{n}", url=competitor.url) for n in ticks[competitor.name]]

    monkeypatch.setattr(service, "rivals", lambda context: [])
    monkeypatch.setattr(service.web, "research", lambda *args, **options: (market, SEEN))
    monkeypatch.setattr(service, "scouted", lambda *args: ([], {}))
    monkeypatch.setattr(service, "discovered", lambda *args: setattr(args[0], "unverified", False))
    monkeypatch.setattr(service, "compared", lambda *args: [*FEATURES[:2], *more])
    monkeypatch.setattr(service, "study", study)
    monkeypatch.setattr(service, "standing", lambda *args: [Check(feature=1, quote="p"), Check(feature=2, quote="p")])
    monkeypatch.setattr(service, "tidy", lambda section, title: section)
    monkeypatch.setattr(service.logos, "logo", lambda url: "")

    section = service.build(CONTEXT, REPORT)

    assert [it.name for it in section.features] == ["Schadenserkennung", "3D-Modell", "Karte"]
    assert [it.name for it in section.competitors] == ["A", "B"]


def test_a_competitor_on_github_is_read_from_its_own_repository_only(monkeypatch):
    url = "https://github.com/Lab/Sim"
    pages = [f"{url}/blob/main/docs/usage.md", "https://github.com/features/actions", "https://github.com/Lab/Other"]
    read = []
    competitor = Competitor(name="Sim", url=url)
    results = {it: {"title": "t", "content": "Sim"} for it in [url, *pages, f"{url}/issues/4"]}
    monkeypatch.setattr(service.web, "research", lambda *args, **options: (Profile(offer="o", customers="c"), results))
    monkeypatch.setattr(service.web, "sitemap_pages", lambda url: pytest.fail("the sitemap lists GitHub's own pages"))
    monkeypatch.setattr(service.web, "crawled_pages", lambda url: pytest.fail("the crawl lists GitHub's own pages"))
    monkeypatch.setattr(service.web, "extract_pages", lambda urls: read.extend(urls) or {})

    service.discovered(competitor, {}, FEATURES, "a", [])

    assert read == [url, pages[0]]


def test_a_yes_without_a_quote_of_its_own_is_asked_for_once_more(monkeypatch):
    source = Source("Sim models schools. Sim tests masks and closures. Sim draws maps.", "https://sim.example")
    answers = [
        [
            Finding(feature=1, quote="Sim models schools"),
            Finding(feature=2, quote=""),
            Finding(feature=3, quote="Sim models schools"),
            Finding(feature=4, offered=False),
        ],
        [
            Finding(feature=1, quote="Sim draws maps"),
            Finding(feature=2, quote="Sim tests masks and closures"),
            Finding(feature=3, quote="Sim is the best"),
        ],
    ]
    asked = []

    def complete(messages, schema, temperature=None):
        asked.append(messages)
        return Findings(checks=answers[len(asked) - 1])

    monkeypatch.setattr(service.llm, "complete", complete)

    checks = service.proved("task", [source], FEATURES[:1] * 4)

    assert [(check.feature, check.quote) for check in checks] == [
        (1, "Sim models schools"),
        (2, "Sim tests masks and closures"),
    ]
    assert len(asked) == 2
    assert "questions 2, 3," in asked[1][-1]["content"]


def test_a_failed_second_question_leaves_the_quotes_found_before(monkeypatch):
    replies = iter([Findings(checks=[Finding(feature=1, quote="Sim models schools"), Finding(feature=2)])])

    def complete(messages, schema, temperature=None):
        if reply := next(replies, None):
            return reply
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.llm, "complete", complete)

    checks = service.proved("task", [Source("Sim models schools.", "https://sim.example")], FEATURES[:2])

    assert [check.feature for check in checks] == [1]


def test_a_competitor_whose_pages_the_model_fails_on_shows_no_feature_and_never_fails_the_run(monkeypatch):
    listed = [f"https://acme.example/product{n}" for n in range(20)]
    read = []

    def complete(*args, **kwargs):
        raise TimeoutError("no complete reply within 300 s")

    monkeypatch.setattr(service.llm, "complete", complete)
    monkeypatch.setattr(service.web, "extract_pages", lambda urls: read.extend(urls) or {url: "text" for url in urls})

    checks, read_texts = service.evidence(Competitor(name="Acme", url="https://acme.example"), "o", FEATURES, listed)

    assert (checks, len(read_texts)) == ([], 12)
    assert read == ["https://acme.example", *listed[:11]]


@pytest.mark.usefixtures("no_logos")
def test_each_kind_of_offer_has_a_search_of_its_own_and_a_failed_one_costs_only_itself(monkeypatch):
    tasks, profiled_names = [], []
    market = Market(features=[], competitors=[Candidate(name="Bentley", url=BENTLEY)])
    seen = {FRAUNHOFER: {"title": "Fraunhofer", "content": "c"}, RECONSTRUCT: {"title": "Reconstruct", "content": "c"}}

    def research(task, schema, max_searches, results, temperature=None):
        if schema is Market:
            return market, SEEN
        if schema is Scouted:
            tasks.append(task)
            if prompts.COMPANIES in task:
                raise TimeoutError("gateway")
            if prompts.TOOLS in task:
                return Scouted(competitors=[Candidate(name="Fraunhofer", url=FRAUNHOFER)]), seen
            if prompts.ALTERNATIVES in task:
                return Scouted(competitors=[Candidate(name="Reconstruct", url=RECONSTRUCT)]), seen
            return Scouted(), {}
        profiled_names.append(task.split('"')[1])
        return Profile(offer="o", customers="c"), {}

    monkeypatch.setattr(service.web, "research", research)

    section = service.build(CONTEXT, REPORT)

    assert len(tasks) == 5
    assert sorted(profiled_names) == ["Bentley", "Fraunhofer", "Reconstruct"]
    assert len(section.competitors) == 3
    assert "never list them again\nBentley, Fraunhofer\n" in tasks[-1]


def test_the_lists_are_mixed_so_every_kind_of_offer_is_among_the_first():
    one, two = ([Candidate(name=f"{kind}{n}", url="") for n in range(count)] for kind, count in (("a", 3), ("b", 1)))

    assert [it.name for it in mixed([one, two])] == ["a0", "b0", "a1", "a2"]


def test_a_competitor_found_twice_under_another_name_or_page_counts_once():
    candidates = [
        Candidate(name="Covasim", url="https://covasim.org"),
        Candidate(name="covasim", url="https://pypi.example/covasim"),
        Candidate(name="Covasim Modell", url="https://docs.covasim.org/tutorials"),
        Candidate(name="Sim", url="https://github.com/lab/sim"),
        Candidate(name="Sim Code", url="https://github.com/Lab/Sim/tree/main"),
        Candidate(name="Other", url="https://github.com/lab/other"),
    ]

    assert [it.name for it in picked(candidates, {}, [])] == ["Covasim", "Sim", "Other"]


def test_a_tool_named_with_its_maker_or_a_blog_counts_once_and_links_its_own_page():
    blog = Candidate(name="SimTool / FRED", url="https://www.simtool.example/blog/fred")
    tool = Candidate(name="FRED", url="https://github.com/lab/FRED")
    maker = Candidate(name="dwh GmbH / GEPOC", url="https://www.dwh.example/gepoc")

    for candidates in ([blog, maker, tool], [tool, maker, blog]):
        assert {(it.name, it.url) for it in picked(candidates, {}, [])} == {
            ("FRED", tool.url),
            ("dwh GmbH / GEPOC", maker.url),
        }


def test_an_offer_of_the_projects_own_institute_is_no_competitor_but_one_of_another_institute_is():
    overview = Overview(
        title="T",
        subtitle="s",
        institutions=[
            Institution(name="Universität Münster", units=["Institut für Epidemiologie"]),
            Institution(name="Gesundheitsamt Köln"),
            Institution(name="Ministerium", role="funder"),
        ],
        leads=[Person(name="Ada Lovelace", institution="Universität Münster"), Person(name="Bob Stone")],
    )
    names = makers(overview)
    results = {"https://gems.example": {"title": "GEMS", "content": "GEMS is built at the Institute of Epidemiology."}}
    quote = "GEMS is built at the Institute of Epidemiology"
    gems = Competitor(name="GEMS", url="https://gems.example")

    def shown_by(maker, passage):
        return related(gems, Profile(offer="o", customers="c", maker=maker, maker_quote=passage), names, results)

    assert names == [
        "Institut für Epidemiologie, Universität Münster",
        "Gesundheitsamt Köln",
        "Ada Lovelace, Universität Münster",
        "Bob Stone",
    ]
    assert shown_by(1, quote)
    assert not shown_by(0, quote)
    assert not shown_by(9, quote)
    assert not shown_by(1, "GEMS belongs to the project team")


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
