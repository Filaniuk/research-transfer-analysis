import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from report_generator.evidence.service import plain, separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_00_profile.schemas import Profile
from report_generator.sections.phase_00_profile.service import sheet
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction import prompts
from report_generator.sections.phase_02_introduction.schemas import Introduction, Item, Results

log = logging.getLogger(__name__)

YEAR = re.compile(r"\d{4}")


def build(documents: list[Document], overview: Overview, profile: Profile) -> Introduction:
    """Texts and results in two parallel research calls, each with the searches it needs."""
    material = separate_pages(documents)
    facts = sheet(profile)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "profile": facts,
        "documents": material,
    }
    kpis = ", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none"
    calls = [
        (prompts.INTRODUCTION_TASK.format(**project, kpis=kpis), Introduction, 10),
        (prompts.OUTPUTS_TASK.format(**project), Results, 15),
    ]
    with ThreadPoolExecutor(len(calls)) as pool:
        answers = list(pool.map(lambda call: web.research(*call), calls))
    [(introduction, _), (results, _)] = answers
    introduction.outputs = results.outputs
    seen = {url: result for _, shown in answers for url, result in shown.items()}
    listed = plain(" ".join(f"{fact.value} {fact.quote}" for fact in profile.facts if fact.topic == "outputs"))
    return tidy(introduction, material + facts + web.results_text(seen), overview.period, listed)


def tidy(introduction: Introduction, material: str, period: str | None, listed: str = "") -> Introduction:
    """Formats and evidence checked in code; texts longer than their place are rewritten by the model, never cut.

    listed: the project outputs of the fact sheet (see plain()); an undated result counts only if it is among them.
    """
    text = " ".join(material.split()).casefold()
    introduction.steps = introduction.steps[:6]
    for step in introduction.steps:
        step.technologies = step.technologies[:4]
    outputs = [output for output in introduction.outputs if not (output.planned and ended(period))]
    for output in outputs:
        since = None if output.planned or not period else period[3:7]
        output.items = evidenced(output.items, text, since, listed)
    introduction.outputs = [output for output in outputs if output.items][:4]
    introduction.beneficiaries = introduction.beneficiaries[:3]
    fit(introduction)

    logic = introduction.logic
    steps = [part for step in introduction.steps for part in (step.title, step.text, *step.technologies)]
    labels = [output.label for output in introduction.outputs]
    groups = [part for it in introduction.beneficiaries for part in (it.group, it.benefit)]
    texts = " ".join(
        [introduction.summary, logic.problem, logic.approach, logic.goal, introduction.status, *steps, *labels, *groups]
    )
    used = []
    for entry in introduction.glossary:
        # the whole word as written, so the footnote mark follows 'Punktwolken', not 'Punktwolke'
        if entry.term and (word := re.search(rf"{re.escape(entry.term)}\w*", texts, re.IGNORECASE)):
            entry.term = word.group()
            used.append(entry)
        else:
            log.info("introduction: dropped glossary term %r, not in the texts", entry.term)
    introduction.glossary = used[:5]
    return introduction


def fit(introduction: Introduction) -> None:
    """Every text within the words its place on the page has."""
    logic = introduction.logic
    fields = [
        (introduction, "summary", 30),
        (introduction, "status", 30),
        *[(logic, part, 12) for part in ("problem", "approach", "goal")],
        *[(step, part, words) for step in introduction.steps for part, words in (("title", 4), ("text", 20))],
        *[(output, "label", 3) for output in introduction.outputs],
        *[(item, "name", 4) for output in introduction.outputs for item in output.items],
        *[(it, part, words) for it in introduction.beneficiaries for part, words in (("group", 3), ("benefit", 8))],
        *[(entry, "explanation", 12) for entry in introduction.glossary],
    ]
    texts = llm.condense([(getattr(owner, part), words) for owner, part, words in fields])
    for (owner, part, _), text in zip(fields, texts):
        setattr(owner, part, text)


def evidenced(items: list[Item], text: str, since: str | None, listed: str = "") -> list[Item]:
    """Each item once, kept only if its page or name appears in the material and, given since, it is from then on;
    an undated item only if the fact sheet lists it as a project output."""
    kept: dict[str, Item] = {}
    for item in items:
        item.url = item.url if web.shown(item.url, text) else None
        recent = YEAR.fullmatch(item.year) and item.year >= since if since else True
        if not recent and (item.year or plain(item.name) not in listed):
            log.info("introduction: dropped result %r from %r, undated or before the project", item.name, item.year)
        elif item.url or " ".join(item.name.split()).casefold() in text:
            kept.setdefault(item.name.casefold(), item)
        else:
            log.info("introduction: dropped result %r, not in the documents or search results", item.name)
    return list(kept.values())


def ended(period: str | None) -> bool:
    today = datetime.now(UTC)
    return bool(period) and (int(period[-4:]), int(period[-7:-5])) < (today.year, today.month)
