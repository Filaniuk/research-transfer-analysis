import html
import logging
import re
from collections.abc import Sequence
from urllib.parse import urlsplit

from report_generator.llm import web
from report_generator.llm.utils import TAG, host, results_text, shown
from report_generator.sections.phase_00_profile.schemas import Fact
from report_generator.sections.phase_06_competition.schemas import Competitor
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import Entry, Here, Pick, Reached
from report_generator.sections.utils import (
    EU,
    MIN_QUOTE_WORDS,
    REFERENCE,
    UMLAUTS,
    Source,
    addressed,
    ascii_folded,
    domain,
    holder,
    in_parallel,
    line,
    plain,
    spellings,
    surroundings,
    verbatim,
    whole,
)

log = logging.getLogger(__name__)

UNION = EU | {"EU"}
PUBLIC = {"DE", "EU"}
RESULTS_PER_SEARCH = 5
MAX_STEPS = 3
MIN_STATUS_WORDS = 5
MIN_INITIALS = 3
DENIAL = re.compile(r"\b(?:kein\w*|nicht|ohne|no|not|none|without)\b", re.IGNORECASE)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
SMALL = set("the of for and und der die das de la le".split())
LEGAL = set("ag se gmbh co kg kgaa sa spa nv bv plc ltd inc".split())
GENERIC = (
    SMALL
    | LEGAL
    | set("group gruppe holding authority capital ventures venture vc partners center centre".split())
    | set("deutschland germany france italia españa europa europe".split())
)
FUND = {"fund", "fonds"}
RENAMED = {
    "bmbf": "BMFTR",
    "bundesministeriumfürbildungundforschung": "BMFTR",
    "bmwk": "BMWE",
    "bundesministeriumfürwirtschaftundklimaschutz": "BMWE",
}
FILLER = {"home", "startseite", "welcome", "willkommen"}
HIDDEN = re.compile(r"<(script|style|noscript)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
LINKED = re.compile(r"\s*\[https?://[^\]\s]*\]\s*$")


def results(seen: dict[str, dict]) -> list[Source]:
    """The search results as sources."""
    return [Source(f"{result.get('title', '')}\n{result['content']}", url) for url, result in seen.items()]


def pages(pick: Pick, seen: dict[str, dict], read: dict[str, dict] | None = None) -> list[Source]:
    """The results and read pages about the pick."""
    site, letters = host(pick.url), acronym(pick.name)

    def naming(text: str) -> bool:
        return named(pick.name, text) or (len(letters) > 2 and letters in re.findall(r"\w+", text.casefold()))

    return [it for it in results(seen) + results(read or {}) if naming(it.text) or site in it.url]


def named(name: str, text: str) -> bool:
    """Whether the text holds every distinctive word of the name."""
    words = [word for word in re.findall(r"\w+", name.casefold()) if word not in GENERIC]
    if not words:
        return name.casefold() in text.casefold()
    shown = set(re.findall(r"\w+", text.casefold()))
    return all(word in shown for word in words)


def supported(summary: str, passage: str) -> str:
    """The summary without sentences saying that something is missing, unless the passage says so."""
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(summary.split()))
    return " ".join(it for it in sentences if not DENIAL.search(it) or DENIAL.search(passage))


def placed(
    answer: Reached, facts: list[Fact], seen: dict[str, dict], documents: dict[str, str] | None = None
) -> tuple[Here, str]:
    """The step with the source that holds its quote, and the passage around the quote."""
    quote = " ".join(LINKED.sub("", answer.quote).split())
    if not 1 <= answer.stage <= len(prompts.STEPS) or len(quote.split()) < MIN_STATUS_WORDS:
        return Here(), ""
    here = Here(stage=answer.stage, quote=quote)
    held = (fact for fact in facts if not fact.source.startswith("http") and verbatim(quote, plain(fact.quote)))
    if fact := next(held, None):
        return here.model_copy(update={"source": fact.source}), line(fact)
    if name := next((name for name, text in (documents or {}).items() if verbatim(quote, plain(text))), None):
        return here.model_copy(update={"source": name}), surroundings(documents[name], quote) or quote
    proof = proven(quote, results(seen))
    if not proof:
        log.info("market path: step %d not placed, %r is in no document fact or result", answer.stage, quote)
        return Here(), ""
    return here.model_copy(update={"source": proof.url}), surroundings(proof.text, quote) or quote


def acquainted(name: str, documents: str) -> bool:
    """Whether the documents name the company, also by its initials; two letters are often an author's."""
    letters, words = acronym(name).upper(), name.split()
    while words and words[-1].casefold().strip(".") in GENERIC:
        words.pop()
    written = re.search(rf"(?<!\w){r'\s+'.join(map(re.escape, words))}(?!\w)", documents) if words else None
    return bool(written) or (len(letters) >= MIN_INITIALS and letters in re.findall(r"\w+", documents))


def names(entries: Sequence[Entry | Competitor]) -> set[str]:
    """The names and sites of the entries, to keep them out of another list."""
    return {name for it in entries for name in (it.name.casefold(), host(it.url))}


