import logging
import re

from report_generator.evidence.service import plain
from report_generator.llm.utils import shown
from report_generator.sections.phase_03_relevant_articles.schemas import Article

log = logging.getLogger(__name__)

RELEVANCE = ("very_high", "high", "medium")


def checked(articles: list[Article], found: str, people: list[str]) -> list[Article]:
    """Articles the search really found (their page and title are in the results), none by the project's own people;
    each once, most relevant first, at most 6."""
    text, own = found.casefold(), {surname(person) for person in people} - {""}
    kept: dict[str, Article] = {}
    for article in articles:
        authors = {word.casefold() for author in article.authors for word in re.findall(r"[^\W\d_]{3,}", author)}
        if own & authors:
            log.info("relevant_articles: dropped %r, by the project's own people", article.title)
        elif not shown(article.url, text) or plain(article.title) not in plain(found):
            log.info("relevant_articles: dropped %r, not in the search results", article.title)
        else:
            article.relevance = article.relevance if article.relevance in RELEVANCE else "medium"
            article.year = article.year if re.fullmatch(r"\d{4}", article.year) else ""
            article.authors = article.authors[:3]
            kept.setdefault(plain(article.title), article)
    return sorted(kept.values(), key=lambda article: RELEVANCE.index(article.relevance))[:6]


def surname(person: str) -> str:
    """'Prof. Dr. Ludwig Hoegner (project leader, HM)' -> 'hoegner'."""
    words = re.split(r"[(,]", person)[0].split()
    return words[-1].casefold() if words else ""
