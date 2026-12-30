import logging
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from itertools import zip_longest
from typing import NamedTuple

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.llm.utils import host
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Concept, Fact, Profile
from report_generator.sections.schemas import Term

log = logging.getLogger(__name__)

SECOND_LEVEL = {"co", "com", "org", "ac", "gov"}

JARGON = re.compile(r"\b(?:[A-ZÄÖÜ]{2,}s?|[A-Za-z]*[a-z][A-Z]\w*|[A-Za-z]+\d\w*)\b")
EVERYDAY = set(
    "ki eu us usa tu gps pdf it tv co2 covid covid-19 gmbh ag kg se deep-tech deeptech spin-off spin-offs start-up start-ups startup startups".split()
) | {"deep tech"}
EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
EUROPE = EU | set("AD AL BA BY CH GB IS LI MC MD ME MK NO RS SM UA VA".split())
MIN_PART = 6
MIN_QUOTE_WORDS = 3
HEADER_CHARS = 300
CONTEXT_CHARS = 300
MATERIAL_CHARS = 320_000
TITLES = set("dr prof ing habil dipl phd msc pd priv doz univ med rer nat mph".split())
PARTICLES = {"von", "van", "de", "der", "den", "zu", "da", "di", "del", "la", "le"}
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
HOSTS = {"github.com": "software", "gitlab.com": "software", "arxiv.org": "publications"}
NO_ADDRESS = {"", "none", "null"}
ANCHOR = re.compile(r"<a\s[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL)
ARXIV = re.compile(r"(?:ar5iv\.labs\.)?arxiv\.org/(?:pdf|html)/([^/?#]+?)(?:\.pdf)?$")
COOKIE_ERROR = re.compile(r"\?[^#]*cookies_not_supported[^#]*")
ELLIPSIS = re.compile(r"…|\.\.\.")
NOTHING = re.compile(
    r"\W*(?:0|none|null|n/?a|k\.? ?a|empty|leer|keine?|unbekannt|unklar|unknown"
    r"|(?:keine?|nicht|not|no) (?:angaben?|bekannt|angegeben|genannt|stated|specified|known|information|found)\b.*"
    r"|(?:\w+ ){1,3}(?:nicht|not) (?:ersichtlich|erkennbar|bekannt|angegeben|genannt|stated|specified|known|found))?\W*",
    re.IGNORECASE | re.DOTALL,
)
REFERENCE = re.compile(r"\s*\([^()]*\)\s*$")


class Source(NamedTuple):
    """A text to quote from and where it stands."""

    text: str
    url: str = ""
    document: str = ""
    page: int = 0
    body: str = ""


def separate_pages(documents: list[Document]) -> str:
    """The documents as one text, page by page."""
    parts = []
    for document in documents:
        parts.append(f"# Document: {document.name}")
        for page in document.pages:
            parts.append(f"[page {page.number}]\n{page.text.strip()}".strip())
            parts += [f"Visual ({v.kind}): {v.title}\n" + "\n".join(v.lines) for v in page.visuals]
    return "\n\n".join(parts)


def plain(text: str) -> str:
    """Letters and digits only, lower case, so quotes match their source."""
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def own_documents(context: Context, profile: Profile | None) -> list[Document]:
    """The documents about the project itself, always with the project page."""
    documents = context.documents or []
    if profile is None:
        return documents
    own, background = ({plain(it.name) for it in profile.documents if it.own is marked} for marked in (True, False))
    mine = [it for it in documents if it.name == context.project_url or plain(it.name) in own]
    return mine or [it for it in documents if plain(it.name) not in background] or documents


def sheet(profile: Profile) -> str:
    """The fact sheet as material for the sections after it."""
    return prompts.SHEET.format(
        documents="\n".join(f"- {source.name}: {source.kind}, {source.about}" for source in profile.documents),
        website=profile.website or "unknown",
        facts="\n".join(map(line, profile.facts)) or "none",
        gaps=", ".join(profile.gaps) or "nothing",
        concept=described(profile.concept),
    )


def described(concept: Concept | None) -> str:
    """How the project works as a whole, as prompt text."""
    if concept is None or not (concept.parts or concept.flow or concept.novelty):
        return "unknown"
    parts = "\n".join(
        f"- {part.name}"
        + (f"; by {part.partner}" if part.partner else "")
        + (f"; tool: {part.tool}" if part.tool else "")
        for part in concept.parts
    )
    return "\n".join(
        filter(
            None,
            (
                f"Parts:\n{parts}" if parts else "",
                f"How they work together: {concept.flow}" if concept.flow else "",
                f"What is new: {concept.novelty}" if concept.novelty else "",
                f"Own tools: {', '.join(concept.tools)}" if concept.tools else "",
            ),
        )
    )


def within_budget(documents: list[Document], topic: str, chars: int = MATERIAL_CHARS) -> str:
    """All documents as one text, cut to the pages that best match the topic."""
    whole = separate_pages(documents)
    if len(whole) <= chars:
        return whole
    pages = [(document, page) for document in documents for page in document.pages]
    texts = [separate_pages([document.model_copy(update={"pages": [page]})]) for document, page in pages]
    found = [stems(text) & stems(topic) for text in texts]
    spread = Counter(word for words in found for word in words)
    scores = [sum(math.log(len(pages) / spread[word]) for word in words) for words in found]
    web = [document.name.startswith("http") for document, _ in pages]
    picked, named, size = set(), set(), -2
    for index in sorted(range(len(pages)), key=lambda index: (not web[index], -scores[index])):
        document, page = pages[index]
        header = len(f"# Document: {document.name}")
        cost = len(texts[index]) - header + (header + 2 if document.name not in named else 0)
        if web[index] or size + cost <= chars:
            picked.add(id(page))
            named.add(document.name)
            size += cost
    chosen = [
        document.model_copy(update={"pages": [p for p in document.pages if id(p) in picked]}) for document in documents
    ]
    text = separate_pages(chosen)
    log.info("material: %d of %d pages, %d of %d chars", len(picked), len(pages), len(text), len(whole))
    return text


def stems(text: str) -> set[str]:
    # ponytail: six-letter prefixes stand in for a stemmer (Grenze/Grenzen); a real one if ranking falls short
    return {word[:6] for word in re.findall(r"\w{4,}", text.casefold())}


def line(fact: Fact) -> str:
    return f'- {fact.topic}: {fact.value} [{fact.source}] "{fact.quote}"'


def verbatim(quote: str, text: str) -> bool:
    """Whether the quote is in the text, already passed through plain()."""
    return bool(plain(quote)) and plain(quote) in text


def parts(quote: str) -> list[str]:
    """The parts of a quote between ellipses."""
    return [plain(part) for part in ELLIPSIS.split(REFERENCE.sub("", quote))]


def quoted(quote: str, text: str) -> bool:
    """Whether every part of the quote is in the text."""
    found = parts(quote)
    return any(found) and all(part in text for part in found if part)


def holder(quote: str, sources: list[Source], texts: list[str], bodies: list[str]) -> Source | None:
    """The first source that holds the quote, also running onto the next page; all texts through plain()."""
    source = next((source for source, text in zip(sources, texts) if quote and quote in text), None)
    return source or next(
        (
            source
            for source, after, body, top in zip(sources, sources[1:], bodies, bodies[1:])
            if (source.url, source.document) == (after.url, after.document) and continued(quote, body, top)
        ),
        None,
    )


def continued(quote: str, page: str, after: str) -> bool:
    """Whether the quote runs on from the end of the page to the next one."""
    for cut in range(len(quote) - MIN_PART, MIN_PART - 1, -1):
        if page.endswith(quote[:cut]):
            return quote[cut:] in after[: HEADER_CHARS + len(quote)]
    return False


def words(name: str) -> set[str]:
    """Name words without titles and initials."""
    found = re.findall(r"[^\W\d_]{2,}", name)
    return {
        word.casefold() for word in found if word.casefold() not in TITLES and not (len(word) <= 2 and word.isupper())
    }


def ascii_folded(text: str) -> str:
    """Removes accents from letters."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def spellings(word: str) -> set[str]:
    """The ways to write a name with umlauts."""
    return {word, word.translate(UMLAUTS), ascii_folded(word)}


def untitled(name: str) -> str:
    """The name without academic titles."""
    return " ".join(part for part in name.split() if not set(re.findall(r"[^\W\d_]+", part.casefold())) <= TITLES)


def name_pattern(name: str) -> re.Pattern:
    """A pattern for the person's name; an initial matches any first name."""
    parts = untitled(name).split()
    surname = "(?:" + "|".join(map(re.escape, spellings(parts[-1].casefold()))) + r")(?![^\W\d_])"
    if len(parts) < 2:
        return re.compile(rf"\b{surname}")
    given = parts[0].rstrip(".").casefold()
    first = re.escape(given) if len(given) > 2 else re.escape(given[0]) + r"[\w.-]*"
    return re.compile(rf"\b{first}(?:\s+[\w.-]+)?\s+{surname}|\b{surname},\s*{first}")


def proper(name: str) -> str:
    """The capitalized words of a name, or all of them."""
    return " ".join(word for word in name.split() if any(letter.isupper() for letter in word)) or name


def whole(name: str, text: str) -> bool:
    """Whether the text holds the whole name."""
    return bool(name.strip()) and bool(re.search(rf"(?<!\w){re.escape(name.casefold())}(?!\w)", text.casefold()))


def domain(url: str) -> str:
    """The site's main address without its subdomains."""
    labels = host(url).split(".")
    return ".".join(labels[-3:] if labels[-2:-1] and labels[-2] in SECOND_LEVEL else labels[-2:])


def addressed(name: str, url: str) -> bool:
    """Whether the site's main address holds a word of the name, a short one only on its own."""
    main = domain(url)
    words = {it for word in re.findall(r"\w{3,}", name.casefold()) for it in spellings(word)}
    return any(word in re.split(r"[.-]", main) or (len(word) >= MIN_PART and word in main) for word in words)


def absolute(url: str) -> str:
    """Adds https:// to a bare site."""
    url = url.strip()
    return url if not url or url.startswith(("http://", "https://")) else f"https://{url}"


def address(url: str | None) -> str | None:
    """Cleans up a link; None if there is none."""
    if url is None or url.strip().casefold() in NO_ADDRESS:
        return None
    url = url.strip()
    url = url[url.rfind("//http") + 2 :] if "//http" in url else url
    url = COOKIE_ERROR.sub("", url)
    url = url if "?" in url else url.split("&")[0]
    return ARXIV.sub(r"arxiv.org/abs/\1", url)


def ended(period: str | None) -> bool:
    today = datetime.now(UTC)
    return bool(period) and (int(period[-4:]), int(period[-7:-5])) < (today.year, today.month)


def surroundings(text: str, quote: str) -> str:
    """The passage around the quote."""
    flat = " ".join(text.split())
    at = flat.casefold().find(" ".join(quote.split()).casefold())
    return flat[max(0, at - CONTEXT_CHARS) : at + len(quote) + CONTEXT_CHARS] if at >= 0 else ""


def batches(sources: list[Source], chars: int) -> list[list[Source]]:
    """Splits the sources into groups of at most chars characters."""
    groups: list[list[Source]] = []
    size = 0
    for source in sources:
        if not groups or size + len(source.text) > chars:
            groups.append([])
            size = 0
        groups[-1].append(source)
        size += len(source.text)
    return groups


def in_parallel[T, R](function: Callable[[T], R], items: Iterable[T], workers: int | None = None) -> list[R]:
    """Runs function on every item in parallel, keeping the order."""
    with ThreadPoolExecutor(workers or config.LLM_WORKERS) as pool:
        return list(pool.map(function, items))


def mixed[T](lists: list[list[T]]) -> list[T]:
    """The lists as one, the first of each before the second of any."""
    return [it for row in zip_longest(*lists) for it in row if it is not None]


def pieces(text: str, chars: int) -> list[str]:
    """Splits the text into parts of whole lines, each at most chars long."""
    parts = [""]
    for line in text.splitlines(keepends=True):
        if parts[-1] and len(parts[-1]) + len(line) > chars:
            parts.append("")
        parts[-1] += line
    return [part for part in parts if part.strip()]


def explained(glossary: list[Term], texts: str) -> list[Term]:
    """The terms found in the texts, as written there."""
    used = []
    for entry in glossary:
        pattern = rf"(?<!\w){re.escape(entry.term)}\w*"
        if entry.term and (word := re.search(pattern, texts) or re.search(pattern, texts, re.IGNORECASE)):
            entry.term = word.group()
            used.append(entry)
        else:
            log.info("glossary: dropped term %r, not in the texts", entry.term)
    return used
