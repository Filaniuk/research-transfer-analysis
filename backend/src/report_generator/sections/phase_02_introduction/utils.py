import html
import logging
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from urllib.parse import urljoin

from report_generator.llm import web
from report_generator.llm.utils import SCHEME, TAG, host
from report_generator.sections.phase_00_profile.schemas import Fact
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction.schemas import (
    KINDS,
    Beneficiary,
    Item,
    Output,
    Stakeholders,
    Step,
    Verdict,
)
from report_generator.sections.utils import (
    ANCHOR,
    HOSTS,
    JARGON,
    NOTHING,
    address,
    ascii_folded,
    in_parallel,
    name_pattern,
    plain,
    proper,
    whole,
    words,
)

log = logging.getLogger(__name__)

YEAR = re.compile(r"\d{4}")
CODE = re.compile(r"\b(?=\w*[A-Z])(?=(?:\w*\d){4})\w{7,}\b")
HARDWARE = re.compile(r"\b(?:[CGT]PUs?|RTX|GTX)\b", re.IGNORECASE)
CITATION = re.compile(r"\s*\[?https?://[^\s\]]+\]?")
MAX_TECHNOLOGIES, MAX_ITEMS, MAX_NAME_WORDS, MAX_BARE_WORDS = 4, 12, 5, 3
LINKED = ("datasets", "software")
BUILT = {*LINKED, "prototypes"}
ADJECTIVE = re.compile(r"-[a-zäöü]\w*$")
FUNDED = ("funding", "coordinator", "partners", "team")
TITLE_WORDS, PROTOTYPE_WORDS, PASSAGE_CHARS, EXCERPT_CHARS = 8, 2, 1500, 1500
MAX_SOUGHT, RESULTS_PER_SEARCH = 6, 8
DEFAULT_BRANCH = re.compile(r"main|master|develop", re.IGNORECASE)
OWNERS = re.compile(r"https?://[\w-]+\.github\.io/?", re.IGNORECASE)
NOTE = re.compile(r"\s*\([^()]*\)$")
LIST_SUFFIX = re.compile(r"\s+\|\s+[^|]*$")
GENERIC = {"llm", "llms", "ki", "ai", "kamera", "kameras", "sensor", "sensoren", "software", "motioncapture"}


def shows(item: Item, text: str) -> bool:
    """Whether the text names the result, a publication by its whole title."""
    return plain(item.name) in plain(text) if item.kind == "publications" else names(item.name, text)


def names(name: str, text: str) -> bool:
    """Whether the text names the result."""
    found = words(proper(name))
    every = bool(found) and all(whole(word, text) for word in found)
    return every or (len(name.split()) > 1 and plain(name) in plain(text))


def fits(item: Item, url: str) -> bool:
    """Whether the site fits the kind of result and is not its owner's home page."""
    owners = OWNERS.fullmatch(url) and plain(item.name) not in plain(url)
    return HOSTS.get(host(url), item.kind) == item.kind and not owners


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


def linked(items: list[Item], pages: dict[str, str]) -> None:
    """Keeps only the links that fit their result."""
    shown: dict[str, set[str]] = defaultdict(set)
    for item in items:
        if item.url and fits(item, item.url) and shows(item, pages.get(item.url, "")):
            shown[item.url].add(plain(item.name))
    for item in items:
        if not item.url:
            continue
        page = pages.get(item.url)
        if not fits(item, item.url):
            why = "does not fit its kind"
        elif page is None:
            why = "could not be read"
        elif not shows(item, page):
            why = "does not name it"
        else:
            why = "is shared with other results" if len(shown[item.url]) > 1 else ""
        if why:
            log.info("introduction: dropped link %s of %r, the page %s", item.url, item.name, why)
            item.url = None


def tied(items: list[Item], documents: str, overview: Overview, others: Sequence[Item] = ()) -> list[Item]:
    """The searched results without the team's other papers and those whose own page names nobody of this project."""
    pages = web.extract_pages(list(dict.fromkeys(url for it in items if (url := address(it.url)))))
    text, foreign, kept = plain(documents), {plain(it.name) for it in others}, []
    for item in items:
        page, name = pages.get(address(item.url) or "", ""), plain(item.name)
        if name in text or name not in foreign and (not names(item.name, page) or involved(page, overview)):
            kept.append(item)
        else:
            log.info("introduction: dropped result %r, nothing ties %s to the project", item.name, item.url)
    return kept


