import logging
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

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
    State,
    Verdict,
    Verdicts,
)
from report_generator.sections.phase_02_introduction.utils import (
    RESULTS_PER_SEARCH,
    branch,
    candidate,
    completed,
    credited,
    evidenced,
    excerpt,
    first,
    fits,
    funding_codes,
    grouped,
    linked,
    named_once,
    once,
    own_links,
    ranked,
    rejected,
    sought,
    tied,
    uncited,
    unique,
    written,
)
from report_generator.sections.schemas import Term
from report_generator.sections.service import fit, glossary
from report_generator.sections.utils import (
    address,
    described,
    ended,
    in_parallel,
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
INTRODUCTION_SEARCHES, OUTPUTS_SEARCHES, OUTPUTS_ROUNDS = 10, 20, 4
CHECK_BATCH, CHECK_ROUNDS, MAX_READ = 15, 2, 20
MAX_BENEFITS, MAX_LISTS, MAX_HOMES, LIST_CHARS, OWNED_READINGS = 4, 4, 8, 8000, 2
# '/publication/4151_Title' is one paper, no list
LISTS = re.compile(r"/publi(?:cations?|kationen)(?!/\d)", re.IGNORECASE)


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
    everything = web.merged(seen, *(results for _, results in found_outputs))
    material += facts + results_text(everything)
    about = (
        f"{overview.title}: {overview.subtitle}, duration {overview.period or 'unknown'}\n{described(profile.concept)}"
    )
    homes = [person.page for person in [*overview.leads, *overview.researchers] if person.page]
    found, others, lists = listed_publications(everything, overview.title, about, homes, funding_codes(profile.facts))
    everything |= {url: {"title": "", **everything.get(url, {}), "content": text} for url, text in lists.items()}
    searched = tied([item for results, _ in found_outputs for item in results.items], budgeted, overview, others)
    items = [*owned.result(), *searched, *found]
    pages = [url for url in (context.project_url, *(it.name for it in context.documents)) if url]
    links = own_links([url for url in dict.fromkeys(pages) if url.startswith("http")])
    introduction.outputs = verified(items, "\n".join([material, *lists.values()]), overview, everything, about, links)
    introduction.status = current(introduction, project, tense)
    return tidy(introduction, material, overview.title)


def current(introduction: Introduction, project: dict[str, str], tense: str) -> str:
    """The project's state written again with its checked results; the draft if that fails."""
    results = "\n".join(
        f"- {output.kind}: {item.name}" + (f" ({item.about})" if item.about else "") + (", planned" * item.planned)
        for output in introduction.outputs
        for item in output.items
    )
    task = prompts.STATUS_TASK.format(**project, tense=tense, draft=introduction.status, results=results or "none")
    answer = llm.attempt(task, State, "introduction: the state not written again with the results")
    return answer and answer.sentences.strip() or introduction.status


def documented(documents: str, team: str, title: str) -> list[Item]:
    """The project's own results from its documents, read several times and merged."""
    task = prompts.OWNED_TASK.format(title=title, team=team, documents=documents)
    failure = "introduction: the documents' own results not read"
    readings = in_parallel(lambda _: llm.attempt(task, Owned, failure), range(OWNED_READINGS))
    return written([item for reading in readings if reading for item in reading.items], documents)


def verified(
    items: list[Item],
    material: str,
    overview: Overview,
    seen: dict[str, dict] | None = None,
    about: str = "",
    links: dict[str, str] | None = None,
) -> list[Output]:
    """The project's own results, checked and linked to their own pages."""
    seen, period, links = seen or {}, overview.period, links or {}
    for item in items:
        item.url = address(item.url)
        item.name = item.name.strip(' "„“”')
        item.name = completed(item.name, material) if item.kind == "publications" else item.name
    items = [item for item in items if plain(item.name) and not (item.planned and ended(period))]
    items = first(unique(items), MAX_READ)
    tried = {item.url for item in items if item.url}
    pages = web.read_results(list(dict.fromkeys(item.url for item in items if item.url and fits(item, item.url))), seen)
    given = {item.name: item.url for item in items if item.documented and item.kind == "software" and item.url}
    linked(items, pages)
    items = once(items)
    branches = {item.name: branch(given[item.name], item.name) for item in items if not item.url and item.name in given}
    for item in items:
        item.about = item.about or ("Programmcode" if item.name in branches else "")
    missing = [item for item in items if not item.url]
    unlinked = [item for item in missing if not item.planned and plain(item.name) not in links]
    seen = seen | sought([item for item in unlinked if not candidate(item, seen, tried)])
    for item in missing:
        item.url = address(links.get(plain(item.name)) or candidate(item, seen, tried))
    pages |= web.read_results(
        list(dict.fromkeys(item.url for item in missing if item.url and item.url not in pages)), seen
    )
    linked(missing, pages)
    # kinds that may name the same result share a batch
    candidates = sorted(items, key=lambda item: (item.kind == "publications", not item.url))
    foreign = judged(candidates, pages, overview.title, material, about)
    items = [item for item in items if item not in foreign]
    for item in items:
        item.url = item.url or (branches.get(item.name) if item.kind == "software" else None)
    return grouped(evidenced(items, material, period[3:7] if period else None, overview.title))


def listed_publications(
    seen: dict[str, dict], title: str, about: str = "", homes: Sequence[str] = (), codes: Sequence[str] = ()
) -> tuple[list[Item], list[Item], dict[str, str]]:
    """The project's publications from the lists that name it and its team's pages, and the team's other papers."""
    found = [url for url in seen if LISTS.search(url)]
    urls = [url for url in found if title.casefold() in f"{url} {seen[url].get('content', '')}".casefold()][:MAX_LISTS]
    lists = web.read_results(list(dict.fromkeys([*urls, *homes[:MAX_HOMES]])), seen)
    parts = [(url, part) for url, text in lists.items() for part in pieces(text, LIST_CHARS)]
    papers = in_parallel(lambda part: papers_on(*part, title, about), parts)
    marked, personal = [], []
    for (url, _), listed in zip(parts, papers):
        (marked if url in urls else personal).extend(
            Item(kind="publications", name=it.title, url=it.url, year=it.year) for it in listed
        )
    log.info("introduction: %d publications on the lists %s", len(marked) + len(personal), list(lists))
    ours = credited(personal, [title, *codes])
    return marked + ours, [item for item in personal if item not in ours], lists


def papers_on(url: str, text: str, title: str, about: str) -> list[Paper]:
    """The project's publications on one part of a list; none if the call fails."""
    task = prompts.LISTS_TASK.format(title=title, project=about or title, pages=f"[{url}]\n{text}")
    listing = llm.attempt(task, Listing, f"introduction: part of the publication list {url} not read")
    return listing.papers if listing else []


def judged(items: list[Item], pages: dict[str, str], title: str, material: str, about: str) -> list[Item]:
    """Checks the results in parallel batches; returns the ones to drop."""
    batches = [items[start : start + CHECK_BATCH] for start in range(0, len(items), CHECK_BATCH)]
    dropped = in_parallel(lambda batch: judged_batch(batch, pages, title, material, about), batches)
    return [item for foreign in dropped for item in foreign]


def judged_batch(items: list[Item], pages: dict[str, str], title: str, material: str, about: str) -> list[Item]:
    """Has the model check each result against its page or passage, once more where it leaves some out."""
    texts = {
        number: f"{number}. {item.kind}: {item.name} — {item.url or 'no page'}\n{excerpt(item, pages, material)}"
        for number, item in enumerate(items, 1)
    }
    verdicts: dict[int, Verdict] = {}
    for _ in range(CHECK_ROUNDS):
        unchecked = [text for number, text in texts.items() if number not in verdicts]
        if not unchecked:
            break
        task = prompts.CHECK_TASK.format(title=title, project=about or title, results="\n\n".join(unchecked))
        reply = llm.attempt(task, Verdicts, f"introduction: {len(unchecked)} results not checked, their links dropped")
        if reply is None:
            break
        verdicts = {it.number: it for it in reply.verdicts} | verdicts
    return rejected(items, verdicts)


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
            *[(it, "about", 6) for it in items if it.about],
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
    return introduction
