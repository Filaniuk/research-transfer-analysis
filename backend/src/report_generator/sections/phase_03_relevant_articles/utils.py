import logging
import re
from collections.abc import Sequence

from report_generator.llm.utils import SCHEME, host
from report_generator.report.schemas import Report
from report_generator.sections.phase_03_relevant_articles.schemas import Article, RelevantArticles
from report_generator.sections.utils import HOSTS, address, name_pattern, plain, surroundings

log = logging.getLogger(__name__)

RELEVANCE = ("very_high", "high", "medium")
MAX_ARTICLES = 10
MIN_TITLE = 30
TAG = re.compile(r"^\s*\[\w+\]")
VERSION = re.compile(r"(arxiv\.org/abs/[^/]+?)v\d+$")
ARXIV_YEAR = re.compile(r"^arxiv\.org/abs/(\d{2})\d{2}\.")


def own(report: Report) -> tuple[list[str], tuple[str, ...], frozenset[str]]:
    """The project's people, its own results and the hosts of its own sites."""
    overview = report.overview
    members = [*overview.leads, *overview.researchers]
    people = [person.name for person in members] + [fact.value for fact in report.profile.facts if fact.topic == "team"]
    ours = tuple(item.name for output in report.introduction.outputs for item in output.items)
    sites = frozenset(host(url) for url in [overview.website, *(person.page for person in members)] if url)
    return people, ours, sites


def topics(report: Report) -> list[str]:
    """Each step with its technologies, one per line."""
    return [
        f"{step.title} ({', '.join(step.technologies)})" if step.technologies else step.title
        for step in report.introduction.steps
    ]


def picked(answer: RelevantArticles) -> list[Article]:
    """The articles in the answer's places."""
    return [it for it in dict(answer.picks or {}).values() if it]


def checked(
    articles: list[Article],
    seen: dict[str, dict],
    ours: tuple[str, ...],
    sites: frozenset[str],
    team: Sequence[str] = (),
) -> list[Article]:
    """The articles by others, each checked against its own results, most relevant first."""
    kept: dict[str, Article] = {}
    for article in articles:
        urls = results(article, seen)
        if any(holds(article.title, name) for name in ours):
            log.info("relevant_articles: dropped %r, one of the project's own results", article.title)
        elif any(host(url) in sites for url in urls):
            log.info("relevant_articles: dropped %r, found on the project's own site", article.title)
        elif not urls:
            log.info("relevant_articles: dropped %r, no search result of its own", article.title)
        elif member := author(article.title, seen, team):
            log.info("relevant_articles: dropped %r, by %s of the project's team", article.title, member)
        else:
            text = excerpt(urls, seen)
            article.relevance = article.relevance if article.relevance in RELEVANCE else "medium"
            article.url = address(urls[0])
            years = {f"20{found[1]}" for url in urls if (found := ARXIV_YEAR.search(key(url)))}
            if article.year and not (
                re.fullmatch(r"\d{4}", article.year) and (article.year in text or article.year in years)
            ):
                log.info("relevant_articles: dropped year %r of %r, not in its result", article.year, article.title)
                article.year = ""
            kept.setdefault(plain(article.title), article)
    return sorted(kept.values(), key=lambda article: RELEVANCE.index(article.relevance))[:MAX_ARTICLES]


def author(title: str, seen: dict[str, dict], team: Sequence[str]) -> str | None:
    """The team member a result names right beside the title."""
    around = [surroundings(f"{hit.get('title', '')} {hit['content']}", title).casefold() for hit in seen.values()]
    return next((name for name in team if any(name_pattern(name).search(text) for text in around)), None)


def holds(title: str, name: str) -> bool:
    """Whether the title holds the result's whole name."""
    long = len(plain(name)) >= MIN_TITLE and plain(name) in plain(title)
    return long or bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", title, re.IGNORECASE))


def excerpt(urls: list[str], seen: dict[str, dict]) -> str:
    return " ".join(f"{seen[url].get('title', '')} {seen[url]['content']}" for url in urls).casefold()


def results(article: Article, seen: dict[str, dict]) -> list[str]:
    """The search results for the article, the linked one first."""
    found = [url for url, hit in seen.items() if titled(article.title, hit.get("title", ""))]
    return sorted(found, key=lambda url: (key(url) != key(article.url), HOSTS.get(host(url)) == "software"))


def titled(title: str, page: str) -> bool:
    """Whether the result's title matches the article's."""
    title, page = plain(title), plain(TAG.sub("", page))
    return bool(title) and (title in page or (len(page) >= MIN_TITLE and page in title))


def key(url: str) -> str:
    """A link in a form that compares equal across versions."""
    return VERSION.sub(r"\1", SCHEME.sub("", address(url) or "").rstrip("/")).casefold()
