import logging

from report_generator.context.schemas import Context
from report_generator.evidence.service import separate_pages
from report_generator.llm import service as llm
from report_generator.llm import web
from report_generator.llm.utils import results_text, shown
from report_generator.report.schemas import Report
from report_generator.sections.phase_00_profile import prompts
from report_generator.sections.phase_00_profile.schemas import Findings, Profile, ProjectPage, Reading
from report_generator.sections.phase_00_profile.utils import quoted, supported, topics
from report_generator.sections.utils import line

log = logging.getLogger(__name__)


def build(context: Context, report: Report) -> Profile:
    """Facts from the documents first, then the web only for the gaps, starting from the project page."""
    material = separate_pages(context.documents)
    task = prompts.DOCUMENTS_TASK.format(title=context.title, topics=topics(), documents=material)
    reading = llm.complete([{"role": "user", "content": task}], Reading)
    facts = supported(quoted(reading.facts, material), context.title)
    name = next((fact.value for fact in facts if fact.topic == "name"), context.title)
    known = "\n".join(map(line, facts)) or "none"

    stated = next((fact.value for fact in facts if fact.topic == "website" and fact.value.startswith("http")), None)
    website, seen = context.project_url or stated, {}
    if not website:
        page, seen = web.research(prompts.PAGE_TASK.format(name=name, known=known), ProjectPage, 4)
        website = page.url if shown(page.url, results_text(seen).casefold()) else None
    page = web.extract(website) if website else ""

    task = prompts.WEB_TASK.format(
        name=name,
        gaps=topics(skip={fact.topic for fact in facts}) or "  none",
        topic_names=", ".join(prompts.TOPICS),
        known=known,
        url=website or "(none found)",
        page=page or "(none)",
    )
    findings, more = web.research(task, Findings, 10)
    facts += supported(quoted(findings.facts, page + results_text(seen | more)), name)
    found = {fact.topic for fact in facts} | ({"website"} if website else set())
    unknown = [topic for topic in prompts.TOPICS if topic not in found]
    log.info("profile: %d facts, unknown: %s", len(facts), ", ".join(unknown) or "nothing")
    return Profile(documents=reading.documents, website=website, facts=facts, gaps=unknown)
