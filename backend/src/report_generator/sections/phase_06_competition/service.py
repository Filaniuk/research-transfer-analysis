import logging
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.evidence.service import plain
from report_generator.llm import service as llm
from report_generator.llm import web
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
    joined,
    judged,
    located,
    numbered,
    own_pages,
    page_source,
    picked,
    profiled,
    ranked,
    readable,
    regrouped,
    settled,
)
from report_generator.sections.utils import Source, batches, fit, glossary, in_parallel

log = logging.getLogger(__name__)

MARKET_SEARCHES = 50
PROFILE_SEARCHES = 6
RESULTS_PER_SEARCH = 10
PAGE_CHARS = 12_000
BATCH_CHARS = 30_000
SHOWN = 6
REVIEW_SIZE = 4
WORDS = {"business_model": 3, "headquarters": 4, "offer": 22, "customers": 8}


def build(context: Context, report: Report) -> Competition:
    """The competitors of the core asset from the web, each researched on its own, and which features their product
    pages and the project's documents show; every tick keeps a verbatim quote and its source."""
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
    competitors = displayed(competitors, SHOWN)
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
    urls = planned(competitor, core, listed)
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
    # Its thinking runs past the reply limit on long capability lists
    found = llm.complete([{"role": "user", "content": task}], MarketFeatures, thinking=False).features
    return ranked(found, len(competitors))


def study(competitor: Competitor, lead: Lead, features: list[Feature]) -> None:
    """Fills in one competitor: its company facts, then the evidence of its own website for every feature."""
    checks, read, pages = evidence(competitor, lead.profile.offer, features, lead.listed) if features else ([], [], 0)
    texts = about(competitor, lead.seen) + plain(" ".join(source.text for source in read))
    profiled(competitor, lead.profile, texts)
    competitor.checks, competitor.pages = checks, pages


def evidence(
    competitor: Competitor, offer: str, features: list[Feature], listed: list[str]
) -> tuple[list[Check], list[Source], int]:
    """Reads the planned pages once for every feature, then reviews the quotes; returns checks, texts and pages read."""
    urls = planned(competitor, features, listed)
    read = [Source(text[:PAGE_CHARS], url) for url, text in web.extract_pages(urls).items()]
    parts = batches(read, BATCH_CHARS)
    assessments = in_parallel(lambda batch: assessed(competitor.name, offer, features, batch), parts)
    found = [check for batch, findings in zip(parts, assessments) for check in located(findings, batch, len(features))]
    checks = settled(review(competitor.name, offer, found, features))
    log.info(
        "competition: %r: %d of %d features clear after %d pages",
        competitor.name,
        len(checks),
        len(features),
        len(read),
    )
    return checks, read, len(read)


def planned(competitor: Competitor, features: list[Feature], listed: list[str]) -> list[str]:
    """The pages to read, the given page first: a small site whole, else those the model picks for the features."""
    if len(listed) <= MAX_PAGES:
        return list(dict.fromkeys([competitor.url, *listed]))[:MAX_PAGES]
    task = prompts.PLAN_TASK.format(
        name=competitor.name, pages=MAX_PAGES, features=numbered(features), listed="\n".join(listed)
    )
    plan = llm.complete([{"role": "user", "content": task}], Plan, thinking=False)
    if unlisted := [url for url in plan.urls if url not in listed]:
        log.debug("competition: %r: left out planned pages not in the list: %s", competitor.name, unlisted)
    urls = [url for url in plan.urls if url in listed]
    return list(dict.fromkeys([competitor.url, *urls]))[:MAX_PAGES]


def assessed(name: str, offer: str, features: list[Feature], batch: list[Source]) -> list[Finding]:
    """What the texts show about the features of the offer."""
    task = prompts.EVIDENCE_TASK.format(
        name=name,
        checks=prompts.CHECKS.format(material="texts", name=name, offer=offer),
        features=numbered(features),
        texts=joined(batch),
    )
    return llm.complete([{"role": "user", "content": task}], Findings).checks


def standing(context: Context, report: Report, features: list[Feature], asset: str) -> list[Check]:
    """What the project's documents show as done, per feature, reviewed."""
    sources = [page_source(document, page) for document in context.documents for page in document.pages]
    parts = batches(sources, BATCH_CHARS) if features else []
    tasks = [
        prompts.STANDING_TASK.format(
            title=report.overview.title,
            subtitle=report.overview.subtitle,
            checks=prompts.CHECKS.format(material="documents", name="the project", offer=asset),
            features=numbered(features),
            documents="\n\n".join(source.text for source in batch),
        )
        for batch in parts
    ]
    replies = in_parallel(lambda task: llm.complete([{"role": "user", "content": task}], Findings).checks, tasks)
    found = [check for batch, findings in zip(parts, replies) for check in located(findings, batch, len(features))]
    return settled(review("the project", asset, found, features))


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
