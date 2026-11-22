import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview.schemas import Overview, Person
from report_generator.sections.phase_02_introduction.schemas import Introduction, Item, Logic, Output, Step
from report_generator.sections.phase_03_relevant_articles import service
from report_generator.sections.phase_03_relevant_articles.schemas import Article, Picks, RelevantArticles
from report_generator.sections.phase_03_relevant_articles.utils import checked

DACL = "https://openaccess.thecvf.com/dacl10k"
REVIEW = "https://doi.org/10.1016/review"
OWN = "https://isprs-annals.copernicus.org/krefft"
TEAM = Fact(topic="team", value="Lorenz Krefft (doctoral researcher, HM)", source="paper.pdf, p. 1", quote="Krefft")
REPORT = Report(
    profile=Profile(facts=[TEAM]),
    overview=Overview(
        title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge", leads=[Person(name="Prof. Dr. Ludwig Hoegner")]
    ),
    introduction=Introduction(
        summary="",
        logic=Logic(problem="", approach="", goal=""),
        status="",
        steps=[
            Step(title="Risse erkennen", text="", technologies=["Drohnen", "LiDAR"]),
            Step(title="Zwilling bauen", text=""),
        ],
    ),
)


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])
    monkeypatch.setattr(service.web, "gather", lambda queries: {})
    monkeypatch.setattr(service.web, "extract", lambda url: "")


def article(title, url, authors, relevance="high"):
    return Article(relevance=relevance, title=title, year="2024", why="Hilft dem Projekt.", authors=authors, url=url)


def picked(*articles):
    return RelevantArticles(picks=Picks(**{f"article_{number}": it for number, it in enumerate(articles, 1)}))


def test_relevant_articles_keep_found_articles_by_others_most_relevant_first(monkeypatch):
    def research(task, schema, max_searches):
        assert "Prof. Dr. Ludwig Hoegner; Lorenz Krefft" in task
        assert "Risse erkennen (Drohnen, LiDAR); Zwilling bauen" in task
        assert max_searches == 16
        articles = [
            article("Digital twins for bridges: a review", REVIEW, ["A. Mohammadi"], relevance="medium"),
            article(
                "dacl10k: Benchmark for Bridge Damage",
                DACL,
                ["J. Flotzinger", "P. Rösch", "T. Braml", "X. Y"],
                "very_high",
            ),
            article("Crack detection in masonry", OWN, ["L. Krefft", "L. Hoegner"]),
            article("Invented paper", "https://invented.example/paper", ["Someone Else"]),
            article("dacl10k: Benchmark for Bridge Damage", DACL + "/", ["J. Flotzinger"], "unknown"),
        ]
        seen = {
            DACL: {
                "title": "dacl10k: Benchmark for Bridge Damage",
                "content": "Johannes Flotzinger, Philipp Rösch, Thomas Braml. WACV 2024",
            },
            REVIEW: {"title": "Digital twins for bridges: a review", "content": "Automation in Construction"},
            OWN: {"title": "Crack detection in masonry", "content": "ISPRS Annals"},
        }
        return picked(*articles), seen

    monkeypatch.setattr(service.web, "research", research)
    context = Context(
        id="c1", title="AInspect2Twin", files=[], documents=[Document(name="a.pdf", pages=[Page(number=1, text="x")])]
    )

    relevant_articles = service.build(context, REPORT)

    assert [(article.title, article.relevance) for article in relevant_articles.articles] == [
        ("dacl10k: Benchmark for Bridge Damage", "very_high"),
        ("Digital twins for bridges: a review", "medium"),
    ]
    assert relevant_articles.articles[0].authors == ["J. Flotzinger", "P. Rösch", "T. Braml"]


