import pytest

from report_generator.context.schemas import Context
from report_generator.report.schemas import Report
from report_generator.retrieval.schemas import Document, Page
from report_generator.sections import utils
from report_generator.sections.phase_00_profile.schemas import Fact, Profile
from report_generator.sections.phase_01_overview.schemas import Overview, Person
from report_generator.sections.phase_03_relevant_articles import service
from report_generator.sections.phase_03_relevant_articles.schemas import Article, RelevantArticles

DACL = "https://openaccess.thecvf.com/dacl10k"
REVIEW = "https://doi.org/10.1016/review"
OWN = "https://isprs-annals.copernicus.org/krefft"
TEAM = Fact(topic="team", value="Lorenz Krefft (doctoral researcher, HM)", source="paper.pdf, p. 1", quote="Krefft")
REPORT = Report(
    profile=Profile(facts=[TEAM]),
    overview=Overview(
        title="AInspect2Twin", subtitle="KI-Bauwerkszwillinge", leads=[Person(name="Prof. Dr. Ludwig Hoegner")]
    ),
)


@pytest.fixture(autouse=True)
def condense(monkeypatch):
    monkeypatch.setattr(utils.llm, "condense", lambda texts: [" ".join(text.split()[:words]) for text, words in texts])


def article(title, url, authors, relevance="high"):
    return Article(relevance=relevance, title=title, year="2024", why="Hilft dem Projekt.", authors=authors, url=url)


def test_relevant_articles_keep_found_articles_by_others_most_relevant_first(monkeypatch):
    def research(task, schema, max_searches):
        assert "Prof. Dr. Ludwig Hoegner; Lorenz Krefft" in task
        assert max_searches == 12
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
            DACL: {"title": "dacl10k: Benchmark for Bridge Damage", "content": "WACV 2024"},
            REVIEW: {"title": "Digital twins for bridges: a review", "content": "Automation in Construction"},
            OWN: {"title": "Crack detection in masonry", "content": "ISPRS Annals"},
        }
        return RelevantArticles(articles=articles), seen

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
