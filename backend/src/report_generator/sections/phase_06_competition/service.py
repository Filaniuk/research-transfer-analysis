import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.evidence.service import plain
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import host
from report_generator.report.schemas import Report
from report_generator.sections import logos
from report_generator.sections.phase_06_competition import prompts
from report_generator.sections.phase_06_competition.schemas import (
    Check,
    Competition,
    Competitor,
    Feature,
    Finding,
    Findings,
    Market,
    Plan,
    Profile,
    Verdicts,
)
from report_generator.sections.phase_06_competition.utils import (
    MAX_PAGES,
    REGIONS,
    about,
    arranged,
    gaps,
    judged,
    located,
    numbered,
    own_pages,
    page_source,
    picked,
    product_page,
    profiled,
    readable,
    regrouped,
    settled,
)
from report_generator.sections.utils import Source, batches, fit, glossary

log = logging.getLogger(__name__)

MARKET_SEARCHES = 20
PROFILE_SEARCHES = 3
RESULTS_PER_SEARCH = 10
ROUNDS = 3
MORE_PAGES = 8
QUERIES_PER_FEATURE = 2
SITE_RESULTS = 5
PAGE_CHARS = 12_000
BATCH_CHARS = 30_000
PROJECT_PASSES = 2
REVIEW_SIZE = 4
WORDS = {"business_model": 3, "headquarters": 4, "offer": 22, "customers": 8}


def build(context: Context, report: Report) -> Competition:
    """The competitors of the core asset from the web, each researched on its own, and which features their product
    pages and the project's documents show; every tick keeps a verbatim, reviewed quote and its source."""
    business, overview = report.business_models, report.overview
    if business is None or business.asset is None:
        log.warning("competition: no core asset to compare, the section is left out")
        return Competition()
    own = [overview.title, *(institution.name for institution in overview.institutions)]
    task = prompts.MARKET_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        asset=f"{business.asset.name}: {business.asset.product} {business.asset.solution}",
        models="\n".join(f"- {category.name}" for category in business.categories) or "unknown",
        own=", ".join(own),
    )
    market, seen = web.research(task, Market, MARKET_SEARCHES, RESULTS_PER_SEARCH)
    features = arranged(market.features)
    if not features:
        log.warning("competition: no features to compare, the section shows the competitors only")
    competitors = picked(market.competitors, seen, own)
    if not competitors:
        log.warning("competition: none of %d competitors kept, the section is left out", len(market.competitors))
        return Competition()
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        project = pool.submit(standing, context, report, features)
        list(pool.map(lambda it: study(it, features, seen), competitors))
        icons = list(pool.map(logos.logo, (it.url for it in competitors)))
    for competitor, icon in zip(competitors, icons):
        competitor.logo = icon
        if not competitor.offer.strip():
            log.warning("competition: dropped competitor %r, its research found no offer to describe", competitor.name)
    competitors = sorted((it for it in competitors if it.offer.strip()), key=lambda it: REGIONS.index(it.region))
    if not competitors:
        return Competition()
    project = project.result()
    regrouped(features, [project, *(it.checks for it in competitors)])
    section = Competition(features=features, competitors=competitors, project=project, glossary=market.glossary)
    return tidy(section, overview.title)


def study(competitor: Competitor, features: list[Feature], seen: dict[str, dict]) -> None:
    """Fills in one competitor: company facts by search, then the evidence of its own website."""
    task = prompts.PROFILE_TASK.format(name=competitor.name, url=competitor.url)
    profile, more = web.research(task, Profile, PROFILE_SEARCHES, RESULTS_PER_SEARCH)
    seen = seen | more
    checks, read, pages = evidence(competitor, features, seen) if features else ([], [], 0)
    profiled(competitor, profile, about(competitor, seen) + plain(" ".join(source.text for source in read)))
    competitor.checks, competitor.pages = checks, pages


def evidence(
    competitor: Competitor, features: list[Feature], seen: dict[str, dict]
) -> tuple[list[Check], list[Source], int]:
    """Reads the competitor's product pages in rounds, each for the features still unclear, until all are clear or
    nothing new is read; returns the checks, the texts read and the number of pages read."""
    listed = readable(web.sitemap_pages(competitor.url) or web.crawled_pages(competitor.url), competitor)
    listed = listed or own_pages(competitor, seen)
    visited: list[str] = []
    read: list[Source] = []
    checks: list[Check] = []
    searches = pages = 0
    for number in range(ROUNDS):
        unclear = gaps(features, checks)
        if not unclear:
            break
        unread = [url for url in listed if url not in visited]
        urls, queries = planned(competitor, features, unclear, visited, unread, first=number == 0)
        visited += urls
        new = [Source(text[:PAGE_CHARS], url) for url, text in web.extract_pages(urls).items()]
        pages += len(new)
        for query in queries:
            results = web.searched(query, SITE_RESULTS, (host(competitor.url),))
            hits = [hit for hit in results if product_page(hit["url"], competitor)]
            new += [Source(f"{hit.get('title', '')}\n{hit['content']}", hit["url"]) for hit in hits]
            listed += [hit["url"] for hit in hits if hit["url"] not in listed]
        searches += len(queries)
        if not new:
            break
        read += new
        parts = batches(new, BATCH_CHARS)
        assessments = in_parallel(lambda batch: assessed(competitor, features, unclear, batch), parts)
        found = [
            check
            for batch, findings in zip(parts, assessments)
            for check in located(findings, batch, len(features))
            if check.feature in unclear
        ]
        checks = settled(checks + review(competitor.name, found, features))
    log.info(
        "competition: %r: %d of %d features clear after %d pages and %d site searches",
        competitor.name,
        len(checks),
        len(features),
        pages,
        searches,
    )
    return checks, read, pages


