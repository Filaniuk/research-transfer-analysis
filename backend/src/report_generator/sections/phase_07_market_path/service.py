import logging
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import format_result
from report_generator.report.schemas import Report
from report_generator.sections import logos
from report_generator.sections.phase_00_profile.schemas import Fact
from report_generator.sections.phase_07_market_path import prompts
from report_generator.sections.phase_07_market_path.schemas import (
    Bodies,
    Claim,
    Entry,
    Firms,
    Here,
    MarketPath,
    Pick,
    Reached,
    Requote,
    Standing,
    Verdict,
)
from report_generator.sections.phase_07_market_path.utils import (
    PUBLIC,
    UNION,
    acquainted,
    apart,
    incorporated,
    kept,
    names,
    pages,
    placed,
    proven,
    read_pages,
    results,
    supported,
    titled,
)
from report_generator.sections.schemas import Term
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import (
    Source,
    described,
    in_parallel,
    line,
    mixed,
    own_documents,
    separate_pages,
    surroundings,
    within_budget,
)

log = logging.getLogger(__name__)

TOPIC = (
    "validation pilot prototype test trial demonstrator status progress partner industry transfer "
    "Validierung Pilot Prototyp Erprobung Demonstrator Stand Fortschritt Partner Industrie Transfer"
)
SEARCHES = 9
COMPANY_SEARCHES = 12
AGAIN_SEARCHES = 12
STANDING_SEARCHES = 10
RESULTS_PER_SEARCH = 5
MAX_BODIES, MIN_BODIES = 8, 5
MAX_INVESTORS, MIN_INVESTORS = 8, 5
MAX_COMPANIES, MIN_COMPANIES = 12, 8
DOES_WORDS, STATUS_WORDS = 20, 30
PAGE_CHARS = 2500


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
    research = {it.name for it in overview.institutions if not incorporated(it.name)}
    with ThreadPoolExecutor(4) as pool:
        here = pool.submit(standing, context, report)
        bodies = pool.submit(gathered, BODIES, prompts.BODY_FOCUSES, base, {it.name for it in overview.institutions})
        funds = pool.submit(gathered, INVESTORS, prompts.INVESTOR_FOCUSES, base, set())
        firms = pool.submit(gathered, COMPANIES, prompts.COMPANY_FOCUSES, base, names(competitors) | research)
    (public, *terms), (investors, *more), (companies, *others) = bodies.result(), funds.result(), firms.result()
    investors = apart(investors, public)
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
        glossary=[term for found in (*terms, *more, *others) for term in found],
    )
    return tidy(section, overview.title)


class Kind(NamedTuple):
    name: str
    entry: str
    role: str
    task: str
    schema: type[Bodies | Firms]
    countries: set[str]
    most: int
    least: int
    searches: int = SEARCHES
    doubt: str = ""


BODIES = Kind(
    "public",
    "",
    prompts.PUBLIC_ROLE,
    prompts.BODY_TASK,
    Bodies,
    PUBLIC,
    MAX_BODIES,
    MIN_BODIES,
    doubt=prompts.BODY_DOUBT,
)
INVESTORS = Kind(
    "investor", "investor", prompts.INVESTOR_ROLE, prompts.INVESTOR_TASK, Bodies, UNION, MAX_INVESTORS, MIN_INVESTORS
)
COMPANIES = Kind(
    "company",
    "company",
    prompts.COMPANY_ROLE,
    prompts.COMPANY_TASK,
    Firms,
    UNION,
    MAX_COMPANIES,
    MIN_COMPANIES,
    COMPANY_SEARCHES,
    prompts.COMPANY_DOUBT,
)


def gathered(
    kind: Kind, focuses: Sequence[str], base: dict[str, str], skip: set[str]
) -> tuple[list[Entry], list[Term]]:
    """The checked entries of a kind, searched for once more if few pass; ones without an own site only fill up."""
    answers = [researched(kind, focus, kind.searches, base) for focus in focuses]
    picks = mixed([answer.entries for answer, _ in answers])
    seen = web.merged(*(results for _, results in answers))
    terms = [term for answer, _ in answers for term in answer.glossary]
    entries = live(checked(picks, seen, kind, skip, base))
    if len(own := [it for it in entries if it.own]) >= kind.least:
        return own[: kind.most], terms
    log.info("market path: only %d %s entries passed the checks, searching again", len(own), kind.name)
    tried = ", ".join(dict.fromkeys(it.name for it in picks)) or "none"
    answer, seen = researched(kind, "; ".join(focuses), AGAIN_SEARCHES, base | {"tried": tried})
    skip = skip | {it.name.casefold() for it in picks}
    entries += apart(live(checked(answer.entries, seen, kind, skip, base)), entries)
    own = [it for it in entries if it.own]
    entries = [*own, *[it for it in entries if not it.own][: max(0, kind.least - len(own))]]
    if len(entries) < kind.least:
        log.warning("market path: only %d %s entries passed the checks", len(entries), kind.name)
    return entries[: kind.most], [*terms, *answer.glossary]


def researched(kind: Kind, focus: str, searches: int, base: dict[str, str]) -> tuple[Bodies | Firms, dict[str, dict]]:
    """web.research(), with an empty list instead of a failed run if the model fails."""
    try:
        return web.research(kind.task.format(**base, focus=focus), kind.schema, searches, RESULTS_PER_SEARCH)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("market path: a list of %s entries failed (%r), going on without it", kind.name, error)
        return kind.schema.model_construct(entries=[], glossary=[]), {}