def incorporated(name: str) -> bool:
    """Whether the name has a company's legal form."""
    return bool(LEGAL & set(re.findall(r"\w+", name.casefold())))


def kept(
    picks: list[Pick],
    seen: dict[str, dict],
    countries: set[str],
    limit: int,
    kind: str = "",
    skip: set[str] = frozenset(),
    read: dict[str, dict] | None = None,
) -> list[Entry]:
    """The picks with a verbatim quote, one per organisation, up to limit."""
    found = results_text(seen).casefold()
    entries: list[Entry] = []
    for pick in picks:
        code = "EU" if f".{host(pick.url)}".endswith(".europa.eu") else pick.country.strip().upper()
        if not shown(pick.url, found) and (kind or pick.kind != "programme"):
            pick = pick.model_copy(update={"url": cited(pick, seen)})
        on = pages(pick, seen, read)
        proof = proven(pick.quote, on)
        pick = pick.model_copy(update={"name": RENAMED.get(plain(REFERENCE.sub("", pick.name)), pick.name)})
        objections = (
            (not pick.name.strip(), "it has no name"),
            (ours(pick.name, list(skip)) or host(pick.url) in skip, "it is the project's own or listed elsewhere"),
            (code not in countries, f"its country is {code!r}"),
            (not shown(pick.url, found), "no result shows its link"),
            (proof is None, f"{pick.quote!r} is in no source on it"),
        )
        if objection := next((reason for applies, reason in objections if applies), ""):
            log.info("market path: dropped %r, %s", pick.name, objection)
            continue
        if same := next((it for it in entries if kin(pick.name, pick.url, it.name, it.url, bool(kind))), None):
            log.info("market path: dropped %r, the same organisation as %r", pick.name, same.name)
            continue
        entries.append(
            Entry(
                name=pick.name,
                url=pick.url,
                kind=kind or ("programme" if pick.kind == "programme" else "organisation"),
                country=code,
                steps=backed(pick, on),
                does=pick.does,
                quote=" ".join(pick.quote.split()),
                source=proof.url,
            )
        )
    return entries[:limit]


def cited(pick: Pick, seen: dict[str, dict]) -> str:
    """The result that names the pick and holds its quote; '' if none does."""
    proof = proven(pick.quote, [it for it in results(seen) if named(pick.name, it.text)])
    return proof.url if proof else ""


def proven(quote: str, sources: list[Source]) -> Source | None:
    """The first source holding the quote; None if none does or the quote is too short."""
    if len(quote.split()) < MIN_QUOTE_WORDS:
        return None
    return holder(plain(quote), sources, [plain(it.text) for it in sources], [plain(it.body) for it in sources])


def kin(name: str, url: str, other: str, address: str, articles: bool = False) -> bool:
    """Whether two entries are the same organisation; with articles, inner pages of one site may name several."""
    site, other_site = host(url), host(address)
    inner = all(urlsplit(it).path.strip("/") for it in (url, address))
    if not (articles and inner) and (
        site == other_site or site.endswith(f".{other_site}") or other_site.endswith(f".{site}")
    ):
        return True
    return ours(name, [other]) or starts(name, other) or starts(other, name)


def apart(entries: list[Entry], others: list[Entry]) -> list[Entry]:
    """The entries that are none of the other organisations."""
    return [it for it in entries if not any(kin(it.name, it.url, other.name, other.url, True) for other in others)]


def starts(name: str, other: str) -> bool:
    """Whether the other name starts with the name's initials."""
    return len(acronym(name)) > 1 and re.findall(r"\w+", other.casefold())[:1] == [acronym(name)]


def ours(name: str, institutions: list[str]) -> bool:
    """Whether one name lies within one of the others."""
    return any(named(name, it) or named(it, name) for it in institutions)


def acronym(name: str) -> str:
    """A name's initials without filler words and legal forms."""
    return "".join(word[0] for word in re.findall(r"\w+", name.casefold()) if word not in SMALL | LEGAL)


def readable(page: str) -> str:
    """HTML as plain text, without scripts and styles."""
    return " ".join(html.unescape(TAG.sub(" ", HIDDEN.sub(" ", page))).split())


def read_pages(picks: list[Pick]) -> dict[str, dict]:
    """Reads the picks' own pages as text."""
    urls = list(dict.fromkeys(it.url for it in picks if it.url.startswith("http")))
    texts = in_parallel(web.opened, urls)
    return {url: {"content": text} for url, page in zip(urls, texts) if page and (text := readable(page))}


def backed(pick: Pick, sources: list[Source]) -> list[int]:
    """The first MAX_STEPS steps whose quote stands on the pick's pages."""
    steps = []
    for it in pick.steps:
        if 1 <= it.step <= len(prompts.STEPS) and proven(it.quote, sources):
            steps.append(it.step)
        else:
            log.info("market path: dropped step %d of %r, %r is not on its pages", it.step, pick.name, it.quote)
    return sorted(list(dict.fromkeys(steps))[:MAX_STEPS])


