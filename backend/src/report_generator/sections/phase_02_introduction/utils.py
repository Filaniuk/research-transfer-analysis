import logging
import re
from datetime import UTC, datetime

from report_generator.evidence.service import plain
from report_generator.llm.utils import shown
from report_generator.sections.phase_02_introduction.schemas import Item, Term

log = logging.getLogger(__name__)

YEAR = re.compile(r"\d{4}")


def evidenced(items: list[Item], text: str, since: str | None, listed: str = "") -> list[Item]:
    """Each item once, kept only if its page or name appears in the material and, given since, it is from then on;
    an undated item only if the fact sheet lists it as a project output."""
    kept: dict[str, Item] = {}
    for item in items:
        item.url = item.url if shown(item.url, text) else None
        recent = YEAR.fullmatch(item.year) and item.year >= since if since else True
        if not recent and (item.year or plain(item.name) not in listed):
            log.info("introduction: dropped result %r from %r, undated or before the project", item.name, item.year)
        elif item.url or " ".join(item.name.split()).casefold() in text:
            kept.setdefault(item.name.casefold(), item)
        else:
            log.info("introduction: dropped result %r, not in the documents or search results", item.name)
    return list(kept.values())


def explained(glossary: list[Term], texts: str) -> list[Term]:
    """Terms used in the texts, each as the whole word written there, so the footnote mark follows 'Punktwolken',
    not 'Punktwolke'."""
    used = []
    for entry in glossary:
        if entry.term and (word := re.search(rf"{re.escape(entry.term)}\w*", texts, re.IGNORECASE)):
            entry.term = word.group()
            used.append(entry)
        else:
            log.info("introduction: dropped glossary term %r, not in the texts", entry.term)
    return used[:5]


def ended(period: str | None) -> bool:
    today = datetime.now(UTC)
    return bool(period) and (int(period[-4:]), int(period[-7:-5])) < (today.year, today.month)