def checked(picks: list[Pick], seen: dict[str, dict], kind: Kind, skip: set[str], base: dict[str, str]) -> list[Entry]:
    """kept() after reading the picks' own pages, each described from its source."""
    pages = read_pages(picks)
    picks = in_parallel(lambda pick: requote(pick, seen, pages), picks)
    entries = kept(picks, seen, kind.countries, len(picks), kind.entry, skip, pages)
    sources = [*results(seen), *results(pages)]
    role = kind.role.format(**base)
    texts = {entry.name: pages.get(entry.url, {}).get("content", "")[:PAGE_CHARS] for entry in entries}
    return [
        it for it in in_parallel(lambda it: described_by(sources, texts[it.name], it, role, kind.doubt), entries) if it
    ]


def described_by(sources: list[Source], page: str, entry: Entry, role: str, doubt: str = "") -> Entry | None:
    """The entry described from its quote's passage and its page alone; None if they do not support listing it."""
    around = (surroundings(it.text, entry.quote) for it in sources if it.url == entry.source)
    passage = next(filter(None, around), entry.quote)
    task = prompts.CLAIM_TASK.format(
        name=entry.name, role=role, doubt=doubt, quote=entry.quote, passage=passage, page=page or "(not read)"
    )
    claim = llm.attempt(task, Claim, f"market path: what {entry.name!r} does not checked")
    if claim is None:
        return entry
    if not claim.fits or not claim.does.strip():
        log.info("market path: dropped %r, its source does not support it: %r", entry.name, entry.quote)
        return None
    return entry.model_copy(update={"does": claim.does.strip()})


def requote(pick: Pick, seen: dict[str, dict], read: dict[str, dict]) -> Pick:
    """The pick quoted again from its own page if its quote is not found."""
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
    """The project's current step with its source; without one, the state as section 2 tells it."""
    facts = report.profile.facts if report.profile else []
    mine = own_documents(context, report.profile)
    texts = {document.name: separate_pages([document]) for document in mine}
    if context.project_url and context.project_page:
        texts[context.project_url] = context.project_page
    status, title = report.introduction.status if report.introduction else "", report.overview.title
    task = prompts.STANDING_TASK.format(
        title=title,
        subtitle=report.overview.subtitle,
        steps=prompts.STEPS_LISTED,
        status=status or "unknown",
        facts="\n".join(map(line, facts)) or "none",
        url=context.project_url or "",
        page=context.project_page or "(none)",
        documents=within_budget(mine, TOPIC) or "none",
    )
    try:
        answer, seen = web.research(task, Standing, STANDING_SEARCHES, RESULTS_PER_SEARCH)
        here, objection = agreed(answer, facts, seen, texts, title)
        if not here.stage:
            log.info("market path: asking for the step again, %r was rejected: %s", answer.quote, objection)
            again = prompts.STANDING_AGAIN.format(
                task=task,
                results="\n\n".join(map(format_result, seen.values())) or "none",
                stage=answer.stage,
                quote=answer.quote,
                objection=objection,
            )
            answer = llm.complete([{"role": "user", "content": again}], Standing)
            here, objection = agreed(answer, facts, seen, texts, title)
    except (*llm.FAILED, ValidationError) as error:
        here, objection = Here(), repr(error)
    if not here.stage:
        log.warning("market path: the project is on no step, its state in section 2 is shown instead: %s", objection)
        return Here(status=status)
    return here


def agreed(
    answer: Standing, facts: list[Fact], seen: dict[str, dict], texts: dict[str, str], title: str
) -> tuple[Here, str]:
    """The latest step whose quote stands in a source and a second look agrees, else no step and the objections."""
    objections = []
    for reached in sorted([answer, *answer.others], key=lambda it: -it.stage):
        here, objection = backed_step(reached, facts, seen, texts, title)
        if here.stage:
            return here, ""
        objections.append(objection)
    return Here(), "; ".join(dict.fromkeys(objections))


def backed_step(
    reached: Reached, facts: list[Fact], seen: dict[str, dict], texts: dict[str, str], title: str
) -> tuple[Here, str]:
    """The step if its quote stands in a source and a second look agrees, else no step and the objection."""
    here, passage = placed(reached, facts, seen, texts)
    if not here.stage:
        return here, "the quote is in none of the sources, or it is no full sentence"
    task = prompts.FIT_TASK.format(
        title=title, number=here.stage, steps=prompts.STEPS_LISTED, quote=here.quote, passage=passage
    )
    verdict = llm.complete([{"role": "user", "content": task}], Verdict)
    status = supported(verdict.summary, passage)
    if not verdict.fits or not status:
        log.info("market path: step %d not shown by %r: %s", here.stage, here.quote, verdict.reason)
        return Here(), verdict.reason or "it does not show the step"
    return here.model_copy(update={"status": status}), ""


def tidy(section: MarketPath, title: str) -> MarketPath:
    """Adds logos, fits the texts to their word limits and explains their terms."""
    every: list[Entry] = [*section.bodies, *section.investors, *section.companies]
    mine = [it for it in every if it.own]
    for it, icon in zip(mine, in_parallel(logos.logo, [it.url for it in mine])):
        it.logo = icon
    texts = [(it, "does", DOES_WORDS) for it in every]
    fit([*texts, (section.here, "status", STATUS_WORDS)] if section.here.stage else texts)
    used = " ".join(it.does for it in every)
    called = " ".join(it.name for it in every)
    section.glossary = glossary(section.glossary, used, f"{title} {called}")
    return section