def heading(page: str) -> str:
    """The title of an HTML page in lower case."""
    found = TITLE.search(page)
    return html.unescape(found.group(1)).casefold() if found else ""


def covers(name: str, url: str, page: str) -> bool:
    """Whether the address or the title of the page names the programme or its abbreviation."""
    address = re.sub(r"[\W_]+", " ", "".join(urlsplit(url)[1:3]))
    known = [REFERENCE.sub("", name), *re.findall(r"\(([^()]+)\)", name)]
    return any(named(it, text) for it in known for text in (address, heading(page)))


def joined(name: str) -> str:
    """The name as an address writes it: bmwiventures for 'BMW i Ventures'."""
    words = re.findall(r"\w+", REFERENCE.sub("", name).casefold())
    return ascii_folded("".join(word for word in words if word not in LEGAL | FUND).translate(UMLAUTS))


def presents(name: str, url: str, page: str) -> bool:
    """Whether the address is the whole name and the page names it or blocks us."""
    mine = joined(name) == domain(url).split(".")[0].replace("-", "")
    return mine and (not page or named(REFERENCE.sub("", name), readable(page)))


def hosted(name: str, url: str, page: str) -> bool:
    """Whether the address holds the first word of the name and the page all of it: sana.de for 'Sana Kliniken'."""
    first = next((word for word in re.findall(r"\w+", name.casefold()) if word not in GENERIC), "")
    return bool(spellings(first) & set(re.split(r"[.-]", domain(url)))) and named(name, readable(page))


def its_site(entry: Entry, url: str, page: str) -> bool:
    """Whether address and text show the entry's own site; a company's may also be its parent's."""
    return presents(entry.name, url, page) or (entry.kind == "company" and hosted(entry.name, url, page))


def live(entries: list[Entry]) -> list[Entry]:
    """The entries whose link answers, linked to their own site where possible; investors only with one."""
    linked = []
    for it in filter(None, in_parallel(owned, entries)):
        if it.kind == "investor" and not it.own:
            log.info("market path: dropped the investor %r, no site of its own found", it.name)
        else:
            linked.append(it)
    return linked


def owned(entry: Entry) -> Entry | None:
    """Links the entry's home page, else its quote's page; None if both are dead."""
    programme = entry.kind == "programme"
    url = entry.url if programme else web.home(entry.url)
    page = web.opened(url)
    own = page is not None and (programme or titled(entry.name, url, page) or its_site(entry, url, page))
    if own and (covers(entry.name, url, page) if programme else addressed(entry.name, url)):
        return entry.model_copy(update={"url": url})
    if site := programme_page(entry) if programme else homepage(entry):
        return entry.model_copy(update={"url": site})
    if programme and url == web.home(url) and web.opened(entry.source) is not None:
        log.info("market path: %r links its quote's page, the home page %s does not name it", entry.name, url)
        return entry.model_copy(update={"url": entry.source})
    if own:
        return entry.model_copy(update={"url": url})
    if page is not None:
        log.info("market path: %r links its quote's page, the site %s may not be its own", entry.name, url)
    if web.opened(entry.source) is None:
        log.info("market path: dropped %r, neither %s nor %s answers", entry.name, url, entry.source)
        return None
    return entry.model_copy(update={"url": entry.source, "own": False})


def programme_page(entry: Entry) -> str:
    """The page that names the programme, on the same site or on one named after it; '' if none does."""
    for site in ((domain(entry.url),), ()):
        hits = web.searched(entry.name, RESULTS_PER_SEARCH, site)
        for url in sorted((hit["url"] for hit in hits if site or addressed(entry.name, hit["url"])), key=len):
            if (page := web.opened(url)) is not None and covers(entry.name, url, page):
                log.info("market path: found the page %s of %r", url, entry.name)
                return url
    return ""


def homepage(entry: Entry) -> str:
    """The entry's own site, found with one search or named after it; '' if none is surely its own."""
    hits = web.searched(f"{entry.name} {entry.country} website", RESULTS_PER_SEARCH)
    for site in dict.fromkeys(web.home(hit["url"]) for hit in hits):
        page = web.opened(site)
        if page is None:
            continue
        if its_site(entry, site, page) or (addressed(entry.name, site) and named(entry.name, heading(page))):
            main = f"https://www.{domain(site)}/"
            site = main if site != main and web.opened(main) is not None else site
            log.info("market path: found the site %s of %r", site, entry.name)
            return site
    site = f"https://www.{joined(entry.name)}.{entry.country.lower()}/"
    if not incorporated(entry.name) or not whole(entry.name, readable(web.opened(site) or "")):
        return ""
    log.info("market path: the site %s is named after %r", site, entry.name)
    return site


def titled(name: str, url: str, page: str) -> bool:
    """Whether the title names it, or names nothing and the address does."""
    title, letters = heading(page), acronym(name)
    shown = set(re.findall(r"\w+", title))
    if not shown - FILLER:
        return addressed(name, url) or len(letters) >= MIN_INITIALS and letters in domain(url)
    return letters in shown or named(name, title)