def test_relevant_articles_drop_articles_by_researchers_and_link_arxiv_abstracts(monkeypatch):
    html, mine = "https://arxiv.org/html/2501.00001v1", "https://arxiv.org/abs/2501.00002"

    def research(task, schema, max_searches):
        assert "Erika Muster" in task
        articles = [
            article("Bridge damage in the wild", html, ["A. Other"]),
            article("Our own bridge benchmark", mine, ["E. Muster"]),
        ]
        seen = {
            html: {"title": "Bridge damage in the wild", "content": "arXiv"},
            mine: {"title": "Our own bridge benchmark", "content": "arXiv"},
        }
        return picked(*articles), seen

    monkeypatch.setattr(service.web, "research", research)
    report = REPORT.model_copy(deep=True)
    report.overview.researchers = [Person(name="Erika Muster")]
    context = Context(id="c1", title="AInspect2Twin", files=[], documents=[])

    relevant_articles = service.build(context, report)

    assert [(article.title, article.url) for article in relevant_articles.articles] == [
        ("Bridge damage in the wild", "https://arxiv.org/abs/2501.00001v1")
    ]


def test_relevant_articles_drop_the_projects_own_results_and_work_on_its_own_sites(monkeypatch):
    dataset, lab, other = "https://arxiv.org/abs/2501.00004", "https://lab.example/projects/review", REVIEW

    def research(task, schema, max_searches):
        articles = [
            article("BridgeSet: A Benchmark of Bridge Cracks", dataset, []),
            article("A review of crack detection", lab, []),
            article("Digital twins for bridges: a review", other, []),
        ]
        seen = {
            dataset: {"title": "BridgeSet: A Benchmark of Bridge Cracks", "content": ""},
            lab: {"title": "A review of crack detection", "content": ""},
            other: {"title": "Digital twins for bridges: a review", "content": ""},
        }
        return picked(*articles), seen

    monkeypatch.setattr(service.web, "research", research)
    report = REPORT.model_copy(deep=True)
    report.overview.researchers = [Person(name="Erika Muster", page="https://lab.example/team/muster")]
    report.introduction.outputs = [Output(kind="datasets", items=[Item(kind="datasets", name="BridgeSet")])]

    relevant_articles = service.build(Context(id="c1", title="AInspect2Twin", files=[], documents=[]), report)

    assert [article.title for article in relevant_articles.articles] == ["Digital twins for bridges: a review"]


def test_relevant_articles_search_for_an_article_without_a_result_of_its_own(monkeypatch):
    paper = "https://proceedings.example/simulator"
    searched = []

    def research(task, schema, max_searches):
        return picked(article("An open driving simulator", "https://arxiv.org/abs/1711.00001", ["A. Muster"])), {}

    def gather(queries):
        searched.extend(queries)
        return {paper: {"url": paper, "title": "An open driving simulator", "content": "Ada Muster, 2017"}}

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "gather", gather)

    relevant_articles = service.build(Context(id="c1", title="AInspect2Twin", files=[], documents=[]), REPORT)

    assert searched == ["An open driving simulator"]
    assert [(it.url, it.authors) for it in relevant_articles.articles] == [(paper, ["A. Muster"])]


def test_relevant_articles_read_the_page_of_an_article_whose_excerpt_names_none_of_its_authors(monkeypatch):
    unnamed, named = "https://arxiv.org/abs/2501.00005", "https://arxiv.org/abs/2501.00006"
    journal = "https://www.Journal.example/Paper/AbC"
    read = []

    def research(task, schema, max_searches):
        articles = [
            article("Cracks at night", unnamed, ["A. Muster", "C. Invented", "O. Fremd"]),
            article("Cracks by day", named, ["B. Beispiel"]),
            article("Cracks in tunnels", journal, ["D. Probe"]),
        ]
        articles[0].year = "2021"
        seen = {
            unnamed: {"title": "Cracks at night", "content": "We detect cracks. Smith et al. 2019"},
            named: {"title": "Cracks by day", "content": "Bert Beispiel"},
            journal: {"title": "Cracks in tunnels", "content": "Tunnels crack."},
        }
        return picked(*articles), seen

    def extract(url):
        read.append(url)
        return "Cracks at night. Ada Muster¹, O¨ tto Fremd². 2019 2021"

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "extract", extract)

    relevant_articles = service.build(Context(id="c1", title="AInspect2Twin", files=[], documents=[]), REPORT)

    assert sorted(read) == ["https://arxiv.org/pdf/2501.00005", journal]
    assert [(it.title, it.authors, it.year) for it in relevant_articles.articles] == [
        ("Cracks at night", ["A. Muster", "O. Fremd"], ""),
        ("Cracks by day", ["B. Beispiel"], ""),
        ("Cracks in tunnels", [], ""),
    ]


