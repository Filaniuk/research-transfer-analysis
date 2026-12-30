import logging
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from pydantic import ValidationError

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections import logos
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import (
    Bodies,
    Entry,
    Firms,
    Here,
    MarketPath,
    Pick,
    Requote,
    Standing,
)
from report_generator.sections.phase_07_market_path.utils import (
    PUBLIC,
    UNION,
    acquainted,
    kept,
    names,
    pages,
    placed,
    proven,
    readable,
    titled,
)
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import (
    described,
    in_parallel,
    line,
    own_documents,
    plain,
    separate_pages,
    within_budget,
)

log = logging.getLogger(__name__)

TOPIC = (
    "validation pilot prototype test trial demonstrator status progress partner industry transfer "
    "Validierung Pilot Prototyp Erprobung Demonstrator Stand Fortschritt Partner Industrie Transfer"
)
BODY_SEARCHES = 14
INVESTOR_SEARCHES = 16
COMPANY_SEARCHES = 20
STANDING_SEARCHES = 10
RESULTS_PER_SEARCH = 5
MAX_BODIES = 7
MAX_INVESTORS = 8
MIN_INVESTORS = 3
MAX_COMPANIES = 12
MIN_COMPANIES = 6
DOES_WORDS = 20


def build(context: Context, report: Report) -> MarketPath:
    business, overview = report.business_models, report.overview
    if business is None or business.asset is None:
        log.warning("market path: no core asset to find partners for, the section is left out")
        return MarketPath()
    asset = f"{business.asset.name}: {business.asset.product} {business.asset.solution}"
    institutions = ", ".join(it.name for it in overview.institutions) or "unknown"
    competitors = report.competition.competitors if report.competition else []
    base = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "asset": asset,
        "institutions": institutions,
        "concept": described(report.profile.concept if report.profile else None),
        "steps": prompts.STEPS_LISTED,
        "rivals": ", ".join(it.name for it in competitors) or "none",
        "tried": "none",
    }
    tasks = (
        (prompts.BODY_TASK.format(**base), Bodies, BODY_SEARCHES),
        (prompts.INVESTOR_TASK.format(**base), Bodies, INVESTOR_SEARCHES),
        (prompts.COMPANY_TASK.format(**base), Firms, COMPANY_SEARCHES),
    )
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        here = pool.submit(standing, context, report)
        (bodies, found), (funds, backed), (firms, seen) = pool.map(lambda task: researched(*task), tasks)
    public = checked(bodies.entries, found, PUBLIC, MAX_BODIES, skip={it.name for it in overview.institutions})
    investors = live(checked(funds.entries, backed, UNION, MAX_INVESTORS, "investor", names(public)))
    if len(investors) < MIN_INVESTORS:
        investors += again(INVESTORS, base, funds.entries, investors, names(public))
    companies = live(checked(firms.entries, seen, UNION, MAX_COMPANIES, "company", names(competitors)))
    if len(companies) < MIN_COMPANIES:
        companies += again(COMPANIES, base, firms.entries, companies, names(competitors))
    public = live(public)
    documents = separate_pages(own_documents(context, report.profile))
    for it in companies:
        it.contact = acquainted(it.name, documents)
    if not (public or investors or companies):
        raise RuntimeError("market path: nothing passed the checks, the section is not saved; run again")
    section = MarketPath(
        here=here.result(),
        bodies=public,
        investors=investors,
        companies=companies,
        glossary=[*bodies.glossary, *funds.glossary, *firms.glossary],
    )
    return tidy(section, overview.title)


def researched(task: str, schema: type[Bodies | Firms], searches: int) -> tuple[Bodies | Firms, dict[str, dict]]:
    """web.research(), with an empty list instead of a failed run if the model fails."""
    try:
        return web.research(task, schema, searches, RESULTS_PER_SEARCH)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("market path: a %s list failed (%r), going on without it", schema.__name__, error)
        return schema.model_construct(entries=[]), {}


class Kind(NamedTuple):
    name: str
    task: str
    schema: type[Bodies | Firms]
    searches: int
    most: int
    least: int


INVESTORS = Kind("investor", prompts.INVESTOR_TASK, Bodies, INVESTOR_SEARCHES, MAX_INVESTORS, MIN_INVESTORS)
COMPANIES = Kind("company", prompts.COMPANY_TASK, Firms, COMPANY_SEARCHES, MAX_COMPANIES, MIN_COMPANIES)


