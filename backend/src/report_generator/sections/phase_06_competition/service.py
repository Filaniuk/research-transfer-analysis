import logging
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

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
    Capabilities,
    Check,
    Competition,
    Competitor,
    Feature,
    Finding,
    Findings,
    Lead,
    Market,
    MarketFeatures,
    Plan,
    Profile,
    Verdicts,
)
from report_generator.sections.phase_06_competition.utils import (
    CORE_FEATURES,
    MAX_MARKET_FEATURES,
    MAX_PAGES,
    about,
    arranged,
    confirmed,
    displayed,
    distinct_logos,
    gaps,
    joined,
    judged,
    located,
    numbered,
    own_pages,
    page_source,
    picked,
    product_page,
    profiled,
    ranked,
    readable,
    regrouped,
    settled,
)
from report_generator.sections.utils import Source, batches, fit, glossary, in_parallel

log = logging.getLogger(__name__)

MARKET_SEARCHES = 40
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
    tools = dict.fromkeys(tool for step in report.introduction.steps for tool in step.technologies)
    own = [overview.title, *(institution.name for institution in overview.institutions), *tools]
    asset = f"{business.asset.name}: {business.asset.product} {business.asset.solution}"
    task = prompts.MARKET_TASK.format(
        title=overview.title,
        subtitle=overview.subtitle,
        core=CORE_FEATURES,
        asset=asset,
        steps="\n".join(f"- {step.title}: {step.text}" for step in report.introduction.steps) or "unknown",
        own=", ".join(own),
    )
    market, seen = web.research(task, Market, MARKET_SEARCHES, RESULTS_PER_SEARCH)
    core = arranged([Feature(**it.model_dump()) for it in market.features], CORE_FEATURES)
    if not core:
        log.warning("competition: no features to compare, the section shows the competitors only")
    competitors = picked(market.competitors, seen, own)
    if not competitors:
        log.warning("competition: none of %d competitors kept, the section is left out", len(market.competitors))
        return Competition()
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        leads = list(pool.map(lambda it: discovered(it, seen, core, asset), competitors))
        icons = list(pool.map(logos.logo, (it.url for it in competitors)))
    for competitor, icon in zip(competitors, icons):
        competitor.logo = icon
    pairs = [(it, lead) for it, lead in zip(competitors, leads) if not it.unverified]
    competitors, leads = [it for it, _ in pairs], [lead for _, lead in pairs]
    more = market_features(competitors, leads, core, asset, overview.title) if core and competitors else []
    features = arranged([*core, *more])
    with ThreadPoolExecutor(config.LLM_WORKERS) as pool:
        project = pool.submit(standing, context, report, features, asset)
        list(pool.map(lambda pair: study(pair[0], pair[1], features), zip(competitors, leads)))
    distinct_logos(competitors)
    competitors = displayed(competitors, features)
    if not competitors:
        return Competition()
    project = project.result()
    regrouped(features, [project, *(it.checks for it in competitors)])
    section = Competition(features=features, competitors=competitors, project=project, glossary=market.glossary)
    return tidy(section, overview.title)


def discovered(competitor: Competitor, seen: dict[str, dict], core: list[Feature], asset: str) -> Lead:
    """Profile research, which also confirms an unlisted competitor, then what its offer pages state."""
    task = prompts.PROFILE_TASK.format(name=competitor.name, url=competitor.url, asset=asset)
    profile, more = web.research(task, Profile, PROFILE_SEARCHES, RESULTS_PER_SEARCH)
    seen = seen | more
    competitor.unverified = not confirmed(competitor, more)
    if competitor.unverified or not core:
        return Lead(profile, seen, [], [])
    listed = readable(web.sitemap_pages(competitor.url) or web.crawled_pages(competitor.url), competitor)
    listed = listed or own_pages(competitor, seen)
    urls, _ = planned(competitor, core, gaps(core, []), [], listed, first=True)
    texts = [Source(text[:PAGE_CHARS], url) for url, text in web.extract_pages(urls).items()]
    replies = in_parallel(lambda batch: stated(competitor.name, profile.offer, batch), batches(texts, BATCH_CHARS))
    capabilities = list(dict.fromkeys(name.strip() for reply in replies for name in reply if name.strip()))
    log.debug("competition: %r states %s", competitor.name, capabilities)
    return Lead(profile, seen, listed, capabilities)


def stated(name: str, offer: str, batch: list[Source]) -> list[str]:
    """Capabilities the texts state, without thinking; a failure skips this batch only."""
    task = prompts.CAPABILITIES_TASK.format(name=name, offer=offer, texts=joined(batch))
    try:
        return llm.complete([{"role": "user", "content": task}], Capabilities, thinking=False).capabilities
    except (*llm.FAILED, ValidationError) as error:
        log.warning("competition: capabilities of %r not listed for %d pages (%r)", name, len(batch), error)
        return []


