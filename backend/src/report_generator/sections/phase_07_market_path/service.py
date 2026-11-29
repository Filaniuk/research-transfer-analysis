import logging
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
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
    kept,
    names,
    pages,
    placed,
    proven,
    readable,
    tidy,
    titled,
)
from report_generator.sections.utils import line

log = logging.getLogger(__name__)

BODY_SEARCHES = 16
INVESTOR_SEARCHES = 16
COMPANY_SEARCHES = 30
STANDING_SEARCHES = 5
RESULTS_PER_SEARCH = 8
MAX_BODIES = 7
MAX_INVESTORS = 8
MAX_COMPANIES = 12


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
        "steps": prompts.STEPS_LISTED,
        "rivals": ", ".join(it.name for it in competitors) or "none",
    }
    tasks = (
        (prompts.BODY_TASK.format(**base), Bodies, BODY_SEARCHES),
        (prompts.INVESTOR_TASK.format(**base), Bodies, INVESTOR_SEARCHES),
        (prompts.COMPANY_TASK.format(**base), Firms, COMPANY_SEARCHES),
    )
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        here = pool.submit(standing, report)
        (bodies, found), (funds, backed), (firms, seen) = pool.map(
            lambda task: web.research(*task, RESULTS_PER_SEARCH), tasks
        )
    public = checked(bodies.entries, found, PUBLIC, MAX_BODIES, skip={it.name for it in overview.institutions})
    investors = checked(funds.entries, backed, UNION, MAX_INVESTORS, "investor", names(public))
    companies = checked(firms.entries, seen, UNION, MAX_COMPANIES, "company", names(competitors))
    public, investors, companies = live(public), live(investors), live(companies)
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


def checked(
    picks: list[Pick],
    seen: dict[str, dict],
    countries: set[str],
    limit: int,
    kind: str = "",
    skip: set[str] = frozenset(),
) -> list[Entry]:
    """kept() after reading the picks' own pages and quoting again from them."""
    pages = read(picks)
    return kept(requoted(picks, seen, pages), seen, countries, limit, kind, skip, pages)


def read(picks: list[Pick]) -> dict[str, dict]:
    """The picks' own pages as text; costs no search credits."""
    urls = list(dict.fromkeys(it.url for it in picks if it.url.startswith("http")))
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        texts = list(pool.map(web.opened, urls))
    return {url: {"content": text} for url, page in zip(urls, texts) if page and (text := readable(page))}


def requoted(picks: list[Pick], seen: dict[str, dict], read: dict[str, dict]) -> list[Pick]:
    """Quotes again, from its own page, every pick whose quote stands nowhere."""
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        return list(pool.map(lambda pick: requote(pick, seen, read), picks))


def requote(pick: Pick, seen: dict[str, dict], read: dict[str, dict]) -> Pick:
    if pick.url not in read or proven(pick.quote, pages(pick, seen, read)):
        return pick
    page = read[pick.url]["content"][: web.READ_CHARS]
    task = prompts.REQUOTE_TASK.format(name=pick.name, does=pick.does, page=page)
    quote = llm.complete([{"role": "user", "content": task}], Requote).quote.strip()
    log.info("market path: quoted %r again from its page: %r instead of %r", pick.name, quote, pick.quote)
    return pick.model_copy(update={"quote": quote}) if quote else pick


def live(entries: list[Entry]) -> list[Entry]:
    """The entries whose link answers, linked to their own site where possible."""
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        return [it for it in pool.map(owned, entries) if it]


def owned(entry: Entry) -> Entry | None:
    """Links its own home page, else its quote's page; a programme keeps its page; None if both are dead."""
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


def standing(report: Report) -> Here:
    """The step the project is in, from its facts and a short web search, with the quote that shows it."""
    facts = report.profile.facts if report.profile else []
    task = prompts.STANDING_TASK.format(
        title=report.overview.title,
        subtitle=report.overview.subtitle,
        steps=prompts.STEPS_LISTED,
        facts="\n".join(map(line, facts)) or "none",
    )
    answer, seen = web.research(task, Standing, STANDING_SEARCHES, RESULTS_PER_SEARCH)
    return placed(answer, facts, seen)
