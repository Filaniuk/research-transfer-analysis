import logging
import re
import unicodedata

from report_generator.evidence.service import plain
from report_generator.llm.utils import SCHEME, host
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview.utils import mentions
from report_generator.sections.phase_02_introduction.utils import HOSTS, address, names
from report_generator.sections.phase_03_relevant_articles.schemas import Article

log = logging.getLogger(__name__)

RELEVANCE = ("very_high", "high", "medium")
MAX_ARTICLES = 8
MIN_TITLE = 30
TAG = re.compile(r"^\s*\[\w+\]")
VERSION = re.compile(r"(arxiv\.org/abs/[^/]+?)v\d+$")
ARXIV_YEAR = re.compile(r"^arxiv\.org/abs/(\d{2})\d{2}\.")
ARXIV_ABS = re.compile(r"^https?://arxiv\.org/abs/(.+)$")
LOOSE_ACCENT = re.compile(r" ?[̀-ͯ]\s*")


def own(report: Report) -> tuple[list[str], tuple[str, ...], frozenset[str]]:
    """The project's people, its own results and the hosts of its own sites."""
    overview = report.overview
    members = [*overview.leads, *overview.researchers]
    people = [person.name for person in members] + [fact.value for fact in report.profile.facts if fact.topic == "team"]
    ours = tuple(item.name for output in report.introduction.outputs for item in output.items)
    sites = frozenset(host(url) for url in [overview.website, *(person.page for person in members)] if url)
    return people, ours, sites


def topics(report: Report) -> list[str]:
    """'Risse erkennen (Drohnen, LiDAR)': each step with its technologies."""
    return [
        f"{step.title} ({', '.join(step.technologies)})" if step.technologies else step.title
        for step in report.introduction.steps
    ]


def checked(
    articles: list[Article], seen: dict[str, dict], people: list[str], ours: tuple[str, ...], sites: frozenset[str]
) -> list[Article]:
    """The articles by others, each checked against its own results, most relevant first."""
    own_names = {surname(person) for person in people} - {""}
    kept: dict[str, Article] = {}
    for article in articles:
        authors = {word.casefold() for author in article.authors for word in re.findall(r"[^\W\d_]{3,}", author)}
        urls = results(article, seen)
        if own_names & authors:
            log.info("relevant_articles: dropped %r, by the project's own people", article.title)
        elif any(names(name, article.title) for name in ours):
            log.info("relevant_articles: dropped %r, one of the project's own results", article.title)
        elif any(host(url) in sites for url in urls):
            log.info("relevant_articles: dropped %r, found on the project's own site", article.title)
        elif not urls:
            log.info("relevant_articles: dropped %r, no search result of its own", article.title)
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
            pages = f"{text} {folded(' '.join(seen[url].get('page', '') for url in urls))}"
            named = [author for author in article.authors[:3] if mentions(pages, author)]
            if dropped := [author for author in article.authors[:3] if author not in named]:
                log.info("relevant_articles: dropped authors %s of %r, not in its result", dropped, article.title)
            article.authors = named
            kept.setdefault(plain(article.title), article)
    return sorted(kept.values(), key=lambda article: RELEVANCE.index(article.relevance))[:MAX_ARTICLES]


def unnamed(articles: list[Article], seen: dict[str, dict]) -> dict[str, str]:
    """The page to read for each article whose excerpt names none of its authors; for arXiv the PDF, which lists them."""
    pages = {}
    for article in articles:
        found = results(article, seen)
        if found and article.authors and not any(mentions(excerpt(found, seen), it) for it in article.authors[:3]):
            pages[found[0]] = ARXIV_ABS.sub(r"https://arxiv.org/pdf/\1", address(found[0]))
    return pages


def paged(seen: dict[str, dict], pages: dict[str, str], texts: dict[str, str]) -> dict[str, dict]:
    """The results with the text read for them."""
    return seen | {url: {**seen[url], "page": texts.get(page, "")} for url, page in pages.items()}


def excerpt(urls: list[str], seen: dict[str, dict]) -> str:
    return folded(" ".join(f"{seen[url].get('title', '')} {seen[url]['content']}" for url in urls))


def folded(text: str) -> str:
    """'Dosovitskiy¹' as 'dosovitskiy1' and the PDF's 'G¨ ul' as 'gul', so names match."""
    return LOOSE_ACCENT.sub("", unicodedata.normalize("NFKC", text)).casefold()


def results(article: Article, seen: dict[str, dict]) -> list[str]:
    """The results titled with the article; the one at the model's link first, code last."""
    found = [url for url, hit in seen.items() if titled(article.title, hit.get("title", ""))]
    return sorted(found, key=lambda url: (key(url) != key(article.url), HOSTS.get(host(url)) == "software"))


def titled(title: str, page: str) -> bool:
    """'[PDF] Cracks seen from drones over ...' titles 'Cracks seen from drones over large bridges'."""
    title, page = plain(title), plain(TAG.sub("", page))
    return bool(title) and (title in page or (len(page) >= MIN_TITLE and page in title))


def key(url: str) -> str:
    """'https://arxiv.org/html/2501.00001v2/' as 'arxiv.org/abs/2501.00001'."""
    return VERSION.sub(r"\1", SCHEME.sub("", address(url) or "").rstrip("/")).casefold()


def surname(person: str) -> str:
    """'Prof. Dr. Ludwig Hoegner (project leader, HM)' -> 'hoegner'."""
    words = re.split(r"[(,]", person)[0].split()
    return words[-1].casefold() if words else ""
