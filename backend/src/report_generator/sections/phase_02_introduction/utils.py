import logging
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime

from report_generator.llm.utils import SCHEME, host
from report_generator.sections.phase_01_overview.utils import words
from report_generator.sections.phase_02_introduction.schemas import KINDS, Beneficiary, Item, Output, Stakeholders, Step
from report_generator.sections.utils import plain

log = logging.getLogger(__name__)

YEAR = re.compile(r"\d{4}")
HARDWARE = re.compile(r"\b(?:[CGT]PUs?|RTX|GTX)\b", re.IGNORECASE)
CITATION = re.compile(r"\s*\[?https?://[^\s\]]+\]?")
MAX_TECHNOLOGIES, MAX_ITEMS, MAX_NAME_WORDS, MAX_BARE_WORDS = 4, 12, 5, 3
LINKED = ("datasets", "software")
NO_ADDRESS = {"", "none", "null"}
TITLE_WORDS, PROTOTYPE_WORDS, PASSAGE_CHARS = 8, 2, 1500
LIST_SUFFIX = re.compile(r"\s+\|\s+[^|]*$")
HOSTS = {"github.com": "software", "gitlab.com": "software", "arxiv.org": "publications"}
ARXIV = re.compile(r"(?:ar5iv\.labs\.)?arxiv\.org/(?:pdf|html)/([^/?#]+?)(?:\.pdf)?$")
GENERIC = {"llm", "llms", "ki", "ai", "kamera", "kameras", "sensor", "sensoren", "software", "motioncapture"}


def address(url: str | None) -> str | None:
    """Cleans up a link; None if there is none."""
    url = None if url is None or url.strip().casefold() in NO_ADDRESS else url.strip()
    url = url[url.rfind("//http") + 2 :] if url and "//http" in url else url
    url = url.split("&")[0] if url and "?" not in url else url
    return ARXIV.sub(r"arxiv.org/abs/\1", url) if url else url


def proper(name: str) -> str:
    """The capitalized words of a name, or all of them."""
    return " ".join(word for word in name.split() if any(letter.isupper() for letter in word)) or name


def names(name: str, text: str) -> bool:
    """Whether the text names the result."""
    found, folded = words(proper(name)), text.casefold()
    whole = bool(found) and all(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", folded) for word in found)
    return whole or (len(name.split()) > 1 and plain(name) in plain(text))


def fits(item: Item, url: str) -> bool:
    """Whether the site fits the kind of result."""
    return HOSTS.get(host(url), item.kind) == item.kind


def candidate(item: Item, seen: dict[str, dict], tried: set[str]) -> str | None:
    """The first new search result that names the result and fits it."""
    return next(
        (
            url
            for url, hit in seen.items()
            if url not in tried and fits(item, url) and names(item.name, hit.get("title", ""))
        ),
        None,
    )


def linked(items: list[Item], pages: dict[str, str]) -> list[Item]:
    """Keeps only the links that fit their result."""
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


def written(items: list[Item], documents: str) -> list[Item]:
    """The results the documents name, with the links they hold."""
    joined, text = "".join(documents.split()).casefold(), plain(documents)
    kept = []
    for item in items:
        if not (plain(item.name) and plain(item.name) in text):
            log.info("introduction: dropped result %r, the documents do not name it", item.name)
            continue
        if item.url and "".join(SCHEME.sub("", item.url).split()).rstrip("/").casefold() not in joined:
            log.info("introduction: dropped link %s of %r, not in the documents", item.url, item.name)
            item.url = None
        item.documented = True
        kept.append(item)
    return kept


def passage(text: str, name: str, chars: int = PASSAGE_CHARS) -> str:
    """The text around the first place that names the result, for checking what it is."""
    at = text.casefold().find(name.casefold())
    return text[max(0, at - chars // 2) : at + len(name) + chars // 2] if at >= 0 else ""


def evidenced(items: list[Item], text: str, since: str | None, title: str = "") -> list[Item]:
    """Keeps results with a checked page or named in the material."""
    kept = []
    for item in items:
        early = bool(since and YEAR.fullmatch(item.year) and item.year < since and not item.planned)
        if not plain(item.name):
            continue
        if title and item.kind != "publications" and re.fullmatch(rf"{re.escape(title)}(?:\s*[–:-]\s.*)?", item.name):
            log.info("introduction: dropped result %r, it is the project itself", item.name)
        elif item.kind in LINKED and len(item.name.split()) > MAX_NAME_WORDS:
            log.info("introduction: dropped %s %r, no name of its own", item.kind, item.name)
        elif early:
            log.info("introduction: dropped result %r from %r, before the project", item.name, item.year)
        elif item.url or names(item.name, text):
            kept.append(item)
        else:
            log.info("introduction: dropped result %r, not in the documents or search results", item.name)
    return kept


def unique(items: list[Item]) -> list[Item]:
    """Each result once per kind, similar titles and names merged."""
    kept: dict[tuple[str, str], Item] = {}
    for item in items:
        leading = {"publications": TITLE_WORDS, "prototypes": PROTOTYPE_WORDS}.get(item.kind)
        name = " ".join(item.name.split()[:leading]) if leading else item.name
        key = (item.kind, plain(name))
        if key not in kept or (item.url and not kept[key].url):
            item.documented = item.documented or key in kept and kept[key].documented
            kept[key] = item
        else:
            kept[key].documented = kept[key].documented or item.documented
    merged: list[Item] = []
    for item in kept.values():
        if same := next((it for it in merged if alike(it, item)), None):
            same.url, same.documented = same.url or item.url, same.documented or item.documented
        else:
            merged.append(item)
    return merged


def alike(one: Item, other: Item) -> bool:
    """Whether one prototype's name holds the other's."""
    first, second = plain(one.name), plain(other.name)
    return one.kind == other.kind == "prototypes" and bool(first and second) and (first in second or second in first)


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
    """The short name of a result, e.g. 'HABIT' for 'HABIT benchmark code'."""
    parts = name.split()
    while parts[0][:1].isupper() and 1 < len(parts) <= MAX_BARE_WORDS and parts[-1].islower():
        parts.pop()
    return " ".join(parts)


def grouped(items: list[Item]) -> list[Output]:
    """Groups the results by kind, newest publications first."""
    outputs = []
    for kind in KINDS:
        mine = [item for item in items if item.kind == kind]
        if kind == "publications":
            mine.sort(key=lambda item: item.year, reverse=True)
        for item in mine:
            said, own = words(item.about), words(item.name)
            item.about = "" if own <= said and len(said - own) < 2 else item.about
            item.name = LIST_SUFFIX.sub("", item.name) if kind == "publications" else bare(item.name)
        if mine:
            outputs.append(Output(kind=kind, items=mine[:MAX_ITEMS]))
    return outputs


def named_once(steps: list[Step], text: str, results: list[str]) -> None:
    """Each sourced technology once, in its first step."""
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
