import logging
import re
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from report_generator.context.schemas import Context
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
    Owned,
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
    passage,
    ranked,
    uncited,
    unique,
    written,
)
from report_generator.sections.utils import (
    fit,
    glossary,
    own_documents,
    pieces,
    plain,
    separate_pages,
    sheet,
    within_budget,
)

log = logging.getLogger(__name__)

TOPIC = (
    "problem goal objective approach method result publication paper dataset software prototype demonstrator benefit "
    "Problem Ziel Ansatz Methode Ergebnis Veröffentlichung Publikation Datensatz Software Prototyp Demonstrator Nutzen"
)
INTRODUCTION_SEARCHES, OUTPUTS_SEARCHES, OUTPUTS_ROUNDS, RESULTS_PER_SEARCH = 10, 20, 4, 8
EXCERPT_CHARS, PARALLEL_READS, CHECK_BATCH, MAX_READ = 1500, 8, 15, 20
MAX_BENEFITS, MAX_LISTS, LIST_CHARS, OWNED_READINGS = 4, 4, 8000, 2
LISTS = re.compile(r"/publi(?:cations?|kationen)", re.IGNORECASE)


def build(context: Context, report: Report) -> Introduction:
    """Finds the project's texts and results on the web and checks their pages."""
    overview, profile = report.overview, report.profile
    material, facts = separate_pages(context.documents), sheet(profile)
    budgeted = within_budget(own_documents(context, profile), TOPIC)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "profile": facts,
        "documents": budgeted,
    }
    kpis = ", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none"
    team = ", ".join(person.name for person in [*overview.leads, *overview.researchers]) or "unknown"
    tense = prompts.PAST if ended(overview.period) else prompts.PRESENT
    # one search per group: one for all ran past the reply limit
    outputs = [
        (
            prompts.OUTPUTS_TASK.format(**project, team=team, focus=focus),
            Results,
            OUTPUTS_SEARCHES,
            RESULTS_PER_SEARCH,
            OUTPUTS_ROUNDS,
        )
        for focus in (prompts.PUBLICATIONS, prompts.OTHERS)
    ]
    introducing = (
        prompts.INTRODUCTION_TASK.format(**project, kpis=kpis, tense=tense),
        Introduction,
        INTRODUCTION_SEARCHES,
        RESULTS_PER_SEARCH,
    )
    calls = [introducing, *outputs]
    with ThreadPoolExecutor(len(calls) + 1) as pool:
        owned = pool.submit(documented, budgeted, team, overview.title)
        [(introduction, seen), *found_outputs] = pool.map(lambda call: web.research(*call), calls)
    more = {url: hit for _, results in found_outputs for url, hit in results.items()}
    material += facts + results_text(seen | more)
    everything = seen | more
    found, lists = listed_publications(everything, overview.title)
    everything |= {url: {**everything[url], "content": text} for url, text in lists.items()}
    items = [*owned.result(), *(item for results, _ in found_outputs for item in results.items), *found]
    introduction.outputs = verified(items, "\n".join([material, *lists.values()]), overview, everything)
    return tidy(introduction, material, overview.title)


def documented(documents: str, team: str, title: str) -> list[Item]:
    """The project's own results from its documents, read several times and merged."""
    task = prompts.OWNED_TASK.format(title=title, team=team, documents=documents)
    with ThreadPoolExecutor(OWNED_READINGS) as pool:
        readings = list(pool.map(lambda _: owned_once(task), range(OWNED_READINGS)))
    return written([item for items in readings for item in items], documents)


def owned_once(task: str) -> list[Item]:
    """One reading of the documents' own results; none if the call fails."""
    try:
        return llm.complete([{"role": "user", "content": task}], Owned).items
    except (*llm.FAILED, ValidationError) as error:
        log.warning("introduction: the documents' own results not read (%r)", error)
        return []


def verified(items: list[Item], material: str, overview: Overview, seen: dict[str, dict] | None = None) -> list[Output]:
    """The project's own results, checked and linked to their own pages."""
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
    candidates = [*(item for item in items if item.url), *(item for item in items if not item.url)]
    foreign = judged(candidates, pages, overview.title, material)
    items = [item for item in items if item not in foreign]
    return grouped(evidenced(items, material, period[3:7] if period else None, overview.title))


def read(urls: list[str], seen: dict[str, dict]) -> dict[str, str]:
    """Reads each page, with its search result in front."""
    with ThreadPoolExecutor(PARALLEL_READS) as pool:
        texts = list(pool.map(web.extract, urls))
    found = {url: f"{seen[url].get('title', '')}\n{seen[url]['content']}" for url in urls if url in seen}
    return {
        url: "\n".join(filter(None, [found.get(url), text])) for url, text in zip(urls, texts) if text or url in found
    }


def listed_publications(seen: dict[str, dict], title: str) -> tuple[list[Item], dict[str, str]]:
    """The project's publications from the publication lists that name it."""
    found = [url for url in seen if LISTS.search(url)]
    urls = [url for url in found if title.casefold() in f"{url} {seen[url].get('content', '')}".casefold()][:MAX_LISTS]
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


def judged(items: list[Item], pages: dict[str, str], title: str, material: str) -> list[Item]:
    """Checks the results in parallel batches."""
    batches = [items[start : start + CHECK_BATCH] for start in range(0, len(items), CHECK_BATCH)]
    with ThreadPoolExecutor(len(batches) or 1) as pool:
        return [
            item
            for foreign in pool.map(lambda batch: judged_batch(batch, pages, title, material), batches)
            for item in foreign
        ]


def judged_batch(items: list[Item], pages: dict[str, str], title: str, material: str) -> list[Item]:
    """Has the model check each result against its page or passage."""
    listed = "\n\n".join(
        f"{number}. {item.kind}: {item.name} — {item.url or 'no page'}\n"
        f"{' '.join((pages[item.url] if item.url else passage(material, item.name)).split())[:EXCERPT_CHARS]}"
        for number, item in enumerate(items, 1)
    )
    task = prompts.CHECK_TASK.format(title=title, results=listed)
    try:
        verdicts = {it.number: it for it in llm.complete([{"role": "user", "content": task}], Verdicts).verdicts}
    except (*llm.FAILED, ValidationError) as error:
        log.warning("introduction: results not checked (%r), their links dropped", error)
        verdicts = {}
    foreign = []
    for number, item in enumerate(items, 1):
        verdict = verdicts.get(number)
        if verdict and (verdict.by_others or not verdict.ours) and not item.documented:
            log.info("introduction: dropped result %r, %s", item.name, verdict.reason)
            foreign.append(item)
        elif item.url and not (verdict and verdict.own_page):
            log.info("introduction: dropped link %s of %r, %s", item.url, item.name, verdict.reason if verdict else "")
            item.url = None
        elif item.url and verdict.about.strip() and item.kind != "publications":
            item.about = verdict.about.strip()
    return foreign


def tidy(introduction: Introduction, material: str, title: str = "") -> Introduction:
    """Checks technologies, fits texts to their limits and explains terms."""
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
