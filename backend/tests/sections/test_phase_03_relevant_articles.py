import pytest

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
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
    monkeypatch.setattr(llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])
    monkeypatch.setattr(service.web, "gather", lambda queries: {})
    monkeypatch.setattr(service.web, "extract", lambda url: "")


def article(title, url, relevance="high"):
    return Article(relevance=relevance, title=title, year="2024", why="Hilft dem Projekt.", url=url)


def picked(*articles):
    return RelevantArticles(picks=Picks(**{f"article_{number}": it for number, it in enumerate(articles, 1)}))


def test_relevant_articles_keep_found_articles_by_others_most_relevant_first(monkeypatch):
    def research(task, schema, max_searches):
        assert "Prof. Dr. Ludwig Hoegner; Lorenz Krefft" in task
        assert "Risse erkennen (Drohnen, LiDAR); Zwilling bauen" in task
        assert max_searches == 20
        articles = [
            article("Digital twins for bridges: a review", REVIEW, relevance="medium"),
            article("dacl10k: Benchmark for Bridge Damage", DACL, "very_high"),
            article("Invented paper", "https://invented.example/paper"),
            article("dacl10k: Benchmark for Bridge Damage", DACL + "/", "unknown"),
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


def test_relevant_articles_name_no_authors():
    assert "authors" not in Article.model_json_schema()["properties"]
    assert "authors" not in service.prompts.ARTICLES_TASK


def test_relevant_articles_drop_the_projects_own_results_and_work_on_its_own_sites(monkeypatch):
    dataset, lab, other = "https://arxiv.org/abs/2501.00004", "https://lab.example/projects/review", REVIEW

    def research(task, schema, max_searches):
        articles = [
            article("BridgeSet: A Benchmark of Bridge Cracks", dataset),
            article("A review of crack detection", lab),
            article("Digital twins for bridges: a review", other),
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


def test_an_article_a_result_shows_beside_a_team_members_name_is_the_teams_own():
    urls = [f"https://doi.org/10.1/{number}" for number in range(3)]
    titles = ["Cracks seen from drones", "Digital twins for bridges", "Masonry under load"]
    seen = {url: {"title": title, "content": "Ada Fremd"} for url, title in zip(urls, titles)}
    seen["https://orcid.example/1"] = {"title": "Ludwig Hoegner", "content": f"Works: {titles[0]}, 2024"}
    seen["https://doi.org/10.1/9"] = {"title": "A survey", "content": f"Högner, L.: {titles[1]}"}

    kept = checked(list(map(article, titles, urls)), seen, (), frozenset(), ["Prof. Dr. Ludwig Högner", "Bo Probe"])

    assert [it.title for it in kept] == [titles[1], titles[2]]


def test_an_article_is_the_projects_own_only_when_its_title_holds_the_whole_name_of_a_result():
    titles = [
        "RISC-V for HPC: Where we are and where we need to go",
        "RISC-V and Machine Learning – a Survey",
        "AVAilable tools for bridges",
        "Testing AVA in the city",
    ]
    articles = [article(title, f"https://doi.org/10.1/{number}") for number, title in enumerate(titles)]
    seen = {it.url: {"title": it.title, "content": ""} for it in articles}

    kept = checked(articles, seen, ("RISC-V and machine learning: a survey", "AVA"), frozenset())

    assert [it.title for it in kept] == [titles[0], titles[2]]


def test_relevant_articles_search_for_an_article_without_a_result_of_its_own(monkeypatch):
    paper = "https://proceedings.example/simulator"
    searched = []

    def research(task, schema, max_searches):
        return picked(article("An open driving simulator", "https://arxiv.org/abs/1711.00001")), {}

    def gather(queries):
        searched.extend(queries)
        return {paper: {"url": paper, "title": "An open driving simulator", "content": "Ada Muster, 2017"}}

    monkeypatch.setattr(service.web, "research", research)
    monkeypatch.setattr(service.web, "gather", gather)

    relevant_articles = service.build(Context(id="c1", title="AInspect2Twin", files=[], documents=[]), REPORT)

    assert searched == ["An open driving simulator"]
    assert [it.url for it in relevant_articles.articles] == [paper]


def test_an_answer_without_articles_is_asked_for_once_more(monkeypatch):
    seen = {REVIEW: {"title": "Digital twins for bridges: a review", "content": ""}}
    answers = iter([RelevantArticles(), picked(article("Digital twins for bridges: a review", REVIEW))])
    monkeypatch.setattr(service.web, "research", lambda task, schema, max_searches: (next(answers), seen))

    relevant_articles = service.build(Context(id="c1", title="AInspect2Twin", files=[], documents=[]), REPORT)

    assert [it.url for it in relevant_articles.articles] == [REVIEW]


def test_relevant_articles_take_link_and_year_from_their_own_result():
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
    wrong_link = article("Bridge damage in the wild", "https://arxiv.org/abs/2501.00002")
    swapped = article("Cracks seen from drones", "https://arxiv.org/abs/2501.00001")
    swapped.year = "2025"
    crawled = article("Masonry under load", "https://journal.example/masonry")
    crawled.year = "2020"
    unseen = article("Bridge damage in the city", first)
    mentioned = article("Concrete cracks at night", "https://docs.example/bridges")

    kept = checked([wrong_link, swapped, crawled, unseen, mentioned], seen, (), frozenset())

    assert [(it.url, it.year) for it in kept] == [
        ("https://arxiv.org/abs/2501.00001v1", ""),
        ("https://arxiv.org/abs/2501.00002", "2025"),
        ("https://journal.example/masonry", ""),
    ]


def test_a_year_with_stray_punctuation_still_counts_if_its_result_states_it():
    seen = {DACL: {"title": "Cracks seen from drones", "content": "WACV 2024"}}
    stray = article("Cracks seen from drones", DACL).model_copy(update={"year": ": 2024"})
    wrong = stray.model_copy(update={"year": ": 2023"})

    assert [it.year for it in checked([stray], seen, (), frozenset())] == ["2024"]
    assert [it.year for it in checked([wrong], seen, (), frozenset())] == [""]


def test_a_year_in_the_articles_own_address_counts_and_a_cookie_error_is_no_part_of_its_link():
    paper = "https://conference.example/virtual/2024/98877"
    seen = {f"{paper}?code=1-a&error=cookies_not_supported": {"title": "Cracks seen from drones", "content": ""}}
    dated = article("Cracks seen from drones", paper)

    assert [(it.year, it.url) for it in checked([dated], seen, (), frozenset())] == [("2024", paper)]
    dated.year = "2023"
    assert [it.year for it in checked([dated], seen, (), frozenset())] == [""]


def test_relevant_articles_link_the_paper_rather_than_its_code():
    code, paper = "https://github.com/example/cracks", "https://arxiv.org/html/2501.00003v1"
    seen = {url: {"title": "Cracks seen from drones", "content": ""} for url in (code, paper)}

    cracks = article("Cracks seen from drones", "https://invented.example/cracks")

    [kept] = checked([cracks], seen, (), frozenset())

    assert kept.url == "https://arxiv.org/abs/2501.00003v1"


def test_relevant_articles_match_a_result_whose_title_is_cut_short():
    cut, short = "https://cvpr.example/crack-paper.pdf", "https://docs.example/drones"
    seen = {
        cut: {"title": "[PDF] Cracks seen from drones over large concrete ...", "content": ""},
        short: {"title": "Drones", "content": ""},
    }

    cracks = article("CrackNet: Cracks seen from drones over large concrete bridges", short)

    kept = checked([cracks], seen, (), frozenset())

    assert [it.url for it in kept] == [cut]


def test_relevant_articles_keep_at_most_ten():
    urls = [f"https://doi.org/10.1/{number}" for number in range(11)]
    articles = [article(f"Paper number {number}", url) for number, url in enumerate(urls)]
    seen = {url: {"title": f"Paper number {number}", "content": ""} for number, url in enumerate(urls)}

    assert len(checked(articles, seen, (), frozenset())) == 10