def test_relevant_articles_ask_the_model_for_eight_fields_not_a_list():
    schema = RelevantArticles.model_json_schema()

    assert "articles" not in schema["properties"]
    assert [f"article_{number}" for number in range(1, 9)] == list(schema["$defs"]["Picks"]["properties"])


def test_relevant_articles_take_link_authors_and_year_from_their_own_result():
    first, second = "https://arxiv.org/html/2501.00001v1", "https://ar5iv.labs.arxiv.org/html/2501.00002"
    seen = {
        "https://citing.example/survey": {
            "title": "A survey of drone inspection",
            "content": "# A survey of drone inspection\nWe build on Cracks seen from drones by Otto Fremd, 2025.",
        },
        first: {"title": "Bridge damage in the wild", "content": "Ada Muster, Bert Beispiel. 2023"},
        "https://docs.example/bridges": {"title": "Datasets", "content": "# Concrete cracks at night\nA dataset."},
        second: {"title": "[2501.00002] Cracks seen from drones", "content": "Greta Probe"},
        "https://arxiv.org/pdf/2501.00002": {"title": "Cracks seen from drones", "content": ""},
        "https://journal.example/masonry": {
            "title": "Masonry under load",
            "content": "",
            "published_date": "Fri, 28 Aug 2020 00:00:00 GMT",
        },
    }
    wrong_link = article("Bridge damage in the wild", "https://arxiv.org/abs/2501.00002", ["A. Muster", "C. Invented"])
    swapped = article("Cracks seen from drones", "https://arxiv.org/abs/2501.00001", ["G. Probe"])
    swapped.year = "2025"
    crawled = article("Masonry under load", "https://journal.example/masonry", [])
    crawled.year = "2020"
    unseen = article("Bridge damage in the city", first, [])
    mentioned = article("Concrete cracks at night", "https://docs.example/bridges", [])

    kept = checked([wrong_link, swapped, crawled, unseen, mentioned], seen, [], (), frozenset())

    assert [(it.url, it.authors, it.year) for it in kept] == [
        ("https://arxiv.org/abs/2501.00001v1", ["A. Muster"], ""),
        ("https://arxiv.org/abs/2501.00002", ["G. Probe"], "2025"),
        ("https://journal.example/masonry", [], ""),
    ]


def test_relevant_articles_link_the_paper_rather_than_its_code():
    code, paper = "https://github.com/example/cracks", "https://arxiv.org/html/2501.00003v1"
    seen = {url: {"title": "Cracks seen from drones", "content": ""} for url in (code, paper)}

    cracks = article("Cracks seen from drones", "https://invented.example/cracks", [])

    [kept] = checked([cracks], seen, [], (), frozenset())

    assert kept.url == "https://arxiv.org/abs/2501.00003v1"


def test_relevant_articles_match_a_result_whose_title_is_cut_short():
    cut, short = "https://cvpr.example/crack-paper.pdf", "https://docs.example/drones"
    seen = {
        cut: {"title": "[PDF] Cracks seen from drones over large concrete ...", "content": ""},
        short: {"title": "Drones", "content": ""},
    }

    cracks = article("CrackNet: Cracks seen from drones over large concrete bridges", short, [])

    kept = checked([cracks], seen, [], (), frozenset())

    assert [it.url for it in kept] == [cut]


def test_relevant_articles_keep_at_most_eight():
    urls = [f"https://doi.org/10.1/{number}" for number in range(9)]
    articles = [article(f"Paper number {number}", url, []) for number, url in enumerate(urls)]
    seen = {url: {"title": f"Paper number {number}", "content": ""} for number, url in enumerate(urls)}

    assert len(checked(articles, seen, [], (), frozenset())) == 8