def planned(
    competitor: Competitor,
    features: list[Feature],
    unclear: list[int],
    visited: list[str],
    unread: list[str],
    first: bool,
) -> tuple[list[str], list[str]]:
    """The pages to read next and the site searches to run, picked by the model for the unclear features; the first
    round reads pages only, the given page among them, and a small site whole."""
    limit = MAX_PAGES if first else MORE_PAGES
    if first and len(unread) <= limit:
        return list(dict.fromkeys([competitor.url, *unread]))[:limit], []
    queries = 0 if first else QUERIES_PER_FEATURE * len(unclear)
    task = prompts.PLAN_TASK.format(
        name=competitor.name,
        pages=limit,
        queries=queries,
        features=numbered(features, unclear),
        read="\n".join(visited) or "none",
        unread="\n".join(unread) or "none",
    )
    plan = llm.complete([{"role": "user", "content": task}], Plan, thinking=False)
    urls = [url for url in dict.fromkeys(plan.urls) if url in unread]
    if first:
        urls = list(dict.fromkeys([competitor.url, *urls]))
    return urls[:limit], [query for query in dict.fromkeys(plan.queries) if query.strip()][:queries]


def assessed(competitor: Competitor, features: list[Feature], unclear: list[int], batch: list[Source]) -> list[Finding]:
    """What the texts show about the unclear features."""
    task = prompts.EVIDENCE_TASK.format(
        name=competitor.name,
        checks=prompts.CHECKS.format(material="texts", name=competitor.name),
        features=numbered(features, unclear),
        texts="\n\n".join(f"[{source.url}]\n{source.text}" for source in batch),
    )
    return llm.complete([{"role": "user", "content": task}], Findings).checks


def standing(context: Context, report: Report, features: list[Feature]) -> list[Check]:
    """What the project's documents show about each feature: read in batches, then again for the unclear ones."""
    sources = [page_source(document, page) for document in context.documents for page in document.pages]
    checks: list[Check] = []
    for _ in range(PROJECT_PASSES):
        unclear = gaps(features, checks)
        if not unclear:
            break
        parts = batches(sources, BATCH_CHARS)
        tasks = [
            prompts.STANDING_TASK.format(
                title=report.overview.title,
                subtitle=report.overview.subtitle,
                checks=prompts.CHECKS.format(material="documents", name="the project"),
                features=numbered(features, unclear),
                documents="\n\n".join(source.text for source in batch),
            )
            for batch in parts
        ]
        replies = in_parallel(lambda task: llm.complete([{"role": "user", "content": task}], Findings).checks, tasks)
        found = [
            check
            for batch, findings in zip(parts, replies)
            for check in located(findings, batch, len(features))
            if check.feature in unclear
        ]
        checks = settled(checks + review("the project", found, features))
    return checks


def review(name: str, checks: list[Check], features: list[Feature]) -> list[Check]:
    """A strict second reading of every quote in its context, a few at a time: a long list gets weak ones through."""

    def judge(group: list[Check]) -> list[Check]:
        claims = "\n".join(
            f"{n}. {features[check.feature - 1].name}: {features[check.feature - 1].meaning}\n"
            f"   Source: {check.url or check.document}\n   {check.context}\n"
            f'   Quote: "{check.quote}"'
            for n, check in enumerate(group, 1)
        )
        task = prompts.JUDGE_TASK.format(name=name, claims=claims)
        return judged(group, llm.complete([{"role": "user", "content": task}], Verdicts).verdicts)

    groups = [checks[start : start + REVIEW_SIZE] for start in range(0, len(checks), REVIEW_SIZE)]
    return [check for upheld in in_parallel(judge, groups) for check in upheld]


def in_parallel[T, R](function: Callable[[T], R], items: list[T]) -> list[R]:
    """function of every item, LLM_WORKERS at a time at most, in the order of the items."""
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        return list(pool.map(function, items))


def tidy(section: Competition, title: str) -> Competition:
    """Fits the texts to their word limits and explains their terms."""
    competitors = section.competitors
    fit(
        [
            *[(it, name, words) for it in competitors for name, words in WORDS.items() if getattr(it, name)],
            *[(feature, "name", 2) for feature in section.features],
        ]
    )
    used = " ".join(
        [
            *(f"{it.business_model} {it.offer} {it.customers}" for it in competitors),
            *(feature.name for feature in section.features),
        ]
    )
    names = " ".join(f"{it.name} {it.headquarters}" for it in competitors)
    section.glossary = glossary(section.glossary, used, f"{title} {names}")
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
