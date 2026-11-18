import logging
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.report.schemas import Report
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import Bodies, Firms, Here, MarketPath, Standing
from report_generator.sections.phase_07_market_path.utils import PUBLIC, UNION, kept, names, tidy
from report_generator.sections.utils import line

log = logging.getLogger(__name__)

SEARCHES = 16
COMPANY_SEARCHES = 30
RESULTS_PER_SEARCH = 8
MAX_BODIES = 8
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
        (prompts.BODY_TASK.format(**base), Bodies, SEARCHES),
        (prompts.INVESTOR_TASK.format(**base), Bodies, SEARCHES),
        (prompts.COMPANY_TASK.format(**base), Firms, COMPANY_SEARCHES),
    )
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        here = pool.submit(standing, report)
        (bodies, found), (funds, backed), (firms, seen) = pool.map(
            lambda task: web.research(*task, RESULTS_PER_SEARCH), tasks
        )
    public = kept(bodies.entries, found, PUBLIC, MAX_BODIES)
    investors = kept(funds.entries, backed, UNION, MAX_INVESTORS, "investor", names(public))
    companies = kept(firms.entries, seen, UNION, MAX_COMPANIES, "company", names(competitors))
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


def standing(report: Report) -> Here:
    """The step the project is in and the fact that shows it, none if no fact does."""
    facts = report.profile.facts if report.profile else []
    if not facts:
        return Here()
    listed = "\n".join(f"{n}. {line(fact)}" for n, fact in enumerate(facts, 1))
    task = prompts.STANDING_TASK.format(title=report.overview.title, steps=prompts.STEPS_LISTED, facts=listed)
    answer = llm.complete([{"role": "user", "content": task}], Standing)
    if not (1 <= answer.stage <= len(prompts.STEPS) and 1 <= answer.fact <= len(facts)):
        return Here()
    fact = facts[answer.fact - 1]
    return Here(stage=answer.stage, quote=fact.quote, source=fact.source)
