import html
import logging
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.evidence.service import plain
from report_generator.llm.utils import host, results_text, shown
from report_generator.sections import logos
from report_generator.sections.phase_00_profile.schemas import Fact
from report_generator.sections.phase_06_competition.schemas import Check, Competitor, Finding
from report_generator.sections.phase_06_competition.utils import located
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import Entry, Here, MarketPath, Pick, Standing
from report_generator.sections.utils import EU, Source, fit, glossary, verbatim

log = logging.getLogger(__name__)

UNION = EU | {"EU"}
PUBLIC = {"DE", "EU"}
DOES_WORDS = 20
MAX_STEPS = 3
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
SMALL = set("the of for and und der die das de la le".split())
LEGAL = set("ag se gmbh co kg kgaa sa spa nv bv plc ltd inc".split())
GENERIC = (
    SMALL | LEGAL | set("group gruppe holding authority capital ventures venture vc partners center centre".split())
)
FILLER = {"home", "startseite", "welcome", "willkommen"}
HIDDEN = re.compile(r"<(script|style|noscript)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
TAG = re.compile(r"<[^>]+>")


def results(seen: dict[str, dict]) -> list[Source]:
    return [Source(f"{result.get('title', '')}\n{result['content']}", url) for url, result in seen.items()]


def pages(pick: Pick, seen: dict[str, dict], read: dict[str, dict] | None = None) -> list[Source]:
    """Results and read pages naming the pick (also as 'EIC') or from its site."""
    site, letters = host(pick.url), acronym(pick.name)

    def naming(text: str) -> bool:
        return named(pick.name, text) or (len(letters) > 2 and letters in re.findall(r"\w+", text.casefold()))

    return [it for it in results(seen) + results(read or {}) if naming(it.text) or site in it.url]


def named(name: str, text: str) -> bool:
    """Every distinctive word of the name is a word of the text: 'DB InfraGO' names DB InfraGO AG."""
    words = [word for word in re.findall(r"\w+", name.casefold()) if word not in GENERIC]
    if not words:
        return name.casefold() in text.casefold()
    shown = set(re.findall(r"\w+", text.casefold()))
    return all(word in shown for word in words)


def placed(answer: Standing, facts: list[Fact], seen: dict[str, dict]) -> Here:
    """The step, sourced by a document fact holding its quote, else a result; a fact's URL is never trusted."""
    if not 1 <= answer.stage <= len(prompts.STEPS):
        return Here()
    quote = " ".join(answer.quote.split())
    held = (fact for fact in facts if not fact.source.startswith("http") and verbatim(quote, plain(fact.quote)))
    if fact := next(held, None):
        return Here(stage=answer.stage, quote=quote, source=fact.source)
    proof = proven(quote, results(seen))
    if not proof:
        log.info("market path: step %d not placed, %r is in no document fact or result", answer.stage, quote)
        return Here()
    return Here(stage=answer.stage, quote=proof[0].quote, source=proof[0].url)


def names(entries: Sequence[Entry | Competitor]) -> set[str]:
    """The names and sites of the entries, to keep them out of another list."""
    return {name for it in entries for name in (it.name.casefold(), host(it.url))}


def kept(
    picks: list[Pick],
    seen: dict[str, dict],
    countries: set[str],
    limit: int,
    kind: str = "",
    skip: set[str] = frozenset(),
    read: dict[str, dict] | None = None,
) -> list[Entry]:
    """Shown, verbatim-quoted picks from the countries, not skipped, one per organisation, up to limit."""
    found = results_text(seen).casefold()
    entries: list[Entry] = []
    for pick in picks:
        code = pick.country.strip().upper()
        on = pages(pick, seen, read)
        proof = proven(pick.quote, on)
        skipped = ours(pick.name, list(skip)) or host(pick.url) in skip
        if skipped or not (pick.name.strip() and code in countries and shown(pick.url, found) and proof):
            log.info("market path: dropped %r, not shown, no quote found, wrong country or skipped", pick.name)
            continue
        if same := next((it for it in entries if kin(pick.name, pick.url, it.name, it.url)), None):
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
                quote=proof[0].quote,
                source=proof[0].url,
            )
        )
    return entries[:limit]


def proven(quote: str, sources: list[Source]) -> list[Check]:
    """The quote with the first source holding it; empty if none does."""
    return located([Finding(feature=1, quote=quote)], sources, 1)


def kin(name: str, url: str, other: str, address: str) -> bool:
    """Same organisation: same site, one name in the other, or initials ('DB')."""
    site, other_site = host(url), host(address)
    if site == other_site or site.endswith(f".{other_site}") or other_site.endswith(f".{site}"):
        return True
    return ours(name, [other]) or starts(name, other) or starts(other, name)


def starts(name: str, other: str) -> bool:
    """Whether the other name starts with the name's initials: 'DB Systemtechnik' for Deutsche Bahn."""
    return len(acronym(name)) > 1 and re.findall(r"\w+", other.casefold())[:1] == [acronym(name)]


def ours(name: str, institutions: list[str]) -> bool:
    """Whether one name lies within one of the others."""
    return any(named(name, it) or named(it, name) for it in institutions)


def acronym(name: str) -> str:
    """Initials without filler words and legal forms: 'db' for Deutsche Bahn AG."""
    return "".join(word[0] for word in re.findall(r"\w+", name.casefold()) if word not in SMALL | LEGAL)


def readable(page: str) -> str:
    """HTML as plain text, without scripts and styles."""
    return " ".join(html.unescape(TAG.sub(" ", HIDDEN.sub(" ", page))).split())


def backed(pick: Pick, sources: list[Source]) -> list[int]:
    """The first MAX_STEPS steps whose quote stands on the pick's pages."""
    steps = []
    for it in pick.steps:
        if 1 <= it.step <= len(prompts.STEPS) and proven(it.quote, sources):
            steps.append(it.step)
        else:
            log.info("market path: dropped step %d of %r, %r is not on its pages", it.step, pick.name, it.quote)
    return sorted(list(dict.fromkeys(steps))[:MAX_STEPS])


def titled(name: str, page: str) -> bool:
    """Title names it, by words or initials; a title naming nothing passes."""
    found = TITLE.search(page)
    title = html.unescape(found.group(1)).casefold() if found else ""
    shown = set(re.findall(r"\w+", title))
    if not shown - FILLER:
        return True
    return acronym(name) in shown or named(name, title)


def tidy(section: MarketPath, title: str) -> MarketPath:
    every: list[Entry] = [*section.bodies, *section.investors, *section.companies]
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        mine = [it for it in every if it.own]
        for it, icon in zip(mine, pool.map(logos.logo, (it.url for it in mine))):
            it.logo = icon
    fit([(it, "does", DOES_WORDS) for it in every])
    used = " ".join(it.does for it in every)
    called = " ".join(it.name for it in every)
    section.glossary = glossary(section.glossary, used, f"{title} {called}")
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
