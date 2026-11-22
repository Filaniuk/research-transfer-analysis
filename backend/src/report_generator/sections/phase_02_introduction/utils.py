import logging
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime

from report_generator.evidence.service import plain
from report_generator.llm.utils import host
from report_generator.sections.phase_01_overview.utils import mentions, words
from report_generator.sections.phase_02_introduction.schemas import KINDS, Beneficiary, Item, Output, Stakeholders, Step

log = logging.getLogger(__name__)

YEAR = re.compile(r"\d{4}")
HARDWARE = re.compile(r"\b(?:[CGT]PUs?|RTX|GTX)\b", re.IGNORECASE)
CITATION = re.compile(r"\s*\[?https?://[^\s\]]+\]?")
MAX_TECHNOLOGIES, MAX_ITEMS = 4, 12
HOSTS = {"github.com": "software", "gitlab.com": "software", "arxiv.org": "publications"}
ARXIV = re.compile(r"(?:ar5iv\.labs\.)?arxiv\.org/(?:pdf|html)/([^/?#]+?)(?:\.pdf)?$")
GENERIC = {"llm", "llms", "ki", "ai", "kamera", "kameras", "sensor", "sensoren", "software", "motioncapture"}


def address(url: str | None) -> str | None:
    """'https://a.de//https://arxiv.org/pdf/1&language=en' as 'https://arxiv.org/abs/1'."""
    url = url[url.rfind("//http") + 2 :] if url and "//http" in url else url
    url = url.split("&")[0] if url and "?" not in url else url
    return ARXIV.sub(r"arxiv.org/abs/\1", url) if url else url


def proper(name: str) -> str:
    """'HABIT benchmark code' as 'HABIT': the words with a capital letter, or all."""
    return " ".join(word for word in name.split() if any(letter.isupper() for letter in word)) or name


def names(name: str, text: str) -> bool:
    """Every proper word of the name as a whole word, or a name of several words word for word."""
    found, folded = words(proper(name)), text.casefold()
    whole = bool(found) and all(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", folded) for word in found)
    return whole or (len(name.split()) > 1 and plain(name) in plain(text))


def fits(item: Item, url: str) -> bool:
    """A repository only for software, arXiv only for publications."""
    return HOSTS.get(host(url), item.kind) == item.kind


def candidate(item: Item, seen: dict[str, dict], tried: set[str]) -> str | None:
    """The first untried search result whose title names the result and whose site fits it."""
    return next(
        (
            url
            for url, hit in seen.items()
            if url not in tried and fits(item, url) and names(item.name, hit.get("title", ""))
        ),
        None,
    )


def linked(items: list[Item], pages: dict[str, str]) -> list[Item]:
    """Drops links that misfit, are unread, do not name their result or serve several it names; the rest linked."""
    shown: dict[str, set[str]] = defaultdict(set)
    for item in items:
        if item.url and fits(item, item.url) and names(item.name, pages.get(item.url, "")):
            shown[item.url].add(plain(item.name))
    for item in items:
        if not item.url:
            continue
        page = pages.get(item.url)
        if not fits(item, item.url):
            why = "does not fit its kind"
        elif page is None:
            why = "could not be read"
        elif not names(item.name, page):
            why = "does not name it"
        else:
            why = "is shared with other results" if len(shown[item.url]) > 1 else ""
        if why:
            log.info("introduction: dropped link %s of %r, the page %s", item.url, item.name, why)
            item.url = None
    return [item for item in items if item.url]


def ours(items: list[Item], pages: dict[str, str], team: list[str], sources: list[str], project: str) -> list[Item]:
    """Publications only with a page naming the team, or listed with the project; other results as they are."""
    listing = [text for text in map(plain, sources) if plain(project) in text]
    kept = []
    for item in items:
        if item.kind != "publications":
            kept.append(item)
        elif not item.url:
            log.info("introduction: dropped publication %r, no page of its own", item.name)
        elif any(mentions(pages[item.url].casefold(), name) for name in team) or any(
            plain(item.name) in text for text in listing
        ):
            kept.append(item)
        else:
            log.info(
                "introduction: dropped publication %r, neither the team nor a list of the project names it", item.name
            )
    return kept


def evidenced(items: list[Item], text: str, since: str | None, listed: str = "") -> list[Item]:
    """Results with a checked page or named in the material, from since on; undated ones only if listed."""
    kept = []
    for item in items:
        recent = item.planned or not since or (YEAR.fullmatch(item.year) and item.year >= since)
        if not plain(item.name):
            continue
        if not recent and (item.year or not names(item.name, listed)):
            log.info("introduction: dropped result %r from %r, undated or before the project", item.name, item.year)
        elif item.url or names(item.name, text):
            kept.append(item)
        else:
            log.info("introduction: dropped result %r, not in the documents or search results", item.name)
    return kept


def unique(items: list[Item]) -> list[Item]:
    """Each result once per kind, linked if any of its entries is."""
    kept: dict[tuple[str, str], Item] = {}
    for item in items:
        key = (item.kind, plain(item.name))
        if key not in kept or (item.url and not kept[key].url):
            kept[key] = item
    return list(kept.values())


def first(items: list[Item], limit: int) -> list[Item]:
    """The first limit linked results of each kind, and every unlinked one."""
    counts: Counter[str] = Counter()
    kept = []
    for item in items:
        counts[item.kind] += bool(item.url)
        if not item.url or counts[item.kind] <= limit:
            kept.append(item)
    return kept


def bare(name: str) -> str:
    """'HABIT benchmark code' as 'HABIT'."""
    parts = name.split()
    while len(parts) > 1 and parts[-1].islower():
        parts.pop()
    return " ".join(parts)


def grouped(items: list[Item]) -> list[Output]:
    """Results by kind and plan, newest publications first, bare names; a description only echoing the name goes."""
    outputs = []
    for kind in KINDS:
        for planned in (False, True):
            mine = [item for item in items if item.kind == kind and item.planned == planned]
            if kind == "publications":
                mine.sort(key=lambda item: item.year, reverse=True)
            for item in mine:
                said, own = words(item.about), words(item.name)
                item.about = "" if own <= said and len(said - own) < 2 else item.about
                item.name = item.name if kind == "publications" else bare(item.name)
            if mine:
                outputs.append(Output(kind=kind, planned=planned, items=mine[:MAX_ITEMS]))
    return outputs


def named_once(steps: list[Step], text: str, results: list[str]) -> None:
    """Sourced technologies, each in its first step only; never hardware, generic terms or the project's results."""
    used: set[str] = set()
    for step in steps:
        kept = []
        for name in step.technologies:
            key = plain(name)
            if not key or key in used or len(kept) == MAX_TECHNOLOGIES:
                continue
            ours = any(names(result, name) for result in results)
            if key in text and not ours and key not in GENERIC and not HARDWARE.search(name):
                used.add(key)
                kept.append(name)
            else:
                log.info("introduction: dropped technology %r, not in the sources, hardware or a result", name)
        step.technologies = kept


def ranked(groups: Stakeholders) -> list[Beneficiary]:
    """The three groups in the order of the page, each knowing its kind."""
    for kind in ("government", "organizations", "people"):
        getattr(groups, kind).kind = kind
    return [groups.government, groups.organizations, groups.people]


def uncited(text: str) -> str:
    return CITATION.sub("", text).strip()


def ended(period: str | None) -> bool:
    today = datetime.now(UTC)
    return bool(period) and (int(period[-4:]), int(period[-7:-5])) < (today.year, today.month)