def market_features(
    competitors: list[Competitor], leads: list[Lead], core: list[Feature], asset: str, title: str
) -> list[Feature]:
    """The capabilities the competitors' pages state beyond the core, merged and ranked by how many offer them."""
    lists = "\n".join(
        f"{n}. {it.name}: {'; '.join(lead.capabilities) or 'none'}"
        for n, (it, lead) in enumerate(zip(competitors, leads), 1)
    )
    task = prompts.FEATURES_TASK.format(
        title=title, count=MAX_MARKET_FEATURES, asset=asset, core=numbered(core), lists=lists
    )
    return ranked(llm.complete([{"role": "user", "content": task}], MarketFeatures).features, len(competitors))


def study(competitor: Competitor, lead: Lead, features: list[Feature]) -> None:
    """Fills in one competitor: its company facts, then the evidence of its own website for every feature."""
    checks, read, pages = evidence(competitor, lead.profile.offer, features, lead.listed) if features else ([], [], 0)
    texts = about(competitor, lead.seen) + plain(" ".join(source.text for source in read))
    profiled(competitor, lead.profile, texts)
    competitor.checks, competitor.pages = checks, pages


def evidence(
    competitor: Competitor, offer: str, features: list[Feature], listed: list[str]
) -> tuple[list[Check], list[Source], int]:
    """Reads the listed pages in rounds for the unclear features; returns checks, texts and pages read."""
    listed = list(listed)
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
        assessments = in_parallel(lambda batch: assessed(competitor.name, offer, features, unclear, batch), parts)
        found = [
            check
            for batch, findings in zip(parts, assessments)
            for check in located(findings, batch, len(features))
            if check.feature in unclear
        ]
        checks = settled(checks + review(competitor.name, offer, found, features))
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
    if unlisted := [url for url in plan.urls if url not in unread]:
        log.debug("competition: %r: left out planned pages not in the list: %s", competitor.name, unlisted)
    urls = [url for url in dict.fromkeys(plan.urls) if url in unread]
    if first:
        urls = list(dict.fromkeys([competitor.url, *urls]))
    return urls[:limit], [query for query in dict.fromkeys(plan.queries) if query.strip()][:queries]


def assessed(name: str, offer: str, features: list[Feature], unclear: list[int], batch: list[Source]) -> list[Finding]:
    """What the texts show about the unclear features of the offer."""
    task = prompts.EVIDENCE_TASK.format(
        name=name,
        checks=prompts.CHECKS.format(material="texts", name=name, offer=offer),
        features=numbered(features, unclear),
        texts=joined(batch),
    )
    return llm.complete([{"role": "user", "content": task}], Findings).checks


def standing(context: Context, report: Report, features: list[Feature], asset: str) -> list[Check]:
    """What the project's documents show as done, per feature; a second pass for the unclear ones."""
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
                checks=prompts.CHECKS.format(material="documents", name="the project", offer=asset),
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
        checks = settled(checks + review("the project", asset, found, features))
    return checks


def review(name: str, offer: str, checks: list[Check], features: list[Feature]) -> list[Check]:
    """A strict second reading of every quote in its context, a few at a time: a long list gets weak ones through."""

    def judge(group: list[Check]) -> list[Check]:
        claims = "\n".join(
            f"{n}. {features[check.feature - 1].name}: {features[check.feature - 1].meaning}\n"
            f"   Source: {check.url or check.document}\n   {check.context}\n"
            f'   Quote: "{check.quote}"'
            for n, check in enumerate(group, 1)
        )
        task = prompts.JUDGE_TASK.format(name=name, offer=offer, claims=claims)
        return judged(group, llm.complete([{"role": "user", "content": task}], Verdicts).verdicts)

    groups = [checks[start : start + REVIEW_SIZE] for start in range(0, len(checks), REVIEW_SIZE)]
    return [check for upheld in in_parallel(judge, groups) for check in upheld]


def tidy(section: Competition, title: str) -> Competition:
    """Fits the texts to their word limits and explains their terms."""
    competitors = section.competitors
    fit(
        [
            *[(it, name, words) for it in competitors for name, words in WORDS.items() if getattr(it, name)],
            *[(feature, "name", 2) for feature in section.features],
            *[(feature, "meaning", 10) for feature in section.features],
        ]
    )
    used = " ".join(
        [
            *(f"{it.business_model} {it.offer} {it.customers}" for it in competitors),
            *(f"{feature.name} {feature.meaning}" for feature in section.features),
        ]
    )
    names = " ".join(f"{it.name} {it.headquarters}" for it in competitors)
    section.glossary = glossary(section.glossary, used, f"{title} {names}")
    fit([(entry, "explanation", 12) for entry in section.glossary])
    return section
