import logging
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator import config
from report_generator.context.schemas import Context
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import format_result
from report_generator.report.schemas import Report
from report_generator.sections import logos
from report_generator.sections.phase_06_competition import prompts
from report_generator.sections.phase_06_competition.schemas import (
    Candidate,
    Capabilities,
    Check,
    Competition,
    Competitor,
    Description,
    Feature,
    Findings,
    Lead,
    Market,
    MarketFeatures,
    Overlaps,
    Plan,
    Profile,
    Rivals,
    Scouted,
)
from report_generator.sections.phase_06_competition.utils import (
    CORE_FEATURES,
    MARKET_CANDIDATES,
    MAX_PAGES,
    MIN_MARKET_FEATURES,
    MIN_TICKS,
    NEW_FEATURE,
    about,
    apart,
    arranged,
    confirmed,
    displayed,
    distinct_logos,
    echoes,
    joined,
    known,
    located,
    makers,
    numbered,
    own_pages,
    own_sites,
    page_source,
    picked,
    profiled,
    questions,
    ranked,
    readable,
    regrouped,
    rehomed,
    related,
    settled,
    shared,
    ticked,
    unsolved,
    widened,
    written,
)
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import (
    Source,
    batches,
    described,
    in_parallel,
    mixed,
    own_documents,
    plain,
    separate_pages,
    within_budget,
)

log = logging.getLogger(__name__)

TOPIC = (
    "competitor competition market product comparison compared alternative existing solution commercial vendor "
    "Wettbewerb Wettbewerber Markt Produkt Vergleich verglichen Alternative bestehende Lösung kommerziell Anbieter"
)
MARKET_SEARCHES = 20
SCOUT_SEARCHES = 10
PROFILE_SEARCHES = 4
PROJECT_SEARCHES = 12
RESULTS_PER_SEARCH = 10
PAGE_CHARS = 20_000
BATCH_CHARS = 40_000
TEMPERATURE = config.COMPETITOR_TEMPERATURE
CHECK_TEMPERATURE = 0.3
SHOWN = 10
WORDS = {"business_model": 3, "headquarters": 4, "offer": 22, "customers": 8}


def build(context: Context, report: Report) -> Competition:
    """Finds the competitors and which features they and the project show."""
    business, overview = report.business_models, report.overview
    if business is None or business.asset is None:
        log.warning("competition: no core asset to compare, the section is left out")
        return Competition()
    concept = report.profile.concept if report.profile else None
    built_on = concept.tools if concept else []
    tools = dict.fromkeys([*built_on, *(tool for step in report.introduction.steps for tool in step.technologies)])
    own = [overview.title, *(institution.name for institution in overview.institutions), *tools]
    asset = f"{business.asset.name}: {business.asset.product} {business.asset.solution}"
    base = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "asset": asset,
        "concept": described(concept),
        "own": ", ".join(own),
    }
    task = prompts.MARKET_TASK.format(
        **base,
        named=", ".join(rivals(context)) or "none",
        core=CORE_FEATURES,
        steps="\n".join(f"- {step.title}: {step.text}" for step in report.introduction.steps) or "unknown",
    )
    with ThreadPoolExecutor(len(prompts.FOCUSES)) as pool:
        scouts = [pool.submit(scouted, focus, base) for focus in prompts.FOCUSES]
        market, seen = web.research(task, Market, MARKET_SEARCHES, RESULTS_PER_SEARCH, temperature=TEMPERATURE)
        found = [(market.competitors, seen), *(it.result() for it in scouts)]
    names = ", ".join(dict.fromkeys(it.name for candidates, _ in found for it in candidates))
    found.append(scouted(prompts.ALTERNATIVES, base, names))
    candidates = mixed([it for it, _ in found])
    seen = {url: hit for _, results in found for url, hit in results.items()}
    core = arranged([Feature(**it.model_dump()) for it in market.features], CORE_FEATURES)
    if not core:
        log.warning("competition: no features to compare, the section shows the competitors only")
    competitors = picked(candidates, seen, own)
    if not competitors:
        log.warning("competition: none of %d competitors kept, the section is left out", len(candidates))
        return Competition()
    institutes = makers(overview)
    leads = in_parallel(lambda it: discovered(it, seen, core, asset, institutes), competitors)
    icons = in_parallel(lambda it: "" if shared(it.url) else logos.logo(it.url), competitors)
    for competitor, icon in zip(competitors, icons):
        competitor.logo = icon
    pairs: list[tuple[Competitor, Lead]] = []
    for it, lead in zip(competitors, leads):
        if not it.unverified and not known(it, [kept for kept, _ in pairs]):
            pairs.append((it, lead))
    competitors, leads = [it for it, _ in pairs], [lead for _, lead in pairs]
    features = compared(competitors, leads, core, asset, overview.title) if core and competitors else core
    features = arranged(features)
    with ThreadPoolExecutor(1) as pool:
        project = pool.submit(standing, context, report, features, asset)
        in_parallel(lambda pair: study(*pair, features), zip(competitors, leads))
    project = project.result()
    competitors = apart(competitors, own_sites(project, context.project_url))
    distinct_logos(competitors)
    competitors = displayed(ticked(competitors) if features else competitors, SHOWN)
    if not competitors:
        return Competition()
    regrouped(features, [project, *(it.checks for it in competitors)])
    competitors = sorted(ticked(competitors) or competitors, key=lambda it: -len(it.checks))
    section = Competition(features=features, competitors=competitors, project=project, glossary=market.glossary)
    return tidy(section, overview.title)