def again(kind: Kind, base: dict[str, str], tried: list[Pick], kept: list[Entry], skip: set[str]) -> list[Entry]:
    """Searches once more for the kind, without the names tried."""
    log.info("market path: only %d %s entries passed the checks, searching again", len(kept), kind.name)
    task = kind.task.format(**base | {"tried": ", ".join(it.name for it in tried) or "none"})
    answer, seen = researched(task, kind.schema, kind.searches)
    skip = skip | names(kept) | names(tried)
    found = live(checked(answer.entries, seen, UNION, kind.most - len(kept), kind.name, skip))
    if len(kept) + len(found) < kind.least:
        log.warning("market path: only %d %s entries passed the checks", len(kept) + len(found), kind.name)
    return found


def checked(
    picks: list[Pick],
    seen: dict[str, dict],
    countries: set[str],
    limit: int,
    kind: str = "",
    skip: set[str] = frozenset(),
) -> list[Entry]:
    """kept() after reading the picks' own pages."""
    pages = read(picks)
    return kept(requoted(picks, seen, pages), seen, countries, limit, kind, skip, pages)


def read(picks: list[Pick]) -> dict[str, dict]:
    """Reads the picks' own pages as text."""
    urls = list(dict.fromkeys(it.url for it in picks if it.url.startswith("http")))
    texts = in_parallel(web.opened, urls)
    return {url: {"content": text} for url, page in zip(urls, texts) if page and (text := readable(page))}


def requoted(picks: list[Pick], seen: dict[str, dict], read: dict[str, dict]) -> list[Pick]:
    """Quotes again from its own page every pick whose quote is not found."""
    return in_parallel(lambda pick: requote(pick, seen, read), picks)


def requote(pick: Pick, seen: dict[str, dict], read: dict[str, dict]) -> Pick:
    if pick.url not in read or proven(pick.quote, pages(pick, seen, read)):
        return pick
    page = read[pick.url]["content"][: web.READ_CHARS]
    task = prompts.REQUOTE_TASK.format(name=pick.name, does=pick.does, page=page)
    answer = llm.attempt(task, Requote, f"market path: {pick.name!r} not quoted again")
    if answer is None:
        return pick
    quote = answer.quote.strip()
    log.info("market path: quoted %r again from its page: %r instead of %r", pick.name, quote, pick.quote)
    return pick.model_copy(update={"quote": quote}) if quote else pick


def live(entries: list[Entry]) -> list[Entry]:
    """The entries whose link answers, linked to their own site where possible."""
    return [it for it in in_parallel(owned, entries) if it]


def owned(entry: Entry) -> Entry | None:
    """Links the entry's home page, else its quote's page; None if both are dead."""
    url = entry.url if entry.kind == "programme" else web.home(entry.url)
    page = web.opened(url)
    if page is not None and (entry.kind == "programme" or titled(entry.name, page)):
        return entry.model_copy(update={"url": url})
    if page is not None:
        log.info("market path: %r links its quote's page, the site %s may not be its own", entry.name, url)
    if web.opened(entry.source) is None:
        log.info("market path: dropped %r, neither %s nor %s answers", entry.name, url, entry.source)
        return None
    return entry.model_copy(update={"url": entry.source, "own": False})


def standing(context: Context, report: Report) -> Here:
    """The project's current step, with the quote that shows it."""
    facts = report.profile.facts if report.profile else []
    mine = own_documents(context, report.profile)
    texts = {document.name: plain(separate_pages([document])) for document in mine}
    if context.project_url and context.project_page:
        texts[context.project_url] = plain(context.project_page)
    task = prompts.STANDING_TASK.format(
        title=report.overview.title,
        subtitle=report.overview.subtitle,
        steps=prompts.STEPS_LISTED,
        status=report.introduction.status if report.introduction else "unknown",
        facts="\n".join(map(line, facts)) or "none",
        url=context.project_url or "",
        page=context.project_page or "(none)",
        documents=within_budget(mine, TOPIC) or "none",
    )
    answer, seen = web.research(task, Standing, STANDING_SEARCHES, RESULTS_PER_SEARCH)
    if not (here := placed(answer, facts, seen, texts)).stage:
        log.warning("market path: the project is placed on no step, no quote stands in its facts or the results")
    return here


def tidy(section: MarketPath, title: str) -> MarketPath:
    """Adds logos, fits the texts to their word limits and explains their terms."""
    every: list[Entry] = [*section.bodies, *section.investors, *section.companies]
    mine = [it for it in every if it.own]
    for it, icon in zip(mine, in_parallel(logos.logo, [it.url for it in mine])):
        it.logo = icon
    fit([(it, "does", DOES_WORDS) for it in every])
    used = " ".join(it.does for it in every)
    called = " ".join(it.name for it in every)
    section.glossary = glossary(section.glossary, used, f"{title} {called}")
    return section
