import logging
import re
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator.context.schemas import Context
from report_generator.evidence.service import plain, separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction import prompts
from report_generator.sections.phase_02_introduction.schemas import (
    Introduction,
    Item,
    Listing,
    Output,
    Paper,
    Results,
    Term,
    Verdicts,
)
from report_generator.sections.phase_02_introduction.utils import (
    address,
    candidate,
    ended,
    evidenced,
    first,
    fits,
    grouped,
    linked,
    named_once,
    ours,
    ranked,
    uncited,
    unique,
)
from report_generator.sections.utils import fit, glossary, pieces, sheet

log = logging.getLogger(__name__)

INTRODUCTION_SEARCHES, OUTPUTS_SEARCHES, OUTPUTS_ROUNDS, RESULTS_PER_SEARCH = 10, 30, 4, 8
EXCERPT_CHARS, PARALLEL_READS, CHECK_BATCH, MAX_READ = 1500, 8, 15, 20
MAX_BENEFITS, MAX_LISTS, LIST_CHARS = 4, 3, 8000
LISTS = re.compile(r"/publi(?:cations?|kationen)", re.IGNORECASE)


def build(context: Context, report: Report) -> Introduction:
    """Texts and results in two parallel research calls; every result's page is read."""
    overview, profile = report.overview, report.profile
    material, facts = separate_pages(context.documents), sheet(profile)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "profile": facts,
        "documents": material,
    }
    kpis = ", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none"
    team = ", ".join(person.name for person in [*overview.leads, *overview.researchers]) or "unknown"
    tense = prompts.PAST if ended(overview.period) else prompts.PRESENT
    calls = [
        (
            prompts.INTRODUCTION_TASK.format(**project, kpis=kpis, tense=tense),
            Introduction,
            INTRODUCTION_SEARCHES,
            RESULTS_PER_SEARCH,
        ),
        (
            prompts.OUTPUTS_TASK.format(**project, team=team),
            Results,
            OUTPUTS_SEARCHES,
            RESULTS_PER_SEARCH,
            OUTPUTS_ROUNDS,
        ),
    ]
    with ThreadPoolExecutor(len(calls)) as pool:
        [(introduction, seen), (results, more)] = pool.map(lambda call: web.research(*call), calls)
    material += facts + results_text(seen | more)
    listed = " ".join(f"{fact.value} {fact.quote}" for fact in profile.facts if fact.topic == "outputs").casefold()
    everything = seen | more
    found, lists = listed_publications(everything, overview.title)
    everything |= {url: {**everything[url], "content": text} for url, text in lists.items()}
    introduction.outputs = verified([*results.items, *found], material, overview, everything, listed)
    return tidy(introduction, material, overview.title)


def verified(
    items: list[Item], material: str, overview: Overview, seen: dict[str, dict] | None = None, listed: str = ""
) -> list[Output]:
    """The project's own results, each linked only to its own, read and checked page.
    seen: search results by URL; listed: the fact sheet's outputs."""
    seen, period = seen or {}, overview.period
    for item in items:
        item.url = address(item.url)
    items = first(unique([item for item in items if not (item.planned and ended(period))]), MAX_READ)
    tried = {item.url for item in items if item.url}
    pages = read(list(dict.fromkeys(item.url for item in items if item.url and fits(item, item.url))), seen)
    linked(items, pages)
    missing = [item for item in items if not item.url]
    for item in missing:
        item.url = address(candidate(item, seen, tried))
    pages |= read(list(dict.fromkeys(item.url for item in missing if item.url and item.url not in pages)), seen)
    linked(missing, pages)
    foreign = judged([item for item in items if item.url], pages, overview.title)
    team = [person.name for person in [*overview.leads, *overview.researchers]]
    sources = [material, *(hit["content"] for hit in seen.values()), *pages.values()]
    items = ours([item for item in items if item not in foreign], pages, team, sources, overview.title)
    return grouped(evidenced(items, material, period[3:7] if period else None, listed))


def listed_publications(seen: dict[str, dict], title: str) -> tuple[list[Item], dict[str, str]]:
    """The project's publications on the lists among the search results, read in parts; also the lists' texts."""
    urls = [url for url in seen if LISTS.search(url)][:MAX_LISTS]
    lists = read(urls, seen)
    parts = [(url, part) for url, text in lists.items() for part in pieces(text, LIST_CHARS)]
    with ThreadPoolExecutor(len(parts) or 1) as pool:
        found = [paper for papers in pool.map(lambda part: papers_on(*part, title), parts) for paper in papers]
    log.info("introduction: %d publications on the lists %s", len(found), list(lists))
    return [Item(kind="publications", name=it.title, url=it.url, year=it.year) for it in found], lists


