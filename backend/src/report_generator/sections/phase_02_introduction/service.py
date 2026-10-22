import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from report_generator.evidence.service import separate_pages
from report_generator.llm import web
from report_generator.retrieval.schemas import Document
from report_generator.sections.phase_01_overview.schemas import Overview
from report_generator.sections.phase_02_introduction import prompts
from report_generator.sections.phase_02_introduction.schemas import Introduction, Item, Results, Start, Timeline

log = logging.getLogger(__name__)

DATE = re.compile(r"\d{2}/\d{4}")
SCHEME = re.compile(r"^https?://(www\.)?")


def build(documents: list[Document], overview: Overview) -> Introduction:
    """Texts, timeline and results in three parallel research calls, each with the searches it needs."""
    material = separate_pages(documents)
    project = {
        "title": overview.title,
        "subtitle": overview.subtitle,
        "period": overview.period or "unknown",
        "documents": material,
    }
    kpis = ", ".join(f"{kpi.label} {kpi.value}" for kpi in overview.kpis) or "none"
    calls = [
        (prompts.INTRODUCTION_TASK.format(**project, kpis=kpis), Introduction, 10),
        (prompts.TIMELINE_TASK.format(**project), Timeline, 12),
        (prompts.OUTPUTS_TASK.format(**project), Results, 15),
    ]
    with ThreadPoolExecutor(len(calls)) as pool:
        answers = list(pool.map(lambda call: web.research(*call), calls))
    [(introduction, _), (timeline, _), (results, _)] = answers
    if not timeline.sure:
        log.info("introduction: no timeline, the model is unsure about a start date")
        timeline.starts = []
    introduction.starts, introduction.outputs, introduction.website = timeline.starts, results.outputs, results.website
    seen = {url: result for _, shown in answers for url, result in shown.items()}
    return tidy(introduction, material + web.results_text(seen), overview.period)


def tidy(introduction: Introduction, material: str, period: str | None) -> Introduction:
    """The word limits and formats the page needs, enforced instead of trusted to the model."""
    text = " ".join(material.split()).casefold()
    introduction.summary = shorten(introduction.summary, 40)
    introduction.status = shorten(introduction.status, 40)
    logic = introduction.logic
    logic.problem, logic.approach, logic.goal = (
        shorten(phrase, 12) for phrase in (logic.problem, logic.approach, logic.goal)
    )
    starts = introduction.starts

    if not all(stated(start, text) for start in starts):
        log.info("introduction: no timeline, a start date is not stated in the documents or search results")
        starts = []
    for start in starts:
        start.project = shorten(start.project, 4)
    introduction.starts = sorted(starts[:5], key=lambda start: start.date[3:] + start.date[:2])
    introduction.steps = introduction.steps[:6]

    for step in introduction.steps:
        step.title = shorten(step.title, 4)
        step.text = shorten(step.text, 20)
        step.technologies = [shorten(technology, 3) for technology in step.technologies[:4]]
    outputs = [output for output in introduction.outputs if not (output.planned and ended(period))]

    for output in outputs:
        output.label = shorten(output.label, 3)
        output.items = evidenced(output.items, text)
    introduction.outputs = [output for output in outputs if output.items][:4]
    introduction.website = introduction.website if found(introduction.website, text) else None
    introduction.beneficiaries = introduction.beneficiaries[:3]

    for beneficiary in introduction.beneficiaries:
        beneficiary.group = shorten(beneficiary.group, 3)
        beneficiary.benefit = shorten(beneficiary.benefit, 8)
    steps = [part for step in introduction.steps for part in (step.title, step.text, *step.technologies)]
    labels = [output.label for output in introduction.outputs]
    groups = [part for it in introduction.beneficiaries for part in (it.group, it.benefit)]
    texts = " ".join(
        [introduction.summary, logic.problem, logic.approach, logic.goal, introduction.status, *steps, *labels, *groups]
    )
    used = [entry for entry in introduction.glossary if entry.term and entry.term in texts][:5]

    for entry in used:
        entry.explanation = shorten(entry.explanation, 12)
    introduction.glossary = used
    return introduction


def stated(start: Start, text: str) -> bool:
    """A well-formed date whose year is in a quote that appears verbatim in the documents or search results."""
    quote = " ".join(start.quote.split()).casefold()
    return bool(DATE.fullmatch(start.date)) and start.date[3:] in quote and quote in text


def evidenced(items: list[Item], text: str) -> list[Item]:
    """Each item once, kept only if its page or its name appears in the documents or search results."""
    kept: dict[str, Item] = {}
    for item in items:
        item.url = item.url if found(item.url, text) else None
        if item.url or " ".join(item.name.split()).casefold() in text:
            kept.setdefault(item.name.casefold(), item)
        else:
            log.info("introduction: dropped result %r, not in the documents or search results", item.name)
    for item in kept.values():
        item.name = shorten(item.name, 4)
    return list(kept.values())


def found(url: str | None, text: str) -> bool:
    """A web address the model was actually shown, in the documents or search results."""
    if not url:
        return False
    shown = url.startswith("http") and SCHEME.sub("", url).rstrip("/").casefold() in text
    if not shown:
        log.info("introduction: dropped link %s, not in the documents or search results", url)
    return shown


def ended(period: str | None) -> bool:
    today = datetime.now(UTC)
    return bool(period) and (int(period[-4:]), int(period[-7:-5])) < (today.year, today.month)


def shorten(text: str, words: int) -> str:
    parts = text.split()
    return " ".join(parts[:words]) + (" …" if len(parts) > words else "")