def own_links(urls: list[str]) -> dict[str, str]:
    """The links the project's web pages set, by their text."""
    pages = in_parallel(web.opened, urls, web.PARALLEL_READS)
    return {text: link for url, page in zip(urls, pages) if page for text, link in anchors(url, page).items()}


def branch(repository: str, name: str) -> str:
    """The branch of that name in the repository the documents give for it, or the repository itself."""
    page = f"{repository.rstrip('/')}/tree/{name}"
    return page if web.opened(page) else repository


def sought(items: list[Item]) -> dict[str, dict]:
    """The hits of one search for each result without a working link."""
    queries = [it.name if it.kind == "publications" else f"{it.name} {it.kind}" for it in items[:MAX_SOUGHT]]
    return web.gather(queries, RESULTS_PER_SEARCH) if queries else {}


def written(items: list[Item], documents: str) -> list[Item]:
    """The results the documents name, with the links they hold."""
    joined, text = "".join(documents.split()).casefold(), plain(documents)
    kept = []
    for item in items:
        if plain(item.name) not in text:
            item.name = NOTE.sub("", item.name)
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
    text, pattern = " ".join(text.split()), rf"(?<!\w){re.escape(' '.join(name.split()))}(?!\w)"
    # as written first: 'LIE' is not 'lie'
    found = re.search(pattern, text) or re.search(pattern, text, re.IGNORECASE)
    return text[max(0, found.start() - chars // 2) : found.end() + chars // 2] if found else ""


def excerpt(item: Item, pages: dict[str, str], material: str) -> str:
    """The passages that name the result, on its page and in the project's material."""
    said = passage(material, item.name)[:EXCERPT_CHARS]
    if not item.url:
        return said
    page = " ".join(pages[item.url].split())
    shown = (passage(page, item.name) or page)[:EXCERPT_CHARS]
    return f"{shown}\nIn the project's documents: {said}" if item.documented and said else shown


def rejected(items: list[Item], verdicts: dict[int, Verdict]) -> list[Item]:
    """Corrects links and descriptions by the verdicts; returns the results to drop."""
    dropped = []
    for number, item in enumerate(items, 1):
        verdict = verdicts.get(number)
        if verdict and foreign(item, verdict):
            log.info("introduction: dropped result %r, %s", item.name, verdict.reason)
            dropped.append(item)
            continue
        if item.url and not (verdict and verdict.own_page):
            log.info("introduction: dropped link %s of %r, %s", item.url, item.name, verdict.reason if verdict else "")
            item.url = None
        if verdict is None:
            continue
        if item.kind != "publications":
            item.about = verdict.about.strip() or item.about
        twin = items[verdict.same_as - 1] if 0 < verdict.same_as < number else None
        kinds = {twin.kind, item.kind} if twin else set()
        # two programs stay two results
        if twin and twin not in dropped and kinds <= BUILT and kinds != {"software"}:
            log.info("introduction: dropped result %r, the same as %r", item.name, twin.name)
            twin.url, twin.about = twin.url or item.url, twin.about or item.about
            dropped.append(item)
        elif item.kind in BUILT and JARGON.fullmatch(item.name) and not (item.url or item.about):
            log.info("introduction: dropped result %r, nothing says what it is", item.name)
            dropped.append(item)
    return dropped


def foreign(item: Item, verdict: Verdict) -> bool:
    """Whether the verdict calls the result someone else's, a tool or a general term."""
    others = verdict.by_others and item.kind != "awards" or not verdict.ours
    return others and not item.documented or (verdict.tool or verdict.general) and item.kind in BUILT


def anchors(url: str, page: str) -> dict[str, str]:
    """The links of an HTML page by their text."""
    found = ((plain(html.unescape(TAG.sub(" ", text))), html.unescape(href)) for href, text in ANCHOR.findall(page))
    return {text: urljoin(url, href) for text, href in found if text and href}


def completed(title: str, text: str) -> str:
    """The title, one that starts in its middle with its beginning from the text."""
    if not title[:1].islower():
        return title
    found = re.search(rf"[^.\[\]]*{r'\s+'.join(map(re.escape, title.split()))}", text)
    return " ".join(found.group().split()) if found else title


def evidenced(items: list[Item], text: str, since: str | None, title: str = "") -> list[Item]:
    """Keeps results with a checked page or named in the material."""
    kept = []
    for item in items:
        early = bool(since and YEAR.fullmatch(item.year) and item.year < since and not item.planned)
        if NOTHING.fullmatch(item.name) or DEFAULT_BRANCH.fullmatch(item.name):
            continue
        own_paper = item.kind == "publications" and item.url
        if title and not own_paper and re.fullmatch(rf"{re.escape(title)}(?:\s*[–:-]\s.*)?", item.name):
            log.info("introduction: dropped result %r, it is the project itself", item.name)
        elif item.kind in LINKED and len(item.name.split()) > MAX_NAME_WORDS:
            log.info("introduction: dropped %s %r, no name of its own", item.kind, item.name)
        elif early:
            log.info("introduction: dropped result %r from %r, before the project", item.name, item.year)
        elif item.url or shows(item, text):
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
        earlier = kept.setdefault(key, item)
        earlier.documented = item.documented = earlier.documented or item.documented
        if item.url and not earlier.url:
            kept[key] = item
    merged: list[Item] = []
    for item in kept.values():
        if same := next((it for it in merged if alike(it, item)), None):
            same.url, same.documented = same.url or item.url, same.documented or item.documented
            same.name = max(same.name, item.name, key=len) if item.kind == "publications" else same.name
        else:
            merged.append(item)
    return merged


def once(items: list[Item]) -> list[Item]:
    """A dataset, software or prototype of one name once, unless each kind has a page of its own."""
    kept: list[Item] = []
    for item in items:
        name = plain(bare(item.name))
        twins = [it for it in items if it.kind != item.kind and {it.kind, item.kind} <= BUILT]
        if not item.url and any(plain(bare(it.name)) == name and (it.url or it in kept) for it in twins):
            log.info("introduction: dropped %s %r, listed as another kind", item.kind, item.name)
        else:
            kept.append(item)
    return kept


def funding_codes(facts: list[Fact]) -> list[str]:
    """The funding codes of the project and its parts, e.g. '031L0325A'."""
    texts = [f"{fact.value} {fact.quote}" for fact in facts if fact.topic in FUNDED]
    return list(dict.fromkeys(CODE.findall(" ".join(texts))))


def credited(items: list[Item], marks: list[str]) -> list[Item]:
    """The publications whose own page names the project or its funding code."""
    texts = in_parallel(lambda item: whole_paper(address(item.url) or ""), items, web.PARALLEL_READS)
    kept = [item for item, text in zip(items, texts) if credits(text, marks)]
    for item in items:
        if item not in kept:
            log.info("introduction: left out %r of a team member, its page does not credit the project", item.name)
    return kept


def whole_paper(url: str) -> str:
    """The text of a paper's page; from arXiv the paper itself, its page shows only the abstract."""
    if host(url) == "arxiv.org":
        return web.read_pdf(url.replace("/abs/", "/pdf/"))
    return web.html_page(url) if url else ""


def credits(text: str, marks: list[str]) -> bool:
    """Whether the text writes the project's name or one of its funding codes."""
    return any(re.search(rf"(?<!\w){re.escape(mark)}(?!\w)", text) for mark in marks if mark)


def involved(page: str, overview: Overview) -> bool:
    """Whether the page names the project, someone of its team or a partner."""
    text = ascii_folded(" ".join(page.split()).casefold())
    people = [name_pattern(ascii_folded(it.name)) for it in [*overview.leads, *overview.researchers]]
    places = [name for it in overview.institutions if it.role != "funder" for name in (it.name, *it.units)]
    return (
        bool(re.search(rf"(?<![\w-]){re.escape(overview.title)}(?![\w-])", page))
        or any(person.search(text) for person in people)
        or any(whole(ascii_folded(place.split(" (")[0].casefold()), text) for place in places)
    )


def alike(one: Item, other: Item) -> bool:
    """Whether one prototype's name holds the other's, or one paper is named by the start of its title only."""
    if one.kind == other.kind == "publications":
        return one.name.startswith(f"{other.name}:") or other.name.startswith(f"{one.name}:")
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
    while (
        parts[0][:1].isupper()
        and not ADJECTIVE.search(parts[0])
        and 1 < len(parts) <= MAX_BARE_WORDS
        and parts[-1].islower()
    ):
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
    """The text without its links."""
    return CITATION.sub("", text).strip()