def papers_on(url: str, text: str, title: str) -> list[Paper]:
    """The project's publications on one part of a list; none if the call fails."""
    task = prompts.LISTS_TASK.format(title=title, pages=f"# {url}\n{text}")
    try:
        return llm.complete([{"role": "user", "content": task}], Listing).papers
    except (*llm.FAILED, ValidationError) as error:
        log.warning("introduction: part of the publication list %s not read (%r)", url, error)
        return []


def read(urls: list[str], seen: dict[str, dict]) -> dict[str, str]:
    """Each page's full text, else its search excerpt."""
    with ThreadPoolExecutor(PARALLEL_READS) as pool:
        texts = list(pool.map(web.extract, urls))
    pages = {url: text for url, text in zip(urls, texts) if text}
    return pages | {url: seen[url]["content"] for url in urls if url not in pages and url in seen}


def judged(items: list[Item], pages: dict[str, str], title: str) -> list[Item]:
    """judged_batch() in parallel batches."""
    batches = [items[start : start + CHECK_BATCH] for start in range(0, len(items), CHECK_BATCH)]
    with ThreadPoolExecutor(len(batches) or 1) as pool:
        return [
            item for foreign in pool.map(lambda batch: judged_batch(batch, pages, title), batches) for item in foreign
        ]


def judged_batch(items: list[Item], pages: dict[str, str], title: str) -> list[Item]:
    """The model checks each linked page: no own page, no link; returns results others made."""
    listed = "\n\n".join(
        f"{number}. {item.kind}: {item.name} — {item.url}\n{' '.join(pages[item.url].split())[:EXCERPT_CHARS]}"
        for number, item in enumerate(items, 1)
    )
    task = prompts.CHECK_TASK.format(title=title, results=listed)
    try:
        verdicts = {it.number: it for it in llm.complete([{"role": "user", "content": task}], Verdicts).verdicts}
    except (*llm.FAILED, ValidationError) as error:
        log.warning("introduction: result pages not checked (%r), their links dropped", error)
        verdicts = {}
    foreign = []
    for number, item in enumerate(items, 1):
        verdict = verdicts.get(number)
        if verdict and verdict.by_others:
            log.info("introduction: dropped result %r, %s", item.name, verdict.reason)
            foreign.append(item)
        elif not (verdict and verdict.own_page):
            log.info("introduction: dropped link %s of %r, %s", item.url, item.name, verdict.reason if verdict else "")
            item.url = None
        elif verdict.about.strip() and item.kind != "publications":
            item.about = verdict.about.strip()
    return foreign


def tidy(introduction: Introduction, material: str, title: str = "") -> Introduction:
    """Checks technologies, fits texts to their limits and explains terms; title is never one."""
    introduction.steps = introduction.steps[:6]
    items = [item for output in introduction.outputs for item in output.items]
    named_once(introduction.steps, plain(material), [item.name for item in items])
    if introduction.stakeholders:
        introduction.beneficiaries, introduction.stakeholders = ranked(introduction.stakeholders), None
    for it in introduction.beneficiaries:
        it.benefits = [uncited(benefit) for benefit in it.benefits[:MAX_BENEFITS]]

    logic = introduction.logic
    texts = [
        (introduction, "summary"),
        (introduction, "status"),
        *[(logic, part) for part in ("problem", "approach", "goal")],
    ]
    for owner, name in [*texts, *[(step, "text") for step in introduction.steps]]:
        setattr(owner, name, uncited(getattr(owner, name)))
    fit(
        [
            (introduction, "summary", 30),
            (introduction, "status", 40),
            *[(logic, part, 12) for part in ("problem", "approach", "goal")],
            *[(step, part, words) for step in introduction.steps for part, words in (("title", 4), ("text", 20))],
            *[(it, "group", 5) for it in introduction.beneficiaries],
        ]
    )
    benefits = [(it, number) for it in introduction.beneficiaries for number in range(len(it.benefits))]
    if benefits:
        condensed = llm.condense([(it.benefits[number], 10) for it, number in benefits])
        for (it, number), text in zip(benefits, condensed):
            it.benefits[number] = text
    steps = [part for step in introduction.steps for part in (step.title, step.text)]
    groups = [part for it in introduction.beneficiaries for part in (it.group, *it.benefits)]
    prose = " ".join(
        [introduction.summary, logic.problem, logic.approach, logic.goal, introduction.status, *steps, *groups]
    )
    technologies = " ".join(name for step in introduction.steps for name in step.technologies)
    entries = [*introduction.glossary, *(Term(term=it.name, explanation=it.about) for it in items if it.about)]
    introduction.glossary = glossary(entries, f"{prose} {technologies}", title, prose=prose)
    fit([(entry, "explanation", 12) for entry in introduction.glossary])
    return introduction