def rivals(context: Context) -> list[str]:
    """The competitors the project's documents name."""
    documents = separate_pages(context.documents)
    task = prompts.RIVALS_TASK.format(documents=within_budget(context.documents, TOPIC))
    failure = "competition: the competitors the documents name not read"
    answer = llm.attempt(task, Rivals, failure, thinking=False, temperature=TEMPERATURE)
    return written(answer.names, documents) if answer else []


def scouted(focus: str, base: dict[str, str], found: str = "none") -> tuple[list[Candidate], dict[str, dict]]:
    """The competitors a search for one kind of offer finds; none if it fails."""
    task = prompts.SCOUT_TASK.format(**base, focus=focus, found=found or "none")
    try:
        answer, seen = web.research(task, Scouted, SCOUT_SEARCHES, RESULTS_PER_SEARCH, temperature=TEMPERATURE)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("competition: the search for %.40s... failed (%r), going on without it", focus, error)
        return [], {}
    log.info("competition: the search for %.40s... found %s", focus, [it.name for it in answer.competitors])
    if answer.competitors or not seen:
        return answer.competitors, seen
    again = prompts.SCOUT_AGAIN.format(task=task, results="\n\n".join(map(format_result, seen.values())))
    failure = f"competition: the search for {focus:.40}... not asked again"
    answer = llm.attempt(again, Scouted, failure, temperature=TEMPERATURE) or answer
    log.info("competition: asked again, the results name %s", [it.name for it in answer.competitors])
    return answer.competitors, seen


def discovered(
    competitor: Competitor, seen: dict[str, dict], core: list[Feature], asset: str, institutes: list[str]
) -> Lead:
    """Researches a competitor's profile, then what its offer pages state."""
    listed_makers = "\n".join(f"{n}. {name}" for n, name in enumerate(institutes, 1)) or "none"
    task = prompts.PROFILE_TASK.format(name=competitor.name, url=competitor.url, asset=asset, makers=listed_makers)
    try:
        profile, more = web.research(task, Profile, PROFILE_SEARCHES, RESULTS_PER_SEARCH)
    except (*llm.FAILED, ValidationError) as error:
        log.warning("competition: no profile of %r (%r)", competitor.name, error)
        profile, more = Profile.model_construct(offer="", customers=""), {}
    if echoes(profile.offer, asset):
        log.info("competition: %r described like the project itself, left out: %r", competitor.name, profile.offer)
        profile.offer = ""
    seen = seen | more
    rehomed(competitor, profile.site, more)
    competitor.unverified = not confirmed(competitor, more) or related(competitor, profile, institutes, seen)
    if competitor.unverified or not core:
        return Lead(profile, seen, [], [])
    listed = []
    if not shared(competitor.url):
        listed = readable(web.sitemap_pages(competitor.url) or web.crawled_pages(competitor.url), competitor)
    listed = listed or own_pages(competitor, seen)
    urls = planned(competitor, core, listed)
    texts = [Source(text[:PAGE_CHARS], url) for url, text in web.extract_pages(urls).items()]
    replies = in_parallel(
        lambda batch: stated(competitor.name, profile.offer or competitor.name, batch), batches(texts, BATCH_CHARS)
    )
    capabilities = list(dict.fromkeys(name.strip() for reply in replies for name in reply if name.strip()))
    log.debug("competition: %r states %s", competitor.name, capabilities)
    return Lead(profile, seen, listed, capabilities)


