import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.llm.utils import host, results_text, shown
from report_generator.sections import logos
from report_generator.sections.phase_06_competition.schemas import Competitor, Finding
from report_generator.sections.phase_06_competition.utils import located
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import Entry, MarketPath, Pick
from report_generator.sections.utils import EU, Source, fit, glossary

log = logging.getLogger(__name__)

UNION = EU | {"EU"}
PUBLIC = {"DE", "EU"}
DOES_WORDS = 20


def pages(pick: Pick, seen: dict[str, dict]) -> list[Source]:
    """The results that name the pick or come from its site."""
    site = host(pick.url)
    texts = {url: f"{result.get('title', '')}\n{result['content']}" for url, result in seen.items()}
    return [Source(text, url) for url, text in texts.items() if pick.name.casefold() in text.casefold() or site in url]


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
) -> list[Entry]:
    """The picks the search shows, quoted verbatim, from the countries and not in skip, each once, up to the limit.
    A given kind overrides the model's."""
    found = results_text(seen).casefold()
    entries: dict[str, Entry] = {}
    for pick in picks:
        code = pick.country.strip().upper()
        proof = located([Finding(feature=1, quote=pick.quote)], pages(pick, seen), 1)
        skipped = pick.name.casefold() in skip or host(pick.url) in skip
        if skipped or not (pick.name.strip() and code in countries and shown(pick.url, found) and proof):
            log.info("market path: dropped %r, not shown, no quote found, wrong country or skipped", pick.name)
            continue
        entries.setdefault(
            pick.name.casefold(),
            Entry(
                name=pick.name,
                url=pick.url,
                kind=kind or ("programme" if pick.kind == "programme" else "organisation"),
                country=code,
                steps=sorted({n for n in pick.steps if 1 <= n <= len(prompts.STEPS)}),
                does=pick.does,
                quote=proof[0].quote,
                source=proof[0].url,
            ),
        )
    return list(entries.values())[:limit]


def tidy(section: MarketPath, title: str) -> MarketPath:
    every: list[Entry] = [*section.bodies, *section.investors, *section.companies]
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        for it, icon in zip(every, pool.map(logos.logo, (it.url for it in every))):
            it.logo = icon
    fit([(it, "does", DOES_WORDS) for it in every])
    used = " ".join(it.does for it in every)
    called = " ".join(it.name for it in every)
    section.glossary = glossary(section.glossary, used, f"{title} {called}")
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