def stated(name: str, offer: str, batch: list[Source]) -> list[str]:
    """The capabilities the texts state; none if the call fails."""
    task = prompts.CAPABILITIES_TASK.format(name=name, offer=offer, texts=joined(batch))
    failure = f"competition: capabilities of {name!r} not listed for {len(batch)} pages"
    answer = llm.attempt(task, Capabilities, failure, thinking=False, temperature=TEMPERATURE)
    return answer.capabilities if answer else []


def compared(
    competitors: list[Competitor], leads: list[Lead], core: list[Feature], asset: str, title: str
) -> list[Feature]:
    """The core features, then the competitors' capabilities beyond them, most common first."""
    lists = "\n".join(
        f"{n}. {it.name}: {'; '.join(lead.capabilities) or 'none'}"
        for n, (it, lead) in enumerate(zip(competitors, leads), 1)
    )
    task = prompts.FEATURES_TASK.format(
        title=title, count=MARKET_CANDIDATES, asset=asset, core=numbered(core), lists=lists
    )
    reply = llm.complete(
        [{"role": "user", "content": task}], MarketFeatures, thinking=False, temperature=CHECK_TEMPERATURE
    )
    widened(core, reply.core)
    return distinct(core, ranked(reply.features, len(competitors)))


def distinct(core: list[Feature], more: list[Feature]) -> list[Feature]:
    """The features that repeat no earlier one; the main job and what is new always stay."""
    first, rows = NEW_FEATURE + 1, [*core, *more]
    task = prompts.OVERLAP_TASK.format(first=first, rows=numbered(rows))
    failure = "competition: the features not checked for repeats"
    answer = llm.attempt(task, Overlaps, failure, temperature=CHECK_TEMPERATURE)
    if answer is None:
        return rows
    repeated = [rows[n - 1] for n in answer.repeats if first <= n <= len(rows)]
    log.info("competition: features that repeat another: %s", [it.name for it in repeated])
    kept = [it for it in more if it not in repeated]
    return [*(it for it in core if it not in repeated), *(kept if len(kept) >= MIN_MARKET_FEATURES else more)]


def study(competitor: Competitor, lead: Lead, features: list[Feature]) -> None:
    """Fills in one competitor's facts and features."""
    offer = lead.profile.offer or competitor.name
    checks, read = evidence(competitor, offer, features, lead.listed) if features else ([], [])
    texts = about(competitor, lead.seen) + plain(" ".join(source.text for source in read))
    profiled(competitor, lead.profile, texts)
    competitor.checks, competitor.pages = checks, len(read)
    if len(checks) >= MIN_TICKS:
        presented(competitor, read)


def presented(competitor: Competitor, read: list[Source]) -> None:
    """Describes the competitor from its own pages alone; its profile stays where they say nothing."""
    task = prompts.DESCRIBE_TASK.format(
        name=competitor.name,
        passages="\n".join(f"- {check.quote}" for check in competitor.checks),
        texts=joined(read)[:BATCH_CHARS],
    )
    failure = f"competition: {competitor.name!r} not described from its pages"
    reply = llm.attempt(task, Description, failure, temperature=CHECK_TEMPERATURE)
    if reply is None:
        return
    competitor.offer = reply.offer.strip() or competitor.offer
    competitor.customers = reply.customers.strip() or competitor.customers
    competitor.business_model = reply.business_model.strip() or competitor.business_model
    if plain(reply.unfinished) in plain(joined(read)):
        competitor.unfinished = reply.unfinished


def evidence(
    competitor: Competitor, offer: str, features: list[Feature], listed: list[str]
) -> tuple[list[Check], list[Source]]:
    """Reads the competitor's pages and checks every feature against them."""
    urls = planned(competitor, features, listed)
    read = [Source(text[:PAGE_CHARS], url) for url, text in web.extract_pages(urls).items()]
    checks = assessed(competitor.name, offer, features, read) if read else []
    counts = (len(checks), len(features), len(read))
    log.info("competition: %r: %d of %d features clear after %d pages", competitor.name, *counts)
    return checks, read


def planned(competitor: Competitor, features: list[Feature], listed: list[str]) -> list[str]:
    """The pages to read, the given page first."""
    if len(listed) <= MAX_PAGES:
        return list(dict.fromkeys([competitor.url, *listed]))[:MAX_PAGES]
    task = prompts.PLAN_TASK.format(
        name=competitor.name, pages=MAX_PAGES, features=numbered(features), listed="\n".join(listed)
    )
    failure = f"competition: {competitor.name!r}: no reading plan, its first pages are read"
    plan = llm.attempt(task, Plan, failure, thinking=False, temperature=TEMPERATURE) or Plan(urls=listed)
    if unlisted := [url for url in plan.urls if url not in listed]:
        log.debug("competition: %r: left out planned pages not in the list: %s", competitor.name, unlisted)
    urls = [url for url in plan.urls if url in listed]
    return list(dict.fromkeys([competitor.url, *urls]))[:MAX_PAGES]


def assessed(name: str, offer: str, features: list[Feature], batch: list[Source]) -> list[Check]:
    """What the texts show about the features of the offer."""
    task = prompts.EVIDENCE_TASK.format(
        name=name,
        checks=prompts.CHECKS.format(material="texts", name=name, offer=offer),
        features=questions(features, name),
        texts=joined(batch),
    )
    return proved(task, batch, features)


def proved(task: str, sources: list[Source], features: list[Feature]) -> list[Check]:
    """The features the sources show; asks once more where a yes has no quote of its own."""
    messages = [{"role": "user", "content": task}]
    failure = f"competition: {len(sources)} texts not checked"
    reply = llm.attempt(messages, Findings, failure, temperature=CHECK_TEMPERATURE)
    if reply is None:
        return []
    checks = settled(located(reply.checks, sources, features))
    claimed = {it.feature for it in reply.checks if it.offered and 1 <= it.feature <= len(features)}
    missing = sorted(claimed - {check.feature for check in checks})
    if not missing:
        return checks
    again = prompts.QUOTES_AGAIN.format(numbers=", ".join(map(str, missing)))
    messages += [{"role": "assistant", "content": reply.model_dump_json()}, {"role": "user", "content": again}]
    failure = f"competition: {len(missing)} missing quotes not asked again"
    reply = llm.attempt(messages, Findings, failure, temperature=CHECK_TEMPERATURE)
    if reply is None:
        return checks
    found = located([it for it in reply.checks if it.feature in missing], sources, features)
    log.info("competition: asked again for %d missing quotes, %d found", len(missing), len(found))
    return settled([*checks, *found])


def standing(context: Context, report: Report, features: list[Feature], asset: str) -> list[Check]:
    """Which features the project's own documents and web pages show."""
    mine = own_documents(context, report.profile)
    sources = [page_source(document, page) for document in mine for page in document.pages]
    parts = batches(sources, BATCH_CHARS) if features else []
    tasks = [
        prompts.STANDING_TASK.format(
            title=report.overview.title,
            subtitle=report.overview.subtitle,
            checks=prompts.CHECKS.format(material="documents", name="the project", offer=asset),
            features=questions(features, "the project"),
            open=unsolved(report.problems),
            documents="\n\n".join(source.text for source in batch),
        )
        for batch in parts
    ]
    with ThreadPoolExecutor(1) as pool:
        online = pool.submit(project_pages, report, features, asset) if features else None
        replies = in_parallel(lambda pair: proved(pair[0], pair[1], features), list(zip(tasks, parts)))
    found = [check for checks in replies for check in checks]
    return settled([*found, *(online.result() if online else [])])


def project_pages(report: Report, features: list[Feature], asset: str) -> list[Check]:
    """Which features the project's web pages show; none if the search fails."""
    task = prompts.PROJECT_PAGES_TASK.format(
        title=report.overview.title,
        subtitle=report.overview.subtitle,
        checks=prompts.CHECKS.format(material="pages", name="the project", offer=asset),
        features=questions(features, "the project"),
        open=unsolved(report.problems),
    )
    try:
        findings, seen = web.research(
            task, Findings, PROJECT_SEARCHES, RESULTS_PER_SEARCH, temperature=CHECK_TEMPERATURE
        )
    except (*llm.FAILED, ValidationError) as error:
        log.warning("competition: the project's web pages not read (%r)", error)
        return []
    sources = [Source(f"{hit.get('title', '')}\n{hit['content']}", url) for url, hit in seen.items()]
    return located(findings.checks, sources, features)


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
    return section
